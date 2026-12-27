# Loop 99, round 16 — decision-making

Date: 2026-12-27. State in rotation: decision-making
(next: curiosity / information-seeking). Files: `mind.py`
(bounded evidence accumulation in metacognitive control,
loss-averse feedback, regret/fictive learning, directed
exploration bonus in activity bids), `task_engine.py`
(stakes-priced abstention, runner-up persisted in
provenance features), `tests/test_decision_making.py`.

## The gap this round closes

JagMind chose at three sites, all instant argmax over a
one-shot score. Thought-candidate commitment used static
per-wave thresholds and evidence did not accumulate across
waves: a candidate nearly convincing twice was treated
like one seen once, and a runaway winner burned the same
deliberation as a coin-flip slate (the latency complaint).
Task commit/abstain priced the two errors symmetrically:
a false "done" on a costly task committed at the same
bound as trivia. Outcome learning was chosen-option only
and gain-tilted (`+0.25 / -0.15`, lambda < 1), and the
runner-up candidate was never stored, so no regret signal
could exist. Activity novelty was flat random jitter with
no information bonus for the less-known activity.

## Research (verified sources)

- Ratcliff, R. (1978), "A theory of memory retrieval",
  *Psychological Review* 85(2):59-108. Sequential sampling:
  noisy evidence for the alternatives is integrated over
  time until it reaches a decision threshold; drift rate
  is evidence quality, threshold height is caution.
- Churchland, A. K., Kiani, R. & Shadlen, M. N. (2008),
  "Decision-making with multiple alternatives", *Nature
  Neuroscience* 11:693-702. Accumulation per choice;
  harder tasks require more evidence to a common
  termination level, with a time-dependent urgency rise
  imposing a deadline.
- Hanks, T. D. et al. (2014), "A neural mechanism of
  speed-accuracy tradeoff in macaque area LIP", *eLife*
  3:e02260. The speed regime adds an evidence-independent
  urgency signal, effectively collapsing the bound.
  Engineering implication: commitment should be a bound
  crossing of accumulated margin; bound height encodes
  stakes/caution, elapsed budget collapses it, and strong
  drift commits in wave 1 and saves the second wave — a
  latency mechanism, not only a quality one.
- Kahneman, D. & Tversky, A. (1979), "Prospect theory",
  *Econometrica* 47(2):263-291; Tversky & Kahneman (1992)
  median lambda = 2.25. Honest correction, verified this
  round: Walasek, L., Mullett, T. L. & Stewart, N. (2024),
  "A meta-analysis of loss aversion in risky contexts",
  *Journal of Economic Psychology* 103:102740, reanalysing
  raw individual choices, find lambda = 1.31, 95% CI
  [1.10, 1.53]; Brown, Imai, Vieider & Camerer (2024),
  pooling 607 reported estimates, find mean lambda about
  1.96. JagMind therefore uses lambda = 1.5, applied to
  error pricing (false commit vs false abstain, failure vs
  success link updates), never to invented lotteries.
- Loomes, G. & Sugden, R. (1982), "Regret theory",
  *Economic Journal* 92:805-824; Camille, N. et al. (2004),
  "The involvement of the orbitofrontal cortex in the
  experience of regret", *Science* 304:1167-1170 — healthy
  subjects learn from regret, OFC-lesion patients neither
  feel nor anticipate it; the same outcome feels different
  depending on the unchosen option. Lohrenz, T. et al.
  (2007), *PNAS* 104(22):9493-9498: a fictive error
  (experienced vs could-have-been return) predicts
  behaviour change over and above experiential error.
  Engineering implication: store the runner-up; on failure
  with a near margin, credit the foregone option; on a
  runaway margin or on success, do not (relief and
  implausible counterfactuals are noise). Anticipated
  regret raises the bound on a costly near-tie.
