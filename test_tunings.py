import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import studio
import tonality
import tunings
from engine import parse, response
from sample_dac import sample_state, seed_library
from storage import validate


def render(device, shape):
    return tunings.generate(device, shape, 0, lambda _: None, lambda: False)[0]


class TuningTests(unittest.TestCase):
    def setUp(self):
        seed_library(self)

    def test_shape_fit(self):
        for shape in ("W-shaped", "V-shaped", "U-shaped"):
            item = {"relative": [0.0] * 361, "stock": [0.0] * 6}
            variation = render(item, shape)
            preset = parse(variation["text"])
            validate(dict(preset, name="Test"))
            self.assertEqual(len(preset["bands_left"]), 10)
            self.assertLessEqual(
                max(response(preset["bands_left"], 5000)) + preset["preamp_left"],
                -0.999,
            )
            self.assertEqual(tonality.summary(dict(item, **variation))[-1][1], shape)

    def test_save_variants(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        state = sample_state()
        with (
            TemporaryDirectory() as tmp,
            patch.object(studio, "DATA", Path(tmp)),
            patch.object(studio, "operate", return_value=state) as op,
        ):
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()
            w.list.setCurrentRow(4)
            original = w.item.copy()
            for shape in ("U-shaped", "W-shaped"):
                item = tunings.append(w.item, render(w.item, shape))
                w.change(item, 4)
            self.assertEqual(sum(not b.isHidden() for b in w.tuning_buttons), 3)
            self.assertEqual(w.item["text"], original["text"])
            self.assertEqual(len(w.items), 7)
            with self.assertRaises(ValueError):
                tunings.append(w.item, w.item["tunings"][0])
            w.close()
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()
            w.list.setCurrentRow(4)
            self.assertEqual(w.view["tuning"], "W-shaped")
            w.auto_preview.setChecked(False)
            w.tuning_buttons[2].click()
            self.assertEqual(w.view["tuning"], "U-shaped")
            self.assertEqual(w.profile, parse(w.item["tunings"][0]["text"]))
            manager = studio.SlotManager(w)
            self.assertIn("U-shaped", manager.choice.currentText())
            self.assertEqual(manager.choice.count(), 9)
            self.assertEqual(
                manager.choice.currentData()["bands_left"], w.profile["bands_left"]
            )
            self.assertFalse(manager.write.isEnabled())
            manager.close()
            with patch.object(
                studio.QMessageBox,
                "question",
                return_value=studio.QMessageBox.StandardButton.Yes,
            ):
                w.remove_tuning()
            self.assertEqual(sum(not b.isHidden() for b in w.tuning_buttons), 2)
            self.assertEqual(w.profile, parse(original["text"]))
            self.assertEqual(op.call_count, 2)
            w.close()

    def test_auto_preview_latest_choice(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        state = sample_state()

        def playback(action, target):
            if action == "read":
                return state
            return dict(
                state, on=True, preview=True, signature=studio.signature(target)
            )

        with (
            TemporaryDirectory() as tmp,
            patch.object(studio, "DATA", Path(tmp)),
            patch.object(studio, "operate", side_effect=playback) as op,
        ):
            w = studio.Studio()

            def finish():
                w.worker.wait()
                app.processEvents()

            finish()
            w.list.setCurrentRow(0)
            variations = [
                {"tuning": name, "text": item["text"]}
                for name, item in zip(
                    ("V-shaped", "U-shaped", "W-shaped"), w.items[1:4]
                )
            ]
            w.change(dict(w.item, tunings=variations), 0)
            original = w.profile
            self.assertEqual(op.call_count, 1)
            self.assertEqual(
                [b.text() for b in w.tuning_buttons], ["Original", "V", "U", "W"]
            )

            def choose(index):
                w.tuning_buttons[index].click()
                self.assertTrue(w.tuning_buttons[index].isChecked())

            choose(1)
            choose(2)
            choose(3)
            finish()
            finish()
            self.assertEqual(
                [c.args[0] for c in op.call_args_list], ["read", "preview", "preview"]
            )
            op.assert_called_with("preview", parse(variations[2]["text"]))
            choose(0)
            finish()
            op.assert_called_with("preview", original)
            self.assertTrue(w.active(original))
            choose(1)
            choose(2)
            w.auto_preview.setChecked(False)
            finish()
            choose(3)
            self.assertEqual(op.call_count, 5)
            w.close()
            w = studio.Studio()
            finish()
            self.assertFalse(w.auto_preview.isChecked())
            w.list.setCurrentRow(0)
            extra = dict(variations[0], tuning="Night")
            w.change(dict(w.item, tunings=[extra, *reversed(variations)]), 0)
            w.tuning_buttons[1].click()
            self.assertEqual(w.view["tuning"], "V-shaped")
            w.extra_menu.actions()[0].trigger()
            self.assertEqual(w.view["tuning"], "Night")
            w.close()

    def test_number_shortcuts(self):
        from PyQt6.QtTest import QTest

        app = studio.QApplication.instance() or studio.QApplication([])
        state = sample_state()
        state["on"] = False
        with (
            TemporaryDirectory() as tmp,
            patch.object(studio, "DATA", Path(tmp)),
            patch.object(studio, "operate", return_value=state) as op,
        ):
            w = studio.Studio()
            w.show()
            w.activateWindow()
            w.worker.wait()
            app.processEvents()
            w.list.setCurrentRow(0)
            variants = [
                {"tuning": name, "text": item["text"]}
                for name, item in zip(
                    ("W-shaped", "U-shaped", "V-shaped"), w.items[1:4]
                )
            ]
            w.change(dict(w.item, tunings=variants), 0)
            w.auto_preview.setChecked(False)
            w.list.setFocus()
            for digit, name in zip(
                "2341", ("V-shaped", "U-shaped", "W-shaped", "Original")
            ):
                QTest.keyClicks(w.list, digit)
                self.assertEqual(tunings.title(w.view), name)
                self.assertTrue(w.tuning_buttons[int(digit) - 1].isChecked())
            dialog = studio.QInputDialog(w)
            dialog.open()
            app.processEvents()
            editor = dialog.findChild(studio.QLineEdit)
            QTest.keyClicks(editor, "234")
            self.assertEqual(editor.text(), "234")
            self.assertEqual(tunings.title(w.view), "Original")
            dialog.reject()
            w.activateWindow()
            app.processEvents()
            w.auto_preview.setChecked(True)
            QTest.keyClicks(w.list, "2")
            w.worker.wait()
            app.processEvents()
            op.assert_called_with("preview", parse(variants[2]["text"]))
            w.list.setCurrentRow(1)
            QTest.keyClicks(w.list, "234")
            self.assertEqual(op.call_count, 2)
            w.close()

    def test_preamp_limits_and_headroom(self):
        for level in (-8, -1, -8.1, 0, -12):
            txt = f"Preamp: {level} dB\nFilter 1: OFF PK Fc 200 Hz Gain 12 dB Q 1"
            margin, target, notice = tunings.preamp_check(txt)
            self.assertEqual(margin, -level)
            self.assertEqual(target, -1)
            self.assertEqual("Outside preferred" in notice, not -8 <= level <= -1)
        txt = "Preamp: -3 dB\nFilter 1: ON PK Fc 1000 Hz Gain 5 dB Q 1"
        margin, target, notice = tunings.preamp_check(txt)
        self.assertLess(margin, 0)
        self.assertEqual(target, -6)
        self.assertIn("Low headroom", notice)
        item = {"text": txt.replace("5 dB", "1 dB")}
        extra = tunings.autoeq_variant(item, txt, "Demo", "https://example.org/demo")
        p = parse(extra["text"])
        self.assertEqual(p["preamp_left"], -6)
        self.assertEqual(p["bands_left"], parse(txt)["bands_left"])
        with self.assertRaises(ValueError):
            tunings.autoeq_variant(tunings.append(item, extra), txt, "Demo", "url")
        with self.assertRaises(ValueError):
            tunings.autoeq_variant(item, txt.replace("5 dB", "12 dB"), "Demo", "url")
