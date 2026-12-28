# Loop99 round 50 — signed combined rates, conserved work, belief slot hygiene

## Defects closed

1. **False-done net-rate (round-49 Track C #1, critical).** A
   duration ask with opposing stated flows (inflow + leak +
   capacity) was headlined by the single-flow rate-and-reorder
   heuristic at confidence 0.68; the asked number never
   appeared. Round-50 Track C found the same family abstaining
   instead — either way the operator was missing.
2. **Inverse proportion unrouted (round-49 #6).** Crew-size /
   duration asks (agent x time conserved) had no operator.
3. **Epistemic false justification (rounds 49-50 Track C #1,
   critical).** A plain "moved X to Y" event (no from-phrase)
   was never parsed, so believed == world by construction and
   the headline asserted agreement in a false-belief scenario;
   the place slot also swallowed the departure clause
   ("kitchen tin and went to the market") and the object kept
   its possessive ("the her passport").

## Research basis (verified on the web this round)

- Rates add, times do not: combined work/flow is the signed
  sum of rates, an outflow/leak is a negative rate, and fill
  time is remaining amount divided by the NET rate
  (R_net = R_in - R_drain, T = amount / R_net).
  https://www.mathmastery.io/learning-content/cbe-g09-cm-num-04
- Negative work / pipes and cisterns: inlet positive, outlet
  negative; net filling rate is the difference, so when
  outflow >= inflow the level never rises — a determined
  infeasibility verdict, not an abstention.
  https://sjmaths.com/class-11-applied-mathematics/chapter-2-numbers-in-day-to-day-life/2-3-time-and-work/
- Conserved work: for a fixed job, agents x time (x hours)
  is constant (compound proportion invariance), so duration
  scales inversely with crew size and required crew scales
  inversely with the allowed duration.
  https://www.ai-teacher.in/learn/aptitude/work-rate-and-pipes
- Belief headline truthfulness follows the round-48 ledger
  contract (Wimmer & Perner control logic; Birch & Bloom
  quarantine): a determined false belief must be reported as
  belief != world with the access reason, and slots must be
  clean task spans (source monitoring).

## Mechanism

`deep_mind.operator_candidates` section 0A, before every
rate heuristic:

- Each stated rate is signed by its nearest flow verb
  (leak/drain/lose/use... vs add/fill/pour/supply...),
  grouped by (unit, period). Capacity is the same-unit
  non-rate amount; a stated starting amount is honoured.
  Net > 0: duration = remaining / net. Net <= 0 with an
  inflow present: determined "never fills" verdict with the
  signed flows named. Drain-to-empty symmetric. The
  rate-and-reorder heuristic is suppressed whenever this
  operator fires, so a single flow can never headline over
  opposing flows again. Derived fields carry net_rate,
  inflow, outflow, capacity, duration_<period>s; the check
  is a one-period level measurement against the signed sum.
- Conserved work: first agent count x first duration is the
  job size in agent-periods; a second crew size gives the
  inverse duration, a second duration gives the required
  crew. Same-size crew is not an inverse problem (control).
- `task_engine._belief_files`: plain move-to events parse;
  place slots stop at departure conjunctions; pronoun
  absence ("while she was out") and bare "unseen" bind as
  non-access for every non-actor in the event segment;
  departure intervals widen within the sentence; possessives
  strip from the object slot; His/Her are not agent names.

Wording composes from the task's own signed flows, amounts
and check; no fixed frame with swapped nouns decides the
answer — flip a sign or a crew size and the verdict flips
(paired controls in tests/test_net_rate_conserved_work.py).

## Honest limits

- Flow signing is nearest-verb; a flow with no stated verb
  stays unsigned and the operator abstains rather than guess.
- Choice asks, language gate (Spanish/French/German),
  imagine elaboration F2 and grounded qualitative depth
  remain open (Track B/C briefs this round).
- Strict grade unchanged ~60-63/100, human-like ~40%.
  Not 99; loop continues.
