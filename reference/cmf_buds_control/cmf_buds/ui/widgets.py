"""Custom-painted widgets for the Nothing / TE look."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import theme


def tracked(text: str, gap: str = "\u2009") -> str:
    """Thin-space tracking for uppercase labels."""
    return gap.join(list(text))


class PillButton(QPushButton):
    """Rounded pill button; when checkable it inverts to white-on-black."""

    def __init__(self, text: str, checkable: bool = True, parent=None) -> None:
        super().__init__(text, parent)
        self.setCheckable(checkable)
        self.setProperty("class", "pill")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)


class Toggle(QAbstractButton):
    """Small round switch, orange when on."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        on = self.isChecked()
        painter.setBrush(QColor(theme.ACCENT if on else "#2E3134"))
        painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 13, 13)
        x = self.width() - 23 if on else 3
        painter.setBrush(QColor("#FFFFFF" if on else theme.MUTED))
        painter.drawEllipse(QRectF(x, 3, 20, 20))
        painter.end()


class TripleSwitch(QAbstractButton):
    """Three-stop horizontal switch (Ultra Bass)."""

    posChanged = Signal(int)

    def __init__(self, stops: tuple[str, str, str], parent=None) -> None:
        super().__init__(parent)
        self._stops = stops
        self._pos = 0
        self.setFixedSize(190, 36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def pos(self) -> int:
        return self._pos

    def set_pos(self, value: int, emit: bool = True) -> None:
        value = max(0, min(2, int(value)))
        if value != self._pos:
            self._pos = value
            self.update()
            if emit:
                self.posChanged.emit(value)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        zone = int(event.position().x() * 3 // self.width())
        self.set_pos(zone)

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.set_pos(self._pos + (1 if event.angleDelta().y() > 0 else -1))

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        painter.setBrush(QColor("#101112"))
        painter.drawRoundedRect(rect, 17, 17)
        zone = self.width() / 3
        # active indicator
        painter.setBrush(QColor(theme.TEXT if self._pos else theme.FAINT))
        painter.drawRoundedRect(
            QRectF(zone * self._pos + 4, 4, zone - 8, self.height() - 8), 13, 13
        )
        # stop labels
        for i, label in enumerate(self._stops):
            active = i == self._pos
            painter.setPen(QColor("#000000" if active else theme.FAINT))
            painter.setFont(theme.body_font(10, 600, 0.5))
            painter.drawText(QRectF(zone * i, 0, zone, self.height()), Qt.AlignmentFlag.AlignCenter, label)
        painter.end()


class GainSlider(QWidget):
    """Vertical +-6 dB band slider with a dotted track."""

    valueChanged = Signal(int)
    committed = Signal(int)

    def __init__(self, label: str, parent=None) -> None:
        super().__init__(parent)
        self._label = label
        self._value = 0
        self._dragging = False
        self.setFixedSize(64, 150)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    @property
    def value(self) -> int:
        return self._value

    def set_value(self, value: int, emit: bool = False) -> None:
        value = max(-6, min(6, int(value)))
        if value != self._value:
            self._value = value
            self.update()
            if emit:
                self.valueChanged.emit(value)

    # -- interaction -------------------------------------------------------

    def _value_at(self, y: float) -> int:
        top = 14
        usable = self.height() - 28 - 22  # thumb half-height padding
        norm = 1.0 - (y - top - 11) / max(1.0, usable)
        return int(round(norm * 6))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._dragging = True
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.set_value(self._value_at(event.position().y()), emit=True)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging:
            self.set_value(self._value_at(event.position().y()), emit=True)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.committed.emit(self._value)

    # -- painting ----------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx = w / 2

        # dotted track: 13 dots, +6 at top .. -6 at bottom
        top, bottom = 22, h - 22
        for i in range(13):
            v = 6 - i
            y = top + (i / 12) * (bottom - top)
            major = v % 3 == 0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.MUTED if major else theme.LINE))
            r = 2.0 if major else 1.2
            painter.drawEllipse(QRectF(cx - r, y - r, r * 2, r * 2))

        # thumb
        norm = (self._value + 6) / 12
        ty = bottom - norm * (bottom - top)
        thumb = QRectF(4, ty - 11, w - 8, 22)
        painter.setBrush(QColor(theme.ACCENT if self._dragging else theme.TEXT))
        painter.drawRoundedRect(thumb, 11, 11)
        painter.setPen(QColor("#000000"))
        painter.setFont(theme.dot_font(11, 700, 0))
        painter.drawText(thumb, Qt.AlignmentFlag.AlignCenter, str(self._value))

        # label
        painter.setPen(QColor(theme.FAINT))
        painter.setFont(theme.body_font(9, 600, 0.8))
        painter.drawText(QRectF(0, h - 16, w, 14), Qt.AlignmentFlag.AlignCenter, self._label)
        painter.end()


class ModuleCard(QFrame):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(14, 11, 14, 12)
        self._layout.setSpacing(9)
        if title:
            title_label = QLabel(tracked(title))
            title_label.setObjectName("cardTitle")
            title_label.setFont(theme.body_font(9, 600, 0.8))
            self._layout.addWidget(title_label)

    def content_layout(self) -> QVBoxLayout:
        return self._layout

    def add(self, widget: QWidget) -> None:
        self._layout.addWidget(widget)


class BatteryCell(QWidget):
    def __init__(self, caption: str, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        caption_label = QLabel(tracked(caption))
        caption_label.setObjectName("faint")
        caption_label.setFont(theme.body_font(8, 600, 1.0))
        caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.number = QLabel("--")
        self.number.setFont(theme.dot_font(24, 700, 0))
        self.number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.charging = QLabel("")
        self.charging.setStyleSheet(f"color: {theme.ACCENT};")
        self.charging.setFont(theme.body_font(7, 700, 0.8))
        self.charging.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(caption_label)
        layout.addWidget(self.number)
        layout.addWidget(self.charging)

    def set_battery(self, info) -> None:
        if info is None:
            self.number.setText("--")
            self.charging.setText("")
            return
        self.number.setText(str(info.level))
        # keep the label's height reserved so the card doesn't jump when a
        # bud starts/stops charging (the window has no vertical slack)
        self.charging.setText(tracked("CHARGING") if info.charging else "")


class StatusDot(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._color = QColor(theme.FAINT)
        self.setFixedSize(10, 10)

    def set_color(self, hexcolor: str) -> None:
        self._color = QColor(hexcolor)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))
        painter.end()
