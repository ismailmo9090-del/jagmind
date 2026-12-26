# Small LLM layer for JagMind — placement experiment (2026-12-26)

> **Owner decision (Mohammad Ismail, 2026-12-26 10:24 IST): no LLM
> will be installed inside JagMind.** The work a small LLM would
> have done — verbalize evidence, propose candidates, criticise —
> will be taken from the calling agent instead, which is itself an
> LLM. The API documentation/protocol now states the
> agent-as-language-sense contract: when an agent takes the mind's
> help, it must lend that power (verbalize-first with wall/object/
> mechanism preservation and no ungrounded nouns, propose only
> naming memory/mechanism, separate critic pass, honest report
> with fact_ids/method/outcome, translate in/out, low_confidence
> never rescued). Implemented in `GET /agent/protocol`, README,
> `language_sense_task` and the additive `agent_power` response
> field; the dormant server-LLM loop was removed so no key can
> enable it. No Groq account/key signup. The experiment below is
> kept as the evidence base for the contract's gate rules.

Owner question (Mohammad Ismail, 2026-12-26 09:35 IST): would giving the
mind a small LLM — a little power — make it perform better? Doctrine
unchanged: the mind stays its own, nothing template-based, an LLM is a
language sense/body, never the mind itself, no LLM in the thinking loop,
English-only mind, honest low_confidence, book vs lived honesty,
OWNER_KEY memory routes locked, API additive only. No key or paid service
was added or configured in this experiment; that remains an owner decision.

## Answer in one paragraph

A small LLM can plausibly fix JagMind's weakest surface — headline
wording/mechanism readability (strict rubric task 6/15) — but only in one
placement: **verbalize-only, behind a mind-side gate, one call, only on
tasks the mind already answered `done`, with fallback to the mind's own
headline**. It cannot fix coverage: on fresh unseen tasks the mind
abstained on 5/10 answerable tasks, and no placement may rescue an
abstention without breaking honesty. The existing dormant
`run_llm_loop` must **not** be enabled as-is with any model: it lets the
LLM understand, generate 15 ideas and criticise, then publishes the
critic's free text as `new_idea` bypassing every mind gate — that inverts
the doctrine. Improvement is **not yet measured with a real model**; the
mock A/B below proves plumbing and gating only. A real A/B needs one free
API key (owner decision, below) or a local 1–3B model off Render.

## Baseline (live, 2026-12-26 ~09:40 IST, build 3ae015e)

Six fresh tasks against https://jagmind.onrender.com/agent/task:
tailor losing repeat customers → low_confidence 0.35 (answerable,
over-abstain); school bus half-empty return → done 0.4, headline garbled,
no usable mechanism; bakery bread waste → low_confidence 0.35
(answerable, over-abstain); library books disappearing → done 0.4,
rotating-books headline ignoring the stated problem; clinic no-shows →
done 0.5, garbled headline scaling the already-failed reminder link;
spoon/gravity nonsense → low_confidence 0.075 (correct). **Usable
mechanism headlines: 0/3 done. Answerable over-abstention: 2/5.**
Latency 2.4–6.2s. This is the gap a language layer could address:
evidence and associates are often present; the composed headline is not
readable mechanism language.

## Mock placement A/B (eval/llm_placement_ab.py)

12 fresh tasks, fresh memory, one mind run per task feeding all arms.
Mock = deterministic fake recombining/cleaning the evidence packet only,
with predeclared injected faults (prior-word hallucination, dropped
constraint check, critic bias/noise). No local tiny model was available
offline (ollama/llama.cpp/HF cache/transformers/torch/onnxruntime all
absent), no keys, no downloads. 9/9 harness unit tests pass.

| arm | rubric/3 answered | abstain=0 | leak/headline | ungrounded | frame max | chars | calls/task |
|---|---|---|---|---|---|---|---|
| baseline (no LLM) | 3.0 | 1.5 | 1.2 | 0.000 | 0.2 (n=5) | 392 | 0 |
| (a) verbalize-only | 2.8 | 1.4 | 1.0 | 0.015 | 0.2 | 291 | 1 on done |
| (b) propose, mind gates/ranks | 3.0 | 1.5 | 0.8 | 0.022 | 0.2 | 246 | 1 on done |
| (c) critic-only | 3.0 | 1.5 | 0.8 | 0.000 | 0.2 | 315 | 1 on done |
| (e) current run_llm_loop simulated | 3.0 | 1.5 | 0.8 | 0.056 | 0.2 | 253 | 3 |

