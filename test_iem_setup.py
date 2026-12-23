import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import iem_setup as setup
import library_transfer
import studio
import tunings

TEXT = "Preamp: -1 dB\nFilter 1: ON PK Fc 300 Hz Gain 2 dB Q 1"
BOOKS = {
    "https://demo.squig.link/": ("Test", [("Demo One", "One"), ("Demo One Pro", "Pro")])
}
AUTO = ("Demo One", "IEM", "Reviewer", "url")


def ignore(*args):
    return False


class SetupTests(unittest.TestCase):
    def test_partial_and_variant_require_choice(self):
        with patch.object(
            setup,
            "catalogs",
            return_value=(BOOKS, [AUTO, ("Demo Two", "Headphones", "X", "x")], []),
        ):
            options = setup.search(None, "Demo", ignore, ignore)
            self.assertEqual(
                [option[0] for option in options], ["Demo One", "Demo One Pro"]
            )
            self.assertEqual(options[0][2], [AUTO])
            with self.assertRaises(ValueError):
                setup.search(None, "Demo Two", ignore, ignore)
        with patch.object(
            setup,
            "catalogs",
            return_value=({"base": ("Lab", [("Demo One · Switch 1", "1")])}, [], []),
        ):
            self.assertIn(
                "Switch 1", setup.search(None, "Demo One", ignore, ignore)[0][0]
            )

    def test_fallback_and_headroom(self):
        with (
            patch.object(setup.squig, "generate", side_effect=ValueError),
            patch.object(setup, "download", return_value=TEXT),
        ):
            item, _ = setup.build(
                "Demo One", [("Demo", "Lab")], [AUTO, AUTO], [], ignore, ignore
            )
        library_transfer.validate([item], 0, False)
        self.assertEqual(
            [tunings.title(v) for v in tunings.variants(item)],
            ["Original", "V-shaped", "U-shaped", "W-shaped"],
        )
        self.assertTrue(
            all(
                tunings.preamp_check(v["text"])[0] >= 1 - 1e-7
                for v in tunings.variants(item)
            )
        )
        self.assertEqual(item["source"], "AutoEQ • Reviewer")

    def test_cancel_or_no_source(self):
        with patch.object(setup, "download") as fetch:
            self.assertIsNone(setup.build("Demo", [], [AUTO], [], ignore, lambda: True))
            fetch.assert_not_called()
            with self.assertRaises(ValueError):
                setup.build("Demo", [], [], [], ignore, ignore)

    def test_one_click(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        with (
            TemporaryDirectory() as temp,
            patch.object(studio, "DATA", Path(temp)),
            patch.object(studio, "operate", return_value="Offline") as op,
            patch.object(setup, "catalogs", return_value=(BOOKS, [AUTO], [])),
            patch.object(
                setup.squig,
                "generate",
                return_value=(
                    {
                        "text": TEXT.replace(" -1 dB", " -4 dB").replace(
                            "300 Hz", "400 Hz"
                        ),
                        "source": "Squiglink",
                    },
                    None,
                    None,
                ),
            ),
            patch.object(setup, "download", return_value=TEXT),
        ):
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()

            def add():
                d = app.activeModalWidget()
                d.name.setText("Demo One")
                d.go.click()
                studio.QTimer.singleShot(15000, d.reject)

            with patch.object(w.photos, "lookup") as photo:
                studio.QTimer.singleShot(0, add)
                w.new_device()
                photo.assert_called_once()
                self.assertEqual(photo.call_args.args[0], "Demo One")
            self.assertEqual(w.curve.active_key, "Original")
            self.assertEqual(
                tuple(w.curve.sources), ("Original", "V", "U", "W", "AutoEQ · Reviewer")
            )
            self.assertEqual(len(studio.load_library(w.file)), 1)
            d = studio.AddDevice(w)
            d.name.setText("demo-one")
            d.go.click()
            self.assertIsNone(d.task)
            self.assertIn("already", d.help.text())
            op.assert_called_once_with("read", None)
            w.close()
