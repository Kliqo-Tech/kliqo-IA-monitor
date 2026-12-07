import json
import os
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit

from .claude_status import claude_home, claude_limits


PROVIDERS = ("Claude Code", "Codex", "Gemini CLI")


@dataclass(frozen=True)
class Usage:
    time: datetime
    incoming: int
    outgoing: int
    model: str = ""
    conversation: str = ""
    title: str = ""
    project: str = ""

    @property
    def total(self):
        return self.incoming + self.outgoing


def count(data, field):
    value = data.get(field)
    return value if type(value) is int and value >= 0 else 0


def event(stamp, incoming, outgoing, model="", conversation="", project=""):
    try:
        time = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    if time.tzinfo is None or incoming + outgoing == 0:
        return None
    return Usage(time, incoming, outgoing, model.strip() if isinstance(model, str) else "", conversation, project=project)


def json_lines(path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                yield record


def session_title(value):
    return " ".join(value.split())[:240] if isinstance(value, str) else ""


@lru_cache(maxsize=2048)
def project_for_directory(cwd):
    if not cwd:
        return ""
    if PureWindowsPath(cwd).drive and os.name != "nt":
        return session_title(PureWindowsPath(cwd).name)
    directory = Path(cwd)
    if not directory.is_absolute() or directory == Path.home():
        return ""
    for candidate in (directory, *directory.parents):
        if candidate == Path.home():
            break
        try:
            if (candidate / ".git").exists():
                return session_title(candidate.name)
        except OSError:
            break
    if directory.name.casefold() in {"documents", "desktop", "downloads", "projetos", "projects", "tmp"}:
        return ""
    return session_title(directory.name)


def recorded_project(metadata):
    explicit = session_title(metadata.get("projectName") or metadata.get("project_name"))
    if explicit:
        return explicit
    git = metadata.get("git")
    remote = git.get("repository_url") if isinstance(git, dict) else None
    if isinstance(remote, str) and remote:
        try:
            if "://" in remote:
                location = urlsplit(remote).path
            else:
                location = remote.split(":", 1)[-1]
            name = session_title(Path(location).name.removesuffix(".git"))
            if name:
                return name
        except ValueError:
            pass
    cwd = metadata.get("cwd") or metadata.get("projectRoot")
    return project_for_directory(cwd) if isinstance(cwd, str) else ""


def claude(path, seen, limits):
    items = []
    custom_title = automatic_title = project = ""
    conversation = path.stem
    for record in json_lines(path):
        record_type = record.get("type")
        if not project:
            project = recorded_project(record)
        if record_type == "custom-title":
            custom_title = session_title(record.get("customTitle"))
        elif record_type == "ai-title":
            automatic_title = session_title(record.get("aiTitle"))
        if record_type != "assistant":
            continue
        message = record.get("message") or {}
        data = message.get("usage") or {}
        identifier = (message.get("id"), record.get("requestId"))
        item = event(
            record.get("timestamp"),
            sum(count(data, field) for field in (
                "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"
            )),
            count(data, "output_tokens"),
            message.get("model"),
            conversation,
        )
        if item and (not identifier[0] or identifier not in seen):
            if identifier[0]:
                seen.add(identifier)
            items.append(item)
    title = custom_title or automatic_title
    for item in items:
        yield replace(item, title=title, project=project) if title or project else item


def codex(path, seen, limits):
    previous = None
    model = project = ""
    conversation = path.stem
    for record in json_lines(path):
        if record.get("type") == "session_meta":
            metadata = record.get("payload") or {}
            identifier = metadata.get("id")
            project = recorded_project(metadata) or project
            if isinstance(identifier, str) and identifier:
                conversation = identifier
            continue
        if record.get("type") == "turn_context":
            context = record.get("payload") or {}
            model = context.get("model", "")
            if not project:
                project = recorded_project(context)
            continue
        if record.get("type") != "event_msg":
            continue
        payload = record.get("payload") or {}
        info = payload.get("info") or {}
        if payload.get("type") != "token_count":
            continue
        rate_limits = payload.get("rate_limits") or {}
        if rate_limits.get("limit_id") in {None, "codex"}:
            observed = record.get("timestamp", "")
            for slot in ("primary", "secondary"):
                quota = rate_limits.get(slot) or {}
                minutes = quota.get("window_minutes")
                percentage = quota.get("used_percent")
                reset = quota.get("resets_at")
                if (minutes in (300, 10080) and type(percentage) in (float, int)
                        and 0 <= percentage <= 100 and type(reset) is int and 0 < reset < 4_102_444_800
                        and isinstance(observed, str) and observed > limits.get(minutes, ("",))[0]):
                    limits[minutes] = observed, percentage, reset
        if not info:
            continue
        totals = info.get("total_token_usage") or {}
        cumulative = tuple(count(totals, field) for field in ("input_tokens", "output_tokens"))
        if totals and cumulative == previous:
            continue
        previous = cumulative if totals else None
        data = info.get("last_token_usage") or {}
        item = event(record.get("timestamp"), count(data, "input_tokens"), count(data, "output_tokens"), model, conversation, project)
        key = (path.name, record.get("timestamp"), cumulative)
        if item and key not in seen:
            seen.add(key)
            yield item


def gemini(path, seen, limits):
    data = json.loads(path.read_text(encoding="utf-8"))
    identifier = data.get("sessionId")
    conversation = identifier if isinstance(identifier, str) and identifier else path.stem
    title = session_title(data.get("title") or data.get("name") or data.get("summary"))
    project = recorded_project(data)
    for message in data.get("messages", []):
        if message.get("type") != "gemini":
            continue
        detail = message.get("tokens") or {}
        item = event(message.get("timestamp"), count(detail, "input"), count(detail, "output"), message.get("model"), conversation, project)
        identifier = message.get("id")
        if item and (not identifier or identifier not in seen):
            if identifier:
                seen.add(identifier)
            yield replace(item, title=title) if title else item


def sources():
    home = Path.home()
    codex_home = Path(os.environ.get("CODEX_HOME", home / ".codex"))
    gemini_home = Path(os.environ.get("GEMINI_CLI_HOME", home))
    return (
        ((claude_home() / "projects", claude_home() / "transcripts"), "*.jsonl", claude),
        ((codex_home / "sessions", codex_home / "archived_sessions"), "rollout-*.jsonl", codex),
        ((gemini_home / ".gemini" / "tmp",), "session-*.json", gemini),
    )


def codex_titles(home):
    titles = {}
    try:
        for entry in json_lines(home / "session_index.jsonl"):
            identifier = entry.get("id")
            title = session_title(entry.get("thread_name"))
            if isinstance(identifier, str) and title:
                titles[identifier] = title
    except OSError:
        pass
    return titles


def collect():
    result = {}
    for name, (roots, pattern, reader) in zip(PROVIDERS, sources()):
        events, seen = [], set()
        available = any(root.is_dir() for root in roots)
        errors = 0
        limits = claude_limits() if name == "Claude Code" else {}
        for root in roots:
            for path in sorted(root.rglob(pattern)):
                try:
                    events.extend(reader(path, seen, limits))
                except (OSError, ValueError, TypeError, AttributeError):
                    errors += 1
        if name == "Codex":
            titles = codex_titles(roots[0].parent)
            if titles:
                events = [
                    replace(item, title=titles[item.conversation]) if item.conversation in titles else item
                    for item in events
                ]
        result[name] = (events, available, errors, limits)
    return result


def periods():
    now = datetime.now(timezone.utc)
    local = now.astimezone()
    week_date = local.date() - timedelta(days=local.weekday())
    week = datetime.combine(week_date, datetime.min.time()).astimezone()
    return now, week


def totals(events, start, end):
    incoming = outgoing = 0
    for item in events:
        if start <= item.time <= end:
            incoming += item.incoming
            outgoing += item.outgoing
    return incoming, outgoing
