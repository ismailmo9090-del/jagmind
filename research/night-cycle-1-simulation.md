# Night cycle 1B — episodic simulation, theory of mind, curiosity

Scope: `generation.py`, `mind.py`, `homeostasis.py` (+ tests).
Nothing template-based: every mechanism below composes its
output from the lived material, measured state and graph
geometry of that moment. No frames, no phrase lists; remove
the evidence and the clause built from it disappears.

## Research (verified sources)

### Episodic simulation / future thinking (Schacter)
The constructive episodic simulation hypothesis: episodic
memory is constructive rather than reproductive, and a key
function is simulating future episodes by flexibly extracting
and recombining elements of previous experiences; remembering
the past and imagining the future overlap in process.
- Schacter & Addis (2007), *The cognitive neuroscience of
  constructive memory: remembering the past and imagining the
  future*, Phil. Trans. R. Soc. B 362:773–786.
  https://pubmed.ncbi.nlm.nih.gov/17395575/
- Schacter (2016), *Remembering the past and imagining the
  future: identifying and enhancing the contribution of
  episodic memory*, Memory Studies 9(3):245–255 — future
  simulations are built on retrieved details of specific past
  experiences recombined into novel events.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC5289412/

### Theory of mind / mentalizing (Frith & Frith)
Mentalizing is understanding and predicting other people's
behaviour in terms of their mental states — beliefs and
desires that may differ from one's own and from reality;
behaviour is governed by the belief, not by reality.
- Frith & Frith (1999), *Interacting minds — a biological
  basis*, Science 286:1692–1695.
  https://iarchive.299792458.su/science/pdf/1999_v286_n5445/p5445_1692.pdf
- Gallagher & Frith (2003), *Functional imaging of 'theory
  of mind'*, Trends in Cognitive Sciences.
  https://www.researchgate.net/publication/10902889_Functional_imaging_of_%27Theory_of_Mind%27

### Curiosity / information gap (Loewenstein, Gruber)
Loewenstein: curiosity is a cognitively induced deprivation
arising from the perception of a gap in knowledge or
understanding. Gruber, Gelman & Ranganath: states of high
curiosity improve memory for the sought information and for
incidental material, via anticipatory midbrain–hippocampal
(dopaminergic) activity.
- Loewenstein (1994), *The psychology of curiosity: a review
  and reinterpretation*, Psychological Bulletin 116(1):75–98.
  https://psycnet.apa.org:443/doi/10.1037/0033-2909.116.1.75
