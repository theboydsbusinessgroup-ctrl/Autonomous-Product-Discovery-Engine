import sys
from pathlib import Path

import pytest

pytest.importorskip("pydantic")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agents import MediaAgents, TopicChoice  # noqa: E402


def test_default_provider_is_anthropic(monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    for var in ("LLM_PROVIDER", "CLAUDE_MODEL", "LLM_MODEL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    created = []
    monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: created.append(1) or object())
    agents = MediaAgents()
    assert agents.provider == "anthropic" and agents.model == "claude-opus-5-5"
    assert created == [1]
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:7b")
    monkeypatch.setenv("CLAUDE_MODEL", "claude-x")
    assert MediaAgents().model == "claude-x"


def _reply(content):
    return {"choices": [{"message": {"content": content}}]}


def test_openai_compatible_parses_fenced_json_and_retries(monkeypatch):
    for var in ("LLM_PROVIDER", "LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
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


def _agents(monkeypatch, **env):
    for var in ("LLM_PROVIDER", "LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "LLM_NUM_CTX"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return MediaAgents()


def test_http_post_wraps_request_and_json_errors(monkeypatch):
    requests = pytest.importorskip("requests")
    agents = _agents(monkeypatch)

    def boom(*a, **k):
        raise requests.ConnectionError("refused")

    monkeypatch.setattr(requests, "post", boom)
    with pytest.raises(RuntimeError):
        agents._http_post("http://x", {}, {})

    class BadJson:
        def raise_for_status(self):
            pass

        def json(self):
            raise ValueError("bad json")

    monkeypatch.setattr(requests, "post", lambda *a, **k: BadJson())
    with pytest.raises(RuntimeError):
        agents._http_post("http://x", {}, {})


def _capture(agents, monkeypatch):
    calls = []

    def fake_post(url, headers, payload):
        calls.append(payload)
        return _reply('{"selected_title": "A", "reason": "r"}')

    monkeypatch.setattr(agents, "_http_post", fake_post)
    agents._parse("pick", TopicChoice, effort="low")
    return calls[0]


def test_num_ctx_sent_for_localhost_default(monkeypatch):
    payload = _capture(_agents(monkeypatch), monkeypatch)
    assert payload["options"] == {"num_ctx": 8192}


def test_num_ctx_not_sent_for_remote_unless_set(monkeypatch):
    remote = {"LLM_BASE_URL": "https://openrouter.ai/api/v1"}
    assert "options" not in _capture(_agents(monkeypatch, **remote), monkeypatch)
    payload = _capture(_agents(monkeypatch, LLM_NUM_CTX="4096", **remote), monkeypatch)
    assert payload["options"] == {"num_ctx": 4096}
