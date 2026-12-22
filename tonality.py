"""Estimated tonal balance relative to the profile's reference target."""

import csv
import math
from bisect import bisect_left
from functools import lru_cache
from itertools import pairwise

from engine import ROOT, parse, response

RANGES = ((35, 80), (80, 180), (220, 650), (800, 1700), (2000, 3800), (4500, 8500))
GRID = [20 * 1000 ** (i / 360) for i in range(361)]
GUIDE = """These labels describe broad differences from a reference target. They are estimates. Fit, ear tips, volume and individual hearing can change the result.

V-shaped   •   Strong bass and treble pull attention away from vocals.
U-shaped   •   A gentler lift at both ends leaves more room for voices.
W-shaped   •   Bass, central mids and treble stand out with dips in between.
Warm   •   Bass and lower notes have more weight.
Bright   •   Cymbals and consonants stand out.
Mid-forward   •   Voices and guitars take the lead.
Balanced   •   Broad bands stay close to the reference.

Stock uses measured response relative to the target. With PEQ adds the modeled filter response before preamp. EQ only describes what filters change when there is no measurement. We compare six frequency ranges from 35 Hz to 8.5 kHz and ignore overall volume. Labels describe the selected profile even when another slot is playing."""


def bands(values):
    return [
        round(
            sum(values[bisect_left(GRID, a) : bisect_left(GRID, b)])
            / (bisect_left(GRID, b) - bisect_left(GRID, a)),
            2,
        )
        for a, b in RANGES
    ]


def relative(freq, delta):
    if (
        len(freq) < 40
        or freq[0] > 35
        or freq[-1] < 8500
        or any(b <= a for a, b in pairwise(freq))
        or not all(math.isfinite(x) for x in freq + delta)
    ):
        return None

    def interpolate(hz):
        i = bisect_left(freq, hz)
        if i == 0:
            return delta[0]
        if i == len(freq):
            return delta[-1]
        return delta[i - 1] + (delta[i] - delta[i - 1]) * (hz - freq[i - 1]) / (
            freq[i] - freq[i - 1]
        )

    return [round(interpolate(hz), 4) for hz in GRID]


def sample(freq, delta):
    data = relative(freq, delta)
    return bands(data) if data else None


def autoeq_curve(text):
    rows = list(csv.DictReader(text.splitlines()))
    return relative(
        [float(row["frequency"]) for row in rows], [float(row["error"]) for row in rows]
    )


def autoeq(text):
    data = autoeq_curve(text)
    return bands(data) if data else None


def squig_curve(table):
    from tuning.fitter import biquad

    f = table[:, 0]
    import numpy as np

    target = np.loadtxt(ROOT / "assets/AutoEq-in-ear.csv", skiprows=1, delimiter=",")
    goal = np.interp(f, *target.T) + biquad(f, 105, 8, 0.7, "LSC")
    delta = table[:, 1] - goal + np.interp(1000, f, goal)
    return relative(f.tolist(), delta.tolist())


def describe(v):
    sub, punch, low, voice, upper, high = v
    mids = (low + voice + upper) / 3
    bass = (sub + punch) / 2 - mids
    treble = high - mids
    if min((sub + punch) / 2 - low, voice - low, voice - upper, high - upper) >= 2:
        return "W-shaped", "Bass hits, voices and cymbals each stand out."
    if min(bass, treble) >= 3:
        return "V-shaped", "Strong bass and crisp highs put vocals farther back."
    if min(bass, treble) >= 1.25:
        return "U-shaped", "A little extra bass and sparkle frame the vocals."
    if bass <= -1.5 and treble <= -1.5:
        return "Mid-forward", "Vocals and guitars stand out over bass and cymbals."
    if bass >= 3.5 and treble <= -2:
        return "Bass-heavy", "Deep, full bass leads. Voices and cymbals sound softer."
    if bass >= 3.5:
        return "Bass-heavy", "Bass lines and kick drums take the lead."
    if bass >= 1.5:
        if sub - punch > 2:
            return "Deep bass", "Low rumble stands out more than kick drum impact."
        if upper - voice < -2:
            return "Warm", "Full bass with softer vocals and less bite."
        return "Warm", "Extra weight in bass lines and lower notes."
    if treble >= 2:
        return "Bright", "Cymbal shimmer and consonants are more prominent."
    if treble <= -1.75:
        return (
            "Relaxed",
            "Cymbals sound softer and sharp consonants are less prominent.",
        )
    if upper - voice >= 2:
        return "Forward", "Vocals and guitar attacks have more presence."
    if upper - voice <= -1.75:
        return "Smooth", "Voices have softer edges and guitars have less bite."
    if bass <= -1.5:
        return "Lean", "Lighter bass leaves more space for voices."
    return "Balanced", "Bass, voices and highs stay close to the reference."


@lru_cache(maxsize=256)
def correction(text):
    return bands(list(response(parse(text)["bands_left"])))


def summary(item):
    stock = item.get("stock")
    text = item.get("text", "").strip()
    if stock:
        label, plain = describe(stock)
        rows = [("Stock", label, plain)]
        if text:
            eq = correction(text)
            shape, expected = describe([a + b for a, b in zip(stock, eq)])
            center = (eq[2] + eq[3]) / 2
            shifts = [
                ((eq[0] + eq[1]) / 2 - center, "fuller bass", "lighter bass"),
                (eq[4] - center, "more prominent vocals", "softer vocals"),
                (eq[5] - center, "brighter cymbals", "softer cymbals"),
            ]
            changes = [
                up if diff > 0 else down
                for diff, up, down in sorted(shifts, key=lambda x: -abs(x[0]))
                if abs(diff) >= 1.15
            ]
            if changes:
                expected = " and ".join(changes[:2]).capitalize() + " than stock."
            elif shape == label:
                expected = "Similar overall balance with smaller changes in tone."
            rows.append(("With PEQ", shape, expected))
        return rows
    if text:
        v = correction(text)
        label, _ = describe(v)
        mid = sum(v[2:5]) / 3
        changes = []
        for name, d in (("bass", sum(v[:2]) / 2 - mid), ("treble", v[5] - mid)):
            if abs(d) >= 1:
                changes.append(("more " if d > 0 else "less ") + name)
        effect = (
            " and ".join(changes).capitalize() + " relative to mids."
            if changes
            else "Small shifts in the overall balance."
        )
        return [("EQ only", label, effect)]
    return []


def display(rows):
    return "\n".join(
        f"{stage}   ·   {shape}    —    {desc}" for stage, shape, desc in rows
    )
