# Loop 99, round 7 — prediction / prediction error

Date: 2026-12-27. State in rotation: prediction/prediction-error
(next: emotion/feelings). Files: `predict.py` (`surprise`,
`associability`, `update_associability`), `mind.py`
(`observe` learning-rate modulation, `status`),
`tests/test_prediction_error.py`.

## Research (this round, verified sources)

- Rescorla, R. A. & Wagner, A. R. (1972) vs Pearce, J. M. &
  Hall, G. (1980), as reviewed in Roesch, M. R. et al.
  (2012), "Surprise! Neural correlates of Pearce-Hall and
  Rescorla-Wagner coexist within the brain", *European
  Journal of Neuroscience* 35, 1190-1200
  (doi:10.1111/j.1460-9568.2011.07986.x; PMC3325511).
  Rescorla-Wagner error is signed: it directly moves
  associative strength up when the outcome beats expectation
  and down when it falls short. Pearce-Hall error is
  unsigned: a cue whose outcome differed from prediction in
  either direction gets more attention/processing on
  subsequent trials, which raises how much is learned about
  it next; a well-predicted cue loses that attention. Both
  signals coexist in the brain (dopamine signed error;
  amygdala/ACC attentional unsigned error), so a mind with
  only one of them is missing half the mechanism.
  Engineering implication: JagMind had a single unsigned
  surprise number driving the current learning rate, but no
  per-cue associability carried into the next encounter, and
  no signed omission signal for an expected-but-absent
  continuation.
- Nassar, M. R., Wilson, R. C., Heasly, B. & Gold, J. I.
  (2010), "An approximately Bayesian delta-rule model
  explains the dynamics of belief updating in a changing
  environment", *Journal of Neuroscience* 30(37),
  12366-12378 (doi:10.1523/JNEUROSCI.0822-10.2010).
  Outcomes unexpected because the environment fundamentally
  changed (a change point) should influence beliefs far
  more than outcomes unexpected because of persistent
  noise; human learning rates rise after change points and
  decay slowly afterwards, and an approximately Bayesian
  model that estimates change-point probability plus
  uncertainty explains the trial-by-trial rates. Behrens,
  Woolrich, Walton & Rushworth (2007) similarly showed
  learning rates elevate in volatile periods.
  Engineering implication: the same large prediction error
  must not move learning identically after a stable run and
  amid known noise; the recent error history has to gate
  the learning rate.
- Shannon surprise / probabilistic prediction error: in
  predictive-processing accounts (Rao & Ballard 1999;
  Friston's free-energy formulation), error is graded by
  how improbable the actual input was under the prediction,
  precision-weighted, not by a binary seen/unseen count.
  Engineering implication: a seen-but-rare continuation
  (p = 0.01) and a seen common one (p = 0.49) are very
  different events; scoring both as "seen" throws away the
  magnitude of the misprediction.

## Gap found in JagMind

`Predictor.surprise` was a crude unsigned ratio
(0.55 unknown-word ratio + 0.45 unseen-pair ratio):
probability magnitude was ignored, expected-but-absent
words produced no signed error, no per-cue Pearce-Hall
associability existed, and no volatility/change-point
estimate modulated learning. Precision-weighted inverted-U
learning gain already existed in `observe`.

## Mechanism implemented

- Probabilistic surprise in `predict.py`: each actual
  transition is scored by -log2 p(next|prev) under the
  learned transitions (smoothed), mapped so p = 0.5 is
  barely news and p = 0.01 is a genuine misprediction,
  blended with the unknown-word ratio. Pair probabilities
  are exposed in the detail record.
- Signed omission error: when the strongly predicted
  continuation does not arrive, `omission_error` carries
  the missing probability mass; `signed_error` reports
  surprise minus omission.
- Pearce-Hall associability: a persisted per-cue alpha
  (table `cue_associability`, same Store connection),
  updated alpha <- 0.6*alpha + 0.4*|error| after each
  observation and read before updating, so surprise steers
  the next encounter with that cue. Well-predicted cues
  decay toward zero associability.
- Change-point reading: recent prediction errors (last 12)
  give a prior error mean; a large current error after a
  stable run yields high `change_point_probability`, the
  same error amid recent noise yields near zero.
- Integration in `mind.observe`: the existing
  precision-weighted learning rate is multiplied by
  (0.85 + 0.6*associability_before) and
  (1.0 + 0.45*change_point_probability), capped at 1;
  neutral at default associability and no change point, so
  both signals only add learning above the base rate.
  `prediction_detail` is added to the observe response and
  `prediction` to `/status` (fields only added, API
  backward compatible).

## Verification

`tests/test_prediction_error.py`: common continuation
surprise 0.0 vs rare 0.537 (p 0.9618 vs 0.0206), omission
0.0 vs 0.96, associability 0.25 -> 0.53 after a large
unsigned error -> 0.0687 after four good predictions,
change-point probability 1.0 after a stable history vs
0.0 amid noise for the same input, integrated learning
rate new 0.8212 vs repeat 0.1278 with associability before
the repeat raised to 0.55. Full `test_mind` and `bench200`
results are recorded in the loop progress log.

## Honest limits

Associability is per word, not per cue-in-context; the
change-point estimate is a two-statistic approximation of
Nassar's Bayesian run-length posterior, not the full
model; prediction is still word-transition level, with no
hierarchical (phrase/event) predictions. This round does
not close the largest known gap, grounded mechanism
generation on task asks.
