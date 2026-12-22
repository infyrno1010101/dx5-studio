import os
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from engine import parse, response
from response_plot import N, ResponsePlot, fraction, frequency


class PlotTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.plot = ResponsePlot()
        self.plot.resize(582, 228)
        self.plot.show()
        self.addCleanup(self.plot.close)
        self.bands = parse(
            "Preamp: -5 dB\nFilter 1: ON PK Fc 1000 Hz Gain 4 dB Q 1\nFilter 2: OFF PK Fc 300 Hz Gain -4 dB Q 2"
        )["bands_left"]
        self.plot.set_bands(self.bands)

    def test_log_axis_and_response(self):
        plot = self.plot
        r = plot.plot_rect()
        self.assertEqual(plot.index_at(r.topLeft()), 0)
        self.assertEqual(plot.index_at(r.bottomRight()), N - 1)
        self.assertAlmostEqual(frequency(0), 20)
        self.assertAlmostEqual(frequency(N - 1), 20000)
        self.assertAlmostEqual(fraction(frequency(792)), 792 / (N - 1))
        self.assertEqual(plot.values[::5], tuple(response(self.bands)))
        self.assertAlmostEqual(plot.values[plot.peak], 4, places=3)
        self.assertEqual(len(plot.filters), 1)

    def test_probe_and_layers(self):
        p = self.plot
        QTest.mouseClick(
            p, Qt.MouseButton.LeftButton, pos=p.plot_rect().center().toPoint()
        )
        index = p.pin
        self.assertIsNotNone(index)
        p.bands.click()
        p.grab()
        self.assertEqual(len(p.layers), 1)
        p.resize(950, 420)
        p.set_bands([])
        p.grab()
        self.assertEqual(p.pin, index)
        self.assertEqual(p.values[index], 0)
        QTest.keyClick(p, Qt.Key.Key_Escape)
        self.assertIsNone(p.pin)

    def test_depth_changes_only_the_rendering(self):
        plot = self.plot
        plot.pin = 935
        state = (plot.values, plot.peak, plot.pin, plot.plot_rect())
        self.assertTrue(plot.depth.isChecked())
        area = plot.plot_rect().toRect()
        front = plot.grab(area).toImage()
        cache = plot.cache
        plot.grab()
        self.assertIs(plot.cache, cache)
        plot.depth.click()
        flat = plot.grab(area).toImage()
        self.assertNotEqual(front, flat)
        self.assertEqual(state, (plot.values, plot.peak, plot.pin, plot.plot_rect()))
        plot.depth.click()
        self.assertEqual(front, plot.grab(area).toImage())
        plot.set_bands([])
        self.assertIsNone(plot.cache)
        self.assertFalse(plot.grab().isNull())

    def test_compare_saved_filters(self):
        p = self.plot
        sources = {
            name: [dict(self.bands[0], gain_db=gain)]
            for name, gain in [("V", 11), ("U", 2), ("W", -5), ("Original", 4)]
        }
        p.pin = 999
        for name, bands in sources.items():
            p.set_bands(bands, sources, name)
            self.assertTrue(p.compare.isVisible())
            if not p.compare.isChecked():
                p.compare.click()
            front = p.grab().toImage()
            self.assertEqual(list(p.curves), ["Original", "V", "U", "W"])
            for key, filters in sources.items():
                self.assertEqual(p.curves[key], tuple(response(filters, N)))
            self.assertIs(p.curves[name], p.values)
            p.depth.click()
            self.assertNotEqual(front, p.grab().toImage())
            p.depth.click()
            self.assertEqual(p.pin, 999)
        p.bands.click()
        self.assertFalse(p.compare.isChecked())
        p.compare.click()
        self.assertFalse(p.bands.isChecked())
        p.set_bands(sources["U"], {"Original": [], "U": sources["U"]}, "U")
        p.grab()
        self.assertEqual(list(p.curves), ["Original", "U"])
        p.set_bands(self.bands)
        self.assertFalse(p.compare.isVisible())
        self.assertFalse(p.compare.isChecked())
        self.assertEqual(p.curves, {})

    def test_legend_clicks_only_change_visibility(self):
        p = self.plot
        sources = {
            key: [dict(self.bands[0], gain_db=g)]
            for key, g in zip(("Original", "V", "U", "W"), (4, 10, -2, -5))
        }
        p.set_bands(sources["Original"], sources, "Original")
        p.pin = 976
        p.compare.click()
        area = p.plot_rect().toRect()
        initial = p.grab(area).toImage()

        def toggle(key):
            button = p.legend[key]
            self.assertTrue(button.isVisible())
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)

        toggle("Original")
        toggle("U")
        self.assertEqual(p.visible_keys, ("V", "W"))
        self.assertEqual(p.lead, "V")
        self.assertEqual(p.active_key, "Original")
        self.assertEqual(p.pin, 976)
        self.assertNotEqual(initial, p.grab(area).toImage())
        toggle("W")
        self.assertFalse(p.legend["V"].isEnabled())
        self.assertEqual(p.visible_keys, ("V",))
        p.bands.click()
        self.assertTrue(all(b.isHidden() for b in p.legend.values()))
        p.compare.click()
        for key in ("Original", "U", "W"):
            toggle(key)
        self.assertEqual(initial, p.grab(area).toImage())
        p.resize(900, 350)
        toggle("V")
        p.set_bands(sources["V"], sources, "V")
        self.assertEqual(p.visible_keys, ("Original", "U", "W"))
        self.assertEqual(p.lead, "Original")
        self.assertEqual(p.pin, 976)
        self.assertFalse(p.grab().isNull())
        self.assertEqual(p.legend["W"].geometry().right() + 1, p.plot_rect().right())

    def test_multiple_autoeq_curves(self):
        p = self.plot
        names = (
            "Original",
            "V",
            "U",
            "W",
            "AutoEQ · One",
            "AutoEQ · Two",
            "AutoEQ · One 2",
            "Squiglink · One",
        )
        sources = {
            key: [dict(self.bands[0], gain_db=i - 3)] for i, key in enumerate(names)
        }
        p.set_bands(sources["U"], sources, "U")
        p.compare.click()
        p.pin = 777
        p.grab()
        self.assertEqual(p.visible_keys, names)
        self.assertEqual(len(set(p.colors.values())), 8)
        self.assertEqual(p.source_labels[-1], "Squiglink")
        cache = p.curves
        for width in (550, 950):
            p.resize(width, 380)
            p.grab()
            for i, key in enumerate(names):
                button = p.legend[key]
                self.assertTrue(button.isVisible())
                self.assertLess(button.geometry().bottom(), p.plot_rect().top())
                for other in names[:i]:
                    self.assertFalse(
                        button.geometry().intersects(p.legend[other].geometry())
                    )
                QTest.mouseClick(button, Qt.MouseButton.LeftButton)
                self.assertEqual(p.visible_keys, tuple(k for k in names if k != key))
                button.click()
        for key in names[:4]:
            p.legend[key].click()
        p.set_bands(sources[names[-1]], sources, names[-1])
        p.grab()
        self.assertIs(p.curves, cache)
        self.assertEqual(p.visible_keys, names[4:])
        self.assertEqual(p.pin, 777)
        self.assertEqual(p.lead, names[-1])
        p.set_bands(sources["V"], dict(list(sources.items())[:4]), "V")
        p.grab()
        self.assertEqual(p.visible_keys, names[:4])
        self.assertEqual(p.extra_rows, 0)
