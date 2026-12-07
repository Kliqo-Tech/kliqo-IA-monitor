"""Store the quota fields emitted by the Claude Code status line."""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile


WINDOWS = {300: "five_hour", 10080: "seven_day"}


def claude_home():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))


def snapshot_path():
    return claude_home() / "kliqo" / "rate-limits.json"


def parse_limits(payload, observed):
    rates = payload.get("rate_limits") if isinstance(payload, dict) else None
    if not isinstance(rates, dict):
        return {}
    limits = {}
    for minutes, key in WINDOWS.items():
        fields = rates.get(key)
        if not isinstance(fields, dict):
            continue
        percentage = fields.get("used_percentage")
        reset = fields.get("resets_at")
        if (type(percentage) in (int, float) and 0 <= percentage <= 100
                and type(reset) is int and 0 < reset < 4_102_444_800):
            limits[minutes] = observed, percentage, reset
    return limits


def read_limits():
    try:
        snapshot = json.loads(snapshot_path().read_text(encoding="utf-8"))
        return parse_limits(snapshot, snapshot["observed"])
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def capture_status():
    try:
        payload = json.load(sys.stdin)
        observed = datetime.now(timezone.utc).isoformat()
        limits = parse_limits(payload, observed)
        if not limits:
            return 0
        path = snapshot_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        rates = {
            WINDOWS[window]: {"used_percentage": percent, "resets_at": reset}
            for window, (_, percent, reset) in limits.items()
        }
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                json.dump({"observed": observed, "rate_limits": rates}, stream)
                stream.close()
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        print(" · ".join(
            f"{'5h' if window == 300 else '7d'}: {value[1]:g}%"
            for window, value in limits.items()
        ))
    except (OSError, ValueError):
        return 1
    return 0


def desktop_usage_path():
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Claude" / "plan-usage-history.json"
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "Claude" / "plan-usage-history.json"
    return None


def desktop_limits():
    path = desktop_usage_path()
    if path is None:
        return {}
    try:
        history = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(history, dict) or history.get("version") != 2:
        return {}
    samples = history.get("samples")
    if not isinstance(samples, list):
        return {}
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    candidates = [
        sample for sample in samples
        if isinstance(sample, dict) and type(sample.get("t")) is int
        and 0 < sample["t"] <= now_ms
        and isinstance(sample.get("u"), dict)
    ]
    if not candidates:
        return {}
    latest = max(candidates, key=lambda sample: sample["t"])
    observed = datetime.fromtimestamp(latest["t"] / 1000, timezone.utc).isoformat()
    limits = {}
    for minutes, key in ((300, "fh"), (10080, "sd")):
        percent = latest["u"].get(key)
        if type(percent) in (int, float) and 0 <= percent <= 100:
            limits[minutes] = observed, percent, None
    return limits


def claude_limits():
    now = datetime.now(timezone.utc).timestamp()
    readings = desktop_limits()
    for minutes, quota in read_limits().items():
        if quota[2] > now:
            readings[minutes] = quota
    return readings
