import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import engine
import studio
from sample_dac import seed_library


class Tests(unittest.TestCase):
    def setUp(self):
        seed_library(self)
        from sample_dac import synthetic_devices

        self.items = synthetic_devices()
        self.p = engine.parse(self.items[0]["text"])
        self.slot = dict(self.p, index=1, name="Test")
        self.state = {
            "presets": [self.slot],
            "stored_index": 1,
            "stored_name": "Test",
            "on": True,
            "preview": False,
            "fw": "2.63",
        }

    def test_profiles(self):
        self.assertEqual(len(self.items), 7)
        for item in self.items:
            p = engine.parse(item["text"])
            self.assertEqual(len(p["bands_left"]), 10)
            self.assertTrue((engine.ROOT / item["photo"]).is_file())
            self.assertLess(
                max(engine.response(p["bands_left"])) + p["preamp_left"], -0.9
            )
            self.assertIsNone(engine.match(dict(p, preamp_right=0), [p]))

    def test_bad_import(self):
        txt = self.items[0]["text"]
        for bad in [
            txt + "Channel: L",
            txt.replace("105 Hz", "0 Hz"),
            txt.replace("LSC", "LP"),
            txt + txt,
            txt.replace("-5.8", "2.0"),
        ]:
            with self.assertRaises(ValueError):
                engine.parse(bad)

    @patch("engine.Dx5ii")
    @patch("engine.read")
    def test_switch(self, read, dev):
        d = dev.return_value.__enter__.return_value
        read.return_value = self.state
        d.set_config_index.return_value = 1
        engine.operate("slot", self.slot)
        d.set_config_index.assert_called_once_with(1)
        self.assertEqual(d.send.call_count, 1)
        with self.assertRaises(RuntimeError):
            engine.operate("slot", dict(self.slot, name="Changed"))
        d.set_config_index.assert_called_once()

    @patch("engine.preview_state")
    @patch("engine.time.sleep")
    def test_scratch_guard(self, sleep, state):
        d = MagicMock()
        d.current_config_index.return_value = 1
        state.return_value = {"preview_active": False}
        with self.assertRaises(RuntimeError):
            engine.audition(d, self.p, 1)
        self.assertEqual(d.send.call_count, 3)
        d.reset_mock()
        state.return_value = {
            "preview_active": True,
            "source": 2,
            "config_hash": engine.signature(self.p),
        }
        engine.audition(d, self.p, 1)
        self.assertEqual(d.send.call_count, 120)

    @patch("studio.operate")
    def test_playback_follows_dac_while_browsing(self, op):
        app = studio.QApplication.instance() or studio.QApplication([])
        op.return_value = self.state
        with TemporaryDirectory() as tmp, patch.object(studio, "DATA", Path(tmp)):
            w = studio.Studio()
            self.addCleanup(w.close)
            w.show()
            w.worker.wait()
            app.processEvents()
            self.assertIn("SLOT 02", w.status.caption.text())
            self.assertIn("Demo 0", w.status.full_name)
            self.assertIn("Original", w.status.full_name)
            self.assertIn("✓", w.tuning_buttons[0].text())
            w.list.setCurrentRow(1)
            self.assertIn("Demo 0", w.status.full_name)
            self.assertEqual(w.selection_state.text(), "Apply to DX5 II")
            self.assertNotIn("✓", w.tuning_buttons[0].text())
            w.state.update(preview=True, signature=engine.signature(w.profile))
            w.populate(1)
            self.assertIn("Demo 1", w.status.full_name)
            self.assertIn("TEMPORARY EQ", w.status.caption.text())
            w.state.update(signature=-1)
            w.populate(1)
            self.assertIn("Unidentified", w.status.full_name)
            w.state.update(on=False)
            w.populate(1)
            self.assertIn("PEQ OFF", w.status.caption.text())
            w.state = None
            w.populate(1)
            self.assertIn("OFFLINE", w.status.caption.text())
            self.assertTrue(w.selection_state.isHidden())
            op.assert_called_once_with("read", None)

    @patch("studio.operate")
    def test_redesign(self, op):
        app = studio.QApplication.instance() or studio.QApplication([])
        op.return_value = self.state
        with TemporaryDirectory() as tmp, patch.object(studio, "DATA", Path(tmp)):
            w = studio.Studio()
            self.addCleanup(w.close)
            w.show()
            w.worker.wait()
            app.processEvents()
            self.assertIn("2.63", w.fw_label.text())
            self.assertNotIn("Update", w.fw_label.text())
            w.fw_queue.put(((2, 64), ""))
            w.finish_firmware()
            self.assertIn("Update", w.fw_label.text())
            self.assertIn(studio.ACCENT, w.fw_label.styleSheet())
            w.search.setText("Demo 6")
            w.choose_first()
            self.assertEqual(w.item["name"], "Demo 6")
            self.assertFalse(w.list.dragEnabled())
            w.search.clear()
            self.assertFalse(w.scroll.isVisible())
            w.drawer.click()
            self.assertTrue(w.scroll.isVisible())
            w.curve.expand.click()
            self.assertTrue(w.side.isHidden())
            w.curve.expand.click()
            self.assertTrue(w.scroll.isVisible())
            op.assert_called_once_with("read", None)
            w.build_menu()
            w.build_menu()
            slots = next(
                a.menu() for a in w.dacmenu.actions() if a.text() == "Switch slot"
            )
            slots.actions()[0].trigger()
            w.worker.wait()
            app.processEvents()
            op.assert_called_with("slot", self.slot)

    @patch("studio.operate")
    def test_window(self, op):
        app = studio.QApplication.instance() or studio.QApplication([])
        op.return_value = self.state
        with TemporaryDirectory() as tmp, patch.object(studio, "DATA", Path(tmp)):
            w = studio.Studio()
            w.show()
            w.worker.wait()
            app.processEvents()
            self.assertFalse(w.apply.isEnabled())
            w.list.setCurrentRow(4)
            self.assertIn("Preview", w.apply.text())
            op.assert_called_once_with("read", None)
            w.change(dict(w.item, name="Edited"), 4)
            self.assertIn("Edited", w.file.read_text())
            op.side_effect = RuntimeError("USB unavailable")
            w.refresh.trigger()
            w.worker.wait()
            app.processEvents()
            self.assertFalse(w.apply.isEnabled())
            self.assertTrue(w.manage.isEnabled())
            w.close()

    @patch("studio.operate")
    def test_new_and_reorder(self, op):
        from PyQt6.QtCore import QTimer

        app = studio.QApplication.instance() or studio.QApplication([])
        op.return_value = self.state
        with TemporaryDirectory() as tmp, patch.object(studio, "DATA", Path(tmp)):
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()
            w.list.setCurrentRow(6)
            self.assertEqual(w.profile["preamp_left"], -3.8)
            self.assertEqual(w.apply.text(), "Preview on DX5 II")
            w.up.activated.emit()
            self.assertEqual(w.item["name"], "Demo 6")

            def fill():
                dlg = app.activeModalWidget()
                if isinstance(dlg, studio.AddDevice):
                    QTimer.singleShot(0, fill)
                    dlg.manual.click()
                    return
                dlg.findChild(studio.QLineEdit).setText("New IEM")
                dlg.accept()

            QTimer.singleShot(0, fill)
            w.new_device()
            self.assertEqual(w.item["name"], "New IEM")
            self.assertEqual(w.apply.text(), "Turn PEQ off")
            self.assertIsNone(w.profile)
            w.close()
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()
            self.assertEqual(w.items[5]["name"], "Demo 6")
            self.assertEqual(w.items[-1]["name"], "New IEM")
            self.assertEqual(op.call_count, 2)
            w.close()

    def test_catalog(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        with TemporaryDirectory() as tmp:
            dlg = studio.Catalog(None, Path(tmp), "Demo")
            self.assertTrue(app)
            self.assertFalse(dlg.rows)
            dlg.cache.write_text("- [Demo](./Example/in-ear/Demo) by Example")
            dlg.load()
            self.assertEqual(dlg.visible[0][1], "IEM")
            self.assertTrue(dlg.visible[0][3].endswith("Demo%20ParametricEQ.txt"))
            dlg.search.setText("Missing")
            self.assertFalse(dlg.download.isEnabled())
            dlg.close()

    @patch("studio.operate")
    def test_slot_manager(self, op):
        from sample_dac import sample_backup

        app = studio.QApplication.instance() or studio.QApplication([])
        state = sample_backup(self)
        replacement = engine.parse(self.items[4]["text"])
        state["presets"][1].update(replacement, name="Demo A")
        op.return_value = state
        with TemporaryDirectory() as tmp, patch.object(studio, "DATA", Path(tmp)):
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()
            w.list.setCurrentRow(4)
            dlg = studio.SlotManager(w)
            self.assertEqual(dlg.dest.currentRow(), 1)
            self.assertFalse(dlg.write.isEnabled())
            dlg.source.setCurrentIndex(1)
            dlg.load(1)
            self.assertEqual(dlg.name.text(), "Bass 2")
            self.assertTrue(dlg.write.isEnabled())
            with (
                patch.object(w, "start") as start,
                patch.object(studio.QMessageBox, "question") as ask,
            ):
                ask.return_value = studio.QMessageBox.StandardButton.Cancel
                dlg.write.click()
                start.assert_not_called()
                ask.return_value = studio.QMessageBox.StandardButton.Yes
                dlg.write.click()
                self.assertEqual(start.call_args.args[0], "save")
                old, new = start.call_args.args[1]
                self.assertEqual((old["name"], new["name"]), ("Demo A", "Bass 2"))
            w.close()


class FreshInstall(unittest.TestCase):
    def test_empty_add_remove_restart(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        from sample_dac import sample_state, synthetic_devices

        with (
            TemporaryDirectory() as tmp,
            patch.object(studio, "DATA", Path(tmp)),
            patch.object(studio, "operate", return_value=sample_state()) as op,
        ):
            w = studio.Studio()
            w.show()
            w.worker.wait()
            app.processEvents()
            self.assertTrue(w.welcome.isVisible())
            self.assertEqual(w.items, [])
            self.assertFalse(w.file.exists())
            slots = studio.SlotManager(w)
            self.assertFalse(slots.write.isEnabled())
            slots.close()
            w.change(synthetic_devices()[0], 0)
            self.assertTrue(w.hero.isVisible())
            with patch.object(
                studio.QMessageBox,
                "question",
                return_value=studio.QMessageBox.StandardButton.Yes,
            ):
                w.remove()
            self.assertTrue(w.welcome.isVisible())
            self.assertIsNone(w.profile)
            self.assertEqual(studio.load_library(w.file), [])
            op.assert_called_once_with("read", None)
            w.close()
