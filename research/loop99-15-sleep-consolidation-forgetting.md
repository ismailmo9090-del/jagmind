# Loop 99, round 15 — sleep / consolidation / forgetting

Date: 2026-12-27. State in rotation: sleep / consolidation /
forgetting (next: decision-making). Files: `store.py`
(consolidation selectivity, sleep pressure, targeted
reactivation, REM recombination), `mind.py` (dream cue from
open questions, REM pairs into incubation), `api.py`
(optional `/dream?cue=`), `tests/test_sleep_consolidation.py`,
`tests/test_night4_sleep.py` (nights now spaced, because
instant repeats are refractory).

## Research (this round, verified sources)

- Wilhelm, I., Diekelmann, S., Molzow, I., Ayoub, A.,
  Mölle, M. & Born, J. (2011), "Sleep selectively enhances
  memory expected to be of future relevance", *Journal of
  Neuroscience* 31(5):1563-1569. Post-learning sleep
  improved delayed retrieval only when subjects expected a
  future test; the effect covered declarative, visuospatial
  and procedural material and correlated with slow
  oscillation activity and spindle count in slow-wave sleep
  only in the expected group. Engineering implication:
  consolidation selectivity should include a future-use tag,
  not only corroboration. Honest counterweight, also
  verified this round: a later online replication
  ("Future-relevant memories are not selectively
  strengthened during sleep", PubMed 34735464) found a
  robust overnight benefit but no effect of test expectancy
  in either experiment, alongside other failed attempts.
  The future-relevance weight in JagMind is therefore
  deliberately small (a nudge to utility, never an override
  of corroboration) and labelled contested in code.
- Hu, X., Cheng, L. Y., Chiu, M. H. & Paller, K. A. (2020),
  "Promoting memory consolidation during sleep: a
  meta-analysis of targeted memory reactivation",
  *Psychological Bulletin* 146:218-244. 91 experiments,
  212 effect sizes, N=2,004: overall Hedges' g=0.29;
  effective in NREM stage 2 (g=0.32) and slow-wave sleep
  (g=0.27), not effective in REM or wakefulness.
  Engineering implication: a cue bound to an episode may
  bias its replay, with a capped modest boost, and only in
  the NREM-like consolidation phase — the REM-like
  recombination phase must ignore the cue. Competition
  between memories is a known moderator, so cueing should
  sharpen: competitors sharing the cued episode's words
  without the cue replay weaker, not merely leave the
  cued one stronger.
- Born, J. & Wilhelm, I. (2012), "System consolidation of
  memory during sleep", *Psychological Research*
  76:192-203, and Diekelmann, S. & Born, J. (2010),
  *Nature Reviews Neuroscience* 11:114-126 (carried from
  the 15:04 audit, re-verified in search results this
  round): active system consolidation is reactivation-
  driven, selective, and qualitatively transforming;
  Rasch et al. (2007) odour cueing helped only in slow-wave
  sleep, and wake reactivation can destabilise where sleep
  reactivation stabilises. Tononi & Cirelli's synaptic
  homeostasis / down-selection account (via Nere et al.
  2013) says the benefit can come from competitive
  down-selection raising signal-to-noise and extracting
  gist, sparing large stable synapses, rather than blanket
  strengthening. JagMind's existing downscale
  (1 - 0.04*exp(-weight)) already has that proportional
  shape; this round scales it by sleep dose.

## Gap found (audits 15:04/15:06/15:20, re-verified)

The base was genuinely strong: utility-weighted replay,
spacing gain, gist extraction, selective downscale,
faded-not-deleted provenance. Four gaps: (1) no
future-relevance selectivity in replay utility; (2)
`rem_recombinations` was literally the gist list aliased —
a decorative label, no distinct REM phase; (3) no targeted
reactivation — no cue could bias replay, and replay never
weakened competitors; (4) no sleep pressure — consolidation
downscaled unconditionally per call, and `POST /dream` is
keyless, so repeated external calls faded weak lived edges
~4% per call with no wake-learning gate.

## Mechanism implemented

- Sleep pressure / refractory: consolidation dose scales
  with new episodes since the last sleep (full dose at 12)
  and elapsed time (full dose at 20 hours). Dose below
  0.05 — no wake learning, no time — returns refractory:
  zero replay, zero downscale, edges untouched. Downscale
  magnitude scales with dose, so a one-episode nap fades
  almost nothing. State persisted in the state table
  (last sleep time, episode watermark, count).
- Future-relevance tag: prospective language in the
  episode's own text (tomorrow, deadline, exam, remember,
  will need, ...) plus its measured recall history, stored
  in a new additive `future_relevance` column, nudging
  replay utility by at most 0.10 of the remaining headroom.
- Targeted reactivation: `consolidate(cue_words=...)`;
  `Mind.dream` cues from its own unresolved open questions
  when no cue is given, and `/dream?cue=a,b` accepts an
  explicit cue. Cued episodes gain x1.30 replay;
  competitors sharing cued words without the cue gain
  x0.80. Counts reported in the response.
- REM recombination, now distinct: corroborated gist words
  from different replayed episodes, field-compatible, not
  already linked, paired as incubation candidates (top 6
  by corroboration), stored in state and fed into the
  mind's incubation pool so waking generation can test
  them. No edge is welded; the cue plays no part; source
  emotion tags are stripped, only gist words carry over.

## Paired-control evidence (tests/test_sleep_consolidation.py)

- Future-tagged vs neutral equal episodes: stability
  16.78 vs 16.20 after one sleep; tag persisted.
- Cued vs control vs competitor: 17.47 vs 16.20 vs 15.36.
- Refractory repeat: `refractory: true`, dose 0, edge
  weight bit-identical; a day later dose returns to 1.0.
- REM pairs are cross-episode, disjoint from gist links,
  and `edge_weight` for each pair is still None.

## Honest limits

The future-relevance effect is contested in humans and the
weight here is a design choice, not a measured human
constant. Cueing is word-identity, not a sensory cue bound
at encoding. REM recombination pairs gist words by
corroboration and field compatibility only — no dream
narrative, no emotional processing claim. Sleep pressure
counts episodes and hours, not homeostatic markers.
Strict grade unchanged ~60-63/100, human-like ~40%; this
round closes a real selectivity/refractory defect, it does
not move the rubric materially. Not 99; loop continues.
Next state: decision-making.
