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
