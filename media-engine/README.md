# Autonomous Media Engine

An autonomous, multi-platform media production system for personal-income content channels.

## Mission

Discover high-potential topics, generate original long-form videos and short-form derivatives, quality-check them, publish to YouTube/Instagram/TikTok/Facebook, collect performance data, and continuously improve the content strategy with minimal owner involvement.

## Design principles

- Personal-income project, not a business-for-sale.
- Owner involvement is an exception path, not part of the normal workflow.
- Original, useful, non-repetitive content is mandatory.
- Never scrape/re-upload other creators' content.
- Rights/provenance are tracked for every media asset.
- Platform-specific packaging is generated separately from the master asset.
- Long-form is the primary source asset; Shorts/Reels are derived from it when appropriate.
- Analytics feed back into topic selection, hooks, pacing, titles, thumbnails, and publishing cadence.

## Planned pipeline

1. Discover
2. Score
3. Research
4. Outline
5. Script
6. Fact/risk review
7. Generate narration
8. Generate/acquire rights-cleared visuals
9. Assemble master video
10. Generate thumbnail/title/description/captions
11. Quality gate
12. Publish/schedule
13. Collect analytics
14. Learn and iterate

## Runtime

The initial implementation uses Python for orchestration and FFmpeg for media assembly. The LLM reasoning/content layer defaults to Claude: `LLM_PROVIDER` defaults to `anthropic` with `CLAUDE_MODEL` defaulting to `claude-opus-5-5`; set `ANTHROPIC_API_KEY` (the `anthropic` package is in `requirements.txt`). The free opt-in is local Ollama: `LLM_PROVIDER=openai_compatible` (`LLM_BASE_URL=http://localhost:11434/v1`, `LLM_MODEL=qwen2.5:7b`, Apache-2.0 open weights; run `ollama pull qwen2.5:7b` first). `LLM_NUM_CTX` (default `8192`) sets Ollama's context window via `options.num_ctx`; it is sent automatically for localhost/127.0.0.1 and for other hosts only when explicitly set. `LLM_API_KEY` is optional and only sent if set; any OpenAI-compatible endpoint works (e.g. OpenRouter: `LLM_BASE_URL=https://openrouter.ai/api/v1` plus `LLM_API_KEY`). GitHub Actions is the development/maintenance automation layer; production scheduling should eventually run on a persistent worker or scheduled cloud job rather than depending solely on Actions.

## Credentials

Never commit secrets. Use environment variables or a secret manager for the LLM API key (`ANTHROPIC_API_KEY`, or optional `LLM_API_KEY` for the Ollama/OpenAI-compatible path), YouTube/Google OAuth, TikTok, Meta, storage, and any optional media-generation providers.
