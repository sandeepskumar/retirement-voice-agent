# Retirement Voice Agent

A phone-based retirement planning assistant. A caller talks to a voice agent, which
collects their financial details conversationally and returns a Monte Carlo retirement
projection spoken back in plain English.

Originally prototyped in **n8n + Retell AI**, then rewritten as a tested Python service.
Both versions are in this repo — see [`docs/MIGRATION.md`](docs/MIGRATION.md) for what
changed and why.

```
Caller ──▶ Retell AI ──▶ POST /webhook/calculate-retirement
           (STT · GPT-4o · ElevenLabs TTS)         │
                                                   ├─▶ Validate inputs (Pydantic)
                                                   ├─▶ FRED market data (cached, async)
                                                   ├─▶ Monte Carlo, 10k paths (numpy)
                                                   └─▶ Claude summary → speech scrubber
                                                                │
Caller ◀── spoken summary ◀──────────────────────────────────────┘
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # add your ANTHROPIC_API_KEY and FRED_API_KEY
uvicorn app.main:app --reload
```

Then point the Retell custom function's API Endpoint at your public URL
(`ngrok http 8000` works for local testing).

```bash
pytest              # 24 tests
ruff check .
```

## The model

Each simulation path draws annual market returns and inflation from normal distributions
fitted to FRED data (`SP500` and `CPIAUCSL`, annual percent change, 1980–present).
For each of the caller's remaining working years the portfolio compounds, contributions
are added (10% of salary plus a 4% employer match), and mortgage and education outflows
are subtracted. The result is compared against an inflation-adjusted target of 25×
annual expenses — the 4% safe withdrawal rule.

Reported: 10th / 50th / 90th percentile balances, the gap to target, and the share of
simulated histories that finished solvent.

**This is an educational projection, not financial advice.** Normal-distribution returns
ignore fat tails and sequence-of-returns risk, contribution rates are assumed rather than
asked, and taxes and Social Security are not modelled.

## Repo layout

| Path | What's in it |
|---|---|
| `app/simulation.py` | Monte Carlo engine (seedable, vectorised) |
| `app/market_data.py` | FRED client with daily cache and offline fallback |
| `app/summarizer.py` | Claude summary + TTS output scrubbing |
| `app/models.py` | Pydantic request/response contracts |
| `app/main.py` | FastAPI webhook |
| `retell/` | Agent system prompt, voice settings, custom function config |
| `n8n/` | The original workflow export (secrets redacted) |
| `docs/MIGRATION.md` | What the rewrite fixed |

## Design notes for a voice context

Voice changes the engineering constraints in ways a chat app doesn't:

- **No spinners.** Silence on a phone call reads as a dropped connection, so every
  external dependency has a fallback: FRED failures fall back to long-run historical
  constants, Anthropic failures fall back to a templated summary.
- **Fail fast, not long.** The prototype allowed a 120-second tool timeout. No caller
  waits two minutes. The budget here is 8 seconds end to end.
- **Errors must be speakable.** A validation failure returns a sentence the agent can
  say ("I did not quite catch all of those numbers…"), not a stack trace.
- **TTS hates punctuation.** Markdown, currency symbols, and quotes are stripped before
  anything reaches the voice engine.

## Roadmap

- [ ] Eval harness: simulated callers (mumbler, rambler, adversarial) scored on
      extraction accuracy and task completion
- [ ] Input guardrails: prompt-injection and off-topic detection
- [ ] Output guardrails: classifier enforcing the no-specific-advice rule
- [ ] Multi-agent split: intake, projection, and Q&A agents behind one voice
- [ ] Structured tracing (Langfuse) with per-turn latency breakdown
