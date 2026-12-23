"""Read-only, log-frequency PEQ response display."""

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QTransform,
)
from PyQt6.QtWidgets import QPushButton, QWidget

from app_paths import FONT
from engine import response

TICKS = (20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000)
REGIONS = (
    (20, 60, "SUB BASS"),
    (60, 250, "BASS"),
    (250, 2000, "MIDS"),
    (2000, 6000, "PRESENCE"),
    (6000, 20000, "TREBLE"),
)
COLORS = (
    "#989bff",
    "#86adff",
    "#63caff",
    "#54d6d5",
    "#71e2b1",
    "#c4dc7a",
    "#ffd57e",
    "#ff9d79",
    "#fb86a5",
    "#dc94fc",
)
# Frequency colors are shared by the region key, mesh, and probe.
SPECTRUM = ("#559cff", "#44d9ff", "#50e6ca", "#ffcf78", "#ff954e", "#ff7478")
TUNING_COLORS = {
    "Original": "#64dcff",
    "V": "#ffad55",
    "U": "#63efaa",
    "W": "#ee91ff",
}
AUTOEQ_COLORS = ("#ff7187", "#ffea75", "#979aff", "#43e4db", "#ff92cf", "#acf478")


def autoeq_color(index):
    if index < len(AUTOEQ_COLORS):
        return AUTOEQ_COLORS[index]
    return QColor.fromHsvF((index * 0.618033989) % 1, 0.62, 1).name()


N = 1801
CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def fraction(hz):
    return math.log10(hz / 20) / 3


def frequency(index):
    return 20 * 1000 ** (index / (N - 1))


def freq_text(hz):
    return f"{hz / 1000:.2f} kHz" if hz >= 1000 else f"{hz:.1f} Hz"


def db(value):
    return f"{value:+.2f} dB".replace("-", "−") if abs(value) >= 0.005 else "0.00 dB"


def label(p, rect, text, color, size=11, weight=500, align=CENTER, spacing=0):
    font = QFont(FONT)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(rect, align, text)


def spectrum(rect, alpha=255):
    paint = QLinearGradient(rect.topLeft(), rect.topRight())
    for i, code in enumerate(SPECTRUM):
        color = QColor(code)
        color.setAlpha(alpha)
        paint.setColorAt(i / (len(SPECTRUM) - 1), color)
    return QBrush(paint)


def accent(t):
    u = t * (len(SPECTRUM) - 1)
    i = min(int(u), len(SPECTRUM) - 2)
    a, b = (QColor(c).getRgb()[:3] for c in SPECTRUM[i : i + 2])
    return QColor(*(round(v + (w - v) * (u - i)) for v, w in zip(a, b)))


class PlotButton(QPushButton):
    def __init__(self, parent, kind, tip):
        super().__init__(parent)
        self.kind = kind
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize({"compare": 78, "bands": 78, "depth": 43}.get(kind, 30), 28)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = self.isChecked()
        ink = "#ffbc7b" if active else "#dde4ef"
        p.setPen(
            QColor("#ffa75b" if self.hasFocus() else "#825636" if active else "#404750")
        )
        p.setBrush(
            QColor(
                "#473322" if active else "#353d47" if self.underMouse() else "#242a32"
            )
        )
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        p.setPen(QPen(QColor(ink), 1.5, cap=Qt.PenCapStyle.RoundCap))
        if self.kind == "depth":
            label(p, QRectF(self.rect()), "3D", ink, 12, 700)
        elif self.kind == "compare":
            label(p, QRectF(self.rect()), "Compare", ink, 12, 600)
        elif self.kind == "bands":
            for x, h in enumerate((3, 6, 4, 2)):
                p.drawLine(11 + x * 4, 14 - h, 11 + x * 4, 14 + h)
            label(p, QRectF(30, 0, 46, 28), "Bands", ink, 12, 600)
        else:
            for dx in (-1, 1):
                for dy in (-1, 1):
                    r = 2 if active else 6
                    s = 6 if active else 2
                    p.drawLine(15 + dx * r, 14 + dy * r, 15 + dx * s, 14 + dy * r)
                    p.drawLine(15 + dx * r, 14 + dy * r, 15 + dx * r, 14 + dy * s)


