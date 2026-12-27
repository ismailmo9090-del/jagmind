# Loop 99, round 8 — emotion / feelings

Date: 2026-12-27. State in rotation: emotion/feelings
(next: motivation/needs). Files: `homeostasis.py`
(`feel`, `steering`, snapshot/restore), `task_engine.py` and
`mind.py` (steering now receives the task words),
`tests/test_emotion_appraisal.py`.

## Research (this round, verified sources)

- Scherer, K. R. (2001) Component Process Model (CPM), as
  summarised in Scherer (2009), "Emotions are emergent
  processes: they require a dynamic computational
  architecture", *Philosophical Transactions of the Royal
  Society B* (PMC2781886), and the open-access textbook
  chapter "Component Process Model (CPM; Scherer, 2001)"
  (psu.pb.unizin.org/psych425). Appraisal is a sequence of
  stimulus evaluation checks in four classes: relevance
  (novelty, intrinsic pleasantness, goal relevance),
  implications (causal attribution, goal conduciveness,
  urgency), coping potential (controllability, power/
  resources), and normative significance. The emotion and
  its intensity follow from the pattern of checks, not
  from the stimulus alone: the same event moves a person
  differently depending on whether it touches a pressing
  goal, helps or obstructs it, and whether they can cope.
  Engineering implication: JagMind's `feel()` was lexicon
  counting — threat words lowered safety by a fixed amount
  whether safety was already in deep deficit or settled,
  and whether calm resources were held or exhausted. None
  of the checks existed.
- Schwarz, N. & Clore, G. L. (1983), affect-as-information:
  people read current feelings as information about the
  target in front of them ("how do I feel about it?"), so
  incidental mood (weather, an earlier event) shifts
  judgment of an unrelated target. The diagnostic finding
  is discounting: when the feeling is attributed to an
  irrelevant source, its influence on the judgment
  collapses while the reported mood itself does not
  change. Valence is read as value, arousal as urgency.
  Engineering implication: JagMind's `steering()` biased
  every next task from current deficits regardless of
  where the mood came from or whether the task had
  anything to do with its source — incidental affect
  steering integral judgment, with no attribution record
  to discount by.
- Gross, J. J. (1998, 2002), "Emotion regulation:
  Affective, cognitive, and social consequences",
  *Psychophysiology* 39(3), 281-291. The process model
  separates antecedent-focused regulation (situation
  selection/modification, attentional deployment,
  cognitive change/reappraisal) from response-focused
  suppression. Reappraisal — changing how the situation
  is construed — decreases emotion experience and
  expression without impairing memory; suppression
  decreases expression only, leaves experience intact,
  impairs memory and raises physiological responding.
  Engineering implication: if JagMind ever softened a
  feeling, it had to change the appraisal before the
  move was applied (reappraisal), never mute the
  expression afterwards (suppression). It also must not
  reappraise away genuine threat when coping is low or
  no counter-evidence exists.

## Gap found in JagMind

`homeostasis.appraise` counted lexicon hits per dimension
(threat/loss/blockage/connection/success/play) and
`feel()` applied fixed coefficients. No goal relevance
relative to the pressing need, no coping potential, no
causal attribution record, no reappraisal second pass,
and `steering()` applied deficit bias to any task
unconditionally. Novelty/surprise barely entered.

## Mechanism implemented

- Appraisal checks in `feel()`: novelty (surprise), goal
  relevance (appraisal dimensions weighted by how pressing
  the need each is about already is), goal conduciveness
  (valence), coping potential (held safety/calm
  resources), causal attribution (the actual words that
  moved each need, with the share of the resulting
  deficit they account for). Relevance amplifies both
  sides; coping buffers the negative side and its absence
  amplifies it. Checks are returned additively in the
  appraisal payload and exposed in `state()` as
  `appraisal_checks` / `mood_source` (fields only added,
  API backward compatible; `appraise()` shape unchanged).
- Reappraisal second pass: when coping is high (>= 0.6)
  and the same input carries success/connection evidence,
  threat/blockage is re-construed before the move —
  effective negative dimensions shrink by up to 45% and
  seek rises (challenge, not just less fear). Low coping
  or no counter-evidence: no reappraisal, threat lands.
- Attribution discounting in `steering(context_words)`:
  a deficit attributed to source words sharing nothing
  with the task in front is incidental affect; its
  steering weight is discounted by 0.65 x attributed
  share, decaying with age and expiring after 6 ticks.
  A task sharing the source words keeps full weight
  (integral feeling). The mood values themselves are
  never touched by discounting. Wired into the loop:
  `task_engine` passes the task words and
  `habit_goal_bias` passes its context words, so method/
  field bias and risk appetite actually change.
  `steering()` with no context keeps the old behaviour.
- Mood attribution persists in the snapshot, so a restart
  does not forget why the mind feels what it feels.

## Verification

`tests/test_emotion_appraisal.py`: threat drop on safety
0.0585 settled vs 0.0910 when safety already pressing
(relevance 0 vs 1.0); coping buffer 0.0660 exhausted vs
0.0533 resourced; reappraisal factor 0.437 with
counter-evidence at high coping (safety 0.821 vs 0.798,
seek higher), absent without counter-evidence and absent
at low coping; attribution discount 0.5525 on an unrelated
task (recall bias 0.056 -> 0.026), zero on a related task,
mood values bit-identical after discounting, stale
attribution stops discounting; snapshot/restore keeps
source and discount. Full `test_mind` and `bench200`
results are recorded in the loop progress log.

## Honest limits

Coping potential reads only held safety/calm, not real
capability or evidence about the specific threat;
attribution is word-overlap based, so a task about the
same situation in different words is treated as unrelated
and discounted; relevance uses deficit depth as the only
goal signal (no explicit current goal); normative
significance (Scherer's fourth check class) is not
modelled. This round does not close the largest known
gap, grounded mechanism generation on task asks.
