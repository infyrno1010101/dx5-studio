import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import library_transfer as lt
import studio
from sample_dac import synthetic_devices


class LibraryTransfer(TestCase):
    def setUp(self):
        self.app = studio.QApplication.instance() or studio.QApplication([])
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.dest = self.root / "new computer"
        self.file = self.root / "test.dx5lib"
        self.pic = self.root / "Photo é.png"
        self.assertTrue(
            studio.QPixmap(str(studio.ROOT / "icon.svg")).save(str(self.pic))
        )
        a, b = synthetic_devices()[:2]
        self.items = [
            dict(
                a,
                name="Écouteurs",
                photo=str(self.pic),
                selected=1,
                tunings=[{"tuning": "V-shaped", "text": b["text"]}],
                relative=[0.5] * 361,
                stock=[0] * 6,
            ),
            dict(b, photo=str(self.pic)),
            dict(b, text=""),
        ]
        self.lib = lt.snapshot(self.items, 1, False)
        lt.save(self.file, self.lib)

    def test_portable(self):
        self.assertNotIn(str(self.root).encode(), self.file.read_bytes())
        self.pic.unlink()
        snapshot = lt.load(self.file)
        self.assertEqual(len(snapshot.pictures), 1)
        items, backup = lt.restore(self.dest, snapshot, [], -1)
        self.assertIsNone(backup)
        self.assertTrue((self.dest / "manual-preview").exists())
        self.assertEqual(lt.snapshot(items, 1, False), self.lib)
        self.assertEqual(studio.load_library(self.dest / "library.json"), items)
        self.assertTrue(Path(items[0]["photo"]).is_relative_to(self.dest))
        original = lt.snapshot(synthetic_devices(), 0, True)
        _, backup = lt.restore(self.dest, original, items, 1)
        self.assertEqual(lt.load(backup), snapshot)
        self.assertFalse((self.dest / "manual-preview").exists())

    def test_invalid_archives(self):
        with ZipFile(self.file) as z:
            manifest = json.loads(z.read("library.json"))
        for changes in [
            {"selected": 99},
            {"text": "garbage"},
            {"tunings": [{}]},
            {"photo": "../outside"},
            {"stock": [1]},
        ]:
            with self.subTest(changes=changes), ZipFile(self.file, "w") as z:
                doc = dict(
                    manifest,
                    items=[dict(self.lib.items[0], **changes), self.lib.items[1]],
                )
                z.writestr("library.json", json.dumps(doc))
                for k, v in self.lib.pictures.items():
                    z.writestr(k, v)
            with self.assertRaises(ValueError):
                lt.load(self.file)
        self.file.write_bytes(b"truncated")
        with self.assertRaises(ValueError):
            lt.load(self.file)

    def test_failed_commit(self):
        self.dest.mkdir()
        with (
            patch.object(lt, "atomic_write", side_effect=OSError("full")),
            self.assertRaises(OSError),
        ):
            lt.restore(self.dest, self.lib, [], -1)
        self.assertFalse((self.dest / "manual-preview").exists())
        self.assertFalse((self.dest / "library.json").exists())
        self.assertFalse(list((self.dest / "pictures").iterdir()))

    def test_dialog_and_no_playback(self):
        self.dest.mkdir()
        self.enterContext(patch.object(studio, "DATA", self.dest))
        op = self.enterContext(
            patch.object(studio, "operate", side_effect=RuntimeError("offline"))
        )
        self.enterContext(
            patch.object(
                studio.QFileDialog, "getOpenFileName", return_value=(str(self.file), "")
            )
        )
        self.enterContext(patch.object(studio.QMessageBox, "information"))
        w = studio.Studio()
        self.addCleanup(w.close)
        w.worker.wait()
        self.app.processEvents()
        with patch.object(
            studio.QMessageBox,
            "question",
            return_value=studio.QMessageBox.StandardButton.Cancel,
        ):
            w.import_library()
        self.assertFalse(w.items)
        with patch.object(
            studio.QMessageBox,
            "question",
            return_value=studio.QMessageBox.StandardButton.Yes,
        ):
            w.import_library()
        self.assertEqual(w.list.currentRow(), 1)
        self.assertFalse(w.auto_preview.isChecked())
        out = self.root / "export.dx5lib"
        with patch.object(
            studio.QFileDialog, "getSaveFileName", return_value=(str(out), "")
        ):
            w.export_action.trigger()
        self.assertEqual(lt.load(out), self.lib)
        op.assert_called_once_with("read", None)
