import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import storage as st
from engine import parse
from sample_dac import sample_backup


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.state = sample_backup(self)
        self.slots = self.state["presets"]
        self.replacement = dict(
            parse("Preamp: -4 dB\nFilter 1: ON PK Fc 200 Hz Gain 1 dB Q 1"),
            name="Demo A",
        )
        self.d = MagicMock()
        self.d.current_config_index.return_value = 9

    def test_validation(self):
        self.assertEqual(len(st.load_backup(st.ORIGINAL)), 10)
        st.validate(self.replacement)
        for bad in [
            dict(self.replacement, name="A" * 15),
            dict(self.replacement, preamp_right=4),
            dict(self.replacement, bands_left=[]),
        ]:
            with self.assertRaises(RuntimeError):
                st.validate(bad)

    @patch("storage.read")
    def test_stale(self, read):
        read.return_value = self.state
        with self.assertRaisesRegex(RuntimeError, "Destination changed"):
            st.replace(self.d, dict(self.slots[1], name="Stale"), self.replacement)
        self.d.send.assert_not_called()

    @patch(
        "storage.preview_state", return_value={"preview_active": True, "local_index": 1}
    )
    def test_preview(self, _):
        with self.assertRaises(RuntimeError):
            st.program(self.d, 1, self.replacement)
        self.d.send.assert_not_called()

    @patch("storage.read")
    @patch("storage.read_preset_blocks")
    @patch("storage.settings")
    @patch("storage.guard")
    @patch("storage.select")
    @patch("storage.mute")
    @patch("storage.program")
    def test_recovery(self, program, mute, select, guard, settings, blocks, read):
        read.return_value = self.state
        blocks.return_value = (self.state, self.state["blocks"])
        settings.side_effect = [{"muted": False, "powered": True}, {"muted": True}]
        program.side_effect = [RuntimeError("Dropped write"), None]
        self.d.current_config_index.return_value = 1
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError, "Original slot restored"):
                st.replace(self.d, self.slots[1], self.replacement, Path(folder))
            self.assertEqual(
                st.load_backup(next(Path(folder).glob("*.json"))), self.slots
            )
        program.assert_called_with(self.d, 1, self.slots[1])
        select.assert_called_with(self.d, 9)
        mute.assert_called_with(self.d, False)
