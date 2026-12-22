"""Read-only, log-frequency PEQ response display."""

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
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


class PlotButton(QPushButton):
    def __init__(self, parent, kind, tip):
        super().__init__(parent)
        self.kind = kind
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(82 if kind == "bands" else 30, 28)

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
        if self.kind == "bands":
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
        self.bands.toggled.connect(self.update)

    def resizeEvent(self, event):
        self.expand.move(self.width() - 46, 12)
        self.bands.move(self.width() - 136, 12)

    def set_bands(self, bands):
        self.hover = None
        self.values = tuple(response(bands, N))
        self.peak = max(range(N), key=self.values.__getitem__)
        self.paths = None
        self.filters = [
            (i, b) for i, b in enumerate(bands) if b["enabled"] and b["gain_db"]
        ]
        self.layers = None
        self.setAccessibleDescription(
            f"Peak {db(self.values[self.peak])} at {freq_text(frequency(self.peak))}. Click to pin the probe. Escape releases it."
        )
        self.update()

    def plot_rect(self):
        return QRectF(54, 77, self.width() - 86, self.height() - 116)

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
        right, bottom = rect.right(), rect.bottom()
        zero = rect.center().y()
        idx = self.pin if self.pin is not None else self.hover
        show = self.bands.isChecked()
        if show and self.layers is None:
            self.layers = [(i, tuple(response([b], N))) for i, b in self.filters]
        limit = max(map(abs, self.values))
        if show:
            limit = max([limit] + [max(map(abs, values)) for _, values in self.layers])
        bound = max(6, math.ceil((limit + 0.35) / 3) * 3)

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

        panel = QLinearGradient(0, 0, 0, h)
        panel.setColorAt(0, QColor("#1d222a"))
        panel.setColorAt(1, QColor("#15191f"))
        p.setBrush(panel)
        p.setPen(QColor("#323842"))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 13, 13)
        # Header with a response glyph and a live readout.
        mark = QPainterPath(QPointF(16, 27))
        mark.cubicTo(22, 27, 23, 17, 27, 19)
        mark.cubicTo(31, 20, 29, 32, 38, 30)
        p.strokePath(mark, QPen(QColor("#ffb572"), 2.2))
        label(p, QRectF(48, 4, 165, 24), "Filter response", "#f6f8fb", 16, 700, LEFT)
        label(
            p,
            QRectF(48, 26, 175, 18),
            "48 kHz  ·  Before preamp",
            "#a1adbc",
            11,
            400,
            LEFT,
        )
        at = self.peak if idx is None else idx
        tag = (
            "PINNED" if self.pin is not None else "PROBE" if idx is not None else "PEAK"
        )
        p.setPen(QColor("#343c46"))
        p.setBrush(QColor("#12171d"))
        p.drawRoundedRect(QRectF(w - 377, 10, 228, 32), 7, 7)
        label(p, QRectF(w - 374, 10, 59, 32), tag, "#b2bdcc", 10, 600, CENTER, 0.8)
        label(p, QRectF(w - 316, 10, 78, 32), db(self.values[at]), "#ffc182", 13, 700)
        p.fillRect(QRectF(w - 235, 18, 1, 16), QColor("#3a444f"))
        label(
            p, QRectF(w - 233, 10, 83, 32), freq_text(frequency(at)), "#e3ebf4", 13, 600
        )
        p.fillRect(QRectF(16, 51, w - 32, 1), QColor("#323a44"))
        for low, high, name in REGIONS:
            mid = (x(low) + x(high)) / 2
            label(
                p, QRectF(mid - 45, 53, 90, 22), name, "#a2adbc", 10, 600, CENTER, 1.1
            )
            if low != 20:
                p.fillRect(QRectF(x(low), 60, 1, 9), QColor("#47505b"))
        label(p, QRectF(5, 53, 38, 22), "dB", "#9daabe", 11, 600, RIGHT)
        p.fillRect(rect, QColor("#10151b"))
        for decade in (10, 100, 1000, 10000):
            for digit in range(1, 10):
                f = decade * digit
                if 20 <= f <= 20000:
                    xp = round(x(f))
                    p.fillRect(
                        QRectF(xp, top, 1, rect.height()),
                        QColor("#303944" if f in TICKS else "#1e262f"),
                    )
        for (low, high, _), ink in zip(
            REGIONS, ("#8b89bf", "#6897b6", "#529e9f", "#cda170", "#b17e84")
        ):
            p.fillRect(
                QRectF(x(low) + 1, top - 1, x(high) - x(low) - 2, 1.5), QColor(ink)
            )
        steps = min(bound // 3, 6) if rect.height() >= 180 else 2
        for i in range(-steps, steps + 1):
            value = bound * i / steps
            yp = round(y(value))
            p.fillRect(
                QRectF(left, yp, rect.width(), 1),
                QColor(
                    "transparent" if i == steps else "#53606f" if not i else "#29313b"
                ),
            )
            if steps <= 5 or rect.height() >= 260 or i % 2 == 0:
                text = f"{value:+g}".replace("-", "−") if i else "0"
                label(
                    p,
                    QRectF(2, yp - 10, 41, 20),
                    text,
                    "#dce4ee" if not i else "#adb9c8",
                    12,
                    500,
                    RIGHT,
                )
        for f in TICKS:
            text = "20 Hz" if f == 20 else str(f) if f < 1000 else f"{f // 1000}k"
            label(p, QRectF(x(f) - 22, bottom + 6, 44, 22), text, "#b3bfce", 12)

        p.save()
        p.setClipRect(rect.adjusted(-1, -2, 1, 2))
        # Reuse paths as the pointer moves across a fixed plot.
        key = (w, h, show)
        if not self.paths or self.paths[0] != key:
            self.paths = (
                key,
                trace(self.values),
                [(i, trace(v)) for i, v in self.layers] if show else [],
            )
        _, path, layers = self.paths
        fill = QPainterPath(path)
        fill.lineTo(right, zero)
        fill.lineTo(left, zero)
        fill.closeSubpath()
        shade = QLinearGradient(0, top, 0, bottom)
        for stop, color in [
            (0, "#b8ff903a"),
            (0.49, "#26ffa749"),
            (0.51, "#1965cfe7"),
            (1, "#8f43b8d9"),
        ]:
            shade.setColorAt(stop, QColor(color))
        p.fillPath(fill, shade)
        if show:
            for i, line in layers:
                col = QColor(COLORS[i % len(COLORS)])
                col.setAlpha(190)
                p.strokePath(line, QPen(col, 1.25))
        for size, col in [(10, "#0cff9b3d"), (5, "#21ff933c"), (2.35, "#ffb262")]:
            p.strokePath(path, QPen(QColor(col), size, join=Qt.PenJoinStyle.RoundJoin))
        p.restore()
        if idx is not None or (not show and self.values[at] > 0.05):
            pos = QPointF(left + rect.width() * at / (N - 1), y(self.values[at]))
            if idx is not None:
                p.setPen(QPen(QColor("#ccd0d9"), 1, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(pos.x(), top), QPointF(pos.x(), bottom))
                p.drawLine(QPointF(left, pos.y()), pos)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#35ffaf60"))
            p.drawEllipse(pos, 9, 9)
            p.setPen(QPen(QColor("#ffbd77"), 2))
            p.setBrush(QColor("#14171d" if idx is None else "#ffffff"))
            p.drawEllipse(pos, 4, 4)
        if show:
            self.draw_markers(p, rect, zero, bound)
        p.end()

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
