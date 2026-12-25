# Night cycle 1 — creativity: bisociation, remote association, incubation

Owner direction (Mohammad Ismail): human-level novel creation and
out-of-the-box thinking first; nothing template-based. This note
records the research the mechanism is built on, what was changed,
and the measured before/after on unseen tasks. Sources were
verified through web search result text on 2026-12-26; direct
page opening failed in the research tool, so citations below are
to the sources as returned by search, with URLs copied verbatim
from those results. No citation here is from memory.

## Research

### Bisociation (Koestler)

Arthur Koestler's *The Act of Creation* (1964) proposes that
creative acts share one pattern, "bisociation": a situation or
idea perceived simultaneously in two self-consistent but
habitually incompatible frames of reference ("matrices"), as
opposed to routine association within a single plane. The
previous independence of the combined components is itself a
measure of the achievement. Computational-creativity work
(Dubitzky et al., 2012) restates this as joining unrelated,
often conflicting information from two domains in a new way.

- https://en.wikipedia.org/wiki/The_Act_of_Creation
- https://www.themarginalian.org/2013/05/20/arthur-koestler-creativity-bisociation/
- https://pure.ulster.ac.uk/ws/files/11215574/BisociationKoestler.pdf

Design consequence: a candidate whose source field is the task's
own field is association, not bisociation, however strong its
arrow. Novelty must be measured as field distance, and the two
matrices must both be named in the candidate.

### Remote associates (Mednick)

Mednick (1962, *Psychological Review*) defined creative thinking
as forming associative elements into new combinations that meet
specific requirements or are useful; "the more mutually remote
the elements of the new combination, the more creative the
process or solution." Creative people were proposed to have
flatter associative hierarchies, reaching remote elements more
fluently. A later revisit (2013) found hierarchies did not differ
between low- and high-creative people, but creative people showed
higher associative fluency and more uncommon responses — access
matters more than storage shape.

- https://pmc.ncbi.nlm.nih.gov/articles/PMC3924568/
- https://onlinelibrary.wiley.com/doi/10.1002/jocb.35

Design consequence: remoteness alone is not creativity — the
combination must also meet the task's requirements. Hence scoring
is a product (novelty × groundedness × constraint respect), so a
remote word with no structure and a same-field arrow with no
distance both score near zero. And because access is the
bottleneck, the task path actively searches distant fields for
mechanism structure when the slate holds none, instead of waiting
for spreading activation to surface it.

### Conceptual blending (Fauconnier & Turner) and structure mapping (Gentner)

Blending theory (*The Way We Think*, 2002): two input spaces, a
generic space holding shared structure, selective projection into
a blend, and emergent structure present in neither input.
Gentner's structure-mapping theory (1983) says what transfers in
an analogy is relational structure, not object attributes, and
systematicity prefers relations embedded in a connected system
(causal chains) over isolated matches.

- https://sites.cc.gatech.edu/computing/classes/AY2018/cs8803cc_spring/research_papers/Fauconnier_Turner.pdf
- https://www.hf.uio.no/ilos/english/research/centre/lce/studies/digital-teaching-materials/conceptual-blending-or-conceptual-integration---text---saric-script.pdf
- https://archive.org/stream/crm_ai__dss/gentner1983a_djvu.txt

Design consequence: every bisociation/recombination candidate
carries a mechanism-shaped mapping — the source arrow
(`a --rel--> b`) and the target roles it lands on (object,
beneficiary, domain words) — and mechanism relations
(cause/block/require/use/capability/opposite) outrank placement
or property links in groundedness. Recombination requires two
inputs from different fields, not the two strongest words.

### Constraint relaxation

Insight research (Knoblich, Ohlsson and colleagues) treats
impasse as an over-constrained representation; resolution comes
from relaxing constraints and decomposing chunks, revising the
representation so dormant knowledge becomes usable. Dynamic
constraint-relaxation theory (Suzuki & Hiraki) models object,
relational and goal constraints weakening through failure.

- https://escholarship.org/content/qt5v08t49z/qt5v08t49z.pdf?t=sh6q3w
- https://gshi.si.aoyama.ac.jp/hiblog/wp-content/uploads/sites/3/2009/07/nagoya.pdf
- https://pubmed.ncbi.nlm.nih.gov/40930231/

Design consequence: stated walls are first-class data. Extraction
must be complete (access/audience walls, coordinated negations,
number-word durations), each wall is its own anchor group a
headline must name, and the constraint-relax skeleton's move
depends on the kind of wall — borrowing idle capacity answers a
money wall, not a blind/offline or shy-audience wall.

### Incubation (Wallas; Sio & Ormerod)

Wallas (*The Art of Thought*, 1926): preparation, incubation,
illumination, verification. Sio & Ormerod (2009, *Psychological
Bulletin* 135(1), 94–120, DOI 10.1037/a0014212) meta-analysed
incubation studies and found a positive incubation effect, with
divergent-thinking tasks benefiting more than linguistic/visual
insight tasks; longer preparation gave larger effects, and filling
the interval with high-demand work shrank the effect.

- https://psycnet.apa.org:443/doi/10.1037/a0014212
- https://www.themarginalian.org/2013/08/28/the-art-of-thought-graham-wallas-stages/

