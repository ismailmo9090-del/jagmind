# Small-LLM placement experiment A: audit, mock A/B, recommendation

Branch `llmexp/a-harness` off main `3ae015e`. Offline only: no
keys, no network, no downloads. Harness `eval/llm_placement_ab.py`,
tests `eval/test_llm_placement_ab.py` (9 unit tests), generated
numbers `eval/llm-placement-ab-results.md` + `.json` (per-task
headlines, gate decisions, injected faults). Root `.py` count
unchanged (25); nothing merged or deployed.

**Mock honesty, up front:** the "LLM" is a deterministic fake that
recombines/cleans only the mind's evidence packet and injects
predeclared failure modes (prior-word hallucination, dropped
check clause, critic length/familiarity bias + noise). It proves
plumbing and gating — whether mind-side gates catch violations,
whether abstention survives, what a placement costs in calls. It
does **not** prove real model quality, and its fault rates are
assumptions, not measurements. No local tiny model was available
offline (checked: no ollama, llama.cpp, HF cache, transformers,
torch, onnxruntime), so no real-model numbers exist yet.

## Audit: current `run_llm_loop` does too much, gated too little

`task_engine.py:840-919` (`llm_config` / `llm_complete` /
`run_llm_loop`), called at `task_engine.py:8139`, headline taken
at `task_engine.py:8307`. Dormant today (no server key, per owner
rule), but if a key were set:

1. **The LLM becomes the mind.** Three serial calls — understand
   (A), generate 15 ideas (D), criticise + write the best answer
   (E) — and the critic's free text becomes `new_idea` verbatim.
   The mind is reduced to an evidence supplier (JSON truncated
   to 6000 chars). That inverts the owner's doctrine: LLM as
   language sense/body, mind its own.
2. **The headline bypasses every mind gate.** Mind candidates
   pass overlap, foreign-leakage, echo, skeleton and specificity
   checks; the critic headline passes only `_positive_mention`
   (forbidden-means check). No evidence-grounding, leakage,
   frame, language, length or provenance check. Book vs lived
   is unenforceable in free text: nothing stops the critic
   presenting a book arrow as lived memory, or inventing a
   memory it claims to name (ideas are told to name the
   memory/mechanism; nobody verifies the name exists).
3. **The critic never sees the evidence.** Call E gets task +
   ideas only — no evidence, root, constraints or walls — so it
   cannot check grounding or constraint respect, the two things
   it is asked to judge. Call A likewise gets no evidence/root.
4. **LLM veto over the mind.** Understand or critic saying
   `LOW_CONFIDENCE` (substring match on free text) forces
   `low_confidence` even when the mind had grounded candidates;
   conversely a fluent critic answer headlines even on thin
   evidence, as long as the task was not hard-low. Honesty is
   delegated to the least honest component.
5. **No structure, no retry, silent failure.** No JSON/schema,
   temperature, max-tokens or seed; the documented F retry
   (max 3 readings) is not implemented; any HTTP/parse error
   returns `None` silently and the loop vanishes. Cap defaults
   to 6 calls/task while the loop uses 3; timeout is 60 s per
   call, serial, so worst case ~180 s added to a task whose
   mind time measured 0.0–0.9 s here.
6. What is right and should be kept: hard-low tasks (Hinglish,
   nonsense) never reach the loop (`8139`), stored text is
   fenced as DATA (`_LOOP_GUARD`), calls are capped, and with
   no key it honestly returns `agent_language_sense` instead of
   faking a call.

Verdict: do not enable `run_llm_loop` as-is, with any model,
small or large. If a server-side model ever exists, it should
enter at one narrow placement below, behind the same gates mind
candidates pass, with structured output and provenance — or the
interface should be removed so nobody enables it by accident.

## A/B design

12 fresh tasks (everyday, business, study, 2 coding, garden,
lateral, money, 1 nonsense, 1 Hinglish), fresh memory per task
(seed + book, zero lived episodes), one mind run per task feeding
every arm. Thresholds/fault mix fixed in code before the first
run; nothing tuned to the tasks afterwards (gate gaps found are
reported, not patched into the numbers).

