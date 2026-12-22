import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import numpy as np
from PyQt6.QtCore import QModelIndex

import squig
import studio
from sample_dac import sample_state, seed_library
from tuning.fitter import fit


class SquigTests(unittest.TestCase):
    def setUp(self):
        seed_library(self)
        self.app = studio.QApplication.instance() or studio.QApplication([])
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.enterContext(patch.object(studio, "DATA", self.tmp))
        self.op = self.enterContext(
            patch.object(
                studio,
                "operate",
                return_value=sample_state(),
            )
        )

    def window(self):
        w = studio.Studio()
        w.show()
        w.worker.wait()
        self.app.processEvents()
        self.addCleanup(w.close)
        return w

    def test_drag_order(self):
        w = self.window()
        model = w.list.model()
        self.assertTrue(w.list.dragEnabled())
        self.assertTrue(w.list.acceptDrops())
        original = w.items[0]
        self.assertTrue(model.moveRow(QModelIndex(), 0, QModelIndex(), 4))
        self.app.processEvents()
        self.assertEqual(w.items[3], original)
        self.assertEqual(w.item, original)
        self.assertTrue(model.moveRow(QModelIndex(), 3, QModelIndex(), 1))
        self.app.processEvents()
        self.assertEqual(w.items[1], original)
        self.assertEqual(self.window().items[1], original)
        self.assertEqual(self.op.call_count, 2)

    def test_filter_and_save(self):
        w = self.window()
        squig.store(
            self.tmp / squig.INDEX,
            {
                "https://demo.squig.link/": [
                    "Demo",
                    [["Test Monitor", "Test Monitor"]],
                ]
            },
        )
        dlg = studio.SquigDialog(w)
        self.addCleanup(dlg.close)
        dlg.search.setText("test monitor demo")
        self.assertEqual(dlg.visible[0][3], "Test Monitor")
        data = "* Test\n" + "\n".join(
            f"{hz} {85 + 5 * np.sin(np.log(hz))}" for hz in np.geomspace(20, 20000, 361)
        )
        with patch.object(squig, "fetch", return_value=data) as fetch:
            dlg.generate.click()
            dlg.task.wait()
            self.app.processEvents()
            self.assertEqual(fetch.call_count, 2)
            self.assertTrue(dlg.save.isEnabled(), dlg.note.text())
            profile = studio.profile(dlg.result_item)
            self.assertEqual(len(profile["bands_left"]), 10)
            self.assertLessEqual(profile["preamp_left"], -1)
            dlg.bass.setCurrentIndex(4)
            self.assertFalse(dlg.save.isEnabled())
            dlg.run_fit()
            dlg.task.wait()
            self.app.processEvents()
            self.assertNotEqual(profile, studio.profile(dlg.result_item))
            dlg.name.setText(w.items[0]["name"])
            dlg.save.click()
        with (
            patch.object(studio, "SquigDialog", return_value=dlg),
            patch.object(dlg, "exec", return_value=1),
            patch.object(studio.SlotManager, "exec", return_value=0),
            patch.object(w.photos, "lookup", side_effect=lambda name, cb: cb(None)),
        ):
            w.squiglink()
        self.assertEqual(w.item["text"], dlg.result_item["text"])
        slots = studio.SlotManager(w)
        self.assertEqual(
            slots.choice.currentData()["bands_left"], w.profile["bands_left"]
        )
        self.assertFalse(slots.write.isEnabled())
        slots.dest.setCurrentRow(3)
        slots.name.setText("Test EQ")
        self.assertTrue(slots.write.isEnabled())
        slots.close()
        self.op.assert_called_once_with("read", None)

    def test_reject_bad_pair(self):
        with self.assertRaises(ValueError):
            fit([np.zeros((3, 2))] * 2)
        with self.assertRaises(ValueError):
            squig.samples("<html>missing</html>")
        with self.assertRaises(ValueError):
            squig.fetch("https://example.com/not-squig")

    def test_partial_refresh(self):
        sites = [
            {
                "name": k,
                "username": k,
                "dbs": [{"type": "IEMs", "folder": "/"}],
                "urlType": "subdomain",
            }
            for k in ("demo", "other")
        ]

        def fake(url):
            if url.endswith("squigsites.json"):
                return json.dumps(sites)
            if "demo." in url:
                return '[{"name":"A","phones":[{"name":"B","file":["a","b"],"suffix":["red","blue"]}]}]'
            raise ValueError()

        old = {"https://other.squig.link/": ["Other", [["X", "Y"]]]}
        with patch.object(squig, "fetch", side_effect=fake):
            squig.refresh(self.tmp, old, lambda msg: None, lambda: False)
        books = squig.load(self.tmp)
        self.assertEqual(len(books), 2)
        self.assertEqual(books["https://demo.squig.link/"][1][1], ["A B  ·  blue", "b"])
