import sys
from pathlib import Path

import pytest

pytest.importorskip("pydantic")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agents import MediaAgents, TopicChoice  # noqa: E402


def _reply(content):
    return {"choices": [{"message": {"content": content}}]}


def test_openrouter_parses_fenced_json_and_retries(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    agents = MediaAgents()
    assert agents.provider == "openrouter" and agents.model == "openrouter/free"
    replies = [_reply("not json"), _reply('```json\n{"selected_title": "A", "reason": "r"}\n```')]
    calls = []

    def fake_post(url, headers, payload):
        calls.append(payload)
        return replies.pop(0)

    monkeypatch.setattr(agents, "_http_post", fake_post)
    result = agents._parse("pick", TopicChoice, effort="low")
    assert result == TopicChoice(selected_title="A", reason="r")
    assert len(calls) == 2
    assert calls[0]["response_format"] == {"type": "json_object"}
