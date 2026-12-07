"""Tokens de design da Kliqo e folha de estilo do aplicativo.

Os tokens são os mesmos do Kliqo Downloader (src/assets/main.css), convertidos
de OKLCH para sRGB: paleta neutra fria com destaque índigo, fonte Inter e
cantos de 12 px. Componentes que pintam a si mesmos leem as cores de
``current()`` e se atualizam pelo sinal ``bus().changed``.
"""

import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

ASSETS = Path(__file__).with_name("assets")

LIGHT = {
    "dark": False,
    "background": "#f9fafb", "foreground": "#14161b",
    "card": "#ffffff", "popover": "#ffffff",
    "primary": "#555de3", "primary_foreground": "#fcfcfc",
    "secondary": "#eff0f3", "muted": "#eff0f3", "muted_foreground": "#60636a",
    "accent": "#e6eafc", "accent_foreground": "#3e42b6",
    "destructive": "#df2225", "success": "#1eab53", "warning": "#e49e22",
    "border": "#e0e1e5", "card_border": "#e8e9ec", "input": "#d9dbdf", "ring": "#555de3",
    "sidebar": "#f4f5f7", "sidebar_border": "#e0e1e5",
}
DARK = {
    "dark": True,
    "background": "#0f1013", "foreground": "#f4f5f6",
    "card": "#18191d", "popover": "#1c1d20",
    "primary": "#676cf4", "primary_foreground": "#fcfcfc",
    "secondary": "#222428", "muted": "#202126", "muted_foreground": "#9b9ea6",
    "accent": "#24273a", "accent_foreground": "#adb8fe",
    "destructive": "#ed4a49", "success": "#3fc168", "warning": "#edb345",
    "border": "#27292d", "card_border": "#18191d", "input": "#313338", "ring": "#676cf4",
    "sidebar": "#0f1013", "sidebar_border": "#25262a",
}

# Cores de cada ferramenta, legíveis nos dois temas.
PROVIDER_COLORS = ("#d97757", "#10a37f", "#4c8bf5")
# Séries por modelo nos Insights; a última cor é para "Demais modelos".
MODEL_COLORS = ("#6366f1", "#14b8a6", "#f59e0b", "#f43f5e", "#0ea5e9", "#a855f7")
OTHER_COLOR = "#94a3b8"

FONT_FAMILY = "Inter"
MONO_FAMILIES = (
    "JetBrains Mono", "SF Mono", "Menlo", "Cascadia Mono", "Consolas",
    "DejaVu Sans Mono", "Liberation Mono", "Courier New",
)

_current = DARK
_bus = None
_tint_dir = None


class _Bus(QObject):
    changed = Signal()


def bus():
    global _bus
    if _bus is None:
        _bus = _Bus()
    return _bus


def current():
    return _current


def color(role):
    return QColor(_current[role])


def rgba(value, alpha):
    shade = QColor(value)
    return f"rgba({shade.red()}, {shade.green()}, {shade.blue()}, {alpha})"


def load_fonts():
    """Registra a Inter empacotada e a define como fonte do aplicativo."""
    for path in sorted((ASSETS / "fonts").glob("*.woff2")):
        QFontDatabase.addApplicationFont(str(path))
    family = FONT_FAMILY if FONT_FAMILY in QFontDatabase.families() else QApplication.font().family()
    font = QFont(family)
    font.setPixelSize(13)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    # Mesmos recursos OpenType do Downloader, com algarismos de largura fixa.
    for tag in ("cv11", "ss01", "tnum"):
        font.setFeature(QFont.Tag(tag), 1)
    QApplication.setFont(font)


def mono_family():
    families = set(QFontDatabase.families())
    return next((name for name in MONO_FAMILIES if name in families), "monospace")


def tinted_svg(name, value):
    """SVG de assets/icons com currentColor trocado pela cor indicada."""
    svg = (ASSETS / "icons" / f"{name}.svg").read_bytes()
    return svg.replace(b"currentColor", QColor(value).name().encode())


def tinted_file(name, value):
    """Caminho de uma cópia colorida do ícone, para uso em url() da folha de estilo."""
    global _tint_dir
    if _tint_dir is None:
        _tint_dir = Path(tempfile.mkdtemp(prefix="kliqo-icons-"))
    target = _tint_dir / f"{name}-{QColor(value).name()[1:]}.svg"
    if not target.exists():
        target.write_bytes(tinted_svg(name, value))
    return target.as_posix()


def apply(dark):
    """Aplica o tema claro ou escuro ao aplicativo inteiro."""
    global _current
    _current = DARK if dark else LIGHT
    app = QApplication.instance()
    app.setPalette(palette(_current))
    app.setStyleSheet(stylesheet(_current))
    bus().changed.emit()


