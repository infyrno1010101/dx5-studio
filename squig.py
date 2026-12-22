"""Public Squiglink IEM catalogs and local DX5 II fitting."""

import gzip
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

import requests

import tonality
from engine import ROOT, parse

INDEX = "squig-iems.json.gz"


def sources(sites):
    for s in sites:
        user = s["username"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", user):
            continue
        domain = {
            "root": "https://squig.link",
            "subdomain": f"https://{user}.squig.link",
            "labFolder": f"https://squig.link/lab/{user}",
            "altDomain": "https://graph.hangout.audio",
        }.get(s["urlType"])
        for db in s["dbs"]:
            if (
                domain
                and db["type"] == "IEMs"
                and re.fullmatch(r"/(?:[a-zA-Z0-9_-]+/)*", db["folder"])
            ):
                yield s["name"], domain + db["folder"]


def rows(book):
    for brand in book:
        for p in brand.get("phones", []):
            if not p.get("name") or not brand.get("name"):
                continue
            name = f"{brand['name']} {p['name']}".strip()
            files = p.get("file", [])
            if isinstance(files, str):
                files = [files]
            for i, stem in enumerate(files):
                if (
                    not isinstance(stem, str)
                    or not stem.strip()
                    or "/" in stem
                    or "\\" in stem
                ):
                    continue
                suffix = p.get("suffix", "")
                if isinstance(suffix, list):
                    suffix = suffix[i] if i < len(suffix) else ""
                variant = str(suffix or "").strip()
                if (
                    not variant
                    and len(files) > 1
                    and stem.casefold() != name.casefold()
                ):
                    variant = stem
                yield (name + (f"  ·  {variant}" if variant else ""), stem)


def fetch(url, limit=5000000):
    if not re.fullmatch(
        r"https://(?:(?:[a-zA-Z0-9_-]+\.)?squig\.link|graph\.hangout\.audio)/[^?#]*",
        url,
    ):
        raise ValueError("Unsupported measurement source.")
    with requests.get(url, timeout=(5, 12), allow_redirects=False, stream=True) as r:
        r.raise_for_status()
        if r.status_code != 200:
            raise ValueError("No direct data at this address.")
        data = bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError("File too large.")
    return data.decode(
        "utf-8-sig", errors="replace" if url.endswith(".txt") else "strict"
    )


def store(path, catalog):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(
            gzip.compress(json.dumps(catalog, ensure_ascii=False).encode(), mtime=0)
        )
    Path(tmp.name).replace(path)


def load(data):
    for path in (data / INDEX, ROOT / "assets" / INDEX):
        try:
            return json.loads(gzip.decompress(path.read_bytes()))
        except (OSError, ValueError, EOFError):
            continue
    return {}


def refresh(data, old, progress, cancelled):
    sites = list(sources(json.loads(fetch("https://squig.link/squigsites.json"))))
    updated = old.copy()

    def download(site):
        if cancelled():
            return None
        name, base = site
        try:
            items = list(rows(json.loads(fetch(base + "data/phone_book.json"))))
            if items:
                return base, (name, items)
        except (
            requests.RequestException,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ):
            return None
        return None

    count = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, result in enumerate(pool.map(download, sites), 1):
            if cancelled():
                return None
            if result:
                updated[result[0]] = result[1]
                count += 1
            progress(f"Updating IEM catalogs   {i} / {len(sites)}")
    if not count:
        raise ValueError("Could not refresh. The local index is unchanged.")
    store(data / INDEX, updated)
    return (
        updated,
        f"Updated {count} of {len(sites)} catalogs. Kept prior entries for unavailable sources.",
    )


def samples(text):
    import numpy as np

    points = []
    for line in text.splitlines():
        parts = re.split(r"[\s,;]+", line.strip(), maxsplit=2)
        if len(parts) < 2 or not re.match(r"^[+0-9.]", parts[0]):
            continue
        try:
            hz, db = float(parts[0]), float(parts[1])
        except ValueError:
            continue
        if hz > 0:
            points.append((hz, db))
    if not points:
        raise ValueError("No SPL measurements found.")
    return np.asarray(points)


def stereo_pair(base, stem):
    def channel(side):
        return samples(
            fetch(base + "data/" + quote(stem + " " + side + ".txt", safe=""), 2000000)
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        for num in ("", "1"):
            try:
                pair = list(pool.map(channel, ["L" + num, "R" + num]))
                break
            except requests.HTTPError as e:
                if num or e.response.status_code != 404:
                    raise ValueError(
                        "Could not load both channels. Choose another variant or source."
                    ) from e
    return pair, num


def generate(row, bass, shape, progress, cancelled):
    from tuning.fitter import fit

    name, source, base, stem = row
    progress("Fetching left and right measurements…")

    pair, num = stereo_pair(base, stem)
    if cancelled():
        return None
    progress("Fitting ten filters and checking six sample rates…")
    text, table, peak = fit(pair, bass, shape=shape)
    parse(text)
    relative = tonality.squig_curve(table)
    item = {
        "name": name,
        "stock": tonality.bands(relative),
        "relative": relative,
        "signature": shape,
        "tuning": shape,
        "trim": bass - 8,
        "kind": "IEM",
        "photo": "icon.svg",
        "text": text,
        "source": f"Squiglink • {source} / {stem} • L{num} + R{num} • AutoEq in-ear +{bass:g} dB",
        "url": base + "?share=" + quote(stem.replace(" ", "_"), safe=""),
    }
    return item, table, peak
