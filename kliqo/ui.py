"""Componentes de interface no padrão visual do Kliqo Downloader (shadcn).

Os nomes seguem os componentes do Downloader: Card, StatCard, Badge, Switch,
SettingRow, EmptyState e Toast. As cores vêm de ``theme.current()``.
"""

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Property
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QBoxLayout, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from . import theme


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def label(value="", role=""):
    widget = QLabel(value.upper() if role == "group" else value)
    if role == "group":
        font = widget.font()
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.9)
        widget.setFont(font)
    widget.setProperty("role", role)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def set_role(widget, role):
    if widget.property("role") != role:
        widget.setProperty("role", role)
        repolish(widget)


def badge(value="", variant="outline"):
    widget = QLabel(value)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setProperty("badge", variant)
    widget.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    return widget


def set_badge(widget, value, variant):
    widget.setText(value)
    if widget.property("badge") != variant:
        widget.setProperty("badge", variant)
        repolish(widget)


def render_svg(svg, size, ratio=2.0):
    pixmap = QPixmap(round(size.width() * ratio), round(size.height() * ratio))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def themed_icon(name, normal, checked=None, disabled="muted_foreground", size=18):
    """QIcon com uma cor por estado, lida dos tokens do tema atual."""
    tokens = theme.current()
    box = QSize(size, size)
    icon = QIcon()
    icon.addPixmap(render_svg(theme.tinted_svg(name, tokens[normal]), box), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(render_svg(theme.tinted_svg(name, tokens[checked or normal]), box), QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(render_svg(theme.tinted_svg(name, tokens[disabled]), box), QIcon.Mode.Disabled)
    return icon


class Button(QPushButton):
    """Botão com variante (outline, primary, secondary, ghost) e ícone Lucide opcional."""

    def __init__(self, text="", icon=None, variant="outline", size=None, tooltip=""):
        super().__init__()
        self.icon_name = icon
        self.setText(text)
        # Como focus-visible: o anel de foco aparece ao navegar pelo teclado, não depois de um clique.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setProperty("variant", variant)
        if size:
            self.setProperty("size", size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if tooltip:
            self.setToolTip(tooltip)
            self.setAccessibleName(tooltip)
        if icon:
            self.setIconSize(QSize(16, 16))
            theme.bus().changed.connect(self.retint)
            self.retint()

    def setText(self, text):
        # O Qt encosta o ícone no texto; um espaço fino reproduz o gap-2 do Downloader.
        super().setText(f" {text}" if self.icon_name and text else text)
        self.setAccessibleName(text or self.accessibleName())

    def set_variant(self, variant):
        if self.property("variant") != variant:
            self.setProperty("variant", variant)
            repolish(self)
            self.retint()

    def retint(self):
        if not self.icon_name:
            return
        primary = self.property("variant") == "primary"
        normal = "primary_foreground" if primary else "foreground"
        self.setIcon(themed_icon(self.icon_name, normal, "accent_foreground" if not primary else normal,
                                 disabled="muted_foreground", size=16))


class Icon(QWidget):
    """Ícone Lucide colorido por um token do tema (ex.: 'muted_foreground')."""

    def __init__(self, name, role="muted_foreground", size=16):
        super().__init__()
        self.name, self.role = name, role
        self.renderer = QSvgRenderer(self)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        theme.bus().changed.connect(self.retint)
        self.retint()

    def set_role(self, role):
        self.role = role
        self.retint()

    def retint(self):
        self.renderer.load(theme.tinted_svg(self.name, theme.current()[self.role]))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.renderer.render(painter, QRectF(self.rect()))


class Dot(QWidget):
    """Indicador de estado: um círculo colorido por um token do tema."""

    def __init__(self, role="success", size=8):
        super().__init__()
        self.role = role
        self.setFixedSize(size, size)
        theme.bus().changed.connect(self.update)

    def set_role(self, role):
        self.role = role
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.color(self.role))
        painter.drawEllipse(QRectF(self.rect()))


def card(name="card", padding=20, spacing=12):
    frame = QFrame()
    frame.setObjectName(name)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(padding, padding, padding, padding)
    layout.setSpacing(spacing)
    return frame, layout


def card_header(title, description="", icon=None, role="cardTitle"):
    """Cabeçalho de cartão: ícone e título na mesma linha, descrição abaixo."""
    box = QWidget()
    column = QVBoxLayout(box)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(4)
    row = QHBoxLayout()
    row.setSpacing(8)
    if icon:
        row.addWidget(Icon(icon, "foreground", 16))
    heading = label(title, role)
    row.addWidget(heading, 1)
    column.addLayout(row)
    if description:
        text = label(description, "muted")
        text.setWordWrap(True)
        column.addWidget(text)
    box.row = row
    box.heading = heading
    return box


def separator():
    line = QFrame()
    line.setObjectName("separator")
    line.setFixedHeight(1)
    return line


def meter(color, height=6, name=""):
    bar = QProgressBar()
    bar.setTextVisible(False)
    bar.setFixedHeight(height)
    bar.setAccessibleName(name)
    set_meter_color(bar, color, height)
    return bar


def set_meter_color(bar, color, height=None):
    height = height or bar.height()
    bar.setStyleSheet(f"QProgressBar::chunk {{ background: {color}; border-radius: {height // 2}px; }}")


def stat_card(caption, icon):
    """Cartão de indicador como o StatCard do Downloader: ícone, valor grande e legenda."""
    frame, layout = card(padding=16, spacing=10)
    layout.addWidget(Icon(icon, "accent_foreground", 20))
    value = label("—", "stat")
    note = label("", "caption")
    note.setWordWrap(True)
    texts = QVBoxLayout()
    texts.setSpacing(4)
    texts.addWidget(value)
    texts.addWidget(label(caption, "body"))
    texts.addWidget(note)
    layout.addLayout(texts)
    layout.addStretch()
    frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return frame, value, note


class Chip(QWidget):
    """Marca da ferramenta sobre um quadrado na cor dela, em baixa opacidade."""

    def __init__(self, svg, color, size=34):
        super().__init__()
        self.svg, self.color = svg, QColor(color)
        self.renderer = QSvgRenderer(svg.replace(b"currentColor", self.color.name().encode()), self)
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tint = QColor(self.color)
        tint.setAlpha(46 if theme.current()["dark"] else 30)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(tint)
        size = self.width()
        painter.drawRoundedRect(QRectF(0, 0, size, size), max(6, size / 4), max(6, size / 4))
        inner = size * 0.52
        offset = (size - inner) / 2
        self.renderer.render(painter, QRectF(offset, offset, inner, inner))


class Switch(QAbstractButton):
    """Interruptor no padrão do Downloader: trilho 36×20 e botão branco deslizante."""

    def __init__(self, accessible=""):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(38, 22)
        self.setAccessibleName(accessible)
        self._offset = 0.0
        self.animation = QPropertyAnimation(self, b"offset", self)
        self.animation.setDuration(140)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self.animate)
        theme.bus().changed.connect(self.update)

    def get_offset(self):
        return self._offset

    def set_offset(self, value):
        self._offset = value
        self.update()

    offset = Property(float, get_offset, set_offset)

    def setChecked(self, checked):
        super().setChecked(checked)
        if self.animation.state() != QPropertyAnimation.State.Running:
            self._offset = 1.0 if checked else 0.0
            self.update()

    def animate(self, checked):
        if not self.isVisible():
            self._offset = 1.0 if checked else 0.0
            return
        self.animation.stop()
        self.animation.setStartValue(self._offset)
        self.animation.setEndValue(1.0 if checked else 0.0)
        self.animation.start()

    def sizeHint(self):
        return QSize(38, 22)

    def paintEvent(self, event):
        tokens = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.5)
        track = QRectF(1, 1, 36, 20)
        if self.hasFocus():
            ring = QColor(tokens["ring"])
            ring.setAlpha(90)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ring)
            painter.drawRoundedRect(track.adjusted(-1, -1, 1, 1), 11, 11)
        off, on = QColor(tokens["input"]), QColor(tokens["primary"])
        mixed = QColor.fromRgbF(
            off.redF() + (on.redF() - off.redF()) * self._offset,
            off.greenF() + (on.greenF() - off.greenF()) * self._offset,
            off.blueF() + (on.blueF() - off.blueF()) * self._offset,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(mixed)
        painter.drawRoundedRect(track, 10, 10)
        painter.setBrush(QColor("#ffffff"))
        x = 3 + self._offset * 16
        painter.drawEllipse(QRectF(x, 3, 16, 16))


class SettingRow(QWidget):
    """Linha de configuração: rótulo e dica à esquerda, controle à direita.

    Em larguras pequenas o controle passa para baixo do rótulo, como no Downloader.
    """

    def __init__(self, title, control=None, hint="", control_width=288):
        super().__init__()
        self.control_width = control_width
        self.layout_box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.layout_box.setContentsMargins(0, 14, 0, 14)
        self.layout_box.setSpacing(24)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.title = label(title, "field")
        self.title.setWordWrap(True)
        texts.addWidget(self.title)
        self.hint = label(hint, "caption")
        self.hint.setWordWrap(True)
        self.hint.setVisible(bool(hint))
        texts.addWidget(self.hint)
        self.layout_box.addLayout(texts, 1)
        self.holder = QWidget()
        self.holder_layout = QHBoxLayout(self.holder)
        self.holder_layout.setContentsMargins(0, 0, 0, 0)
        self.holder_layout.setSpacing(8)
        self.layout_box.addWidget(self.holder, 0, Qt.AlignmentFlag.AlignVCenter)
        if control is not None:
            self.add(control)

    def add(self, control, stretch=1):
        if isinstance(control, (Switch, QAbstractButton)) and not isinstance(control, QPushButton):
            self.holder_layout.addStretch(1)
            self.holder_layout.addWidget(control)
        else:
            self.holder_layout.addWidget(control, stretch)
            control.setAccessibleName(control.accessibleName() or self.title.text())
        return control

    def set_hint(self, text):
        self.hint.setText(text)
        self.hint.setVisible(bool(text))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        stacked = self.width() < 560
        direction = QBoxLayout.Direction.TopToBottom if stacked else QBoxLayout.Direction.LeftToRight
        if self.layout_box.direction() != direction:
            self.layout_box.setDirection(direction)
            self.layout_box.setSpacing(10 if stacked else 24)
        if stacked:
            self.holder.setMinimumWidth(0)
            self.holder.setMaximumWidth(16777215)
        else:
            self.holder.setFixedWidth(min(self.control_width, max(160, self.width() // 2)))


def setting_list(rows):
    """Coluna de SettingRow separadas por linhas finas (divide-y)."""
    box = QWidget()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    for index, row in enumerate(rows):
        if index:
            layout.addWidget(separator())
        layout.addWidget(row)
    return box


class EmptyState(QWidget):
    """Estado vazio: ícone em quadrado neutro, título e descrição centralizados."""

    def __init__(self, icon, title, description=""):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 36, 24, 36)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        square = QFrame()
        square.setObjectName("inset")
        square.setFixedSize(48, 48)
        inner = QHBoxLayout(square)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.addWidget(Icon(icon, "muted_foreground", 20), alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(square, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.title = label(title, "strong")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)
        self.description = label(description, "muted")
        self.description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.description.setWordWrap(True)
        self.description.setMaximumWidth(380)
        self.description.setVisible(bool(description))
        layout.addWidget(self.description, alignment=Qt.AlignmentFlag.AlignHCenter)


class Toast(QFrame):
    """Aviso breve no canto inferior direito da janela, como o Sonner do Downloader."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 16, 11)
        layout.setSpacing(10)
        self.icon = Icon("circle-check", "success", 16)
        layout.addWidget(self.icon)
        self.text = label("", "field")
        layout.addWidget(self.text)
        self.effect = QGraphicsOpacityEffect(self)
        self.effect.setOpacity(0.0)
        self.setGraphicsEffect(self.effect)
        self.fade = QPropertyAnimation(self.effect, b"opacity", self)
        self.fade.setDuration(180)
        self.fade.finished.connect(self.settle)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(lambda: self.animate(0.0))
        self.hide()

    def show_message(self, text, tone="success"):
        self.icon.name = "circle-check" if tone == "success" else "circle-x"
        self.icon.set_role(tone)
        self.text.setText(text)
        self.adjustSize()
        self.place()
        self.show()
        self.raise_()
        self.animate(1.0)
        self.timer.start(2400)

    def place(self):
        parent = self.parentWidget()
        if parent is not None:
            self.move(parent.width() - self.width() - 20, parent.height() - self.height() - 20)

    def animate(self, target):
        self.fade.stop()
        self.fade.setStartValue(self.effect.opacity())
        self.fade.setEndValue(target)
        self.fade.start()

    def settle(self):
        if self.effect.opacity() == 0:
            self.hide()
