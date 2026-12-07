"""Estrutura da janela principal: barra de título integrada e barra lateral retrátil.

Reproduz o AppTitlebar e o AppSidebar do Kliqo Downloader.
"""

import sys

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Signal, Property
from PySide6.QtGui import QFont, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QAbstractButton, QFrame, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget,
)

from . import APP_NAME, __version__, theme
from .ui import Button, Dot, label

EXPANDED, COLLAPSED = 240, 68
MAC = sys.platform == "darwin"


class Titlebar(QFrame):
    """Faixa superior com o nome do app centralizado e o botão da barra lateral.

    No macOS a janela usa a área do título (ExpandedClientAreaHint) e os botões
    de fechar, minimizar e ampliar ficam sobrepostos à esquerda.
    """

    toggle_sidebar = Signal()

    def __init__(self, title, overlay):
        super().__init__()
        self.setObjectName("titlebar")
        self.setFixedHeight(44)
        grid = QGridLayout(self)
        grid.setContentsMargins(80 if overlay else 12, 0, 8, 0)
        name = label(title, "windowTitle")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        grid.addWidget(name, 0, 0, 1, 3)
        shortcut = "⌘B" if MAC else "Ctrl+B"
        self.toggle = Button(icon="panel-left", variant="ghost", size="icon",
                             tooltip=f"Recolher ou expandir a barra lateral ({shortcut})")
        self.toggle.setIconSize(QSize(16, 16))
        self.toggle.clicked.connect(self.toggle_sidebar)
        grid.addWidget(self.toggle, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        grid.setColumnStretch(1, 1)

    def mousePressEvent(self, event):
        handle = self.window().windowHandle()
        if event.button() == Qt.MouseButton.LeftButton and handle is not None:
            handle.startSystemMove()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        window = self.window()
        window.showNormal() if window.isMaximized() else window.showMaximized()
        event.accept()


class NavButton(QAbstractButton):
    """Item de navegação: ícone e texto, destaque índigo suave quando ativo."""

    def __init__(self, title, icon):
        super().__init__()
        self.title = title
        self.collapsed = False
        self.renderers = {}
        self.icon_name = icon
        self.setCheckable(True)
        self.setAutoExclusive(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(title)
        self.setFixedHeight(40)
        theme.bus().changed.connect(self.retint)
        self.retint()

    def retint(self):
        tokens = theme.current()
        self.renderers = {
            role: QSvgRenderer(theme.tinted_svg(self.icon_name, tokens[role]), self)
            for role in ("muted_foreground", "foreground", "accent_foreground")
        }
        self.update()

    def set_collapsed(self, collapsed):
        self.collapsed = collapsed
        self.setToolTip(self.title if collapsed else "")
        self.update()

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def sizeHint(self):
        return QSize(200, 40)

    def paintEvent(self, event):
        tokens = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        if self.isChecked():
            background, role = tokens["accent"], "accent_foreground"
        elif self.underMouse():
            background, role = tokens["secondary"], "foreground"
        else:
            background, role = None, "muted_foreground"
        if background:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(theme.color("accent" if self.isChecked() else "secondary"))
            painter.drawRoundedRect(rect, 8, 8)
        if self.hasFocus():
            painter.setPen(theme.color("ring"))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        icon_x = (rect.width() - 18) / 2 if self.collapsed else 10
        self.renderers[role].render(painter, QRectF(icon_x, (rect.height() - 18) / 2, 18, 18))
        if not self.collapsed:
            font = QFont(self.font())
            font.setPixelSize(14)
            font.setWeight(QFont.Weight.Medium)
            painter.setFont(font)
            painter.setPen(theme.color(role))
            text_rect = rect.adjusted(40, 0, -8, 0)
            text = painter.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(text_rect.width()))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)


