# Loop99 round 46 — places capacity, self-concession gate, ask stopping rule

Date: 2026-12-28. Core generation first (owner priority
2026-12-27). No LLM inside JagMind, no new ML component
(owner revocation 2026-12-27 17:13 IST), template-based
generation banned.

## Defects found live (build 19e74ee, Track C hunt 07:10 IST)

1. **Definition false-done, twice, identical.** An
   epistemic/deception ask and a determined-quantity ask
   (bus, 36 seats, 214 students; correct 6 trips, 2 empty)
   both returned `done` conf 0.736 headlined "School is
   used for learning", their own text conceding no held
   chain joins school to the ask's core terms. Neither
   consumed a stated fact or number. One high-degree
   focus word outranked ask classification.
2. **Places capacity invisible to grouping.** Batch
   grouping keys quantities by counted noun; "36 seats"
   counts places while "214 students" counts people, so
   the pair never grouped and no operator fired.
3. **Ask latency.** Operator-decided asks still ran the
   full task loop after the scoped ask had decided
   (13-20s wall live); the loop could not change the
   headline, only append filtered evidence.

## Research

- **Satisficing / stopping rules (Simon).** Bounded
  rationality: search through alternatives until one
  meets an aspiration threshold, then stop; continued
  search has real cost and is rational only while its
  expected gain exceeds that cost. Verified this round
  via web search (Simon 1955, QJE 69(1) 99-118 summaries;
  https://www.theorempath.com/topics/bounded-rationality ;
  https://learnings.n14n.dev/plans/satisficing-anti-perfectionism/01-foundations-satisficing/).
  JagMind mapping: the aspiration threshold is not a
  guess — it is the operator gate (anchor + wall + clean)
  already passed inside the scoped ask. Once cleared,
  re-running the associative task loop is search past
  the stopping point. Non-operator asks keep the full
  loop unchanged.
- **Means-ends difference (Newell & Simon), prepared
  brief.** Track B's means-ends operator-search brief
  (parallel-briefs, 2026-12-28) verified GPS difference
  tables, STRIPS pre/add/delete, Mackworth propagation,
  Duncker/McCaffrey generic-parts, Gibson affordances.
  This round applies its classify-then-route slice in
  miniature: quantity and belief asks are recognised by
  their difference shape (numbers + how-many; who
  knows/told/searches) before a definition chain may
  headline them.
- **Affordance of a place.** A seat/berth/bed affords
  one occupant; capacity stated in places and demand
  stated in people are the same difference in two
  vocabularies. The operator binds them only when trips
  are asked or empty places on the last trip are asked —
  a hall with seats beside a headcount is not transport.

## Changes

- `deep_mind.operator_candidates` 1c places-capacity:
  place nouns (seat/berth/bed/place/spot/bunk, parsed as
  unit or noun) x people nouns (student/passenger/
  rider/person/child/visitor/guest/patient/worker/
  traveller/pupil), trips/empty-places ask required;
  derives trips, final load, spare places, composed
  from the stated nouns.
- `task_engine.ask_question` self-concession gate: a
  non-between chain touching only the focus with >=3
  unjoined core terms abstains when the relation is
  definitional (used-for/isa/has-part/capable-of) or
  the ask is quantity-shaped or belief-shaped; the
  abstention names the unjoined terms and the missing
  operator (numbers unconsumed / belief-tracking chain
  absent / definition does not join). Confidence caps
  at the existing abstention ceiling.
- `api.agent_ask` stopping rule: scoped operator-decided
  done skips `think_task_fast`, returns the same shape
  plus `decided_by: operator`; every other outcome runs
  the full loop exactly as before.

## Tests

- tests/test_places_capacity.py: minibus seats/pupils
  (7 trips, 3 empty), berth/passenger noun swap, hall
  control (no trips asked -> no candidate). ALL OK.
- tests/test_ask_latency_operator.py: operator ask
  decided_by=operator with task loop untouched (0.06s
  local), non-operator control still runs it. ALL OK.

## Honest limits

Grounded-walls asks still abstain with graph-shaped
reasons and never engage stated resources (Track C D2);
that is the means-ends Q1-Q3 work in Track B's brief,
not this round. Imagine constraint core still dropped
(D3). Strict grade unchanged ~60-63/100, human-like
~40%, until fresh live core probes pass.