Findings that matter more than the table:

1. The automated rubric saturates — 3/3 even for fluent nonsense and
   critic-picked junk. Equal rubric is not equal quality; a real A/B
   needs blind human rating. Mock numbers must not be quoted as model
   quality.
2. Coverage binds: mind abstained 5/10 answerable fresh tasks;
   nonsense+Hinglish correctly abstained 2/2 in every arm with 0 calls.
3. Gates catch blatant faults, leak plausible ones: propose gate
   rejected a generic-prior candidate 5/5, but a grounded candidate
   with a prior tail passed 1/5; ranking kept it off the headline in
   (b), while the ungated critic in (e) headlined it — concrete proof
   the current placement is unsafe.
4. Gate v2 requirements found: verbalize gate must require
   constraint-wall preservation (a dropped "without fines" once);
   propose gate must ban ungrounded nouns outright, not dilute by
   grounded share; object/mechanism preservation; English-only;
   fallback to the mind headline on any failure.
5. Critic-only is weakest: candidate pool 1–3 including junk,
   mind-score saturates, critic overrode onto junk twice.
6. Frame share at n=5 cannot judge the ≤0.02 bar, and the metric
   missed a semantic frame (2/5 baseline headlines were the same
   mechanism with nouns swapped). Frame measurement needs 100+ tasks.

Recommendation: **(a) verbalize-only + gate v2** first — mind authors,
LLM is language sense, worst case equals baseline. **(b)
propose-behind-gate** second, experiment only, because novel mechanisms
are what verbalize cannot create and exactly what a real model must
prove. Not (c), not the current loop. Note: the calling agent already
is a strong-model verbalizer; a small server model must beat it on
cost/latency/privacy, not just wording.

## Audit of the existing dormant interface

`task_engine.py` llm_config/llm_complete/run_llm_loop (env
JAGMIND_LLM_API_KEY/BASE_URL/MODEL, cap JAGMIND_LLM_MAX_CALLS, default
6). No server key configured, so it never runs. If enabled as-is:
LLM does understand+ideas+critic; critic free text becomes `new_idea`
verbatim bypassing overlap/leakage/echo/specificity/provenance/language
gates (only forbidden-means check); critic never sees
evidence/root/constraints; an LLM LOW_CONFIDENCE substring can veto
grounded mind candidates; no schema/temperature/seed; documented retry
unimplemented; silent None on error; 60s×3 serial timeouts vs mind
0.0–0.9s locally. Keep: hard-low tasks never reach the loop, DATA
fencing of evidence, call cap, honest agent-language-sense fallback.
Before any enablement: replace with verbalize-only + gate v2, structured
output citing evidence ids, temperature 0, 1 call/task default, hard
timeout, fallback.

## Non-LLM fixes in the same push

The 15-minute loop's r0905 merges (main ecac634) already landed
instruction/meta words never anchoring, co-occurrence never minting
stated relations, an honesty gate on composed ideas, plain-language
feelings, and grounded chains speaking. A parallel branch
(llmexp/c-metaword) independently fixed meta-word focus
(concrete→clinic), corroboration honesty, a relevant-slate gate and
tautological used-for headlines with test_mind ALL OK and bench200
coherence ~0.72 / groundedness ~0.936 / junk 0 / frame 0.0198; it
conflicts with r0905 in store.py/task_engine.py/test_mind.py and was
**not** merged blindly — its stricter relevant-slate gate and
tautology rule remain candidates for a careful follow-up merge after
live re-audit of ecac634. Strict rubric stays ~60–66/100 until live
probes re-grade it; no grade change is claimed here.

## Real-model A/B design (predeclared)

- Arms: baseline vs (a) verbalize+gate v2 vs (b) propose+gate v2.
  Identical frozen prompts/schema across arms; structured JSON citing
  evidence ids; temperature 0 + seed where supported.
- ≥40 sealed unseen tasks (100+ for frame share), fresh-memory and
  lived-memory conditions, nonsense/Hinglish controls (must abstain,
  0 calls), constraint-wall tasks.
