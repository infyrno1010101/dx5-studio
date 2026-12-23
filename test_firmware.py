from queue import SimpleQueue
from unittest import TestCase
from unittest.mock import patch

import firmware


class FirmwareTests(TestCase):
    def test_only_exact_model_and_stable_release_links(self):
        html = """
        <a href="/download/dx5-ii-version-v2-63-firmware-update">
        <a href="/download/dx5-version-v9-99-firmware-update">
        <a href="/download/dx5-ii-version-v3-00-firmware-update-beta">
        <a href="https://other.example/download/dx5-ii-version-v8-00-firmware-update">
        <a href="/download/dx5-ii-version-v2-58-firmware-update">
        """
        release = firmware.latest(html)
        self.assertEqual(release[0], (2, 63))
        self.assertTrue(firmware.newer("v2.59", release))
        for installed in ("2.63", "2.64", "unknown", None, "3.00"):
            self.assertFalse(firmware.newer(installed, release))
        self.assertFalse(firmware.newer("2.00", firmware.latest("no entries")))

    @patch("firmware.requests.get", side_effect=firmware.requests.Timeout)
    def test_offline(self, get):
        q = SimpleQueue()
        firmware.fetch(q)
        self.assertIsNone(q.get_nowait())
        self.assertEqual(get.call_args.args, (firmware.INDEX,))
