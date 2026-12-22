"""Keep writable files separate from read-only program resources."""

import os
import sys
from pathlib import Path


def data_dir():
    if sys.platform == "win32":
        return (
            Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData/Local")
            / "DX5 Studio"
        )
    return (
        Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "dx5-studio"
    )


FONT = "Segoe UI" if sys.platform == "win32" else "Noto Sans"
