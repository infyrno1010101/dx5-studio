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

    def test_fill_preserves_selected_renamed_and_custom_profiles(self):
        original = {
            "name": "Demo One",
            "kind": "IEM",
            "photo": "saved.jpg",
            "picture_id": "a",
            "text": TEXT,
            "selected": 1,
            "tunings": [
                {"tuning": "My bass", "signature": "V-shaped", "text": TEXT},
                {"tuning": "Custom", "text": TEXT},
            ],
        }
        from copy import deepcopy

        prior = deepcopy(original)
        with (
            patch.object(setup, "catalogs", side_effect=lambda *_: (BOOKS, [AUTO], [])),
            patch.object(setup.squig_updates, "measure", return_value=("digest", [])),
            patch.object(
                setup, "download", return_value=TEXT.replace("300 Hz", "500 Hz")
            ),
            patch.object(tunings, "generate", wraps=tunings.generate) as generate,
        ):
            updated, _ = setup.fill_missing(None, original, ignore, ignore)
            self.assertEqual(original, prior)
            self.assertEqual(dict(updated, tunings=updated["tunings"][:2]), prior)
            self.assertEqual(
                [t["tuning"] for t in updated["tunings"][2:]],
                ["U-shaped", "W-shaped", "AutoEQ · Reviewer"],
            )
            again, _ = setup.fill_missing(None, updated, ignore, ignore)
            self.assertEqual(updated, again)
            self.assertEqual(generate.call_count, 2)
            library_transfer.validate([updated], 0, True)

    def test_fill_empty_and_cancel(self):
        item = {
            "name": "Demo One",
            "kind": "IEM",
            "photo": "saved.png",
            "photo_source": "custom",
            "text": "",
        }
        with (
            patch.object(setup, "catalogs", return_value=({}, [AUTO], [])),
            patch.object(setup, "download", return_value=TEXT),
        ):
            self.assertIsNone(setup.fill_missing(None, item, ignore, lambda: True))
            result, _ = setup.fill_missing(None, item, ignore, ignore)
            self.assertEqual(result["photo"], item["photo"])
            self.assertEqual(result["photo_source"], "custom")
            self.assertTrue(result["text"])
            self.assertEqual(len(result["tunings"]), 3)
            self.assertEqual(item["text"], "")
        with (
            patch.object(setup, "catalogs", return_value=({}, [], [])),
            self.assertRaises(ValueError),
        ):
            setup.fill_missing(None, item, ignore, ignore)

    def test_fill_button_does_not_write_when_complete(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        with (
            TemporaryDirectory() as temp,
            patch.object(studio, "DATA", Path(temp)),
            patch.object(studio, "operate", return_value="Offline") as op,
            patch.object(setup, "catalogs", return_value=({}, [], [])),
        ):
            w = studio.Studio()
            w.show()
            w.worker.wait()
            app.processEvents()
            item = {
                "name": "Demo One",
                "kind": "IEM",
                "photo": "icon.svg",
                "text": TEXT,
                "selected": 2,
                "tunings": [{"tuning": s + "-shaped", "text": TEXT} for s in "VUW"],
            }
            w.commit([item, dict(item, kind="Headphones")], 0)

            def close():
                dlg = app.activeModalWidget()
                if dlg.task:
                    studio.QTimer.singleShot(20, close)
                else:
                    dlg.dismiss.click()

            self.assertTrue(w.fill_button.isVisible())
            with (
                patch.object(w, "commit") as commit,
                patch.object(w.photos, "lookup") as photo,
            ):
                studio.QTimer.singleShot(20, close)
                w.fill_button.click()
                commit.assert_not_called()
                photo.assert_not_called()
                self.assertEqual(w.item["selected"], 2)
            w.list.setCurrentRow(1)
            self.assertFalse(w.fill_button.isVisible())
            op.assert_called_once_with("read", None)
            w.close()
