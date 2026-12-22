from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares


def biquad(f, fc, gain, q, kind="PK", rate=48000):
    z = np.exp(-2j * np.pi * f / rate)
    a = 10 ** (gain / 40)
    w = 2 * np.pi * fc / rate
    c = np.cos(w)
    alpha = np.sin(w) / (2 * q)
    if kind == "PK":
        b0, b1, b2, a0, a1, a2 = (
            1 + alpha * a,
            -2 * c,
            1 - alpha * a,
            1 + alpha / a,
            -2 * c,
            1 - alpha / a,
        )
    else:
        s = 1 if kind == "LSC" else -1
        u, v, t = a + 1, a - 1, 2 * np.sqrt(a) * alpha
        b0, b1, b2, a0, a1, a2 = (
            a * (u - s * v * c + t),
            2 * s * a * (v - s * u * c),
            a * (u - s * v * c - t),
            u + s * v * c + t,
            -2 * s * (v + s * u * c),
            u + s * v * c - t,
        )
    return 20 * np.log10(abs((b0 + b1 * z + b2 * z * z) / (a0 + a1 * z + a2 * z * z)))


DEFAULT_TARGET = Path(__file__).resolve().parents[1] / "assets/AutoEq-in-ear.csv"


def stereo_response(channels):
    f = np.geomspace(20, 16000, 481)
    if len(channels) != 2:
        raise ValueError("Expected stereo measurements.")
    traces = []
    for raw in channels:
        if (
            raw.ndim != 2
            or raw.shape[1] < 2
            or len(raw) < 60
            or not np.all(np.isfinite(raw[:, :2]))
            or np.any(np.diff(raw[:, 0]) <= 0)
            or raw[0, 0] <= 0
            or raw[0, 0] > 21
            or raw[-1, 0] < 15500
        ):
            raise ValueError(
                "Incomplete response. Choose another measurement covering 20 Hz to 16 kHz."
            )
        hz = raw[:, 0]
        if np.max(np.diff(np.log2(np.clip(hz, 20, 16000)))) > 0.35:
            raise ValueError("Frequency samples too sparse for this fit.")
        trace = np.interp(np.log(f), np.log(hz), raw[:, 1])
        if not 2 < np.ptp(trace) < 80:
            raise ValueError("Unusable SPL range in the measurement.")
        traces.append(trace)
    if np.median(np.abs(traces[0] - traces[1])) > 6:
        raise ValueError("Left and right levels diverge. Try a different sample.")
    measured = np.mean(traces, axis=0)
    measured -= np.interp(1000, f, measured)
    return f, measured


def fit(
    channels,
    bass=8,
    target_path=DEFAULT_TARGET,
    shape="Balanced",
):
    """Fit two raw (Hz, SPL) arrays using the shared DX5 stereo EQ."""
    if not 0 <= bass <= 12:
        raise ValueError("Expected a 0–12 dB target shelf.")
    f, measured = stereo_response(channels)
    target = np.loadtxt(target_path, skiprows=1, delimiter=",")
    goal = np.interp(f, *target.T) + biquad(f, 105, bass, 0.7, "LSC")
    goal -= np.interp(1000, f, goal)
    if shape != "Balanced":
        from tunings import target as offset

        goal += offset(f, shape)
    return optimize(f, measured, goal, shape != "Balanced")


def peak_gain(bands):
    """Maximum combined boost of rounded filters across supported playback rates."""
    dense = np.geomspace(10, 20000, 40000)
    return max(
        float(
            np.max(sum(biquad(dense, fc, g, q, kind, rate) for kind, fc, g, q in bands))
        )
        for rate in (44100, 48000, 88200, 96000, 176400, 192000)
    )


def recommended_preamp(peak):
    return min(-1.0, -float(np.ceil(10 * peak)) / 10 - 1)


def optimize(f, measured, goal, shaped):
    # Smooth increasingly in the treble where insertion depth shifts peaks.
    delta = goal - measured
    blend = np.clip(np.log2(f / 3500), 0, 1)
    desired = (1 - blend) * gaussian_filter1d(delta, 3) + blend * gaussian_filter1d(
        delta, 10
    )
    if shaped:
        # Spend available cut range before adding boost. A constant offset
        # changes playback level but leaves the requested tonal balance intact.
        shift = max(0, float(np.max(desired[f < 8500])) - 3.8)
        shift = min(shift, 12)
        desired = np.clip(
            desired - shift, -15, np.interp(f, [3500, 7000, 10000], [5, 4, 1.5])
        )
    else:
        shift = 0
        desired = np.maximum(desired, -5.5)
        desired = np.minimum(desired, np.interp(f, [4000, 6000, 8000], [3, 2.5, 1]))
    weight = np.interp(
        f, [20, 32, 4000, 6000, 9000, 16000], [0.65, 1, 1, 0.7, 0.4, 0.25]
    )
    # Eight peaks and two fixed shelf frequencies. Limit Q above 4 kHz.
    centers = np.array([35, 100, 185, 410, 1090, 2900, 4450, 6500])
    kinds = ["LSC"] + ["PK"] * 8 + ["HSC"]

    def filters(x):
        return list(
            zip(kinds, [105, *np.exp(x[10:18]), 10000], x[:10], [0.7, *x[18:], 0.7])
        )

    def residual(x):
        curve = sum(biquad(f, fc, g, q, kind) for kind, fc, g, q in filters(x))
        return np.r_[
            weight * (curve - desired),
            x[:10] * 0.18,
            (x[18:] - 1) * 0.22,
            (x[10:18] - np.log(centers)) * 0.22,
        ]

    x0 = np.r_[-0.5, -1, -1, -4, -1, -0.5, 2, -0.6, 2, -4, np.log(centers), np.ones(8)]
    lo = np.r_[[-6] * 10, np.log(centers * 0.7), [0.38] * 8]
    hi = np.r_[[3] * 9, 0, np.log(centers * 1.32), [3] * 6, 2, 2]
    if shaped:
        lo[:10] = -12
        hi[:10] = 6
        hi[9] = 4
        lo[10:18] = np.log(centers * 0.57)
        hi[10:18] = np.log(centers * 1.5)
        hi[-3:] = [3, 2.7, 2.25]
    result = least_squares(residual, x0, bounds=(lo, hi), max_nfev=350)
    if not result.success:
        raise ValueError(
            "Fit did not converge. Try another measurement or bass setting."
        )
    bands = [
        (k, round(fc), round(float(g), 1), round(float(q), 2))
        for k, fc, g, q in filters(result.x)
    ]

    def response(freq, rate):
        return sum(biquad(freq, fc, g, q, kind, rate) for kind, fc, g, q in bands)

    peak = peak_gain(bands)
    pre = recommended_preamp(peak)
    curve = response(f, 48000)
    if pre < -12 or not np.all(np.isfinite(curve)):
        raise ValueError("Correction exceeds the DX5 II preamp range.")
    lines = [f"Preamp: {pre:.1f} dB"]
    for i, (k, fc, g, q) in enumerate(bands, 1):
        lines.append(f"Filter {i}: ON {k} Fc {fc} Hz Gain {g:.1f} dB Q {q:.2f}")
    return (
        "\n".join(lines) + "\n",
        np.c_[f, measured, goal, curve, measured + curve + shift],
        peak,
    )