- Blind human rating of headline mechanism usability (mechanism +
  object + constraint respect), plus automated leakage, ungrounded-noun
  share, frame share, abstention correctness, latency, calls/task,
  cost/task.
- Win bar predeclared: usable-headline rate up ≥20 points vs baseline
  with no increase in ungrounded share or false-done; kill rule: any
  arm that headlines ungrounded nouns or rescues abstentions is dropped.
- Hinglish stays translate-and-retry by the calling agent; no back-door
  translation inside the mind.

## Options research (summary; full sourced draft appended)

Local small model on Render free is infeasible (0.1 CPU / 512MB; even a
0.5B Q4 model peaks ~594MB RSS before FastAPI). Model classes: ~1B
IFEval 54–59 — verbalize short grounded evidence only, with schema +
validator + retry; 3–4B IFEval 77–87 — first usable propose/critique
tier, still needs citation checks. Hosted free routes are mostly >3B,
so a free A/B measures the language-layer design at an upper bound, not
true ≤3B fidelity; identical prompts/schema keep results transferable.

- First A/B: Groq `openai/gpt-oss-20b` free — OpenAI-compatible (fits
  existing env), no card expected, no-training terms, JSON mode,
  ~100 req/day, 10 RPM; ~33–100 tasks/day at 1–3 calls. Paid ≈
  ₹0.11/task at 3 calls.
- Volume fallback: Gemini Flash-Lite free ~500 req/day, India
  supported, but free-tier content may improve Google products / human
  review — non-sensitive evidence only.
- OpenRouter :free 20 RPM / 50 RPD, roster rotates, upstream privacy
  varies. Cerebras/Together need payment method / prepaid — not free
  A/B routes.
- Paid cost everywhere is trivial (₹0.03–₹0.14/call at 1.5k in / 400
  out); the real decision is privacy + limits + account/card.
- Latency: Groq ~0.6–1.5s/call estimated; Gemini/OpenRouter free
  ~1–4s variable; Render cold wake ~1 min after sleep regardless.

## Exact owner decision needed before live enablement

1. Approve creating a Groq account + API key (free, no card expected)
   and setting Render env JAGMIND_LLM_API_KEY / BASE_URL / MODEL.
   Account creation is the owner's action; nothing was signed up.
2. Accept evidence text leaving Render to Groq (US) under no-training
   terms; enable Zero Data Retention at setup.
3. Confirm evidence sent to any free API contains no private or
   user-sensitive data (else Gemini free is excluded; Groq-ZDR only).
4. Accept the free ceiling (~100 calls/day) with no-LLM fallback; no
   paid upgrade/top-up without a separate decision.
5. Only if the A/B wins: paid-route + payment-method decision vs
   staying free-capped.

Until then: verbalize-only gate v2 can be built and mock-tested behind
the existing env interface with the key unset (dormant), and non-LLM
rubric work continues. 99% human-mind-like thinking is not claimed;
strict rubric ~60–66/100, human-like thinking ~40%, headline mechanism
quality and coverage remain the binding constraints.

---

# Appendix: sourced options research draft

# JagMind small-LLM options — research draft (2026-12-26)

Scope: language-sense layer only (verbalize/propose/critique from structured evidence; mind stays its own, no template). Existing OpenAI-compatible env `JAGMIND_LLM_API_KEY/BASE_URL/MODEL`, call cap per task. No signup/key created. Facts checked 2026-12-26; provider-official where noted, otherwise marked unverified/tracker-reported. USD/INR ≈ 92.9 (26 Dec 2026) [1].

## Bottom line
1. **Local on Render free: infeasible.** 0.1 CPU / 512MB RAM, sleeps after 15 min idle, ~1 min wake [2]. Even Qwen2.5-0.5B Q4_K_M peaks ~594MB RSS in llama-bench (2 vCPU) [3], and llama.cpp alone measured 437–489MiB with a 0.5B model [4] — before FastAPI + JagMind state. At 0.1 CPU, decode would be single-digit tok/s (extrapolation, unverified): a 400-token reply alone plausibly 1–2+ min, plus 1.5k-token prefill. OOM + timeout risk; do not build this route on free tier. A paid Render tier with ≥2GB RAM/≥1 CPU would be needed for even 0.5–1B, and 3B needs ~2–3.5GB [3][5] — not cost-justified vs API paise-per-task below.
2. **First real A/B (free): Groq `openai/gpt-oss-20b`** — OpenAI-compatible (fits existing env), no card, no training on prompts, fastest, structured-output/JSON mode support. Limit is the catch: 100 req/day.
3. **Volume fallback (free): Gemini Flash-Lite** — ~500 req/day, India explicitly supported, but free-tier content may be used to improve Google products / human review. Only for non-sensitive evidence.
4. Paid cost is trivial at JagMind scale: roughly **₹0.03–₹0.14 per call** (1.5k in / 400 out), i.e. **₹0.10–₹0.40 per task at 3 calls**, on every cheap route below. The real decision is privacy + rate limits + account/card, not token price.

