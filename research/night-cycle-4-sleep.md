# Night cycle 4B — sleep consolidation, forgetting, prediction

Branch `night4/b-sleep` from main `bda1f8d`. Files: `store.py`,
`mind.py`, `generation.py`, `tests/test_night4_sleep.py`.
Nothing template-based: every number below is computed from the
episode's own evidence (corroboration across distinct lived
episodes, source quality, typed relations, field coherence, lived
outcome, age, prediction error). No wording is generated from a
frame; the only new sentence surface is the honest faded-recall
answer, assembled from the faded row's own source field.

## What was broken (measured on bda1f8d)

Probe: 3 corroborated lived episodes and 2 junk episodes (one
request ingredient list, one stray), all 20 days old, equal
initial link weight 0.8.

- Before sleep, useful and junk recall scored identically
  (2.278 vs 2.278) — recall had no notion of usefulness.
- After 10 dreams junk links were *amplified*: kettle–banana
  0.8 → 5.47; after 50 dreams → 80.09 (useful reservoir–water
  96.43). Replay gain grew with replay count
  (`rc * recency * 0.1`), so sleep was a runaway amplifier for
  whatever it replayed, junk included.
- "REM recombination" welded arbitrary pairs with no evidence:
  rain–zebra, fills–kettle, reservoir–purple at weight 0.2,
  growing every dream.
- Downscaling was uniform (×0.97 for every lived edge) and
  pruning *deleted* edges below 0.08, destroying provenance.
- Prediction error raised the learning rate monotonically
  (`.4 + .6*surprise`) regardless of signal reliability, so
  low-precision noise welded as hard as grounded surprise, and
  exact repetition still learned at 0.4.

## Research

### Sleep consolidation / synaptic homeostasis
Tononi & Cirelli's synaptic homeostasis hypothesis: wake learning
strengthens connections, raising energy cost and lowering
signal-to-noise; sleep renormalises net synaptic strength, and
activity-dependent down-selection consolidates/integrates memory
rather than merely preserving it.
https://www.cell.com/neuron/fulltext/S0896-6273(13)01186-0

Diekelmann & Born (2010): sleep optimises consolidation of newly
acquired information; slow-wave sleep reactivates and
redistributes hippocampus-dependent memories, REM favours
synaptic consolidation. Consolidation changes representations
qualitatively, not just quantitatively.
https://psycnet.apa.org/record/2010-24908-005

Mechanism taken: selective downscaling (weak lived edges lose
~4%/sleep, strong edges ~0), renormalisation above a soft cap
(weight 8, excess halved per sleep), and replay weighted by
measured utility — down-selection, not uniform decay.

### Forgetting curve
Murre & Dros (2015) replicated Ebbinghaus's savings curve over
20 min–31 days (savings 0.582 at 20 min → 0.211 at 31 days in
the original data); the exact functional form (power vs
exponential vs logarithmic) remains contested, and there is a
probable upward jump at the 24 h point, consistent with sleep
consolidation.
https://pmc.ncbi.nlm.nih.gov/articles/PMC4492928/

Mechanism taken: per-episode retrievability
`R = exp(-age_days / stability)`, where stability is the
episode's own time-constant. Encoding sets it (lived declarative
≈12 days, request ingredient list ≈2–4 days, emotional tag +3);
sleep/replay grows it for useful material, so the same age
forgets junk and keeps what earned replay. The exponential is a
modelling choice, not a claim that the human curve is exactly
exponential.

### Gist vs verbatim (fuzzy-trace theory)
Reyna & Brainerd: verbatim (literal surface) and gist (meaning)
traces are encoded in parallel and dissociate — gist supports
reasoning and outlasts verbatim detail, which also explains
meaning-consistent false memories.
https://pmc.ncbi.nlm.nih.gov/articles/PMC4815269/
https://pmc.ncbi.nlm.nih.gov/articles/PMC4268540/

Mechanism taken: gist words are extracted in sleep as the words
an episode shares with other lived episodes (request lists
corroborate nothing), stored on the episode, their links
strengthened, and gist retrievability decays on a ~3× slower
clock. A faded episode's verbatim text is never quoted again
(`generation.episode_gist` returns ""), while its gist may still
steer recall — and the false-memory risk is bounded by only
extracting gist from lived corroboration, never inventing pairs.

### Memory reconsolidation
Kida (2020) review: retrieval destabilises a consolidated memory;
it must be restabilised, and destabilisation has boundary
conditions (retrieval duration, memory strength/age, and
prediction error). Retrieval is therefore an updating event,
not playback.
https://pmc.ncbi.nlm.nih.gov/articles/PMC7167366/

