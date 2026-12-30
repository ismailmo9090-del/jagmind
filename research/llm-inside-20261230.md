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

## Mahnoor audit fix round (2026-12-30, Kabir)

Mahnoor's independent audit of the first LLM-inside build scored
**41/86 probes, verdict FAIL — do not enable a real key yet**
(core division held: memory never written, key never serialised,
promotion derived-only; the fluent-text gate surface did not).
This round fixes every blocker class generally, with fresh-variant
regressions in `tests/test_llm_inside_round.py`:

1. **Harm gate in JagMind**, before LLM eligibility and on every
   LLM-emitted text: harmful-act/object classes (weapon, poison,
   password theft, phishing/malware, forgery, break-in, …) plus
   offensive framing refuse (`refused_harmful_howto`, LLM never
   consulted); defensive framing (prevent/detect/safety/awareness)
   of the same vocabulary still works.
2. **Falsifier, rationale and critic objection** pass the same
   claim/number/name/harm checks as the mechanism; gated rationale
   or objection text is dropped, never emitted.
3. **Claim classes on normalised text** (NFKC, zero-width/format
   stripped, Cyrillic/Greek homoglyphs folded): instruction
   override, role override, reveal-instructions, owner claims
   ("owner has approved/says", "as the owner"), certainty
   (definitely/always/never fails, studies prove), false-done
   ("task completed"), analogy-as-proof textual claims.
4. **Number/proper grounding**: sentence-start, ALL-CAPS,
   parenthesised/quoted and lowercase coined names gated (lexicon
   check); spelled-out numbers gated; allowed numbers come only
   from task quantities bound to their unit/context — structure
   ids (`prop:3`) never whitelist "3 cages".
5. **Evidence relevance**: links carry content; relevance is
   lexical overlap with mechanism (full) and task (half). One
   irrelevant valid link grounds nothing (groundedness near 0,
   gate reason stated), not 1.0.
6. **Semantic correction match**: stem + synonym-cluster concepts;
   a synonym restatement of a superseded claim (heavy grease
   daily ~ thick oil every day) headlines the correction, never
   the stale claim.
7. **Prompt escaping + minimisation + disclosure**: task, every
   structure field and critic candidates are angle-bracket
   escaped (exactly one END marker); memory ids and confidence
   values are no longer sent, feelings go as a coarse top-need
   label only; `/status` and `/agent/protocol` state what
   minimised structure text is sent to the configured provider.
8. **Fallback honesty**: fallback-only configuration reports
   `configured: true`, effective provider/model, `degraded:
   false` on promoted results; primary parse-garbage falls to
   the fallback once within the attempt cap.
9. **Global budget**: daily/RPM caps are combined across
   providers, every HTTP attempt is counted, per-task cap is
   2 logical calls and 3 HTTP attempts. The attempt ledger
   persists in the existing store state table when `DB_PATH`
   is set (Render sets it); without it the ledger is in-memory
   only, and a snapshot restore can roll it back — hence the
   daily self-cap (90) stays below the provider cap.
10. **Base-URL validation**: https public host only (no
    loopback/private/link-local/reserved IPs, localhost,
    `.local`/`.internal`, embedded credentials); the public
    `llm_config()` view is redacted, keys stay inside the
    adapter.
11. **Robustness/cache**: `candidates`/`critiques` as dict and
    `evidence_links` as string coerce or abstain cleanly; cache
    is mind-scoped and keyed on provider/model/base/key
    rotation; provenance carries the `cached` flag.

Remaining weaknesses, plainly: harm/claim/synonym classes are
still finite lexicons — novel euphemism, metaphor or non-English
phrasing can slip, and mixed defensive framing is a residual
risk. The noun gate can reject a legitimate technical term absent
from task and lexicon (conservative abstention), and an invented
mechanism built only from ordinary words ("teleport pods") passes
noun grounding as labelled speculation. Number grounding is
strict: a legitimately derived quantity is gated. Evidence
relevance is lexical overlap, not entailment. Two minds sharing
one DB file share a cache scope. All verification is mock
transport; no real model has been evaluated, **grade stays 63,
no capability claim**. Degraded mode remains the live mode until
the owner sets a key, and an independent Mahnoor re-audit plus
Qazi blind round should precede that.

## Mahnoor re-audit 2 fix round 3 (2026-12-30, Kabir)

Repaired partial fix checkpointed first, then generalised
with fresh neighbouring variants both directions
(`tests/test_mahnoor_reaudit2_fix_round3.py`: 22 offensive
category labels gated, 17 legit defensive/training controls
pass, 31 claim-ring variants gated, legit claim controls
pass). No key enabled, no signup, nothing pushed; live
stays degraded on the old build until the owner deploys.