## 1) Small model classes (0.5B–3B): quality limits
Instruction-following (IFEval, tracker/benchmark-reported): ~1B class 54–59 (Gemma3-1B 54.2, Qwen2.5-1.5B 55.8, Llama3.2-1B 59.4); ~3–4B class 77–87 (Llama3.2-3B 77.4, Phi-4-mini 3.8B 79.2, Gemma3-4B 80.1, Qwen3-4B 87.0) [6][7]. Q4_K_M sizes: Qwen3-0.6B ~0.4–0.5GB, 1.7B ~1.1–1.2GB, 4B ~2.5GB; Llama3.2-1B ~0.6–0.77GB, 3B ~1.7GB; Gemma3-1B ~0.6GB, 4B ~2.3GB [6][7][8].

Practical read for JagMind's three jobs:
- **0.5–1B:** can verbalize short, tightly-grounded evidence into a sentence/JSON with a strict schema + validator + retry. Weak at propose/critique: drops constraints, invents details not in evidence, format drift on multi-field JSON. Treat output as untrusted draft; mind must verify every claim against evidence IDs.
- **1.5–1.7B:** noticeably better constraint-keeping; still unreliable for nested JSON or multi-step critique without constrained decoding.
- **3–4B (Llama3.2-3B, Gemma3-4B, Phi-4-mini, Qwen3-4B):** first tier where propose/critique is usable — but still needs schema-constrained output or parse-retry, evidence-citation checks, and a hard call cap. Phi-4-mini reported strongest structured output in class; Qwen3 strongest instruction following [6][7].
- Note: hosted "free" models below are mostly **larger** than 3B (gpt-oss-20b = 20B total / 3.6B active MoE [9]; Gemini Flash-Lite size undisclosed; OpenRouter free roster is large models [10]). A free-route A/B therefore tests the *language layer design* at an upper bound — if it only works there, a true ≤3B self-hosted version may still fail. Keep prompts/schema identical so results transfer.

## 2) Hosting routes

### (i) Local on Render free — NO
See bottom line. Also ephemeral filesystem (model file re-download each spin-up) and 750 instance-hours/month/workspace [2]. Cold start = Render wake ~1 min + model load.

### (ii) Free-tier APIs
- **Groq:** Free plan, no payment method (tracker-reported [11]); official rate-limit page: gpt-oss-20b/120b and qwen3.8-27b at **10 RPM, 100 RPD, 8K TPM, 200K TPD** [12]. At ~1.9k tokens/call, 8K TPM ≈ **4 calls/min** effective, and 100 RPD ≈ 33–100 tasks/day. Llama models left free/developer tiers Aug 2026 [11]. Privacy: no training on inputs/outputs without explicit permission; inference not retained by default, abuse/reliability logs ≤30 days, self-serve Zero Data Retention toggle [13] (secondary source summarizing Groq terms — verify in console at signup). Speed ~1,000 tok/s claimed for gpt-oss-20b [9]; JSON mode + structured outputs (strict:false best-effort for this model) [14]. India availability / Indian-card acceptance: **unverified** (no region block found; free tier needs no card).
- **Gemini (Google AI Studio):** India is on the official supported-regions list [15]. Google no longer publishes free RPM/RPD tables; measured/reported Dec 2026: Flash-Lite (3.5/3.1) **~15 RPM, 500 RPD, 250K TPM**; Flash ~5 RPM, 20 RPD; per-project (not per-key), resets midnight Pacific [16][17] — treat as unverified until seen in own AI Studio project. No card for free tier. **Privacy catch:** free/unpaid content used to improve Google products, human reviewers may read it; paid tier not used for training [18]. OpenAI-compatible endpoint exists in Gemini API generally — exact base-URL/model-string fit with JagMind env **unverified**, check at integration.
- **OpenRouter free (`:free`):** official: **20 RPM, 50 RPD**, rising to 1,000 RPD after $10 lifetime credit purchase; failed attempts count; OpenAI-compatible, one key [10]. Roster rotates (models disappear — pinning risk) and is mostly large models, not ≤3B. Privacy: OpenRouter itself doesn't store/train by default, but upstream provider policy governs; some free endpoints may retain/train — must check per-model data-policy flag / ZDR settings [19]. India availability unverified.
- **Cerebras:** **no permanent free tier** — one-time $5 credit for 30 days after adding a payment method; gpt-oss-120b trial 5 RPM / 1M tokens/day; ~3,000 tok/s claimed [20]. Card requirement makes it a paid-route decision, not a free A/B.
- **Together:** **no free trial**; prepaid, first purchase ≥$15 (≈₹1,394), then ≥$5 [21]. Paid-only option.