- Gruber, Gelman & Ranganath (2014), *States of curiosity
  modulate hippocampus-dependent learning via the
  dopaminergic circuit*, Neuron 84(2):486–496.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC4252494/
  (record: https://pubmed.ncbi.nlm.nih.gov/25284006/)

### Play / exploration
Children's exploratory play is rational active learning:
they explore selectively when evidence is ambiguous, and
pedagogical demonstration narrows exploration and discovery.
- Bonawitz et al. (2011), *The double-edged sword of
  pedagogy: instruction limits spontaneous exploration and
  discovery*, Cognition 120(3):322–330.
  https://pubmed.ncbi.nlm.nih.gov/21216395/

### Narrative identity (McAdams)
Narrative identity is an internalized, evolving life story
integrating the reconstructed past and imagined future,
giving life unity and purpose; it synthesizes episodic
memories with envisioned goals.
- McAdams & McLean (2013), *Narrative identity*, Current
  Directions in Psychological Science 22(3):233–238.
  https://archive.org/download/wikipedia-scholarly-sources-corpus/10.1177%252F0951692898010004002.zip/10.1177%252F0963721413475622.pdf

## Mechanisms implemented

### Episodic simulation (`generation._imagine_cand`)
A future scene is recombined from fragments of two distinct
lived statement episodes (second fragment chosen for a real
graph bridge to the first, shared thread words, and episode-id
distance — the narrative span), steered by the pressing need's
word, plus one counterfactual branch: a graph neighbour of a
fragment word that neither fragment episode contained, with
its edge weight and lived/read status. The candidate and the
emitted thought carry `simulation: {label: "simulated",
lived: false, fragments: [{episode_id, source, words, gist}],
need, need_word, counterfactual, anchor,
narrative_span_episodes}`; evidence is prefixed
`[simulated, not lived]` and cites each fragment episode.
The chain is the subset/order of scene words whose consecutive
pair support (edge/episode) is strongest, keeping a word from
each fragment and the anchor first — recombination across a
real edge, not juxtaposition. An explicit seed anchors the
scene (`Mind.imagine(seed=...)`, anchored candidate filter,
gate retries reject a chain that drops the anchor).
Homeostasis steering: play → imagine, seek → imagine added
(exploratory simulation serves both).

### Theory of mind (`generation._person_model`, `_social_cand`)
A known person's model is read out of episodes lived with
them: want/belief clauses (the object words after a
want/believe verb in that episode's own wording, negation
marked), recurring words across their episodes, feeling tags,
trust/affection/interactions — every entry with its episode
id as provenance. The perspective word (first want, else
belief, else recurring) joins the social chain when it keeps
field company; model atoms headline the thought and the
final question is asked from inside the person's want/belief.
Evidence: `[person model: Name, episodes #…] wants: …;
beliefs: …`. Different lived episodes with the same person
produce a different model, chain and thought (test-proven).
Nothing is attributed without an episode behind it.

### Curiosity (`mind._open_question` / `_resolve_curiosity`)
Open questions carry an information-gain estimate
(0.45·predictor uncertainty + 0.30·novelty vs recent chains
+ 0.25·coherence gap) and are ranked by it; opening a gap
lowers seek satisfaction in proportion to the gain
(deprivation). Resolution happens on sense: `observe()`
checks sensed words against the highest-gain question they
touch (prediction hit ≥ 0.34 and a chain word present), and
the periodic explore-tick sense forces resolution of the
top-ranked question. Belief update: chain links move by
0.12·(2·hit−1) via `adjust_link` with the resolution as
evidence; seek is restored in proportion to the gain closed.
Resolution records (`hit`, `error`, `link_delta`, evidence,
tick) persist on the question and in `curiosity_log`;
`status()` exposes ranked open questions with gains.

### Live-rubric defect fixes in scope
- Feelings: the trajectory clause is composed from trajectory
  geometry — window starts at the last turning point/run, and
  the dominant feature (oscillation band position, reversal,
  plateau, acceleration, runner coupling only when comparable
  or opposed, steady-run shape) decides construction. The
  fixed-span "points since N moments ago" and "unmoved beside
  it" frames are gone (0/240 sampled).
- Hub/none atoms: "a hub of N" and "is none of them" removed;
  hub and absence clauses compose from degree ratio vs the
  other end, field crossing, weight band, lived/read, visits,
  shared-neighbour scan counts.
- Imagine seed: `imagine(seed="river")` anchors every
  returned chain (5/5 in probe and test); the imagine surface
  also bids for the imagine method. Note: `api.py` currently
  calls `mind.imagine()` without passing its `seed` parameter
  — outside this branch's file scope, flagged for merge.
- Chain/text faithfulness: `_compose` guarantees every chain
  node (not only endpoints) is named, adding a clause built
  from the missing nodes' position/field/degree/steps;
  competition and fallback replacements re-check via
  `ensure_chain_named`; empty silent text carries no chain.

## Measured (this branch, seeded probes)
- Feelings: 240 varied-trajectory samples, 150 distinct
  skeletons, top skeleton share 0.033; banned frames 0/240.
  Bench surface sample (112 systematic states): 95 distinct,
  max share 0.0179 (top count 2) — under the 0.02 bar.
- Thoughts: 60 own/imagine/wander samples, 60 distinct
  skeletons, top share 0.017; "is none of them" 0,
  "a hub of" 0; chain nodes missing from text 0/60.
  Bench surfaces: tick 0.0099, own 0.0083, imagine 0.0167,
  think 0.0083, task 0.0098, ask 0.0198 max skeleton share.
- Full `test_mind.py` passes (ALL OK), including the new
  night-cycle-1B block.
- Simulation probe: fragments from episodes #3/#4, branch
  `joy` beside `play` at 1.20 absent from both fragments,
  coherence 0.547, evidence `[simulated, not lived] …`.
- Person model: wants `mornings` vs `markets` from different
  episodes → different chains and thoughts, provenance #1.
- Curiosity: gain 0.45 (rain–crops, coherence gap) ranked
  above a settled repeated question; resolving observation
  hit 1.0, link delta +0.12, seek restored.

## Honest limits
- Want/belief extraction is verb-clause reading, not deep
  mental-state inference; a want stated without a want/belief
  verb is missed, and pronoun-only attribution relies on the
  episode's person field.
- Simulation fragments are word-level recombination of two
  episodes, not a rendered scene; the counterfactual branch
  is one graph step, not a simulated outcome tree.
- Information gain is an estimate from uncertainty/novelty/
  coherence, not a true expected entropy reduction; sensed
  resolution scores word overlap, not semantic confirmation.
- `api.py` seed pass-through still needed (see above).
