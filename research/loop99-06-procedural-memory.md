# Loop 99, round 6 — procedural memory / habit: devaluation, recency, chunking

Date: 2026-12-27. State in rotation: procedural memory/habit
(next: prediction/prediction-error). Files: `mind.py`
(`habit_strength`, `habit_goal_bias`, `_record_method`),
`tests/test_procedural_memory.py`.

## Research (this round, verified sources)

- Adams, C. D. & Dickinson, A. (1981) and Dickinson, A. (1985),
  the outcome-devaluation assay, as reviewed in Thrailkill,
  E. A. et al. (2025), "Goal-direction and habit in human and
  nonhuman behavioral sequences (behavior chains)",
  *Journal of Experimental Psychology: Animal Learning and
  Cognition* 51(2), 73–91 (PMC12001141). Goal-directed action
  changes when the outcome is revalued, with no new
  action–outcome experience required; habit is defined by
  insensitivity to that revaluation and changes only with
  further feedback. The most reliable variable is
  extensiveness of training: actions are goal-directed after
  limited or moderate training and become habitual after
  extended practice. In the human R1–R2 chain version,
  devaluation-insensitivity appeared only after extended
  training on a single chain. Engineering implication:
  satiation of the outcome need must discount a method's
  cached bid, but the discount must shrink as training
  extends — a flat discount would make every habit
  goal-directed, and no discount makes even a lightly trained
  method a blind habit. Both extremes contradict the assay.
- Tricomi, E., Balleine, B. W. & O'Doherty, J. P. (2009),
  selective-satiation devaluation in humans (discussed in the
  devaluation-methodology reviews found this round): after
  one day of training, satiating the food outcome reduced
  responding; after three days (overtraining) responding
  persisted despite satiation. Engineering implication:
  satiation is measured against the need's own baseline, not
  as an absolute level, and persistence under satiation is a
  graded function of training amount, not a switch.
- Graybiel, A. M. (1998), "The basal ganglia and chunking of
  action repertoires", *Neurobiology of Learning and Memory*
  70(1–2), 119–136 (PMID 9753592). Striatal recoding chunks
  representations of motor and cognitive action sequences so
  they can be implemented as performance units; acquisition
  is slow and can proceed without conscious awareness.
  Engineering implication: a method pair that repeatedly
  runs back-to-back and succeeds should fuse — running the
  first primes the second — and the priming must change
  which method the loop reaches for next, not merely be
  recorded.
- Savalia, T., Shukla, A. & Bapi, R. S. (2016), "A unified
  theoretical framework for cognitive sequencing",
  *Frontiers in Psychology* 7:1821. Goal-directed plans become
  habits with repetition as attention disengages; implicit
  statistical extraction and explicit hierarchical
  organisation are two streams of one sequencing system.
  Engineering implication: chunk strength should grow with
  repeated successful co-occurrence (log-shaped, saturating)
  and be gated by the pair's success rate, so a frequently
  failing sequence never chunks.
- Daw, N. D., Niv, Y. & Dayan, P. (2005), model-free
  (cached-value, habit) vs model-based (goal-directed)
  control with reliability-based arbitration — already the
  frame of JagMind's `habit_goal_bias` from an earlier round;
  this round adds the devaluation term that frame was
  missing.

## Gap found in JagMind

`habit_strength`/`habit_goal_bias` arbitrated cached success
against need clarity and discounted by context change, but:
(1) contexts stored `last_tick` and nothing read it — a habit
not run for a very long stretch bid at full strength;
(2) homeostasis steering only added bias for positive
deficits, so a satiated outcome need contributed exactly
zero — there was no devaluation signal at any training level;
(3) repeated method sequences never fused, so no method ever
primed its usual successor. Live build 3653bc4 probed this
round: status/ask healthy, honest low confidence on the
grounded-mechanism probe, keyless memory routes locked.

## Mechanism implemented

- Recency/extinction: each context's evidence is weighted by
  `0.5 ** (age_ticks / 2000)` — procedural traces are durable,
  so decay is slow, but two half-lives unrun cuts matched
  evidence to a quarter. `habit_strength` now reports
  `recency`, `matched_success`, `outcome_need` and
  `devaluation_sensitivity` (additive fields only).
- Outcome devaluation: the outcome need is read from the
  best-matching habit context; satiation is that need's level
  above its baseline, normalised. The habit bid is multiplied
  by `1 - 0.85 * satiation * sensitivity`, where sensitivity
  `= 1 / (1 + matched_success / 6)` falls with overtraining.
  A moderately trained method tracks its outcome's current
  value; an overtrained one slips through, as in the assay.
  The arbitration record exposes `satiation` and
  `devaluation_factor` per method.
- Sequence chunking: `_record_method` persists method-pair
  transitions (`method_sequence` state, bounded to 24 pairs).
  In `habit_goal_bias`, the previously run method primes a
  successor it has repeatedly fused with (at least 3 tries,
  success-weighted, log-saturating, up to +0.15 bid), exposed
  as `chunk_from`/`chunk_strength` in the arbitration record.
  This changes candidate method bias inside every tick, so it
  changes what the mind thinks next.

## Verification

`tests/test_procedural_memory.py`: satiation discounts a
moderately trained habit (devaluation factor below 0.75 at
full satiation); 40-training overtraining raises the factor
back toward 1 (slip-through); 4000 ticks unrun cuts strength
0.668 to 0.263 with recency 0.25 and does not erase it;
recall→blend chunking primes blend after recall
(chunk_strength above 0.3) and primes nothing else.
Full `test_mind`, bench200 and live verification are recorded
in the goal progress log for this round.

## Honest limits

Chunking is one-step (pairs), not hierarchical sub-chunks;
devaluation reads only the homeostatic need the habit served,
not richer outcome identities; recency half-life is an
engineering choice, not a fitted human constant. The strict
rubric grade is unchanged by this round alone; the grounded
mechanism gap on open questions remains the largest deficit.
