from __future__ import annotations

import json
import os
import re

from pydantic import BaseModel

from models import Script, TopicCandidate

# Server-side refusal fallback: if the primary model declines, the API re-runs
# the same request on a fallback model it picks by refusal category.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class TopicChoice(BaseModel):
    selected_title: str
    reason: str


class MediaAgents:
    """AI decision layer. Platform I/O is deliberately separated from reasoning."""

    def __init__(self) -> None:
        # Default is the free OpenRouter path; Anthropic is opt-in (paid).
        self.provider = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()
        if self.provider == "anthropic":
            import anthropic  # lazy: optional dependency

            # Reads ANTHROPIC_API_KEY (or an `ant auth login` profile) from the environment.
            self.client = anthropic.Anthropic()
            self.model = os.getenv("LLM_MODEL") or os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
        elif self.provider == "openrouter":
            self.client = None
            self.model = os.getenv("LLM_MODEL", "openrouter/free")
        else:
            raise ValueError(f"Unknown LLM_PROVIDER: {self.provider!r} (use 'openrouter' or 'anthropic')")

    def _parse(self, prompt: str, output_format: type[BaseModel], effort: str) -> BaseModel:
        if self.provider == "anthropic":
            return self._parse_anthropic(prompt, output_format, effort)
        return self._parse_openrouter(prompt, output_format)

    def _http_post(self, url: str, headers: dict, payload: dict) -> dict:
        import requests

        resp = requests.post(url, headers=headers, json=payload, timeout=120)
        resp.raise_for_status()
        return resp.json()

    def _parse_openrouter(self, prompt: str, output_format: type[BaseModel]) -> BaseModel:
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set (free key: https://openrouter.ai/keys)")
        schema = json.dumps(output_format.model_json_schema())
        full_prompt = (
            f"{prompt}\n\nRespond with ONLY a JSON object (no prose, no markdown) "
            f"that matches this JSON schema:\n{schema}"
        )
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": full_prompt}],
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        last_error: Exception | None = None
        for _ in range(2):  # one retry on validation failure
            data = self._http_post(OPENROUTER_URL, headers, payload)
            try:
                text = data["choices"][0]["message"]["content"]
                text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
                return output_format.model_validate_json(text)
            except (KeyError, IndexError, TypeError, ValueError) as exc:  # ValidationError is a ValueError
                last_error = exc
        raise RuntimeError(f"OpenRouter returned no valid output: {last_error}")

    def _parse_anthropic(self, prompt: str, output_format: type[BaseModel], effort: str) -> BaseModel:
        response = self.client.beta.messages.parse(
            model=self.model,
            max_tokens=16000,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": effort},
            output_format=output_format,
            messages=[{"role": "user", "content": prompt}],
        )
        if response.stop_reason == "refusal":
            category = response.stop_details.category if response.stop_details else None
            raise RuntimeError(f"Claude declined the request (category: {category})")
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            raise RuntimeError(f"Claude returned no usable output (stop_reason: {response.stop_reason})")
        return response.parsed_output

    def choose_topic(self, candidates: list[TopicCandidate]) -> TopicCandidate:
        prompt = {
            "task": "Select the strongest content opportunity. Return its title exactly as given.",
            "rules": [
                "Favor audience value and originality.",
                "Avoid repetitive or mass-produced concepts.",
                "Reject unsupported claims and high rights/copyright risk.",
                "Prefer topics that can produce a strong long-form episode and multiple short derivatives.",
            ],
            "candidates": [c.model_dump() for c in candidates],
        }
        try:
            choice = self._parse(json.dumps(prompt), TopicChoice, effort="medium")
            selected = choice.selected_title.strip().lower()
            for candidate in candidates:
                if candidate.title.strip().lower() == selected:
                    return candidate
            for candidate in candidates:
                if candidate.title.lower() in selected:
                    return candidate
        except RuntimeError:
            pass
        return max(candidates, key=lambda c: c.demand_score + c.originality_score + c.monetization_score)

    def write_script(self, topic: TopicCandidate) -> Script:
        prompt = f"""
Create an original, source-grounded video script for this topic:
{topic.title}

Angle: {topic.angle}
Audience: {topic.audience}

Requirements:
- Strong first 10 seconds.
- Clear narrative progression.
- Useful or entertaining substance throughout.
- No fabricated facts, quotes, statistics, or citations.
- Include source URLs/titles used for factual claims.
- Avoid generic filler and repetitive phrasing.
- The final script must stand on its own and not depend on copied clips.
"""
        return self._parse(prompt, Script, effort="high")
