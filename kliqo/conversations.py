"""Token consumption by conversation, restricted to the selected dates."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from .formatting import number, short
from .insights import CUSTOM, DEFAULT_PERIOD, PERIODS, date_pickers, date_range, describe_range, filter_bar
from .ui import Button, Chip, EmptyState, card, card_header, label, meter, separator, stat_card
from .usage import PROVIDERS


PAGE_SIZE = 15
ORIGINS = {"Claude Code": "Claude Code", "Codex": "ChatGPT · Codex", "Gemini CLI": "Gemini CLI"}


@dataclass
class Conversation:
    provider: str
    identifier: str
    title: str
    latest: datetime
    incoming: int = 0
    outgoing: int = 0
    project: str = ""

    @property
    def total(self):
        return self.incoming + self.outgoing


def index_conversations(data):
    days = defaultdict(dict)
    titles = {}
    for provider, (events, _, _, _) in data.items():
        for item in events:
            if not item.conversation:
                continue
            if item.title:
                titles[provider, item.conversation] = item.title
            day = item.time.astimezone().date()
            key = provider, item.conversation
            if key not in days[day]:
                days[day][key] = Conversation(provider, item.conversation, item.title, item.time, project=item.project)
            row = days[day][key]
            row.project = row.project or item.project
            row.incoming += item.incoming
            row.outgoing += item.outgoing
            row.latest = max(row.latest, item.time)
    return days, titles


def rank_conversations(days, titles, start, end, provider=None):
    grouped = {}
    for day, rows in days.items():
        if start <= day <= end:
            for key, item in rows.items():
                if provider and item.provider != provider:
                    continue
                if key not in grouped:
                    grouped[key] = Conversation(item.provider, item.identifier, titles.get(key, item.title), item.latest, project=item.project)
                row = grouped[key]
                row.project = row.project or item.project
                row.incoming += item.incoming
                row.outgoing += item.outgoing
                row.latest = max(row.latest, item.latest)
    return sorted(grouped.values(), key=lambda item: (-item.total, -item.latest.timestamp(), item.identifier))


class Conversations(QWidget):
    def __init__(self, colors, marks):
        super().__init__()
        self.colors = dict(zip(PROVIDERS, colors))
        self.marks = dict(zip(PROVIDERS, marks))
        self.days = {}
        self.titles = {}
        self.ranking = []
        self.page = 0
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        self.period = QComboBox()
        self.period.addItems(PERIODS)
        self.period.setCurrentIndex(DEFAULT_PERIOD)
        self.provider = QComboBox()
        self.provider.addItem("Todas as ferramentas")
        for provider in PROVIDERS:
            self.provider.addItem(ORIGINS[provider], provider)
        toolbar, filters = filter_bar((("Período", self.period), ("Fonte", self.provider)))
        self.custom, self.start, self.end = date_pickers()
        filters.addWidget(self.custom, 2, 0, 1, 2)
        root.addWidget(toolbar)

        totals = QHBoxLayout()
        totals.setSpacing(12)
        self.summary = []
        for caption, icon in (("Tokens no período", "coins"), ("Conversas", "messages-square")):
            frame, value, note = stat_card(caption, icon)
            note.hide()
            totals.addWidget(frame, 1)
            self.summary.append(value)
        root.addLayout(totals)
        self.range = label("", "caption")
        self.range.setWordWrap(True)
        root.addWidget(self.range)

        listing, listing_layout = card(padding=0, spacing=0)
        header = card_header("Ranking de conversas", "Ordenado pelo total de tokens nas datas escolhidas", "messages-square")
        header.setContentsMargins(20, 18, 20, 6)
        listing_layout.addWidget(header)
        rows = QWidget()
        self.rows = QVBoxLayout(rows)
        self.rows.setContentsMargins(20, 0, 20, 8)
        self.rows.setSpacing(0)
        listing_layout.addWidget(rows)
        self.empty = EmptyState("inbox", "Nenhuma conversa no período",
                                "Ajuste o período ou a fonte. As conversas aparecem quando há registros locais de uso.")
        listing_layout.addWidget(self.empty)
        navigation = QHBoxLayout()
        navigation.setContentsMargins(20, 4, 20, 16)
        self.back = Button("Anterior", "chevron-left", size="sm")
        self.forward = Button("Próxima", "chevron-right", size="sm")
        self.forward.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.counter = label("", "muted")
        navigation.addWidget(self.counter)
        navigation.addStretch()
        navigation.addWidget(self.back)
        navigation.addWidget(self.forward)
        self.navigation = QWidget()
        self.navigation.setLayout(navigation)
        listing_layout.addWidget(self.navigation)
        root.addWidget(listing)

        self.period.currentIndexChanged.connect(self.update_filter)
        self.provider.currentIndexChanged.connect(self.update_filter)
        self.start.dateChanged.connect(self.update_filter)
        self.end.dateChanged.connect(self.update_filter)
        self.back.clicked.connect(lambda: self.change_page(-1))
        self.forward.clicked.connect(lambda: self.change_page(1))
        self.update_filter()

    def set_data(self, data):
        self.days, self.titles = index_conversations(data)
        self.update_filter(reset_page=False)

    def update_filter(self, *_, reset_page=True):
        preset = self.period.currentIndex()
        self.custom.setVisible(preset == CUSTOM)
        start, end = date_range(preset, self.start, self.end, min(self.days, default=None))
        provider = self.provider.currentData()
        self.ranking = rank_conversations(self.days, self.titles, start, end, provider)
        if reset_page:
            self.page = 0
        total = sum(item.total for item in self.ranking)
        self.summary[0].setText(short(total))
        self.summary[0].setToolTip(f"{number(total)} tokens")
        self.summary[1].setText(number(len(self.ranking)))
        if start > end:
            self.range.setText("A data inicial deve ser anterior ou igual à data final.")
        else:
            self.range.setText(f"{describe_range(start, end)} · Consumo registrado neste dispositivo")
        self.render()

    def change_page(self, offset):
        self.page += offset
        self.render()

    def render(self):
        while self.rows.count():
            old = self.rows.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        size = len(self.ranking)
        self.page = max(0, min(self.page, (size - 1) // PAGE_SIZE))
        first = self.page * PAGE_SIZE
        end = min(size, first + PAGE_SIZE)
        self.counter.setText(f"{first + 1}–{end} de {size}" if size else "")
        self.back.setEnabled(first > 0)
        self.forward.setEnabled(end < size)
        self.navigation.setVisible(size > PAGE_SIZE)
        self.empty.setVisible(not size)
        maximum = self.ranking[0].total if size else 1
        for position, (rank, item) in enumerate(enumerate(self.ranking[first:end], start=first + 1)):
            if position:
                self.rows.addWidget(separator())
            row = QWidget()
            layout = QGridLayout(row)
            layout.setContentsMargins(0, 12, 0, 12)
            layout.setHorizontalSpacing(12)
            layout.setVerticalSpacing(4)
            layout.setColumnStretch(2, 1)
            badge = label(f"{rank:02d}", "rank")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setMinimumWidth(32)
            layout.addWidget(badge, 0, 0, 2, 1, Qt.AlignmentFlag.AlignVCenter)
            layout.addWidget(Chip(self.marks[item.provider], self.colors[item.provider], 32), 0, 1, 2, 1,
                             Qt.AlignmentFlag.AlignVCenter)
            title = item.title or f"Conversa · {item.identifier[-8:]}"
            title_label = label(title, "field")
            title_label.setWordWrap(True)
            layout.addWidget(title_label, 0, 2)
            amount = label(number(item.total), "statSmall")
            amount.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            amount.setToolTip(f"{number(item.total)} tokens")
            layout.addWidget(amount, 0, 3)
            project = f" · Projeto: {item.project}" if item.project else ""
            caption = label(
                f"{ORIGINS[item.provider]}{project} · {item.latest.astimezone():%d/%m às %H:%M}"
                f" · {short(item.incoming)} entrada · {short(item.outgoing)} saída",
                "caption",
            )
            caption.setWordWrap(True)
            layout.addWidget(caption, 1, 2, 1, 2)
            bar = meter(self.colors[item.provider], 4, f"Consumo comparado à conversa com mais tokens: {title}")
            bar.setValue(round(item.total * 100 / maximum))
            layout.addWidget(bar, 2, 2, 1, 2)
            self.rows.addWidget(row)
