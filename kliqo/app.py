import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from math import ceil
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QKeySequence, QPainter, QShortcut
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QCheckBox, QComboBox, QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout,
    QLineEdit, QMainWindow, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from . import APP_NAME, theme
from .about import AboutPage
from .charts import DAYS, DailyChart
from .claude_session import KEY_PATTERN, UUID_PATTERN, platform_keychain, read_quotas
from .conversations import Conversations
from .formatting import number, percent, short
from .insights import Insights
from .native import bring_forward, make_nonactivating, overlay_titlebar
from .shell import Sidebar, Titlebar
from .ui import (
    Button, Chip, EmptyState, Icon, SettingRow, Switch, Toast, badge, card, card_header, label, meter,
    separator, set_badge, setting_list, stat_card,
)
from .usage import PROVIDERS, collect, periods, sources, totals
from .widget_position import QuotaButton, RailGrip, edge_positions


ASSETS = theme.ASSETS
COLORS = theme.PROVIDER_COLORS
MARKS = ("claude.svg", "chatgpt.svg", "gemini.svg")
QUOTAS = ((300, "quota_five", "Cota de 5 horas"), (10080, "quota_week", "Cota semanal"))
OPTIONS = {
    "widget": ("Exibir widget", "Mostra as cotas numa janela compacta fora do painel"),
    "top": ("Manter sempre no topo", "O widget fica acima das outras janelas"),
    "quota_five": ("Mostrar cota de 5 horas", ""),
    "quota_week": ("Mostrar cota semanal", ""),
    "renewal": ("Mostrar horário de renovação", ""),
}
PAGES = (
    ("Visão geral", "Consumo local e cotas das suas ferramentas de IA"),
    ("Ferramentas", "Fontes locais, planos e mensalidades cadastradas"),
    ("Personalização", "Atualização, conexão do Claude, aparência e widget"),
    ("Insights", "Histórico de tokens por período, ferramenta e modelo"),
    ("Conversas", "Conversas que mais consumiram tokens no período"),
    ("Sobre", "Versão, privacidade e informações do sistema"),
)
NAVIGATION = (
    ("Monitor", ((0, "Visão geral", "layout-dashboard"), (3, "Insights", "chart-column"),
                 (4, "Conversas", "messages-square"))),
    ("Configuração", ((1, "Ferramentas", "plug"), (2, "Personalização", "settings"), (5, "Sobre", "info"))),
)
MAC = sys.platform == "darwin"
CONTENT_WIDTH = 1152


class FloatingWidget(QWidget):
    """Janela do widget: não ativa o app no macOS e avisa quando é fechada."""

    dismissed = Signal()

    def __init__(self, *args, transparent=False):
        super().__init__(*args)
        self.transparent = transparent

    def paintEvent(self, event):
        if self.transparent or self.property("compactSummary"):
            return
        painter = QPainter(self)
        painter.fillRect(self.rect(), theme.color("background"))

    def showEvent(self, event):
        super().showEvent(event)
        make_nonactivating(self)

    def closeEvent(self, event):
        super().closeEvent(event)
        self.dismissed.emit()


