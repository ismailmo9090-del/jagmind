# Template Purge — Original Thinking Only

Owner rule (2026-12-25, reaffirmed): the human mind does not think
template-based; it thinks new things and builds itself, not on a template
someone told it. JagMind must contain only its own original thinking.
Anything template-based is removed.

## Definition used (strict)

A template is any of: a fixed sentence frame with slots filled; a canned
phrase, head or tail; a construction where different evidence produces the
same sentence skeleton; a list of pre-written lines rotated. Method labels
that guide search (analogy, cause, warning, question, inversion, blend) are
allowed; the wording must compose from the evidence, state and content of
that moment. Synonym rotation and bigger phrase lists are still templates.

## What was found and removed

Measured before the purge (bench surfaces, 100+ samples each): task headline
frame share 0.578, ask 0.139, feelings 0.107, imagine/think 0.025 each;
canned phrases across surfaces — the "neighbours … remains untested" frame
166, "unwalked" 153, "perhaps through" 41, "nothing in memory honestly
joins" 24, "it serves people" 24, "evidence, not hope" 14.

Removed by surface:

- **Thoughts (own/imagine/think/sentence-dive/inner-speech):** all fallback
  openings, questions, plan/warning/cause/analogy constructions, silent-form
  sentences, belief-revision frames, recall/social/imagine/inversion/
  skeleton clause lists, "it serves {who}", fixed connectors and
  consequences. Replaced by an evidence-atom composer: salience-scored facts
  of the moment (relation type and direction, weight, lived/read status and
  transition point, field crossings and their position, route shape, episode
  gist and companions, person trust, fatigue, coherence gap) decide which
  clauses exist, their order and their shape. Provenance grammar: the method
  that gathered the evidence (walk, blend, seek, inversion, recall, social,
  imagine) reserves headline slots for the evidence it actually gathered, so
  the same chain with different evidence composes a different structure.
- **Task (new_idea, skeletons, perspectives, counterfactual, curiosity,
  warnings, problem root):** canned synthesis heads, 24 hypothesis falsifier
  sentences, field-frame sentences, perspective wants/fears/objection lines,
  curiosity rotation lists, warning tails, "Nothing in memory names a wall",
  "evidence, not hope … it serves people", feelings_deep tone/wants/fears,
  association why labels ("bridged to…", "lit via…"). Composed from episode
  connectives, relation direction, action class, wall kind, beneficiary,
  computed counterfactual delta/path, gap profile (held/unheld words,
  associates lit, evidence counts, missing relationship).
- **Feelings:** 7x5 band phrase lists and appraisal/activity lines removed.
  Expression composes from measured relations: deficit gaps and ratios,
  concentration, trajectory, appraisal congruence, served count, focus and
  activity fit; clause shape follows the relation class.
- **Ask/report/life-story/inner-speech/senses/dashboard text:** composed
  from retrieved evidence mix, fact ids, episode metadata, goal/chain
  overlap, weather relations. Static API protocol documentation and UI
  chrome labels remain — they are documentation, not mind thought.

## Acceptance gate (in test_mind.py, measured in bench.py)

- Per-surface frame share (normalized skeleton: content words slotted,
  function and relation words kept) at most 0.02 on tick, own, imagine,
  think, task, ask and feelings surfaces, 100+ samples each.
- Seven known canned phrases: zero across all surfaces.
- Same chain, ten different-evidence variants: pairwise different skeletons.
- Twenty-four different tasks: no shared headline skeleton, none empty.

After the purge all surfaces measure at most 0.0198, canned phrases zero,
same-chain 10/10, different tasks 24/24.

## Honest residue

Grammar itself remains: interrogative shape, relation verbs, provenance tags
the emit gate parses, the exact unsupported-language message, method labels.
Identical evidence structure can legitimately compose a similar skeleton;
that is composition from the same facts, not rotation. Thoughts and
low-confidence headlines are longer than before because they name the actual
evidence and gap state instead of a canned line.