def palette(t):
    result = QPalette()
    for role, key in (
        (QPalette.ColorRole.Window, "background"), (QPalette.ColorRole.Base, "card"),
        (QPalette.ColorRole.AlternateBase, "secondary"), (QPalette.ColorRole.Button, "card"),
        (QPalette.ColorRole.WindowText, "foreground"), (QPalette.ColorRole.Text, "foreground"),
        (QPalette.ColorRole.ButtonText, "foreground"), (QPalette.ColorRole.ToolTipBase, "popover"),
        (QPalette.ColorRole.ToolTipText, "foreground"), (QPalette.ColorRole.Highlight, "primary"),
        (QPalette.ColorRole.HighlightedText, "primary_foreground"),
        (QPalette.ColorRole.PlaceholderText, "muted_foreground"), (QPalette.ColorRole.Link, "primary"),
        (QPalette.ColorRole.Mid, "border"), (QPalette.ColorRole.Accent, "primary"),
    ):
        result.setColor(role, QColor(t[key]))
    return result


def stylesheet(t):
    fg, muted, primary = t["foreground"], t["muted_foreground"], t["primary"]
    border, line, field = t["border"], t["card_border"], t["input"]
    secondary, accent, accent_fg = t["secondary"], t["accent"], t["accent_foreground"]
    popover, on_primary = t["popover"], t["primary_foreground"]
    chevron = tinted_file("chevron-down", muted)
    check = tinted_file("check", on_primary)
    mono = mono_family()
    pill = "border-radius: 10px; padding: 2px 9px; font-size: 12px; font-weight: 500;"
    return f"""
        QWidget {{ color: {fg}; font-size: 13px; }}
        QMainWindow, QWidget#root {{ background: {t['background']}; }}
        QStackedWidget#pages, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
        QLabel, QCheckBox, QRadioButton {{ background: transparent; }}

        /* Estrutura: barra de título, barra lateral e cartões */
        QFrame#titlebar {{ background: {t['sidebar']}; border: none; border-bottom: 1px solid {t['sidebar_border']}; }}
        QFrame#sidebar {{ background: {t['sidebar']}; border: none; border-right: 1px solid {t['sidebar_border']}; }}
        QFrame#sidebarRule {{ background: {t['sidebar_border']}; border: none; }}
        QFrame#card, QFrame#widgetCard {{ background: {t['card']}; border: 1px solid {line}; border-radius: 12px; }}
        QFrame#inset {{ background: {t['muted']}; border: none; border-radius: 8px; }}
        QFrame#stage {{ background: transparent; border: 1px dashed {border}; border-radius: 12px; }}
        QFrame#separator {{ background: {border}; border: none; }}
        QFrame#edgeRail {{ background: {t['card']}; border: 1px solid {border}; border-radius: 14px; }}
        QFrame#edgeSummary {{ background: {t['card']}; border: 1px solid {border}; border-radius: 14px; }}
        QFrame#edgeSummary QFrame#separator {{ max-height: 0; background: transparent; }}
        QFrame#edgeSummary QLabel[role=cardTitle] {{ font-size: 13px; }}
        QFrame#edgeSummary QLabel[role=muted] {{ font-size: 12px; }}
        QFrame#edgeSummary QLabel[role=caption] {{ font-size: 11px; }}
        QFrame#edgeGrip {{ background: {t['input']}; border-radius: 1px; }}
        QFrame#toast {{ background: {popover}; border: 1px solid {border}; border-radius: 10px; }}

        /* Tipografia */
        QLabel[role=pageTitle] {{ font-size: 28px; font-weight: 700; }}
        QLabel[role=pageSubtitle] {{ font-size: 15px; color: {muted}; }}
        QLabel[role=brand] {{ font-size: 17px; font-weight: 600; }}
        QLabel[role=windowTitle] {{ font-size: 13px; font-weight: 500; color: {muted}; }}
        QLabel[role=cardTitle] {{ font-size: 15px; font-weight: 600; }}
        QLabel[role=sectionTitle] {{ font-size: 17px; font-weight: 600; }}
        QLabel[role=stat] {{ font-size: 28px; font-weight: 700; }}
        QLabel[role=statSmall] {{ font-size: 15px; font-weight: 600; }}
        QLabel[role=field] {{ font-size: 13px; font-weight: 500; }}
        QLabel[role=strong] {{ font-weight: 600; }}
        QLabel[role=muted] {{ color: {muted}; }}
        QLabel[role=body] {{ font-size: 14px; color: {muted}; }}
        QLabel[role=caption] {{ color: {muted}; font-size: 12px; }}
        QLabel[role=value] {{ font-size: 12px; font-weight: 500; }}
        QLabel[role=group] {{ color: {muted}; font-size: 11px; font-weight: 500; }}
        QLabel[role=code] {{ font-family: "{mono}"; font-size: 12px; color: {muted}; }}
        QLabel[role=rank] {{ font-size: 11px; font-weight: 600; color: {muted}; background: {secondary};
            border-radius: 6px; padding: 3px 6px; }}
        QLabel[role=status] {{ color: {muted}; font-size: 12px; }}
        QLabel[role=warning] {{ color: {t['warning']}; background: {rgba(t['warning'], 26)}; border-radius: 8px;
            padding: 10px 14px; }}

        /* Selos (badges) */
        QLabel[badge=default] {{ background: {accent}; color: {accent_fg}; {pill} }}
        QLabel[badge=success] {{ background: {rgba(t['success'], 38)}; color: {t['success']}; {pill} }}
        QLabel[badge=warning] {{ background: {rgba(t['warning'], 38)}; color: {t['warning']}; {pill} }}
        QLabel[badge=outline] {{ background: transparent; color: {muted}; border: 1px solid {border}; {pill} }}

        /* Botões: outline (padrão), primary, secondary e ghost */
        QPushButton {{ min-height: 34px; padding: 0 14px; border-radius: 8px; font-weight: 500;
            border: 1px solid {field}; background: transparent; }}
        QPushButton:hover {{ background: {secondary}; }}
        QPushButton:pressed {{ background: {border}; }}
        QPushButton:focus {{ border-color: {t['ring']}; }}
        QPushButton:disabled {{ color: {muted}; }}
        QPushButton:checked {{ background: {accent}; color: {accent_fg}; border-color: {accent}; }}
        QPushButton[variant=primary] {{ background: {primary}; color: {on_primary}; border-color: {primary}; }}
        QPushButton[variant=primary]:hover {{ background: {rgba(primary, 228)}; }}
        QPushButton[variant=primary]:pressed {{ background: {rgba(primary, 200)}; }}
        QPushButton[variant=primary]:focus {{ border-color: {accent_fg}; }}
        QPushButton[variant=primary]:disabled {{ background: {rgba(primary, 128)}; color: {rgba(on_primary, 200)}; }}
        QPushButton[variant=secondary] {{ background: {secondary}; border-color: {secondary}; }}
        QPushButton[variant=secondary]:hover {{ background: {border}; }}
        QPushButton[variant=ghost] {{ background: transparent; border-color: transparent; }}
        QPushButton[variant=ghost]:hover {{ background: {secondary}; }}
        QPushButton[variant=ghost]:focus {{ border-color: {t['ring']}; }}
        QPushButton[size=sm] {{ min-height: 28px; padding: 0 10px; font-size: 12px; border-radius: 6px; }}
        QPushButton[size=icon] {{ min-height: 30px; max-height: 30px; min-width: 30px; max-width: 30px; padding: 0; }}

        /* Campos */
        QLineEdit, QComboBox, QDateEdit {{ min-height: 34px; padding: 0 12px; border: 1px solid {field};
            border-radius: 8px; background: transparent; selection-background-color: {primary};
            selection-color: {on_primary}; }}
        QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{ border-color: {t['ring']}; }}
        QLineEdit:disabled, QComboBox:disabled {{ color: {muted}; }}
        QComboBox {{ padding-right: 30px; combobox-popup: 0; }}
        QComboBox:hover, QDateEdit:hover {{ background: {rgba(secondary, 160)}; }}
        QComboBox::drop-down, QDateEdit::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right;
            width: 30px; border: none; background: transparent; }}
        QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url("{chevron}"); width: 16px; height: 16px; }}
        QComboBox QAbstractItemView {{ background: {popover}; border: 1px solid {border}; padding: 4px;
            outline: none; selection-background-color: {secondary}; selection-color: {fg}; }}
        QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 0 10px; border-radius: 6px; }}
        QComboBox QAbstractItemView::item:selected, QComboBox QAbstractItemView::item:hover {{
            background: {secondary}; color: {fg}; }}
        QCalendarWidget QWidget {{ background: {popover}; alternate-background-color: {secondary}; }}
        QCalendarWidget QToolButton {{ color: {fg}; background: transparent; border: none; padding: 4px 8px;
            border-radius: 6px; font-weight: 600; }}
        QCalendarWidget QToolButton:hover {{ background: {secondary}; }}
        QCalendarWidget QAbstractItemView {{ selection-background-color: {primary}; selection-color: {on_primary}; }}

        QCheckBox {{ spacing: 9px; }}
        QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {field}; border-radius: 4px;
            background: transparent; }}
        QCheckBox::indicator:hover {{ border-color: {t['ring']}; }}
        QCheckBox::indicator:checked {{ background: {primary}; border-color: {primary}; image: url("{check}"); }}

        QProgressBar {{ background: {secondary}; border: none; border-radius: 3px; }}

        QToolTip {{ background: {popover}; color: {fg}; border: 1px solid {border}; padding: 6px 8px;
            font-size: 12px; }}

        QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
        QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
        QScrollBar::handle {{ background: {border}; border-radius: 3px; min-height: 28px; min-width: 28px; }}
        QScrollBar::handle:hover {{ background: {field}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    """
