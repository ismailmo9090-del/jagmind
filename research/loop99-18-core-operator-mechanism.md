# Loop 99, round 18 — core generation: operator mechanisms

Date: 2026-12-27. Owner order 16:59 IST: core generation
(grounded mechanism + imagination seed fidelity + latency)
before state rotation; 17:13 IST: no ML component, build it
the cognitive-mechanism way. Template ban and no-LLM-inside
ban both stand.

## The gap

Live probes 2026-12-27: grounded tasks returned honest
low_confidence with empty candidates, or a hypothesis
splicing associates; an imagination premise (books whispering
in a library) abstained. The candidate material was only the
associate slate: task quantities, capacities, categories and
deadlines were parsed for gates but never composed into a
mechanism. 340 kg with a 60 kg cart never became 6 loads.

## Research

- Newell, Shaw & Simon, GPS / Human Problem Solving (1972):
  means-ends analysis — represent current vs goal state,
  detect the binding difference, select an operator known to
  reduce that difference; unmet preconditions become
  subgoals. Search is controlled by the difference, not by
  free association.
- Gero (1990) Function-Behaviour-Structure: never jump from
  function to a named structure; the expected-behaviour
  layer is where mechanisms live and evaluation can bite.
- Duncker (1945) functional fixedness: resources must be
  re-described by properties before their mechanism use is
  visible.
- Pearl's intervention discipline: a mechanism claim carries
  lever, outcome variable, direction and an observable check.
- Leslie / Weisberg & Gopnik (2013): pretend/imagination is
  decoupled counterfactual simulation; the premise frame
  must be kept exact while consequences are followed.

## Mechanism implemented

`deep_mind.operator_candidates(task, root, words,
associations)`: parses quantities/units/categories/deadlines
from the task itself and composes candidates only when an
operator's preconditions are stated: batch-by-capacity
(ceil trips, final load), split-by-category (remainder
derived), rate-and-reorder, deadline-sequencing (required
rate), externalise-memory (remember + people, forbidden
digital means respected), token-claim (queue + people),
counterfactual-premise (imagine-if subject/act/setting kept
exact, consequence followed). Each candidate carries derived
numbers, an observable check, and a wall check against stated
constraints; a candidate violating a stated wall is dropped.
Ranking is precondition completeness — a cognitive score, no
ML, no learned weights. In `task_engine`, an operator
outranks a labelled hypothesis/empty synthesis and is the
fallback when synthesis fails the anchor gate; it must still
pass the same anchor/candidate gates. No operator stated =
no candidate invented; nonsense still abstains.

## Evidence

tests/test_operator_mechanism.py: batch trips/final load
derived; tea-stall memory done without the forbidden app;
library premise kept exact; clinic remainder derived;
nonsense low_confidence. Local task latency on these probes
~0.0-0.1s on a fresh store (live latency still to verify on
the deployed build; the full pipeline around the operator
remains the latency cost).

## Honest limits

Operator set is small (7 moves); tasks whose difference is
not quantity/category/rate/deadline/memory/queue/premise
still abstain or fall back to skeletons. Wording follows each
operator's arithmetic and the task's roles, but anchor
weaving ("For the farmer, tomatoes, cart in this task:") is
scaffolding that should disappear as composition improves.
Grade unchanged ~60-63/100 until live core probes + bench +
blind eval move.
