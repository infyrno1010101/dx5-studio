"""Portable library snapshots. Archive filenames are never used as disk paths."""

import json
import math
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QImageReader

from engine import ROOT, parse

FORMAT = "dx5-studio-library/1"
MAX_TOTAL = 512 * 1024 * 1024
MAX_FILE = 32 * 1024 * 1024


def require(ok, message="Invalid DX5 Studio library."):
    if not ok:
        raise ValueError(message)


def check_profile(record, extra=False):
    require(isinstance(record, dict))
    if extra:
        require(set(record) <= {"tuning", "text", "signature", "trim"})
        require(bool(record.get("tuning")))
    for key in (
        "source",
        "photo_source",
        "photo_model",
        "picture_id",
        "tuning",
        "signature",
        "url",
    ):
        if key in record:
            require(isinstance(record[key], str))
    text = record.get("text")
    require(isinstance(text, str))
    if extra or text.strip():
        parse(text)


def validate(items, row, auto):
    require(
        isinstance(items, list) and 0 < len(items) <= 2000, "Expected 1–2,000 devices."
    )
    require(type(row) is int and 0 <= row < len(items) and type(auto) is bool)
    for item in items:
        check_profile(item)
        require(isinstance(item.get("name"), str) and item["name"].strip())
        require(item.get("kind") in ("IEM", "Headphones"))
        require(isinstance(item.get("photo"), str))
        for key, count in (("stock", 6), ("relative", 361)):
            values = item.get(key)
            if values is not None:
                require(isinstance(values, list) and len(values) == count)
                require(
                    all(type(v) in (int, float) and math.isfinite(v) for v in values)
                )
        variants = item.get("tunings", [])
        index = item.get("selected", 0)
        require(
            isinstance(variants, list)
            and type(index) is int
            and 0 <= index <= len(variants)
        )
        for variant in variants:
            check_profile(variant, True)


def photo_key(data):
    buf = QBuffer()
    buf.setData(data)
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buf)
    fmt = bytes(reader.format())
    require(fmt in (b"jpeg", b"png", b"webp"), "Unsupported picture format.")
    size = reader.size()
    require(
        size.isValid() and 0 < size.width() * size.height() <= 20_000_000,
        "Invalid or oversized picture.",
    )
    require(not reader.read().isNull(), "Damaged picture.")
    return f"pictures/{sha256(data).hexdigest()}.{fmt.decode()}"


@dataclass
class Snapshot:
    items: list
    row: int
    auto: bool
    pictures: dict

    def summary(self):
        count = sum(
            len(x.get("tunings", [])) + int(bool(x["text"].strip())) for x in self.items
        )
        return (
            f"{len(self.items)} devices  •  {count} tunings  •  {len(self.pictures)} pictures"
            f"\nAuto-preview {'on' if self.auto else 'off'}"
        )


def snapshot(items, row, auto):
    validate(items, row, auto)
    result = Snapshot([], row, auto, {})
    total = 0
    for item in items:
        key = item["photo"]
        if key != "icon.svg":
            path = ROOT / key
            require(
                path.is_file(),
                f"Missing picture for {item['name']}. Choose a replacement first.",
            )
            require(path.stat().st_size <= MAX_FILE, "Picture exceeds 32 MiB.")
            data = path.read_bytes()
            key = photo_key(data)
            if key not in result.pictures:
                total += len(data)
                require(total <= MAX_TOTAL, "Library exceeds 512 MiB.")
                result.pictures[key] = data
        result.items.append(dict(item, photo=key))
    return result


def atomic_write(path, write):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        write(tmp)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path, library):
    manifest = json.dumps(
        {
            "format": FORMAT,
            "items": library.items,
            "current": library.row,
            "auto_preview": library.auto,
        },
        allow_nan=False,
    ).encode()
    require(len(manifest) <= MAX_FILE, "Library metadata exceeds 32 MiB.")

    def write(tmp):
        with ZipFile(tmp, "w") as archive:
            archive.writestr("library.json", manifest)
            for key, data in library.pictures.items():
                archive.writestr(key, data)
        require(tmp.stat().st_size <= MAX_TOTAL, "Library exceeds 512 MiB.")
        require(load(tmp) == library, "Could not verify the exported library.")

    atomic_write(path, write)


def load(path):
    require(path.stat().st_size <= MAX_TOTAL, "Library exceeds 512 MiB.")
    try:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            names = set(archive.namelist())
            require(len(entries) == len(names) <= 2001 and "library.json" in names)
            require(
                all(
                    e.compress_type == ZIP_STORED
                    and e.file_size <= MAX_FILE
                    and not e.flag_bits & 1
                    for e in entries
                )
            )
            require(sum(e.file_size for e in entries) <= MAX_TOTAL)
            doc = json.loads(archive.read("library.json").decode("utf-8"))
            require(
                isinstance(doc, dict) and doc.get("format") == FORMAT,
                "Unsupported library version. Choose a DX5 Studio .dx5lib file.",
            )
            items, row, auto = doc["items"], doc["current"], doc["auto_preview"]
            validate(items, row, auto)
            expected = {i["photo"] for i in items} - {"icon.svg"}
            require(names == expected | {"library.json"})
            pictures = {}
            for key in expected:
                data = archive.read(key)
                require(photo_key(data) == key, "Picture verification failed.")
                pictures[key] = data
            return Snapshot(items, row, auto, pictures)
    except (
        BadZipFile,
        KeyError,
        TypeError,
        UnicodeError,
        OverflowError,
        RecursionError,
        RuntimeError,
    ) as exc:
        raise ValueError("Unreadable or damaged DX5 Studio library.") from exc


def restore(folder, library, current, row):
    """Stage new pictures separately and commit the library last."""
    folder.mkdir(parents=True, exist_ok=True)
    marker = folder / "manual-preview"
    manual = marker.exists()
    backup = None
    if current:
        backups = folder / "library-backups"
        backups.mkdir(exist_ok=True)
        backup = backups / datetime.now().strftime(
            "Before-import-%Y%m%d-%H%M%S-%f.dx5lib"
        )
        save(backup, snapshot(current, row, not manual))
    with TemporaryDirectory(dir=folder) as stage:
        stage = Path(stage)
        dest = folder / "pictures" / uuid4().hex
        paths = {"icon.svg": "icon.svg"}
        for key, data in library.pictures.items():
            name = photo_key(data).split("/")[1]
            (stage / name).write_bytes(data)
            paths[key] = str(dest / name)
        items = [dict(i, photo=paths[i["photo"]]) for i in library.items]
        content = json.dumps(items, indent=2, allow_nan=False)
        if library.pictures:
            dest.parent.mkdir(exist_ok=True)
            stage.rename(dest)
        try:
            if manual == library.auto:
                if manual:
                    marker.unlink()
                else:
                    marker.touch()
            atomic_write(
                folder / "library.json",
                lambda tmp: tmp.write_text(content, encoding="utf-8"),
            )
        except Exception:
            if manual:
                marker.touch()
            else:
                marker.unlink(missing_ok=True)
            if library.pictures:
                dest.rename(stage)
            raise
    return items, backup
