# Loop 99, round 2 — attention / salience: integrated priority map with selection history

Date: 2026-12-27. State in rotation: attention/salience (next:
working memory). Files: `workspace.py`, `mind.py`,
`tests/test_attention_priority.py`.

## Research (this round, verified sources)

- Awh, Belopolsky & Theeuwes (2012), "Top-down versus bottom-up
  attentional control: a failed theoretical dichotomy", *Trends in
  Cognitive Sciences* 16(8), 437–443, doi:10.1016/j.tics.2012.06.010
  (https://pubmed.ncbi.nlm.nih.gov/22795563/). The goal-versus-
  physical-salience dichotomy fails: equally salient stimuli
  associated with reward capture attention even against current
  goals. The proposed replacement is an integrated priority map
  in which past selection history is combined with current goals
  and physical salience. Mechanism, not a feature name: priority
  is a sum over sources with different timescales, and history is
  one of the sources, not a tie-breaker.
- Anderson, Laurent & Yantis (2011), "Value-driven attentional
  capture", *PNAS* 108(25), 10367–10371,
  doi:10.1073/pnas.1104047108
  (https://pmc.ncbi.nlm.nih.gov/articles/PMC3121816/). An
  inconspicuous, task-irrelevant item previously associated with
  monetary reward slowed visual search for a salient target:
  arbitrary stimuli imbued with value through associative learning
  capture attention powerfully and persistently during extinction,
  independently of goals and salience. Two properties matter for
  engineering: capture does not need current goal relevance, and
  it persists — extinction is slow, not one-trial.
- Anderson (2011), "Learned value magnifies salience-based
  attentional capture", *PLoS ONE* 6(11), e27926,
  doi:10.1371/journal.pone.0027926
  (https://pmc.ncbi.nlm.nih.gov/articles/PMC3221688/). A salient
  distractor previously associated with large reward captured
  more than an equally salient small-reward distractor, and the
  magnification extinguished over several hundred trials. Learned
  value therefore both adds capture of its own and multiplies
  existing salience; its decay timescale is hundreds of
  competitions.
- Corbetta & Shulman (2002), "Control of goal-directed and
  stimulus-driven attention in the brain", *Nature Reviews
  Neuroscience* 3, 201–215
  (https://www.cnbc.cmu.edu/~tai/readings/nature/corbetta_shulman.pdf).
  A dorsal system prepares goal-directed selection; a ventral
  system acts as a circuit breaker for salient, unexpected,
  behaviourally relevant events. Engineering implication
  (labelled as such): a priority map needs a route by which a
  non-goal signal can interrupt, and — the mirror image the
  distractor-suppression literature adds — a route by which a
  repeatedly irrelevant signal is pushed below baseline rather
  than merely not enhanced.

## Gap found in JagMind (measured)

`Workspace.compete` scored bids from prediction error, goal
relevance, emotional intensity, novelty and somatic/method bias,
with one history term: the immediately previous winner was
multiplied by 0.55 for one tick. Nothing recorded whether a win
paid off. Measured before the fix: with explore bidding goal 0.9
against social at 0.1, explore won eight competitions in a row at
salience 0.68 then 0.374 forever — identical whether its wins
produced good thoughts or failed ones. A rewarding activity at
low current need could never capture the workspace, and a failing
winner could never be suppressed below its base priority; the
priority map had no selection history at all, which is exactly
the source Awh et al. show the dichotomy is missing.

Live probe before the fix (build 1e4babb): /status and /feelings
200 in ~0.4s, keyless /episodes and /recall 401 (owner gate
intact).

## Mechanism implemented

In the one thinking loop (`Workspace.compete` decides the tick's
activity; `Mind.tick` reports the outcome back):

1. Per-bidder selection history `{value, suppression, wins,
   rewarded}`, persisted in store state (`attention_priority`)
   and restored on start, so a redeploy does not erase what
   captured attention and paid.
2. Priority = base (prediction error, goal, emotion, novelty,
   somatic bias, one-tick repeat penalty as before) reshaped by
   history: `+ 0.35 * value * base` (learned value magnifies
   salience, Anderson 2011 PLoS ONE) `+ 0.10 * value` (capture
   independent of current goal, Anderson et al. 2011 PNAS)
   `- 0.16 * suppression` (active below-baseline suppression).
   Each scored bid carries an additive `priority` breakdown
   {base, value, suppression, history_bias}; no field removed.
3. `learn_outcome(name, reward)` after each tick, reward being
   the emitted thought's score (discounted when not emitted):
   value moves toward reward at rate 0.30 upward and 0.15
   downward, so capture persists through unrewarded wins;
   outcomes under 0.35 raise suppression, outcomes at or above
   0.60 release it.
4. Non-winners decay each competition: value ×0.998 (extinction
   over hundreds of competitions), suppression ×0.97 (recovery),
   so neither reward nor failure is permanent.

## Evidence

`tests/test_attention_priority.py` asserts: no-history bids keep
zero history bias; a repeatedly rewarded bidder at goal 0.1 beats
a rival at goal 0.45 despite lower base priority (capture); a
repeatedly failing winner's salience falls below its own base and
it loses to a rival it previously beat (suppression); one
unrewarded win keeps over 80% of learned value and 50 lost
competitions decay it only ~10% (slow extinction); a good outcome
releases suppression; snapshot/restore round-trips with clamping.
Fresh-store mind probe: three ticks recorded value for imagine /
explore / social from their emitted scores, and a second Mind on
the same store restored the identical history.

Honest limits: history is keyed by activity, not by stimulus or
context, so capture cannot yet be specific to the material that
paid; reward is the mind's internal thought score, not an
external outcome, and caller feedback does not yet teach the map;
bid novelty still contains a random jitter term rather than
measured unfamiliarity. These are recorded for later rounds, not
claimed as solved.

## Grade

Strict 12-category rubric unchanged in method: ~60–63/100,
human-like thinking ~40%. This round closes one named attention
gap (selection history in the priority map); it does not move
the overall grade by itself and is nowhere near 99.
