"""Build a new IEM in memory. The UI owns library and photo writes."""

import time
from pathlib import Path
from tempfile import NamedTemporaryFile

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


def search(data, query, progress, cancelled):
    result = catalogs(data, progress, cancelled)
    if not result or cancelled():
        return
    books, rows, notes = result
    key = squig_updates.model_key(query)
    if not key:
        raise ValueError("Enter the brand and model.")
    matches = squig_updates.matches([{"name": query, "kind": "IEM"}], books)[query]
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


def build(name, measurements, auto, notes, progress, cancelled):
    item = None
    for row in measurements:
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
    for _, _, source, url in auto:
        if cancelled():
            return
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
                if len(extras) == 3:
                    break
        except FAILURES:
            continue
    if not item:
        raise ValueError(
            ". ".join(
                [
                    *notes,
                    "No usable profile. Check your connection or try another source. Nothing was added.",
                ]
            )
        )
    item.update(
        name=name,
        kind="IEM",
        photo="icon.svg",
        photo_model=name,
        selected=0,
        tunings=[],
    )
    for shape in ("V-shaped", "U-shaped", "W-shaped"):
        if cancelled():
            return
        progress("Generating " + shape + " • checking headroom…")
        result = tunings.generate(item, shape, 0, lambda _: None, cancelled)
        if not result:
            return
        item["tunings"].append(result[0])
    item["tunings"].extend(extras)
    if any(
        tunings.preamp_check(v["text"])[0] < 1 - 1e-7 for v in tunings.variants(item)
    ):
        raise ValueError("Insufficient headroom. Nothing was added.")
    if cancelled():
        return
    if not auto:
        notes.append("No exact AutoEQ match")
    elif not extras and measurements and item.get("relative"):
        notes.append("No additional usable AutoEQ profile")
    return item, notes