class Sidebar(QFrame):
    """Barra lateral com grupos, rodapé de estado e versão; recolhe para 68 px."""

    selected = Signal(int)
    status_clicked = Signal()

    def __init__(self, groups):
        super().__init__()
        self.setObjectName("sidebar")
        self.collapsed = False
        self._width = EXPANDED
        self.setFixedWidth(EXPANDED)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        brand = QWidget()
        brand.setFixedHeight(64)
        brand_row = QHBoxLayout(brand)
        brand_row.setContentsMargins(20, 0, 12, 0)
        brand_row.setSpacing(10)
        self.logo = QSvgWidget(str(theme.ASSETS / "kliqo-monitor.svg"))
        self.logo.setFixedSize(28, 28)
        brand_row.addWidget(self.logo)
        self.brand_text = label(APP_NAME, "brand")
        brand_row.addWidget(self.brand_text, 1)
        root.addWidget(brand)

        nav = QVBoxLayout()
        nav.setContentsMargins(12, 8, 12, 0)
        nav.setSpacing(2)
        self.buttons = {}
        self.group_labels = []
        for position, (caption, items) in enumerate(groups):
            if position:
                nav.addSpacing(14)
                rule = QFrame()
                rule.setObjectName("sidebarRule")
                rule.setFixedHeight(1)
                nav.addWidget(rule)
                nav.addSpacing(14)
            heading = label(caption, "group")
            heading.setContentsMargins(10, 0, 0, 8)
            self.group_labels.append(heading)
            nav.addWidget(heading)
            for index, title, icon in items:
                button = NavButton(title, icon)
                # toggled também cobre o acionamento por acessibilidade (VoiceOver), que não emite clicked.
                button.toggled.connect(lambda checked, page=index: checked and self.selected.emit(page))
                button.clicked.connect(lambda checked=False, page=index: self.selected.emit(page))
                self.buttons[index] = button
                nav.addWidget(button)
        root.addLayout(nav)
        root.addStretch()

        self.footer = QWidget()
        footer = QVBoxLayout(self.footer)
        footer.setContentsMargins(20, 16, 20, 20)
        footer.setSpacing(6)
        self.status_button = QPushButton()
        self.status_button.setObjectName("statusLink")
        self.status_button.setFlat(True)
        self.status_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_button.setStyleSheet(
            "QPushButton#statusLink { border: none; background: transparent; padding: 0; min-height: 18px; }"
        )
        self.status_button.clicked.connect(self.status_clicked)
        status_row = QHBoxLayout(self.status_button)
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.setSpacing(8)
        self.dot = Dot("muted_foreground", 8)
        status_row.addWidget(self.dot)
        self.status = label("Aguardando leitura", "status")
        status_row.addWidget(self.status, 1)
        footer.addWidget(self.status_button)
        self.version = label(f"Versão {__version__}", "status")
        footer.addWidget(self.version)
        root.addWidget(self.footer)

        self.animation = QPropertyAnimation(self, b"sidebarWidth", self)
        self.animation.setDuration(200)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.finished.connect(self.finish_animation)

    def get_width(self):
        return self._width

    def set_width(self, value):
        self._width = int(value)
        self.setFixedWidth(self._width)

    sidebarWidth = Property(int, get_width, set_width)

    def set_current(self, index):
        for page, button in self.buttons.items():
            button.setChecked(page == index)

    def set_status(self, text, role="muted_foreground"):
        self.status.setText(text)
        self.dot.set_role(role)
        self.status_button.setToolTip(text)

    def set_collapsed(self, collapsed, animate=True):
        if collapsed == self.collapsed and self.animation.state() != QPropertyAnimation.State.Running:
            return
        self.collapsed = collapsed
        if collapsed:
            self.apply_compact(True)
        self.animation.stop()
        if animate and self.isVisible():
            self.animation.setStartValue(self._width)
            self.animation.setEndValue(COLLAPSED if collapsed else EXPANDED)
            self.animation.start()
        else:
            self.set_width(COLLAPSED if collapsed else EXPANDED)
            self.finish_animation()

    def finish_animation(self):
        if not self.collapsed:
            self.apply_compact(False)

    def apply_compact(self, compact):
        self.brand_text.setVisible(not compact)
        for heading in self.group_labels:
            heading.setVisible(not compact)
        self.status.setVisible(not compact)
        self.version.setVisible(not compact)
        self.footer.layout().setContentsMargins(*((30, 16, 0, 20) if compact else (20, 16, 20, 20)))
        for button in self.buttons.values():
            button.set_collapsed(compact)
