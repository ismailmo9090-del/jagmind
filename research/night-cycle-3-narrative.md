# Night cycle 3A — Narrative identity + play/exploration

Branch `night3/a-narrative`, base `3e738d0`. Files touched only:
`mind.py`, `generation.py`, `homeostasis.py`, this document, and
`test_night3_narrative.py`. Nothing template-based: no fixed frame
with nouns swapped in anywhere in the new surfaces — headings are a
cluster's own recurring words, story lines are verbatim stored
episodes, claims are counts over named episode ids, and play
chooses by measured novelty/rarity/uncertainty at each step.

## Research (verified sources)

### Narrative identity and life-story coherence

- McAdams & McLean (2013), "Narrative Identity", *Current
  Directions in Psychological Science* 22(3), 233–238. Narrative
  identity is "a person's internalized and evolving life story,
  integrating the reconstructed past and imagined future to
  provide life with some degree of unity and purpose."
  https://www.psychologicalscience.org/journals/current-directions/0963721413475622/
  (DOI 10.1177/0963721413475622)
- Habermas & Bluck (2000), "Getting a life: The emergence of the
  life story in adolescence", *Psychological Bulletin* 126(5),
  748–769. Life narratives and autobiographical reasoning are
  delineated by four types of global coherence: temporal,
  biographical, causal, and thematic.
  https://pubmed.ncbi.nlm.nih.gov/10989622/
  (DOI 10.1037/0033-2909.126.5.748)

Design consequence: identity is not a trait list asserted about
the mind; it is an organisation of its actual episodes over time.
So the surface composes chapters from episode clusters, scores
turning points from measured change, reports the coherence
dimensions this store can honestly score (thematic overlap,
causal linkage as shared-vocabulary succession, temporal order),
and refuses identity claims that episode provenance cannot carry.
Biographical/cultural-script coherence is deliberately *not*
claimed: this mind has no cultural life script to fit, and
inventing one would be exactly the ungrounded narration the
mechanism exists to prevent.

### Play, exploration, intrinsic motivation

- Schulz & Bonawitz (2007), "Serious fun: Preschoolers engage in
  more exploratory play when evidence is confounded",
  *Developmental Psychology* 43(4), 1045–1050. Preschoolers
  distinguish confounded from unconfounded evidence, preferentially
  explore the confounded toy over a novel one, and spontaneously
  disambiguate the variables in free play — exploration follows
  the quality of the evidence, not novelty alone.
  https://psycnet.apa.org/doi/10.1037/0012-1649.43.4.1045
