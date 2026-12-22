import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import photos
import studio
from sample_dac import seed_library


class PhotoTests(unittest.TestCase):
    def setUp(self):
        seed_library(self)
        self.app = studio.QApplication.instance() or studio.QApplication([])
        self.data = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio, "DATA", self.data))
        from PyQt6.QtGui import QImage

        self.images = []
        for color in ("red", "blue", "green"):
            image = QImage(300, 300, QImage.Format.Format_RGB32)
            image.fill(studio.QColor(color))
            path = self.data / f"{color}.png"
            self.assertTrue(image.save(str(path)))
            self.images.append(path)
        self.enterContext(
            patch.object(studio, "operate", side_effect=RuntimeError("offline"))
        )

    def test_model_and_accessories(self):
        self.assertEqual(photos.model("Truthear Hexa  ·  shallow"), "Truthear Hexa")
        self.assertEqual(photos.model("Sony WH-1000XM5 (ANC On)"), "Sony WH-1000XM5")
        self.assertTrue(
            photos.score(
                "Sony WH-1000XM5",
                "Sony WH-1000XM5 Wireless Noise Cancelling Headphones",
            )
        )
        self.assertTrue(photos.score("Sennheiser HD 600", "Sennheiser - HD600"))
        for title in [
            "Sennheiser HD 600 Pro",
            "Sennheiser HD 600S",
            "Sennheiser HD 600 Headphone cable",
            "Sennheiser HD 600 Ear Pads",
            "Sennheiser HD 6000",
            "Sennheiser HD 660",
        ]:
            self.assertFalse(photos.score("Sennheiser HD 600", title))
        self.assertFalse(photos.score("Moondrop Aria", "Moondrop Aria 2"))

    def test_cache_and_coalescing(self):
        manager = photos.Photos(None, self.data)
        results = []
        queue = []
        manager.request = lambda url, limit, callback: queue.append(callback)
        manager.lookup("Sennheiser HD 600", results.append)
        manager.lookup("Sennheiser HD600", results.append)
        self.assertEqual(len(queue), 1)
        product = {
            "title": "Sennheiser HD600",
            "image": "https://cdn.shopify.com/s/files/1/photo.jpg",
        }
        queue.pop()(json.dumps({"resources": {"results": {"products": [product]}}}))
        queue.pop()(self.images[0].read_bytes())
        self.assertEqual(len(results), 2)
        self.assertTrue(Path(results[0]["photo"]).exists())
        manager.lookup("Sennheiser HD 600", results.append)
        self.assertEqual(results[2]["photo"], results[0]["photo"])
        self.assertFalse(queue)

    def test_missing_and_untrusted(self):
        manager = photos.Photos(None, self.data)
        results = []
        manager.request = lambda url, limit, callback: callback(None)
        manager.lookup("Missing Model", results.append)
        self.assertEqual(results, [None])
        product = {"title": "Truthear Hexa", "image": "https://example.com/picture.jpg"}
        self.assertFalse(
            photos.matches(
                json.dumps({"resources": {"results": {"products": [product]}}}),
                "Truthear Hexa",
            )
        )
        self.assertFalse(photos.save_image(b"error page", self.data / "pic.png"))

    def test_reordered_and_manual(self):
        w = studio.Studio()
        w.worker.wait()
        self.app.processEvents()
        self.addCleanup(w.close)
        callbacks = []
        w.photos.lookup = lambda name, callback: callbacks.append(callback)

        def add(name):
            item = dict(w.items[0], photo="icon.svg", name=name, photo_model=name)
            w.import_picture(item, len(w.items))

        add("Truthear Hexa")
        w.reorder(-1)
        callbacks.pop()({"photo": "example.jpg"})
        self.assertEqual(w.item["name"], "Truthear Hexa")
        self.assertEqual(w.item["photo"], "example.jpg")
        add("Model two")
        with patch.object(
            studio.QFileDialog,
            "getOpenFileName",
            return_value=(str(self.images[0]), ""),
        ):
            w.choose_photo()
        manual = w.item["photo"]
        callbacks.pop()({"photo": "example.jpg"})
        self.assertEqual(w.item["photo"], manual)
        add("Model three")
        w.commit(w.items[:-1], 0)
        callbacks.pop()({"photo": "example.jpg"})
        self.assertNotIn("Model three", w.file.read_text())

    def test_picture_chooser(self):
        w = studio.Studio()
        w.worker.wait()
        self.app.processEvents()
        self.addCleanup(w.close)
        w.item["photo"] = str(self.images[0])
        old = w.item.copy()
        first = self.images[1].read_bytes()
        second = self.images[2].read_bytes()
        urls = [
            "//cdn.shopify.com/s/files/1/a.jpg",
            "//cdn.shopify.com/s/files/1/b.jpg",
            "//cdn.shopify.com/s/files/1/c.jpg",
            "https://untrusted.example/image.jpg",
        ]

        def respond(url, limit, callback):
            if "/search/suggest" in url:
                callback(
                    json.dumps(
                        {
                            "resources": {
                                "results": {
                                    "products": [
                                        {
                                            "title": "Demo 0",
                                            "image": urls[0],
                                            "handle": "demo",
                                        }
                                    ]
                                }
                            }
                        }
                    )
                )
            elif url.endswith(".js"):
                callback(json.dumps({"images": urls, "title": "Demo"}))
            else:
                self.assertIn("cdn.shopify.com", url)
                callback(second if "b.jpg" in url else first)

        with (
            patch.object(photos.Photos, "request", side_effect=respond),
            patch.object(photos, "_PREVIEWS", photos.OrderedDict()),
        ):
            dlg = studio.PictureChooser(w, w.item)
            self.assertEqual(len(dlg.images), 3)
            dlg.grid.setCurrentRow(2)
            self.assertTrue(dlg.use.isEnabled())
            dlg.reject()
            self.assertEqual(w.item, old)
            self.assertIsNone(dlg.choice)
            self.assertFalse((self.data / "pictures").exists())

            def choose(dialog):
                dialog.open()
                # Cached catalog, product and image replies each queue a Qt event.
                for _ in range(10):
                    self.app.processEvents()
                    if dialog.grid.count() == 3:
                        break
                self.assertEqual(dialog.grid.count(), 3)
                dialog.grid.setCurrentRow(2)
                self.assertTrue(dialog.use.isEnabled())
                dialog.use.click()
                return dialog.result()

            with patch.object(studio.PictureChooser, "exec", choose):
                w.find_photo()
            self.assertTrue(Path(w.item["photo"]).is_file())
            self.assertEqual(w.item["text"], old["text"])
            self.assertEqual(
                json.loads(w.file.read_text())[0]["photo"], w.item["photo"]
            )
            self.assertTrue(w.item["photo_source"])
            dlg = studio.PictureChooser(w, w.item)
            self.assertEqual(dlg.images[0][-1], w.item["photo"])
            dlg.reject()

    def test_gallery_cancels_late_replies(self):
        queue = []
        found = []
        gal = photos.GallerySearch(
            None, self.data, lambda *args: found.append(args), lambda *args: None
        )
        gal.request = lambda url, limit, callback: queue.append(callback)
        gal.start("Truthear Hexa")
        gal.stop()
        for callback in queue.copy():
            callback(b"{}")
        self.assertEqual(found, [])