### (iii) Cheap paid — cost per task (1.5k in / 400 out per call; ₹ at 92.9/$)
| Route / model | $/1M in/out | $/call | ₹/call | ₹/task (3 calls) | $/1,000 calls |
|---|---|---|---|---|---|
| Groq gpt-oss-20b [9] | 0.17 / 0.36 | 0.00040 | 0.037 | 0.11 | 0.40 |
| Together Qwen3.5-9B [21] | 0.17 / 0.25 | 0.00036 | 0.033 | 0.10 | 0.35 |
| Together gpt-oss-120b [21] | 0.15 / 0.60 | 0.00047 | 0.043 | 0.13 | 0.47 |
| Cerebras gpt-oss-120b [20] | 0.35 / 0.75 | 0.00083 | 0.077 | 0.23 | 0.82 |
| Gemini 3.1 Flash-Lite [18] | 0.25 / 1.50 | 0.00098 | 0.091 | 0.27 | 0.97 |
| Gemini 3.5 Flash-Lite [18] | 0.30 / 2.50 | 0.00145 | 0.135 | 0.40 | 1.45 |

Caveats: Gemini output price includes thinking tokens — cap thinking or cost rises [18]. Groq cached input cheaper ($0.09/1M [9]) if system prompt repeats. Minimum top-ups ($10 OpenRouter / $15 Together / card Cerebras) dominate actual spend at low volume, not per-token price. Indian card/UPI acceptance and GST/invoice handling: **unverified** for all.

## 3) Latency expectations (400-token output)
- Groq gpt-oss-20b: ~1,000 tok/s claimed [9] → ~0.4s decode; realistic end-to-end ~0.6–1.5s/call (estimate, unverified; Render cold wake adds ~1 min on first call after sleep [2]).
- Cerebras: ~3,000 tok/s claimed [20] → decode ~0.15s; end-to-end likely <1s (estimate).
- Gemini Flash-Lite / OpenRouter free: typically ~1–4s/call, free tiers queue/variable (estimate, unverified — measure in A/B).
- Local Render free: minutes/call + OOM risk (above). Local on 2 vCPU for reference: 0.5B ~46 tok/s, 1B ~34, 1.5B ~29 decode [3] → 400 tokens ≈ 9–14s even before Render's 0.1 CPU throttle.

## Options table
| Model | Route | Cost/task (1–3 calls) | Latency/call | Limits | Main risk |
|---|---|---|---|---|---|
| Qwen3-0.6B / Llama3.2-1B | Local Render free | ₹0 | minutes, may OOM | 512MB/0.1CPU, sleeps | Infeasible RAM/CPU |
| gpt-oss-20b (3.6B active) | Groq free | ₹0 | ~0.6–1.5s est. | 10RPM/100RPD/8K TPM | Daily cap; limits already cut once Dec 2026 [11] |
| Gemini 3.5/3.1 Flash-Lite | Gemini free | ₹0 | ~1–4s est. | ~15RPM/500RPD (unverified) | Free data used for training/human review |
| Rotating large `:free` | OpenRouter free | ₹0 | variable | 20RPM/50RPD | Roster churn; per-provider privacy |
| gpt-oss-120b | Cerebras $5 trial | ₹0 within credit | <1s est. | 5RPM, 30-day expiry | Card required; not permanent |
| gpt-oss-20b | Groq paid | ₹0.04–0.11 | ~0.6–1.5s est. | Developer limits higher | Card/billing decision |
| Qwen3.5-9B | Together paid | ₹0.03–0.10 | unverified | Prepaid | $15 first top-up |
| Gemini Flash-Lite | Gemini paid | ₹0.09–0.40 | ~1–4s est. | Tier-1 high | Thinking-token cost; billing setup |