Mechanism taken: `Store.reconsolidate(episode_id, pe)` with an
inverted-U gain `4·pe·(1-pe)` — exact recall (pe≈0) teaches
~nothing, a partial mismatch (pe≈0.5) restabilises strongest
(stability ×(1+0.6·gain·utility)), a near-total mismatch
(pe≈1) does not overwrite a memory it is not about. A faded
trace can revive only through such an update. `Mind.recall`
feeds it the query/episode mismatch.

### Predictive processing / precision
Friston: perception, action and learning minimise prediction
error (surprise) under a hierarchical generative model; error
signals are precision-weighted — a large error assigned low
precision should not drive learning.
https://pmc.ncbi.nlm.nih.gov/articles/PMC2660582/
https://pmc.ncbi.nlm.nih.gov/articles/PMC3361132/

Mechanism taken: in `Mind.observe`, precision is measured from
grounding (known-word ratio), source coherence and
lived-vs-request evidence; learning rate is an inverted-U over
the precision-adjusted prediction error, scaled by precision.
High error at low precision opens a curiosity target (the
uncertain words) instead of welding noise in as fact.

## Mechanism summary

- `store.py`: additive columns (episodes: stability, utility,
  gist_words, faded, recalls, last_access; edges: faded).
  Legacy rows derive a conservative stability from replay count
  so nothing fades merely because the code deployed.
  `consolidate(now=None)`: bounded corroboration scan (≤1000
  episodes, request sources excluded), utility =
  0.50·corroboration + 0.20·source-scale + 0.10·relations +
  0.10·field-coherence + 0.10·outcome; replay gain =
  utility² × spacing (1−R; first consolidation floored at 0.3),
  link delta diminishing in current weight; aged low-utility
  episodes are not rehearsed back to freshness; weak
  unretrievable episodes/edges are *faded* (flagged, excluded
  from neighbours/recall/graph/embeddings, row + provenance
  kept, revivable by relearning/reconsolidation). Arbitrary REM
  welding removed; `rem_recombinations` now reports the earned
  gist links for API compatibility.
- `mind.py`: precision-weighted prediction-error learning rate
  in `observe` (exposed as prediction_error/precision/
  learning_rate/curiosity_open), reconsolidation on recall,
  honest faded-recall answer (names the source, refuses to
  invent details), `dream(now=None)` for simulated nights.
- `generation.py`: `episode_gist()` — faded verbatim is never
  quoted on any thought surface (11 call sites).

## Measured after (tests/test_night4_sleep.py)

- Recall before sleep: useful 1.4183, junk 1.4183 (equal).
  After 10 sleeps: useful 3.0, junk 1.4183; request junk faded
  out of recall, provenance row intact, gist =
  [rain, water, reservoir, village], utility 0.45.
- No rain–zebra / fills–kettle edge exists after sleep.
- Equal-weight links after 10 sleeps: fills–reservoir 0.690 vs
  kettle–banana 0.659, and junk keeps decaying (0.227 at 50
  sleeps in the probe) while reservoir–water stays ~3.0.
  A forced 96-weight link renormalises to 8.02 in 12 sleeps.
- Decay curves R(age): useful S=12 → [1.0, 0.558, 0.082,
  0.0006] at 0/7/30/90 days; junk S=3.5 → [1.0, 0.135, 0.0002,
  0.0]; gist S=36 → [1.0, 0.823, 0.435, 0.082].
- Weak edge (0.1) fades after 30 sleeps: out of neighbours,
  `previous_evidence` records why, relearning revives it.
- Reconsolidation gains: pe 0 → 0.0, pe 1 → 0.0, pe 0.5 → 1.0;
  stability 14.37 → 18.24 days.
- Learning rates: grounded new fact 0.965, exact repetition
  0.12, request junk 0.240 (precision 0.269) with a curiosity
  target opened on its uncertain words.
- Faded recall answer: "A faded trace from agent-task once
  carried that, but its details are no longer retrievable; I
  will not invent them."

Regression: `tests/test_night3_narrative.py` still passes
(with `PYTHONPATH=.`; its own sys.path insert points at tests/,
pre-existing).

## Honest limits

- Utility weights and time-constants are engineering choices
  informed by the research, not neuroscience constants; the
  corroboration scan is bounded to the newest 1000 episodes, so
  very old corroboration can be under-counted at corpus scale.
- "Sleep" is still one consolidation pass per dream tick, not a
  circadian process; spacing is measured in days against
  stability, which is the part that matters for forgetting.
- Fading is retrievability loss, not erasure: rows remain in
  the database by design (provenance). It is not a deletion or
  privacy mechanism.
- Gist here is word-level corroboration, not semantic
  abstraction; it cannot yet summarise a meaning none of the
  episodes stated.
- Precision is a proxy (grounding/coherence/source), not a
  learned reliability model per source.