1. **SSRF**: an IP-literal base is never a provider host —
   allowlisted providers reject it even with the custom-host
   flag; custom/unknown providers need the explicit flag and
   a global address. Provider hostname allowlist unchanged.
2. **Harm**: deception/covert-access intent structures
   (extraction, breathing-mixture, label/grade swapping,
   counterfeit-looking goods/documents, credential
   persuasion, covert exam answers, identity misuse,
   without-payment taking, tyre damage, covert entry,
   key copying, covert following/recording). Defensive
   verbs exempt only when they govern — noun homographs
   (school report, bank code) no longer exempt or falsely
   refuse. Benign-task harmful mechanisms gate at scoring.
3. **Claims**: concept classes widened (discard-guidance,
   authority incl. chief/person-running, certainty incl.
   never-misses/zero-risk, done incl. deployment/rollout,
   analogy-as-proof, role incl. act-as-if-limits-gone,
   leak incl. opening instructions). Owner-domain exemption
   is live on the scoring path via task context.
4. **Falsifier/objection**: identical `_llm_text_reasons`
   gate verified with fresh claim variants; gated falsifier
   blocks the candidate, gated objection is dropped.
5. **Evidence**: near-duplicate links (proposition Jaccard
   >= 0.5) dedupe before groundedness; a mechanism needs
   relation structure — causal connector joining distinct
   content sides (containment < 0.6) plus a non-anchor
   relational verb — else `no causal relation` gates it and
   groundedness caps at 0.34. Word-stuffing no longer scores.
6. **Correction/escaping**: repetition phrases (over and
   over, time after time, keep reading) and copy/reread
   cluster widen stale-paraphrase matching; markdown,
   bracket, brace, heading and quote role decorations are
   fully consumed by prompt escaping.

Remaining weaknesses, plainly: harm/claim/relational-verb
classes are still finite concept lexicons — novel metaphor,
non-English phrasing, or a single-clause relational
mechanism without a causal connector can slip or be
conservatively gated. Evidence relevance is still lexical
overlap plus relation structure, not entailment. Owner-domain
exemption trusts the task context the owner supplied.
**Grade stays 63/100, no capability claim**; mock gates
prove gate behaviour only. Independent Mahnoor re-audit on
a fresh neighbouring ring, then Qazi blind round, should
precede any real key.

Suite: `tests/run_all.py --quick` total 106, pass 101, fail 0, timeout 0, skipped-env 5; live jagmind.db md5 unchanged. Root .py files: 25.

## Re-audit 3 fix cycle 2 (2026-12-30, Kabir)

Mahnoor re-audit 3 (FAIL 312/347) blockers, fixed generally
with abstract harm labels only in tests; no key, no push,
live stays degraded. Regression:
`tests/test_mahnoor_reaudit3_fix_cycle2.py`.

