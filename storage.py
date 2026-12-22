"""Verified single-slot edits. Never delete or renumber device entries."""

import json
import os
import time
from datetime import datetime
from pathlib import Path

from dx5ii import PT_WRITE, Band, Dx5ii, encode_field, rename_preset
from dx5ii.bands import live_words
from dx5ii.constants import BAND_TYPE_IDS
from dx5ii.peq import presets_equal, read_preset_blocks
from dx5ii.preview import preview_state

from engine import read

BACKUPS = (
    Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local/share"))
    / "dx5-studio"
    / "backups"
)
ORIGINAL = BACKUPS / "original.json"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def slot_name(text):
    return text.strip().encode()[:14].decode(errors="ignore").strip()


def validate(profile):
    require(isinstance(profile, dict), "Invalid profile.")
    name = profile.get("name")
    require(
        isinstance(name, str)
        and name
        and name.isprintable()
        and slot_name(name) == name,
        "Use a printable slot name up to 14 UTF-8 bytes.",
    )
    for side in ("left", "right"):
        pre = profile.get("preamp_" + side)
        require(
            type(pre) in (float, int) and -12 <= pre <= 0 and pre == round(pre, 1),
            "Unsupported preamp.",
        )
        require(
            isinstance(profile.get("enabled_" + side, True), bool),
            "Invalid channel flag.",
        )
        bands = profile.get("bands_" + side)
        require(
            isinstance(bands, list) and 1 <= len(bands) <= 11,
            "Expected 1–11 device bands.",
        )
        for b in bands:
            require(
                isinstance(b, dict)
                and set(b) == {"enabled", "type", "freq_hz", "gain_db", "q"}
                and isinstance(b["enabled"], bool)
                and isinstance(b["type"], str)
                and b["type"] in BAND_TYPE_IDS
                and all(
                    type(b[k]) in (float, int) and -20000 <= b[k] <= 20000
                    for k in ("freq_hz", "gain_db", "q")
                )
                and Band(**b).as_dict() == b,
                "Unsupported filter settings.",
            )


def load_backup(path):
    data = json.loads(Path(path).read_text())
    require(
        isinstance(data, dict)
        and isinstance(data.get("presets"), list)
        and 1 <= len(data["presets"]) <= 100,
        "Choose a DX5 Studio JSON backup.",
    )
    for i, p in enumerate(data["presets"]):
        validate(p)
        require(p.get("index") == i, "Missing or out-of-order slot.")
    return data["presets"]


def archive(d, state, folder):
    records, blocks = read_preset_blocks(d)
    require(
        records["presets"] == state["presets"]
        and len(blocks) == len(records["presets"])
        and all(len(w) == 78 for w in blocks),
        "DAC changed or read incomplete. Refresh and retry.",
    )
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / datetime.now().strftime("DX5-II-%Y%m%d-%H%M%S-%f.json")
    data = dict(state, blocks=blocks)
    with path.open("x") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    require(json.loads(path.read_text()) == data, "Backup verification failed.")
    return path


def settings(d):
    return d.snapshot(include_configs=False, light=True)["settings"] or {}


def mute(d, value):
    for cmd, data, total, cur in encode_field("mute", value, None):
        d.send(cmd, data, PT_WRITE, total, cur)
    time.sleep(0.12)
    require(
        settings(d).get("muted") is value, "Mute change not confirmed. Check the DAC."
    )


def select(d, index):
    require(d.set_config_index(index) == index, "Could not select the requested slot.")
    time.sleep(0.1)
    guard(d, index)


def guard(d, index):
    p = preview_state(d)
    require(
        p.get("preview_active") is False and p.get("local_index") == index,
        "Slot or preview changed. Stopped writing.",
    )


def same(a, b):
    return a["name"] == b["name"] and presets_equal(a, b, tolerance=0.001)


def program(d, index, p):
    validate(p)
    guard(d, index)
    require(settings(d).get("muted") is True, "Mute not confirmed.")
    for i, (cmd, value) in enumerate(live_words(p)):
        if i % 20 == 0:
            guard(d, index)
        d.send(cmd, value & 0xFFFFFFFF, PT_WRITE)
        if i % 10 == 9:
            time.sleep(0.025)
    time.sleep(0.25)
    saved = read(d)["presets"][index]
    require(presets_equal(saved, p, tolerance=0.001), "Filter verification failed.")
    if saved["name"] != p["name"]:
        guard(d, index)
        rename_preset(d, index, p["name"])
        time.sleep(0.18)
    require(
        same(read(d)["presets"][index], p), "Slot name or filter verification failed."
    )


def replace(d, expected, replacement, folder=BACKUPS):
    validate(replacement)
    validate(expected)
    state = read(d)
    prior = state["stored_index"]
    index = expected["index"]
    slots = state["presets"]
    require(
        not state["preview"] and prior in range(len(slots)),
        "Select a saved slot to exit preview before managing slots.",
    )
    require(
        index in range(len(slots)) and same(slots[index], expected),
        "Destination changed. Refresh the DAC first.",
    )
    require(
        not any(
            x["index"] != index
            and x["name"].casefold() == replacement["name"].casefold()
            for x in slots
        ),
        "Choose a unique slot name.",
    )
    if same(slots[index], replacement):
        return state
    backup = archive(d, state, folder)
    before = settings(d)
    require(
        isinstance(before.get("muted"), bool) and before.get("powered") is True,
        "Cannot confirm DAC power or mute.",
    )
    guard(d, prior)
    attempted = False
    restored = False
    try:
        if not before["muted"]:
            mute(d, True)
        if prior != index:
            select(d, index)
        attempted = True
        program(d, index, replacement)
    except Exception as exc:
        if attempted:
            try:
                program(d, index, slots[index])
                restored = True
            except Exception as recovery:
                raise RuntimeError(
                    f"{exc} Automatic rollback failed ({recovery}). Check the DAC. Backup at {backup}"
                ) from recovery
        raise RuntimeError(
            f"{exc} "
            + ("Original slot restored. " if restored else "")
            + f"Backup at {backup}"
        ) from exc
    finally:
        if d.current_config_index() != prior:
            select(d, prior)
        after = read(d)
        require(
            after["stored_index"] == prior
            and not after["preview"]
            and after["on"] == state["on"],
            "Playback changed. Check mute and PEQ on the DAC.",
        )
        require(
            len(after["presets"]) == len(slots)
            and all(
                same(a, b)
                for i, (a, b) in enumerate(zip(slots, after["presets"]))
                if i != index
            ),
            "Other slots changed. Check DAC and backup.",
        )
        if (
            prior != index
            or not attempted
            or restored
            or same(after["presets"][index], replacement)
        ):
            now = settings(d)
            require(
                all(
                    now.get(k) == before.get(k)
                    for k in ("volume_raw", "output", "input", "high_gain")
                ),
                "Audio settings changed. Check mute on the DAC.",
            )
            if not before["muted"] and now.get("muted") is True:
                mute(d, False)
    require(same(after["presets"][index], replacement), "Final slot readback failed.")
    return after


def save(target):
    with Dx5ii() as d:
        return replace(d, *target)
