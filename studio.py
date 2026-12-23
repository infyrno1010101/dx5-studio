import json
import math
import sys
import time
import uuid
import webbrowser
from pathlib import Path
from queue import SimpleQueue
from threading import Thread

from PyQt6.QtCore import (
    QLockFile,
    QPointF,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
    QThread,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

import firmware
import iem_setup
import library_transfer as transfer
import photos
import squig
import squig_updates
import storage
import tonality
import tunings
from app_paths import FONT, data_dir
from community import Catalog, normalize
from engine import ROOT, match, operate, parse, signature
from response_plot import ResponsePlot

DATA = data_dir()
ACCENT = "#ffad65"
MUTED = "#a2a9b4"
GREEN = "#75dfb6"
STYLE = """
QWidget {color:#f3f4f6;background:#131619;font:14px "Noto Sans"}
QLabel {background:transparent}
QFrame#surface,QListWidget,QScrollArea,QWidget#inner {background:#1c2025;border:none;border-radius:14px}
QListWidget {outline:none;padding:5px}
QListWidget::item {border:1px solid transparent;border-radius:10px;margin:2px}
QListWidget::item:hover {background:#292f36}
QListWidget::item:selected {border-color:#cb8952;background:#362c24}
QPushButton,QComboBox,QLineEdit,QPlainTextEdit,QMenu {background:#292e35;border:1px solid #383e47;border-radius:8px;padding:8px 13px}
QPushButton:hover,QMenu::item:selected {background:#41474f}
QPushButton:disabled {color:#929ba6;background:#24292f;border-color:#30353a}
QPushButton#tuning {padding:8px 9px;font-weight:bold;min-width:18px}
QPushButton#tuning:checked {background:#ffad65;color:#18191c;border-color:#ffad65}
QPushButton#apply:enabled {background:#ffad65;color:#18191c;font-weight:bold;border:none;padding:11px 22px}
QPushButton#apply:hover:enabled {background:#ffc18a}
QMenu::item {padding:7px 14px}
QComboBox QAbstractItemView {background:#252a30;selection-background-color:#58412f}
QScrollBar:vertical {background:#1c2025;width:9px}
QScrollBar::handle:vertical {background:#444b53;border-radius:4px;min-height:18px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
""".replace("Noto Sans", FONT)


STYLE += """
QWidget {background:#101317}
QLabel {background:transparent}
QPushButton {background:#22282f;border:0;padding:8px 14px;border-radius:8px}
QPushButton:disabled {background:#1a1e23;color:#818b96}
QPushButton:hover {background:#343d47}
QPushButton:pressed {background:#414952}
QPushButton:focus {color:#ffbf8b}
QPushButton::menu-indicator {width:0px}
QPushButton#quiet {background:transparent;color:#b5bfcb;font-size:13px;padding:7px 10px}
QPushButton#quiet:hover {background:#262d35;color:white}
QPushButton#dac {background:#192b28;color:#96d4bd;font-weight:600}
QPushButton#dac:hover {background:#253d39}
QPushButton#tuning {border:0;border-radius:7px;padding:7px 9px;background:transparent}
QPushButton#tuning:hover {background:#343d47}
QPushButton#tuning:checked {background:#ffad65;color:#16191d}
QWidget#segments {background:#21262d;border-radius:10px}
QLineEdit#search {background:#1a1f25;border:1px solid #272e36;padding:8px 11px}
QLineEdit#search:focus {border:1px solid #bd8557}
QListWidget#devices {background:#161a20;border-radius:13px;padding:5px}
QListWidget#devices::item {border:none;border-left:3px solid transparent;padding:2px;border-radius:7px}
QListWidget#devices::item:selected {border-left:3px solid #ffad65;background:#332a23}
QMenu {background:#20252c;padding:5px;border-radius:8px}
QMenu::item:selected {background:#363f49;border-radius:5px}
QMenu::separator {height:1px;background:#39404a;margin:5px}
QCheckBox {font-size:13px;color:#bac4d0;spacing:8px}
"""


class PlaybackButton(QPushButton):
    """Show the DAC readback independently of the library selection."""

    def __init__(self):
        super().__init__()
        self.setObjectName("dac")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(260)
        self.setMaximumWidth(510)
        self.setFixedHeight(58)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = box(self, gap=6)
        row.setContentsMargins(15, 5, 13, 5)
        text = box(vertical=True, gap=0)
        row.addLayout(text, 1)
        self.caption = label("")
        self.name = label("", 15, "#f4f8fa", True)
        self.name.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.full_name = ""
        text.addWidget(self.caption)
        text.addWidget(self.name)
        row.addWidget(label("▾", 14, "#c0d6cf"))
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_name()

    def fit_name(self):
        self.name.setText(
            self.name.fontMetrics().elidedText(
                self.full_name, Qt.TextElideMode.ElideMiddle, self.name.width()
            )
        )

    def display(self, caption, name, color=MUTED, background="#222831"):
        self.full_name = name
        self.caption.setText(caption)
        self.caption.setStyleSheet(f"color:{color};font-size:11px;font-weight:700")
        self.setStyleSheet(
            f"QPushButton#dac{{background:{background};padding:0;border-left:3px solid {color}}} QPushButton#dac:hover{{background:#303e44}}"
        )
        self.fit_name()
        self.setToolTip(caption + "\n" + name + "\nOpen DX5 II controls")
        self.setAccessibleName(caption + " " + name)


class Switch(QCheckBox):
    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 48, 30)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor("#ffb87b" if self.hasFocus() else "#bfccd7"))
        p.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self.text(),
        )
        x, y = self.width() - 34, (self.height() - 18) // 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#92cbb9" if self.isChecked() else "#424c59"))
        p.drawRoundedRect(x, y, 34, 18, 9, 9)
        p.setBrush(QColor("#14201f" if self.isChecked() else "#d4dae3"))
        p.drawEllipse(x + (19 if self.isChecked() else 3), y + 3, 12, 12)


def box(parent=None, vertical=False, pad=0, gap=10):
    layout = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    layout.setContentsMargins(pad, pad, pad, pad)
    layout.setSpacing(gap)
    return layout


