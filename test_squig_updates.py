import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import squig
import squig_updates as updates
import studio


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.items = [
            {"name": "Brand Test 2", "kind": "IEM"},
            {"name": "Other", "kind": "Headphones"},
        ]
        self.books = {
            "https://demo.squig.link/": [
                "Reviewer",
                [
                    ["Brand Test 2", "Test"],
                    ["Brand Test 2 Pro", "Pro"],
                    ["Other", "Other"],
                ],
            ]
        }
        squig.store(self.data / squig.INDEX, self.books)

    def run_check(self, value):
        with patch.object(updates, "measure", return_value=value):
            report = updates.check(
                self.data, self.items, lambda _: None, lambda: False, refresh=False
            )
        return [r[1] for r in report["rows"]]

    def test_baseline_changes_and_outages(self):
        self.assertEqual(self.run_check(("a", [])), ["Baseline"])
        self.assertEqual(self.run_check(("a", [])), ["Unchanged"])
        self.assertEqual(self.run_check(None), ["Unavailable"])
        self.assertEqual(self.run_check(("b", [])), ["Revised"])
        self.books["https://demo.squig.link/"][1].append(
            ["Brand Test 2 · Deep", "Test Deep"]
        )
        squig.store(self.data / squig.INDEX, self.books)
        self.assertEqual(self.run_check(("b", [])), ["Revised", "New source"])
        updates.save(self.data, dict(updates.read(self.data), reviewed=True))
        self.assertEqual(self.run_check(("b", [])), ["Unchanged", "Unchanged"])
        before = updates.read(self.data)
        self.assertIsNone(
            updates.check(
                self.data, self.items, lambda _: None, lambda: True, refresh=False
            )
        )
        self.assertEqual(updates.read(self.data), before)

    def test_saved_url_and_editions(self):
        self.items[0].update(name="Renamed", url="https://demo.squig.link/?share=Test")
        self.assertEqual(self.run_check(("a", [])), ["Baseline"])
        self.assertNotEqual(
            updates.model_key("Tangzu Waner SG II Red Lion"),
            updates.model_key("Tangzu Waner SG II"),
        )
        self.assertEqual(
            updates.model_key("AFUL Performer 5+2"),
            updates.model_key("AFUL Performer 7"),
        )

    def test_scheduling_and_report(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        with (
            patch.object(studio, "DATA", self.data),
            patch.object(studio, "operate", return_value="Offline") as op,
            patch.object(
                updates,
                "check",
                return_value={
                    "checked": updates.time.time(),
                    "rows": [
                        [
                            "Brand Test 2",
                            "Revised",
                            [
                                "Brand Test 2",
                                "Reviewer",
                                "https://demo.squig.link/",
                                "Test",
                            ],
                            False,
                        ]
                    ],
                    "seen": {},
                },
            ) as check,
        ):
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()
            w.items = self.items
            w.check_due()
            self.assertIsNone(w.check_task)
            w.check_pref.touch()
            w.check_due()
            w.check_task.wait()
            app.processEvents()
            w.check_due()
            self.assertIsNone(w.check_task)
            self.assertEqual(len(check.call_args.args[1]), 1)
            self.assertIn("(1)", w.check_button.text())

            def dismiss():
                app.activeModalWidget().reject()

            studio.QTimer.singleShot(0, dismiss)
            w.show_updates()
            op.assert_called_once_with("read", None)
            w.close()

    def test_save_review_on_matching_iem(self):
        app = studio.QApplication.instance() or studio.QApplication([])
        text = "Preamp: -3 dB\nFilter 1: ON PK Fc 1000 Hz Gain 1 dB Q 1"
        row = ["Brand Test 2", "Reviewer", "https://demo.squig.link/", "Test"]
        with (
            patch.object(studio, "DATA", self.data),
            patch.object(studio, "operate", return_value="Offline") as op,
        ):
            w = studio.Studio()
            w.worker.wait()
            app.processEvents()
            iem = dict(self.items[0], text=text, photo="icon.svg")
            w.commit([dict(iem, name="Other IEM"), iem], 0)
            w.check_report = {
                "checked": 1,
                "rows": [[iem["name"], "Baseline", row, False]],
            }

            def choose():
                dlg = app.activeModalWidget()
                tree = dlg.findChild(studio.QTreeWidget)
                tree.setCurrentItem(tree.topLevelItem(1).child(0))
                studio.QTimer.singleShot(0, save)
                dlg.accept()

            def save():
                dlg = app.activeModalWidget()
                dlg.result_item = {
                    "name": row[0],
                    "text": text,
                    "source": row[1],
                    "url": row[2],
                }
                dlg.name.setText(dlg.review_name)
                dlg.local.click()

            studio.QTimer.singleShot(0, choose)
            w.show_updates()
            self.assertNotIn("tunings", w.items[0])
            self.assertEqual(w.items[1]["text"], text)
            self.assertEqual(w.curve.active_key, "Squiglink · Reviewer")
            self.assertIn(row[2], w.items[1]["tunings"][0]["text"])
            op.assert_called_once_with("read", None)
            w.close()
