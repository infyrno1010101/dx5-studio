import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import app_paths


class DataPaths(TestCase):
    @patch("app_paths.sys.platform", "win32")
    @patch.dict(os.environ, LOCALAPPDATA="Local AppData", XDG_DATA_HOME="unrelated")
    def test_windows(self):
        self.assertEqual(app_paths.data_dir(), Path("Local AppData/DX5 Studio"))

    @patch("app_paths.sys.platform", "linux")
    @patch.dict(os.environ, XDG_DATA_HOME="user data")
    def test_linux(self):
        self.assertEqual(app_paths.data_dir(), Path("user data/dx5-studio"))