- Bonawitz, Shafto, Gweon, Goodman, Spelke & Schulz (2011), "The
  double-edged sword of pedagogy", *Cognition* 120(3), 322–330.
  Direct instruction promotes efficient learning of the taught
  function but children then explore less and discover fewer of
  the toy's other functions: directed paths discover less.
  https://pubmed.ncbi.nlm.nih.gov/21216395/
  (open copy: https://pmc.ncbi.nlm.nih.gov/articles/PMC3369499/)
- Intrinsic motivation / curiosity: intrinsic motivation is the
  spontaneous tendency "to seek out novelty and challenges, to
  extend and exercise one's capacity, to explore, and to learn"
  (Ryan & Deci, quoted in Di Domenico & Ryan 2017); Loewenstein's
  (1994) information-gap hypothesis: curiosity arises from a
  perceived gap between what one knows and wants to know, and
  closing it is itself rewarding.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC5364176/

Design consequence: play is undirected (no seed/goal pressure,
Bonawitz), is drawn to unresolved material — predictor
uncertainty as the confounded-evidence signal — as well as to
novelty (Schulz & Bonawitz), carries no emit requirement, and is
paid only in intrinsic reward proportional to novelty actually
met. A discovery opens a measured information gap in the existing
curiosity system (Loewenstein), which lowers `seek` until sensed
evidence closes it; play itself does not pay `seek`, so reward
cannot be farmed by revisiting the familiar.

## Mechanism

### Life story (`generation.compose_life_story`, `Mind.life_story`)

- Input: stored episodes in recorded ts/id order. Request/ask
  episodes (`agent-task`, `agent-ask`) are the asker's words, not
  this mind's life: excluded, with the excluded count named.
- Turning-point score per episode, from measured change only:
  `0.55·lexical surprise` (1 − max Jaccard against the prior 12
  episodes) `+ 0.25·need-emotion change` (the emotion recorded
  with the episode vs its predecessor) `+ 0.10·source change
  + 0.10·person change`. Components are returned per point.
- Chapters: sequential clustering — a break where turning score
  ≥ 0.62, or where vocabulary overlap with the running chapter is
  < 0.08 with turning ≥ 0.45. Headings are the cluster's own
  recurring words; each chapter lists episode ids, verbatim
  episodes, sources, people, emotion counts, and its strongest
  turning point (≥ 0.62) if any.
- Identity claims only with provenance: a theme word recurring in
  ≥ 3 episodes across ≥ 2 chapters or sources; a person or
  need-emotion in ≥ 3 episodes (a need-emotion recorded on > 80%
  of episodes is a tagging constant, not a claim). Every claim
  lists its supporting episode ids. No claim, no trait language,
  below threshold — thin lives return `low_confidence`.
- Contradictions are named, never smoothed: (a) shared vocabulary
  affirmed in one episode and negated in another; (b) one theme
  word lived under opposed need-emotions (e.g. curiosity vs
  caution). Both sides' episode ids and texts are returned.
- Coherence measured, not asserted: thematic = mean within-chapter
  vocabulary overlap; causal linkage = share of episodes sharing
  a word with their predecessor; temporal = recorded order.
- Every `story_lines` entry is a verbatim stored episode text.
  Nothing narrated was not lived.

Note: an owner-gated `/life-story` route already exists in
`api.py` (outside this branch's allowed files) returning a flat
episode list; `Mind.life_story()` is the composed surface a
future wiring can point that route at. Not changed here.

### Play (`Mind.play_tick`, `Homeostasis.exploration_reward`)

- `play_tick(steps, seed=None)`: undirected walk over real graph
  neighbours. Next-node score = `0.45·node novelty
  + 0.35/(1+visits) + 0.30·predictor uncertainty`, minus penalties
  for nodes already played with this session (0.9) or ever (0.45),
  plus small rng noise. Dead ends jump to a least-visited random
  node, recorded as a jump (`from: None`), never as a fake link.
- No emit pressure: nothing is emitted, no thought or episode is
  saved. Writes are node visits, persisted play-visited set
  (capped), the intrinsic reward, and curiosity gaps.
- Intrinsic reward (`homeostasis.exploration_reward`):
  `novel_share · (0.45 + 0.55·mean uncertainty)`, paid into `play`
  (and a little `calm`) through the existing diminishing-returns
  `adjust`; before/after values returned for audit.
- Discoveries (novel node with uncertainty ≥ 0.5 or novelty ≥ 0.7,
  max 2/session) open curiosity questions through the existing
  `_open_question`, so they rank by information gain and lower
  `seek` until verified by sensed evidence.
- In-loop integration: an `imagine` tick with no directed
  seed/goal first plays 3 steps (`PLAY` phase, additive `play`
  field in the tick return); discoveries seed the thought that
  follows, so play changes what is thought next. `status()` gains
  an additive `play` summary.

## Proof (`test_night3_narrative.py`, all passing)

Life story on 12 lived episodes + 1 ask episode:

- 4 chapters partitioning the 12 lived episode ids exactly once,
  in order: `[1,2,3] [4,5,6] [7,8,9] [10,11,12]`, headings from
  each cluster's own words (e.g. `crops · farmers · fields ·
  helps · rain`); the ask episode excluded and counted.
- Every story line byte-identical to its stored episode text —
  zero invented events (asserted per line).
- 6 identity claims, each with ≥ 3 supporting episode ids, theme
  subjects verified present in every cited episode's text.
- 2 negation contradictions named (episodes 4/6 and 5/6 over
  `children · music`); 5 turning points ≥ 0.62 with components;
  coherence thematic 0.179, causal linkage 0.818.
- Empty life → `low_confidence`, no chapters/claims; single
  episode → no identity claims.

Play vs no-play, matched 12-step budget, identical builds:

- Play path distinct nodes **11/12**, novel nodes **11**;
  greedy strongest-link (no-play) walk distinct **4/12**
  (`rain→helps→crops→grow→crops→grow…`).
- Play emitted nothing and saved no thought/episode (counts
  asserted unchanged); intrinsic reward 0.747, `play` need rose;
  2 discoveries opened curiosity gaps; a second session from the
  same seed found fewer novel nodes (10 < 11) as familiarity grew.
- In-loop: 4 of 8 ticks with `play` need pressed ran the `PLAY`
  phase and logged sessions; `status()["play"]` reports them.

## Honest limits

- Episode emotion tags in practice sit at `curiosity` for long
  stretches (top-deficit tagging), so need-emotion change rarely
  fires as a turning component today; it is measured and reported
  as-is rather than synthesised. The >80% guard keeps that
  constant out of identity claims.
- Lexical surprise is a proxy for prediction surprise at episode
  granularity; per-episode surprise is not stored, and inventing
  it retrospectively would break grounding.
- Predictor uncertainty stands in for confounded evidence; it is
  the closest measured signal in this store, not a causal
  confound detector.
