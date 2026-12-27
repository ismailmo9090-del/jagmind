# Loop 99, round 9 — motivation / needs

Date: 2026-12-27. State in rotation: motivation/needs
(next: imagination/episodic simulation). Files:
`homeostasis.py` (competence, wanting/liking, effort
pricing, snapshot/restore), `mind.py` (tick and feedback
outcomes now teach motivation), `tests/test_motivation_needs.py`.

## Research (this round, verified sources)

- Ryan, R. M. & Deci, E. L., self-determination theory
  (2000, *American Psychologist*; Deci, Koestner & Ryan
  1999, *Psychological Bulletin* 125:627-668, meta-analysis
  of 128 studies). Autonomy, competence and relatedness
  satisfaction predicts intrinsic/autonomous motivation
  and persistence; thwarting predicts passivity and
  amotivation. Expected tangible contingent rewards
  undermine free-choice intrinsic motivation
  (engagement/completion/performance-contingent
  d = -0.40/-0.36/-0.28) while positive informational
  feedback enhances it (d = +0.33): the carrier is the
  felt competence/autonomy signal, not the payoff size.
  Engineering implication: JagMind's "competence" was an
  alias of the seek need level — success and failure
  history built no competence state, so willingness to
  engage a hard task never changed with lived outcomes.
- Berridge, K. C. & Robinson, T. E. (2016), "Liking,
  wanting, and the incentive-sensitization theory of
  addiction", *American Psychologist* 71:670-679
  (PMC5171207); Berridge (2012), *European Journal of
  Neuroscience* 35:1124-1143 (PMC3325516). Cue-triggered
  "wanting" (incentive salience) is dissociable from
  "liking" (hedonic impact): urge intensity is the cue's
  learned reward association multiplied by current
  appetitive state, and sensitisation can grow wanting
  for years without liking growing — a satiated or even
  abstinent system is still pulled by its cues.
  Engineering implication: JagMind had one urge variable,
  the deficit. No cue could pull thinking once a need was
  satisfied, and no record separated "this paid off
  pleasantly" from "this cue now triggers urge".
- Shenhav, A., Botvinick, M. M. & Cohen, J. D. (2013),
  "The expected value of control", *Neuron* 79:217-240
  (PMC3767969); Shenhav et al. (2021), "Decomposing the
  motivation to exert mental effort", *Current Directions
  in Psychological Science*. Control is allocated by net
  value: expected payoff from exerting control minus its
  effort cost, where cost rises with control intensity
  and with how little control efficacy the task offers.
  People forego reward to avoid control-demanding tasks.
  Engineering implication: JagMind's steering favoured a
  costly method (bisociation) and a cheap one (recall)
  identically at equal deficit, and its cognitive-load
  estimate never entered method/activity choice.

## Gap found in JagMind

`homeostasis.py`: needs were satisfaction levels with
drift/satiation and largest-deficit steering. Competence
was `seek` renamed in `adjust()` and in `state()`
variables (live: competence == seek == 0.576 exactly).
No outcome-fed engagement signal, no wanting/liking
split, no cue sensitisation, no effort-cost term in
steering or activity choice.

## Mechanism implemented

- Earned competence per need: fractional success/failure
  evidence with a 0.5 prior ((s+2)/(s+f+4)), recorded by
  `record_outcome(need, score, cue_words)`, wired into the
  loop at tick LEARN (emitted thought score, or 0.35x when
  unemitted, cues = seed/chain words) and at agent
  feedback (worked/failed, cues = thought words).
  `variables.competence` is now the real mean competence,
  not seek. `adjust(competence=...)` records evidence
  instead of moving seek.
- Wanting/liking split: liking is an EMA toward the
  outcome's own score; wanting sensitises only when cues
  were present at a rewarding outcome (>= 0.6), stores
  those cue words per need, extinguishes slightly when a
  cue is met with failure, and decays at 0.998/tick —
  far slower than mood. In `motivation(context)` and
  `steering(context)`, a target carrying a need's reward
  cues gets drive scaled by (1 + 0.8*wanting*cue_match)
  plus a small cue-urge term that applies even at zero
  deficit: a satiated need is still pulled by its cues,
  which is the wanting/liking dissociation in behaviour.
- Engagement scaling: drive = deficit x (0.7 + 0.6 x
  competence). Prior competence 0.5 gives factor exactly
  1.0, so an outcome-free mind steers with the old
  numbers; lived success engages harder, lived failure
  engages less, and risk appetite carries a competence
  term (+0.3 x (competence - 0.5)).
- Effort pricing (EVC): each method/activity has an
  effort cost (recall 0.2 ... bisociation/recombination
  0.7). When cognitive load exceeds 0.18, steering
  subtracts 0.08 x cost x load_excess from method bias
  (reported as `effort_penalty`), and `steer()` picks the
  activity by net value (drive minus priced effort)
  instead of raw deficit. At low load there is no
  penalty and steering is unchanged.
- All of it persists in the homeostasis snapshot
  (competence evidence, wanting, liking, cue words), and
  `state()`/`steering()` expose it additively as
  `motivation` (fields only added, API backward
  compatible).

## Verification

`tests/test_motivation_needs.py`: competence 0.5 prior,
0.8333 after 8 successes, 0.1667 after 8 failures,
per-need isolation; same seek deficit, blend bias
0.21 (earned) > 0.175 (fresh) > 0.14 (failed); wanting
0.7863 vs liking 0.6416 after repeated 0.65 outcomes;
satiated play (deficit 0) still steers imagine +0.017
toward its reward cue and exactly {} without it; cue
failure extinguishes wanting; effort penalty zero at low
load, bisociation 0.0301 > recall 0.0086 at load 0.718;
snapshot/restore keeps competence, wanting and cue
match. Full `test_mind` and `bench200` results are
recorded in the loop progress log.

## Honest limits

Competence evidence is per need, not per domain or
method (method habit already tracks the latter);
autonomy and relatedness as SDT states are not modelled
beyond the existing care need; cue matching is word
overlap, so a cue in different words does not trigger
wanting; effort costs are fixed per method, not learned
from measured tick time; the overjustification effect
(external reward undermining intrinsic drive) is not
modelled because JagMind receives no tangible rewards.
This round does not close the largest known gap,
grounded mechanism generation on task asks.
