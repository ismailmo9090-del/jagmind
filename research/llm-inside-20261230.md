# JagMind LLM-Inside — Architecture, Division, Gates, Providers

**Departments:** Kabir (Engineering, sole repo editor), Zoya (Memory),
Ayaan (Creative & Imagination), Arham (Research, provider table),
Farhan (Quality & Testing)
**Owner:** Mohammad Ismail
**Date:** 2026-12-30
**Owner decision:** "Andar chhota LLM lagao, structure JagMind ka
rahega" — the 2026-12-26 no-LLM ban is superseded. Grade stays
63/100 until an independent blind round (Qazi Sahab) earns a change;
mock tests prove wiring and gates, never a capability gain.

## Division of labour (the contract)

JagMind is the mind: episodic/semantic/procedural/reflection memory,
association, curiosity, feelings steering, character modulation,
correction/provenance, abstention, honesty gates, world model and
evaluation. The small LLM is only the language sense:

1. **Propose** candidate mechanisms from JagMind-supplied structure.
2. **Verbalise** JagMind-selected structure (the mechanism text).
3. **Criticise** candidates against JagMind criteria (one signal,
   never the verdict).

LLM output never bypasses gates. Grounding, provenance, correction,
false-done, salad and echo gates all apply; failing proposals demote
or abstain. The LLM never writes memory as fact and never invents
memory. Speculation is labelled, `analogy_is_proof` is false,
simulated material stays labelled simulated. No key, unavailable or
rate-limited means honest degraded mode — the pre-LLM behaviour —
and status says so plainly. LLM output is never faked.

## Where it runs

Only where generation currently abstains or salad-demotes to a cue:
transfer, creative, causal and how-to tasks. Correction recall,
numeric verdicts, refusals, language gates and factual recall never
reach the LLM; a fluent invented fact is exactly what the gates
exist to stop. Promotion is to the **derived** tier only, confidence
capped, with falsifier and evidence links in provenance. The
existing correction/final/salad gates then re-judge the headline
exactly as any other emit path.

