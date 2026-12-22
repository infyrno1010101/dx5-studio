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
        self.setFixedSize(78 if kind == "bands" else 43 if kind == "depth" else 30, 28)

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
        self.depth.setChecked(True)
        self.depth.toggled.connect(self.update)
        self.bands.toggled.connect(self.update)
        self.cache = None

    def resizeEvent(self, event):
        self.expand.move(self.width() - 46, 12)
        self.bands.move(self.width() - 132, 12)
        self.depth.move(self.width() - 183, 12)

    def set_bands(self, bands):
        self.hover = None
        self.values = tuple(response(bands, N))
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
        return QRectF(50, 80, self.width() - 81, self.height() - 118)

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
        limit = max(map(abs, self.values))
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
        key = (w, h, dpr, show, self.depth.isChecked())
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
        at = self.peak if idx is None else idx
        tag = (
            "PINNED" if self.pin is not None else "PROBE" if idx is not None else "PEAK"
        )
        tone = accent(at / (N - 1))
        compact = w < 645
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
        box = QRectF(
            w - 194 - (210 if compact else 238), 9, 210 if compact else 238, 34
        )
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
            db(self.values[at]),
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
        for low, high, name in REGIONS:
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

    def draw_mesh(self, p, rect, path, y, show):
        """A decorative rear projection of the response. The front stays true to scale."""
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
        p.fillPath(sheet, spectrum(rect, 46))
        count = max(4, round(depth / 4))
        for i in range(count, 0, -1):
            t = i / count
            p.strokePath(
                project(t).map(path), QPen(spectrum(rect, round(125 - 87 * t)), 0.95)
            )
        p.setPen(QPen(spectrum(rect, 72), 0.8))
        for j in range(0, N, max(1, round(7 * (N - 1) / rect.width()))):
            pos = QPointF(rect.left() + rect.width() * j / (N - 1), y(self.values[j]))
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
            edge = y(self.values[j] + (u - j) * (self.values[j + 1] - self.values[j]))
            color = accent(t)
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
