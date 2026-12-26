# Loop 99, round 5 — semantic memory: graded typicality, cue validity, semantic control

Date: 2026-12-27. State in rotation: semantic memory (next:
procedural memory/habit). Files: `store.py`
(`Store.typicality`, `Store.compare_typicality`,
`Store.category_members`), `task_engine.py` (typicality and
comparison handling in `ask_question`),
`tests/test_semantic_memory.py`.

## Research (this round, verified sources)

- Rosch, E. & Mervis, C. B. (1975), "Family resemblances:
  Studies in the internal structure of categories",
  *Cognitive Psychology* 7(4), 573–605. Six experiments:
  members rated most prototypical are those with most
  attributes in common with other members of the category
  and least attributes in common with contrasting
  categories; prototypicality is a function of the total cue
  validity of an item's attributes. Family resemblance is
  offered as an alternative to criterial (defining) features:
  category membership is graded, not all-or-none. Engineering
  implication: typicality must be computed from feature
  overlap with fellow members, discounted by how much those
  features leak outside the category; a single defining
  feature ("bird has wings") cannot grade two members
  against each other.
- Lambon Ralph, M. A., Jefferies, E., Patterson, K. &
  Rogers, T. T. (2017), "The neural and computational bases
  of semantic cognition", *Nature Reviews Neuroscience*
  18(1), 42–55; and the controlled semantic cognition (CSC)
  tests that followed (e.g. *Cortex* 103, 100–116, 2018).
  Semantic cognition is two interacting systems:
  representation (a hub-and-spoke store where coherent,
  generalisable concepts are formed) and semantic control
  (a frontal/temporoparietal system that constrains how
  activation propagates, bringing weak but context-fitting
  aspects of knowledge to the fore instead of letting the
  dominant association win). Unfamiliar and exacting tasks
  intensify control–representation coupling. Engineering
  implication: representation and control are separate
  mechanisms; context must be able to amplify a weak fitting
  feature, and that amplification should be visible, not
  silently folded into the stored association.
- Hoffman, P., McClelland, J. L. & Lambon Ralph, M. A.
  (2018), "Concepts, control, and context: A connectionist
  account of normal and disordered semantic cognition",
  *Psychological Review* 125(3), 293–328,
  doi:10.1037/rev0000094. An implemented hub-and-spoke model
  with a context buffer and a controlled-retrieval mechanism
  providing top-down input to amplify weak semantic
  relationships; damaging representation vs control
  independently replicates the two patient syndromes.
  Engineering implication: the control signal is an input to
  retrieval, not a rewrite of the store — the same held
  features grade differently under different context, and
  both grades remain auditable.
- Collins, A. M. & Loftus, E. F. (1975), "A
  spreading-activation theory of semantic processing",
  *Psychological Review* 82(6), 407–428; Anderson, J. R.
  (1983), "A spreading activation theory of memory",
  *Journal of Verbal Learning and Verbal Behavior* 22(3),
  261–295 (the fan effect: activation divides among a
  concept's links, so a cue linked to many traces retrieves
  each more weakly). Engineering implication: raw neighbour
  count is not evidence of typicality; a hub feature held by
  everything discriminates nothing, which is the same
  discount cue validity applies from the category side.

## Gap found in JagMind

Live build 54e55ad, probed this round: "Which is a more
typical bird, a robin or a penguin, and why?" returned
`done` at confidence 0.63 on the single chain
bird--has-->wings, while its own text admitted "no held
chain joins bird to robin, penguin directly". A comparison
was headlined without comparing. The corpus record explains
why a naive fix would also lie: robin carries an isa link to
bird, penguin carries almost no held features at all, so
crowning robin would grade book-row count, not typicality.
There was no graded typicality, no cue-validity discount,
and no semantic-control signal anywhere in the loop; the
dominant association won by default.

## Mechanism implemented

In `store.py`, computed from held typed relations only:

1. `category_members` derives a category's members from
   held isa/kind rows.
2. `typicality(item, category, context)` grades family
   resemblance: the mean over the item's held features
   (has/has-part/capable/property/used-for/location and kin,
   including parts pointing at the item) of
   (share of other members holding the feature) x
   (cue validity: member holders / all holders). Shared and
   distinctive features are returned with their counts, so
   the grade is auditable feature by feature.
3. Semantic control: features fitting the supplied context
   receive an amplification bonus in retrieval and are
   reported in `context_amplified`; the stored relations
   are untouched, so the uncontextualised grade remains
   reproducible.
4. `compare_typicality` abstains unless every compared item
   has held membership evidence and at least two held
   features, at least four fellow members exist to resemble,
   and the margin is real (>= 0.05). Absence of features is
   reported as a gap in this mind's record, never as
   evidence of atypicality.

In `task_engine.ask_question`:

5. Typicality asks ("more typical X, A or B") are answered
   by `compare_typicality`: a verdict names the shared
   features and counts that produced it; an abstention
   names exactly which side's record is too thin and what
   record would settle it. The response gains an additive
   `typicality` field (API backward compatible).
6. General comparison gate: any "A or B" / "between A and
   B" ask whose chain never reaches both compared items is
   downgraded to honest `low_confidence` at confidence
   <= 0.1, however firm the one-sided chain. A fact about
   one side is not a comparison of the two.

## Evidence

`tests/test_semantic_memory.py`: family-resemblance verdict
sparrow 0.5476 over penguin 0.2778 (margin 0.2698) on a
held-feature fixture, cue validity for fly (held outside
the category) below feather, thin-record abstention naming
robin, semantic-control amplification raising the graded
score with the amplified feature reported, ask surface done
with verdict / low_confidence on the thin side, and the
general comparison gate holding. Live verification after
deploy is recorded in the goal progress log; the expected
live change is robin-vs-penguin moving from done 0.63 on
bird--has-->wings to honest low_confidence naming penguin's
thin held record, because the live corpus does not hold
the features a real typicality grade needs.

## What remains

Semantic memory is still thin where the corpus is thin:
penguin-grade items carry almost no held features, so
typicality abstains instead of grading — honest, but not
yet human-like knowledge. Feature records need to grow from
lived/sensed episodes (what a thing has, can do, where it
lives), typicality does not yet steer associate ranking in
task thinking, and there is no basic-level structure
(superordinate/basic/subordinate) or feature inheritance
audit beyond the existing isa inference. Next state in
rotation: procedural memory/habit.
