"""Build a new IEM in memory. The UI owns library and photo writes."""

import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

import requests

import community
import squig
import squig_updates
import tunings

FAILURES = (OSError, ValueError, ArithmeticError, requests.RequestException)


def download(url, limit):
    if not url.startswith(community.BASE):
        raise ValueError("Unexpected AutoEQ address.")
    with requests.get(
        url, timeout=(5, 12), stream=True, allow_redirects=False
    ) as reply:
        if reply.status_code != 200:
            raise ValueError("AutoEQ file unavailable.")
        data = bytearray()
        for chunk in reply.iter_content(65536):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError("Unexpected AutoEQ file size.")
    return data.decode("utf-8-sig")


def stale(path):
    return not path.exists() or time.time() - path.stat().st_mtime > 86400


def catalogs(data, progress, cancelled):
    books = squig.load(data)
    notes = []
    if not books or stale(data / squig.INDEX):
        progress("Refreshing Squiglink catalogs…")
        try:
            result = squig.refresh(data, books, progress, cancelled)
            if result:
                books = result[0]
        except (*FAILURES, KeyError, TypeError, AttributeError):
            notes.append("Squiglink refresh failed")
    if cancelled():
        return
    progress("Searching AutoEQ and Squiglink…")
    path = data / "AutoEq-INDEX.md"
    try:
        rows = list(community.entries(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError):
        rows = []
    if not rows or stale(path):
        try:
            text = download(community.BASE + "INDEX.md", 5000000)
            fresh = list(community.entries(text))
            if len(fresh) < 1000:
                raise ValueError("Incomplete AutoEQ index.")
            rows = fresh
            with NamedTemporaryFile(dir=data, delete=False) as f:
                f.write(text.encode())
            Path(f.name).replace(path)
        except FAILURES:
            notes.append("AutoEQ refresh failed")
    return books, rows, notes


def match_sources(device, books, rows):
    query = device["name"]
    key = squig_updates.model_key(query)
    if not key:
        raise ValueError("Enter the brand and model.")
    matches = squig_updates.matches([device], books)[query]
    standard = [r for r in matches if "·" not in r[0]]
    if "·" in query:
        standard = [
            r
            for r in matches
            if community.normalize(r[0]) == community.normalize(query)
        ]
    auto = [
        row
        for row in rows
        if row[1] == "IEM"
        and "·" not in query
        and "·" not in row[0]
        and squig_updates.model_key(row[0]) == key
    ]
    return matches, standard, auto


def fill_missing(data, device, progress, cancelled):
    """Keep the saved baseline and append only missing profiles."""
    if device["kind"] != "IEM":
        raise ValueError("Select an IEM.")
    result = catalogs(data, progress, cancelled)
    if not result or cancelled():
        return
    books, rows, notes = result
    matches, standard, auto = match_sources(device, books, rows)
    # A saved share link can identify a specific fit or a renamed model.
    linked = [
        r
        for r in matches
        if r[2] + "?share=" + quote(r[3].replace(" ", "_"), safe="")
        == device.get("url")
    ]
    measurements = linked or standard
    notes.append(
        f"Catalog matches    •    Squiglink {len(matches)}    /    AutoEQ {len(auto)}"
    )
    if device["text"].strip():
        for row in measurements[:3]:
            if cancelled():
                return
            progress("Checking Squiglink • " + row[1])
            try:
                _, relative = squig_updates.measure(row)
            except FAILURES:
                continue
            status = "stereo pair verified"
            if linked and device.get("relative") and relative:
                delta = max(abs(x - y) for x, y in zip(device["relative"], relative))
                status = (
                    "unchanged"
                    if delta <= 0.01
                    else "response differs • review in IEM updates"
                )
            notes.append(row[1] + " • " + status)
            break
        else:
            if measurements:
                notes.append("Stereo measurements unavailable. Using saved data.")
            elif matches:
                notes.append("Check variants in IEM updates.")
    elif not measurements and not auto:
        raise ValueError(
            "No exact profile for this IEM. Review variants in IEM updates or attach a PEQ first."
        )
    return build(
        device["name"], measurements, auto, notes, progress, cancelled, existing=device
    )


def search(data, query, progress, cancelled):
    result = catalogs(data, progress, cancelled)
    if not result or cancelled():
        return
    books, rows, notes = result
    key = squig_updates.model_key(query)
    matches, standard, auto = match_sources({"name": query, "kind": "IEM"}, books, rows)
    if standard or auto:
        return build(query, standard, auto, notes, progress, cancelled)
    # Other editions, tip choices and partial matches require an explicit choice.
    options = [(r[0] + " • " + r[1], [r], []) for r in matches]
    if not options:
        candidates = {}
        for base, (reviewer, entries) in books.items():
            for model, stem in entries:
                if key in community.normalize(model):
                    candidates.setdefault(community.normalize(model), (model, [], []))[
                        1
                    ].append((model, reviewer, base, stem))
        for row in rows:
            if row[1] == "IEM" and key in community.normalize(row[0]):
                candidates.setdefault(community.normalize(row[0]), (row[0], [], []))[
                    2
                ].append(row)
        options = [
            candidates[m] for m in sorted(candidates, key=lambda m: (len(m), m))[:80]
        ]
    if not options:
        raise ValueError(
            ". ".join(
                [
                    *notes,
                    "No matching IEM. Check the model or save a blank device manually.",
                ]
            )
        )
    return options


def build(name, measurements, auto, notes, progress, cancelled, *, existing=None):
    original = existing if existing and existing["text"].strip() else None
    item = original
    for row in () if original else measurements:
        if cancelled():
            return
        progress("Original • Squiglink • " + row[1])
        try:
            result = squig.generate(row, 8, "Balanced", progress, cancelled)
            if not result:
                return
            item = result[0]
            item["tuning"] = "Original"
            break
        except FAILURES:
            continue
    if measurements and not item:
        notes.append("No usable stereo pair")
    extras = []
    saved = existing.get("tunings", []) if existing else []
    count = sum(v.get("signature") == "AutoEq" for v in saved)
    known = {
        line.strip()
        for v in saved
        for line in v["text"].splitlines()
        if line.startswith("# https://")
    }
    if existing and existing.get("url"):
        known.add("# " + existing["url"])
    failed = 0
    for _, _, source, url in auto:
        if cancelled():
            return
        if item and count + len(extras) >= 3:
            break
        if "# " + url in known:
            continue
        progress("AutoEQ • " + source)
        try:
            text = download(url, 200000)
            variant = tunings.autoeq_variant(item or {"text": ""}, text, source, url)
            if item is None:
                item = {
                    "text": variant["text"],
                    "source": "AutoEQ • " + source,
                    "url": url,
                }
            else:
                item = tunings.append(item, variant)
                extras.append(variant)
        except FAILURES as error:
            if "already exist" not in str(error):
                failed += 1
    if failed:
        notes.append(f"Skipped {failed} unavailable or incompatible AutoEQ profiles.")
    if not item:
        raise ValueError(
            ". ".join(
                [
                    *notes,
                    "No usable profile. Check your connection or try another source. Nothing was added.",
                ]
            )
        )
    if original:
        updated = dict(original)
    elif existing:
        updated = dict(existing)
        for field in (
            "text",
            "source",
            "url",
            "relative",
            "stock",
            "trim",
            "signature",
        ):
            if field in item:
                updated[field] = item[field]
    else:
        updated = dict(
            item,
            name=name,
            kind="IEM",
            photo="icon.svg",
            photo_model=name,
            selected=0,
            tunings=[],
        )
    present = {
        str(v.get(field, "")).strip().casefold()
        for v in saved
        for field in ("tuning", "signature")
    }
    additions = []
    for shape in ("V-shaped", "U-shaped", "W-shaped"):
        if cancelled():
            return
        if shape.casefold() in present or shape[0].casefold() in present:
            continue
        progress("Generating " + shape + " • checking headroom…")
        result = tunings.generate(updated, shape, 0, lambda _: None, cancelled)
        if not result:
            return
        additions.append(result[0])
    additions.extend(extras)
    check = additions if original else [updated, *additions]
    if any(tunings.preamp_check(v["text"])[0] < 1 - 1e-7 for v in check):
        raise ValueError("Insufficient headroom. Nothing was added.")
    if cancelled():
        return
    if additions:
        updated["tunings"] = [*saved, *additions]
    if not existing and not auto:
        notes.append("No exact AutoEQ match")
    elif not existing and not extras and measurements and auto and item.get("relative"):
        notes.append("No additional usable AutoEQ profile")
    return updated, notes
