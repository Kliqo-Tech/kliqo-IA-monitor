"""Historical token usage derived from local provider records."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from math import ceil

from PySide6.QtCore import QDate, QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox, QDateEdit, QFrame, QGridLayout, QHBoxLayout, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from . import theme
from .charts import Plot
from .formatting import number, short
from .ui import card, card_header, label, meter, stat_card
from .usage import PROVIDERS


# Rótulo e quantidade de dias; None marca "Todo o histórico" e "Personalizado".
PERIOD_OPTIONS = (
    ("Hoje", 1), ("Últimos 7 dias", 7), ("Últimos 30 dias", 30), ("Últimos 90 dias", 90),
    ("Últimos 365 dias", 365), ("Todo o histórico", None), ("Personalizado", None),
)
PERIODS = tuple(name for name, _ in PERIOD_OPTIONS)
ALL_HISTORY = PERIODS.index("Todo o histórico")
CUSTOM = PERIODS.index("Personalizado")
DEFAULT_PERIOD = PERIODS.index("Últimos 30 dias")


def describe_range(start, end):
    """Texto do intervalo: "Hoje · 03/12/2026", "02/12/2026" ou "01/12/2026 a 03/12/2026"."""
    if start == end:
        return f"Hoje · {end:%d/%m/%Y}" if end == date.today() else f"{end:%d/%m/%Y}"
    return f"{start:%d/%m/%Y} a {end:%d/%m/%Y}"


def date_range(preset, start_picker, end_picker, earliest=None):
    """Intervalo de datas locais (inclusivo) do período escolhido; "Hoje" é só a data atual."""
    today = date.today()
    if preset == CUSTOM:
        return start_picker.date().toPython(), end_picker.date().toPython()
    if preset == ALL_HISTORY:
        return min(earliest, today) if earliest else today, today
    return today - timedelta(days=PERIOD_OPTIONS[preset][1] - 1), today


DAY = timedelta(days=1)
UNKNOWN_MODEL = "Modelo não registrado"
OTHER = "Demais modelos"


def filter_bar(controls):
    """Cartão de filtros: rótulo acima de cada seletor, em colunas iguais."""
    frame, _ = card(padding=0)
    grid = QGridLayout()
    frame.layout().addLayout(grid)
    grid.setContentsMargins(16, 14, 16, 14)
    grid.setHorizontalSpacing(12)
    grid.setVerticalSpacing(6)
    for column, (title, picker) in enumerate(controls):
        # Permite que os seletores encolham em janelas estreitas em vez de criar rolagem lateral.
        picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        picker.setMinimumContentsLength(6)
        grid.addWidget(label(title, "field"), 0, column)
        grid.addWidget(picker, 1, column)
        grid.setColumnStretch(column, 1)
        picker.setAccessibleName(title)
    return frame, grid


def date_pickers(start_offset=-29):
    """Par de campos De/Até para o período personalizado."""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 6, 0, 0)
    row.setSpacing(8)
    start, end = QDateEdit(QDate.currentDate().addDays(start_offset)), QDateEdit(QDate.currentDate())
    for caption, picker in (("De", start), ("Até", end)):
        picker.setMaximumDate(QDate.currentDate())
        picker.setCalendarPopup(True)
        picker.setDisplayFormat("dd/MM/yyyy")
        picker.setAccessibleName(f"Data inicial" if caption == "De" else "Data final")
        row.addWidget(label(caption, "muted"))
        row.addWidget(picker)
    row.addStretch()
    return box, start, end


def token_index(data):
    counts = defaultdict(Counter)
    directions = defaultdict(lambda: [0, 0])
    for provider, (events, _, _, _) in data.items():
        for item in events:
            day = item.time.astimezone().date()
            counts[day][provider, item.model or UNKNOWN_MODEL] += item.total
            split = directions[day, provider]
            split[0] += item.incoming
            split[1] += item.outgoing
    return counts, directions


def series_for(first, last, totals):
    span = (last - first).days + 1
    if span <= 45:
        step, format_label, period = 1, "%d/%m", "dia"
    elif span <= 240:
        step, format_label, period = 7, "%d/%m", "7 dias"
    else:
        step, format_label, period = max(30, ceil(span / 52)), "%d/%m/%y", "intervalo"
    count = ceil(span / step)
    buckets = [
        (first + timedelta(days=step * i), Counter()) for i in range(count)
    ]
    for day, totals_by_group in totals.items():
        buckets[(day - first).days // step][1].update(totals_by_group)
    points = [
        (
            day.strftime(format_label),
            day.strftime("%d/%m/%Y") if step == 1 else
            f"{day:%d/%m/%Y} a {min(last, day + timedelta(days=step - 1)):%d/%m/%Y}",
            values,
        )
        for day, values in buckets
    ]
    return points, period


class Calendar(Plot):
    def __init__(self):
        super().__init__()
        self.first = self.last = date.today()
        self.daily = {}
        self.setFixedHeight(142)
        self.setAccessibleName("Calendário de uso diário de tokens")

    def set_data(self, first, last, daily):
        self.first, self.last, self.daily = first, last, daily
        columns = ((last - first).days + first.weekday()) // 7 + 1
        self.setMinimumWidth(columns * 13 + 32)
        self.update()

    def paintEvent(self, event):
        self.regions = []
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.chart_font(painter)
        painter.setPen(self.foreground)
        for row, caption in ((0, "Seg"), (2, "Qua"), (4, "Sex"), (6, "Dom")):
            painter.drawText(0, 35 + row * 15, caption)
        span = (self.last - self.first).days + 1
        columns = (span - 1 + self.first.weekday()) // 7 + 1
        step = min(19, max(13, (self.width() - 32) // columns))
        maximum = max(self.daily.values(), default=0)
        last_label_x = -100
        for index in range(span):
            day = self.first + timedelta(days=index)
            row = day.weekday()
            x = 32 + (index + self.first.weekday()) // 7 * step
            if (index == 0 or day.day == 1) and x - last_label_x >= 52:
                painter.setPen(self.foreground)
                painter.drawText(x, 15, day.strftime("%m/%y"))
                last_label_x = x
            value = self.daily.get(day, 0)
            color = QColor(self.accent if value else self.grid)
            if value:
                color.setAlpha(75 + round(180 * (value / maximum) ** 0.45))
            rect = QRectF(x, 24 + row * 15, min(step - 3, 12), 12)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(rect, 3, 3)
            self.regions.append((rect, f"{day:%d/%m/%Y} · {number(value)} tokens"))


class Trends(Plot):
    def __init__(self):
        super().__init__()
        self.points = []
        self.colors = {}
        self.setMinimumHeight(240)
        self.setAccessibleName("Gráfico de evolução de tokens")

    def set_data(self, points, colors):
        self.points, self.colors = points, colors
        self.update()

    def paintEvent(self, event):
        self.regions = []
        if not self.points:
            return
        painter = QPainter(self)
        self.chart_font(painter)
        left, top = 60, 14
        bottom = self.height() - 29
        height = bottom - top
        width = max(self.width() - left - 15, 1)
        largest = max((sum(values.values()) for _, _, values in self.points), default=0)
        scale = max(largest, 1)
        for i in range(5):
            y = bottom - round(height * i / 4)
            painter.setPen(self.grid)
            painter.drawLine(left, y, left + width, y)
            painter.setPen(self.foreground)
            painter.drawText(QRectF(0, y - 8, left - 8, 16), Qt.AlignmentFlag.AlignRight, short(largest * i / 4))
        gap = width / len(self.points)
        label_step = max(1, ceil(78 / gap))
        for i, (caption, period, values) in enumerate(self.points):
            x = left + i * gap
            y = bottom
            for group, count in values.items():
                if count:
                    part = height * count / scale
                    painter.fillRect(QRectF(x + gap * 0.11, y - part, gap * 0.78, part), QColor(self.colors[group]))
                    y -= part
            description = [f"{period} · {number(sum(values.values()))} tokens"]
            description.extend(f"{name}: {number(count)}" for name, count in values.most_common() if count)
            self.regions.append((QRectF(x, top, gap, height), "\n".join(description)))
            if i % label_step == 0:
                painter.setPen(self.foreground)
                painter.drawText(round(x), bottom + 20, caption)


class Insights(QWidget):
    def __init__(self, colors):
        super().__init__()
        self.provider_colors = dict(zip(PROVIDERS, colors))
        self.daily = {}
        self.directions = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        self.period = QComboBox()
        self.period.addItems(PERIODS)
        self.period.setCurrentIndex(DEFAULT_PERIOD)
        self.provider = QComboBox()
        self.provider.addItems(("Todas as ferramentas", *PROVIDERS))
        self.group = QComboBox()
        self.group.addItems(("Por ferramenta", "Por modelo"))
        toolbar, controls = filter_bar((("Período", self.period), ("Fonte", self.provider), ("Agrupamento", self.group)))
        self.custom_dates, self.start, self.end = date_pickers()
        controls.addWidget(self.custom_dates, 2, 0, 1, 3)
        root.addWidget(toolbar)

        self.tiles = QGridLayout()
        self.tiles.setSpacing(12)
        self.metrics = []
        self.metric_frames = []
        for title, icon in (("Total de tokens", "sigma"), ("Entrada", "arrow-down-to-line"),
                            ("Saída", "arrow-up-from-line"), ("Dias ativos", "calendar-days")):
            frame, value, note = stat_card(title, icon)
            note.hide()
            self.metrics.append(value)
            self.metric_frames.append(frame)
        root.addLayout(self.tiles)
        self.range = label("", "caption")
        self.range.setWordWrap(True)
        root.addWidget(self.range)

        activity, activity_layout = card()
        header = card_header("Atividade", "Tokens por dia no período escolhido", "activity")
        self.view = QComboBox()
        self.view.addItems(("Calendário de atividade", "Evolução de tokens"))
        self.view.setAccessibleName("Visualização da atividade")
        header.row.addWidget(self.view)
        activity_layout.addWidget(header)
        plots = QStackedWidget()
        self.calendar = Calendar()
        calendar_scroll = QScrollArea()
        calendar_scroll.setFrameShape(QFrame.Shape.NoFrame)
        calendar_scroll.setWidgetResizable(True)
        calendar_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        calendar_scroll.setFixedHeight(157)
        calendar_scroll.setWidget(self.calendar)
        plots.addWidget(calendar_scroll)
        self.trends = Trends()
        plots.addWidget(self.trends)
        self.plots = plots
        activity_layout.addWidget(plots)
        root.addWidget(activity)

        breakdown, breakdown_layout = card()
        self.breakdown_header = card_header("Por ferramenta", "Participação de cada fonte no total do período", "cpu")
        breakdown_layout.addWidget(self.breakdown_header)
        self.breakdown = QGridLayout()
        self.breakdown.setHorizontalSpacing(14)
        self.breakdown.setVerticalSpacing(12)
        self.breakdown.setColumnStretch(1, 1)
        breakdown_layout.addLayout(self.breakdown)
        root.addWidget(breakdown)
        root.addStretch()
        self.place_tiles()

        for control in (self.period, self.provider, self.group, self.view):
            control.currentIndexChanged.connect(self.render)
        self.start.dateChanged.connect(self.render)
        self.end.dateChanged.connect(self.render)
        theme.bus().changed.connect(self.render)
        self.render()

    def set_data(self, data):
        self.daily, self.directions = token_index(data)
        self.render()

    def place_tiles(self):
        columns = 2 if self.width() < 640 else 4
        for index, frame in enumerate(self.metric_frames):
            self.tiles.removeWidget(frame)
            self.tiles.addWidget(frame, index // columns, index % columns)
        for column in range(4):
            self.tiles.setColumnStretch(column, 1 if column < columns else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place_tiles()

    def render(self, *_):
        choice = self.period.currentIndex()
        self.custom_dates.setVisible(choice == CUSTOM)
        start, end = date_range(choice, self.start, self.end, min(self.daily, default=None))
        source = self.provider.currentText() if self.provider.currentIndex() else None
        by_model = self.group.currentIndex() == 1
        self.plots.setCurrentIndex(self.view.currentIndex())
        self.plots.setFixedHeight(157 if self.view.currentIndex() == 0 else 270)

        grouping = {}
        ranks = Counter()
        incoming = outgoing = 0
        for day, values in self.daily.items():
            if start <= day <= end:
                amounts = Counter()
                for (provider, model), amount in values.items():
                    if not source or source == provider:
                        amounts[model if by_model else provider] += amount
                if amounts:
                    grouping[day] = amounts
                    ranks.update(amounts)
        for (day, provider), split in self.directions.items():
            if start <= day <= end and (not source or source == provider):
                incoming += split[0]
                outgoing += split[1]

        total = incoming + outgoing
        for widget, value in zip(self.metrics, (total, incoming, outgoing, len(grouping))):
            widget.setText(short(value))
            widget.setToolTip(number(value))
        if start > end:
            self.range.setText("A data inicial deve ser anterior ou igual à data final.")
        else:
            context = f"{describe_range(start, end)} · Registros locais"
            if grouping:
                peak, counts = max(grouping.items(), key=lambda entry: sum(entry[1].values()))
                context += f" · Pico em {peak:%d/%m}: {short(sum(counts.values()))} tokens"
            else:
                context += " · Sem uso registrado para este filtro"
            self.range.setText(context)
        safe_start = min(start, end)
        self.calendar.set_data(safe_start, end, {day: sum(values.values()) for day, values in grouping.items()})
        keys = [name for name, _ in ranks.most_common(6)]
        if by_model and len(ranks) > len(keys):
            keys.append(OTHER)
            ranks[OTHER] = sum(value for name, value in ranks.items() if name not in keys)
            for day, amounts in grouping.items():
                folded = Counter({key: amounts[key] for key in keys if key != OTHER and key in amounts})
                folded[OTHER] = sum(value for key, value in amounts.items() if key not in keys)
                grouping[day] = folded
        colors = (
            {name: theme.MODEL_COLORS[i % len(theme.MODEL_COLORS)] if name != OTHER else theme.OTHER_COLOR
             for i, name in enumerate(keys)}
            if by_model else self.provider_colors
        )
        points, period = series_for(safe_start, end, grouping)
        self.trends.set_data(points, colors)
        self.trends.setAccessibleDescription(f"Totais por {period}. Passe sobre as barras para ler os valores.")
        self.breakdown_header.heading.setText("Por modelo" if by_model else "Por ferramenta")
        while self.breakdown.count():
            old = self.breakdown.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for row, name in enumerate(keys):
            share = ranks[name] / max(total, 1)
            caption = label(name, "field")
            caption.setWordWrap(True)
            self.breakdown.addWidget(caption, row, 0)
            progress = meter(colors[name], 6, f"{name}, participação no consumo")
            progress.setValue(round(share * 100))
            self.breakdown.addWidget(progress, row, 1)
            amount = label(f"{short(ranks[name])}  ·  {share:.1%}".replace(".", ","), "value")
            amount.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            amount.setToolTip(f"{number(ranks[name])} tokens")
            self.breakdown.addWidget(amount, row, 2)
