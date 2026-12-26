# Loop 99, round 1 — perception / sensing: reliability-weighted cue integration

Date: 2026-12-27. State in rotation: perception/sensing (next:
attention/salience). Files: `mind.py`, `store.py`,
`tests/test_perception_corroboration.py`.

## Research (this round, verified sources)

- Ernst & Banks (2002), "Humans integrate visual and haptic
  information in a statistically optimal fashion", *Nature*
  415, 429–433, doi:10.1038/415429a
  (https://www.nature.com/articles/415429a;
  https://pubmed.ncbi.nlm.nih.gov/11807554/). Measured visual
  and haptic estimation variances first, built a
  maximum-likelihood integrator from them, and it behaved very
  similarly to humans: the more reliable cue dominates, and
  dominance flips when the other cue's variance is lower.
  Mechanism, not a feature name: weight by inverse variance,
  combined estimate variance below either cue alone.
- Lao-Rodríguez, Cacciato-Salcedo & Malmierca (2026), "The
  predictive processing embodied in brain conditions: the role
  of precision", *Frontiers in Psychology* 17:1887747,
  doi:10.3389/fpsyg.2026.1887747
  (https://pmc.ncbi.nlm.nih.gov/articles/PMC13438101/).
  Predictive coding's explanatory power depends on precision
  weighting — estimating the reliability of sensory,
  interoceptive and contextual signals; maladaptive precision
  allocation distorts salience and inference. Engineering
  implication (labelled as such): a prediction error should
  teach in proportion to estimated signal reliability, and
  that estimate must itself be learned, not assumed perfect.

## Gap found in JagMind (measured)

`observe()` already precision-weighted its learning rate, but
precision was `known_ratio * request factor`, and known_ratio
is 1.0 for ordinary English (lexicon words count as known).
So a single sensed channel routinely entered at precision
1.0 — a noiseless channel, which no human sense is — and the
same content arriving through a second independent channel
changed nothing. Repetition and corroboration were
indistinguishable to the learning rate.

Live probe before the fix (build 015ef71): /status and
/feelings 200, keyless /episodes and /recall 401 (gate
intact); bakery-waste ask honestly low_confidence; a
perception question ("how does a person combine what they see
and feel…") returned done 0.72 headlining a desires+isa chain
("Person wants a right; and that kind is right is a hand") —
recorded as a remaining defect for a reasoning round, not
fixed here.

## Mechanism implemented

In the one thinking loop (`Mind.observe`, feeding link and
sequence learning rates):

1. `Store.corroborating_sources(words, exclude_source)` scans
   the newest 300 episodes for other, non-request sources
   whose stored words overlap this content by at least 2 words
   and at least 30% of the smaller set. Same-source repetition
   never counts; a request never corroborates.
2. A single channel caps precision at a source ceiling
   (0.85 base). The ceiling rises toward 0.95 only with
   persisted credits a source earns when independent channels
   later corroborate its content
   (`source_corroboration_credits` in store state).
3. Each corroborating source (up to 3) moves precision toward
   1 by a 0.7 factor on the remaining gap — variance
   reduction from independent cues, bounded, never past 1.
4. Additive API field only: `corroboration {sources,
   independent, source_ceiling}` on the observe result.

## Evidence

Fresh-store probe: same-source repeat precision 0.85 with
independent=0; same content via a second source precision
0.895 with sources=["news"]; after that credit the original
source's ceiling rose 0.85 -> 0.8681. Request-sourced content
corroborated nothing. Asserted in
`tests/test_perception_corroboration.py`.

## Honest limits

Overlap is word-level, not semantic; two channels copying one
wire story would count as independent (provenance roots are
not tracked for sensed items); the 300-episode window can miss
old corroboration; ceiling constants are engineering choices
informed by, not measured from, the cited work. This closes
one perception gap; it does not make perception human-like.
