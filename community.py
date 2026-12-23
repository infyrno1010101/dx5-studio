"""Search the AutoEq results list locally. Fetch selected files or exact IEM matches during automatic setup."""

import re
from urllib.parse import quote, unquote

from PyQt6.QtCore import QUrl
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

import tonality
from engine import parse

BASE = "https://raw.githubusercontent.com/jaakkopasanen/AutoEq/master/results/"


def entries(text):
    for line in text.splitlines():
        m = re.fullmatch(r"- \[(.+?)\]\(\./(.+)\) by (.+)", line)
        if not m:
            continue
        name, path, source = m.groups()
        parts = unquote(path).split("/")
        if len(parts) < 3 or any(part in (".", "..", "") for part in parts):
            continue
        kind = "IEM" if "in-ear" in parts[-2] else "Headphones"
        url = BASE + quote(
            "/".join([*parts, parts[-1] + " ParametricEQ.txt"]), safe="/()+"
        )
        yield (name, kind, source, url)


def normalize(s):
    return re.sub(r"[\W_]+", "", s.casefold())


class Catalog(QDialog):
    def __init__(self, parent, data, query=""):
        super().__init__(parent)
        self.setWindowTitle("AutoEq  •  Community profiles")
        self.resize(695, 545)
        self.cache = data / "AutoEq-INDEX.md"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        self.search = QLineEdit(query)
        self.search.setPlaceholderText("Search model, brand or measurement source")
        self.list = QListWidget()
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.download = QPushButton("Load selected PEQ for review")
        self.refresh = QPushButton("Refresh catalog from GitHub")
        for w in (self.search, self.list, self.note, self.download, self.refresh):
            layout.addWidget(w)
        self.net = QNetworkAccessManager(self)
        self.net.setTransferTimeout(15000)
        self.search.textChanged.connect(self.filter)
        self.download.clicked.connect(self.fetch)
        self.refresh.clicked.connect(lambda: self.fetch(True))
        self.list.itemDoubleClicked.connect(lambda: self.fetch())
        self.load()
        self.search.selectAll()

    def load(self):
        self.rows = (
            list(entries(self.cache.read_text(encoding="utf-8")))
            if self.cache.exists()
            else []
        )
        self.keys = [normalize(name + source) for name, _, source, _ in self.rows]
        self.filter()

    def filter(self):
        terms = [normalize(t) for t in self.search.text().split()]
        found = [
            row for row, k in zip(self.rows, self.keys) if all(t in k for t in terms)
        ]
        self.visible = found[:200]
        self.list.clear()
        self.list.addItems(
            [f"{n}   •   {kind}   /   {src}" for n, kind, src, _ in self.visible]
        )
        self.list.setCurrentRow(0)
        self.download.setEnabled(bool(found))
        self.note.setText(
            "Click Refresh catalog from GitHub to start searching."
            if not self.rows
            else f"{len(found):,} matches out of {len(self.rows):,} entries. Showing up to 200. Check the exact model and measurement source. Search is local. Downloads use GitHub."
        )

    def fetch(self, refresh=False):
        if not refresh and self.list.currentRow() < 0:
            return
        if not refresh:
            self.choice = self.visible[self.list.currentRow()]
        url = BASE + "INDEX.md" if refresh else self.choice[3]
        self.note.setText("Downloading from AutoEq…")
        self.enable(False)
        reply = self.net.get(QNetworkRequest(QUrl(url)))
        reply.finished.connect(lambda: self.finish(reply, refresh))

    def enable(self, value):
        for w in (self.search, self.list, self.refresh, self.download):
            w.setEnabled(value)

    def finish(self, reply, refresh):
        self.enable(True)
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.note.setText(
                "Download failed. "
                + reply.errorString()
                + "  Try again or import a local TXT."
            )
            return
        try:
            text = bytes(reply.readAll()).decode("utf-8-sig")
            if refresh:
                if sum(1 for _ in entries(text)) < 1000:
                    raise ValueError("Unexpected AutoEq index format.")
                tmp = self.cache.with_suffix(".tmp")
                tmp.write_text(text, encoding="utf-8")
                tmp.replace(self.cache)
                self.load()
            else:
                parse(text)
                self.text = text
                self.stock = None
                self.relative = None
                self.enable(False)
                self.note.setText("Checking the measurement for a sound description…")
                url = self.choice[3].removesuffix("%20ParametricEQ.txt") + ".csv"
                measurement = self.net.get(QNetworkRequest(QUrl(url)))
                measurement.finished.connect(lambda: self.describe(measurement))
        except (OSError, ValueError) as e:
            self.note.setText("Could not import. " + str(e)[:180])

    def describe(self, reply):
        reply.deleteLater()
        if reply.error() == QNetworkReply.NetworkError.NoError:
            try:
                self.relative = tonality.autoeq_curve(
                    bytes(reply.readAll()).decode("utf-8-sig")
                )
                if self.relative:
                    self.stock = tonality.bands(self.relative)
            except (ValueError, KeyError, TypeError):
                self.stock = None
        self.accept()
