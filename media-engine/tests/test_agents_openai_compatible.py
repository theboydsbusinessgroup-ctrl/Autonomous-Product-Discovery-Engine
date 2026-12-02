import sys
from pathlib import Path

import pytest

pytest.importorskip("pydantic")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agents import MediaAgents, TopicChoice  # noqa: E402


def _reply(content):
    return {"choices": [{"message": {"content": content}}]}


def test_openai_compatible_parses_fenced_json_and_retries(monkeypatch):
    for var in ("LLM_PROVIDER", "LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    agents = MediaAgents()
    assert agents.provider == "openai_compatible" and agents.model == "qwen2.5:7b"
    assert agents.base_url == "http://localhost:11434/v1"
    replies = [_reply("not json"), _reply('```json\n{"selected_title": "A", "reason": "r"}\n```')]
    calls = []

    def fake_post(url, headers, payload):
        calls.append(payload)
        assert url == "http://localhost:11434/v1/chat/completions"
        assert "Authorization" not in headers
        return replies.pop(0)

    monkeypatch.setattr(agents, "_http_post", fake_post)
    result = agents._parse("pick", TopicChoice, effort="low")
    assert result == TopicChoice(selected_title="A", reason="r")
    assert len(calls) == 2
    assert calls[0]["response_format"] == {"type": "json_object"}