- Wilson, R. C. et al. (2014), "Humans use directed and
  random exploration to solve the explore-exploit dilemma",
  *Journal of Experimental Psychology: General*
  143(6):2074-2081. With a longer horizon people add an
  information bonus to the less-known option and raise
  decision noise; both are controlled, not fixed traits.
  Engineering implication: replace part of the flat random
  novelty jitter with an uncertainty bonus scaled by
  horizon (idle tick long, seeded tick short).
- Simon, H. A. (1956), satisficing: stop at good-enough
  against an aspiration level. Always running wave 2 when
  wave 1 crossed the bound is maximising; it costs latency.
  Counterweight honoured: choice-overload meta-analysis
  (Scheibehenne et al. 2010, 63 conditions, N = 5,036, mean
  effect virtually zero) means no blanket slate-size
  penalty was added; slate capacity is already
  working-memory bound.

Delay discounting and somatic markers were deliberately
not rebuilt: simulation value (round 10) already prices
horizon/uncertainty and `marker_bias` already injects
somatic bias into bids.

## Mechanism implemented

1. **Bounded accumulation** (`mind.py`
   `_metacognitive_control`, accumulator carried across the
   tick's two waves): drift = normalised slate margin +
   certainty headroom (`proceed_at - uncertainty`);
   evidence accumulates, leaking by half when the leader
   identity flips (competing accumulators). Bound =
   0.55 + 0.35*stakes + 0.25*caution - 0.20*urgency,
   clamped [0.25, 1.15], +0.15 anticipated-regret raise on
   a near-tie (margin < 0.05) under high stakes. Crossing
   converts `search_more` to `proceed` (wave 2 skipped);
   a sure near-tie under high stakes converts `proceed`
   to one more sample. Waves stay capped at two. The
   decision block (evidence, bound, drift, margin, stakes,
   urgency, wave, committed) is logged additively.
2. **Stakes-priced abstention** (`task_engine.py`
   `_metacognitive_monitor`): stakes read from the task's
   own words by a small closed lexicon (money/safety/
   health/irreversible terms; reads a signal, never writes
   wording). `abstain_at` falls with stakes and rises
   slightly at zero stakes, so ordinary tasks commit no
   later than before. `decision_stakes` and `loss_ratio`
   published additively in the metacognition block.
3. **Regret / fictive learning**: the runner-up candidate
   (kind, score, margin, words) is persisted in provenance
   features; old records without it read back cleanly.
   Feedback asymmetry flips to `+0.18 / -0.27`
   (lambda = 1.5). On failure with runner-up margin < 0.15,
   the foregone method records a 0.65 fictive credit and
   its word links gain +0.10, logged as reason "regret";
   runaway margins and successes earn none.
4. **Directed exploration** (`mind.py` `_bids`):
   `info_bonus = 0.18 * horizon / sqrt(tried + 1)` per
   activity (horizon 1.0 idle, 0.3 seeded), added into
   novelty; random jitter shrinks from uniform(0, .25) to
   uniform(0, .12). `info_bonus` published in the bid.

## Paired probes (tests/test_decision_making.py, ALL OK)

Runaway margin commits at wave 1, coin-flip slate does
not cross; same leader accumulates across waves, leader
flip leaks; stakes raise the bound, urgency collapses it;
sure near-tie proceeds at low stakes and searches at high
stakes; task monitor abstains sooner at high stakes with
neutral `abstain_at` no lower than before; one success
then one failure nets negative (gain 0.18 < loss 0.27);
near runner-up credited on failure, runaway runner-up and
success not; idle info bonus beats seeded, equally-tried
activities equal.

## Honest limits

Drift is a two-wave margin integral, not a fitted
diffusion process; there is no within-wave sampling noise
model and no non-decision time. Stakes are a lexicon read,
not an appraisal of actual consequence. The runner-up's
words are task/grounded words, not its full provenance
links. Lambda = 1.5 is a design choice inside the
meta-analytic range, not a measurement of this mind. This
round does not by itself move the strict grade out of
~60-63/100 unless live latency/task probes improve.
