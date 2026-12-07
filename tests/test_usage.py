from datetime import datetime, timedelta, timezone

from kliqo import usage


def assistant(message_id, request_id, stamp, **tokens):
    return {
        "type": "assistant", "timestamp": stamp, "requestId": request_id,
        "message": {"id": message_id, "model": "claude-test", "usage": tokens},
    }


def test_claude_counts_cache_tokens_and_skips_duplicates(write_jsonl):
    path = write_jsonl("session-a.jsonl", [
        {"type": "custom-title", "customTitle": "  Revisar   relatório "},
        assistant("m1", "r1", "2026-12-01T10:00:00Z", input_tokens=10, cache_read_input_tokens=5,
                  cache_creation_input_tokens=2, output_tokens=7),
        assistant("m1", "r1", "2026-12-01T10:00:00Z", input_tokens=10, output_tokens=7),  # duplicata
        assistant("m2", "r2", "2026-12-01T11:00:00Z", output_tokens=3),  # entrada ausente
        "isto não é JSON",
    ])
    events = list(usage.claude(path, set(), {}))
    assert [(item.incoming, item.outgoing) for item in events] == [(17, 7), (0, 3)]
    assert {item.title for item in events} == {"Revisar relatório"}
    assert all(item.conversation == "session-a" for item in events)


def test_claude_duplicates_across_files_are_counted_once(write_jsonl):
    record = assistant("m1", "r1", "2026-12-01T10:00:00Z", input_tokens=4, output_tokens=1)
    seen = set()
    first = list(usage.claude(write_jsonl("a.jsonl", [record]), seen, {}))
    second = list(usage.claude(write_jsonl("b.jsonl", [record]), seen, {}))
    assert len(first) == 1 and second == []


def test_event_rejects_invalid_or_naive_timestamps_and_empty_usage():
    assert usage.event("ontem", 1, 1) is None
    assert usage.event(None, 1, 1) is None
    assert usage.event("2026-12-01T10:00:00", 1, 1) is None  # sem fuso horário
    assert usage.event("2026-12-01T10:00:00Z", 0, 0) is None
    assert usage.event("2026-12-01T10:00:00Z", 2, 3).total == 5


def test_count_ignores_negative_and_non_integer_values():
    assert usage.count({"a": -1, "b": 2.5, "c": True, "d": 4}, "a") == 0
    assert usage.count({"b": 2.5}, "b") == 0
    assert usage.count({"c": True}, "c") == 0
    assert usage.count({"d": 4}, "d") == 4
    assert usage.count({}, "x") == 0


def token_count(stamp, last, total, limits=None):
    payload = {"type": "token_count", "info": {
        "last_token_usage": {"input_tokens": last[0], "output_tokens": last[1]},
        "total_token_usage": {"input_tokens": total[0], "output_tokens": total[1]},
    }}
    if limits:
        payload["rate_limits"] = limits
    return {"type": "event_msg", "timestamp": stamp, "payload": payload}


def test_codex_skips_repeated_cumulative_totals_and_reads_quota(write_jsonl):
    reset = int((datetime.now(timezone.utc) + timedelta(hours=2)).timestamp())
    quota = {"primary": {"window_minutes": 300, "used_percent": 42.5, "resets_at": reset}}
    path = write_jsonl("rollout-1.jsonl", [
        {"type": "session_meta", "payload": {"id": "conv-1", "projectName": "kliqo"}},
        {"type": "turn_context", "payload": {"model": "gpt-test"}},
        token_count("2026-12-01T10:00:00Z", (10, 2), (10, 2), quota),
        token_count("2026-12-01T10:00:05Z", (10, 2), (10, 2)),  # mesmo total acumulado
        token_count("2026-12-01T10:01:00Z", (5, 1), (15, 3)),
    ])
    limits = {}
    events = list(usage.codex(path, set(), limits))
    assert [(item.incoming, item.outgoing) for item in events] == [(10, 2), (5, 1)]
    assert {item.conversation for item in events} == {"conv-1"}
    assert {item.project for item in events} == {"kliqo"}
    assert {item.model for item in events} == {"gpt-test"}
    assert limits[300][1:] == (42.5, reset)


def test_codex_ignores_out_of_range_quota(write_jsonl):
    quota = {"primary": {"window_minutes": 300, "used_percent": 140, "resets_at": 1}}
    path = write_jsonl("rollout-2.jsonl", [token_count("2026-12-01T10:00:00Z", (1, 1), (1, 1), quota)])
    limits = {}
    list(usage.codex(path, set(), limits))
    assert limits == {}


def test_gemini_reads_messages_and_deduplicates_by_id(tmp_path):
    path = tmp_path / "session-1.json"
    message = {"type": "gemini", "id": "g1", "timestamp": "2026-12-01T10:00:00Z", "model": "gemini-test",
               "tokens": {"input": 8, "output": 4}}
    path.write_text(
        '{"sessionId": "s1", "title": "Plano", "messages": ['
        + ",".join([__import__("json").dumps(message)] * 2)
        + ', {"type": "user", "timestamp": "2026-12-01T10:00:00Z"}]}',
        encoding="utf-8",
    )
    events = list(usage.gemini(path, set(), {}))
    assert len(events) == 1
    assert (events[0].incoming, events[0].outgoing, events[0].title) == (8, 4, "Plano")


def test_collect_reports_missing_sources_without_inventing_data(isolated_homes):
    result = usage.collect()
    assert set(result) == set(usage.PROVIDERS)
    for events, available, errors, _ in result.values():
        assert events == [] and available is False and errors == 0


def test_collect_counts_unreadable_files_as_errors(isolated_homes):
    projects = isolated_homes / "claude" / "projects" / "app"
    projects.mkdir(parents=True)
    (projects / "broken.jsonl").write_bytes(b"\xff\xfe\x00 invalido")
    events, available, errors, _ = usage.collect()["Claude Code"]
    assert available and errors == 1 and events == []


def test_week_starts_on_monday_local_time():
    now, week = usage.periods()
    assert week.weekday() == 0
    assert (week.hour, week.minute, week.second) == (0, 0, 0)
    assert week <= now
    assert now - week < timedelta(days=7)


def test_totals_only_sums_the_requested_window():
    base = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    events = [usage.Usage(base + timedelta(hours=offset), 10, 1) for offset in (-6, -1, 0, 2)]
    assert usage.totals(events, base - timedelta(hours=5), base) == (20, 2)
