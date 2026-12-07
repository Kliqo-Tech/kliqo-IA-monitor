"""Página Sobre: versão, fontes de dados, privacidade e informações do sistema."""

import platform
import sys
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import Qt, qVersion
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from . import APP_NAME, __version__, theme
from .ui import Icon, card, card_header, label, separator
from .usage import PROVIDERS, sources

PRIVACY = (
    "Os registros são lidos neste dispositivo; conversas não são copiadas nem enviadas a servidores.",
    "A única consulta de rede é a de cotas do Claude, feita com a sessionKey que você fornece.",
    "No macOS a sessionKey fica no Chaves do macOS; nos demais sistemas, só em memória.",
    "Planos, mensalidades e preferências ficam nas preferências locais do aplicativo.",
)


def display_path(path):
    home = Path.home()
    return str(Path("~") / path.relative_to(home)) if path.is_relative_to(home) else str(path)


class AboutPage(QWidget):
    def __init__(self, settings):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        identity, identity_layout = card()
        row = QHBoxLayout()
        row.setSpacing(20)
        logo = QSvgWidget(str(theme.ASSETS / "kliqo-monitor.svg"))
        logo.setFixedSize(64, 64)
        row.addWidget(logo, alignment=Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(4)
        texts.addWidget(label(APP_NAME, "sectionTitle"))
        texts.addWidget(label(f"Versão {__version__}", "muted"))
        description = label(
            "Monitor local do consumo de tokens e das cotas de Claude Code, Codex e Gemini CLI, "
            "com widget compacto e histórico por período, ferramenta, modelo e conversa.", "muted")
        description.setWordWrap(True)
        description.setContentsMargins(0, 4, 0, 0)
        texts.addWidget(description)
        row.addLayout(texts, 1)
        identity_layout.addLayout(row)
        root.addWidget(identity)

        data, data_layout = card(spacing=4)
        data_layout.addWidget(card_header("Fontes de dados", "Pastas lidas em cada atualização dos registros locais.",
                                          "hard-drive"))
        self.sources = {}
        for index, (name, (roots, _, _)) in enumerate(zip(PROVIDERS, sources())):
            if index:
                data_layout.addWidget(separator())
            line = QHBoxLayout()
            line.setContentsMargins(0, 10, 0, 10)
            line.setSpacing(12)
            icon = Icon("circle-x", "muted_foreground", 16)
            line.addWidget(icon, alignment=Qt.AlignmentFlag.AlignTop)
            title = label(name, "field")
            title.setFixedWidth(110)
            line.addWidget(title, alignment=Qt.AlignmentFlag.AlignTop)
            paths = label("\n".join(display_path(root) for root in roots), "code")
            paths.setWordWrap(True)
            paths.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            line.addWidget(paths, 1)
            state = label("Aguardando leitura", "caption")
            line.addWidget(state, alignment=Qt.AlignmentFlag.AlignTop)
            data_layout.addLayout(line)
            self.sources[name] = icon, state
        root.addWidget(data)

        privacy, privacy_layout = card(spacing=10)
        privacy_layout.addWidget(card_header("Privacidade", icon="shield-check"))
        for sentence in PRIVACY:
            item = QHBoxLayout()
            item.setSpacing(10)
            item.addWidget(Icon("check", "success", 14), alignment=Qt.AlignmentFlag.AlignTop)
            text = label(sentence, "muted")
            text.setWordWrap(True)
            item.addWidget(text, 1)
            privacy_layout.addLayout(item)
        root.addWidget(privacy)

        system, system_layout = card()
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        rows = (
            ("Sistema", f"{platform.system()} {platform.release()} · {platform.machine()}"),
            ("Python", f"{platform.python_version()} ({'64' if sys.maxsize > 2**32 else '32'} bits)"),
            ("Interface", f"Qt {qVersion()} · PySide6 {pyside_version}"),
            ("Preferências", settings.fileName()),
        )
        for row_index, (caption, value) in enumerate(rows):
            grid.addWidget(label(caption, "muted"), row_index, 0, Qt.AlignmentFlag.AlignTop)
            text = label(value, "code")
            text.setWordWrap(True)
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(text, row_index, 1)
        system_layout.addLayout(grid)
        root.addWidget(system)

        credits = label(
            "Ícones Lucide (ISC) · Fonte Inter (SIL Open Font License 1.1) · "
            "Marcas das ferramentas de Lobe Icons (MIT). As licenças acompanham o pacote em kliqo/assets.",
            "caption")
        credits.setWordWrap(True)
        root.addWidget(credits)
        root.addStretch()

    def set_data(self, data):
        for name, (icon, state) in self.sources.items():
            events, available, errors, _ = data.get(name, ([], False, 0, {}))
            if not available:
                icon.name = "circle-x"
                icon.set_role("muted_foreground")
                state.setText("Não detectada")
                continue
            icon.name = "circle-check"
            icon.set_role("warning" if errors else "success")
            state.setText(f"{len(events):,} eventos de uso".replace(",", ".")
                          + (f" · {errors} com falha" if errors else ""))
