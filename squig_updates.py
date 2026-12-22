"""Local, read-only checks for new and revised Squiglink stereo measurements."""

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

import requests

import squig
import tonality

DAY = 86400
STATE = "squig-updates.json"


def model_key(text):
    # Compare whole model names. Keep editions, revisions and switches distinct.
    name = re.sub(r"[\W_]", "", text.casefold().split("·")[0])
    aliases = {
        "afulperformer52": (
            "afulacousticsperformer52",
            "afulaudioperformer52",
            "afulperformer7",
            "afulperformer752",
        ),
        "juzeardefiantgamefidelityedition": (
            "juzearxzreviewsdefiantgamefidelityedition",
            "juzearzreviewsdefiantgamefidelity",
            "juzeardefiantgamefidelity",
        ),
        "tangzuwanersgiiredlion": (
            "tangzuwanersg2redlion",
            "tangzuwanersg2redlionedition",
            "tangzuwaneriiredlion",
            "tangzuwaner2redlion",
            "tangzuwaner2redlionedition",
            "tangzuwaneriibasseditionredlion",
        ),
    }
    return next((key for key, names in aliases.items() if name in names), name)


def matches(items, books):
    by_model = {}
    by_url = {}
    for base, (source, rows) in books.items():
        for name, stem in rows:
            row = (name, source, base, stem)
            by_model.setdefault(model_key(name), []).append(row)
            by_url[base + "?share=" + quote(stem.replace(" ", "_"), safe="")] = row
    result = {}
    for item in items:
        if item["kind"] != "IEM":
            continue
        linked = by_url.get(item.get("url"))
        candidates = list(by_model.get(model_key(item["name"]), []))
        if linked:
            candidates.insert(0, linked)
        result[item["name"]] = list({(r[2], r[3]): r for r in candidates}.values())
    return result


def read(data):
    try:
        state = json.loads((data / STATE).read_text())
        if (
            isinstance(state, dict)
            and isinstance(state.get("seen"), dict)
            and isinstance(state.get("checked"), (int, float))
            and isinstance(state.get("rows"), list)
            and all(isinstance(row, list) and len(row) == 4 for row in state["rows"])
        ):
            return state
    except (OSError, ValueError):
        pass
    return {"seen": {}, "rows": [], "checked": 0}


def save(data, state):
    data.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=data, delete=False) as tmp:
        json.dump(state, tmp)
    Path(tmp.name).replace(data / STATE)


def measure(row):
    import numpy as np

    from tuning.fitter import stereo_response

    pair, _ = squig.stereo_pair(row[2], row[3])
    f, response = stereo_response(pair)
    digest = hashlib.sha256()
    for channel in pair:
        digest.update(channel.astype("<f8").tobytes())
        digest.update(b"|")
    return digest.hexdigest(), tonality.squig_curve(np.column_stack([f, response]))


def check(data, items, progress, cancelled, *, refresh=True):
    old = read(data)
    seen = old["seen"].copy()
    pending = {
        (d, json.dumps(row[2:])): status
        for d, status, row, _ in old["rows"]
        if row and status in ("Revised", "New source") and not old.get("reviewed")
    }
    books = squig.load(data)
    note = "Using saved catalogs"
    if refresh:
        try:
            result = squig.refresh(data, books, progress, cancelled)
            if not result:
                return None
            books, note = result
        except (ValueError, OSError, requests.RequestException, KeyError, TypeError):
            if not books:
                raise ValueError("Cannot reach Squiglink. Try again later.") from None
            note = "Catalog refresh failed. Checking previously listed measurements."
    candidates = matches(items, books)
    tasks = list(
        {(row[2], row[3]): row for rows in candidates.values() for row in rows}.values()
    )

    def download(row):
        if cancelled():
            return None
        try:
            return measure(row)
        except (ValueError, OSError, requests.RequestException, ArithmeticError):
            return None

    results = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, (row, value) in enumerate(zip(tasks, pool.map(download, tasks)), 1):
            if cancelled():
                return None
            progress(f"Checking stereo measurements  {i} / {len(tasks)}")
            results[row[2:]] = value
    rows = []
    for device, catalog in candidates.items():
        item = next(d for d in items if d["kind"] == "IEM" and d["name"] == device)
        if not catalog:
            rows.append([device, "No matching model", None, False])
        for row in catalog:
            key = json.dumps(row[2:])
            value = results[row[2:]]
            same = False
            if value is None:
                status = "Unavailable"
            else:
                digest, relative = value
                saved = item.get("relative")
                same = bool(
                    relative
                    and saved
                    and len(relative) == len(saved)
                    and max(abs(a - b) for a, b in zip(relative, saved)) <= 0.01
                )
                status = (
                    pending.get((device, key), "Unchanged")
                    if old["seen"].get(key) == digest
                    else "Revised"
                    if key in old["seen"]
                    else "New source"
                    if device in old.get("tracked", [])
                    else "Baseline"
                )
                seen[key] = digest
            rows.append([device, status, row, same])
    if cancelled():
        return None
    state = {
        "checked": time.time(),
        "rows": rows,
        "seen": seen,
        "note": note,
        "tracked": sorted(
            set(old.get("tracked", []))
            | {
                d
                for d, s, _, _ in rows
                if s not in ("Unavailable", "No matching model")
            }
        ),
    }
    save(data, state)
    return state
