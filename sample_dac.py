"""Synthetic USB state for offline tests. No device dumps are distributed."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import storage
from engine import parse


def sample_state():
    presets = [
        dict(
            parse(f"Preamp: -2 dB\nFilter 1: ON PK Fc {100 + i} Hz Gain 1 dB Q 1"),
            name=f"Bass {i + 1}",
            index=i,
        )
        for i in range(10)
    ]
    return {
        "presets": presets,
        "count": 10,
        "blocks": [[0] * 78 for _ in presets],
        "stored_index": 9,
        "stored_name": "Bass 10",
        "fw": "test",
        "on": True,
        "preview": False,
        "signature": 0,
    }


def sample_backup(test):
    state = sample_state()
    path = Path(test.enterContext(TemporaryDirectory())) / "sample.json"
    path.write_text(json.dumps(state))
    test.enterContext(patch.object(storage, "ORIGINAL", path))
    return state


def synthetic_devices():
    return [
        {
            "name": f"Demo {i}",
            "kind": "IEM" if i % 2 else "Headphones",
            "photo": "icon.svg",
            "text": f"Preamp: {-5.8 if i == 0 else -3.8} dB\n"
            + "\n".join(
                f"Filter {j + 1}: ON {'LSC' if j == 0 else 'PK'} Fc {105 * (j + 1)} Hz Gain {-i - 1} dB Q 1"
                for j in range(10)
            ),
        }
        for i in range(7)
    ]


def seed_library(test):
    import studio

    test.enterContext(patch.object(studio.Studio, "check_firmware"))

    load = studio.load_library
    test.enterContext(
        patch.object(
            studio,
            "load_library",
            side_effect=lambda path: (
                load(path) if path.exists() else synthetic_devices()
            ),
        )
    )
