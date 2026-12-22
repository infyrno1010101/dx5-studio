"""Local tuning variations and opt-in sound targets."""

import re
from functools import lru_cache

from engine import parse, response

SHAPES = {
    "Balanced": "Follow the reference with no extra emphasis.",
    "V-shaped": "Strong bass and crisp highs with vocals farther back.",
    "U-shaped": "Gently lift bass and sparkle around the vocals.",
    "W-shaped": "Bring out bass, voices and highs with dips between them.",
    "Warm": "Add bass weight and soften the top end.",
    "Vocal": "Bring voices forward and reduce bass emphasis.",
    "Bright": "Lift cymbals and upper harmonics.",
    "Relaxed": "Soften treble and upper mids for a gentler sound.",
}


def target(f, shape):
    import numpy as np

    # dB offsets from the device's reference, interpolated on a log axis.
    hz = [20, 80, 160, 400, 1000, 2200, 3100, 5300, 7500, 10000, 16000]
    values = {
        "Balanced": [0] * 11,
        "V-shaped": [4, 4, 2, -0.7, -1.6, -1.4, -0.5, 4.4, 4.5, 2, 0],
        "U-shaped": [2, 2, 1, 0, -0.6, -0.5, 0, 2.5, 2.5, 1, 0],
        "W-shaped": [3.2, 3.2, 1, -2.4, 2.8, 0, -2.8, 3.2, 3.5, 1, 0],
        "Warm": [3.4, 3, 2.5, 1, 0, -0.4, -0.8, -1.3, -1.4, -1, -1],
        "Vocal": [-1.5, -1.5, -1, 0, 2, 2, 1, 0, -1, -1, 0],
        "Bright": [-1, -1, -0.5, 0, 0, 0.5, 1, 3, 3, 1, 0],
        "Relaxed": [0.7, 0.7, 0.5, 0, 0, -1, -2, -3, -3, -2, -1],
    }
    return np.interp(np.log(f), np.log(hz), values[shape])


def variants(item):
    yield item
    for v in item.get("tunings", []):
        yield dict(item, **v)


def selected(item):
    return list(variants(item))[item.get("selected", 0)]


def title(item):
    return item.get("tuning", "Original")


def unique(item, base):
    existing = {title(x).casefold() for x in variants(item)}
    name = base
    i = 2
    while name.casefold() in existing:
        name = f"{base} {i}"
        i += 1
    return name


def append(item, variant):
    name = variant["tuning"].strip()
    if not name or unique(item, name) != name:
        raise ValueError("Choose a different tuning name.")
    parse(variant["text"])
    extra = [*item.get("tunings", []), dict(variant, tuning=name)]
    return dict(item, tunings=extra, selected=len(extra))


def generate(item, shape, bass, progress, cancelled):
    import numpy as np

    from tuning.fitter import biquad, optimize

    progress("Fitting ten filters and checking headroom…")
    f = np.geomspace(20, 16000, 481)
    measured = item.get("relative")
    if measured is None:
        # With no acoustic data the user's original PEQ is the baseline.
        measured = [-v for v in response(parse(item["text"])["bands_left"])]
    old = np.interp(
        np.log(f), np.linspace(np.log(20), np.log(20000), len(measured)), measured
    )
    if not np.all(np.isfinite(old)):
        raise ValueError("Invalid source measurement.")
    goal = target(f, shape) + biquad(f, 105, bass, 0.7, "LSC")
    if cancelled():
        return None
    text, table, peak = optimize(f, old, goal, True)
    parse(text)
    return (
        {"tuning": shape, "text": text, "signature": shape, "trim": bass},
        table,
        peak,
    )


@lru_cache(maxsize=128)
def preamp_check(text):
    """Check the preferred interval separately from the hard import limits."""
    from tuning.fitter import peak_gain, recommended_preamp

    profile = parse(text)
    pre = profile["preamp_left"]
    bands = [
        (
            {"LS": "LSC", "HS": "HSC", "PK": "PK"}[b["type"]],
            b["freq_hz"],
            b["gain_db"],
            b["q"],
        )
        for b in profile["bands_left"]
        if b["enabled"]
    ]
    peak = peak_gain(bands) if bands else 0.0
    target = recommended_preamp(peak)
    margin = -pre - peak
    issues = []
    if not -8 <= pre <= -1:
        issues.append("Outside preferred −8 to −1 dB")
    if margin < 1 - 1e-7:
        issues.append(
            f"Low headroom • use {target:.1f} dB"
            if target >= -12
            else "Low headroom • reduce filter boosts"
        )
    return margin, target, " • ".join(issues)


def autoeq_variant(item, text, source, url):
    """Keep the downloaded filters and reserve at least 1 dB of headroom."""
    profile = parse(text)
    if any(
        v["text"].strip() and parse(v["text"])["bands_left"] == profile["bands_left"]
        for v in variants(item)
    ):
        raise ValueError("These filters already exist on this device.")
    _, target, _ = preamp_check(text)
    old = profile["preamp_left"]
    pre = min(old, target)
    if pre < -12:
        raise ValueError(
            "The filters need more than 12 dB of attenuation. Reduce the boosts first."
        )
    adjusted = re.sub(
        r"(?im)^[ \t]*Preamp:[^\n]*", f"Preamp: {pre:.1f} dB", text, count=1
    )
    if parse(adjusted)["preamp_left"] != pre:
        raise ValueError("Could not verify the new preamp.")
    note = f"# AutoEq {source} | source preamp {old:.1f} dB\n# {url}\n"
    return {
        "tuning": unique(item, f"AutoEQ · {source}"[:44]),
        "signature": "AutoEq",
        "text": note + adjusted,
    }
