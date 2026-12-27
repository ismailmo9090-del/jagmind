# Loop 99 Round 26 — Values Tradeoff Operator and Binding FOK Gate

Date: 2026-12-27. Core-generation round (owner priority override still in
force). Parallel tracks: Track B researched epistemic-access and deadline
enforcement (brief ready for the next round); Track C defect-hunted the live
build and found, among others, a who-knows task headlined as polysemy word
salad at feeling-of-knowing 0.55 against an abstention bar of 0.66 with
constraint coverage 1.0 from echoed words, and a values-tradeoff task that
abstained honestly but with no weighing mechanism at all.

## Research: judgement under conflicting criteria

- **Elimination by aspects and the lexicographic heuristic (Tversky 1972,
  Psychological Review 79(4):281-299).** Alternatives are sets of aspects;
  at each stage an aspect is selected and alternatives lacking it are
  eliminated. The deterministic cousin compares on the most important
  attribute first and only consults the next attribute on ties; combined
  with conjunctive thresholds (eliminate below a minimally acceptable
  level) it is a non-compensatory rule: a strength on one attribute cannot
  make up for failure on another. Verified against the APA PsycNet record
  and the Routledge Handbook of Bounded Rationality survey of
  attribute-based choice.
- **Satisficing (Simon 1955).** An aspiration level is a "good enough" bar;
  search stops at the first alternative meeting it. Thresholds are gates,
  not weighted terms.
- **Pareto dominance.** One option dominates another when it is no worse on
  every compared criterion and strictly better on at least one. This is
  deductive from stated figures and needs no weights.
- **Multi-attribute utility (Keeney & Raiffa 1976).** A weighted sum is
  valid only with weights supplied by the decision maker; weights are
  substitution rates, not numbers a system may invent. Counting criterion
  wins silently invents equal weights and is therefore banned here.
- **Protected/sacred values (Tetlock and colleagues).** A value treated as
  non-negotiable precludes compensation by secular gains (taboo tradeoff).
  Sacredness is person/community-relative, so the operator applies it only
  when the task states non-negotiability, never from topic words.
- **Regret (Loomes & Sugden 1982).** Choice value includes what the
  foregone alternative would have given; the operator names the sacrifice
  against each loser instead of claiming a clean win.
- **Reason-based choice (Shafir, Simonson & Tversky 1993).** When no
  compelling reason resolves a conflict, people search further rather than
  pick arbitrarily; the honest analogue is abstention, not an invented
  winner.

## Mechanism implemented

`values-tradeoff` operator in `deep_mind.operator_candidates`, composed
only from stated facts: labelled options, per-option criterion values
(cost, life, speed, duration, reliability, safety, quality, weight, noise,
capacity, range, efficiency, comfort, risk, maintenance, strength,
battery, power) with known direction, ordinal comparatives (cheaper,
faster, safer, ...) without invented magnitudes, stated priority order,
stated weights (percent or twice/half as important), stated thresholds
(budget cap, at least/at most), and stated protected criteria. Decision
order: threshold elimination (sole survivor wins; all violated is a named
conflict asking which stated limit may move, never a silent relaxation),
protected-value gate, Pareto dominance, lexicographic stated priority,
weighted sum only when weights cover every compared criterion (min-max
normalisation across the options' own stated values, stated in the text,
with scores and margin). Every verdict names the sacrifice or states that
nothing compared is given up. Conflicting criteria with no stated
priority, weights, dominance or threshold produce no candidate: the mind
abstains rather than inventing equal weights. A live-found parse bug is
fixed in the same round: a stated weight percentage ("cost counts 40%")
must not be read as the option's cost value.

## Binding report criterion

Selective prediction (Chow 1970) and Nelson & Narens monitor/control
require the control signal to act. Previously a "done" could publish with
feeling-of-knowing clearly below the abstention bar when echoed constraint
words gave coverage 1.0. Now: done + FOK below abstain_at minus a 0.08
noise band + grounding below full (grounded_ev < 1.0) abstains. Operator
mechanisms and lived grounding carry grounded_ev >= 1 and are not
second-guessed. The low-confidence reason names the actual cause.

## Tests

- `tests/test_operator_mechanism.py`: dominance, lexicographic with named
  sacrifice, stated-weight scores {a: 0.4, b: 0.6}, threshold sole
  survivor, protected value, no-winner-invented on conflicting
  comparatives, all-walls-violated conflict, ordinal-only lexicographic
  with no invented magnitude. ALL OK.
- `tests/test_metacognition_monitor.py`: binding FOK gate abstains on
  echoed-coverage salad shape, full grounding proceeds. ALL OK.

## Honest limits

Options must be labelled ("option A/B"); unlabelled alternatives and
pronoun options still abstain. Unresolved conflicts abstain without yet
naming the exact missing importance judgement in the headline. Epistemic
who-knows generation, rate/schedule construction, imagine fidelity
honesty, and full-tier deadline enforcement remain open defects from the
Track C hunt; the epistemic/deadline brief is ready for the next round.
Strict grade unchanged at roughly 60-63/100. Not 99; the loop continues.
