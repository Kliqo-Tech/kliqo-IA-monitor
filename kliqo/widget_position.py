"""Placement and compact quota controls for the widget at a screen edge."""

from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton, QFrame, QVBoxLayout, QWidget


def edge_positions(area, rail, panel, side, alignment, offset=0.5):
    def bounded(value, start, size, item):
        return min(max(value, start), start + max(0, size - item))

    spacing = 8
    if alignment == "custom":
        y = area.y() + round(max(0, area.height() - rail.height()) * offset)
    elif alignment == "top":
        y = area.y() + spacing
    elif alignment == "bottom":
        y = area.y() + area.height() - rail.height() - spacing
    else:
        y = area.y() + (area.height() - rail.height()) // 2
    x = area.x() if side == "left" else area.x() + area.width() - rail.width()
    rail_position = QPoint(bounded(x, area.x(), area.width(), rail.width()),
                           bounded(y, area.y(), area.height(), rail.height()))
    panel_x = rail_position.x() + rail.width() + spacing if side == "left" else rail_position.x() - panel.width() - spacing
    panel_y = rail_position.y() + (rail.height() - panel.height()) // 2
    panel_position = QPoint(bounded(panel_x, area.x(), area.width(), panel.width()),
                            bounded(panel_y, area.y(), area.height(), panel.height()))
    return rail_position, panel_position


class RailGrip(QWidget):
    dragged = Signal(int)

    def __init__(self):
        super().__init__()
        self.drag_offset = None
        self.setFixedHeight(16)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("Arrastar para mover a faixa")
        self.setAccessibleName("Mover a faixa na vertical")
        line = QFrame()
        line.setObjectName("edgeGrip")
        line.setFixedSize(18, 3)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(line, alignment=Qt.AlignmentFlag.AlignCenter)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = round(event.globalPosition().y()) - self.window().y()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.dragged.emit(round(event.globalPosition().y()) - self.drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()


class QuotaButton(QAbstractButton):
    def __init__(self, name, icon_svg, color):
        super().__init__()
        self.name = name
        self.icon_svg = icon_svg
        self.icon = QSvgRenderer(self)
        self.color = QColor(color)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(44, 49)
        self.set_reading(None, None)

    def set_foreground(self, color):
        self.icon.load(self.icon_svg.replace(b"currentColor", color.encode()))
        self.update()

    def set_reading(self, percent, window):
        self.percent = percent
        self.window = window
        value = "cota indisponível" if percent is None else f"{percent}% usados · {window}"
        self.setAccessibleName(f"{self.name} · {value} · Abrir cotas")
        self.setToolTip(f"{self.name} · {value}")
        self.update()

    @staticmethod
    def rounded_pen(color):
        pen = QPen(color, 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        return pen

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(6, 2, 32, 32)
        text = self.palette().windowText().color()
        track = QColor(text)
        track.setAlpha(48 if self.underMouse() or self.hasFocus() else 25)
        painter.setPen(self.rounded_pen(track))
        painter.drawEllipse(bounds)
        if self.percent:
            painter.setPen(self.rounded_pen(self.color))
            painter.drawArc(bounds, 90 * 16, -round(360 * 16 * self.percent / 100))
        self.icon.render(painter, QRectF(13, 9, 18, 18))
        painter.setPen(text)
        font = painter.font()
        font.setBold(False)
        font.setPixelSize(11)
        painter.setFont(font)
        painter.drawText(QRectF(0, 34, 44, 15), Qt.AlignmentFlag.AlignCenter,
                         "—" if self.percent is None else f"{self.percent}%")
