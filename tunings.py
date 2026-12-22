"""Local tuning variations and opt-in sound targets."""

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
