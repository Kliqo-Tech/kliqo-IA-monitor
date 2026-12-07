"""Configuração comum: os testes rodam sem tela e sem tocar nos dados reais do usuário."""

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def write_jsonl(tmp_path):
    """Grava registros como JSON Lines, aceitando linhas inválidas em texto puro."""

    def write(name, records):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [record if isinstance(record, str) else json.dumps(record) for record in records]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    return write


@pytest.fixture
def isolated_homes(tmp_path, monkeypatch):
    """Aponta Claude, Codex e Gemini para pastas temporárias vazias."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setenv("GEMINI_CLI_HOME", str(tmp_path / "gemini"))
    return tmp_path
