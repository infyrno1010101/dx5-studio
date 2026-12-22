import cmath
import json
import math
import re
import time
from pathlib import Path

from dx5ii import PT_WRITE, Band, Dx5ii, encode_field, read_presets
from dx5ii.bands import live_words
from dx5ii.peq import presets_equal
from dx5ii.preview import _fnv1a, _meta, _write_meta, leave_preview, preview_state

ROOT = Path(__file__).resolve().parent
NUMBER = r"([+-]?\d+(?:\.\d+)?)"


def parse(txt):
    pre = None
    bands = []
    for line in txt.splitlines():
        line = line.partition("#")[0].strip()
        if not line:
            continue
        m = re.fullmatch(rf"Preamp:\s*{NUMBER}\s*dB", line, re.IGNORECASE)
        if m and pre is None:
            pre = float(m[1])
            if not -12 <= pre <= 0 or round(pre, 1) != pre:
                raise ValueError("Use a preamp from −12 to 0 dB in 0.1 dB steps.")
            continue
        m = re.fullmatch(
            rf"Filter\s*\d*:\s*(ON|OFF)\s+(PK|LSC?|HSC?)\s+Fc\s+{NUMBER}\s*Hz\s+Gain\s+{NUMBER}\s*dB\s+Q\s+{NUMBER}",
            line,
            re.IGNORECASE,
        )
        if not m:
            raise ValueError(
                "Expected stereo APO text with PK, LS or HS filters. Check line\n"
                + line[:130]
            )
        f, g, q = map(float, m.groups()[2:])
        b = Band(m[1].upper() == "ON", m[2].upper()[:2], g, f, q)
        if (f, g, q) != (b.freq_hz, b.gain_db, b.q):
            raise ValueError(
                "Use whole Hz (20–20000), ±12 dB (one decimal) and Q 0.1–15 (four decimals)."
            )
        bands.append(b.as_dict())
    if pre is None or not 1 <= len(bands) <= 10:
        raise ValueError("Include a preamp and 1–10 filters.")
    return {
        "preamp_left": pre,
        "preamp_right": pre,
        "bands_left": bands,
        "bands_right": bands,
    }


def match(p, slots):
    return next((x for x in slots if presets_equal(x, p, tolerance=0.001)), None)


def response(bands, count=361):
    # RBJ biquad coefficients at 48 kHz, Q parameterization for shelves.
    coeffs = []
    for b in bands:
        if not b["enabled"]:
            continue
        a = 10 ** (b["gain_db"] / 40)
        w = math.tau * b["freq_hz"] / 48000
        c = math.cos(w)
        alpha = math.sin(w) / (2 * b["q"])
        if b["type"] == "PK":
            coeffs.append(
                (
                    1 + alpha * a,
                    -2 * c,
                    1 - alpha * a,
                    1 + alpha / a,
                    -2 * c,
                    1 - alpha / a,
                )
            )
        else:
            s = 1 if b["type"] == "LS" else -1
            u, v, t = a + 1, a - 1, 2 * math.sqrt(a) * alpha
            coeffs.append(
                (
                    a * (u - s * v * c + t),
                    2 * s * a * (v - s * u * c),
                    a * (u - s * v * c - t),
                    u + s * v * c + t,
                    -2 * s * (v + s * u * c),
                    u + s * v * c - t,
                )
            )
    for i in range(count):
        z = cmath.exp(-1j * math.tau * 20 * 1000 ** (i / (count - 1)) / 48000)
        yield sum(
            20 * math.log10(abs((b + c * z + d * z * z) / (e + f * z + g * z * z)))
            for b, c, d, e, f, g in coeffs
        )


def read(d):
    s = d.snapshot(include_configs=False)
    p = read_presets(d)
    if not p["presets"] or p["count"] != len(p["presets"]) or not s["peq"]:
        raise RuntimeError(
            "Incomplete DAC read. Close other DX5 controllers and refresh."
        )
    return dict(
        p,
        fw=s["device"]["firmware"],
        on=s["pushed"].get("peq_enabled"),
        preview=s["peq"]["preview_active"],
        signature=s["peq"]["config_hash"],
    )


def signature(profile):
    return _fnv1a(json.dumps(profile, sort_keys=True))


def audition(d, profile, index):
    # Confirm the scratch buffer before any live parameters can reach a saved slot.
    if index is None or d.current_config_index() != index:
        raise RuntimeError("Preset changed. Refresh and retry.")
    token = signature(profile)
    meta = (_meta(True, 2, index), _fnv1a("audition"), token)
    _write_meta(d, *meta)
    time.sleep(0.08)

    def check():
        p = preview_state(d)
        if not (
            p.get("preview_active") and p["source"] == 2 and p["config_hash"] == token
        ):
            raise RuntimeError(
                "DAC did not confirm preview mode. Refresh to check playback."
            )

    check()
    for i, (cmd, value) in enumerate(live_words(profile)):
        d.send(cmd, value & 0xFFFFFFFF, PT_WRITE)
        if i % 10 == 9:
            time.sleep(0.02)
    time.sleep(0.05)
    _write_meta(d, *meta)
    time.sleep(0.06)
    check()


def operate(action="read", target=None):
    with Dx5ii() as d:
        state = read(d)
        if action == "read":
            return state
        if action == "slot":
            if not any(
                x["index"] == target["index"]
                and x["name"] == target["name"]
                and presets_equal(x, target, tolerance=0.001)
                for x in state["presets"]
            ):
                raise RuntimeError("Saved preset changed. Refresh first.")
            if state["preview"] and leave_preview(d).get("preview_active") is not False:
                raise RuntimeError("Could not exit preview.")
            if d.set_config_index(target["index"]) != target["index"]:
                raise RuntimeError("Switch was not confirmed.")
        elif action == "preview":
            audition(d, target, state["stored_index"])
        elif action != "toggle":
            raise ValueError(action)
        enabled = target if action == "toggle" else True
        if action == "toggle" or state["on"] is not True or action == "slot":
            for cmd, data, total, cur in encode_field("peq", enabled, None):
                d.send(cmd, data, PT_WRITE, total, cur)
            time.sleep(0.12)
        after = read(d)
        if (
            after["on"] != enabled
            or action == "slot"
            and (after["preview"] or after["stored_index"] != target["index"])
            or action == "preview"
            and (not after["preview"] or after["signature"] != signature(target))
        ):
            raise RuntimeError("Playback was not confirmed. Refresh to check the DAC.")
        return after