class CurveButton(QPushButton):
    """A legend entry. Checking it affects only the plot."""

    def __init__(self, parent, name):
        super().__init__(name, parent)
        self.setAccessibleName(f"Show {name} curve")
        self.setCheckable(True)
        self.setChecked(True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.hide()
        self.clicked.connect(parent.refresh_legend)

    def paintEvent(self, event):
        plot = self.parentWidget()
        name = self.text()
        visible = self.isChecked()
        primary = name == plot.lead
        color = QColor(plot.colors[name] if visible else "#99a8ba")
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cell = QRectF(self.rect())
        if primary or self.underMouse() or self.hasFocus():
            wash = QColor(color)
            wash.setAlpha(45 if self.underMouse() or self.hasFocus() else 25)
            p.fillRect(cell, wash)
        if primary:
            p.fillRect(cell.adjusted(0, 24, 0, 0), color)
        if self.hasFocus():
            p.setPen(color)
            p.drawRect(cell.adjusted(1, 1, -1, -1))
        title = name.removeprefix("AutoEQ · ").removeprefix("Squiglink · ")
        suffix = "  ·  Hidden"
        if visible and name in plot.curves:
            suffix = "  " + db(plot.curves[name][plot.reading_index()])
        font = QFont(FONT)
        font.setPixelSize(
            10 if cell.width() < 135 else 11 if cell.width() < 190 else 12
        )
        font.setWeight(QFont.Weight.Bold if primary else QFont.Weight.DemiBold)
        p.setFont(font)
        metrics = p.fontMetrics()
        room = self.width() - 22 - metrics.horizontalAdvance(suffix)
        text = (
            metrics.elidedText(title, Qt.TextElideMode.ElideMiddle, max(0, room))
            + suffix
        )
        p.setPen(color)
        p.drawText(cell.adjusted(16, 0, -2, 0), CENTER, text)
        # Keep the visibility indicator beside its label in expanded views.
        dot_x = max(6, (cell.width() - p.fontMetrics().horizontalAdvance(text)) / 2 - 4)
        p.setPen(QPen(color, 1.4))
        if visible:
            p.setBrush(color)
        p.drawEllipse(QPointF(dot_x, 13), 3.5, 3.5)


class ResponsePlot(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(228)
        self.setMouseTracking(True)
        self.setStatusTip(
            "Click to pin a frequency. Click again or press Esc to release it."
        )
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setAccessibleName("Filter response, 20 Hz to 20 kHz before preamp")
        self.values = ()
        self.hover = None
        self.pin = None
        self.bands = PlotButton(self, "bands", "Show individual filter responses")
        self.expand = PlotButton(self, "expand", "Expand or restore chart")
        self.depth = PlotButton(
            self,
            "depth",
            "Toggle 3D depth. The bright front edge shows the modeled gain.",
        )
        self.compare = PlotButton(
            self,
            "compare",
            "Compare saved tunings at the same frequency without changing playback",
        )
        self.sources = {}
        self.curves = {}
        self.peaks = {}
        self.visible_keys = ()
        self.lead = None
        self.legend = {}
        self.colors = {}
        self.extra_rows = 0
        self.source_labels = []
        self.compare.hide()
        self.compare.toggled.connect(lambda on: self.switch_mode(on, self.bands))
        self.bands.toggled.connect(lambda on: self.switch_mode(on, self.compare))
        self.depth.setChecked(True)
        self.depth.toggled.connect(self.update)

        self.cache = None

    def resizeEvent(self, event):
        self.expand.move(self.width() - 46, 12)
        self.bands.move(self.width() - 132, 12)
        self.depth.move(self.width() - 183, 12)

        self.compare.move(self.width() - 269, 12)
        self.position_legend()

    def position_legend(self):
        rect = self.plot_rect()
        quick = [key for key in self.sources if key in TUNING_COLORS]
        extras = [key for key in self.sources if key not in TUNING_COLORS]
        columns = max(1, int(rect.width() // 163))
        rows = [quick]
        self.source_labels = []
        if self.compare.isChecked():
            for source in ("AutoEQ", "Squiglink", "Custom"):
                group = [key for key in extras if key.startswith(source + " · ")]
                for i in range(0, len(group), columns):
                    rows.append(group[i : i + columns])
                    self.source_labels.append(source)
        self.extra_rows = len(self.source_labels)
        self.setMinimumHeight(228 + self.extra_rows * 26)
        for row, names in enumerate(rows):
            for i, name in enumerate(names):
                width = rect.width() / len(names)
                left = round(i * width)
                self.legend[name].setGeometry(
                    int(rect.left()) + left,
                    52 + row * 26,
                    round((i + 1) * width) - left,
                    26,
                )

    def refresh_legend(self):
        # Keep visibility separate from the playback selection, even when
        # switching quick tunings or temporarily inspecting individual bands.
        self.visible_keys = tuple(
            name for name in self.sources if self.legend[name].isChecked()
        )
        if self.sources and not self.visible_keys:
            self.visible_keys = tuple(self.sources)
            for name in self.sources:
                self.legend[name].setChecked(True)
        self.lead = (
            self.active_key
            if self.active_key in self.visible_keys
            else next(iter(self.visible_keys), None)
        )
        for name, button in self.legend.items():
            last = self.visible_keys == (name,)
            button.setEnabled(not last)
            button.setCursor(
                Qt.CursorShape.ArrowCursor
                if last
                else Qt.CursorShape.PointingHandCursor
            )
            action = "Hide" if button.isChecked() else "Show"
            button.setToolTip(
                f"{name} • Show another curve first"
                if last
                else f"{action} {name} without changing playback"
            )
            button.setVisible(self.compare.isChecked() and name in self.sources)
        self.hover = None
        self.update()

    def reading_index(self):
        if self.pin is not None:
            return self.pin
        if self.hover is not None:
            return self.hover
        if self.compare.isChecked() and self.lead in self.curves:
            return self.peaks[self.lead]
        return self.peak

    def switch_mode(self, enabled, other):
        if enabled:
            other.setChecked(False)
        self.position_legend()
        self.refresh_legend()

    def set_bands(self, bands, comparison=None, active_key=None):
        self.active_key = active_key
        comparison = comparison or {}
        extras = [key for key in comparison if key not in TUNING_COLORS]
        self.colors = {
            **TUNING_COLORS,
            **{name: autoeq_color(i) for i, name in enumerate(extras)},
        }
        sources = {name: comparison[name] for name in self.colors if name in comparison}
        if list(sources.items()) != list(self.sources.items()):
            # Reuse curves while switching playback, but never reuse a different device's measurements.
            self.curves = {}
            self.peaks = {}
            for button in self.legend.values():
                button.hide()
                button.deleteLater()
            self.legend = {name: CurveButton(self, name) for name in sources}
        self.sources = sources
        available = active_key in self.sources and len(self.sources) > 1
        self.compare.setVisible(available)
        if not available:
            self.compare.setChecked(False)
        self.position_legend()
        self.refresh_legend()
        self.values = self.curves.get(active_key) or tuple(response(bands, N))
        self.peak = max(range(N), key=self.values.__getitem__)
        self.flat = max(self.values) - min(self.values) < 0.005
        self.cache = None
        self.filters = [
            (i, b) for i, b in enumerate(bands) if b["enabled"] and b["gain_db"]
        ]
        self.layers = None
        self.setAccessibleDescription(
            f"Peak {db(self.values[self.peak])} at {freq_text(frequency(self.peak))}. Click to pin the probe. Escape releases it."
        )
        self.update()

    def plot_rect(self):
        offset = self.extra_rows * 26
        return QRectF(50, 80 + offset, self.width() - 81, self.height() - 118 - offset)

    def index_at(self, pos):
        rect = self.plot_rect()
        if rect.contains(pos):
            return round((pos.x() - rect.left()) / rect.width() * (N - 1))

    def mouseMoveEvent(self, event):
        self.hover = self.index_at(event.position())
        self.setCursor(
            Qt.CursorShape.CrossCursor
            if self.hover is not None
            else Qt.CursorShape.ArrowCursor
        )
        self.update()

    def leaveEvent(self, event):
        self.hover = None
        self.update()

    def mousePressEvent(self, event):
        idx = self.index_at(event.position())
        if idx is not None and event.button() == Qt.MouseButton.LeftButton:
            self.pin = idx if self.pin is None else None
            self.hover = idx
            self.update()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.pin is not None:
            self.pin = None
            self.update()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        if not self.values:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        rect = self.plot_rect()
        left, top = rect.left(), rect.top()
        bottom = rect.bottom()
        zero = rect.center().y()
        idx = self.pin if self.pin is not None else self.hover
        show = self.bands.isChecked()
        if show and self.layers is None:
            self.layers = [(i, tuple(response([b], N))) for i, b in self.filters]
        comparing = self.compare.isChecked()
        if comparing and not self.curves:
            self.curves = {
                name: self.values
                if name == self.active_key
                else tuple(response(bands, N))
                for name, bands in self.sources.items()
            }
            self.peaks = {
                name: max(range(N), key=values.__getitem__)
                for name, values in self.curves.items()
            }
        # Keep the dB scale stable as traces are hidden and restored.
        limit = max(map(abs, self.values))
        if comparing:
            limit = max(max(map(abs, values)) for values in self.curves.values())
        if show:
            limit = max([limit] + [max(map(abs, values)) for _, values in self.layers])
        bound = max(6, math.ceil((limit + 0.35) / 3) * 3)

        def y(value):
            return zero - value * rect.height() / (2 * bound)

        panel = QLinearGradient(0, 0, 0, h)
        panel.setColorAt(0, QColor("#262d37"))
        panel.setColorAt(0.22, QColor("#192029"))
        panel.setColorAt(1, QColor("#121820"))
        p.setBrush(panel)
        p.setPen(QColor("#414c59"))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 13, 13)
        # Cache the surface at native device resolution. Pointer motion changes
        # only the live readout, guide lines and probe.
        dpr = self.devicePixelRatioF()
        key = (w, h, dpr, show, self.depth.isChecked(), comparing, self.visible_keys)
        if self.cache is None or self.cache[0] != key:
            pixmap = QPixmap(math.ceil(w * dpr), math.ceil(h * dpr))
            pixmap.setDevicePixelRatio(dpr)
            pixmap.fill(Qt.GlobalColor.transparent)
            canvas = QPainter(pixmap)
            canvas.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.draw_surface(canvas, rect, bound, show)
            canvas.end()
            self.cache = key, pixmap
        p.drawPixmap(0, 0, self.cache[1])
        at = self.reading_index()
        values = self.curves[self.lead] if comparing else self.values
        tag = (
            "PINNED" if self.pin is not None else "PROBE" if idx is not None else "PEAK"
        )
        tone = QColor(self.colors[self.lead]) if comparing else accent(at / (N - 1))
        controls = 194 if self.compare.isHidden() else 280
        compact = w - controls < 451
        offset = 15 if compact else 49
        if not compact:
            mark = QPainterPath(QPointF(15, 28))
            mark.cubicTo(22, 28, 23, 16, 27, 19)
            mark.cubicTo(31, 20, 29, 33, 39, 30)
            p.strokePath(mark, QPen(spectrum(QRectF(15, 0, 24, 1)), 2.4))
        label(
            p,
            QRectF(offset, 4, 155, 24),
            "Filter response",
            "#f3f7fc",
            15 if compact else 16,
            700,
            LEFT,
        )
        label(
            p,
            QRectF(offset, 26, 158, 17),
            "48 kHz  ·  Before preamp",
            "#a9b6c7",
            11,
            400,
            LEFT,
        )
        width = min(210 if compact else 238, w - controls - 160)
        box = QRectF(w - controls - width, 9, width, 34)
        recess = QLinearGradient(box.topLeft(), box.bottomLeft())
        recess.setColorAt(0, QColor("#080e16"))
        recess.setColorAt(1, QColor("#141e29"))
        p.setPen(QColor("#3b4756"))
        p.setBrush(recess)
        p.drawRoundedRect(box, 7, 7)
        if not compact:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tone)
            p.drawEllipse(QPointF(box.left() + 13, 26), 3, 3)
        if width < 205:
            label(
                p,
                box.adjusted(0, 0, 0, -16),
                tag + "  " + freq_text(frequency(at)),
                "#c2cddb",
                10,
                600,
            )
            label(p, box.adjusted(0, 15, 0, 0), db(values[at]), tone, 12, 700)
        else:
            tag_width = 52 if compact else 72
            label(
                p,
                QRectF(
                    box.left() + (0 if compact else 9),
                    9,
                    tag_width - (0 if compact else 9),
                    34,
                ),
                tag,
                "#c2cddb",
                10,
                600,
                CENTER,
                0.6,
            )
            label(
                p,
                QRectF(box.left() + tag_width, 9, box.width() - tag_width - 85, 34),
                db(values[at]),
                tone,
                12 if compact else 13,
                700,
            )
            p.fillRect(QRectF(box.right() - 85, 18, 1, 16), QColor("#374655"))
            label(
                p,
                QRectF(box.right() - 84, 9, 84, 34),
                freq_text(frequency(at)),
                "#eef3fa",
                12 if compact else 13,
                600,
            )
        if comparing:
            self.draw_comparison_probe(p, rect, at, y)
            p.end()
            return
        if idx is not None or (not show and not self.flat):
            pos = QPointF(left + rect.width() * at / (N - 1), y(self.values[at]))
            if idx is not None:
                guide = QColor(tone)
                guide.setAlpha(175)
                p.setPen(QPen(guide, 1, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(pos.x(), top), QPointF(pos.x(), bottom))
                p.drawLine(QPointF(left, pos.y()), pos)
            light = QRadialGradient(pos, 17)
            light.setColorAt(0, tone)
            light.setColorAt(1, Qt.GlobalColor.transparent)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(light)
            p.drawEllipse(pos, 17, 17)
            p.setBrush(QColor("#0b111b"))
            p.setPen(QPen(tone, 1.5))
            p.drawEllipse(pos, 5, 5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#fffdfa"))
            p.drawEllipse(pos, 2.5, 2.5)
        p.end()

    def draw_comparison_probe(self, p, rect, at, y):
        x = rect.left() + rect.width() * at / (N - 1)
        p.setPen(QPen(QColor("#9db4ca"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        for name in sorted(self.visible_keys, key=lambda k: k == self.lead):
            pos = QPointF(x, y(self.curves[name][at]))
            radius = 5 if name == self.lead else 3.4
            p.setPen(QPen(QColor("#08111d"), 1.5))
            p.setBrush(QColor(self.colors[name]))
            p.drawEllipse(pos, radius, radius)
            if name == self.lead:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(pos, 2, 2)

    def draw_surface(self, p, rect, bound, show):
        left, top = rect.left(), rect.top()
        right, bottom = rect.right(), rect.bottom()
        zero = rect.center().y()
        depth = self.depth.isChecked()

        def x(hz):
            return left + rect.width() * fraction(hz)

        def y(value):
            return zero - value * rect.height() / (2 * bound)

        def trace(values):
            path = QPainterPath(QPointF(left, y(values[0])))
            dx = rect.width() / (len(values) - 1)
            for j, v in enumerate(values[1:], 1):
                path.lineTo(left + dx * j, y(v))
            return path

        p.fillRect(QRectF(16, 51, self.width() - 32, 1), QColor("#384451"))
        label(p, QRectF(3, 53, 37, 24), "dB", "#acbbca", 11, 600, RIGHT)
        comparing = self.compare.isChecked()
        for i, source in enumerate(self.source_labels):
            top_row = 78 + i * 26
            label(p, QRectF(1, top_row + 1, left - 2, 24), source, "#c3cede", 10, 600)
            p.fillRect(QRectF(left, top_row, rect.width(), 1), QColor("#384451"))
        for low, high, name in () if comparing else REGIONS:
            mid = (x(low) + x(high)) / 2
            tint = accent(fraction(math.sqrt(low * high))).lighter(112)
            label(p, QRectF(mid - 45, 53, 90, 24), name, tint, 10, 600, CENTER, 1)
            p.fillRect(
                QRectF(x(low) + 1, top - 2, x(high) - x(low) - 2, 1.5),
                spectrum(rect, 180),
            )
        bed = QLinearGradient(0, top, 0, bottom)
        for stop, col in [(0, "#080e17"), (0.48, "#111c29"), (1, "#090f18")]:
            bed.setColorAt(stop, QColor(col))
        p.fillRect(rect, bed)
        for decade in (10, 100, 1000, 10000):
            for digit in range(1, 10):
                f = decade * digit
                if 20 <= f <= 20000:
                    xp = round(x(f))
                    p.fillRect(
                        QRectF(xp, top, 1, rect.height()),
                        QColor("#293748" if f in TICKS else "#182431"),
                    )
                    p.fillRect(
                        QRectF(xp, bottom, 1, 4 if f in TICKS else 2),
                        QColor("#556577" if f in TICKS else "#324152"),
                    )
        steps = min(bound // 3, 6) if rect.height() >= 180 else 2
        for i in range(-steps, steps + 1):
            value = bound * i / steps
            yp = round(y(value))
            if i != steps:
                p.fillRect(
                    QRectF(left, yp, rect.width(), 1),
                    QColor("#536478" if not i else "#293748"),
                )
            if steps <= 5 or rect.height() >= 260 or i % 2 == 0:
                text = f"{value:+g}".replace("-", "−") if i else "0"
                label(
                    p,
                    QRectF(0, yp - 10, 40, 20),
                    text,
                    "#eef6ff" if not i else "#afbdcd",
                    12,
                    600 if not i else 500,
                    RIGHT,
                )
        for f in TICKS:
            text = "20 Hz" if f == 20 else str(f) if f < 1000 else f"{f // 1000}k"
            label(p, QRectF(x(f) - 22, bottom + 6, 44, 22), text, "#bbc9da", 12)
        p.save()
        p.setClipRect(rect.adjusted(-1, -0.5, 1, 1))
        if comparing:
            # Draw the projection first so every front edge stays readable.
            paths = {name: trace(self.curves[name]) for name in self.visible_keys}
            lead_values = self.curves[self.lead]
            if depth and max(lead_values) - min(lead_values) >= 0.005:
                self.draw_mesh(
                    p,
                    rect,
                    paths[self.lead],
                    y,
                    False,
                    self.colors[self.lead],
                    lead_values,
                )
            for name in sorted(paths, key=lambda k: k == self.lead):
                active = name == self.lead
                color = QColor(self.colors[name])
                color.setAlpha(42 if active else 24)
                p.strokePath(paths[name], QPen(color, 7 if active else 5))
                p.strokePath(
                    paths[name], QPen(QColor("#aa07101b"), 4 if active else 3.3)
                )
                color.setAlpha(255)
                p.strokePath(paths[name], QPen(color, 2.8 if active else 1.9))
            p.restore()
            return
        path = trace(self.values)
        area = QPainterPath(path)
        area.lineTo(right, zero)
        area.lineTo(left, zero)
        area.closeSubpath()
        p.fillPath(area, spectrum(rect, 32 if show else 56))
        if depth and not self.flat:
            self.draw_mesh(p, rect, path, y, show)
        if show:
            for i, values in self.layers:
                col = QColor(COLORS[i % len(COLORS)])
                col.setAlpha(205)
                p.strokePath(trace(values), QPen(col, 1.3))
        for width, alpha in ((15, 9), (8, 19), (4, 53), (2.6, 255)):
            p.strokePath(
                path, QPen(spectrum(rect, alpha), width, join=Qt.PenJoinStyle.RoundJoin)
            )
        p.strokePath(path.translated(0, -0.5), QPen(QColor("#88ffffff"), 0.9))
        p.restore()
        if show:
            self.draw_markers(p, rect, zero, bound)

    def draw_mesh(self, p, rect, path, y, show, tint=None, values=None):
        """A decorative rear projection of the response. The front stays true to scale."""

        if values is None:
            values = self.values

        def brush(alpha):
            if not tint:
                return spectrum(rect, alpha)
            color = QColor(tint)
            color.setAlpha(alpha)
            return QBrush(color)

        p.save()
        p.setOpacity(0.39 if show else 1)
        depth = min(52, rect.height() * 0.14)

        # The back edge recedes towards a common point just above the plot.
        def project(t):
            scale = 1 - t * depth / rect.height() * 0.44
            return QTransform(
                scale,
                0,
                0,
                scale,
                rect.center().x() * (1 - scale),
                rect.top() * (1 - scale) - depth * 0.68 * t,
            )

        rear = project(1)
        back = rear.map(path)
        sheet = QPainterPath(path)
        sheet.connectPath(back.toReversed())
        sheet.closeSubpath()
        p.fillPath(sheet, brush(46))
        count = max(4, round(depth / 4))
        for i in range(count, 0, -1):
            t = i / count
            p.strokePath(project(t).map(path), QPen(brush(round(125 - 87 * t)), 0.95))
        p.setPen(QPen(brush(72), 0.8))
        for j in range(0, N, max(1, round(7 * (N - 1) / rect.width()))):
            pos = QPointF(rect.left() + rect.width() * j / (N - 1), y(values[j]))
            p.drawLine(pos, rear.map(pos))
        # Soft falloff beneath the illuminated rim.
        wall = QPainterPath(path)
        wall.lineTo(rect.bottomRight())
        wall.lineTo(rect.bottomLeft())
        wall.closeSubpath()
        p.setClipPath(wall, Qt.ClipOperation.IntersectClip)
        # Shade the front face vertically, following the local curve height.
        # Pixel columns avoid widening narrow peaks with a thick stroke.
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        falloff = min(135, rect.height() * 0.46)
        for column in range(int(rect.width())):
            t = (column + 0.5) / rect.width()
            u = t * (N - 1)
            j = int(u)
            edge = y(values[j] + (u - j) * (values[j + 1] - values[j]))
            color = QColor(tint) if tint else accent(t)
            fade = QLinearGradient(0, edge, 0, edge + falloff)
            for stop, alpha in ((0, 97), (0.13, 61), (0.41, 27), (0.72, 10), (1, 0)):
                color.setAlpha(alpha)
                fade.setColorAt(stop, color)
            p.fillRect(QRectF(rect.left() + column, edge - 1, 1, falloff + 1), fade)
        p.restore()

    def draw_markers(self, p, rect, zero, bound):
        """Label individual responses at the filter frequency, including shelves."""
        used = []
        for (i, b), (_, values) in zip(self.filters, self.layers):
            t = fraction(b["freq_hz"])
            anchor = QPointF(
                rect.left() + t * rect.width(),
                zero - values[round(t * (N - 1))] * rect.height() / (2 * bound),
            )
            ink = QColor(COLORS[i % len(COLORS)])
            # Move crowded labels just enough to keep their numbers legible.
            for distance in range(0, 240, 22):
                for sign in (1, -1):
                    x = min(
                        rect.right() - 10,
                        max(rect.left() + 10, anchor.x() + distance * sign),
                    )
                    y = min(rect.bottom() - 10, max(rect.top() + 10, anchor.y()))
                    point = QPointF(x, y)
                    if all(math.hypot(x - q.x(), y - q.y()) >= 21 for q in used):
                        break
                else:
                    continue
                break
            used.append(point)
            p.setPen(QPen(ink, 1.2))
            if (point - anchor).manhattanLength() > 10:
                p.drawLine(anchor, point)
                p.setBrush(ink)
                p.drawEllipse(anchor, 2, 2)
            p.setBrush(QColor("#121820"))
            p.drawEllipse(point, 9, 9)
            label(p, QRectF(x - 10, y - 10, 20, 20), str(i + 1), ink, 10, 700)
