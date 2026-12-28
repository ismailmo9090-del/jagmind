# Loop99 round 43 — Wave gates: monitored stopping

## Defects (defect hunt 2026-12-28 05:55, live build 2b950c2)
- Grounded-walls core probe FALSE-DONE 0.68: the required-rate
  rate-schedule operator restated total/window as a pace
  ("60 unfireds, 30 an hour") and headlined a mechanism-ask task
  with stated resources (boards/mats/rope/baskets) and walls
  unaddressed. The round-41 mechanism-ask gate suppressed
  deadline-sequencing/checkpoint-feedback but not this pace
  restatement variant.
- Familiar-cue abstentions still paid the full pipeline
  (3.75-9.5s live against a 2.5s budget): wave 0 composed the
  incumbent but no wave was ever gated, afford() ignored the
  reserve, synthesis manufactured candidates the monitor then
  rejected, and perspectives ran on abstentions with no
  candidate.
- Profile (local): activated_memories/memory_relevance dominated
  abstention time; _deriv_stem rescanned 33 suffixes per call,
  ~20k calls per task, uncached.

## Research basis (verified this round)
- Anytime + monitored stopping: Hansen & Zilberstein (2001),
  Artificial Intelligence 126:139-157 — an anytime algorithm can
  be stopped at any time to provide the current solution;
  meta-level control decides when to stop deliberation and act.
  Monitoring (revising the stopping point at run time from
  observed progress) beats fixed allocation under variance in
  performance profile and domain, and monitoring cost itself is
  part of the optimum.
  http://www.cs.cmu.edu/~eugene/refs/f-thesis/Hansen-zilberstein-01.pdf
- Failure-driven termination: Harbison, Davelaar & Dougherty —
  of four candidate stopping rules for memory search (total
  time; time since last retrieval; retrieval-rate decrease;
  number of retrieval failures), the failure-count rule fits
  best; exit latency falls as retrievals rise. Hussey et al.
  (2014), QJEP 67(2):394-416, confirm termination decisions are
  sensitive to retrieval-failure thresholds.
  https://pubmed.ncbi.nlm.nih.gov/23915296/
- Metacognitive monitoring must control search (Nelson &
  Narens 1990, via brief): monitoring that cannot terminate
  search is decoration. Koriat & Levy-Sadot (2001) two-stage
  FOK: cue familiarity gates whether memory is interrogated;
  accessibility of partial information acts later. Familiarity
  may gate search but is never published as knowledge.
- Chow (1970) reject option: abstention is priced; a reject
  reached after 6-9s has paid more than many wrong answers.
  Coverage guard: paired controls must show zero new
  abstentions on answerable shapes.

## Mechanism implemented
- _Deadline wave machinery: wave_begin/wave_end(stage,
  yield_n) recording grounded yield per wave, empty_waves
  failure counter (reset on yield), yield_total; should_stop()
  precedence empty-waves (>=2) over budget (left <= reserve).
  afford() now honours reserve_s.
- W1 spread yield: non-seed lit words with lived grounding or
  multi-seed convergence, activation >= 0.12; task echo never
  counts. W2 semantic+companions yield: new semantic/companion
  grounded material beside W1. Semantic afford admission from
  seed 1, not seed 5.
- Checkpoint-return after W2 only on monitored stop AND zero
  total yield AND no partial operator held AND an
  asked-quantity/unknown incumbent category (seed-fill
  skeletons legitimately answer open mechanism asks, so
  those always deliberate on — caught by test_mind): returns the wave-0
  incumbent as tier wave-abstain with exit_reason, waves, and
  skipped stages named with the stopping reason. Bookkeeping
  (provenance/observe exactly once) reuses the tier0 path.
- G4 partial-structure signal: qualitative operator candidates
  (unfiltered names) reach the wave-0 incumbent, so a held
  mechanism shape (triage) is never wave-abstained for zero
  associative yield; the tier0 numeric headline filter is
  unchanged. This fixed a real over-abstention the wave gate
  itself introduced, caught by test_operator_mechanism.
- Optional-stage skips: counterfactuals afford-gated;
  synthesis skipped at zero grounded yield with no relevant
  associates/memories (it manufactured the garble the monitor
  rejected); perspectives skipped on low_confidence with no
  candidate. All skips named in skipped_stages.
- Pace gate completion: required-rate rate-schedule (total_work
  feature, no schedule_blocks) joins the mechanism-ask pace
  suppression; a solved block schedule (mode rates + budget)
  is a real mechanism and survives; genuine pace/schedule asks
  keep the operator (paired control in tests).
- _deriv_stem memoised (bounded cache); stems unchanged.

## Honest limits
Wave checkpoint-return fires only at zero total yield; on the
live store familiar-cue tasks usually yield associates, so the
large live latency win depends on the optional-stage skips and
afford reserve, not empty-waves alone. Mechanism composition
(qualitative resources/walls) is still missing — Track B brief
mechanism-composition-c2-resource-20261228 is next. Imagine
bound coverage and fidelity inflation remain. Strict grade
unchanged ~60-63/100 until composition + blind eval move.
