# Loop 99, round 22 — latency pipeline: Tier 0 incumbent

Date: 2026-12-27. Core generation still first (owner
16:59 IST); ML permission withdrawn 17:13 IST, no ML
component; template ban and no-LLM-inside ban stand.
Owner speed order 15:38 IST: research and upgrade in
parallel, no gap, no audit-only idle rounds.

## Gap found (briefs + live rounds 18-21)

Core mechanism generation works on operator-shaped tasks,
but the winning live probe took 21.2s and typical warm
task latency was 3-9s. The structural defect: the cheapest
decisive stage (operator parse, pure task text,
milliseconds) ran after spreading activation, skeleton
generation, up to 16 counterfactual spreads, perspectives
and ~16 per-word visit commits. There was no incumbent
answer held while deliberation continued, no deadline,
and no stage was skippable. A mechanism that arrives in
21s does not read as a mind; it reads as a batch job.

## Research (verified this round)

- Dean & Boddy 1988, "An Analysis of Time-Dependent
  Planning", Proc. AAAI-88, 49-54. Anytime algorithms can
  be terminated at any time and return some answer, with
  quality improving as a function of time; performance
  profiles map quality to time, and deliberation
  scheduling allocates time by expected gain. Implication:
  hold a returnable incumbent from the first cheap stage;
  later stages must earn their time against the profile,
  not run by default.
- Russell & Wefald 1991, "Principles of Metareasoning",
  Artificial Intelligence 49:361-395. Computations are
  actions; the value of a computation is the expected
  utility gain from possibly changing the external action,
  minus time cost. A computation that cannot change the
  chosen action has zero value however costly it was.
  Implication: once a gate-clearing operator headline
  exists, spread/skeletons/counterfactuals/perspectives
  have near-zero probability of changing it, so they are
  skipped and the skip is published as metacognitive
  honesty, not silent truncation.
- Simon 1956, "Rational Choice and the Structure of the
  Environment", Psychological Review 63(2):129-138.
  Organisms satisfice: search is sequential against an
  aspiration level and the first option clearing it ends
  search. Implication: the aspiration bar here is the
  existing honesty gates (derived numbers from the task's
  own quantities, wall_check pass, clean candidate, anchor
  gate). Clearing them ends deliberation; failing them
  runs the full pipeline exactly as before.
- Klein's recognition-primed decisions and Gigerenzer &
  Goldstein's fast-and-frugal heuristics (brief sources)
  support the same control shape: first workable option,
  mentally simulated, comparative ranking only as the
  fallback for no recognition. Dual-process language is
  used as a control pattern only, not as two modules.

## Implementation this round

- `_Deadline` monitor in task_engine.py: contract budget
  (2.5s) fixed at entry, stages_run/skipped_stages with
  reasons (satisficed/value/budget), incumbent_at_s,
  thought_ms. It never abandons a running stage; it
  prevents starting work that cannot pay for itself.
  `afford()` is the value-of-computation gate for optional
  stages. Every task response now publishes additive
  `latency`, `thought_ms`, `skipped_stages` fields.
- Tier 0 operator incumbent: after the English/nonsense
  gates and word filtering, before embedding rebuild,
  graph load or spreading, `operator_candidates` runs on
  the task text alone. Strong means numeric derived
  values, a stated check, wall_check pass, clean
  candidate, no forbidden-means mention, and the same
  anchor gate the full pipeline applies (goal-only miss
  repaired by naming the goal, as downstream). Belief-file
  and rehearsal tasks are excluded (their own decisive
  parses stay in place). Qualitative operators (token
  claim, triage) do not take the fast path: they must not
  pre-empt lived case/relation evidence the full pipeline
  headlines over them. A strong incumbent returns the
  same result shape, with bookkeeping done once
  (observe, provenance, batched visits) and the skipped
  stages named. Confidence 0.42-0.68 from precondition
  completeness; no lived evidence is claimed.
- Counterfactual cap by time (L1): the headline
  counterfactual search stops after 250ms of candidate
  evaluation instead of always evaluating up to 8
  candidates (16 spreads) to produce a warning.
- Batched visits (L2): `store.visit_many` does one
  UPDATE batch and one commit for a whole task's words,
  replacing ~16 per-word commits that invalidated the
  read caches mid-request. Per-word behaviour identical.

## Paired-control evidence (local, fresh mind)

- Operator task (240 buns, trolley holds 40): Tier 0
  done in ~5ms thought_ms, headline "Split the 240 bun
  into 6 loads..." With Tier 0 disabled (paired control,
  same task, fresh mind) the full pipeline headlines the
  identical mechanism text. Speed win, no answer change.
- Non-operator task (tea shop without discounts): no
  incumbent, full pipeline, honest low_confidence on a
  fresh mind, latency fields still published.
- Deadline gate unit checks: tiny budget and low
  value-of-computation both skip with named reasons; a
  cheap high-value stage is afforded.
- visit_many: each word visited exactly once per call,
  duplicates collapsed.
- test_mind and bench200 numbers are reported in the
  round report; local timings are relative only, live
  warm probes calibrate the absolute claim (Render free
  tier is ~0.1 CPU, cold spin-up outside code control).

## Honest limits

- Tier 0 coverage is narrow by design: quantitative
  operator tasks only. Open-ended grounded tasks still
  pay full deliberation and remain the slowest, weakest
  surface. Latency work stops taxing tasks that already
  work; it does not substitute for mechanism generation.
- Satisficing can occasionally return the incumbent where
  full deliberation would have found a lived candidate.
  The numeric-derived requirement and the paired-control
  headline identity bound that risk for this tier.
- Imagine still pays full tick cost per attempt; a
  request-level imagine deadline and light slate are the
  next latency step, not claimed here.
- Grade stays strict ~60-63/100 until live probes plus
  bench evidence move it. No inflated claim.