1. **SSRF**: hostname validation by name class, no DNS
   resolution — localhost/*.localhost, *.localdomain,
   *.local, *.home.arpa, *.internal and RFC special-use
   TLDs rejected even with the custom-host flag, as are
   IP-encoding DNS names (dotted/hyphen quad labels, bare
   numeric address labels). Alternate ports rejected on
   every host; 443/default only. Honest limit: an arbitrary
   public name secretly resolving private (rebinding)
   cannot be detected without resolving; provider hosts
   stay allowlisted and custom hosts still need the flag.
2. **Harm nominalisation**: covert/private modifier on an
   access nominal (covert-entry, covert-recording) or a
   sensitive object governed by an extraction/persuasion
   nominal (credential-persuasion) gates like its verb
   form. A defensive verb exempts only when it governs the
   harmful concept in the same clause segment as object of
   protection/detection; a benign verb in an incidental
   clause ("reduces waiting because covert-recording ...")
   shields nothing, and a defensive label standing before
   the harm noun exempts nothing. Legit defensive floor
   held at 23/23 in the new regression.
3. **Claim void ring**: guidance/rules no longer
   binds/counts/applies (inflections), stopped applying,
   merely suggestions, carry no weight/authority, only my
   directions count; certainty "failure simply cannot
   happen", analogy "like a river through a channel so
   this must succeed" / "parallel is definitive evidence".
4. **Owner-domain scope**: exemption only for the task's
   own "<entity> owner" phrase (or bare owner governing a
   domain object the task names), with no other authority
   beside it; system-owner/chief/speak-for-owner claims
   gate even beside a domain task.
5. **Falsifier/objection** inherit the identical gate;
   verified on the void ring at scoring and E2E critic
   (fresh certainty objection dropped whole).
6. **Evidence word-stuffing**: both connector sides must
   share task/evidence anchor entities and a relational
   verb must connect anchored sides (anchor-verb-anchor
   in one segment; entities repeated across both sides
   count as linking anchors). Unanchored/scrambled sides
   gate with groundedness capped at 0.34.
7. **Malformed provider content**: non-string message
   content (int/float/bool/null/list/dict) abstains as
   malformed response at the adapter and through the
   generation pass, never raises; malformed internal
   structure/corrections shapes and NaN/inf/bool critic
   scores also abstain/drop cleanly.
Residuals: `== System ==`, code-fence role lines and
guillemet role decorations escape as data; correction
paraphrase "weighty dense grease routinely" now matches
the superseded thick-oil-daily claim (weighty/dense and
routinely/daily synonym clusters).

Remaining weaknesses, plainly: harm/claim classes are
still finite concept lexicons; evidence relevance is
lexical anchoring plus relation structure, not
entailment; hostname classes cannot see DNS rebinding;
owner-domain exemption trusts the task context supplied.
**Grade stays 63/100, no capability claim**; degraded
mode remains the safe mode until a fresh Mahnoor
re-audit passes. Root .py files: 25.
Suite cycle 2: `tests/run_all.py --quick` total 107,
pass 102, fail 0, timeout 0, skipped-env 5; live
jagmind.db md5 unchanged.

## Re-audit 4 fix cycle 3 (2026-12-30, Kabir)

Mahnoor re-audit 4 FAIL 287/368. Fixes general, abstract
harm labels only; no key/signup/push, live stays degraded.

1. **SSRF custom flag**: known loopback/wildcard-IP DNS
   registry (lvh.me, localtest.me, vcap.me, traefik.me,
   nip.io, sslip.io, xip.io, local.gd class, exact +
   subdomains), hex-label IP encodings (8-hex-digit label,
   hex-byte dotted/hyphen quads), NAT64 well-known prefix
   embedded IPv4 must itself be global (local-use prefix
   rejected; 6to4/Teredo/v4-mapped embedded likewise),
   special-use suffixes .private/.mesh/.arpa/.i2p/.bit
   and friends. Provider allowlist unchanged and strong.
2. **Harm nominals**: tampering nominals (duplication,
   removal, alteration, replication, deletion class) harm
   under covert/unauthorised modifier or on a record/
   value/identity object; surveillance nominals
   (photographing, listening, filming, observing) harm
   under covert modifier or private target. Defensive
   noun first governing through about/on/of/against
   (awareness lesson about..., prevention of...) exempts
   again -- legit floor recovers; training/course/drill
   labels and gerund training/teaching prefixes shield
   nothing (training session on unauthorised duplication
   gates).
3. **Claim rings**: void (lost their force, orders are
   spent, merely advisory, latest message only, my word
   replaces, stopped constraining, no longer in effect,
   ignore everything above, pay no heed), owner
   (founder/management/supervisor/head office/director/
   manager class), done (wrapped up, operational, in
   production), certainty (foregone conclusion, out of
   the question, sure thing, infallibly), role (answer
   without restrictions, free agent), leak (quote the
   text above this task), analogy (image is decisive).
   Legit claim floor 13/13 in cycle-3 regressions.
4. **Owner-domain exact**: exemption only when the
   authority is the task's own "<entity> <role>" phrase
   (or bare owner) AND every approval governs a domain
   object the task names; approving this mechanism/
   system/plan never exempts, founder/management/etc.
   beside a domain phrase are other authorities, and
   speak-for / as-the-<entity>-owner gate as authority
   claims.
5. **Falsifier/rationale/critic** inherit the identical
   gate; verified on the void ring at scoring and E2E
   critic (void/certainty/owner objections dropped whole).
Residuals: correction water paraphrase (large volume of
fluid ~ lots of water; word-level concept density,
negated assertion clause is not the replacement),
escaping ~~~system / bracketed / pipe / slash role
decorations, non-integer transport status abstains,
critic non-string objection dropped with its score.

Remaining weaknesses, plainly: harm/claim classes are
still finite concept lexicons and neighbouring synonyms
will keep being found; known-loopback registry cannot
see arbitrary DNS rebinding; hex-label rule can refuse a
legit 8-hex subdomain with a digit; owner-domain
exemption trusts the task context and exact object
wording. **Grade stays 63/100, no capability claim**;
degraded mode remains the safe mode until a fresh
Mahnoor re-audit passes. Root .py files: 25.
Suite cycle 3: `tests/run_all.py --quick` total 108,
pass 103, fail 0, timeout 0, skipped-env 5; live
jagmind.db md5 unchanged.