Design consequence: bisociation candidates that lose the two
slots but hold a real arrow are deferred (arrow, field, source,
born domain — no wording stored) and resurface only after at
least two intervening tasks, in a changed context, still distant
from the new task, with wording recomposed from the arrow
against the new domain/walls/beneficiary. Replay in the same
context is repetition, not incubation, and is refused.

### Divergent-thinking evaluation

Guilford/Torrance scoring separates fluency (count of relevant
ideas), flexibility (range of categories), originality (rarity)
and elaboration (detail). Fluency inflates the other indices, so
counts must be read per candidate, not as volume.

- https://en.wikipedia.org/wiki/Torrance_Tests_of_Creative_Thinking

Design consequence: the proof below counts candidates that are
simultaneously cross-field, mechanism-named and
constraint-respecting, plus distinct skeleton signatures — not
raw candidate volume.

## Mechanism implemented

In `deep_mind.py`:

- `_creativity()`: novelty (field distance from task fields;
  same-field 0.15, glue 0.45, distant 1.0) × groundedness
  (structure rank × evidence tier) × constraint respect (0 if an
  endpoint is a forbidden means; wall-answering relation 1.0;
  field prior 0.4). Candidates rank by product; skeleton fatigue
  divides the product of recently used source words so one arrow
  cannot head every task.
- Bisociation/recombination skeletons carry the compact
  `creativity` scores and mechanism-shaped `mapping`; mechanism
  text leads with its own arrow and names every stated wall.
- `incubated_skeleton()`: deferred candidates resurface as above.
- Constraint extraction: access walls (offline, blind, deaf,
  wheelchair), audience walls (shy, quiet, introverted, anxious,
  elderly), coordinated negations whole ("without discounts and
  paid ads", "without buying new books"), number-word durations
  ("in thirty minutes a week", "in two weeks"); new kinds
  `access`/`audience` with their own relax/failure moves.

In `task_engine.py`:

- Remote-association search: when the slate holds no cross-field
  mechanism structure, search graph nodes in distant fields for
  lived/corroborated mechanism arrows; found structure joins
  skeleton material only, never slate relevance.
- Incubation persistence: task counter, deferred pool (capped,
  deduped), recent-source fatigue, all in store state.
- Negated-means completeness: hyphenated "no-shows" is not a ban
  on shows; "no repeat customers" is a lack, not a ban on
  customers; transactional gerunds ban their object ("without
  buying new books" → books); coordinated modifiers ("discounts
  and paid ads" → ads).
- False-done gate: a headline must name domain coverage, every
  stated wall group, any stated quantity, and a mechanism (typed
  arrow or relation/outcome verb). Gate failure first tries
  repair — recompose with exactly the missing wall phrases and
  the best skeleton's arrow — then abstains. A labelled
  structural-prior relax text may not headline. A bisociation
  skeleton naming arrow+walls+domain may headline as a labelled
  hypothesis instead of abstaining beside held structure.
- Calibration: done sits above the abstention cap only when
  mechanism and walls are named; an unnamed done is capped below
  an honest abstention. Known-word ratio counts lexicon words, so
  ordinary domain vocabulary (bakery, bread, waste) no longer
  reads as nonsense while fnord/blorp still fail.
- Leakage guard: a foreign-event episode sharing two generic
  domain words cannot headline without deep overlap (≥3 domain
  words or the task object).

## Proof (same external ruler, before = main 55fe537, after = this branch)

Mind seeded with 20 generic lived episodes in distant fields
(rain/soil, fence/goats, practice/rhythm, …); none names a task
domain. 12 unseen varied tasks run sequentially on one mind, then
8 rubric probe types (blind/offline physics, shy/quiet birthday,
bakery, rate limiter, farm, tap, UPI offline, without-discounts
channel). Candidate = emitted idea skeleton. Cross-field = quoted
source word whose field is not a task field; mechanism-named =
relation word in candidate text with a non-prior structure source;
constraint-respecting = names the wall and never positively
proposes a forbidden means; false-done = done with no mechanism
named in idea or skeletons.

| set | cand | cross | mech | constr | all3 | distinct sigs | false-done | done |
|---|---|---|---|---|---|---|---|---|
| 12 tasks before | 9 | 1 | 2 | 4 | 0 | 8/9 | 1 | 1/12 |
| 12 tasks after | 37 | 27 | 29 | 27 | 17 | 19/37 | 0 | 12/12 |
| probes before | 2 | 0 | 0 | 2 | 0 | 2/2 | 0 | 0/8 |
| probes after | 24 | 18 | 17 | 21 | 13 | 16/24 | 0 | 8/8 |

Honest limits: the seeded lived pool is small, so the same few
arrows (fence/opposite, practice/cause, rain/cause) rotate across
tasks despite fatigue — distinct signatures 19/37 shows real but
incomplete diversity; a richer lived corpus widens this. Headlines
are labelled hypotheses at 0.42 when they rest on transferred
structure, not lived fact. Constraint-respecting is 27/37, not
37/37: inversion/relax skeletons under an abstention-free slate
still sometimes name only their own wall.
