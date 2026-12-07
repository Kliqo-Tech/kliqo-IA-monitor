from datetime import date, datetime, timedelta, timezone

from kliqo.conversations import index_conversations, rank_conversations
from kliqo.insights import UNKNOWN_MODEL, series_for, token_index
from kliqo.usage import Usage


def at(day, hour=12):
    return datetime(2026, 12, day, hour, tzinfo=timezone.utc)


DATA = {
    "Claude Code": ([
        Usage(at(1), 100, 10, "claude-x", "c1", "Relatório", "kliqo"),
        Usage(at(2), 50, 5, "claude-x", "c1", "", ""),
        Usage(at(2), 20, 2, "", "c2"),
    ], True, 0, {}),
    "Codex": ([Usage(at(3), 300, 30, "gpt-x", "c1", "Outro", "api")], True, 0, {}),
}


def test_conversations_sum_only_the_selected_dates():
    days, titles = index_conversations(DATA)
    local = lambda value: value.astimezone().date()
    ranking = rank_conversations(days, titles, local(at(2)), local(at(2)))
    claude_c1 = next(item for item in ranking if item.provider == "Claude Code" and item.identifier == "c1")
    assert claude_c1.total == 55  # só o consumo do dia 2
    assert claude_c1.title == "Relatório"  # título vindo dos metadados de outro dia
    assert claude_c1.project == ""


def test_conversations_keep_provider_identity_and_order_by_total():
    days, titles = index_conversations(DATA)
    ranking = rank_conversations(days, titles, date(2026, 11, 1), date(2026, 12, 31))
    assert [(item.provider, item.identifier) for item in ranking] == [
        ("Codex", "c1"), ("Claude Code", "c1"), ("Claude Code", "c2")]
    assert ranking[0].project == "api"
    only_claude = rank_conversations(days, titles, date(2026, 11, 1), date(2026, 12, 31), "Claude Code")
    assert {item.provider for item in only_claude} == {"Claude Code"}


def test_token_index_groups_by_day_provider_and_model():
    counts, directions = token_index(DATA)
    day = at(2).astimezone().date()
    assert counts[day]["Claude Code", "claude-x"] == 55
    assert counts[day]["Claude Code", UNKNOWN_MODEL] == 22
    assert directions[day, "Claude Code"] == [70, 7]


def test_series_uses_daily_then_weekly_buckets():
    first = date(2026, 1, 1)
    points, period = series_for(first, first + timedelta(days=9), {})
    assert period == "dia" and len(points) == 10
    points, period = series_for(first, first + timedelta(days=99), {})
    assert period == "7 dias" and len(points) == 15


def test_today_period_covers_only_the_current_local_date():
    from kliqo.insights import PERIODS, date_range, describe_range

    today = date.today()
    start, end = date_range(PERIODS.index("Hoje"), None, None)
    assert start == end == today
    assert describe_range(start, end) == f"Hoje · {today:%d/%m/%Y}"
    start, end = date_range(PERIODS.index("Últimos 7 dias"), None, None)
    assert (end - start).days == 6