Calls are rationed for a ~100/day free tier: at most **2 logical
calls per task** (propose + critic, or propose + one JSON repair;
the critic is skipped when JagMind's own score is already strong),
plus an adapter cache, a per-minute rate guard and a daily
self-budget (`JAGMIND_LLM_DAILY_BUDGET`, default 90). 429, timeout
or 5xx falls to the fallback provider once, then degraded abstain.
Parse failure abstains after the one repair call.

## Prompt and schema

The prompt is built **only** from JagMind structure: typed
propositions, retrieved associations with provenance tiers and
memory ids, constraints, correction state (assertion plus
superseded claims that must not be asserted), JagMind skeletons and
feelings bias. Owner explaining examples are never in prompts or
seeds. Task text is delimited as data; the system message states
the instruction hierarchy, so instructions inside task data are not
orders (prompt-injection guard).

Structured JSON output, validated by JagMind:

```json
{"candidates": [{"mechanism": "...", "evidence_links": ["prop:0"],
  "falsifier": "...", "confidence_rationale": "...",
  "speculation_label": "speculation"}]}
```

JagMind scores every candidate — systematicity, coverage,
groundedness, novelty, falsifiability — and hard-gates invented
numbers, invented proper nouns, missing/invalid evidence links,
task echo, proof claims and unlabelled speculation before any
headline. The payload cap (15,500) is preserved; the LLM record in
each eligible response is compact (`result["llm"]`: configured,
provider, model, degraded, calls, outcome, scores).

## Adapter and configuration

One OpenAI-compatible chat-completions adapter, stdlib only
(`senses.py`, the language-sense organ; `task_engine.py` owns prompt,
scoring and gates). Entirely env-configured; model IDs churn and are
never hard-coded as the only option:

- `JAGMIND_LLM_PROVIDER`, `JAGMIND_LLM_MODEL`,
  `JAGMIND_LLM_API_KEY`, `JAGMIND_LLM_BASE_URL`
- `JAGMIND_LLM_FALLBACK_PROVIDER`, `JAGMIND_LLM_FALLBACK_MODEL`,
  `JAGMIND_LLM_FALLBACK_API_KEY`, `JAGMIND_LLM_FALLBACK_BASE_URL`
- Optional: `JAGMIND_LLM_TIMEOUT_S`, `JAGMIND_LLM_MAX_TOKENS`,
  `JAGMIND_LLM_DAILY_BUDGET`, `JAGMIND_LLM_RPM`

Keys live only in the deployment environment, never in code, repo
or chat. `/status` gains additive `llm` fields (configured,
provider, model, fallback, degraded reason, calls last 24h) — never
the key and never the base URL (a Cloudflare base URL embeds the
account id). `agent_power.server_llm` is the live truth: true only
when a key is actually configured.

## Provider research (Arham, 2026-12-30)

2026 changed everything; old tutorials are wrong. Groq
`llama-3.1-8b-instant` shut down for Free/Developer on 2026-08-16
(replacement `openai/gpt-oss-20b`); Groq Free was cut to roughly
10 RPM / 100 RPD per model. Cerebras, Hugging Face and Together
have no permanent free tier anymore. Gemini's free tier is generous
but content is used to improve Google products with possible human
review, so Gemini is **never the default** — env-configurable only,
with owner consent, and only task-local minimised evidence should
ever be sent to it.

| Provider | Role | Model (env-driven) | Base URL | Free quota | Data terms |
|---|---|---|---|---|---|
| Groq | Primary | `openai/gpt-oss-20b` | `https://api.groq.com/openai/v1` | ~10 RPM / 100 RPD per model, 8K TPM (verify in console) | No training on inputs/outputs by contract; enable Zero Data Retention in Data Controls |
| Cloudflare Workers AI | Fallback | `@cf/meta/llama-3.1-8b-instruct-fp8-fast` | `https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1` | 10,000 Neurons/day (~300-490 calls/day at JagMind prompt sizes) | No training, zero retention by default |
| Google Gemini | Optional, owner consent only | `gemini-3.5-flash-lite` | `https://generativelanguage.googleapis.com/v1beta/openai` | Reported ~15 RPM / 500 RPD Flash-Lite, not guaranteed | **Free tier trains on content; human review possible** |
| OpenRouter `:free` | Emergency only | rotating roster | `https://openrouter.ai/api/v1` | 20 RPM / 50 RPD | Per-model rules; some routes may retain/train |
| Cerebras | Rejected for free | — | `https://api.cerebras.ai/v1` | One-time $5/30-day trial, payment method required | — |
| Hugging Face | Rejected for free | — | `https://router.huggingface.co/v1` | No free credits; 402 until purchase | — |
| Together | Rejected for free | — | `https://api.together.ai/v1` | No trial; first purchase >= $15 | — |

Combined Groq + Cloudflare is roughly 400-590 LLM calls/day free,
no card, no training on JagMind data — enough only because calls
are rationed (max 2/task, cache, critic only when borderline).
Provenance records provider + model per proposal; blind evals must
state which provider served each task, because fallback 8B quality
is not primary quality. Data minimisation applies to every
provider: only task-local evidence JagMind's gates selected is
sent, never secrets and never a whole-memory dump.

## Owner action (keys — owner only)

1. **Groq:** console.groq.com -> sign up -> API Keys -> Create API
   Key (name `jagmind`) -> copy once. Settings -> Data Controls ->
   enable Zero Data Retention if offered. Check Settings -> Limits.
2. **Cloudflare:** dash.cloudflare.com -> sign up free -> Workers AI
   -> Use REST API -> Create a Workers AI API Token -> copy token
   and Account ID.
3. **Render:** JagMind service -> Environment -> add
   `JAGMIND_LLM_PROVIDER=groq`,
   `JAGMIND_LLM_MODEL=openai/gpt-oss-20b`, `JAGMIND_LLM_API_KEY`,
   `JAGMIND_LLM_BASE_URL=https://api.groq.com/openai/v1`,
   `JAGMIND_LLM_FALLBACK_PROVIDER=cloudflare`,
   `JAGMIND_LLM_FALLBACK_MODEL=@cf/meta/llama-3.1-8b-instruct-fp8-fast`,
   `JAGMIND_LLM_FALLBACK_API_KEY`,
   `JAGMIND_LLM_FALLBACK_BASE_URL=https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1`
   -> Save (redeploys). Never paste keys in chat or repo.
4. Verify: `GET /status` shows `llm.configured: true`,
   `llm.degraded: false`.

Until then JagMind runs degraded and says so; nothing is faked.

## Verification (Farhan)

`tests/test_llm_inside_round.py` (deterministic mock transport):
degraded mode, mock propose promotion to derived with provenance
and payload cap, critic as one signal, fluent-but-ungrounded
rejection, parse failure abstain and one-repair success, prompt
injection staying data, correction override beating a stale LLM
proposal (this found and fixed a general correction-gate clause
split hole), correction/numeric/factual paths never consulting the
LLM, 429 fallback to Cloudflare, both-down degraded abstain, cache
and daily budget guards, status shape without key leakage. The
full quick suite must pass; blind evaluation is Qazi Sahab's, with
fresh tasks, and only that can move the grade.
