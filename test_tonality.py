import unittest

import tonality


class TuningTests(unittest.TestCase):
    def test_shapes(self):
        for y, shape in [
            ([5, 4, 0, 0, 0, 5], "V-shaped"),
            ([2, 2, 0, 0, 0, 2], "U-shaped"),
            ([3, 3, -2, 3, -2, 3], "W-shaped"),
            ([0] * 6, "Balanced"),
            ([5, 5, 0, 0, 0, -3], "Bass-heavy"),
            ([0, 0, 0, 0, 0, 3], "Bright"),
        ]:
            self.assertEqual(tonality.describe(y)[0], shape)
            self.assertEqual(tonality.describe([n + 80 for n in y])[0], shape)

    def test_autoeq_csv(self):
        text = "frequency,error\n" + "\n".join(
            f"{f},{2 if f < 180 or f > 4200 else 0}" for f in tonality.GRID
        )
        self.assertEqual(tonality.describe(tonality.autoeq(text))[0], "U-shaped")
        self.assertIsNone(tonality.autoeq("frequency,error\n20,2"))

    def test_changes_and_fallback(self):
        from sample_dac import synthetic_devices

        for device in synthetic_devices():
            item = {"text": device["text"], "stock": [0.0] * 6}
            rows = tonality.summary(item)
            self.assertEqual([r[0] for r in rows], ["Stock", "With PEQ"])
            self.assertEqual(tonality.summary({"text": item["text"]})[0][0], "EQ only")
            self.assertEqual(
                tonality.summary(
                    dict(item, text="Preamp: 0 dB\n" + item["text"].split("\n", 1)[1])
                ),
                rows,
            )
