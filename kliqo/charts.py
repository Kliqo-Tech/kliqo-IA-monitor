"""Gráficos pintados com QPainter, com as cores do tema atual."""

from PySide6.QtCore import QEvent, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QToolTip, QWidget

from . import theme
from .formatting import nice_ceiling, number, short
from .usage import PROVIDERS

DAYS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


class Plot(QWidget):
    """Base dos gráficos: cores do tema e dicas por região sob o cursor."""

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.regions = []
        theme.bus().changed.connect(self.retheme)
        self.retheme()

    def retheme(self):
        self.foreground = theme.color("muted_foreground")
        self.accent = theme.color("primary")
        self.grid = theme.color("border")
        self.update()

    def chart_font(self, painter, size=11, bold=False):
        font = painter.font()
        font.setPixelSize(size)
        font.setBold(bold)
        painter.setFont(font)

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            for region, description in self.regions:
                if region.contains(event.pos()):
                    QToolTip.showText(event.globalPos(), description, self)
                    return True
            QToolTip.hideText()
            return True
        return super().event(event)


class DailyChart(Plot):
    """Barras empilhadas de tokens na semana atual, começando na segunda-feira."""

    def __init__(self, colors):
        self.colors = [QColor(color) for color in colors]
        super().__init__()
        self.series = [[0] * len(colors) for _ in DAYS]
        self.today = 0
        self.setMinimumHeight(220)
        self.setAccessibleName("Tokens por dia da semana atual")

    def set_data(self, series, today):
        self.series, self.today = series, today
        self.update()

    def paintEvent(self, event):
        self.regions = []
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.chart_font(painter)
        left, top = 62, 26
        bottom = self.height() - 30
        height = max(bottom - top, 1)
        width = max(self.width() - left - 4, 1)
        largest = max((sum(day) for day in self.series), default=0)
        scale = nice_ceiling(largest / 4) * 4 if largest else 4
        gap = width / len(self.series)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.color("muted"))
        painter.drawRoundedRect(QRectF(left + self.today * gap + 3, 2, gap - 6, self.height() - 4), 8, 8)
        for step in range(5):
            y = bottom - round(height * step / 4)
            grid = QColor(self.grid)
            grid.setAlpha(255 if step == 0 else 150)
            painter.setPen(grid)
            painter.drawLine(left, y, left + width, y)
            painter.setPen(self.foreground)
            painter.drawText(QRectF(0, y - 8, left - 10, 16),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             short(scale * step / 4).replace(",0 ", " ") if largest else "")
        foreground = theme.color("foreground")
        for index, (caption, day) in enumerate(zip(DAYS, self.series)):
            x = left + index * gap
            total = sum(day)
            bar_width = min(40, gap * 0.46)
            bar_x = x + (gap - bar_width) / 2
            is_today = index == self.today
            if total:
                bar_height = max(3, height * total / scale)
                path = QPainterPath()
                path.addRoundedRect(QRectF(bar_x, bottom - bar_height, bar_width, bar_height + 4), 4, 4)
                painter.save()
                painter.setClipPath(path)
                painter.setClipRect(QRectF(bar_x, top - 20, bar_width, bottom - top + 20), Qt.ClipOperation.IntersectClip)
                y = bottom
                for color, tokens in zip(self.colors, day):
                    part = height * tokens / scale
                    if part:
                        painter.fillRect(QRectF(bar_x, y - part - 0.5, bar_width, part + 0.5), color)
                        y -= part
                painter.restore()
                self.chart_font(painter, 11, is_today)
                painter.setPen(foreground if is_today else self.foreground)
                painter.drawText(QRectF(x, bottom - bar_height - 20, gap, 16), Qt.AlignmentFlag.AlignCenter, short(total))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(self.grid)
                painter.drawRoundedRect(QRectF(bar_x, bottom - 3, bar_width, 3), 1.5, 1.5)
            self.chart_font(painter, 12, is_today)
            painter.setPen(foreground if is_today else self.foreground)
            painter.drawText(QRectF(x, bottom + 8, gap, 18), Qt.AlignmentFlag.AlignCenter,
                             caption + (" · hoje" if is_today and gap > 92 else ""))
            description = [f"{caption} · {number(total)} tokens"]
            description.extend(f"{name}: {number(tokens)}" for name, tokens in zip(PROVIDERS, day) if tokens)
            self.regions.append((QRectF(x, 0, gap, self.height()), "\n".join(description)))