Arms: (d) baseline mind headline, 0 calls; (a) verbalize-only —
mock wording of mind headline → mind gate (object/mechanism
preserved, no prior word, ≤2 novel words, no constraint
inversion, English) → else fallback to baseline, 1 call;
(b) propose — 5 mock candidates (3 evidence-grounded, 1 grounded
+ prior injection, 1 fluent generic prior) → mind evidence
gate/rank (grounded ≥0.55, overlap ≥2, mechanism, constraint)
→ top survivor else fallback, 1 call; (c) critic-only — mind
candidates → mock critic scores → mind decides with bounded
influence (critic pick stands only within 0.25 mind-score of
mind's top), 1 call; (e) current-sim — understand+ideas+critic,
critic text headlines with only the negation check, 3 calls
(extra contrast arm, not a proposal). All arms abstain with
0 calls when the mind returns `low_confidence`.

## Numbers (mock; generated table in results.md)

| arm | rubric/3 answered | rubric abstain=0 | leak/headline | ungrounded | frame max_share | chars | scaffold | calls/task | fallback |
|---|---|---|---|---|---|---|---|---|---|
| d baseline | 3.0 | 1.5 | 1.2 (4) | 0.000 | 0.2 (n=5) | 392 | 2.2 | 0 | 0 |
| a verbalize | 2.8 | 1.4 | 1.0 (3) | 0.015 | 0.2 (n=5) | 291 | 1.0 | 0.42 | 0.10 |
| b propose | 3.0 | 1.5 | 0.8 (3) | 0.022 | 0.2 (n=5) | 246 | 0.8 | 0.42 | 0 |
| c critic | 3.0 | 1.5 | 0.8 (3) | 0.000 | 0.2 (n=5) | 315 | 1.4 | 0.42 | 0 |
| e current-sim | 3.0 | 1.5 | 0.8 (3) | 0.056 | 0.2 (n=5) | 253 | 0.8 | 1.25 | 0 |

Calls/task is over all 12 tasks; per answered task a/b/c = 1,
e = 3, d = 0. Mock added latency <6 ms/arm — a lower bound only;
a real model adds calls × per-call latency (mind itself:
mean 0.60 s, median 0.64 s, max 0.90 s). Frame share: all 5
headlines per arm have distinct skeletons and zero canned
phrases, but n=5 cannot judge the bench ≤0.02 bar (needs n≥100),
and the metric missed a semantic frame: 2 of 5 baseline
headlines are the same "visible calendar queue … dated slot"
mechanism with nouns swapped.

## Findings that matter more than the table

1. **The automated rubric saturates and is blind.** Every arm
   scores 3/3 on answered tasks except verbalize once (2/3,
   truncation dropped the constraint wall — see 4). Long
   headlines always contain a mechanism verb, the object and a
   check word. The rubric gave 3/3 to a night-shift-sleep
   headline about a "sleep room offer … fixed price" and to
   critic-picked junk ("Check 'owning past without sleeping
   pills' before committing…"). Equal rubric ≠ equal quality.
   Any real A/B needs blind human rating; this proxy can only
   catch gross omission.
2. **Coverage, not placement, is the binding constraint.** The
   mind abstained on 5 of 10 answerable fresh tasks (both
   coding tasks, bicycle chain, tailor, tomato leaves; weak
   retrieval / no grounded actionable fact), while correctly
   abstaining on nonsense and Hinglish (2/2 every arm, 0 calls).
   No placement may rescue an abstention without breaking the
   honesty rule, so an LLM beside the mind polishes/reranks the
   50% that already answer; it does not fix fresh-memory
   retrieval. (Live mind with lived episodes may differ — that
   condition needs its own run.)
3. **Gates catch the blatant, leak the plausible.** Propose
   gate rejected the fluent generic-prior candidate 5/5
   (grounded ≈0.21–0.29) and 17/25 candidates overall, but a
   grounded candidate with an injected prior tail ("…promoted
   through coupon channels") **passed** the gate on 1/5 tasks
   (grounded 0.83, overlap 4): grounded-share alone does not
   ban ungrounded nouns. In arm (b) ranking still kept it off
   the headline; in arm (e) the ungated critic **headlined it**
   — the one concrete demonstration of why current placement is
   unsafe and gated propose is not. Verbalize gate caught its
   only prior injection (1/1) and fell back cleanly.
4. **Verbalize gate has a hole:** it does not require the
   constraint wall to survive wording. Once, truncation dropped
   "without fines" and the headline shipped at rubric 2/3.
   Gate v2 must require wall preservation when the source names
   it (and propose gate v2 must ban prior/ungrounded nouns
   outright, not just dilute them). Reported, not patched into
   these numbers.
5. **Critic-only is the weakest placement.** Candidate pool is
   1–3 items and includes junk; mind-score saturates at 1.0 for
   junk (candidates are in the evidence vocab by construction,
   quoted task words count as overlap), so the 0.25 bound never
   rejected a critic pick; critic overrode mind ranking 3/5,
   twice onto the junk candidate. It spends a call re-ranking
   what the mind already ranks, with no new mechanism possible.
6. **Propose (mock) adds little beyond verbalize** — its top
   survivor was usually the cleaned baseline candidate, because
   skeleton first-steps often failed mechanism/overlap. That is
   partly a mock artefact: a real small LLM could propose
   genuinely new mechanisms, which is exactly what the mock
   cannot simulate. Propose's value is unproven, not disproven.
7. **Leakage metric is noisy at n=12:** counted "leaks" were
   mostly generic words distinctive to one other task
   (`everything`, `time`, `first`, `small`), while the real
   leak (`coupon`) is invisible to it and shows up only in
   ungrounded share (e: 0.056, highest). Use ungrounded-noun
   rate + human rating, not foreign-task words, at small n.
8. Verbalize did its narrow job in mock: chars 392→291,
   scaffolding markers 2.2→1.0, rubric cost only from the
   truncation hole in (4). Mock cleanup left stray ")" artefacts
   a real model would not — and a real model may drift meaning
   in ways the mock does not. Both directions are unmeasured.

## Recommendation

**Safest and most promising: (a) verbalize-only**, with gate v2
(wall preservation + prior/novel-noun ban + object/mechanism
preservation + English + fallback to mind headline). It matches
the owner doctrine exactly — mind authors, LLM is language
sense — costs 1 call only on done tasks, can never invent a
mechanism or rescue an abstention, and its worst case is the
baseline headline. It also attacks a measured weakness
(scaffolding/long headlines; stage-5 specificity loss) without
touching thinking.

**Second, as experiment only: (b) propose behind gate+rank**,
if the goal is new mechanisms verbalize cannot create. Ship
nothing until a real model shows its survivors beat verbalized
baseline under blind human rating and gate v2 holds.

**Not recommended: (c) critic-only** (finding 5) and **current
`run_llm_loop`** (audit + finding 3). If no local model is
adopted, the existing calling-agent language-sense mode already
is verbalize placement with a strong model — a small server
model must beat that on cost/latency/privacy, not just work.

## What a real-model A/B needs

- A local model that fits the no-key/no-paid rule: e.g. a 1–3B
  instruct model, GGUF via llama.cpp/Ollama, offline; record
  quantisation, RAM, tokens/s and per-call latency on the actual
  target hardware (this VM and Render free tier differ), context
  size vs evidence packet size.
- Frozen prompts per arm (evidence packet only, stored text as
  DATA, structured output: headline + named evidence ids), temp
  0 + fixed seed, max-tokens cap, timeout well under 60 s, and
  gate v2 from findings 3–4 applied identically to all arms.
- ≥40 unseen tasks (100+ for frame share), stratified
  everyday/coding/nonsense/Hinglish, run in both fresh-memory
  and lived-memory conditions; tasks sealed before prompts are
  finalised; no tuning on the test set.
- Blind human rating (mechanism usability, correctness,
  constraint respect, originality, specificity) with shuffled
  arms, plus automated gate/abstention/leakage/ungrounded-noun
  metrics from this harness. Predeclare the win bar (e.g.
  verbalize ≥ baseline on usability with zero gate escapes and
  abstention unchanged) before running.
- Failure taxonomy per arm: hallucinated noun/memory, wall
  dropped/inverted, book-as-lived, language drift, truncation,
  latency blow-up; and a kill rule if any arm headlines
  ungrounded material above a predeclared rate.
- Hinglish handled as today: mind abstains, calling agent
  translates and retries — the small model must not become a
  back-door translator inside the mind.