def label(text, size=14, color=MUTED, bold=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setStyleSheet(
        f"font-size:{size}px;color:{color};font-weight:{650 if bold else 400}"
    )
    return w


def button(text, fn=None):
    w = QPushButton(text)
    if fn:
        w.clicked.connect(fn)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    return w


def picture(path, n):
    raw = QPixmap(str(path))
    if raw.isNull():
        raw = QPixmap(str(ROOT / "icon.svg"))
    scaled = raw.scaled(
        n,
        n,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    out = QPixmap(n, n)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, n, n), n / 7, n / 7)
    painter.setClipPath(clip)
    painter.drawPixmap((n - scaled.width()) // 2, (n - scaled.height()) // 2, scaled)
    painter.end()
    return out


class Worker(QThread):
    def run(self):
        try:
            self.result = (
                storage.save(self.job[1])
                if self.job[0] == "save"
                else operate(*self.job)
            )
        except Exception as e:  # noqa: BLE001 - report backend errors across the Qt thread boundary
            self.result = str(e) or type(e).__name__


def load_library(path):
    return json.loads(path.read_text()) if path.exists() else []


def profile(item):
    return parse(item["text"]) if item["text"].strip() else None


class SlotManager(QDialog):
    def __init__(self, studio):
        super().__init__(studio)
        self.studio = studio
        self.state = studio.state
        self.setWindowTitle("Manage DX5 II slots")
        self.resize(855, 555)
        layout = box(self, True, 20, 14)
        header = box()
        layout.addLayout(header)
        header.addWidget(label("Device memory", 21, "white", True))
        header.addStretch()
        header.addWidget(button("Export all slots", studio.save_slots))
        main = box(gap=20)
        layout.addLayout(main, 1)
        self.dest = QListWidget()
        main.addWidget(self.dest, 1)
        library = []
        self.selected_source = -1
        for device in studio.items:
            for j, x in enumerate(tunings.variants(device)):
                if not profile(x):
                    continue
                if device is studio.item and j == device.get("selected", 0):
                    self.selected_source = len(library)
                name = x["name"]
                if device.get("tunings") or x.get("signature"):
                    name += " · " + tunings.title(x)
                library.append((name, profile(x)))
        for x in self.state["presets"]:
            active = x["index"] == self.state["stored_index"]
            name = next(
                (n for n, p in library if storage.same(x, dict(p, name=x["name"]))),
                x["name"],
            )
            entry = QListWidgetItem(
                f"  {x['index'] + 1:02}    {name}" + ("   ●" if active else "")
            )
            entry.setToolTip(f"Device name  ·  {x['name']}")
            entry.setSizeHint(QSize(315, 40))
            if active:
                entry.setForeground(QColor(GREEN))
            self.dest.addItem(entry)
        right = box(vertical=True, gap=9)
        main.addLayout(right, 1)
        self.current = label("", 17, ACCENT, True)
        right.addWidget(self.current)
        self.description = label("", 13)
        right.addWidget(self.description)
        right.addSpacing(8)
        right.addWidget(label("REPLACEMENT SOURCE", 12, MUTED, True))
        self.source = QComboBox()
        self.source.addItems(["Local library", "Original backup", "Open JSON backup…"])
        self.source.model().item(1).setEnabled(storage.ORIGINAL.is_file())
        right.addWidget(self.source)
        self.choice = QComboBox()
        right.addWidget(self.choice)
        self.file = label("", 12)
        self.file.setWordWrap(True)
        right.addWidget(self.file)
        right.addWidget(label("DEVICE NAME   /   14 BYTES MAX", 12, MUTED, True))
        self.name = QLineEdit()
        right.addWidget(self.name)
        self.info = label("", 13)
        right.addWidget(self.info)
        right.addStretch()
        self.write = button("Replace slot", self.confirm)
        self.write.setObjectName("apply")
        right.addWidget(self.write)
        self.library = library
        self.dest.currentRowChanged.connect(self.destination)
        self.source.activated.connect(self.load)
        self.choice.currentIndexChanged.connect(self.changed)
        self.name.textChanged.connect(self.check)
        self.load(0)
        if studio.slot:
            self.dest.setCurrentRow(studio.slot["index"])
        else:
            self.current.setText("Choose a destination slot")
            self.description.setText("Select a slot on the left to replace it.")
        warning = label(
            "Pause audio and close other DAC controllers. Each write backs up all slots, mutes the DAC and verifies the result.",
            13,
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

    def destination(self):
        p = self.state["presets"][self.dest.currentRow()]
        self.current.setText(f"Slot {p['index'] + 1:02}    /    {p['name']}")
        self.description.setText(self.summary(p))
        if (
            self.source.currentIndex() != 0
            and self.dest.currentRow() < self.choice.count()
        ):
            self.choice.setCurrentIndex(self.dest.currentRow())
        self.check()

    @staticmethod
    def summary(p):
        return (
            f"L / R preamp    {p['preamp_left']:+.1f}  /  {p['preamp_right']:+.1f} dB"
        )

    def load(self, mode):
        rows = self.library
        selected = self.selected_source
        self.file.setText("Only devices with PEQ are listed.")
        if mode:
            path = (
                storage.ORIGINAL
                if mode == 1
                else QFileDialog.getOpenFileName(
                    self,
                    "Select a DX5 Studio backup",
                    str(storage.BACKUPS),
                    "Backups (*.json)",
                )[0]
            )
            if not path:
                self.source.setCurrentIndex(0)
                self.load(0)
                return
            try:
                rows = [(x["name"], x) for x in storage.load_backup(path)]
            except (ValueError, OSError, RuntimeError) as exc:
                QMessageBox.warning(self, "Cannot open backup", str(exc))
                self.source.setCurrentIndex(0)
                self.load(0)
                return
            self.file.setText(Path(path).name)
        self.choice.blockSignals(True)
        self.choice.clear()
        for i, (name, p) in enumerate(rows):
            existing = None if mode else match(p, self.state["presets"])
            suggested = storage.slot_name(name)
            if not mode and " · " in name:
                model, tuning = name.rsplit(" · ", 1)
                short = tuning.replace("-shaped", "")[:6]
                clean = model.split("  ·  ")[0].removesuffix(" Analog")
                token = clean.split()[-1]
                if len(token) < 4:
                    token = clean
                suggested = storage.slot_name(
                    token.encode()[: max(1, 13 - len(short.encode()))]
                    .decode(errors="ignore")
                    .rstrip()
                    + " "
                    + short
                )
            self.choice.addItem(
                (f"{i + 1:02}    " if mode else "") + name,
                dict(p, name=existing["name"] if existing else suggested),
            )
        if mode:
            self.choice.setCurrentIndex(self.dest.currentRow())
        else:
            self.choice.setCurrentIndex(selected)
        self.choice.blockSignals(False)
        self.changed()

    def changed(self):
        p = self.choice.currentData()
        self.name.setText(p["name"] if p else "")
        self.check()

    def check(self):
        p = self.choice.currentData()
        i = self.dest.currentRow()
        n = self.name.text().strip()
        reason = ""
        if self.state["preview"]:
            reason = "Switch to a saved slot to exit preview first."
        elif not p or i < 0:
            reason = "Choose a destination and a profile."
        elif not n or not n.isprintable() or n != storage.slot_name(n):
            reason = "Enter a name up to 14 UTF-8 bytes."
        elif storage.same(self.state["presets"][i], dict(p, name=n)):
            reason = "Already saved in this slot."
        elif any(
            x["index"] != i and x["name"].casefold() == n.casefold()
            for x in self.state["presets"]
        ):
            reason = "That name is used by another slot."
        self.info.setText(reason or self.summary(p))
        self.write.setEnabled(not reason)
        if i < 0:
            self.write.setText("Choose a destination")
            return
        self.write.setText(
            ("Restore to" if self.source.currentIndex() else "Replace")
            + " slot "
            + f"{i + 1:02}"
        )

    def confirm(self):
        i = self.dest.currentRow()
        old = self.state["presets"][i]
        new = dict(self.choice.currentData(), name=self.name.text().strip())
        warning = (
            " This changes the currently selected correction."
            if i == self.state["stored_index"]
            else ""
        )
        if (
            QMessageBox.question(
                self,
                "Write to DX5 II",
                f"Replace slot {i + 1} ({old['name']}) with {new['name']}?{warning}\n\nThe DAC will briefly mute. Leave it connected until verification finishes.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.accept()
            self.studio.start("save", (old, new))


class SquigTask(QThread):
    progress = pyqtSignal(str)

    def run(self):
        try:
            fn, *args = self.job
            self.result = fn(*args, self.progress.emit, self.isInterruptionRequested)
        except Exception as exc:  # noqa: BLE001 - report background errors to the dialog
            self.result = str(exc) or type(exc).__name__


class AddDevice(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Add a device")
        self.resize(560, 300)
        self.task = self.item = None
        self.options = []
        self.notes = []
        layout = box(self, True, 22, 12)
        layout.addWidget(label("Set up a new IEM", 21, "white", True))
        self.name = QLineEdit()
        self.name.setPlaceholderText("Brand and model, including the edition")
        self.name.setMaxLength(150)
        layout.addWidget(self.name)
        self.choices = QComboBox()
        self.choices.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.choices.hide()
        layout.addWidget(self.choices)
        self.help = label("")
        self.help.setWordWrap(True)
        layout.addWidget(self.help)
        layout.addWidget(label("Local library only  •  No DAC changes", 12, GREEN))
        layout.addStretch()
        row = box()
        layout.addLayout(row)
        self.manual = button("Manual entry…", self.accept)
        row.addWidget(self.manual)
        row.addStretch()
        self.cancel = button("Cancel", self.reject)
        self.go = button("Set up IEM", self.start)
        self.go.setObjectName("apply")
        self.go.setMinimumSize(188, 44)
        self.go.setDefault(True)
        row.addWidget(self.cancel)
        row.addWidget(self.go)
        self.name.textChanged.connect(self.reset)
        self.reset()

    def reset(self):
        self.options = []
        self.choices.hide()
        self.go.setText("Set up IEM")
        self.go.setEnabled(len(normalize(self.name.text())) >= 2)
        self.help.setText(
            "Search Squiglink and AutoEQ for this model and find a photo. Save Original, V, U and W plus up to three AutoEQ alternatives."
        )

    def start(self):
        if self.task:
            return
        name = self.name.text().strip()
        job = (iem_setup.search, DATA, name)
        if self.options:
            title, rows, auto = self.options[self.choices.currentIndex()]
            name = rows[0][0] if rows else title
            job = (iem_setup.build, name, rows, auto, [])
        if any(
            x["kind"] == "IEM"
            and squig_updates.model_key(x["name"]) == squig_updates.model_key(name)
            for x in self.parent().items
        ):
            self.help.setText(
                "This IEM is already in your library. Select it and click Fill missing."
            )
            return
        for widget in (self.name, self.manual, self.choices, self.go):
            widget.setEnabled(False)
        self.go.setText("Working…")
        self.help.setText("Searching catalogs…")
        self.task = SquigTask(self)
        self.task.job = job
        self.task.progress.connect(self.help.setText)
        self.task.finished.connect(self.complete)
        self.task.start()

    def complete(self):
        task, self.task = self.task, None
        task.deleteLater()
        if task.isInterruptionRequested() or task.result is None:
            super().reject()
            return
        for widget in (self.name, self.manual, self.choices, self.go):
            widget.setEnabled(True)
        self.go.setText("Set up IEM")
        if isinstance(task.result, str):
            self.help.setText(task.result[:280])
        elif isinstance(task.result, list):
            self.options = task.result
            self.choices.clear()
            self.choices.addItems([x[0] for x in self.options])
            self.choices.show()
            self.help.setText(
                "Check the model, edition and tips before continuing. Refine the name if your version is missing."
            )
            self.go.setText("Use this match")
        else:
            self.item, self.notes = task.result
            self.accept()

    def reject(self):
        if self.task:
            self.task.requestInterruption()
            self.cancel.setEnabled(False)
            self.cancel.setText("Stopping…")
        else:
            super().reject()


class FillMissing(QDialog):
    def __init__(self, parent, index):
        super().__init__(parent)
        self.index = index
        self.device = parent.items[index]
        self.setWindowTitle("Fill missing tunings")
        self.setMinimumWidth(510)
        layout = box(self, True, 22, 14)
        layout.addWidget(label(self.device["name"], 18, "white", True))
        self.status = label("Checking Squiglink and AutoEQ…", 15, ACCENT, True)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.details = label("Existing tunings, pictures and playback stay unchanged.")
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        self.dismiss = button("Cancel", self.reject)
        layout.addWidget(self.dismiss)
        self.task = SquigTask(self)
        self.task.job = (iem_setup.fill_missing, DATA, self.device)
        self.task.progress.connect(self.status.setText)
        self.task.finished.connect(self.complete)
        self.task.start()

    def reject(self):
        if self.task:
            self.task.requestInterruption()
            self.dismiss.setText("Stopping…")
            self.dismiss.setEnabled(False)
        else:
            super().reject()

    def complete(self):
        task, self.task = self.task, None
        task.deleteLater()
        if task.isInterruptionRequested() or task.result is None:
            super().reject()
            return
        self.dismiss.setText("Close")
        self.status.setText("Nothing added")
        if isinstance(task.result, str):
            self.details.setText(task.result[:350])
            return
        updated, notes = task.result
        window = self.parent()
        if window.items[self.index] is not self.device:
            self.details.setText("The device changed during setup. Try again.")
            return
        if updated != self.device:
            start = len(self.device.get("tunings", []))
            added = [v["tuning"] for v in updated.get("tunings", [])[start:]]
            if not self.device["text"].strip():
                added.insert(0, "Original")
            window.change(updated, self.index)
            if window.items[self.index] is not updated:
                self.details.setText("The library could not be saved.")
                return
            self.status.setText("Added " + ", ".join(added))
        elif all(
            any(
                v.get("signature") == shape or v["tuning"] == shape
                for v in updated.get("tunings", [])
            )
            for shape in ("V-shaped", "U-shaped", "W-shaped")
        ):
            self.status.setText("Original, V, U and W already saved")
        self.details.setText("\n".join(notes))


class Comparison(QWidget):
    table = None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(QFont(FONT, 9))
        width, h = self.width() - 60, self.height() - 42
        if self.table is None:
            p.setPen(QColor(MUTED))
            p.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Generate a PEQ to compare the curves",
            )
            return
        limit = max(10, math.ceil(abs(self.table[:, [1, 2, 4]]).max() / 5) * 5)
        for i in range(5):
            y = 12 + i * h / 4
            p.setPen(QColor("#394047"))
            p.drawLine(35, int(y), 35 + width, int(y))
            p.setPen(QColor(MUTED))
            p.drawText(
                QRectF(0, y - 10, 31, 20),
                Qt.AlignmentFlag.AlignCenter,
                f"{limit - i * limit / 2:g}",
            )
        for f, t in [
            (20, "20"),
            (100, "100"),
            (500, "500"),
            (1000, "1k"),
            (5000, "5k"),
            (16000, "16k"),
        ]:
            x = 35 + width * math.log(f / 20, 800)
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(x - 22, h + 18, 44, 20), Qt.AlignmentFlag.AlignCenter, t)
        for col, color in [(1, MUTED), (2, GREEN), (4, ACCENT)]:
            path = QPainterPath()
            for j, val in enumerate(self.table[:, col]):
                point = QPointF(
                    35 + width * j / (len(self.table) - 1),
                    12 + h * (1 - val / limit) / 2,
                )
                (path.lineTo if j else path.moveTo)(point)
            pen = QPen(QColor(color), 2)
            if col == 2:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawPath(path)


class SquigDialog(QDialog):
    def __init__(self, studio, device=None):
        super().__init__(studio)
        self.device = device
        self.review_name = None
        self.setWindowTitle(
            "New tuning" if device else "Squiglink  •  IEM measurements"
        )
        self.resize(725 if device else 1040, 755)
        self.task = None
        self.studio = studio
        self.result_item = None
        self.to_device = False
        layout = box(self, True, 20, 15)
        head = box()
        layout.addLayout(head)
        head.addWidget(
            label("New tuning" if device else "Squiglink", 23, "white", True)
        )
        self.total = label("")
        head.addWidget(self.total)
        head.addStretch()
        self.refresh = button(
            "Refresh catalogs", lambda: self.start(squig.refresh, DATA, self.books)
        )
        head.addWidget(self.refresh)
        main = box(gap=18)
        layout.addLayout(main, 1)
        sidebar = QWidget()
        left = box(sidebar, vertical=True)
        main.addWidget(sidebar, 4)
        sidebar.setVisible(not device)
        self.refresh.setVisible(not device)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search brand, IEM, variant or reviewer")
        self.search.setClearButtonEnabled(True)
        left.addWidget(self.search)
        self.results = QListWidget()
        self.results.setWordWrap(True)
        left.addWidget(self.results, 1)
        self.count = label("", 12)
        left.addWidget(self.count)
        right = box(vertical=True)
        main.addLayout(right, 5)
        self.model = label("", 18, "white", True)
        self.model.setWordWrap(True)
        right.addWidget(self.model)
        self.details = label("", 13)
        self.details.setWordWrap(True)
        right.addWidget(self.details)
        controls = box()
        right.addLayout(controls)
        controls.addWidget(label("Signature"))
        self.shape = QComboBox()
        self.shape.addItems(list(tunings.SHAPES))
        controls.addWidget(self.shape)
        controls.addStretch()
        controls.addWidget(label("Bass trim" if device else "Bass target"))
        self.bass = QComboBox()
        self.bass.addItems(
            [f"{n:+} dB" for n in range(-6, 7)]
            if device
            else [f"+{n} dB" for n in range(13)]
        )
        self.bass.setCurrentIndex(6 if device else 8)
        controls.addWidget(self.bass)
        self.hint = label("", 13, GREEN)
        self.hint.setWordWrap(True)
        right.addWidget(self.hint)
        self.generate = button("Generate PEQ", self.run_fit)
        right.addWidget(self.generate)
        frame = QFrame()
        frame.setObjectName("surface")
        right.addWidget(frame, 1)
        chart = box(frame, True, 12, 5)
        legend = box()
        chart.addLayout(legend)
        for title, color in [
            (
                "Baseline" if device and not device.get("relative") else "Measured",
                MUTED,
            ),
            ("Target", GREEN),
            ("Corrected", ACCENT),
        ]:
            legend.addWidget(label(title, 13, color, True))
        legend.addStretch()
        legend.addWidget(label("dB  /  Hz", 12))
        self.graph = Comparison()
        self.graph.setMinimumHeight(145)
        chart.addWidget(self.graph, 1)
        self.tuning = label("", 13, ACCENT)
        self.tuning.setWordWrap(True)
        right.addWidget(self.tuning)
        self.stats = label("", 13)
        self.stats.setWordWrap(True)
        right.addWidget(self.stats)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Library name")
        right.addWidget(self.name)
        buttons = box()
        right.addLayout(buttons)
        self.local = button(
            "Save tuning" if device else "Add to library", lambda: self.finish(False)
        )
        self.save = button(
            "Save and choose slot…" if device else "Add and choose slot…",
            lambda: self.finish(True),
        )
        self.save.setObjectName("apply")
        buttons.addWidget(self.local)
        buttons.addWidget(self.save)
        self.note = label(
            "Search is local. Generate downloads a stereo pair. You confirm any DAC write separately.",
            13,
        )
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.search.textChanged.connect(self.filter)
        self.results.currentRowChanged.connect(self.reset)
        self.bass.currentIndexChanged.connect(self.reset)
        self.shape.currentIndexChanged.connect(self.reset)
        self.results.itemDoubleClicked.connect(self.run_fit)
        self.name.textChanged.connect(self.actions)
        if device:
            self.name.setPlaceholderText("Tuning name")
            self.name.setMaxLength(48)
            self.total.setText("Local • 10 bands")
            self.reset()
        else:
            self.load(squig.load(DATA))
        for btn in self.findChildren(QPushButton):
            btn.setAutoDefault(False)
        self.search.setFocus()

    def load(self, books):
        self.books = books
        self.rows = sorted(
            [
                (model, source, base, stem)
                for base, (source, rows) in books.items()
                for model, stem in rows
            ],
            key=lambda r: r[0].casefold(),
        )
        self.keys = [normalize(f"{m} {s} {k}") for m, s, _, k in self.rows]
        self.total.setText(
            f"{len(self.rows):,} entries   /   {len(books)} IEM catalogs"
        )
        self.filter()

    def filter(self):
        terms = [normalize(term) for term in self.search.text().split()]
        matches = [
            r for r, k in zip(self.rows, self.keys) if all(t in k for t in terms)
        ]
        self.visible = matches[:300]
        self.results.blockSignals(True)
        self.results.clear()
        self.results.addItems([f"  {m}\n  {s}" for m, s, _, _ in self.visible])
        self.results.setCurrentRow(0)
        self.results.blockSignals(False)
        self.count.setText(
            f"{len(matches):,} matches"
            + ("   •   Refine to see beyond 300" if len(matches) > 300 else "")
        )
        self.reset()

    def reset(self):
        self.result_item = None
        self.note.setText(
            "Generate downloads a stereo pair. Check the variant and reviewer before saving."
        )
        self.graph.table = None
        self.graph.update()
        self.tuning.hide()
        self.stats.setText("10 bands   •   L/R average   •   105 Hz bass shelf")
        self.hint.setText(tunings.SHAPES[self.shape.currentText()])
        i = self.results.currentRow()
        self.generate.setEnabled(bool(self.device or i >= 0))
        if self.device:
            self.model.setText(self.device["name"])
            self.details.setText(
                "Measured deviation from reference • 105 Hz bass trim"
                if self.device.get("relative")
                else "No raw measurement • Shape is relative to the original PEQ"
            )
            self.note.setText(
                "The original tuning stays available. Saving locally does not change playback."
            )
            self.stats.setText("10 bands   •   Stereo   •   48 kHz model")
        elif i >= 0:
            m, s, _, stem = self.visible[i]
            self.model.setText(m)
            self.details.setText(f"{s}   /   {stem}")
        else:
            self.model.setText(
                "No matches" if self.books else "Refresh catalogs to start searching"
            )
            self.details.setText("Try fewer words or refresh the catalogs.")
        self.name.clear()
        self.actions()

    def actions(self):
        valid = (
            self.result_item is not None
            and bool(self.name.text().strip())
            and self.task is None
        )
        if valid and self.device:
            n = self.name.text().strip()
            valid = tunings.unique(self.device, n) == n
            self.note.setText(
                "The original tuning stays available. Choose a slot separately to write to the DAC."
                if valid
                else "This tuning name already exists. Choose another name."
            )
        self.name.setEnabled(self.result_item is not None)
        self.local.setEnabled(valid)
        self.save.setEnabled(
            bool(
                valid
                and self.studio.state
                and not self.studio.busy
                and not self.studio.state["preview"]
            )
        )
        self.save.setToolTip(
            "Review the destination before writing."
            if self.save.isEnabled()
            else "Connect your DX5 II and exit preview to write a slot."
        )

    def run_fit(self):
        i = self.results.currentRow()
        if self.device:
            self.reset()
            self.start(
                tunings.generate,
                self.device,
                self.shape.currentText(),
                self.bass.currentIndex() - 6,
            )
        elif i >= 0:
            self.reset()
            self.start(
                squig.generate,
                self.visible[i],
                self.bass.currentIndex(),
                self.shape.currentText(),
            )

    def start(self, fn, *args):
        if self.task:
            return
        self.task = SquigTask(self)
        self.task.job = (fn, *args)
        self.task.progress.connect(self.note.setText)
        self.task.finished.connect(self.task_finished)
        self.note.setText("Working…")
        for w in (
            self.results,
            self.generate,
            self.refresh,
            self.search,
            self.bass,
            self.shape,
        ):
            w.setEnabled(False)
        self.actions()
        self.task.start()

    def task_finished(self):
        task = self.task
        self.task = None
        task.deleteLater()
        if task.isInterruptionRequested() or task.result is None:
            super().reject()
            return
        for w in (self.results, self.refresh, self.search, self.bass, self.shape):
            w.setEnabled(True)
        self.generate.setEnabled(bool(self.device or self.results.currentRow() >= 0))
        if isinstance(task.result, str):
            self.note.setText(task.result[:240])
        elif task.job[0] is squig.refresh:
            books, msg = task.result
            self.load(books)
            self.note.setText(msg)
        else:
            self.result_item, self.graph.table, peak = task.result
            self.graph.update()
            if self.device:
                self.name.setText(
                    tunings.unique(self.device, self.result_item["tuning"])
                )
                view = dict(self.device, **self.result_item)
            else:
                self.name.setText(self.review_name or self.result_item["name"])
                view = self.result_item
            self.tuning.setText(tonality.display(tonality.summary(view)))
            self.tuning.show()
            pre = profile(self.result_item)["preamp_left"]
            self.stats.setText(
                f"10 bands   •   Preamp {pre:.1f} dB   •   Modeled headroom {-pre - peak:.2f} dB"
            )
            self.note.setText(
                "48 kHz model before preamp. Check the exact variant and source. Fit and insertion depth affect treble."
            )
        self.actions()

    def reject(self):
        if self.task:
            self.task.requestInterruption()
            self.note.setText("Stopping after current requests…")
        else:
            super().reject()

    def finish(self, to_device):
        if self.device:
            self.result_item["tuning"] = self.name.text().strip()
        else:
            self.result_item["photo_model"] = self.result_item["name"]
            self.result_item["name"] = self.name.text().strip()
        self.to_device = to_device
        self.accept()


class PictureChooser(QDialog):
    def __init__(self, studio, item):
        super().__init__(studio)
        self.setWindowTitle("Choose a picture")
        self.resize(980, 640)
        self.item = item
        self.studio = studio
        self.searcher = None
        self.choice = None
        self.images = []
        root = box(self, True, 20, 13)
        root.addWidget(label("Choose a picture", 22, "white", True))
        bar = box()
        root.addLayout(bar)
        self.query = QLineEdit(photos.model(item.get("photo_model", item["name"])))
        self.query.setPlaceholderText("Brand and model")
        self.query.setClearButtonEnabled(True)
        bar.addWidget(self.query, 1)
        self.query.returnPressed.connect(self.search)
        bar.addWidget(button("Search", self.search))
        main = box(gap=18)
        root.addLayout(main, 1)
        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid.setIconSize(QSize(144, 134))
        self.grid.setGridSize(QSize(172, 172))
        self.grid.setUniformItemSizes(False)
        self.grid.setMinimumSize(380, 365)
        self.grid.setStyleSheet("QListWidget::item {padding:4px; font-size:12px}")
        self.grid.currentRowChanged.connect(self.preview)
        main.addWidget(self.grid, 3)
        panel = box(vertical=True)
        main.addLayout(panel, 2)
        self.large = QLabel()
        self.large.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.large.setFixedSize(350, 350)
        self.large.setStyleSheet("background:#202429;border-radius:14px")
        panel.addWidget(self.large, 0, Qt.AlignmentFlag.AlignCenter)
        self.title = label("", 14, "white", True)
        self.title.setWordWrap(True)
        self.source = label("", 13)
        self.source.setWordWrap(True)
        panel.addWidget(self.title)
        panel.addWidget(self.source)
        panel.addStretch()
        bottom = box()
        root.addLayout(bottom)
        self.status = label("", 13)
        bottom.addWidget(self.status, 1)
        self.more = button("Load more", lambda: self.searcher.more())
        bottom.addWidget(self.more)
        bottom.addWidget(button("Cancel", self.reject))
        self.use = button("Use picture", self.select_picture)
        self.use.setMinimumWidth(145)
        self.use.setObjectName("apply")
        bottom.addWidget(self.use)
        for btn in self.findChildren(QPushButton):
            btn.setAutoDefault(False)
        self.search()
        self.query.selectAll()

    def search(self):
        if self.searcher:
            self.searcher.stop()
            self.searcher = None
        self.grid.clear()
        self.images.clear()
        self.large.clear()
        self.title.setText("Select a picture to preview it")
        self.source.clear()
        self.use.setEnabled(False)
        self.more.hide()
        self.term = photos.model(self.query.text())
        old = self.item["photo"]
        if old != "icon.svg":
            self.add(
                QPixmap(str(ROOT / old)), self.item["name"], "Current picture", old
            )
            self.grid.setCurrentRow(0)
        self.local_count = len(self.images)
        if len(photos.key(self.term)) < 4:
            self.status.setText("Enter a brand and model.")
            return
        self.searcher = photos.GallerySearch(self, DATA, self.add, self.update_status)
        self.searcher.start(self.term)

    def add(self, image, title, host, local=None):
        pix = image if isinstance(image, QPixmap) else QPixmap.fromImage(image)
        if pix.isNull():
            return
        entry = QListWidgetItem(QIcon(pix), host.removeprefix("www."))
        entry.setToolTip(f"{title}  •  {host}")
        self.images.append((pix, title, host, local))
        self.grid.addItem(entry)
        if self.grid.currentRow() < 0:
            self.grid.setCurrentRow(0)

    def update_status(self, loading, more):
        count = len(self.images) - self.local_count
        self.more.setVisible(more)
        if loading:
            self.status.setText(f"Searching stores…   {count} pictures loaded")
        elif count:
            self.status.setText(
                f"{count} online picture"
                + ("s" if count != 1 else "")
                + "   •   Check the model and color before saving."
            )
        elif self.searcher.failed:
            self.status.setText(
                "Couldn’t load pictures from the stores. Try again later."
            )
        else:
            self.status.setText(
                "No matches. Try the brand and model without extra details."
            )

    def preview(self, i):
        if i < 0:
            return
        pix, title, host, local = self.images[i]
        self.large.setPixmap(
            pix.scaled(
                344,
                344,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.title.setText(title)
        self.source.setText(
            self.item.get("photo_source", host) if local == self.item["photo"] else host
        )
        self.use.setEnabled(local != self.item["photo"])

    def select_picture(self):
        i = self.grid.currentRow()
        if i < 0 or not self.use.isEnabled():
            return
        pix, title, host, local = self.images[i]
        if not local:
            dest = DATA / "pictures" / (uuid.uuid4().hex + ".png")
            try:
                dest.parent.mkdir(exist_ok=True, parents=True)
                if not pix.save(str(dest), "PNG"):
                    raise OSError("Could not save this picture.")
            except OSError as exc:
                QMessageBox.warning(self, "Picture", str(exc))
                return
            local = str(dest)
        self.choice = {
            "photo": local,
            "photo_source": f"{title} • {host}",
            "picture_id": uuid.uuid4().hex,
            "photo_model": self.item.get("photo_model", self.item["name"]),
        }
        self.accept()

    def done(self, result):
        if self.searcher:
            self.searcher.stop()
            self.searcher = None
        super().done(result)


class Studio(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DX5 Studio")
        self.resize(1140, min(910, self.screen().availableGeometry().height() - 72))
        self.setMinimumSize(980, 660)
        self.state = None
        self.busy = False
        self.first = True
        self.pending_preview = None
        self.manual_mode = DATA / "manual-preview"
        self.file = DATA / "library.json"
        self.photos = photos.Photos(self, DATA)
        self.photo_jobs = {}
        self.items = load_library(self.file)
        self.item = self.view = self.profile = None
        root = box(self, True, 18, 13)
        self.head = QWidget()
        header = box(self.head)
        root.addWidget(self.head)
        icon = QLabel()
        icon.setPixmap(QPixmap(str(ROOT / "icon.svg")).scaled(32, 32))
        header.addWidget(icon)
        header.addWidget(label("DX5 Studio", 20, "#f2f5f8", True))

        header.addStretch()
        self.check_button = button("Measurements")
        self.check_button.setObjectName("quiet")
        measurements = QMenu(self.check_button)
        measurements.addAction("Browse Squiglink…", lambda: self.squiglink())
        measurements.addAction("IEM updates…", self.show_updates)
        self.check_button.setMenu(measurements)
        header.addWidget(self.check_button)
        self.toggle = button("PEQ", lambda: self.start("toggle", not self.state["on"]))
        self.toggle.setToolTip("Enable or bypass PEQ on the DX5 II")
        header.addWidget(self.toggle)
        self.status = PlaybackButton()
        self.dacmenu = QMenu(self.status)
        self.dacmenu.aboutToShow.connect(self.build_menu)
        self.status.setMenu(self.dacmenu)
        header.addWidget(self.status, 3)
        self.fw_label = button("", self.open_firmware)
        self.fw_label.hide()
        header.addWidget(self.fw_label)
        self.fw_queue = SimpleQueue()
        self.fw_timer = QTimer(self)
        self.fw_timer.timeout.connect(self.finish_firmware)
        self.fw_daily = QTimer(self)
        self.fw_daily.timeout.connect(self.check_firmware)
        self.fw_daily.start(24 * 3600 * 1000)
        self.fw_release = None
        self.fw_checked = False
        body = box(gap=18)
        root.addLayout(body, 1)
        self.side = QWidget()
        self.side.setFixedWidth(308)
        body.addWidget(self.side)
        left = box(self.side, True, gap=10)
        row = box(gap=8)
        left.addLayout(row)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("Search library")
        self.search.setClearButtonEnabled(True)
        row.addWidget(self.search, 1)
        add = button("+ Add  ▾")
        library_menu = QMenu(add)
        library_menu.addAction("New device…", self.new_device)
        library_menu.addAction("Browse AutoEQ…", lambda: self.community())
        library_menu.addAction("Import TXT…", lambda: self.add())
        library_menu.addSeparator()
        self.export_action = library_menu.addAction(
            "Export entire library…", self.export_library
        )
        library_menu.addAction("Import library…", self.import_library)
        add.setMenu(library_menu)
        row.addWidget(add)
        self.up = QShortcut(QKeySequence("Alt+Up"), self)
        self.down = QShortcut(QKeySequence("Alt+Down"), self)
        self.up.activated.connect(lambda: self.reorder(-1))
        self.down.activated.connect(lambda: self.reorder(1))
        self.list = QListWidget()
        self.list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.list.setDragDropOverwriteMode(False)
        self.list.model().rowsMoved.connect(self.moved)
        self.list.setAccessibleDescription("Drag devices to rearrange them.")
        self.list.setToolTip(
            "Drag devices to reorder the library or use Alt + Up or Down."
        )
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.currentRowChanged.connect(self.show_item)
        self.list.currentRowChanged.connect(self.user_selected)
        left.addWidget(self.list, 1)
        self.list.setObjectName("devices")
        self.search.textChanged.connect(self.filter_rows)
        self.search.returnPressed.connect(self.choose_first)
        self.list.setToolTip("Drag to reorder or use Alt + Up / Down")
        self.count = label("", 12)
        left.addWidget(self.count)
        self.refresh = QAction("Refresh", self)
        self.refresh.triggered.connect(lambda: self.start())
        right = box(vertical=True, gap=10)
        body.addLayout(right, 1)
        self.welcome = QFrame()
        self.welcome.setObjectName("surface")
        right.addWidget(self.welcome, 1)
        welcome = box(self.welcome, True, 32, 15)
        welcome.addStretch()
        welcome.addWidget(label("Add your first device", 24, "white", True))
        welcome.addWidget(
            label("Start with an IEM or headphones, or import a PEQ profile.")
        )
        actions = box()
        welcome.addLayout(actions)
        actions.addWidget(button("+ Device", self.new_device))
        actions.addWidget(button("Import TXT", lambda: self.add()))
        actions.addWidget(button("AutoEq", lambda: self.community()))
        actions.addWidget(button("Squiglink", lambda: self.squiglink()))
        actions.addStretch()
        restore_row = box()
        welcome.addLayout(restore_row)
        restore_row.addWidget(button("Import library…", self.import_library))
        restore_row.addWidget(
            label("Restore devices, pictures, tunings and settings.", 12)
        )
        restore_row.addStretch()
        welcome.addStretch()
        self.hero = QWidget()
        hero = box(self.hero, True, gap=10)
        right.addWidget(self.hero)
        head = box(gap=15)
        hero.addLayout(head)
        self.photo = QLabel()
        head.addWidget(self.photo)
        details = box(vertical=True, gap=3)
        head.addLayout(details, 1)
        self.title = label("", 22, "#f4f6fa", True)
        self.title.setWordWrap(True)
        details.addWidget(self.title)
        self.info = label("", 13)
        self.info.setWordWrap(True)
        details.addWidget(self.info)
        self.selection_state = button("", self.activate)
        head.addWidget(self.selection_state)
        self.guide = button("Guide", self.guide_dialog)
        self.guide.setObjectName("quiet")
        head.addWidget(self.guide)
        top = box(gap=8)
        hero.addLayout(top)
        self.tuning_bar = QWidget()
        self.tuning_bar.setObjectName("segments")
        strip = box(self.tuning_bar, pad=3, gap=2)
        self.shortcuts = []
        self.tuning_bar.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.tuning_buttons = []
        for number in range(1, 5):
            key = button("")
            key.setObjectName("tuning")
            key.setCheckable(True)
            key.clicked.connect(
                lambda checked, k=key: self.select_tuning(k.property("index"))
            )
            strip.addWidget(key)
            shortcut = QShortcut(QKeySequence(str(number)), key)
            self.shortcuts.append(shortcut)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(key.click)
            self.tuning_buttons.append(key)
        self.more_tunings = button("More ▾")
        self.more_tunings.setObjectName("tuning")
        self.extra_menu = QMenu(self.more_tunings)
        self.more_tunings.setMenu(self.extra_menu)
        strip.addWidget(self.more_tunings)
        QApplication.instance().focusChanged.connect(self.focus_keys)
        top.addWidget(self.tuning_bar)
        self.new_tune = button("+", self.new_tuning)
        self.new_tune.setToolTip("Add tuning")
        self.new_tune.setObjectName("tuning")
        strip.addWidget(self.new_tune)
        self.manage = button("•••")
        self.manage.setStyleSheet("padding:8px 9px")
        self.manage.setToolTip("Manage device, picture and tunings")
        menu = QMenu(self)
        for title, fn in [
            ("Edit profile", self.edit),
            ("Add AutoEQ tuning…", self.add_autoeq),
            ("Rename tuning…", self.rename_tuning),
            ("Remove tuning", self.remove_tuning),
            ("Choose picture online…", self.find_photo),
            ("Choose local picture…", self.choose_photo),
            ("Duplicate", self.duplicate),
            ("Export TXT", self.export),
            ("Remove from library", self.remove),
        ]:
            action = menu.addAction(title, fn)
            if title == "Remove tuning":
                self.delete_tuning = action
        self.manage.setMenu(menu)
        top.addWidget(self.manage)
        self.fill_button = button("Fill missing", self.fill_missing)
        self.fill_button.setObjectName("quiet")
        self.fill_button.setToolTip("Check Squiglink and AutoEQ for missing tunings")
        top.addWidget(self.fill_button)
        top.addStretch()
        self.apply = QAction(self)
        self.apply.triggered.connect(self.activate)
        self.auto_preview = Switch("Auto-preview")
        self.auto_preview.setCursor(Qt.CursorShape.PointingHandCursor)
        self.auto_preview.setToolTip(
            "Choosing a tuning enables PEQ and plays it temporarily on the DX5 II. Keep volume low and close other DAC controllers."
        )
        self.auto_preview.setChecked(not self.manual_mode.exists())
        self.auto_preview.toggled.connect(self.set_auto_preview)
        top.addWidget(self.auto_preview)
        self.curve = ResponsePlot()
        right.addWidget(self.curve, 6)
        self.empty = QFrame()
        self.empty.setObjectName("surface")
        right.addWidget(self.empty, 9)
        empty = box(self.empty, True, 30, 15)
        empty.addStretch()
        empty.addWidget(label("No PEQ configured", 21, "white", True))
        empty.addWidget(
            label("Use this device with PEQ off, or add filters for the exact model.")
        )
        actions = box()
        empty.addLayout(actions)
        actions.addWidget(button("Squiglink", lambda: self.squiglink(True)))
        actions.addWidget(button("AutoEq", lambda: self.community(True)))
        actions.addWidget(button("Attach TXT", lambda: self.add(True)))
        actions.addWidget(button("Enter filters", self.edit))
        actions.addStretch()
        empty.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.drawer = button("Filter table")
        self.drawer.setObjectName("quiet")
        self.drawer.setCheckable(True)
        self.drawer.toggled.connect(self.sync_table)
        self.drawer.setStyleSheet("text-align:left")
        right.addWidget(self.drawer)
        right.addWidget(self.scroll, 3)
        self.scroll.hide()
        self.curve.expand.toggled.connect(self.focus_graph)
        self.note = label("Keep playback volume low when switching.", 13)
        footer = box()
        self.note.setWordWrap(True)
        footer.addWidget(self.note, 1)
        self.version_label = label((ROOT / "VERSION").read_text().strip(), 13)
        footer.addWidget(self.version_label)
        root.addLayout(footer)
        self.populate(0)
        self.start()
        self.check_task = None
        self.check_report = squig_updates.read(DATA)
        self.check_message = ""
        self.check_pref = DATA / "auto-squig-check"
        self.check_timer = QTimer(self)
        self.check_timer.timeout.connect(self.check_due)
        self.check_timer.start(15 * 60 * 1000)
        QTimer.singleShot(3000, self.check_due)
        self.update_badge()

    def check_firmware(self):
        if not self.state or self.fw_timer.isActive():
            return
        self.fw_timer.start(250)
        self.display_firmware()
        Thread(target=firmware.fetch, args=(self.fw_queue,), daemon=True).start()

    def finish_firmware(self):
        if self.fw_queue.empty():
            return
        self.fw_timer.stop()
        self.fw_release = self.fw_queue.get()
        self.fw_checked = True
        self.display_firmware()

    def open_firmware(self):
        webbrowser.open(self.fw_release[1] if self.fw_release else firmware.INDEX)

    def display_firmware(self):
        self.fw_label.setVisible(bool(self.state))
        if not self.state:
            return
        installed = str(self.state["fw"]).lstrip("vV")
        update = firmware.newer(installed, self.fw_release)
        self.fw_label.setText("FW " + installed + ("  ·  Update ↗" if update else " ↗"))
        color = ACCENT if update else MUTED
        self.fw_label.setStyleSheet(
            f"QPushButton {{color:{color};font-size:13px;background:transparent;padding:5px}} QPushButton:hover {{background:#262d35}}"
        )
        if self.fw_timer.isActive():
            message = "Checking TOPPING…"
        elif self.fw_release:
            major, minor = self.fw_release[0]
            message = f"Latest listed DX5 II firmware  ·  v{major}.{minor:02}"
        else:
            message = "Could not verify the latest firmware"
        self.fw_label.setToolTip(
            message + "\nOpen TOPPING in your browser. No automatic installation."
        )

    def build_menu(self):
        m = self.dacmenu
        m.clear()
        if self.state:
            m.addAction(self.apply)
            slots = m.addMenu("Switch slot")
            for slot in self.state["presets"]:
                action = slots.addAction(f"{slot['index'] + 1:02}   {slot['name']}")
                action.triggered.connect(lambda checked, x=slot: self.start("slot", x))
                action.setCheckable(True)
                action.setChecked(
                    not self.state["preview"]
                    and slot["index"] == self.state["stored_index"]
                )
            m.addAction("Manage slots and restore…", lambda: SlotManager(self).exec())
            m.addAction("Export all slots…", self.save_slots)
            m.addSeparator()
            m.addAction(
                "Disable PEQ" if self.state["on"] else "Enable PEQ", self.toggle.click
            )
            m.addAction("Check for firmware updates", self.check_firmware).setEnabled(
                not self.fw_timer.isActive()
            )
        m.addAction(self.refresh)

    def focus_keys(self, previous, current):
        for shortcut in self.shortcuts:
            shortcut.setEnabled(current is not self.search)

    def filter_rows(self):
        query = self.search.text().strip().casefold()
        visible = 0
        for i, item in enumerate(self.items):
            show = all(
                word in (item["name"] + " " + item["kind"]).casefold()
                for word in query.split()
            )
            self.list.setRowHidden(i, not show)
            visible += int(show)
        self.list.setDragEnabled(not query)
        self.up.setEnabled(not query and self.list.currentRow() > 0)
        self.down.setEnabled(
            not query and 0 <= self.list.currentRow() < len(self.items) - 1
        )
        self.count.setText(
            f"  {visible} of {len(self.items)} devices"
            if query
            else f"  {visible} devices     ·     {sum(len(list(tunings.variants(x))) for x in self.items)} tunings"
        )

    def choose_first(self):
        for i in range(len(self.items)):
            if not self.list.isRowHidden(i):
                self.list.setCurrentRow(i)
                self.list.setFocus()
                break

    def guide_dialog(self):
        QMessageBox.information(
            self,
            "Sound signatures",
            tonality.display(tonality.summary(self.view)) + "\n\n" + tonality.GUIDE,
        )

    def focus_graph(self, expanded):
        for widget in (self.head, self.side, self.hero):
            widget.setHidden(expanded)
        self.sync_table()

    def sync_table(self):
        visible = bool(self.profile) and not self.curve.expand.isChecked()
        opened = self.drawer.isChecked()
        self.drawer.setVisible(visible)
        self.scroll.setVisible(visible and opened)
        if self.profile:
            self.drawer.setText(
                ("▾" if opened else "▸")
                + f"   Filter table    ·    {len(self.profile['bands_left'])} bands    ·    L + R"
            )

    def update_badge(self):
        names = {d["name"] for d in self.items if d["kind"] == "IEM"}
        changes = sum(
            d in names and s in ("New source", "Revised")
            for d, s, _, _ in self.check_report["rows"]
        )
        if self.check_report.get("reviewed"):
            changes = 0
        self.check_button.setText(
            "Checking…"
            if self.check_task
            else f"Measurements ({changes})  ▾"
            if changes
            else "Measurements  ▾"
        )
        self.check_button.setToolTip(
            self.check_message or "Check Squiglink for new and revised IEM measurements"
        )

    def check_due(self):
        if (
            self.check_timer.isActive()
            and self.check_pref.exists()
            and time.time() - self.check_report["checked"] >= squig_updates.DAY
        ):
            self.start_check()

    def start_check(self):
        devices = [d for d in self.items if d["kind"] == "IEM"]
        if self.check_task or not devices:
            return
        self.check_message = "Connecting to Squiglink…"
        self.check_task = SquigTask(self)
        self.check_task.job = (squig_updates.check, DATA, devices)
        self.check_task.progress.connect(self.check_progress)
        self.check_task.finished.connect(self.finish_check)
        self.update_badge()
        self.check_task.start()

    def check_progress(self, message):
        self.check_message = message
        self.check_button.setToolTip(message)

    def finish_check(self):
        task = self.check_task
        self.check_task = None
        task.deleteLater()
        if isinstance(task.result, dict):
            self.check_report = task.result
            self.check_message = ""
        else:
            self.check_message = str(task.result or "Check cancelled")[:180]
        self.update_badge()

    def show_updates(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Squiglink • IEM updates")
        dlg.resize(880, 590)
        layout = box(dlg, True, 18, 10)
        controls = box()
        layout.addLayout(controls)
        auto = QCheckBox("Check daily while DX5 Studio is open")
        auto.setChecked(self.check_pref.exists())
        controls.addWidget(auto)
        controls.addStretch()
        run = button("Check now", self.start_check)
        controls.addWidget(run)

        def preference(on):
            try:
                if on:
                    self.check_pref.touch()
                    self.check_due()
                else:
                    self.check_pref.unlink(missing_ok=True)
            except OSError as exc:
                with QSignalBlocker(auto):
                    auto.setChecked(self.check_pref.exists())
                QMessageBox.warning(dlg, "Could not save setting", str(exc))

        auto.toggled.connect(preference)
        info = label("")
        info.setWordWrap(True)
        layout.addWidget(info)
        tree = QTreeWidget()
        tree.setHeaderLabels(["IEM / measurement", "Reviewer", "Status"])
        tree.setColumnWidth(0, 420)
        tree.setColumnWidth(1, 165)
        layout.addWidget(tree, 1)
        help_text = label(
            "The first check sets a baseline. Later checks compare left and right files from matching models. Checks contact public measurement sites and never apply filters or write to the DAC."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        actions = box()
        layout.addLayout(actions)

        def mark_reviewed():
            report = dict(self.check_report, reviewed=True)
            try:
                squig_updates.save(DATA, report)
            except OSError as exc:
                QMessageBox.warning(dlg, "Could not save setting", str(exc))
                return
            self.check_report = report
            self.update_badge()

        reviewed = button("Mark reviewed", mark_reviewed)
        actions.addWidget(reviewed)
        actions.addStretch()
        review = button("Review in Squiglink", dlg.accept)
        actions.addWidget(review)
        actions.addWidget(button("Close", dlg.reject))

        def selected():
            entry = tree.currentItem()
            return entry.data(0, Qt.ItemDataRole.UserRole) if entry else None

        tree.currentItemChanged.connect(lambda *_: review.setEnabled(bool(selected())))
        previous = None

        def render():
            nonlocal previous
            report = self.check_report
            devices = [d["name"] for d in self.items if d["kind"] == "IEM"]
            run.setEnabled(bool(devices) and not self.check_task)
            reviewed.setEnabled(
                not self.check_task
                and not report.get("reviewed")
                and any(r[1] in ("Revised", "New source") for r in report["rows"])
            )
            date = (
                time.strftime("%Y-%m-%d %H:%M", time.localtime(report["checked"]))
                if report["checked"]
                else "Not checked yet"
            )
            info.setText(
                (self.check_message or f"{date}   •   {report.get('note', '')}")
                if devices
                else "Add an IEM to check for measurements."
            )
            if previous is report:
                return
            previous = report
            tree.clear()
            review.setEnabled(False)
            for index, entry in enumerate(self.items):
                if entry["kind"] != "IEM":
                    continue
                device = entry["name"]
                rows = [r for r in report["rows"] if r[0] == device]
                found = sum(bool(r[2]) and r[1] != "Unavailable" for r in rows)
                changes = sum(r[1] in ("New source", "Revised") for r in rows)
                status = (
                    f"{changes} updates"
                    if changes
                    else "Not checked"
                    if not rows
                    else "No match"
                    if not rows[0][2]
                    else f"{found} / {len(rows)} checked"
                )
                group = QTreeWidgetItem(tree, [device, "", status])
                group.setExpanded(bool(changes))
                for _, status, row, same in sorted(
                    rows, key=lambda r: r[1] not in ("New source", "Revised")
                ):
                    if not row:
                        continue
                    item = QTreeWidgetItem(group, [row[0], row[1], status])
                    item.setToolTip(0, row[0])
                    item.setToolTip(
                        2, "Within 0.01 dB of saved response" if same else status
                    )
                    if status != "Unavailable":
                        item.setData(0, Qt.ItemDataRole.UserRole, [index, row])
                    if status in ("New source", "Revised"):
                        item.setForeground(2, QColor(GREEN))

        timer = QTimer(dlg)
        timer.timeout.connect(render)
        timer.start(350)
        render()
        accepted = dlg.exec()
        timer.stop()
        row = selected()
        dlg.deleteLater()
        if accepted and row:
            self.review_measurement(*row)

    def populate(self, idx):
        if hasattr(self, "check_report"):
            self.update_badge()
        self.list.blockSignals(True)
        self.list.clear()
        self.matches = [
            (item["name"], tunings.title(v))
            for item in self.items
            for v in tunings.variants(item)
            if self.active(profile(v))
        ]
        for item in self.items:
            entry = QListWidgetItem()
            entry.setFlags(entry.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
            entry.setSizeHint(QSize(270, 70))
            self.list.addItem(entry)
            w = QWidget()
            w.setStyleSheet("background:transparent")
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            line = box(w, pad=6, gap=10)
            image = QLabel()
            image.setPixmap(picture(ROOT / item["photo"], 44))
            line.addWidget(image)
            column = box(vertical=True, gap=3)
            line.addLayout(column, 1)
            profiles = [profile(x) for x in tunings.variants(item)]
            p = profile(tunings.selected(item))
            matched = [
                tunings.title(v)
                for v, preset in zip(tunings.variants(item), profiles)
                if self.active(preset)
            ]
            active = bool(matched)
            tones = tonality.summary(tunings.selected(item))
            stored = self.state and any(
                q and match(q, self.state["presets"]) for q in profiles
            )
            state = (
                "Active on DX5 II"
                if active
                else "Saved on DX5 II"
                if stored
                else "Local only"
            )
            entry.setToolTip(
                item["name"] + "  ·  " + state + "\n" + tonality.display(tones)
            )
            title = label("", 14, GREEN if active else "#f2f4f9", True)
            title.ensurePolished()
            title.setText(
                title.fontMetrics().elidedText(
                    item["name"], Qt.TextElideMode.ElideRight, 178
                )
            )
            column.addWidget(title)
            detail = " · ".join(
                [
                    item["kind"],
                    *([tones[-1][1]] if tones else []),
                    f"{len(profiles)} tunings" if p else "No PEQ",
                ]
            )
            if active:
                detail = (
                    "✓  ACTIVE   ·   " + matched[0]
                    if len(self.matches) == 1
                    else "Matching presets"
                )
            text = label(
                "", 12 if active else 11, GREEN if active else "#b0b9c6", active
            )
            text.ensurePolished()
            text.setText(
                text.fontMetrics().elidedText(detail, Qt.TextElideMode.ElideRight, 178)
            )
            column.addWidget(text)
            line.addWidget(
                label("●", 10, GREEN if active else "#89aaca" if stored else "#596575")
            )
            self.list.setItemWidget(entry, w)
        self.export_action.setEnabled(bool(self.items))
        self.welcome.setVisible(not self.items)
        self.hero.setVisible(bool(self.items))
        idx = max(0, min(idx, len(self.items) - 1)) if self.items else -1
        self.list.setCurrentRow(idx)
        self.list.blockSignals(False)
        self.filter_rows()
        if self.items:
            self.show_item(idx)
        else:
            self.item = self.view = self.profile = self.pending_preview = None
            for panel in (self.drawer, self.empty, self.curve, self.scroll):
                panel.hide()
            self.up.setEnabled(False)
            self.down.setEnabled(False)
            self.controls()

    def user_selected(self):
        self.pending_preview = None
        self.first = False

    def active(self, p):
        s = self.state
        if not p or not s or not s["on"]:
            return False
        if s["preview"]:
            return s["signature"] == signature(p)
        return bool(
            match(p, [x for x in s["presets"] if x["index"] == s["stored_index"]])
        )

    def show_tunings(self):
        short = {"V-shaped": "V", "U-shaped": "U", "W-shaped": "W"}
        variants = list(tunings.variants(self.item))
        selected = self.item.get("selected", 0)
        # Keep the comparison buttons in a consistent order even after imports.
        positions = {name: i for i, name in enumerate(short, 1)}
        self.extra_menu.clear()
        more_active = False
        comparison = {}
        active_key = None
        visible = set()
        for idx, variant in enumerate(variants):
            preset = profile(variant)
            slot = (
                match(preset, self.state["presets"]) if preset and self.state else None
            )
            status = (
                "   •   Playing"
                if self.active(preset)
                else f"   •   Slot {slot['index'] + 1:02}"
                if slot
                else "   •   Local"
            )
            title = tunings.title(variant)
            position = positions.get(title) if idx else 0
            if position is None or position in visible:
                signature = variant.get("signature")
                if preset:
                    source = {"AutoEq": "AutoEQ", "Squiglink": "Squiglink"}.get(
                        signature, "Custom"
                    )
                    prefix = source + " · "
                    curve_name = title if title.startswith(prefix) else prefix + title
                    while curve_name in comparison:
                        curve_name += " (2)"
                    comparison[curve_name] = preset["bands_left"]
                    if idx == selected:
                        active_key = curve_name
                more_active |= self.active(preset)
                action = self.extra_menu.addAction((title + status).replace("&", "&&"))
                action.setCheckable(True)
                action.setChecked(idx == selected)
                action.triggered.connect(lambda checked, i=idx: self.select_tuning(i))
                continue
            visible.add(position)
            key = self.tuning_buttons[position]
            key.setProperty("index", idx)
            key.setText(short.get(title, "Original") if idx else "Original")
            if preset:
                comparison[key.text()] = preset["bands_left"]
                if idx == selected:
                    active_key = key.text()
            self.mark_active(key, key.text(), self.active(preset))
            key.setAccessibleName(
                title + (" · active on DX5 II" if self.active(preset) else "")
            )
            key.setToolTip(f"{title}{status}   •   Shortcut {position + 1}")
            key.setChecked(idx == selected)
        for position, key in enumerate(self.tuning_buttons):
            key.setVisible(position in visible)
        self.mark_active(self.more_tunings, "More ▾", more_active)
        self.more_tunings.setVisible(bool(self.extra_menu.actions()))
        return comparison, active_key

    def show_item(self, i):
        if i < 0:
            return
        self.item = self.items[i]
        self.title.setText(self.item["name"])
        self.show_photo()
        self.up.setEnabled(i > 0 and not self.search.text().strip())
        self.down.setEnabled(i < len(self.items) - 1 and not self.search.text().strip())
        comparison, active_key = self.show_tunings()
        self.delete_tuning.setEnabled(bool(self.item.get("selected")))
        self.view = tunings.selected(self.item)
        self.profile = p = profile(self.view)
        self.fill_button.setVisible(self.item["kind"] == "IEM")
        self.new_tune.setEnabled(bool(self.item["text"].strip()))
        tones = tonality.summary(self.view)
        self.guide.setToolTip(tonality.display(tones))
        self.curve.setVisible(bool(p))
        self.sync_table()
        self.empty.setVisible(not p)
        self.info.setStyleSheet("font-size:13px;color:#a8b4c4")
        self.info.setToolTip(self.item.get("source", ""))
        if not p:
            self.info.setText("Uncorrected playback")
            self.controls()
            return
        bands = p["bands_left"]
        margin, _, warning = tunings.preamp_check(self.view["text"])
        if warning:
            self.info.setStyleSheet(f"color:{ACCENT}")
        self.info.setToolTip(
            f"Preferred preamp −8 to −1 dB. Modeled headroom {margin:.2f} dB across six sample rates.\n"
            + (self.item.get("source") or "")
        )
        shape = " → ".join(dict.fromkeys(t[1] for t in tones))
        if tones and tones[0][0] == "EQ only":
            shape = "EQ " + shape
        title = tunings.title(self.view)
        prefix = (
            title + "   ·   "
            if not any(k.isChecked() and not k.isHidden() for k in self.tuning_buttons)
            else ""
        )
        self.info.setText(
            prefix
            + (shape + "   ·   " if shape else "")
            + f"Preamp {p['preamp_left']:+.1f} dB   ·   {margin:.2f} dB headroom"
            + ("\n" + warning if warning else "")
        )
        self.curve.set_bands(bands, comparison, active_key)
        inner = QWidget()
        inner.setObjectName("inner")
        table = box(inner, True, 7, 1)
        rows = [["BAND", "TYPE", "FREQUENCY", "GAIN", "Q"]]
        for j, b in enumerate(bands, 1):
            name = {"PK": "Peak", "LS": "Low shelf", "HS": "High shelf"}[b["type"]]
            rows.append(
                [
                    f"{j:02}",
                    name if b["enabled"] else "Off",
                    f"{b['freq_hz']:,.0f} Hz",
                    f"{b['gain_db']:+.1f} dB",
                    f"{b['q']:.4f}".rstrip("0").ljust(4, "0"),
                ]
            )
        for j, r in enumerate(rows):
            line = box()
            table.addLayout(line, 1)
            for k, (value, width) in enumerate(zip(r, [1, 2, 2, 2, 1])):
                cell = label(
                    value,
                    12 if not j else 13,
                    MUTED if not j or not k else ACCENT if k == 3 else "#e3e6ec",
                    not j,
                )
                if k >= 2:
                    cell.setAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                if k == 3 and j and value.startswith("-"):
                    cell.setStyleSheet("color:#87bade;font-size:13px")
                line.addWidget(cell, width)
        self.scroll.setWidget(inner)
        self.controls()

    @staticmethod
    def mark_active(key, text, active):
        key.setText(("✓  " if active else "") + text)
        key.setStyleSheet(
            "QPushButton {background:#203f37;color:#81edc2;border:1px solid #58bd98;font-weight:bold}"
            "QPushButton:checked {background:#75dfb6;color:#10261f}"
            if active
            else ""
        )

    def show_playback(self):
        state = self.state
        if self.busy:
            self.status.display("DX5 II   ·   CHECKING", self.progress_message)
        elif not state:
            self.status.display("DX5 II   ·   OFFLINE", "Local library only")
        elif state["on"] is None:
            self.status.display("DX5 II   ·   STATUS UNKNOWN", "Refresh to check PEQ")
        elif not state["on"]:
            self.status.display(
                "DX5 II   ·   PEQ OFF", "Bypassed  ·  No EQ applied", ACCENT, "#35291f"
            )
        else:
            mode = (
                "TEMPORARY EQ"
                if state["preview"]
                else f"SLOT {state['stored_index'] + 1:02}"
            )
            if len(self.matches) == 1:
                device, tuning = self.matches[0]
                name = f"{device}   ·   {tuning}"
            else:
                name = (
                    "Unidentified preview" if state["preview"] else state["stored_name"]
                )
                if self.matches:
                    name = (
                        f"{len(self.matches)} matching profiles"
                        if state["preview"]
                        else name + " · Multiple matches"
                    )
            self.status.display(
                "●   ACTIVE ON DX5 II    /    " + mode, name, GREEN, "#16332d"
            )
        active = self.active(self.profile)
        self.selection_state.setVisible(
            bool(self.item and not self.busy and state and self.profile)
        )
        self.selection_state.setEnabled(self.apply.isEnabled())
        self.selection_state.setText(
            ("✓  Active" if len(self.matches) == 1 else "✓  EQ matches")
            if active
            else "Apply to DX5 II"
        )
        self.selection_state.setToolTip(self.apply.text())
        self.selection_state.setStyleSheet(
            "QPushButton:disabled {color:#75dfb6;background:#19342e;font-weight:bold}"
            if active
            else "QPushButton {color:#ffbc83;background:#372b21;font-weight:bold} QPushButton:hover {background:#513a27}"
        )

    def controls(self):
        ready = bool(self.state and not self.busy)
        self.fill_button.setEnabled(not self.busy)
        self.tuning_bar.setEnabled(not self.busy or self.worker.job[0] == "preview")
        self.status.setEnabled(not self.busy)
        self.refresh.setEnabled(not self.busy)

        self.toggle.setText(
            "PEQ  " + ("On" if self.state["on"] else "Off")
            if ready and self.state["on"] is not None
            else "PEQ"
        )
        self.toggle.setEnabled(ready and self.state["on"] is not None)
        self.slot = (
            match(self.profile, self.state["presets"])
            if ready and self.profile
            else None
        )
        if not self.profile:
            off = ready and self.state["on"] is False
            self.apply.setEnabled(ready and self.state["on"] is True)
            self.apply.setText("PEQ is off" if off else "Turn PEQ off")
            self.show_playback()

            return
        active = self.active(self.profile)
        self.apply.setEnabled(ready and not active)
        self.apply.setText(
            "Working…"
            if self.busy
            else "Active on DX5 II"
            if active
            else "Switch to profile"
            if self.slot
            else "Preview on DX5 II"
        )

        self.show_playback()

    def start(self, action="read", target=None):
        if self.busy:
            return
        self.busy = True
        self.progress_message = (
            "Reading DX5 II…"
            if action == "read"
            else "Backing up and verifying slot…"
            if action == "save"
            else "Checking playback…"
        )
        self.worker = Worker()
        self.worker.job = (action, target)
        self.controls()
        self.worker.finished.connect(self.done)
        self.worker.start()

    def done(self):
        self.busy = False
        pending, self.pending_preview = self.pending_preview, None
        result = self.worker.result

        idx = self.list.currentRow()
        self.state = None
        if isinstance(result, str):
            self.display_firmware()
            self.note.setText(
                "Check USB access and close other DAC apps, then refresh.  "
                + result[:75]
            )
            self.note.setToolTip(result)
            if self.worker.job[0] != "read":
                QMessageBox.warning(self, "Check DAC before continuing", result)
        else:
            self.state = s = result
            self.display_firmware()
            if not self.fw_checked:
                self.check_firmware()
            self.note.setText(
                "Preview mode • Switch to a saved slot to exit. The DAC confirms preview mode only."
                if s["preview"]
                else "Keep volume low. Auto-preview enables PEQ when you choose a tuning."
            )
            if self.first and idx == 0:
                playing = next(
                    (
                        (i, j)
                        for i, x in enumerate(self.items)
                        for j, v in enumerate(tunings.variants(x))
                        if self.active(profile(v))
                    ),
                    None,
                )
                if playing:
                    idx, j = playing
                    if j or self.items[idx].get("selected"):
                        self.items[idx]["selected"] = j
                self.first = False
            if self.worker.job[0] == "save":
                old, new = self.worker.job[1]
                self.note.setText(
                    f"Verified slot {old['index'] + 1:02}  •  {new['name']}     /     All previous slots backed up."
                )
        self.populate(idx)
        if pending and pending == self.profile:
            self.preview_selection()
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, SquigDialog):
            dialog.actions()

    def closeEvent(self, event):
        if self.busy and self.worker.job[0] != "read":
            event.ignore()
        else:
            if self.check_task and self.check_task.isRunning():
                self.check_task.requestInterruption()
                self.check_task.finished.connect(self.close)
                self.check_button.setText("Stopping…")
                event.ignore()
                return
            self.check_timer.stop()
            self.worker.wait()
            event.accept()

    def activate(self):
        if not self.profile:
            self.start("toggle", False)
        elif self.slot:
            self.start("slot", self.slot)
        elif (
            QMessageBox.question(
                self,
                "Temporary preview",
                "Play these filters and enable PEQ? Lower volume first and close other DAC controllers. Switch back with a saved slot. Preview does not verify individual bands.",
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.start("preview", self.profile)

    def save_slots(self):
        self.write("DX5 II presets.json", json.dumps(self.state, indent=2))

    def write(self, name, text):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save file", str(Path.home() / Path(name).name)
        )
        if path:
            try:
                if (
                    Path(path).resolve() == storage.ORIGINAL.resolve()
                    or storage.BACKUPS.resolve() in Path(path).resolve().parents
                ):
                    raise OSError("Choose a location outside the automatic backups.")
                Path(path).write_text(text, encoding="utf-8")
            except OSError as e:
                QMessageBox.warning(self, "Save failed", str(e))

    def transfer_ready(self):
        if self.busy or self.photo_jobs:
            QMessageBox.information(
                self,
                "Library",
                "Wait for the DAC or picture downloads to finish, then try again.",
            )
            return False
        return True

    def export_library(self):
        if not self.items or not self.transfer_ready():
            return
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export entire library",
            str(Path.home() / "DX5 Studio Library.dx5lib"),
            "DX5 Studio library (*.dx5lib)",
        )
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != ".dx5lib":
            path = Path(filename + ".dx5lib")
            if (
                path.exists()
                and QMessageBox.question(
                    self,
                    "Replace export?",
                    str(path),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
        try:
            library = transfer.snapshot(
                self.items, self.list.currentRow(), self.auto_preview.isChecked()
            )
            transfer.save(path, library)
        except (ValueError, OSError, ArithmeticError, RuntimeError) as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        QMessageBox.information(
            self,
            "Library exported",
            f"{library.summary()}\n\n{path}\n\nCopy this private file to the other computer and choose Library → Import library.",
        )

    def import_library(self):
        if not self.transfer_ready():
            return
        filename, _ = QFileDialog.getOpenFileName(
            self, "Import library", "", "DX5 Studio library (*.dx5lib)"
        )
        if not filename:
            return
        try:
            library = transfer.load(Path(filename))
            message = library.summary()
            if self.items:
                message += f"\n\nReplace your {len(self.items)} local devices? A backup will be saved first."
            else:
                message += "\n\nImport this library and its settings?"
            message += "\nNo DAC settings or slots will be changed."
            if (
                QMessageBox.question(
                    self,
                    "Import library",
                    message,
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
            self.items, backup = transfer.restore(
                DATA, library, self.items, self.list.currentRow()
            )
        except (ValueError, OSError, ArithmeticError, RuntimeError) as exc:
            QMessageBox.warning(self, "Import failed", str(exc))
            return
        self.first = False
        self.pending_preview = None
        with QSignalBlocker(self.auto_preview):
            self.auto_preview.setChecked(library.auto)
        self.populate(library.row)
        message = library.summary()
        if backup:
            message += f"\n\nPrevious library saved to\n{backup}"
        QMessageBox.information(self, "Library imported", message)

    def export(self):
        if not self.profile:
            QMessageBox.information(self, "Export", "Assign a PEQ before exporting.")
            return
        suffix = " - " + tunings.title(self.view) if self.item.get("tunings") else ""
        self.write(self.item["name"] + suffix + ".txt", self.view["text"])

    def commit(self, items, i):
        tmp = self.file.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(items, indent=2))
            tmp.replace(self.file)
        except OSError as e:
            QMessageBox.warning(self, "Save failed", str(e))
            return
        self.items = items
        self.populate(i)

    def change(self, item, i):
        items = self.items.copy()
        items[i : i + 1] = [item]
        self.commit(items, i)

    def show_photo(self):
        item = self.item
        self.photo.setFixedSize(74, 74)
        self.photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo.setStyleSheet("border-radius:16px;background:#1c2025;color:#b2bdca")
        self.photo.setToolTip(
            item.get("photo_source", "Manage → Choose picture online")
        )
        if item.get("picture_id") in self.photo_jobs:
            self.photo.setText("Finding picture…")
        elif item["photo"] == "icon.svg" and item.get("photo_model"):
            self.photo.setText("No picture found\n\nManage →\nChoose picture online")
        else:
            self.photo.setPixmap(picture(ROOT / item["photo"], 74))

    def find_photo(self):
        index = self.list.currentRow()
        dlg = PictureChooser(self, self.items[index])
        try:
            if dlg.exec() and dlg.choice:
                self.change(dict(self.items[index], **dlg.choice), index)
        finally:
            dlg.deleteLater()

    def import_picture(self, item, i):
        if item["photo"] != "icon.svg":
            self.change(item, i)
            return
        query = item["photo_model"]
        uid = uuid.uuid4().hex
        item["picture_id"] = uid
        self.photo_jobs[uid] = query
        self.change(item, i)
        if i >= len(self.items) or self.items[i] is not item:
            self.photo_jobs.pop(uid, None)
            return

        def downloaded(result):
            self.photo_jobs.pop(uid, None)
            idx = next(
                (j for j, x in enumerate(self.items) if x.get("picture_id") == uid),
                None,
            )
            if idx is None:
                return
            if result:
                items = self.items.copy()
                items[idx] = dict(items[idx], **result)
                self.commit(items, self.list.currentRow())
            else:
                self.show_photo()

        self.photos.lookup(query, downloaded)

    def choose_photo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose picture", "", "Pictures (*.jpg *.jpeg *.png *.webp)"
        )
        if path:
            image = QPixmap(path)
            dest = DATA / (uuid.uuid4().hex + ".png")
            if image.isNull() or not image.scaled(
                700,
                700,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ).save(str(dest)):
                QMessageBox.warning(self, "Picture", "Could not save this picture.")
                return
            self.change(
                dict(
                    self.item,
                    photo=str(dest),
                    picture_id=uuid.uuid4().hex,
                    photo_source="Custom picture",
                ),
                self.list.currentRow(),
            )

    def remove(self):
        if (
            QMessageBox.question(
                self,
                "Remove local profile",
                "Remove "
                + self.item["name"]
                + (" and all its tunings" if self.item.get("tunings") else "")
                + " from this library? Saved DAC slots are unchanged.",
            )
            == QMessageBox.StandardButton.Yes
        ):
            items = self.items.copy()
            items.pop(self.list.currentRow())
            self.commit(items, 0)

    def duplicate(self):
        self.editor(
            dict(
                self.item, name=self.item["name"] + " copy", picture_id=uuid.uuid4().hex
            ),
            len(self.items),
        )

    def set_auto_preview(self, enabled):
        self.pending_preview = None
        try:
            if enabled:
                self.manual_mode.unlink(missing_ok=True)
            else:
                self.manual_mode.touch()
        except OSError as error:
            QMessageBox.warning(self, "Could not save preview preference", str(error))

    def preview_selection(self):
        if not (self.auto_preview.isChecked() and self.state and self.profile):
            return
        if self.busy:
            # Finish the current USB transfer, then play only the latest choice.
            if self.worker.job[0] == "preview":
                self.pending_preview = self.profile
        elif not self.active(self.profile):
            self.start("preview", self.profile)

    def select_tuning(self, index):
        if self.item and 0 <= index <= len(self.item.get("tunings", [])):
            self.first = False
            self.change(dict(self.item, selected=index), self.list.currentRow())
            if self.item.get("selected", 0) == index:
                self.preview_selection()

    def new_tuning(self):
        self.first = False
        i = self.list.currentRow()
        dlg = SquigDialog(self, self.item)
        try:
            if dlg.exec():
                updated = tunings.append(self.items[i], dlg.result_item)
                self.change(updated, i)
                if (
                    self.items[i] is updated
                    and dlg.to_device
                    and self.state
                    and not self.busy
                ):
                    SlotManager(self).exec()
        finally:
            dlg.deleteLater()

    def update_tuning(self, **changes):
        i = self.item.get("selected", 0)
        if i:
            extra = self.item["tunings"].copy()
            extra[i - 1] = dict(extra[i - 1], **changes)
            updated = dict(self.item, tunings=extra)
        else:
            updated = dict(self.item, **changes)
        self.change(updated, self.list.currentRow())

    def rename_tuning(self):
        name, ok = QInputDialog.getText(
            self, "Rename tuning", "Tuning name", text=tunings.title(self.view)
        )
        name = name.strip()
        if not ok or name == tunings.title(self.view):
            return
        if not name or len(name) > 48 or tunings.unique(self.item, name) != name:
            QMessageBox.warning(
                self, "Tuning name", "Use a unique name of 1–48 characters."
            )
            return
        self.update_tuning(tuning=name)

    def remove_tuning(self):
        i = self.item.get("selected", 0)
        if (
            i
            and QMessageBox.question(
                self,
                "Remove tuning",
                f"Remove {tunings.title(self.view)} from this device’s library? Saved DAC slots are unchanged.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Yes
        ):
            extra = self.item["tunings"].copy()
            extra.pop(i - 1)
            self.change(
                dict(self.item, tunings=extra, selected=0), self.list.currentRow()
            )

    def edit(self):
        if self.item.get("selected"):
            text, ok = QInputDialog.getMultiLineText(
                self, "Edit tuning", tunings.title(self.view), self.view["text"]
            )
            if ok:
                try:
                    parse(text)
                except ValueError as e:
                    QMessageBox.warning(self, "Invalid PEQ", str(e))
                    return
                self.update_tuning(text=text, signature="Custom")
        else:
            self.editor(self.item, self.list.currentRow())

    def moved(self, parent, first, last, destination, row):
        # Let Qt finish moving the persistent editors before rebuilding thumbnails.
        j = row - 1 if row > first else row
        self.first = False
        items = self.items.copy()
        items.insert(j, items.pop(first))
        QTimer.singleShot(0, lambda: self.commit(items, j))

    def review_measurement(self, index, measurement):
        name, source, base, stem = measurement
        target = self.items[index]
        dlg = SquigDialog(self)
        try:
            dlg.load({base: (source, [(name, stem)])})
            dlg.refresh.hide()
            dlg.search.hide()
            dlg.save.hide()
            dlg.setWindowTitle("Save a tuning for " + target["name"])
            dlg.local.setText("Save tuning")
            dlg.name.setPlaceholderText("Tuning name")
            dlg.review_name = tunings.unique(target, "Squiglink · " + source)
            if not dlg.exec():
                return
            result = dlg.result_item
            title = result["name"]
            note = " ".join(result["source"].splitlines())
            variant = {
                "signature": "Squiglink",
                "tuning": tunings.unique(target, title),
                "text": result["text"].rstrip() + f"\n# {note}\n# {result['url']}\n",
            }
            self.first = False
            self.change(tunings.append(self.items[index], variant), index)
        finally:
            dlg.deleteLater()

    def squiglink(self, attach=False):
        dlg = SquigDialog(self)
        i = self.list.currentRow() if attach else len(self.items)
        if attach:
            dlg.search.setText(self.item["name"])
        try:
            if not dlg.exec():
                return
            self.first = False
            item = dlg.result_item
            if not attach:
                for j, prior in enumerate(self.items):
                    if (
                        prior.get("url") == item.get("url")
                        and prior["name"] == item["name"]
                        and prior.get("relative") == item.get("relative")
                        and prior["text"].strip()
                    ):
                        variant = {k: item[k] for k in ("text", "signature", "trim")}
                        variant["tuning"] = tunings.unique(prior, item["tuning"])
                        self.change(tunings.append(prior, variant), j)
                        if dlg.to_device and self.state and not self.busy:
                            SlotManager(self).exec()
                        return
            if attach:
                item["photo"] = self.items[i]["photo"]
            self.import_picture(item, i)
            if len(self.items) > i and (
                self.items[i] is item
                or self.items[i].get("picture_id") == item.get("picture_id")
                and item.get("picture_id")
            ):
                self.list.scrollToItem(self.list.currentItem())
                if dlg.to_device and self.state and not self.busy:
                    SlotManager(self).exec()
        finally:
            dlg.deleteLater()

    def reorder(self, offset):
        i = self.list.currentRow()
        j = i + offset
        if 0 <= j < len(self.items):
            items = self.items.copy()
            items.insert(j, items.pop(i))
            self.commit(items, j)
            self.list.scrollToItem(self.list.currentItem())

    def fill_missing(self):
        if self.busy or not self.item or self.item["kind"] != "IEM":
            return
        self.first = False
        dlg = FillMissing(self, self.list.currentRow())
        try:
            dlg.exec()
        finally:
            dlg.deleteLater()

    def new_device(self):
        dlg = AddDevice(self)
        try:
            if not dlg.exec():
                return
            if dlg.item is None:
                self.editor(
                    {
                        "name": dlg.name.text().strip(),
                        "kind": "IEM",
                        "photo": "icon.svg",
                        "text": "",
                    },
                    len(self.items),
                )
                return
            self.first = False
            index = len(self.items)
            self.import_picture(dlg.item, index)
            if len(self.items) > index:
                self.list.scrollToBottom()
                self.note.setText(
                    "   •   ".join(["Saved Original, V, U and W", *dlg.notes])
                )
        finally:
            dlg.deleteLater()

    def add_autoeq(self):
        if not self.item["text"].strip():
            self.community(True)
            return
        dlg = Catalog(self, DATA, self.item["name"])
        if not dlg.exec():
            return
        name, kind, source, url = dlg.choice
        if kind != self.item["kind"]:
            QMessageBox.warning(self, "Check model", "Choose the same type of device.")
            return
        try:
            variant = tunings.autoeq_variant(self.item, dlg.text, source, url)
            margin, _, warning = tunings.preamp_check(variant["text"])
            pre = parse(variant["text"])["preamp_left"]
            updated = tunings.append(self.item, variant)
        except ValueError as e:
            QMessageBox.warning(self, "AutoEQ", str(e))
            return
        if (
            QMessageBox.question(
                self,
                "Save separate tuning?",
                f"{name} • {source}\nSave as {variant['tuning']} for {self.item['name']}?\n"
                f"Preamp {pre:.1f} dB • {margin:.2f} dB modeled headroom\n{warning}\n"
                "Check the exact model and edition. Your current tuning stays selected.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.change(
                dict(self.item, tunings=updated["tunings"]), self.list.currentRow()
            )

    def community(self, attach=False):
        i = self.list.currentRow() if attach else len(self.items)
        dlg = Catalog(self, DATA, self.item["name"] if attach else "")
        if dlg.exec():
            name, kind, source, url = dlg.choice
            item = (
                self.items[i].copy()
                if attach
                else {"name": name, "kind": kind, "photo": "icon.svg"}
            )
            item.update(
                text=dlg.text,
                source=f"AutoEq • {name} / {source}",
                url=url,
                photo_model=name,
                stock=dlg.stock,
                relative=dlg.relative,
            )
            self.editor(item, i, lookup=True)

    def add(self, attach=False):
        i = self.list.currentRow() if attach else len(self.items)
        path, _ = QFileDialog.getOpenFileName(
            self, "Import stereo APO text", "", "Profiles (*.txt);;All files (*)"
        )
        if path:
            try:
                text = Path(path).read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as e:
                QMessageBox.warning(self, "Import failed", str(e))
                return
            item = (
                self.items[i].copy()
                if attach
                else {"name": Path(path).stem, "kind": "IEM", "photo": "icon.svg"}
            )
            item.update(text=text)
            self.editor(item, i)

    def editor(self, item, i, lookup=False):
        dlg = QDialog(self)
        dlg.setWindowTitle("Local profile")
        dlg.resize(650, 470)
        layout = box(dlg, True, 18)
        name = QLineEdit(item["name"])
        name.setMaxLength(150)
        name.setPlaceholderText("Brand and model")
        kind = QComboBox()
        kind.addItems(["IEM", "Headphones"])
        kind.setCurrentText(item["kind"])
        txt = QPlainTextEdit(item["text"])
        txt.setPlaceholderText(
            "Optional stereo PEQ. Leave blank for an unconfigured device.\n\nExample format\nPreamp: -3.0 dB\nFilter 1: ON PK Fc 1000 Hz Gain -1.0 dB Q 1.00"
        )
        txt.setStyleSheet("font:14px monospace")
        if item.get("source"):
            source = label(item["source"], 13, ACCENT)
            source.setWordWrap(True)
            layout.addWidget(source)
        if lookup:
            sound = label(tonality.display(tonality.summary(item)), 13, GREEN)
            sound.setWordWrap(True)
            layout.addWidget(sound)
        for w in [
            name,
            kind,
            label(
                "Stereo APO text   •   Changes stay local until you apply a profile."
            ),
            txt,
            button("Save to library", dlg.accept),
        ]:
            layout.addWidget(w)
        while dlg.exec():
            try:
                if item.get("tunings") and not txt.toPlainText().strip():
                    raise ValueError("Keep the original PEQ while other tunings exist.")
                if txt.toPlainText().strip():
                    parse(txt.toPlainText())
                if not name.text().strip():
                    raise ValueError("Enter a name.")
            except ValueError as e:
                QMessageBox.warning(self, "Check profile", str(e))
                continue
            save = self.import_picture if lookup else self.change
            save(
                dict(
                    item,
                    name=name.text().strip(),
                    kind=kind.currentText(),
                    text=txt.toPlainText(),
                ),
                i,
            )
            break


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(str(ROOT / "icon.svg")))
    app.setDesktopFileName("dx5-studio")
    lock = QLockFile(str(DATA / "app.lock"))
    if not lock.tryLock():
        QMessageBox.information(None, "DX5 Studio", "DX5 Studio is already running.")
        sys.exit()
    window = Studio()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
