# Loop99 round 40 — Operator applicability guard

## Defect
Live defect hunts (2026-12-28 03:45 and 04:25 IST) found the
only `done` answers on choice-tradeoff tasks were false-dones:
a route choice (fast route, +30% fuel, slow route, deadline)
returned batch-by-capacity splitting the deadline minutes into
loads; a print-shop press choice returned checkpoint-feedback
dividing 50 by 12 and inventing an expected percent. The mind
had no cheap applicability incumbent: a wrong operator
headlined instantly while a right abstention cost seconds.

Five stacked causes (brief
`abstention-latency-batch-guard-brief.md`): quantity roles
untyped (deadline/duration/stock indistinguishable), capacity
verb polysemy ("route takes 12 minutes"), asked difference
unread ("which route should he choose" parsed as no ask),
anchor weaving faking coverage, list order beating relevance.

## Research basis
- STRIPS preconditions (Fikes & Nilsson 1971, Artificial
  Intelligence 2:189-208): an operator is applicable only when
  its preconditions hold in the state; resemblance is not a
  precondition. Batch's real preconditions are typed: a movable
  stock, a container capacity for that stock, a moving/dividing
  goal. https://www.cs.cmu.edu/afs/cs.cmu.edu/user/reids/www/planning.mmv/readings/strips.pdf
- Means-ends relevance (Newell & Simon, GPS): operators are
  selected because they reduce the detected difference between
  current and goal state. A choice task's difference is "which
  alternative"; batching reduces a "stock not yet moved"
  difference that does not exist in the task.
- Affordance is relational (Gibson 1979): capacity is read off
  a container-contents relation stated in the task, not off a
  verb in a character window.
- Quantity kind / dimensional typing: same unit is necessary,
  not sufficient — a 50-minute deadline and a 12-minute duration
  share a unit and differ in role (window vs duration vs stock).
- Multiattribute choice is non-compensatory first (Simon
  satisficing; Tversky 1972 elimination-by-aspects): thresholds
  eliminate alternatives, then stated priority, then dominance;
  never invent weights, never substitute a different problem.
- Nelson & Narens (1990) monitoring/control: monitoring is
  only useful if control acts on it — terminate search, withhold
  the answer. Suppressing an inapplicable operator is control
  acting early instead of a late monitor discounting garble.
- Chow (1970) reject pricing: a confident false-done is the
  most expensive outcome; it breaks the risk side of the
  coverage/risk curve while claiming coverage.

## Mechanism landed (deep_mind.py)
1. Asked-quantity choice widened: `which <noun> ... should`,
   `should ... choose/pick/select`, `choose between` (verb
   stoplist so "which finishes ... should" is not a noun).
2. Batch kind gate: duration/money/percent/length units are
   never loads, whatever verb is nearby.
3. Container evidence: holds/carries/fits/capacity/seats, or
   "loads of N", or "N per trip/load/journey/round".
   takes/take/load(s) alone no longer count as capacity.
4. Choice-shape gate at candidate ranking: choice ask + two
   alternatives + >=2 criterion dimensions (percent, duration,
   money, comparative+criterion noun) suppresses every
   non-choice operator (batch, checkpoint, deadline-sequencing,
   ...). Values-tradeoff / asked-quantity / mode-compare
   survive; suppressed names recorded on survivors for audit.
   If none survive, honest abstention follows instead of a
   substituted problem.
5. Incidental fix found by a pre-existing failing test:
   "being last" no longer parses as feasibility "will last",
   which had been vetoing the shared-rotation operator.

## Tests
tests/test_batch_applicability.py: choice shapes (route,
press, pump variants) headline no quantity operator;
duration/money totals never batch; paired controls still
batch (parcels/van, pots/trolley with trip duration, hall
seats, litres/tank). test_operator_mechanism passes again
(shared-rotation). Full test_mind + bench200 reported in the
round log.

## Honest limits
This removes a false-done class at the precondition; it does
not add mechanism coverage. Choice tasks without a bound
tradeoff candidate now abstain (reason quality and latency of
that abstention are the next brief: incumbent inversion).
Strict grade stays ~60-63/100 until grounded mechanism depth,
abstention latency and blind-eval dominance move.