## Recommendation — first real A/B
**Groq free, `openai/gpt-oss-20b`, 1 call/task to start** (verbalize+propose in one structured JSON), hard cap ≤3, schema-validated, evidence-ID citation check by the mind, fallback to current no-LLM path on 429/timeout/invalid JSON. Why: fits existing OpenAI-compatible env with zero code-shape change, no card, no-training privacy posture, JSON mode, fastest — and 100 RPD is enough for a controlled A/B (e.g. 40-task eval ×2 arms ≈ fits in a day at 1 call/task; spread over 2 days at 3 calls). Run Gemini Flash-Lite free as second arm **only if** evidence sent is non-sensitive and volume >100/day is needed. Do not spend on Cerebras/Together/OpenRouter credits until A/B shows the language layer measurably helps.

## Exact owner decision needed (Mohammad Ismail)
1. Approve creating a **Groq account + API key** (free, no card expected) and putting it in Render env (`JAGMIND_LLM_API_KEY/BASE_URL/MODEL`) — key creation is his account action; nobody signs up without this.
2. Accept that task evidence text will leave Render to Groq (US) under its no-training terms, and enable **Zero Data Retention** in Groq console at setup.
3. Confirm evidence sent to any free API contains no private/user-sensitive data (if it might, Gemini free is excluded; Groq-with-ZDR only).
4. Accept free-tier ceiling (~100 calls/day, ~4/min effective) for the A/B, with automatic fallback to no-LLM behaviour — no paid upgrade/top-up without a separate decision.
5. Later, only if A/B wins: decide paid route + payment method (Groq paid ≈₹0.11/task at 3 calls) vs staying free-capped.

## Sources
[1] https://finnhub.io/?q=%22USD%2FINR%22 (1 USD = 92.8485 INR, 2026-12-26)
[2] https://socketjournal.com/render-free-tier-deploy/ ; https://fastero.com/blog/render-free-tier
[3] https://ebungo.orem.in/essay-local-inference-bench-2026-09-17.html
[4] https://selfhostmap.com/apps/llama-cpp/
[5] https://vpsforlife.com/news/run-llm-on-vps-without-gpu
[6] https://www.ertas.ai/blog/best-models-on-device-mobile-ai-2026
[7] https://github.com/nqh-public/tinyarms/blob/HEAD/docs/model-research/qwen3-4b-instruct.md
[8] https://www.blorple.app/use-cases/run-local-llm-on-android
[9] https://console.groq.com/docs/model/openai/gpt-oss-20b (official; $0.17/$0.36 per 1M, ~1000 tps, 3.6B active)
[10] https://openrouter.ai/collections/free-models (official)
[11] https://aiforgeguide.com/groq-api-free-tier/ ; https://blog.laozhang.ai/en/posts/groq-api-free-tier
[12] https://console.groq.com/docs/rate-limits (official)
[13] https://privacywatch.wyrdwerk.com/p/groq ; https://www.pryv.ai/ai-tools/groq
[14] https://console.groq.com/docs/structured-outputs ; https://console.groq.com/docs/tool-use/overview
[15] https://aionx.co/gemini-advanced-reviews/gemini-api-supported-countries/ (summarizing Google list incl. India)
[16] https://imisofts.com/blog/gemini-api-free-tier-limits/
[17] https://aiplug.work/en/blog/gemini-free-tier-limits
[18] https://lumichats.com/blog/gemini-api-pricing-free-tier-december-2026 ; https://aiagentduo.com/hosting/google-ai/
[19] https://trymorse.ai/blog/is-openrouter-private ; https://vdf.ai/blog/is-openrouter-safe/
[20] https://luciqa.com/blog/is-cerebras-api-still-free/ ; https://www.morphllm.com/cerebras-pricing
[21] https://devmixa.com/software/together-ai/ ; https://fruitpunch.ai/review/together-ai