class Window(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        # Organização e nome das preferências mantidos para preservar as configurações já salvas.
        # Os testes passam um QSettings próprio para nunca tocar nas preferências reais.
        self.settings = settings if settings is not None else QSettings("Kliqo", "Monitor")
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.data = {}
        self.claude_pool = ThreadPoolExecutor(max_workers=1)
        self.claude_key = ""
        self.claude_generation = 0
        self.claude_keychain = platform_keychain()
        self.claude_pending = None
        self.claude_readings = {}
        self.claude_status = ""
        self.quota_expiry = QTimer(self, singleShot=True)
        self.quota_expiry.timeout.connect(self.render)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(ASSETS / "kliqo-app.png")))
        self.resize(1200, 800)
        self.setMinimumSize(640, 480)
        # No macOS a área do título é do app e os botões da janela ficam sobrepostos à barra superior.
        overlay = overlay_titlebar(self)

        root = QWidget()
        root.setObjectName("root")
        if overlay:
            # O Qt reserva a área do título como margem segura; a barra superior do app ocupa esse espaço.
            for widget in (self, root):
                widget.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
        column = QVBoxLayout(root)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.titlebar = Titlebar(APP_NAME, overlay)
        self.titlebar.toggle_sidebar.connect(self.toggle_sidebar)
        column.addWidget(self.titlebar)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = Sidebar(NAVIGATION)
        self.sidebar.selected.connect(self.select)
        self.sidebar.status_clicked.connect(lambda: self.select(1))
        body.addWidget(self.sidebar)
        self.pages = QStackedWidget()
        self.pages.setObjectName("pages")
        body.addWidget(self.pages, 1)
        column.addLayout(body, 1)
        self.setCentralWidget(root)
        self.toast = Toast(root)
        self.narrow = None
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self.toggle_sidebar)

        self.chips = []
        self.headers = {}
        self.page_frames = []
        self.build_overview()
        self.build_tools()
        self.widget_labels = {}
        self.claude_widget_connect = {}
        self.empty_widgets = {}
        self.edge_expanded = False
        self.edge_selection = None
        self.previous_position = None
        self.build_preferences()
        self.insights = Insights(COLORS)
        self.page("Insights").addWidget(self.insights)
        self.conversations = Conversations(COLORS, [(ASSETS / name).read_bytes() for name in MARKS])
        conversations_page = self.page("Conversas")
        conversations_page.addWidget(self.conversations)
        conversations_page.addStretch()
        self.about = AboutPage(self.settings)
        self.page("Sobre").addWidget(self.about)
        self.build_widget()
        self.select(0, animate=False)
        self.apply_preferences()
        self.pages.setFocus()
        QApplication.styleHints().colorSchemeChanged.connect(self.apply_preferences)

        geometry = self.settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        self.sidebar.set_collapsed(self.settings.value("sidebar_collapsed", False, type=bool), animate=False)
        self.reflow()
        app = QApplication.instance()
        app.screenAdded.connect(self.watch_screen)
        app.screenRemoved.connect(self.refresh_screens)
        for screen in app.screens():
            screen.availableGeometryChanged.connect(self.position_widget)
        self.position_widget()
        self.poll = QTimer(self, interval=100)
        self.poll.timeout.connect(self.finish_refresh)
        self.poll.start()
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh)
        self.claude_timer = QTimer(self)
        self.claude_timer.timeout.connect(self.refresh_claude_session)
        self.poll.timeout.connect(self.finish_claude_read)
        self.configure_refresh_timers()
        self.local_refresh_interval.currentIndexChanged.connect(self.configure_refresh_timers)
        self.claude_refresh_interval.currentIndexChanged.connect(self.configure_refresh_timers)
        if not self.local_refresh_interval.currentData():
            self.set_status("Atualização automática desativada", "muted_foreground")
        if not self.claude_refresh_interval.currentData():
            self.claude_status = "Atualização automática das cotas desativada."
            self.render()

    # Estrutura ---------------------------------------------------------------

    def set_status(self, text, role="muted_foreground"):
        self.status.setText(text)
        self.sidebar.set_status(text, role)

    def toggle_sidebar(self):
        collapsed = not self.sidebar.collapsed
        self.sidebar.set_collapsed(collapsed)
        self.settings.setValue("sidebar_collapsed", collapsed)

    def configure_refresh_timers(self, *_):
        for key, control, timer, refresh in (
            ("local_refresh_minutes", self.local_refresh_interval, self.refresh_timer, self.refresh),
            ("claude_refresh_minutes", self.claude_refresh_interval, self.claude_timer, self.refresh_claude_session),
        ):
            minutes = control.currentData()
            self.settings.setValue(key, minutes)
            if not minutes:
                timer.stop()
            elif not timer.isActive():
                timer.start(minutes * 60_000)
                refresh()
            elif timer.interval() != minutes * 60_000:
                timer.start(minutes * 60_000)
        self.render()

    def refresh_interval(self, key, default, options):
        picker = QComboBox()
        picker.addItem("Desativada", 0)
        for minutes in options:
            picker.addItem(f"A cada {minutes} min", minutes)
        saved = picker.findData(self.settings.value(key, default, type=int))
        picker.setCurrentIndex(saved if saved >= 0 else picker.findData(default))
        return picker

    def page(self, title):
        """Página rolável com cabeçalho (título, subtítulo e ações) e largura máxima centralizada."""
        content = QWidget()
        content.setMaximumWidth(CONTENT_WIDTH)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 24, 32, 40)
        layout.setSpacing(16)
        header = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        header.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(6)
        titles.addWidget(label(title, "pageTitle"))
        subtitle = label(dict(PAGES)[title], "pageSubtitle")
        subtitle.setWordWrap(True)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        header.addLayout(actions)
        self.headers[title] = header, actions
        layout.addLayout(header)
        layout.addSpacing(8)
        page = QWidget()
        centered = QHBoxLayout(page)
        centered.setContentsMargins(0, 0, 0, 0)
        centered.addWidget(content)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        page.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        self.pages.addWidget(scroll)
        self.page_frames.append(layout)
        return layout

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reflow()
        self.toast.place()

    def moveEvent(self, event):
        super().moveEvent(event)
        if hasattr(self, "edge") and not self.edge_screen.currentData():
            self.position_widget()

    def reflow(self):
        if not hasattr(self, "preferences_row"):
            return
        narrow = self.width() < 960
        if narrow != self.narrow:
            # Como no Downloader: janelas estreitas recolhem a barra lateral automaticamente.
            if self.narrow is not None or narrow:
                self.sidebar.set_collapsed(narrow or self.settings.value("sidebar_collapsed", False, type=bool),
                                           animate=self.narrow is not None)
            self.narrow = narrow
        sidebar = 68 if self.sidebar.collapsed else 240
        content = min(CONTENT_WIDTH, self.width() - sidebar)
        horizontal = QBoxLayout.Direction.LeftToRight
        vertical = QBoxLayout.Direction.TopToBottom
        side = 20 if content < 700 else 32
        for layout in self.page_frames:
            layout.setContentsMargins(side, 24, side, 40)
        for header, _ in self.headers.values():
            header.setDirection(vertical if content < 620 else horizontal)
        self.overview_row.setDirection(vertical if content < 940 else horizontal)
        self.preferences_row.setDirection(vertical if content < 900 else horizontal)
        columns = 2 if content < 780 else 4
        for index, (frame, _, _) in enumerate(self.kpis):
            self.kpi_grid.removeWidget(frame)
            self.kpi_grid.addWidget(frame, index // columns, index % columns)
        for column in range(4):
            self.kpi_grid.setColumnStretch(column, 1 if column < columns else 0)

    def select(self, index, animate=True):
        self.pages.setCurrentIndex(index)
        self.sidebar.set_current(index)
        if not animate:
            return
        # Transição curta entre páginas, como no Downloader (160 ms).
        page = self.pages.currentWidget()
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity", page)
        fade.setDuration(160)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        fade.finished.connect(lambda: page.setGraphicsEffect(None))
        fade.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    # Visão geral -------------------------------------------------------------

    def build_overview(self):
        page = self.page("Visão geral")
        _, actions = self.headers["Visão geral"]
        self.status = label("Lendo registros locais…", "status")
        actions.addWidget(self.status, alignment=Qt.AlignmentFlag.AlignVCenter)
        pin = Button("Fixar widget", "pin")
        pin.clicked.connect(self.pin_widget)
        actions.addWidget(pin, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.refresh_button = Button("Atualizar", "refresh-cw", "primary")
        self.refresh_button.clicked.connect(self.refresh_all)
        actions.addWidget(self.refresh_button, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.kpi_grid = QGridLayout()
        self.kpi_grid.setSpacing(12)
        self.kpis = [stat_card(caption, icon) for caption, icon in (
            ("Tokens na semana", "coins"), ("Últimas 5 horas", "clock"),
            ("Vs. semana anterior", "trending-up"), ("Pico da semana", "flame"),
        )]
        page.addLayout(self.kpi_grid)

        self.overview_row = row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        row.setSpacing(12)
        self.summary = {}
        self.overview_cards = {}
        for name, color, mark in zip(PROVIDERS, COLORS, MARKS):
            frame, content = card(spacing=10)
            frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            content.setAlignment(Qt.AlignmentFlag.AlignTop)
            heading = QHBoxLayout()
            heading.setSpacing(10)
            chip = Chip((ASSETS / mark).read_bytes(), color, 36)
            self.chips.append(chip)
            heading.addWidget(chip)
            heading.addWidget(label(name, "cardTitle"), 1)
            pill = badge("—")
            heading.addWidget(pill)
            content.addLayout(heading)
            content.addSpacing(4)
            weekly = label("—", "stat")
            content.addWidget(weekly)
            content.addWidget(label("Tokens na semana", "body"))
            recent_row = QHBoxLayout()
            recent_row.addWidget(label("Últimas 5 horas", "muted"), 1)
            recent = label("—", "value")
            recent_row.addWidget(recent)
            content.addLayout(recent_row)
            content.addWidget(separator())
            content.addWidget(label("Cotas da assinatura", "field"))
            quotas = []
            for _, _, caption in QUOTAS:
                box = QWidget()
                box_layout = QVBoxLayout(box)
                box_layout.setContentsMargins(0, 2, 0, 2)
                box_layout.setSpacing(6)
                title_row = QHBoxLayout()
                title_row.addWidget(label(caption, "muted"), 1)
                value = label("Indisponível", "value")
                title_row.addWidget(value)
                box_layout.addLayout(title_row)
                progress = meter(color, name=f"{caption} · {name}")
                box_layout.addWidget(progress)
                renewal = label("", "caption")
                box_layout.addWidget(renewal)
                content.addWidget(box)
                quotas.append((box, value, progress, renewal))
            if name == "Claude Code":
                self.claude_overview_status = label("", "muted")
                self.claude_overview_status.setWordWrap(True)
                content.addWidget(self.claude_overview_status)
                self.claude_overview_connect = Button("Configurar sessionKey", "key-round", size="sm")
                self.claude_overview_connect.clicked.connect(self.open_claude_connection)
                content.addWidget(self.claude_overview_connect, alignment=Qt.AlignmentFlag.AlignLeft)
            content.addStretch()
            content.addWidget(separator())
            plan = label("—", "caption")
            plan.setWordWrap(True)
            content.addWidget(plan)
            self.summary[name] = weekly, recent, quotas, plan, pill
            self.overview_cards[name] = frame
            row.addWidget(frame, 1)
        page.addLayout(row)
        self.empty_overview, empty_layout = card(padding=0)
        empty_layout.addWidget(EmptyState("eye", "Nenhuma ferramenta no painel",
                                          "Escolha as ferramentas exibidas em Personalização."))
        page.addWidget(self.empty_overview)

        figure, plot = card()
        chart_header = card_header("Tokens por dia", "Semana atual · segunda a domingo · registros locais", "chart-column")
        self.legend = {}
        for name, color in zip(PROVIDERS, COLORS):
            item = QWidget()
            item_layout = QHBoxLayout(item)
            item_layout.setContentsMargins(10, 0, 0, 0)
            item_layout.setSpacing(6)
            dot = QFrame()
            dot.setFixedSize(9, 9)
            dot.setStyleSheet(f"background: {color}; border-radius: 3px;")
            item_layout.addWidget(dot)
            item_layout.addWidget(label(name, "caption"))
            chart_header.row.addWidget(item, alignment=Qt.AlignmentFlag.AlignVCenter)
            self.legend[name] = item
        plot.addWidget(chart_header)
        self.chart = DailyChart(COLORS)
        plot.addWidget(self.chart)
        page.addWidget(figure)
        self.figure = figure
        page.addStretch()

    # Ferramentas -------------------------------------------------------------

    def build_tools(self):
        page = self.page("Ferramentas")
        self.details = {}
        self.tool_badges = {}
        for index, (name, color, mark, (roots, _, _)) in enumerate(zip(PROVIDERS, COLORS, MARKS, sources())):
            frame, content = card(spacing=14)
            heading = QHBoxLayout()
            heading.setSpacing(12)
            chip = Chip((ASSETS / mark).read_bytes(), color, 40)
            self.chips.append(chip)
            heading.addWidget(chip)
            titles = QVBoxLayout()
            titles.setSpacing(2)
            titles.addWidget(label(name, "cardTitle"))
            status = label("Aguardando leitura", "muted")
            status.setWordWrap(True)
            titles.addWidget(status)
            heading.addLayout(titles, 1)
            state = badge("Aguardando")
            heading.addWidget(state, alignment=Qt.AlignmentFlag.AlignTop)
            self.tool_badges[name] = state
            content.addLayout(heading)
            source = QFrame()
            source.setObjectName("inset")
            source_layout = QVBoxLayout(source)
            source_layout.setContentsMargins(14, 12, 14, 12)
            source_layout.setSpacing(6)
            source_title = QHBoxLayout()
            source_title.setSpacing(6)
            source_title.addWidget(Icon("folder", "muted_foreground", 14))
            source_title.addWidget(label("Fonte local", "field"), 1)
            source_layout.addLayout(source_title)
            folders = label("\n".join(self.display_path(root) for root in roots), "code")
            folders.setWordWrap(True)
            folders.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            source_layout.addWidget(folders)
            detail = label("", "value")
            detail.setWordWrap(True)
            source_layout.addWidget(detail)
            content.addWidget(source)
            form = QGridLayout()
            form.setHorizontalSpacing(12)
            form.setVerticalSpacing(6)
            plan = QLineEdit(str(self.settings.value(f"plans/{index}/name", "")))
            plan.setPlaceholderText("Ex. Pro, Max, Plus")
            price = QLineEdit(str(self.settings.value(f"plans/{index}/price", "")))
            price.setPlaceholderText("Ex. 99,90")
            currency = QLineEdit(str(self.settings.value(f"plans/{index}/currency", "BRL")))
            currency.setMaxLength(3)
            currency.setMaximumWidth(96)
            for column, (caption, field) in enumerate((("Plano", plan), ("Mensalidade", price), ("Moeda", currency))):
                form.addWidget(label(caption, "field"), 0, column)
                form.addWidget(field, 1, column)
                field.setAccessibleName(f"{caption} · {name}")
            form.setColumnStretch(0, 3)
            form.setColumnStretch(1, 2)
            content.addLayout(form)
            if name == "Claude Code":
                self.claude_quota_status = label("", "muted")
                self.claude_quota_status.setWordWrap(True)
                content.addWidget(self.claude_quota_status)
            actions = QHBoxLayout()
            actions.setSpacing(8)
            if name == "Claude Code":
                connect = Button("Configurar sessionKey", "key-round")
                connect.clicked.connect(self.open_claude_connection)
                actions.addWidget(connect)
            actions.addStretch()
            save = Button("Salvar plano", "check", "secondary")
            save.clicked.connect(lambda checked=False, i=index: self.save_plan(i))
            actions.addWidget(save)
            content.addLayout(actions)
            page.addWidget(frame)
            self.details[name] = status, detail, plan, price, currency
        page.addStretch()

    def open_claude_connection(self):
        self.open_panel()
        self.select(2)
        self.claude_key_input.setFocus()

    def save_claude_session(self):
        key = self.claude_key_input.text().strip() or self.claude_key
        organization = self.claude_org_input.text().strip()
        if not KEY_PATTERN.fullmatch(key):
            self.claude_status = "Cole uma sessionKey válida do Claude."
        elif organization and not UUID_PATTERN.fullmatch(organization):
            self.claude_status = "O ID da organização deve ser um UUID."
        else:
            try:
                if self.claude_keychain is not None:
                    self.claude_keychain.save(key)
            except OSError:
                self.claude_status = "Não foi possível salvar a chave no Chaves do macOS."
                self.render()
                return
            self.settings.setValue("claude_session_saved", self.claude_keychain is not None)
            self.settings.setValue("claude_org", organization)
            self.claude_key_input.clear()
            self.claude_key = key
            self.claude_generation += 1
            self.claude_readings = {}
            self.claude_status = "Consultando cotas do Claude…"
            self.toast.show_message("Chave salva. Consultando cotas…")
            self.refresh_claude_session()
        self.render()

    def refresh_claude_session(self):
        if self.claude_pending is not None:
            return
        org = self.settings.value("claude_org", "")
        key = self.claude_key
        vault = self.claude_keychain
        if not key and not (vault and self.settings.value("claude_session_saved", False, type=bool)):
            return

        def query():
            try:
                credential = key or vault.load()
            except OSError:
                return "", {}, "Não foi possível ler a chave no Chaves do macOS."
            readings, message = read_quotas(credential, org)
            return credential, readings, message

        self.claude_pending = self.claude_generation, self.claude_pool.submit(query)

    def finish_claude_read(self):
        if self.claude_pending is None or not self.claude_pending[1].done():
            return
        generation, future = self.claude_pending
        self.claude_pending = None
        if generation != self.claude_generation:
            self.refresh_claude_session()
            return
        self.claude_key, self.claude_readings, self.claude_status = future.result()
        self.render()

    def remove_claude_session(self):
        try:
            if self.claude_keychain is not None:
                self.claude_keychain.remove()
        except OSError:
            self.claude_status = "Não foi possível remover a chave do Chaves do macOS."
            self.render()
            return
        self.claude_generation += 1
        self.settings.remove("claude_session_saved")
        self.settings.remove("claude_org")
        self.claude_key_input.clear()
        self.claude_org_input.clear()
        self.claude_key = ""
        self.claude_readings = {}
        self.claude_status = ""
        self.toast.show_message("Chave removida")
        self.render()

    def refresh_all(self):
        self.refresh()
        self.refresh_claude_session()

    @staticmethod
    def display_path(path):
        if path.is_relative_to(Path.home()):
            return str(Path("~") / path.relative_to(Path.home()))
        return str(path)

    def save_plan(self, index):
        status, _, plan, price, currency = self.details[PROVIDERS[index]]
        amount = price.text().strip()
        code = currency.text().strip().upper()
        if amount:
            try:
                value = Decimal(amount.replace(",", "."))
                valid = value.is_finite() and value >= 0 and value.as_tuple().exponent >= -2
            except InvalidOperation:
                valid = False
            if not valid or len(code) != 3 or not code.isascii() or not code.isalpha():
                status.setText("Informe uma mensalidade válida e uma moeda de três letras.")
                self.toast.show_message("Revise a mensalidade e a moeda", "destructive")
                return
        for key, value in (("name", plan.text().strip()), ("price", amount), ("currency", code)):
            self.settings.setValue(f"plans/{index}/{key}", value)
        self.toast.show_message(f"Plano do {PROVIDERS[index]} salvo")
        self.render()

    # Personalização ----------------------------------------------------------

    def build_preferences(self):
        page = self.page("Personalização")
        schedule, schedule_layout = card(spacing=4)
        schedule_layout.addWidget(card_header(
            "Atualização automática", "Os registros locais e as cotas do Claude têm intervalos independentes.", "timer"))
        self.local_refresh_interval = self.refresh_interval("local_refresh_minutes", 2, (1, 2, 5, 10, 15, 30, 60))
        self.claude_refresh_interval = self.refresh_interval("claude_refresh_minutes", 5, (5, 10, 15, 30, 60))
        schedule_layout.addWidget(setting_list((
            SettingRow("Leitura dos registros locais", self.local_refresh_interval,
                       "Tokens de Claude Code, Codex e Gemini CLI neste dispositivo"),
            SettingRow("Consulta das cotas do Claude", self.claude_refresh_interval,
                       "Usa a sessionKey configurada abaixo"),
        )))
        page.addWidget(schedule)

        session, session_layout = card(spacing=4)
        session_layout.addWidget(card_header(
            "Cotas do Claude",
            "A sessionKey é usada somente para consultar o uso do Claude"
            + (" e fica salva no Chaves do macOS." if self.claude_keychain is not None
               else " e fica em memória durante a execução."),
            "key-round",
        ))
        self.claude_key_input = QLineEdit()
        self.claude_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.claude_key_input.setPlaceholderText("Cole a sessionKey do Claude")
        self.claude_key_input.setMaxLength(2058)
        self.claude_org_input = QLineEdit(str(self.settings.value("claude_org", "")))
        self.claude_org_input.setPlaceholderText("Opcional")
        session_layout.addWidget(setting_list((
            SettingRow("sessionKey", self.claude_key_input, "Cole a chave somente neste campo", 360),
            SettingRow("ID da organização", self.claude_org_input,
                       "Necessário apenas quando a conta tem mais de uma organização", 360),
        )))
        session_buttons = QHBoxLayout()
        session_buttons.setContentsMargins(0, 6, 0, 0)
        session_buttons.setSpacing(8)
        save = Button("Salvar e consultar", "check", "primary")
        save.clicked.connect(self.save_claude_session)
        self.claude_key_input.returnPressed.connect(self.save_claude_session)
        session_buttons.addWidget(save)
        self.claude_remove = Button("Remover chave")
        self.claude_remove.clicked.connect(self.remove_claude_session)
        session_buttons.addWidget(self.claude_remove)
        session_buttons.addStretch()
        session_layout.addLayout(session_buttons)
        self.claude_config_status = label("", "muted")
        self.claude_config_status.setWordWrap(True)
        self.claude_config_status.setContentsMargins(0, 8, 0, 0)
        session_layout.addWidget(self.claude_config_status)
        page.addWidget(session)

        appearance, appearance_layout = card(spacing=4)
        appearance_layout.addWidget(card_header("Aparência", "Tema claro, escuro ou igual ao do sistema.", "palette"))
        self.theme = QComboBox()
        self.theme.addItems(("Sistema", "Claro", "Escuro"))
        self.theme.setCurrentIndex(self.settings.value("theme", 0, type=int))
        self.theme.currentIndexChanged.connect(self.apply_preferences)
        appearance_layout.addWidget(SettingRow("Tema", self.theme))
        page.addWidget(appearance)

        left = QVBoxLayout()
        left.setSpacing(16)
        shown, shown_layout = card(spacing=4)
        shown_layout.addWidget(card_header(
            "Ferramentas exibidas", "Escolha separadamente o que aparece no painel e no widget.", "eye"))
        visibility = QGridLayout()
        visibility.setContentsMargins(0, 10, 0, 4)
        visibility.setVerticalSpacing(12)
        visibility.setColumnStretch(1, 1)
        visibility.addWidget(label("Painel", "caption"), 0, 2, Qt.AlignmentFlag.AlignHCenter)
        visibility.addWidget(label("Widget", "caption"), 0, 3, Qt.AlignmentFlag.AlignHCenter)
        visibility.setColumnMinimumWidth(2, 72)
        visibility.setColumnMinimumWidth(3, 72)
        self.provider_options = {}
        for row_index, (name, color, mark) in enumerate(zip(PROVIDERS, COLORS, MARKS), 1):
            visibility.addWidget(Chip((ASSETS / mark).read_bytes(), color, 26), row_index, 0)
            visibility.addWidget(label(name, "field"), row_index, 1)
            for column, target in enumerate(("painel", "widget"), 2):
                checkbox = QCheckBox()
                checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
                checkbox.setAccessibleName(f"Exibir {name} no {target}")
                checkbox.setChecked(self.settings.value(f"visible/{target}/{name}", True, type=bool))
                checkbox.toggled.connect(self.apply_preferences)
                visibility.addWidget(checkbox, row_index, column, Qt.AlignmentFlag.AlignHCenter)
                self.provider_options[target, name] = checkbox
        shown_layout.addLayout(visibility)
        left.addWidget(shown)

        frame, content = card(spacing=4)
        content.addWidget(card_header("Widget", "Janela compacta com as cotas, flutuante ou presa a uma borda.",
                                      "app-window"))
        self.widget_position = QComboBox()
        for name, value in (("Flutuante", "floating"), ("Borda esquerda", "left"), ("Borda direita", "right")):
            self.widget_position.addItem(name, value)
        index = self.widget_position.findData(self.settings.value("widget_position", "floating"))
        self.widget_position.setCurrentIndex(max(0, index))
        self.edge_alignment = QComboBox()
        for name, value in (("Superior", "top"), ("Central", "center"), ("Inferior", "bottom"), ("Personalizada", "custom")):
            self.edge_alignment.addItem(name, value)
        index = self.edge_alignment.findData(self.settings.value("widget_alignment", "center"))
        self.edge_alignment.setCurrentIndex(max(0, index))
        self.edge_screen = QComboBox()
        self.refresh_screens()
        self.options = {}
        rows = []
        for key, (title, hint) in OPTIONS.items():
            switch = Switch(title)
            switch.setChecked(self.settings.value(key, key not in {"widget", "top"}, type=bool))
            switch.toggled.connect(self.apply_preferences)
            self.options[key] = switch
        rows.append(SettingRow(OPTIONS["widget"][0], self.options["widget"], OPTIONS["widget"][1]))
        rows.append(SettingRow(OPTIONS["top"][0], self.options["top"], OPTIONS["top"][1]))
        for title, control, hint in (
            ("Posição", self.widget_position, ""),
            ("Altura na borda", self.edge_alignment, "Arraste a faixa para escolher uma altura personalizada"),
            ("Monitor", self.edge_screen, ""),
        ):
            rows.append(SettingRow(title, control, hint, 220))
            control.currentIndexChanged.connect(self.apply_preferences)
        for key in ("quota_five", "quota_week", "renewal"):
            rows.append(SettingRow(OPTIONS[key][0], self.options[key]))
        content.addWidget(setting_list(rows))
        left.addWidget(frame)

        self.preferences_row = row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        row.setSpacing(16)
        row.addLayout(left, 3)
        preview = QFrame()
        preview.setObjectName("stage")
        preview_layout = QVBoxLayout(preview)
        preview_layout.setContentsMargins(20, 18, 20, 20)
        preview_layout.setSpacing(12)
        preview_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        preview_header = QHBoxLayout()
        preview_header.setSpacing(6)
        preview_header.addWidget(Icon("eye", "muted_foreground", 14))
        preview_header.addWidget(label("Prévia do widget", "muted"), 1)
        preview_layout.addLayout(preview_header)
        self.add_widget_content(preview_layout, "preview")
        preview_layout.addStretch()
        row.addWidget(preview, 2, Qt.AlignmentFlag.AlignTop)
        page.addLayout(row)
        page.addStretch()

    # Widget ------------------------------------------------------------------

    def build_widget(self):
        # Janelas que não ativam o app: clicar no widget não traz a janela principal para a frente.
        passive = Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
        self.widget = FloatingWidget(None, passive)
        self.widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.widget.setWindowTitle(f"Cotas — {APP_NAME}")
        self.widget.setMinimumWidth(355)
        self.widget.dismissed.connect(self.dismiss_details)
        self.widget_scroll = QScrollArea()
        self.widget_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.widget_scroll.setWidgetResizable(True)
        detail = QWidget()
        self.widget_detail_layout = QVBoxLayout(detail)
        self.widget_detail_margins = self.widget_detail_layout.contentsMargins()
        self.widget_quota_layouts = []
        self.add_widget_content(self.widget_detail_layout, "window")
        self.widget_scroll.setWidget(detail)
        self.edge_resize = QTimer(self, singleShot=True)
        self.edge_resize.timeout.connect(self.position_widget)
        detail.installEventFilter(self)
        detail.setAutoFillBackground(False)
        self.widget_scroll.viewport().setAutoFillBackground(False)
        view = QVBoxLayout(self.widget)
        view.setContentsMargins(0, 0, 0, 0)
        view.addWidget(self.widget_scroll)

        self.edge = FloatingWidget(None, passive | Qt.WindowType.FramelessWindowHint, transparent=True)
        self.edge.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.edge.setWindowTitle(f"Cotas na borda — {APP_NAME}")
        self.edge.dismissed.connect(lambda: self.options["widget"].setChecked(False))
        rail, content = card()
        rail.setObjectName("edgeRail")
        content.setContentsMargins(5, 3, 5, 7)
        content.setSpacing(4)
        grip = RailGrip()
        grip.dragged.connect(self.move_edge_vertically)
        content.addWidget(grip)
        self.edge_buttons = {}
        for name, mark, color in zip(PROVIDERS, MARKS, COLORS):
            button = QuotaButton(name, (ASSETS / mark).read_bytes(), color)
            button.clicked.connect(lambda checked=False, provider=name: self.toggle_edge_panel(provider))
            content.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)
            self.edge_buttons[name] = button
        self.edge_empty = Button(icon="layout-dashboard", variant="ghost", size="icon",
                                 tooltip=f"Escolher ferramentas no painel do {APP_NAME}")
        self.edge_empty.clicked.connect(self.open_panel)
        content.addWidget(self.edge_empty, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.edge_refresh = Button(icon="refresh-cw", variant="ghost", size="icon", tooltip="Atualizar cotas")
        self.edge_refresh.clicked.connect(self.refresh_all)
        content.addWidget(self.edge_refresh, alignment=Qt.AlignmentFlag.AlignHCenter)
        # Largura fixa: os indicadores (44 px) e os botões ficam no mesmo eixo central da faixa.
        for button in (self.edge_empty, self.edge_refresh):
            button.setFixedSize(34, 34)
        rail.setFixedWidth(56)  # 44 px + margens de 5 px + borda de 1 px
        frame = QVBoxLayout(self.edge)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.addWidget(rail)

    def watch_screen(self, screen):
        screen.availableGeometryChanged.connect(self.position_widget)
        self.refresh_screens()

    def refresh_screens(self, *_):
        selected = self.settings.value("widget_screen", "")
        self.edge_screen.blockSignals(True)
        self.edge_screen.clear()
        self.edge_screen.addItem("Monitor do painel", "")
        for screen in QApplication.screens():
            self.edge_screen.addItem(screen.name(), screen.name())
        self.edge_screen.setCurrentIndex(max(0, self.edge_screen.findData(selected)))
        self.edge_screen.blockSignals(False)
        self.position_widget()

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.Type.LayoutRequest and hasattr(self, "edge_resize")
                and watched is self.widget_scroll.widget() and self.edge_expanded):
            self.edge_resize.start(0)
        return super().eventFilter(watched, event)

    def position_widget(self, *_):
        if not hasattr(self, "edge") or self.widget_position.currentData() == "floating":
            return
        screen = self.widget_edge_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        # A provider switch can change this layout before Qt delivers LayoutRequest
        # to the scroll area. Refresh the outer size hint before sizing the window.
        self.widget_content.activate()
        self.widget_detail_layout.activate()
        size = self.widget_scroll.widget().sizeHint()
        self.widget.resize(max(self.widget.minimumWidth(), size.width() + 4), min(size.height(), max(120, area.height() - 40)))
        self.edge.adjustSize()
        offset = self.settings.value("widget_vertical_offset", 0.5, type=float)
        rail, detail = edge_positions(area, self.edge.frameSize(), self.widget.frameSize(),
                                      self.widget_position.currentData(), self.edge_alignment.currentData(), offset)
        self.edge.move(rail)
        self.widget.move(detail)

    def widget_edge_screen(self):
        name = self.edge_screen.currentData()
        screen = next((item for item in QApplication.screens() if item.name() == name), None)
        return screen or self.screen() or QApplication.primaryScreen()

    def move_edge_vertically(self, top):
        screen = self.widget_edge_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        travel = area.height() - self.edge.frameSize().height()
        if travel <= 0:
            return
        offset = min(1.0, max(0.0, (top - area.top()) / travel))
        self.settings.setValue("widget_vertical_offset", offset)
        self.edge_alignment.setCurrentIndex(self.edge_alignment.findData("custom"))
        self.position_widget()

    def toggle_edge_panel(self, provider):
        self.edge_expanded = not (self.edge_expanded and self.edge_selection == provider)
        self.edge_selection = provider
        self.update_widget_providers()
        self.position_widget()
        self.widget_scroll.verticalScrollBar().setValue(0)
        if self.edge_expanded:
            bring_forward(self.widget)

    def update_widget_providers(self):
        floating = self.widget_position.currentData() == "floating"
        if self.edge_expanded and not self.provider_options["widget", self.edge_selection].isChecked():
            self.edge_expanded = False
        for name in PROVIDERS:
            enabled = self.provider_options["widget", name].isChecked()
            self.widget_labels["window", name][0].setVisible(enabled and (floating or name == self.edge_selection))
            self.widget_labels["preview", name][0].setVisible(enabled)
        self.widget.setVisible(self.options["widget"].isChecked() and (floating or self.edge_expanded))

    def dismiss_details(self):
        if self.widget_position.currentData() == "floating":
            self.options["widget"].setChecked(False)
        else:
            self.edge_expanded = False

    def pin_widget(self):
        self.options["top"].setChecked(True)
        self.options["widget"].setChecked(True)
        bring_forward(self.widget if self.widget_position.currentData() == "floating" else self.edge)

    def add_widget_content(self, layout, target):
        frame, content = card("widgetCard")
        content.setContentsMargins(16, 14, 16, 14)
        content.setSpacing(10)
        header_widget = QWidget()
        header = QHBoxLayout(header_widget)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        mark = QSvgWidget(str(ASSETS / "kliqo-monitor.svg"))
        mark.setFixedSize(26, 26)
        header.addWidget(mark)
        brand = QVBoxLayout()
        brand.setSpacing(0)
        brand.addWidget(label(APP_NAME, "cardTitle"))
        brand.addWidget(label("Kliqo · cotas de IA", "caption"))
        header.addLayout(brand, 1)
        if target == "window":
            self.widget_pin = Button("Fixar", "pin", size="sm", tooltip="Manter o widget acima das outras janelas")
            self.widget_pin.setCheckable(True)
            self.widget_pin.toggled.connect(self.options["top"].setChecked)
            header.addWidget(self.widget_pin)
            self.widget_refresh = Button(icon="refresh-cw", size="icon", tooltip="Atualizar")
            self.widget_refresh.clicked.connect(self.refresh_all)
            header.addWidget(self.widget_refresh)
        content.addWidget(header_widget)
        if target == "window":
            self.widget_header = header_widget
            self.widget_card = frame
            self.widget_content = content
        for name, color, mark in zip(PROVIDERS, COLORS, MARKS):
            provider = QWidget()
            group = QVBoxLayout(provider)
            group.setContentsMargins(0, 0, 0, 0)
            group.setSpacing(6)
            group.setAlignment(Qt.AlignmentFlag.AlignTop)
            group.addWidget(separator())
            group.addSpacing(4)
            row = QHBoxLayout()
            row.setSpacing(8)
            chip = Chip((ASSETS / mark).read_bytes(), color, 24)
            self.chips.append(chip)
            row.addWidget(chip)
            row.addWidget(label(name, "cardTitle"), 1)
            group.addLayout(row)
            quotas = {}
            quota_columns = QBoxLayout(QBoxLayout.Direction.TopToBottom)
            quota_columns.setSpacing(group.spacing())
            group.addLayout(quota_columns)
            if target == "window":
                self.widget_quota_layouts.append(quota_columns)
            for minutes, _, caption in QUOTAS:
                quota = QWidget()
                quota_layout = QVBoxLayout(quota)
                quota_layout.setContentsMargins(0, 0, 0, 0)
                quota_layout.setSpacing(5)
                heading = QHBoxLayout()
                heading.addWidget(label(caption, "muted"), 1)
                value = label("", "value")
                heading.addWidget(value)
                quota_layout.addLayout(heading)
                bar = meter(color, 5, f"{caption} · {name}")
                quota_layout.addWidget(bar)
                renewal = label("", "caption")
                quota_layout.addWidget(renewal)
                quota_columns.addWidget(quota, 1)
                quotas[minutes] = quota, value, bar, renewal
            if name == "Claude Code":
                connect = Button("Configurar sessionKey", "key-round", size="sm")
                connect.clicked.connect(self.open_claude_connection)
                group.addWidget(connect, alignment=Qt.AlignmentFlag.AlignLeft)
                self.claude_widget_connect[target] = connect
            content.addWidget(provider)
            self.widget_labels[target, name] = provider, quotas
        empty = label("Escolha as ferramentas em Personalização.", "muted")
        empty.setWordWrap(True)
        content.addWidget(empty)
        self.empty_widgets[target] = empty
        button = Button("Abrir painel", "layout-dashboard", size="sm")
        if target == "window":
            button.clicked.connect(self.open_panel)
        else:
            button.setEnabled(False)
        content.addWidget(button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(frame)

    def open_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.select(0)

    def apply_preferences(self, *_):
        mode = self.theme.currentIndex()
        self.settings.setValue("theme", mode)
        for key, switch in self.options.items():
            self.settings.setValue(key, switch.isChecked())
        for (target, name), checkbox in self.provider_options.items():
            self.settings.setValue(f"visible/{target}/{name}", checkbox.isChecked())
        system_dark = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        dark = system_dark if mode == 0 else mode == 2
        if theme.current() is not (theme.DARK if dark else theme.LIGHT) or not QApplication.instance().styleSheet():
            theme.apply(dark)
        foreground = theme.current()["foreground"]
        for button in self.edge_buttons.values():
            button.set_foreground(foreground)
        position = self.widget_position.currentData()
        floating = position == "floating"
        self.widget.setProperty("compactSummary", not floating)
        name = "widgetCard" if floating else "edgeSummary"
        if self.widget_card.objectName() != name:
            self.widget_card.setObjectName(name)
            self.widget_card.style().unpolish(self.widget_card)
            self.widget_card.style().polish(self.widget_card)
        if self.previous_position == "floating" and not floating:
            self.settings.setValue("floating_widget_position", self.widget.pos())
        if self.previous_position != position:
            self.edge_expanded = False
            self.previous_position = position
            self.widget.setWindowFlag(Qt.WindowType.FramelessWindowHint, not floating)
            self.widget.setMinimumWidth(355 if floating else 330)
            if floating:
                self.widget_detail_layout.setContentsMargins(self.widget_detail_margins)
            else:
                self.widget_detail_layout.setContentsMargins(0, 0, 0, 0)
            for quotas in self.widget_quota_layouts:
                quotas.setDirection(QBoxLayout.Direction.TopToBottom if floating else QBoxLayout.Direction.LeftToRight)
                quotas.setSpacing(6 if floating else 16)
            self.widget_header.setVisible(floating)
            self.widget_content.setContentsMargins(*(16, 14, 16, 14) if floating else (12, 9, 12, 10))
            self.widget_content.setSpacing(10 if floating else 6)
            self.widget_content.setAlignment(Qt.AlignmentFlag(0) if floating else Qt.AlignmentFlag.AlignTop)
            if floating:
                point = self.settings.value("floating_widget_position")
                if point is not None and QApplication.screenAt(point) is not None:
                    self.widget.move(point)
        self.settings.setValue("widget_position", position)
        self.settings.setValue("widget_alignment", self.edge_alignment.currentData())
        self.settings.setValue("widget_screen", self.edge_screen.currentData())
        self.edge_alignment.setEnabled(not floating)
        self.edge_screen.setEnabled(not floating)
        pinned = self.options["top"].isChecked()
        for window in (self.edge, self.widget):
            window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, pinned)
            window.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, pinned)
        self.widget_pin.blockSignals(True)
        self.widget_pin.setChecked(pinned)
        self.widget_pin.blockSignals(False)
        self.widget_pin.setText("Fixado" if pinned else "Fixar")
        visible = self.options["widget"].isChecked()
        if not visible:
            self.edge_expanded = False
        self.edge.setVisible(visible and not floating)
        self.render()

    # Coleta e exibição -------------------------------------------------------

    def refresh(self):
        if self.pending is None:
            self.refresh_button.setEnabled(False)
            self.widget_refresh.setEnabled(False)
            self.set_status("Lendo registros locais…", "muted_foreground")
            self.pending = self.pool.submit(collect)

    def finish_refresh(self):
        if self.pending is None or not self.pending.done():
            return
        try:
            self.data = self.pending.result()
            self.insights.set_data(self.data)
            self.conversations.set_data(self.data)
            self.about.set_data(self.data)
        except (OSError, ValueError):
            self.set_status("Falha ao ler os registros locais", "destructive")
        else:
            self.set_status("Última leitura às " + datetime.now().strftime("%H:%M"), "success")
        finally:
            self.pending = None
            self.refresh_button.setEnabled(True)
            self.widget_refresh.setEnabled(True)
            self.render()

    def render(self):
        now, start = periods()
        previous_start = (start.replace(tzinfo=None) - timedelta(days=7)).astimezone()
        previous_end = (now.astimezone().replace(tzinfo=None) - timedelta(days=7)).astimezone()
        current_total = previous_total = five_sum = active = 0
        daily_totals = [[0] * 7 for _ in PROVIDERS]
        expiry_times = []
        claude_interval = self.claude_refresh_interval.currentData()
        for index, name in enumerate(PROVIDERS):
            events, available, errors, limits = self.data.get(name, ([], False, 0, {}))
            desktop = name == "Claude Code"
            if desktop:
                limits = {}
                for minutes, quota in self.claude_readings.items():
                    observed, _, reset = quota
                    expiry = reset
                    if claude_interval:
                        freshness = observed + timedelta(minutes=max(10, claude_interval * 2))
                        expiry = min(expiry, freshness.timestamp())
                    if expiry > now.timestamp():
                        limits[minutes] = quota
                        expiry_times.append(expiry)
            weekly, recent, quota_widgets, plan_label, pill = self.summary[name]
            show_overview = self.provider_options["painel", name].isChecked()
            show_widget = self.provider_options["widget", name].isChecked()
            self.overview_cards[name].setVisible(show_overview)
            self.legend[name].setVisible(show_overview)
            available_limits = {}
            for (box, value_label, progress, renewal_label), (minutes, _, _) in zip(quota_widgets, QUOTAS):
                box.setVisible(name != "Claude Code" or bool(limits))
                _, used, reset = limits.get(minutes, ("", 0, 0))
                available_quota = minutes in limits if desktop else reset is not None and reset > now.timestamp()
                progress.setVisible(available_quota)
                renewal_label.setVisible(available_quota)
                if not available_quota:
                    value_label.setText("Conectar conta" if name == "Claude Code" and not limits else "Indisponível")
                    value_label.setToolTip("")
                    continue
                expiry_times.append(reset)
                renewal = datetime.fromtimestamp(reset).strftime("%d/%m às %H:%M")
                context = f"Renova em {renewal}"
                title = f"{percent(used)} usado"
                available_limits[minutes] = title, round(used), context
                progress.setValue(round(used))
                value_label.setText(title)
                renewal_label.setText(context)
                value_label.setToolTip(f"{title} · {context}")
            if name == "Claude Code":
                disconnected = not available_limits
                self.claude_overview_connect.setVisible(disconnected)
                self.claude_overview_status.setVisible(disconnected)
                status_text = self.claude_status or "Configure a sessionKey do Claude para mostrar as cotas."
                if limits:
                    observed = max(quota[0] for quota in limits.values()).astimezone()
                    status_text += f" Última consulta em {observed:%d/%m às %H:%M}."
                self.claude_overview_status.setText(status_text)
                self.claude_config_status.setText(status_text)
                self.claude_remove.setVisible(bool(self.claude_key) or self.settings.contains("claude_session_saved"))
                self.claude_quota_status.setText(status_text)
            status, detail, *_ = self.details[name]
            incoming, outgoing = totals(events, start, now)
            week_total = incoming + outgoing
            five_total = sum(totals(events, now - timedelta(hours=5), now))
            known = available and (bool(events) or not errors)
            if show_overview:
                current_total += week_total
                previous_total += sum(totals(events, previous_start, previous_end))
                if known:
                    five_sum += five_total
                    active += 1
                for item in events:
                    if start <= item.time <= now:
                        daily_totals[index][item.time.astimezone().weekday()] += item.total
            weekly.setText(number(week_total) if known else "—")
            recent.setText(number(five_total) if known else "—")
            recent.setToolTip(f"{number(five_total)} tokens nas últimas 5 horas" if known else "")
            if known and week_total:
                set_badge(pill, "Ativo", "success")
            else:
                set_badge(pill, "Sem uso na semana" if known else "Sem dados locais", "outline")
            plan = self.settings.value(f"plans/{index}/name", "") or "Plano não informado"
            amount = self.settings.value(f"plans/{index}/price", "")
            currency = self.settings.value(f"plans/{index}/currency", "BRL")
            plan_label.setText(f"{plan} · {currency} {amount}/mês" if amount else plan)
            message = "Registros locais encontrados" if available else "Fonte local ainda não detectada"
            if errors:
                message += f" · {errors} arquivo(s) com falha de leitura"
            status.setText(message if self.data else "Aguardando leitura")
            if not self.data:
                set_badge(self.tool_badges[name], "Aguardando", "outline")
            elif available:
                set_badge(self.tool_badges[name], "Com falhas" if errors else "Detectada", "warning" if errors else "success")
            else:
                set_badge(self.tool_badges[name], "Não detectada", "outline")
            detail.setText(
                f"Semana atual · {number(incoming)} entrada · {number(outgoing)} saída" if known
                else "Contagem indisponível"
            )
            rail_button = self.edge_buttons[name]
            rail_button.setVisible(show_widget)
            rail_value = next(
                ((available_limits[minutes][1], caption) for minutes, option, caption in QUOTAS
                 if self.options[option].isChecked() and minutes in available_limits),
                (None, None),
            )
            rail_button.set_reading(*rail_value)
            for target in ("window", "preview"):
                _, quotas = self.widget_labels[target, name]
                if name == "Claude Code":
                    self.claude_widget_connect[target].setVisible(
                        not available_limits and any(self.options[option].isChecked() for _, option, _ in QUOTAS)
                    )
                for minutes, option, _ in QUOTAS:
                    quota, value, bar, renewal = quotas[minutes]
                    reading = available_limits.get(minutes)
                    quota.setVisible(self.options[option].isChecked() and (name != "Claude Code" or bool(available_limits)))
                    if reading:
                        display, rounded, context = reading
                        bar.show()
                        renewal.setVisible(bool(context) and self.options["renewal"].isChecked())
                        value.setText(display)
                        bar.setValue(rounded)
                        renewal.setText(context)
                    else:
                        value.setText("Indisponível")
                        bar.hide()
                        renewal.hide()
        has_overview = any(self.provider_options["painel", name].isChecked() for name in PROVIDERS)
        has_widget = any(self.provider_options["widget", name].isChecked() for name in PROVIDERS)
        self.empty_overview.setVisible(not has_overview)
        self.figure.setVisible(has_overview)
        for empty in self.empty_widgets.values():
            empty.setVisible(not has_widget)
        self.edge_empty.setVisible(not has_widget)
        self.update_widget_providers()
        if expiry_times:
            remaining = ceil((min(expiry_times) - datetime.now().timestamp()) * 1000)
            self.quota_expiry.start(min(2_147_483_647, max(1, remaining)))
        else:
            self.quota_expiry.stop()
        if self.widget_position.currentData() == "floating":
            self.widget.resize(self.widget_scroll.widget().sizeHint())
        else:
            self.position_widget()
        series = [list(day) for day in zip(*daily_totals)]
        today = now.astimezone().weekday()
        self.chart.set_data(series, today)
        visible_count = sum(self.provider_options["painel", name].isChecked() for name in PROVIDERS)
        (_, week_value, week_note), (_, five_value, five_note), (_, change_value, change_note), \
            (_, peak_value, peak_note) = self.kpis
        loaded = bool(self.data)
        week_value.setText(short(current_total) if loaded else "—")
        week_value.setToolTip(f"{number(current_total)} tokens")
        week_note.setText(f"{active} de {visible_count} ferramentas com registros")
        five_value.setText(short(five_sum) if loaded else "—")
        five_value.setToolTip(f"{number(five_sum)} tokens")
        five_note.setText("Janela móvel · registros locais")
        if previous_total:
            change = (current_total / previous_total - 1) * 100
            change_value.setText(f"{change:+.0f}%".replace("-", "−"))
            change_note.setText("Mesmo período da semana anterior")
        else:
            change_value.setText("—")
            change_note.setText("Disponível com registros da semana anterior")
        day_totals = [sum(day) for day in series]
        peak = max(range(7), key=day_totals.__getitem__)
        if day_totals[peak]:
            peak_value.setText(short(day_totals[peak]))
            peak_value.setToolTip(f"{number(day_totals[peak])} tokens")
            peak_note.setText(("Hoje" if peak == today else DAYS[peak]) + " · maior consumo da semana")
        else:
            peak_value.setText("—")
            peak_note.setText("Sem consumo registrado nesta semana")

    def closeEvent(self, event):
        self.settings.setValue("geometry", self.saveGeometry())
        self.pool.shutdown(wait=False, cancel_futures=True)
        if self.widget_position.currentData() == "floating" and self.widget.isVisible():
            self.settings.setValue("floating_widget_position", self.widget.pos())
        self.widget.hide()
        self.edge.hide()
        self.claude_pool.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("Kliqo")
    app.setWindowIcon(QIcon(str(ASSETS / "kliqo-app.png")))
    theme.load_fonts()
    window = Window()
    window.show()
    return app.exec()
