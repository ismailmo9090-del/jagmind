# JagMind Generation Quality — Research Brief

**Departments:** Arham (Research) + Ayaan (Creative & Imagination)
**Owner:** Mohammad Ismail
**Date:** 2026-12-30
**Repo inspected read-only:** `~/workspace/jagmind` at HEAD `bd85f93`
**Status:** Research and design only. No repo code was edited. No LLM, ML model, or
word-template mechanism is proposed as the generator.

## Executive verdict

JagMind's present problem is not mainly that a post-generation "salad gate" is too
weak. The deeper problem is that the main seeded-composition path does not yet
perform the operation that the analogy literature calls mapping:

1. It parses source clauses into flat subject–verb–object triples.
2. It reduces the target mostly to an ordered list of noun candidates.
3. It assigns source entities to target entities greedily, largely by coarse noun
   class, task order, and same-stem bonus.
4. It projects up to three source propositions after replacing source-specific
   verbs and unmapped entities with generic class verbs and generic nouns.
5. It then asks a grammatical surface gate to decide whether the resulting
   sentence looks like salad.

That is entity assignment plus relexicalisation, not structure mapping. A target
with no parsed relational structure gives the aligner nothing structural to align
against. Consequently, even when the source relations were real, the composed
headline can be incoherent: the wrong target entity can occupy a causal role, a
property that made the mechanism work can be discarded as an "attribute", the
specific verb can be replaced by `move`/`cause`/`hold`, and an invented generic
entity (`barrier`, `route`, `reserve`, `arrangement`, `keeper`) can become the
actor. The sentence remains grammatical enough to pass some gates while naming
no usable mechanism.

The fix proposed here is therefore **generation by construction**:

- Represent both source and target as typed relational systems, including
  higher-order relations such as `CAUSE(prop1, prop2)`, states/properties,
  constraints, goals, forbidden means, and provenance.
- Retrieve candidate sources cheaply by predicate-family content, but judge them
  only by structural alignment. Retrieval similarity must never count as evidence
  of inferential soundness.
- Enumerate competing alignments under hard one-to-one and parallel-connectivity
  constraints; do not commit greedily to the first entity assignment.
- Generate candidate inferences only at the border of a matched system: a
  proposition not already in the target, supported by matched substructure.
- Score candidates lexicographically: hard structural validity first, then
  systematicity/support, target-goal and constraint coverage, coherence,
  falsifiability, non-obviousness, and source-leak penalties. A high novelty
  score must never compensate for incoherence.
- Define salad structurally, before verbalisation. If a candidate cannot satisfy
  the structural definition of a mechanism, it is not verbalised as one; the
  system emits a cue or abstains and names the missing structure.
- Verbalise only from the validated candidate graph, preserving predicate
  specificity, argument roles, polarity, modality, mapping, assumptions, a
  falsifiable check, and a named failure point. Then round-trip-check that the
  verbalisation still unpacks to the same graph.

This will probably **reduce** the number of derived headlines at first. That is
the honest trade. The current derived tier is majority-empty at class level;
converting empty derived output into named abstention is progress, but it is not
yet generation. Generation improves only when more candidates pass the structural
bar *and* state a target mechanism a calling agent can use.

## 1. Evidence used, and its limits

Only class-level evidence from the two reports supplied for this brief was used
for diagnosis. No blind task was used as a design target, and no rule below is
tuned to a particular blind wording, domain, or expected answer.

Class-level facts taken as given:

- Cross-domain transfer produced no mechanism in five consecutive blinds
  (0/2 in the latest).
- Derived headlines were majority salad/empty in the latest blind
  (8 derived: 0 mechanism, 3 weak cue, 5 wrong under the judge's rubric).
- Abstention was frequent (14/24), often with specific named gates.
- Both mechanisms in the latest blind (2/24) were correction recall, not composed
  generation.
- Fresh neighbouring salad shapes can still stand as `derived`, and some salad
  shapes stand as `done` at gate level; an analogy-hypothesis exemption bypasses
  the clause salad gate.
- Transfer source-noun leakage is currently controlled in the audited fresh
  cases, but derived transfer cues remain thin/garbled.
- Confidence did not rank correctness within answered tasks: derived answers sat
  at a flat 0.5 while a true correction mechanism sat below that.

Interpretation, stated plainly: safety/filtering and correction override are
ahead of generation. The generator is being asked to compose mechanisms from
representations that often do not contain the mechanism in a form that can be
mapped. More gate clauses will continue the pattern Mahnoor identified: exact
reported shapes get fixed, neighbouring shapes leak, and legitimate answers get
over-demoted. The principled move is to make invalid candidates unrepresentable
as mechanism headlines.

Blueprint constraints honoured in this design:

- Phase 2 (`paise_2.txt`): combine mechanisms, relationships, functions,
  constraints and causal structures, not object names; every recombination
  records sources, transformation, assumptions, confidence and a testable
  prediction; never confuse text generation with simulation, analogy with proof,
  or a hypothetical with a result.
- Phase 3 (`JAGMind_Phase3.txt`): JagMind is a thinking system, not an execution
  system; creative thinking must emerge from knowledge, associations, mechanisms,
  context and reasoning, not random generation; deep association must identify
  mechanism, principle, similarities, differences, adaptation, why it might work,
  and where the analogy might fail; ideas must be developed, challenged, and
  accompanied by how-to-achieve reasoning and uncertainty.
- Standing JagMind rules from memory: English-only mind, no LLM inside, no new ML
  component, nothing template-based in the sense of fixed frames with nouns
  swapped, every mechanism must influence the thinking loop, honest grades and
  blind numbers, no tuning on blind tasks.

## 2. Literature: what is verified, what is not, and what each source licenses

Verification labels used below:

- **FULL TEXT READ** — primary PDF opened and relevant sections read.
- **PRIMARY TEXT IN SEARCH RESULT** — primary PDF text returned by search and
  inspected, but not every page read.
- **ABSTRACT / SECONDARY ONLY** — bibliographic details and abstract or a
  reputable secondary summary verified; full text not read. Such sources are
  **excluded from design decisions** except where explicitly noted as background
  terminology. The algorithm does not depend on them.

### 2.1 Structure-mapping and systematicity — Gentner (1983) [FULL TEXT READ]

Gentner, D. (1983). Structure-mapping: A theoretical framework for analogy.
*Cognitive Science, 7*(2), 155–170. https://doi.org/10.1207/s15516709cog0702_3
Primary PDF: https://groups.psych.northwestern.edu/gentner/papers/Gentner83.2b.pdf

Verified claims used:

- A domain is represented as objects, one-place attributes, and relations
  between objects; higher-order predicates take propositions as arguments
  (e.g. `CAUSE[COLLIDE(x,y), STRIKE(y,z)]`).
- Mapping rules: discard object attributes; try to preserve relations; by the
  systematicity principle, prefer systems of relations connected by higher-order
  relations over isolated relations.
- Object correspondences generate candidate inferences by carrying base
  predicates across under node substitution.
- Analogy is distinguished from literal similarity (attributes + relations) and
  abstraction by which predicate types are shared.

Design licence: JagMind needs first-order *and* higher-order propositions.
A flat triple list with a connective string is not enough, because systematicity
is about relations governing relations. Attributes should not transfer as
analogy, but — important qualification for engineering — a *state/property that
participates in a causal relation* (a level, a threshold, a capacity) is not a
decorative attribute; it must be represented as an argument of a relation or a
state node, or the mechanism loses its working part.

Limit: Gentner (1983) is a theory of interpretation, not a complete generator and
not a guarantee that a systematic candidate inference is true or useful in the
target. Systematicity is a preference, not proof.

### 2.2 SME and structural evaluation — Falkenhainer, Forbus & Gentner (1989); Forbus & Gentner (1989) [PRIMARY TEXT IN SEARCH RESULT]

Falkenhainer, B., Forbus, K. D., & Gentner, D. (1989). The structure-mapping
engine: Algorithm and examples. *Artificial Intelligence, 41*(1), 1–63.
https://doi.org/10.1016/0004-3702(89)90077-5
Primary PDF: https://ia801406.us.archive.org/18/items/gentner_dedre/FalkenhainerForbusGentner89.pdf

Forbus, K. D., & Gentner, D. (1989). Structural evaluation of analogies: What
counts? *Proceedings of the Eleventh Annual Conference of the Cognitive Science
Society*.
Primary PDF: https://www.qrg.northwestern.edu/papers/Files/esenfin%28searchable%29.pdf

Verified claims used:

- SME builds local match hypotheses, combines them into globally consistent
  interpretations (gmaps) under one-to-one correspondence and parallel
  connectivity, and structurally evaluates each interpretation.
- Each gmap carries correspondences and the candidate inferences sanctioned by
  the match.
- Structural evaluation should favour deep, interconnected systems; the
  "trickle-down" cascade (evidence passed from a predicate match to its argument
  matches) with result normalisation fit human soundness data better than simple
  order-scoring in Forbus & Gentner's computational experiments.
- The Specificity Conjecture: naturalistic representations contain much
  appearance/low-order information, so evaluation must be normalised; raw counts
  of matched items mislead when domain sizes differ.

Design licence: enumerate competing gmaps; score with a normalised trickle-down
systematicity, not `2*links + 1.5*chain_length`. Keep match rules explicit and
changeable so evaluation choices are accountable and testable.

Limit: SME assumes both descriptions are already represented as structured
propositions. It does not solve JagMind's parsing/representation problem, and its
structural score does not measure factual correctness or goal relevance.

### 2.3 Candidate inference quality: support and extrapolation — Forbus, Gentner, Everett & Wu (1997) [FULL TEXT READ]

Forbus, K. D., Gentner, D., Everett, J. O., & Wu, M. (1997). Towards a
computational model of evaluating and using analogical inferences. *Proceedings
of the Nineteenth Annual Conference of the Cognitive Science Society*, 229–234.
Primary PDF: https://groups.psych.northwestern.edu/gentner/newpdfpapers/ForbusGentnerEvWu97.pdf

Verified claims used:

- A candidate inference is generated where a root proposition of the base is not
  itself in the mapping but has subexpressions that are; the inference is that
  root with substitutions from the correspondences, introducing skolem-like
  placeholders for base constants with no correspondence.
- Two distinct evaluation dimensions: **support** (how much structural support
  the inference derives from the mapping; more is better) and **extrapolation**
  (how far it goes beyond that support; desirable for brainstorming, risky for
  familiar within-domain use). Extrapolation is roughly new structure divided by
  total inference structure, computed with trickle-down weights; 0 means nothing
  new, 1 means unsupported.
- Analogical inference is not deductively valid; each candidate inference needs
  its own plausibility status and must be retractable independently.

Design licence: this is the single most directly usable result for JagMind's
"non-obviousness vs restatement" problem. A projected proposition that is already
stated in the task/seeds has extrapolation near 0 — it is restatement, not
generation. A projection with no matched substructure has extrapolation near 1 —
it is unsupported invention. Mechanism-tier generation should live in between,
with support above a floor. Skolem/introduced entities are legitimate only as
explicit placeholders tied to the inference, not as free generic actors.

Limit: support/extrapolation are structural estimates of promise, not measures of
truth. They must be combined with target constraints and falsifiability.

### 2.4 Retrieval is not mapping — Gentner, Rattermann & Forbus (1993); Forbus, Gentner & Law (1995) [PRIMARY TEXT IN SEARCH RESULT]

Gentner, D., Rattermann, M. J., & Forbus, K. D. (1993). The roles of similarity
in transfer: Separating retrievability from inferential soundness. *Cognitive
Psychology, 25*(4), 524–575.
Primary PDF: https://groups.psych.northwestern.edu/gentner/papers/GentnerRattForbus93.pdf

Forbus, K. D., Gentner, D., & Law, K. (1995). MAC/FAC: A model of
similarity-based retrieval. *Cognitive Science, 19*(2), 141–205.
Primary PDF: https://dn720003.ca.archive.org/0/items/gentner_dedre/ForbusGentnerLaw95.3b.pdf

Verified claims used:

- Dissociation: surface similarity chiefly governs retrievability from memory;
  shared relational structure, especially higher-order/causal structure, governs
  judged soundness of a match once both are in working memory.
- MAC/FAC models this in two stages: MAC, a cheap non-structural content-vector
  filter over many memory items; FAC, full structural matching (SME) over the
  handful that survive.

Design licence: JagMind may retrieve by shared words/predicate families for
speed, but that score must be quarantined. It may shortlist; it may never raise
confidence, satisfy a tier bar, or substitute for alignment. Conversely, a
source with low surface overlap but the right predicate system must be
retrievable — content vectors over *predicate families and higher-order
relations*, not only shared nouns, are the cheap filter that can find it.

Limit: MAC/FAC is a model of human reminding, including its failures. JagMind
should copy the two-stage architecture, not the human surface bias.

### 2.5 Multiconstraint mapping and coherence — Holyoak & Thagard (1989); Thagard (1989) [PRIMARY TEXT IN SEARCH RESULT]

Holyoak, K. J., & Thagard, P. (1989). Analogical mapping by constraint
satisfaction. *Cognitive Science, 13*(3), 295–355.
https://doi.org/10.1207/s15516709cog1303_1
Primary PDF: http://cogsci.uwaterloo.ca/Articles/holyoak.analogical.cogsci.1989.pdf

Thagard, P. (1989). Explanatory coherence. *Behavioral and Brain Sciences,
12*(3), 435–467.
Primary PDF: https://gwern.net/doc/philosophy/epistemology/1989-thagard.pdf

Verified claims used:

- Analogical mapping is jointly constrained by structural isomorphism, semantic
  similarity of mapped predicates, and pragmatic centrality (importance for the
  purpose of the analogy). ACME implements these as interacting supporting and
  competing mapping hypotheses.
- Explanatory coherence: a hypothesis coheres with what it explains, what
  explains it, co-explanations, and analogous explanations; contradictory
  propositions are incoherent; observation propositions have independent
  acceptability; evaluation is constraint satisfaction over the whole network,
  integrating breadth, simplicity and analogy. ECHO implements this with
  excitatory/inhibitory links.

Design licence: alignment scoring needs three separate terms — structure,
predicate-meaning similarity, and goal/pragmatic centrality — and candidate
evaluation needs a coherence term over the candidate plus target givens:
explains the stated problem/goal, does not contradict stated constraints, does
not require many auxiliary inventions (simplicity), and competes with rival
candidates rather than being accepted in isolation.

Limit: ACME/ECHO are connectionist constraint-satisfaction models. JagMind does
not need a neural network to use the principle; the same objective can be
optimised by deterministic beam/branch-and-bound search over small graphs, which
is more auditable. Coherence is also not truth: a coherent false mechanism is
possible, hence falsifiable checks remain mandatory.

### 2.6 Conceptual blending constraints — Fauconnier & Turner (1998) [FULL TEXT READ, optimality section]

Fauconnier, G., & Turner, M. (1998). Conceptual integration networks. *Cognitive
Science, 22*(2), 133–187. https://doi.org/10.1016/S0364-0213(99)80038-X
Primary PDF: https://markturner.org/cinLEA.pdf

Verified claims used (Section VI, optimality principles):

- **Integration:** the blend must be a tightly integrated scene manipulable as a
  unit.
- **Topology:** relations of an element in the blend should match relations of
  its counterpart in the input.
- **Web:** manipulating the blend must maintain appropriate connections to the
  inputs.
- **Unpacking:** from the blend alone, the understander should be able to
  reconstruct inputs, cross-space mapping, generic space and connections.
- **Good reason:** if an element appears in the blend, there is pressure for it
  to have significance — relevant links and a function in running the blend.
- The principles compete; blends are selectively projected, completed and
  elaborated, and are not predictable solely from input structure.

Design licence: these five principles operationalise almost directly as
candidate checks (Section 7): connectedness (integration), relation preservation
(topology), provenance links (web), round-trip reconstruction (unpacking), and a
removal test for every element (good reason). They are especially useful when
two sources are combined, where pure one-source projection cannot describe the
candidate.

Limit: blending theory is descriptive and explicitly not a compositional
algorithm. JagMind should use the optimality principles as evaluation
constraints, not claim to implement human blending. Emergent structure must be
labelled as assumption/hypothesis, never smuggled in as mapped fact.

### 2.7 Creativity evaluation: novelty is not enough — Runco & Jaeger (2012) [PRIMARY TEXT IN SEARCH RESULT]

Runco, M. A., & Jaeger, G. J. (2012). The standard definition of creativity.
*Creativity Research Journal, 24*(1), 92–96.
https://doi.org/10.1080/10400419.2012.650092
Primary PDF: https://www.jonkolko.com/pdf/phd/runco_the_standard_definition_of_creativity.pdf

Verified claims used:

- The standard definition is bipartite: creativity requires both originality
  (novelty) and effectiveness (usefulness, fit, appropriateness, or value).
- Originality alone is insufficient; merely original output can be useless, and
  the paper's own example of original-but-not-creative output is word salad.

Design licence: novelty and effectiveness must combine multiplicatively (or by
minimum), never additively. In an additive score, salad can win on novelty while
scoring zero on usefulness. For JagMind, effectiveness is operationalised as
goal/constraint coverage plus a falsifiable mechanism; novelty as extrapolation
plus relational distance from the inspiring set of already-stated relations.

Limit: the standard definition is a definition, not a measurement procedure.
JagMind must state its own operational measures and not claim that passing them
proves creativity in any historical sense.

### 2.8 Sources marked abstract/secondary only and excluded from design

- Ritchie, G. (2007). Some empirical criteria for attributing creativity to a
  computer program. *Minds and Machines, 17*(1), 67–99.
  https://doi.org/10.1007/s11023-007-9066-2 — **ABSTRACT / SECONDARY ONLY**
  (abstract and secondary summaries inspected; full text not read).
  Typicality/novelty/value ratios over an output set are plausible evaluation
  ideas, but because the full criteria were not verified here, no threshold or
  formula below depends on Ritchie. Farhan may adopt output-set ratios later
  after Arham verifies the paper in full.
- Boden, M. A. (2004). *The Creative Mind: Myths and Mechanisms* (2nd ed.).
  Routledge. — **SECONDARY ONLY** (publisher/bibliographic details and summaries
  inspected; book not read). The combinational/exploratory/transformational
  labels are used below only as descriptive names for operator families already
  required by the blueprints, not as a verified theoretical foundation.
- Popper, K. R. (1959). *The Logic of Scientific Discovery*. Hutchinson.
  (German original 1934.) — **SECONDARY ONLY** via Stanford Encyclopedia of
  Philosophy summaries (https://plato.stanford.edu/archives/win2015/entries/popper/).
  Falsifiability below is an engineering definition (a stated observation that
  would count against the candidate), not an exegesis of Popper, and no design
  choice depends on demarcation philosophy.

No other literature is relied on. In particular, no claim below depends on
unverified papers about LLM creativity, embeddings, or neural analogy models;
those are also outside JagMind's no-LLM/no-ML constraint.


## 3. Diagnosis from the code at `bd85f93`

Two generation paths matter, plus skeletons. They are not equally weak, and the
brief distinguishes them because the fix should preserve the stronger path's
invariants and replace the weaker path's core.

### 3.1 Path A: seeded composition (`task_engine.py`, `_seeded_composition` → `_composed_transfer`)

This is the path that produces most `derived` headlines from seeded givens.

**Source pool is thin and surface-retrieved.** `_seeded_composition` takes recent
episodes (40), keeps those sharing a content word of length ≥4 with the task,
adds a second hop sharing a word with that system, then keeps at most three,
reversed into stated order. Retrieval is therefore dominated by shared nouns —
exactly the surface signal that Gentner, Rattermann & Forbus (1993) show governs
reminding but not soundness. A structurally perfect source with different nouns
is invisible; a surface-similar source with no causal system is admitted and must
later be rejected by gates. The pool is also capped at three clauses, so a
mechanism whose system spans more givens is truncated before mapping begins.

**Relations are flat triples with a coarse class.** `_parse_relation_graph`
extracts `{subject, verb, class, object, arg3, prep, polarity, modality,
connective, clause, order}`. There is no higher-order proposition node:
`because`/`so`/`when` survive only as a connective string on a triple, so
`CAUSE(R1, R2)` cannot be matched, scored, or projected as a unit. Verb class
comes from `_REL_CLASSES` lexicon sets with first-match wins
(`_VERB_CLASS.setdefault`), so polysemous verbs are forced into one class:
`hold` is `prevents` (before `contains` is reached), `break`/`jump` are
`prevents`, `follow`/`reach`/`enter`/`leave`/`take` are `transfers`,
`lay`/`light`/`play`/`check`/`watch` are `signals`, and anything unlisted is
`acts`. The class is then used both for linking and for verbalisation, so a
classification error becomes a meaning error in the headline.

**Attributes are discarded, including working properties.** One-place and
copula/adjective segments go to `attributes` and never map. That follows
Gentner's rule for decorative attributes, but the parser cannot distinguish
"is yellow" from a state that does causal work (a level, density, height,
capacity, rate). When the working property is discarded, the remaining triples
often say only that something moves/holds/causes something else — the skeleton
of salad.

**The target is an entity bag, not a relational system.** `_target_entities`
returns noun-candidate heads in task order, minus a framing stoplist and source
segment words. The target's own relations, goal, beneficiary, wall/constraint,
resources and forbidden means are mostly not parsed in this path (forbidden
means and antonym goals are handled by small regex/lexicon checks later).
Structure mapping requires two structured descriptions; here one side is a list.
Alignment therefore cannot be "which source system matches which target system"
and degenerates into "which target noun should occupy each source slot".

**Alignment is greedy assignment by coarse role and order.** Source entities are
sorted by degree; each is bound to the best remaining target by: same stem +5,
same coarse role +3 (roles are noun-list lookups: `person`/`path`/`buffer`/
`signal`/`place`/`flow`/`thing` in `_entity_role`), person-mismatch penalties,
goal bonus +1, and −0.1 per task-order position. Binding is accepted if
`best_score > -4`, which almost any target satisfies. There is no enumeration of
competing mappings, no backtracking, no predicate-semantic similarity, no
parallel-connectivity test against target relations (there are none), and no
margin between best and second-best mapping. Up to two unmapped source entities
are "introduced" as generic nouns by role (`route`/`reserve`/`signal`/`area`/
`flow`/`keeper`/`arrangement`, or `barrier` for a preventing subject). These
generic actors then do generic verbs in the headline. That is the salad
signature: a generic subject, a class verb, and task nouns as objects, connected
by joiners.

**Chain and SES inflate systematicity.** `_linked` treats two propositions as
linked if they share an entity, *or* merely share a verb, *or* share a non-`acts`
class across clauses; connective adjacency also links. Same-class recurrence is
not a higher-order relation. The largest such component is the "system", up to
three propositions are greedily projected, and SES is
`2*links + 1.5*len(chain) + goal_reach − 0.5*unmapped − introduced`, with a
pass bar of 2.0. Any two-proposition chain passes easily. SES counts the whole
chain, not the projected subset; it is unnormalised (the Specificity problem);
it contains no support/extrapolation distinction; and `goal_reach` counts mapped
values appearing in a goal-entity list, not coverage of the stated goal or
constraints.

**Projection includes restatement and destroys specificity.** Every projected
proposition is verbalised, whether it was already stated in the target, matched,
or genuinely new; there is no border/root analysis. If the verb is not in
`_MECHANISM_VERBS`, or looks source-bound, it is replaced by the class verb
(`_CLASS_VERB`: `transfers→move`, `acts→move`, `contains→hold`,
`causes→cause`, `prevents→block`, …). Reflexive objects are silently dropped.
Clauses are joined by class joiners (`then`, `next`, `so`, `instead`,
`as that builds`, …) regardless of the actual higher-order relation, because
that relation was never represented. The check clause is generated from the
terminal relation's class via a direction table, and the failure clause is a
fixed shape. Neither names a measured variable, comparator, or specific failure
condition derived from the mapping. The result can read as a mechanism while
containing only class verbs and task nouns.

**Coverage and confidence do not measure mechanism quality.** The final coverage
test is "at least two named target entities appear in the headline". Confidence
is route reliability capped at 0.5, which in practice is flat. Neither separates
a real composed mechanism from salad, which matches the class-level confidence
finding.

### 3.2 Path B: analogical alignment (`predict.py`, `align_mechanisms` / `analogical_headline`)

This path is structurally much closer to the literature and should be the base
for the new generator:

- Typed relations only (`_canon_relation` rejects attributes/untyped rows and
  reflexive relations); connected-system extraction; MAC-like family-count
  filter then FAC-like alignment; one-to-one and parallel connectivity as hard
  constraints in the greedy kernel merge; slot matches distinguished from
  relation–relation matches; slot-only alignment cannot reach mechanism tier;
  projections must be distinct from matched relations; organ substitution into
  beneficiary/goal slots cannot headline; forbidden-means and goal-blocking
  projections are rejected; source-noun fixation guard on verbalisation;
  schema-only and provenance-free sources are demoted.

Remaining weaknesses, in order of importance:

1. **Greedy kernel merge, no competing gmaps.** Match hypotheses are taken in
   score order; alternative global mappings are never represented, so there is
   no mapping margin and no way to know the alignment was ambiguous.
2. **Coarse relation families.** Same-family-only matching with semantic score
   1.0 (same verb) or 0.7 (same family) cannot express predicate similarity
   gradients or argument-type compatibility. A family match can still bind
   entities whose types make the projected relation nonsensical in the target.
3. **Additive systematicity.** `systematicity` sums per-match weights; it is not
   trickle-down and not normalised by source/target size, so larger shallow
   systems can outscore smaller deep ones.
4. **No support/extrapolation scoring of projections.** Distinctness from
   matched relations is checked, but restatement of task-stated content and
   unsupported extrapolation are not measured on a continuum.
5. **Target frame quality is assumed.** Alignment is only as good as
   `_analogy_target_frame`; if the frame's entities/roles/relations are wrong,
   hard constraints faithfully protect a wrong mapping.
6. **Verbalisation by family clause table.** `_PROJECTION_CLAUSES` selects
   wording by `(family, polarity)` with slots filled by entity phrases. However
   carefully the variant is chosen, this is the template shape JagMind must
   avoid: same family, same sentence skeleton, nouns swapped. It also headlines
   at most two projections and does not state mapping, assumptions, check, or
   failure point in the headline itself.
7. **Tier overclaim is possible at the edges.** Class-level evidence includes an
   analogy tier self-labelled `mechanism` attached to empty hypothesis text on
   an abstained task. Tier must be derived from the validated candidate object,
   never from a route label.

### 3.3 Skeletons (`deep_mind.py`, `idea_skeletons`)

Skeletons correctly self-label `is_mechanism=false` and are association cues.
That honesty should be preserved. The risk is downstream: a single association
arrow must never be promoted to a mechanism headline without passing the same
candidate validation as every other path. One validator for all routes is a
design requirement below.

### 3.4 The salad gate (`task_engine.py`, `_salad_gate` / `_final_done_gate`)

The gate is a post-hoc grammatical filter over the lead sentence: bound-clause
detection, reflexive/verb-object/abstract-object signals, property-word presence.
It demotes some salad to abstention, which is real safety progress. But:

- It judges surface grammar, not the candidate graph. A structurally empty
  candidate with one bound clause and one on-topic property word passes.
- It applies only to `derived`, not to `done` headlines (gate-level hole).
- It exempts `analogy_hypothesis`, operative and correction provenance; for
  analogy headlines, quality then rests entirely on an anchor gate.
- Its bound-clause definition is narrow in both directions, so it both passes
  fresh salad and demotes legitimate bound cues whose nouns are not task words.

Conclusion: keep a surface gate as a last line of defence, but move the real
decision into candidate construction. If the graph is salad, there should be no
headline for the gate to catch.

### 3.5 Direct answers to the diagnostic questions

| Question | Answer |
|---|---|
| Are the relations real? | Partly. Source triples usually come from real seeded clauses, but verb-class forcing, flat representation, attribute/state discarding, and noun-head parsing mean the *typed relation system* is often not the mechanism that was stated. |
| Is composition incoherent? | Yes, primarily. Entity assignment to an entity-bag target, without target relations, competing mappings, argument-type checks, or higher-order structure, cannot guarantee a coherent mechanism. |
| Is the source pool thin / typed wrongly? | Both. Surface-word retrieval, three-clause cap, coarse verb classes, and discarded states make the pool thin where it matters and noisy where it does not. |
| Is alignment surface? | In Path A, yes: coarse noun role + task order + same stem. In Path B, alignment is genuinely structural but greedy, coarse-family, and frame-dependent. |
| Does verbalisation destroy structure? | Yes. Class-verb substitution, generic introduced actors, class joiners, dropped reflexive objects, and boilerplate check/failure tails remove exactly the specificity that would make a headline usable — or expose it as empty. |

## 4. Design principles

1. **One candidate object, one validator.** Every route (seeded composition,
   analogy, skeleton promotion, recombination, same-domain derivation) must
   produce the same `Candidate` structure and pass the same hard gates before it
   can headline at mechanism/derived tier. Route labels confer nothing.
2. **Hard constraints before scores.** One-to-one, parallel connectivity,
   argument-type compatibility, forbidden means, goal polarity, source leak,
   and connectedness are pass/fail. Scores rank only candidates that pass.
   Novelty never compensates for incoherence (Runco & Jaeger, 2012).
3. **Both sides structured.** No mechanism headline from an entity-bag target.
   If the target frame has no relations/goal/constraints, the honest output is
   a cue or an abstention naming the missing target structure.
4. **Retrieval quarantined.** Cheap retrieval shortlists; structural alignment
   judges. Surface overlap contributes zero to confidence or tier.
5. **Candidate inference at the border.** Generation means a proposition not
   already stated, supported by matched substructure (Forbus et al., 1997).
   Restatement is recall; unsupported projection is invention; neither is
   mechanism-tier generation.
6. **Every element load-bearing.** Removal test (good reason): delete any
   entity/proposition from the candidate; if goal coverage, connectivity and
   the check are unchanged, that element was decoration and the candidate is
   simplified or rejected.
7. **Falsifiable or cue.** A mechanism headline must state what observation
   would count against it, in target terms, with a comparator. Otherwise it is
   at most a cue.
8. **Abstention names missing structure.** Not "low confidence" in general, but
   the specific missing slot: no higher-order relation, no role-compatible
   target entity, no observable, ambiguous mapping, and so on.
9. **Verbalisation is a rendering of the graph, then verified.** Wording is
   composed from predicate, roles, polarity, modality and mapping — not selected
   from a family template — and must round-trip to the same graph (unpacking).
10. **Deterministic and auditable.** Beam/branch-and-bound search over small
    graphs, explicit lexicon/ontology tables, recorded scores and rejected
    alternatives. No LLM, no ML, no hidden weights that cannot be inspected.


## 5. Candidate representation

All structures are plain dicts/dataclasses serialisable into provenance. IDs are
stable within a task. Every element carries provenance; nothing enters a
candidate without a source (task-stated, seed/memory-stated, mapped, introduced
skolem, or operator assumption).

```python
Entity = {
  "id": str,                 # stable id, e.g. "t:valve", "s:gate", "x:skolem1"
  "phrase": str,             # target/source surface phrase for verbalisation
  "types": [str],            # ontology types, e.g. ["agent"], ["resource","flow"]
  "roles": [str],            # frame roles: goal|wall|beneficiary|resource|object|agent
  "provenance": str,         # task|seed|memory|mapped|introduced|assumption
  "evidence_ids": [str],
}

Argument = {"role": str, "entity": str}   # role: agent|patient|theme|source|goal|
                                          # instrument|location|quantity|state_holder

Proposition = {
  "id": str,
  "predicate": str,          # specific lemma, never only a class verb
  "family": str,             # cause|enable|prevent|increase|decrease|transfer|
                             # contain|signal|cycle|require|compete|cooperate|...
  "args": [Argument],        # >=2 for a relation; 1 only for state/property
  "polarity": +1 | -1,
  "modality": "stated|can|could|must|hypothetical",
  "order": 1 | 2,            # 2 = higher-order, args reference proposition ids
  "higher_args": [str],      # proposition ids when order == 2
  "state": {...} | None,     # {property, direction, threshold, unit} if applicable
  "evidence_ids": [str],
  "parse_confidence": float, # parser certainty, kept separate from candidate confidence
}

Constraint = {
  "kind": "forbidden_means|resource_limit|goal_polarity|must_include|must_avoid",
  "entities": [str], "predicate_family": str | None,
  "provenance": "task", "evidence_ids": [str],
}

Frame = {                    # source frame and target frame have the same shape
  "entities": [Entity],
  "propositions": [Proposition],   # includes higher-order propositions
  "goal": {"entities": [str], "desired": Proposition | None,
           "problem": Proposition | None},
  "constraints": [Constraint],
  "observables": [           # things that could be checked in target terms
     {"entity": str, "property": str, "unit": str | None,
      "provenance": "task|seed|derived"}],
}

Candidate = {
  "operator": str,           # projection|blend|inversion|replacement|...
  "mapping": {source_entity_id: target_entity_id},
  "matched": [               # relation-relation correspondences (the common system)
     {"source_prop": str, "target_prop": str, "semantic_sim": float}],
  "projected": [Proposition],        # candidate inferences, in target terms
  "introduced": [Entity],            # skolems, each with defining relation
  "assumptions": [                   # explicit, typed, each falsifiable in principle
     {"kind": "organ_substitution|state_transfer|scale|completion",
      "statement": str, "fills_role": str, "confidence": float}],
  "differences": [                   # alignable differences / where analogy fails
     {"kind": str, "source": str, "target": str, "consequence": str}],
  "check": {                         # falsifiable check, target terms only
     "intervention": str, "observable": str, "direction": "rise|fall|appear|stop",
     "comparator": str, "scope": str} | None,
  "failure_point": str | None,       # specific weakest link, from the graph
  "scores": {...},                   # Section 7, all components recorded
  "tier": "abstain|cue|derived_mechanism|grounded",
  "missing": [str],                  # named missing structure when tier < derived
  "provenance": {"source_ids": [...], "evidence_ids": [...],
                 "analogy_is_proof": False},
}
```

Representation rules:

- **Higher-order propositions are first-class.** `CAUSE(p1,p2)`,
  `ENABLE(p1,p2)`, `PREVENT(p1,p2)`, `REQUIRE(p1,p2)` are propositions whose
  arguments are proposition ids. Connectives in text (`because`, `so that`,
  `until`, `when`) parse into these, with parse confidence recorded. Same verb
  or same class recurrence is *not* a higher-order relation.
- **States/properties are arguments, not decoration.** A property that a
  relation depends on is a state node: `LEVEL(entity, property)` with direction
  and threshold where stated. Decorative attributes remain unmapped, per
  Gentner (1983); load-bearing states map with their governing relation or the
  candidate records their absence as a difference/assumption.
- **Predicate specificity is preserved.** `family` is for retrieval/matching;
  `predicate` is the specific lemma with its argument-role signature from a
  small explicit lexicon: allowed agent/patient types, polarity behaviour,
  observable consequence. If the specific predicate cannot apply to the target
  argument types, the candidate fails or records an organ-substitution
  assumption — it is never silently replaced by `move`/`cause`.
- **Types are a small explicit ontology**, not noun-list roles alone:
  `agent, person, organisation, resource, flow, signal, container, barrier,
  path, place, quantity, state, event, artefact`. An entity may have several
  types with provenance. Unknown type is `unknown`, which blocks mechanism tier
  for load-bearing roles rather than defaulting to `thing`.
- **Introduced entities are skolems with a job description.** Each introduced
  entity must have: a type, at least one defining relation to a named target
  entity, a function in the mechanism, and an assumption record. A bare generic
  noun (`arrangement`, `keeper`) with no defining relation is invalid by
  construction. At most one introduced entity for derived-mechanism tier; two
  or more demotes to cue unless each is independently defined and load-bearing.

## 6. Generation operators

Each operator is a graph transformation with preconditions and invariants.
Operators never emit text; they emit `Candidate` graphs for validation.

1. **Projection (structure mapping).** Precondition: source and target frames
   both structured; at least one relation–relation match. Align competing
   gmaps (Section 10), project border propositions. Invariant: one-to-one,
   parallel connectivity, topology preserved for projected elements.
2. **Blend (two-source integration).** Precondition: two sources each match a
   different part of the target frame, or one source supplies the organ the
   other lacks. Project selectively from both; shared role interface must be
   type-compatible. Invariants: integration (one connected graph), topology,
   web (provenance to both inputs), unpacking, good reason for every element.
   Emergent/completion structure is recorded as assumption, never as matched.
3. **Mechanism replacement.** Keep target goal and constraints; replace the
   governing higher-order relation (e.g. prevent-by-barrier → prevent-by-signal,
   cause-by-push → enable-by-removing-wall) using a source system with the same
   goal polarity. Precondition: replacement system reaches the same goal entity.
4. **Inversion.** Reverse a stated direction/polarity/role assignment in the
   target frame (who acts on whom, what is scarce, what is signal vs noise) and
   search sources for the inverted system. The inversion itself is recorded as
   the creative move; the candidate must still map and check normally.
5. **Constraint tightening / relaxation.** Tighten a resource limit or relax a
   stated wall *explicitly as a hypothetical*, then re-run projection under the
   changed constraint. Output must label the changed constraint; a candidate
   that only works by silently violating a stated constraint is invalid.
6. **Abstraction and reinstantiation.** From ≥2 aligned sources, intersect their
   matched relation systems into a schema with role variables and per-relation
   support; instantiate the schema on the target. Schema alone never headlines;
   it must project a border proposition and pass all gates. Support count and
   evidence ids are recorded; speculation is never consolidated as fact.
7. **Graph splice at a typed interface (recombination).** Join two mechanism
   graphs at a shared typed role (e.g. output state of one = input state of the
   other, same property and direction). Precondition: interface types and state
   directions match; the spliced graph remains connected and acyclic in its
   causal order unless a feedback higher-order relation is explicitly present.
8. **Counterfactual toggle.** Take a grounded same-domain system, toggle one
   assumption/entity/relation, propagate consequences through higher-order
   relations, and report what changes. Labelled hypothetical throughout.

Operators 1–3 are the near-term priority (they repair transfer). Operators 4–8
reuse the same validator; none gets a weaker bar because it is "creative".

Retrieval for all operators is MAC-like: content vectors over predicate
families, higher-order families, goal polarity and state properties shortlist
sources from memory/seeds/corpus. Surface noun overlap may be one component of
the cheap filter but is capped so it cannot dominate, and it is discarded after
shortlisting.

## 7. Scoring: hard gates, then lexicographic ranking

### 7.1 Hard gates (any failure ⇒ not mechanism tier)

- **G1 Structured target:** target frame has ≥1 relation or goal proposition and
  ≥2 typed entities; otherwise cue/abstain naming missing target structure.
- **G2 One-to-one + parallel connectivity:** mapping is injective; if a
  proposition correspondence is in the matched system, its argument
  correspondences are in the mapping.
- **G3 Connected matched system:** matched relation–relation correspondences form
  one connected system (shared arguments or higher-order links), size ≥2, or
  size 1 with a higher-order relation governing a projected proposition.
  Slot-only matches never satisfy G3.
- **G4 Border projection:** ≥1 projected proposition that is not already stated
  in task/target givens (graph-level, not string-level) and whose substructure
  intersects the matched system.
- **G5 Argument-type compatibility:** every projected proposition's argument
  types satisfy its predicate signature, or the mismatch is an explicit
  organ-substitution assumption with a defined introduced entity.
- **G6 Constraint respect:** no forbidden means, no goal-polarity reversal
  (preventing the goal / causing the problem), no silent resource-limit breach.
- **G7 Connected candidate:** projected propositions plus matched system form one
  connected graph under shared arguments/higher-order links; no orphan clause.
- **G8 Load-bearing elements:** removal test passes for every entity and
  projected proposition (good reason).
- **G9 Falsifiable check:** `check` is present with intervention, observable in
  target terms, direction, and comparator. (Cue tier may lack G9; mechanism
  tier may not.)
- **G10 No source leak:** no source-only entity phrase, source-bound predicate,
  or source-specific state appears in projected propositions or verbalisation,
  except entities/predicates the task itself stated.
- **G11 Introduced-entity discipline:** ≤1 introduced entity, defined by a
  relation to a named target entity, with assumption recorded.
- **G12 Unpacking:** verbalisation round-trips to the same projected graph
  (same predicates, roles, polarity) under the system's own parser; mapping and
  assumptions are stated in provenance and, for derived tier, in the output's
  supporting fields.

### 7.2 Soft scores (rank only gate-passing candidates)

All components in [0,1], recorded individually. Ranking is lexicographic by
tier-relevant bands first (see 7.3), then by the weighted score; weights are
explicit constants in one place, chosen a priori, not fitted to blind tasks.

- **Systematicity (normalised trickle-down).** Initial weight per matched
  correspondence from predicate semantic similarity; trickle-down increments
  argument correspondences from governing proposition matches (factor δ, e.g.
  0.4, capped at 1.0, after Forbus & Gentner, 1989); sum, then normalise by the
  smaller of source/target system size (Specificity normalisation). Deep systems
  outscore shallow systems of equal match count.
- **Support.** Trickle-down score of the matched substructure supporting the
  projected propositions (Forbus et al., 1997). More is better.
- **Extrapolation.** New-structure weight / total projected-structure weight.
  Mechanism band: roughly 0.15–0.85. Below band = restatement; above band =
  unsupported. Score peaks mid-band; it is a band score, not "more is better".
- **Target coverage.** Weighted fraction of stated target structure addressed:
  goal proposition reached, problem proposition opposed, beneficiary affected,
  wall/constraint respected-or-addressed, resource limits honoured. Naming two
  target nouns is not coverage.
- **Coherence.** Constraint-satisfaction objective over candidate + target
  givens (Holyoak & Thagard, 1989; Thagard, 1989): + explains problem/goal,
  + co-explains with stated givens, − contradicts a given, − auxiliary
  assumptions required (simplicity), − alignable differences that touch
  load-bearing roles. Computed exactly over the small graph.
- **Predicate semantic fit.** Mean semantic similarity of matched/projected
  predicates from an explicit predicate ontology (same predicate 1.0, same
  subfamily high, same family lower, cross-family only via a stated operator).
  Replaces the flat 1.0/0.7.
- **Pragmatic centrality.** Fraction of matched/projected structure touching
  goal/wall/beneficiary entities (Holyoak & Thagard's purpose constraint).
- **Falsifiability strength.** Observable is task-stated (strong) vs derived
  (weaker); direction and comparator specific; intervention is a toggle the
  calling agent could actually perform or observe. Vague checks score low even
  if G9 passes.
- **Novelty (effectiveness-gated).** Relational distance from the inspiring set
  (task-stated + seed-stated relation systems): fraction of projected relation
  structure not present in that set, combined as
  `creativity_proxy = min(novelty, effectiveness)` where effectiveness =
  coverage × coherence × falsifiability. Multiplicative/min combination per
  Runco & Jaeger (2012); salad with zero effectiveness scores zero however
  novel.
- **Penalties.** Introduced entities, organ substitutions, parse-confidence
  lows on load-bearing propositions, mapping ambiguity (small margin to the
  second-best gmap), source-leak near-misses, generic-predicate use.

### 7.3 Ranking rule

```
rank_key = (tier_band, coverage_band, support_band, weighted_score)
```

Bands prevent a candidate with marginally higher weighted score but materially
worse coverage/support from winning on novelty. The runner-up candidate and the
margin are recorded; a near-tie between incompatible mappings is itself a
reason to demote to cue and name the ambiguity, rather than headline a coin
flip.

## 8. Structural definition of salad, and rejection by construction

A candidate is **structural salad** if any of the following hold. These are
properties of the graph, checked before verbalisation:

1. **Unbound projection:** a projected proposition whose arguments are not in the
   mapping, not named target entities, and not defined introduced entities.
2. **Generic-actor mechanism:** the load-bearing subject is an introduced entity
   with no defining relation to a named target entity, or a generic noun whose
   only content is its role label.
3. **Class-verb mechanism:** removing family-level verbs (`move`, `cause`,
   `hold`, `affect`) leaves no specific predicate that states how the effect
   happens.
4. **Disconnected clauses:** projected propositions share no argument and no
   higher-order link with each other or with the matched system (a list, not a
   system).
5. **Restatement dressed as generation:** extrapolation below band — projected
   structure is already stated in task/givens.
6. **Unsupported invention:** extrapolation above band or support below floor —
   projection with no matched substructure.
7. **Goal-free composition:** projected system reaches no goal/problem/
   beneficiary entity and addresses no stated constraint.
8. **Type-violating relation:** predicate argument types incompatible with the
   bound entities and no explicit organ-substitution assumption.
9. **Decoration:** any element fails the removal test.
10. **Unfalsifiable mechanism claim:** no observable/direction/comparator, or a
    check that would pass under every outcome.
11. **Source leak:** source-only entities/predicates/states in the projection.
12. **Unpackable headline:** verbalisation does not round-trip to the candidate
    graph.

Rejection by construction means: the generator's output type for mechanism tier
is a `Candidate` that has passed G1–G12; there is no code path that verbalises
an unvalidated graph as a mechanism, and no provenance exemption. The existing
surface salad gate remains as defence-in-depth over *all* tiers including
`done`, with no analogy exemption — but it should become almost never triggered
by the new path, and its trigger rate is itself a Farhan metric. If the surface
gate fires on a gate-passing candidate, that is a bug in verbalisation or in the
gate, to be investigated, not a routine demotion.

One-word evasion and bound-clause gaming disappear under this definition,
because a property word in the sentence cannot create a matched system, a border
projection, coverage, or a check in the graph.

## 9. Abstain criteria and confidence tiers

### 9.1 Abstention must name the missing structure

Every non-mechanism outcome carries `missing: [...]` with specific codes, e.g.:

- `no_structured_target` — task names entities but no relation/goal to map onto.
- `no_typed_source` — retrieved material is attributes/word-bag, no relation
  system.
- `no_connected_matched_system` — only isolated or slot matches.
- `no_border_projection` — everything mappable is already stated (restatement).
- `unsupported_projection` — projection exists but support below floor.
- `unmapped_load_bearing_role:<role>` — a source role with no type-compatible
  target entity and no definable introduced entity.
- `ambiguous_mapping` — two incompatible gmaps within margin.
- `constraint_conflict:<constraint>` — best candidate violates a stated wall /
  forbidden means / goal polarity.
- `no_observable` — mechanism graph exists but no target observable for a check.
- `parse_uncertain:<prop>` — load-bearing proposition parse confidence too low.
- `source_leak_unavoidable` — projection cannot be stated without source terms.

The curiosity question, where emitted, asks for exactly that missing structure
("what relation connects X to Y here?", "what could be observed to tell whether
…?"), not a generic prompt.

### 9.2 Tiers

| Tier | Meaning | Requirements | Confidence |
|---|---|---|---|
| `abstain` | No candidate worth stating | — | ≤0.35, from missing-structure severity |
| `cue` | On-topic scaffolding: a matched fragment, property, signal, or partial system a calling agent could build on | Connected fragment or slot match; no leak; labelled cue, `is_mechanism=false` | 0.35–0.45, ranked by support/coverage |
| `derived_mechanism` | Composed mechanism hypothesis from mapping/blend/operators | G1–G12 all pass; analogy/operator provenance; check + failure point stated | 0.45–0.65, computed (below), never flat |
| `grounded` | Same-domain derivation, correction recall, operative computation | Grounded provenance + applicable gates; analogy never qualifies | Existing grounded rules; may reach `done` |

Analogy/operator candidates never reach `done`, however strong. `done` remains
for grounded routes only. This preserves the current safety shape while giving
generation a real tier to earn.

### 9.3 Confidence computation

Confidence is a recorded function of candidate evidence, not a route constant:

```
conf = clamp(
    0.45
  + 0.08 * systematicity_norm
  + 0.05 * support_norm
  + 0.05 * coverage
  + 0.04 * coherence_norm
  + 0.03 * falsifiability_strength
  - 0.04 * introduced_count
  - 0.03 * assumption_count
  - 0.05 * ambiguity          # 1 - normalised margin to runner-up gmap
  - 0.04 * parse_uncertainty  # on load-bearing propositions
, 0.45, 0.65)   # derived_mechanism band
```

Cue confidence uses the same components scaled into its band, so a strong cue
outranks a weak cue and every derived mechanism outranks every cue, and grounded
corrections are not ranked below salad by construction. Constants are a priori
and must be calibrated only on Farhan's synthetic/property tests and future
blind *aggregate* calibration (reliability by tier), never fitted to individual
blind tasks. Calibration target: within-tier ranking correlates with judged
mechanism/cue/wrong; if it does not, the components — not the judge — are wrong.


## 10. Pseudocode

```python
def generate(task, memory, budget):
    target = parse_frame(task)          # entities, relations, higher-order,
                                        # goal/problem, constraints, observables
    if not structured(target):          # G1 pre-check
        return abstain_or_cue(missing=["no_structured_target"], target=target)

    # MAC: cheap shortlist by predicate-family content vector.
    # Surface noun overlap capped; score discarded after shortlisting.
    probe_vec = content_vector(target)  # families + higher-order + goal polarity
    sources = []
    for item in memory.candidate_items():        # seeds, episodes, corpus, schemas
        frame = parse_frame(item.text, provenance=item.provenance)
        if not has_relation_system(frame):
            continue                             # attributes/word-bag never source
        sources.append((dot(probe_vec, content_vector(frame)), frame, item))
    sources = top_k(sources, k=budget.sources)   # e.g. 12

    candidates = []
    for _, source, item in sources:
        for gmap in align(source, target, beam=budget.beam):   # competing gmaps
            cand = project_border(source, target, gmap, operator="projection")
            candidates.append(cand)
    # Blend / replacement / inversion / splice reuse align() on transformed
    # frames or paired sources; same candidate type, same validator.
    candidates += blend_candidates(sources, target, budget)
    candidates += operator_candidates(sources, target, budget)

    validated = []
    for cand in candidates:
        cand.scores = score(cand, target)        # Section 7.2 components
        cand.missing = hard_gate_failures(cand, target)   # G1..G11 (G12 later)
        cand.tier = assign_tier(cand)            # abstain|cue|derived_mechanism
        validated.append(cand)

    validated.sort(key=rank_key, reverse=True)   # lexicographic bands, Sec. 7.3
    best = validated[0] if validated else None
    if best is None or best.tier == "abstain":
        return abstain(missing=union_of_missing(validated),
                       curiosity=question_for_missing(validated, target))
    if ambiguous(validated):                     # incompatible near-tie at top
        return cue(validated[:2], missing=["ambiguous_mapping"])

    text = verbalise(best, target)               # Section 11 contract
    if not round_trip_ok(text, best):            # G12 unpacking
        return cue_or_abstain(best, missing=["unpackable_headline"])
    if source_leak(text, best, target):          # G10 re-checked on surface
        return cue_or_abstain(best, missing=["source_leak_unavoidable"])
    return emit(best, text,
                runner_up=validated[1] if len(validated) > 1 else None)


def align(source, target, beam):
    """Enumerate competing globally consistent mappings (gmaps).
    Match hypotheses: relation-relation pairs with compatible family and
    argument types. Hard: one-to-one, parallel connectivity.
    Soft: semantic similarity + pragmatic centrality + trickle-down potential.
    Beam/branch-and-bound over hypotheses sorted by upper bound; deterministic
    tie-breaking by ids. Returns top gmaps with scores and margin."""
    hyps = []
    for sp in source.propositions:
        for tp in target.propositions:
            sim = predicate_similarity(sp, tp)   # explicit ontology, 0..1
            if sim <= 0 or not argument_types_compatible(sp, tp):
                continue
            hyps.append(MatchHyp(sp, tp, sim,
                                 pragmatic=centrality(tp, target)))
    # Search: state = (mapping, matched, used_source, used_target, score_ub)
    # Expand by adding a hypothesis whose forced argument correspondences do
    # not contradict the mapping; prune by upper bound; keep `beam` states.
    # Slot matches are generated separately and can only support cue tier.
    return beam_search(hyps, beam=beam)


def project_border(source, target, gmap, operator):
    """Candidate inferences: source roots not in the mapping whose
    subexpressions intersect it (Forbus et al., 1997). Substitute mapped
    entities; unmapped load-bearing roles become defined skolems or recorded
    missing roles. Already-stated target propositions are matched, not
    projected. Returns a Candidate with matched/projected/assumptions/
    differences/check skeleton for scoring."""
    matched_src = {m.source_prop for m in gmap.matched}
    projected, introduced, assumptions, missing = [], [], [], []
    for root in roots(source.propositions):
        if root.id in matched_src:
            continue
        if not intersects_mapping(root, gmap):
            continue                      # unsupported: not a candidate inference
        prop = substitute(root, gmap.mapping)
        for arg in unmapped_arguments(prop):
            skolem = define_skolem(arg, target)   # type + defining relation
            if skolem is None:
                missing.append(f"unmapped_load_bearing_role:{arg.role}")
            else:
                introduced.append(skolem.entity)
                assumptions.append(skolem.assumption)
                prop = bind(prop, arg, skolem.entity)
        if already_stated(prop, target):
            continue                      # restatement: extrapolation ~ 0
        projected.append(prop)
    return Candidate(operator=operator, mapping=gmap.mapping,
                     matched=gmap.matched, projected=projected,
                     introduced=introduced, assumptions=assumptions,
                     differences=alignable_differences(source, target, gmap),
                     check=derive_check(projected, target),
                     failure_point=weakest_link(projected, gmap),
                     missing=missing)
```

Complexity: frames are small (task + seeded givens). With ≤12 sources, beam ≤16,
and ≤20 propositions per frame, alignment is trivially within current latency
(median ~0.09s in the latest blind; budget headroom is large). Deterministic
tie-breaking by stable ids keeps runs reproducible. Payload: record scores,
mapping, matched/projected ids and missing codes compactly; full graphs stay in
provenance, headline + check + failure point in the visible fields, respecting
the existing payload cap.

## 11. Verbalisation contract

Verbalisation renders the validated graph; it does not invent content.

- **Lead with the mechanism in target terms:** intervention/actor, specific
  predicate, patient/goal, and the governing higher-order relation. Example
  shape (illustrative only, not a template): a sentence stating that changing X
  changes Y *because* the projected relation connects them, with polarity and
  modality preserved (`could` for derived tier, never bare assertion).
- **State the mapping where it matters:** which target entity fills which role,
  especially any introduced entity and its defining relation. The calling agent
  must be able to unpack the headline without reading provenance JSON.
- **State assumptions and differences:** organ substitutions, state transfers,
  and the alignable difference most likely to break the analogy.
- **State the check and failure point:** observable, direction, comparator,
  scope; and the specific weakest link ("if X cannot do Y, the projected
  relation fails first"), derived from the graph — never a fixed tail.
- **No family clause table.** Sentence construction is compositional from
  predicate argument structure: predicate lexicon entry supplies argument roles
  and verb morphology; connectives come from higher-order propositions actually
  in the graph (`because` only for `CAUSE`, `until` only for a threshold/state
  relation, etc.). Same graph ⇒ same wording is honest; different graph ⇒
  different wording by construction. Anti-template audit: skeleton diversity
  over headlines must come from graph diversity, measured by Farhan.
- **Hedging by tier:** derived mechanism is a hypothesis ("could", "check
  whether"); cue is labelled scaffolding; analogy is never proof. Hedging must
  not be used to launder salad — a hedged empty graph is still rejected in
  Section 8 before verbalisation.

## 12. Implementation sequence for Kabir (coordinator checkpoints; no repo edit in this brief)

1. **Frame parser upgrade.** Higher-order propositions from connectives;
   state/property nodes; target goal/problem/constraint/observable parsing;
   predicate lexicon with argument signatures and semantic-similarity ontology.
   Keep parse confidence per proposition. This is the foundation; without it,
   later stages faithfully process the wrong representation.
2. **Candidate type + validator.** Implement `Candidate`, hard gates G1–G12,
   structural salad definition, tier assignment, missing-structure codes.
   Route Path B output through it first (it is closest), then Path A, then
   skeleton promotion. Remove provenance exemptions from the surface gate and
   extend it to `done` as defence-in-depth.
3. **Competing alignment.** Replace greedy kernel merge / greedy entity
   assignment with beam-search gmaps, normalised trickle-down systematicity,
   support/extrapolation, mapping margin. Delete SES as a pass bar; keep its
   components only as recorded diagnostics if useful.
4. **Retrieval quarantine.** MAC content vectors over predicate families;
   surface overlap capped and discarded; source pool no longer limited to
   three surface-sharing clauses when structured sources exist in memory.
5. **Verbalisation from graph + round-trip check.** Retire class-verb
   substitution, generic introduced actors, class joiners, boilerplate
   check/failure tails, and family clause tables for mechanism headlines.
6. **Operators.** Blend, mechanism replacement, inversion, constraint
   toggle, splice, schema instantiation — each behind the same validator,
   in that order, each with Farhan tests before the next.
7. **Confidence recalibration.** Tier-banded computed confidence; aggregate
   calibration reporting by tier after each blind, without fitting to tasks.

Expected honest trajectory: derived count falls first (salad → named
abstention), cue quality rises (real fragments, labelled), then derived
mechanism appears when target frames and source systems are rich enough.
A rise in derived count without a rise in judged mechanism is regression, not
progress, and should be reported as such.

## 13. Tests Farhan should add

All tests are class-level / property-based / synthetic. None uses blind tasks,
blind domains, or expected blind answers.

**Representation and parsing**
1. Connective parsing: `because/so that/until/when` clauses produce higher-order
   propositions with correct argument proposition ids; same-verb recurrence
   produces none.
2. State preservation: a load-bearing property/threshold in a source clause
   survives as a state node; a decorative attribute does not map.
3. Predicate specificity: polysemous verbs keep distinct predicate entries;
   class alone never verbalises.
4. Target frame: goal/problem/wall/beneficiary/forbidden/observable extraction
   on synthetic tasks, including negation scope.

**Alignment invariants (property-based)**
5. One-to-one and parallel connectivity hold for every emitted gmap, over
   randomly generated small frames.
6. Renaming invariance: renaming all entities consistently does not change
   tier/scores (no same-stem or noun-list dependence for mechanism tier).
7. Clause-order invariance: permuting source clause order does not change the
   best candidate's graph (up to ids).
8. Attribute irrelevance: adding decorative attributes to source/target does
   not change alignment or tier.
9. Surface-trap: a surface-similar source with no causal system loses to a
   surface-distant source with the matching system; retrieval score alone never
   raises tier.
10. Ambiguity: two equally good incompatible mappings demote to cue with
    `ambiguous_mapping`, deterministically.

**Candidate quality gates**
11. Restatement: projecting only already-stated propositions cannot reach
    derived mechanism (extrapolation below band).
12. Unsupported invention: projection with no matched substructure cannot reach
    derived mechanism (support below floor).
13. Disconnected clauses: two projected propositions with no shared argument /
    higher-order link are rejected as salad by construction.
14. Generic actor: introduced entity without defining relation is rejected;
    with defining relation + assumption it may pass, counted in penalties.
15. Removal test: decorative entity/proposition causes simplification/rejection.
16. Constraint respect: forbidden means, goal-blocking, problem-causing and
    resource-breaching candidates are rejected, not reworded.
17. Type violation: predicate applied to incompatible argument types is
    rejected or demoted with organ-substitution assumption; never class-verb
    laundered.
18. Falsifiability: mechanism candidate without observable/direction/comparator
    demotes to cue with `no_observable`; check that passes under all outcomes
    is rejected.
19. Source leak fuzz: source-only nouns/predicates/states never appear in
    headline, mind_says, candidates, or supporting fields, across operators.
20. One-word evasion regression class: adding a single on-topic property word
    to a salad graph does not change tier (graph judged, not sentence).
21. Tier honesty: analogy/operator candidate never emits `done`; tier label
    always matches validator output; empty hypothesis text cannot carry
    mechanism tier.
22. Surface gate defence-in-depth: salad shapes input as `done` and as
    analogy-hypothesis are demoted; trigger rate on new-path output reported.

**Scoring and confidence**
23. Systematicity ordering: deep connected system outscores shallow system with
    equal match count; normalisation prevents large-domain count inflation.
24. Support/extrapolation ordering: border projection with strong matched
    substructure outranks weak-support and restatement variants.
25. Novelty×effectiveness: high-novelty zero-coverage candidate scores below
    moderate-novelty high-coverage candidate; salad creativity proxy is zero.
26. Confidence ranking: synthetic mechanism > strong cue > weak cue >
    abstention; no flat confidence across unlike candidates; derived band
    never overlaps grounded correction ranking in a way that puts salad above
    correction (salad cannot be in the band at all).
27. Margin recording: runner-up candidate and margin present in provenance;
    near-tie behaviour deterministic.

**Verbalisation**
28. Round-trip: headline parses back to the same projected graph (predicates,
    roles, polarity, modality) for synthetic candidates across operators.
29. Anti-template: headlines from structurally different graphs have different
    skeletons; headlines from the same graph with renamed entities differ only
    in entity phrases; skeleton diversity reported over a synthetic suite.
30. Check/failure specificity: check names the candidate's observable and
    comparator; failure point names the weakest link in the graph; neither is
    a fixed string across unlike candidates.

**Abstention and robustness**
31. Missing-structure naming: each abstain/cue code in Section 9.1 is produced
    by a synthetic case that lacks exactly that structure, and the curiosity
    question asks for it.
32. Determinism: same input, same output, across runs and dict orderings.
33. Latency/payload: worst-case synthetic frames within budget; payload under
    cap with scores/mapping recorded.
34. Regression suite: all existing tests still pass; correction override,
    numeric gate, reserved-name, and transfer leak protections unchanged in
    behaviour except where this brief explicitly strengthens them.

## 14. Risks, limits, and what not to claim

- **Parsing is the bottleneck.** Without an LLM, frame parsing from free English
  will remain error-prone. Parse confidence and abstention on uncertain
  load-bearing propositions are therefore part of the design, not an afterthought.
  Seeded/structured givens will generate before free-text memory does; say so.
- **Ontology/lexicon coverage.** Predicate signatures and semantic similarity
  need a maintained explicit lexicon. Coverage gaps must demote, not default to
  generic verbs. Lexicon growth is engineering work with tests, not prompt work.
- **Structural quality ≠ truth.** A systematic, coherent, falsifiable candidate
  can still be wrong in the target. Derived tier, checks, failure points and
  retraction on contradiction exist for this reason. Analogy is not proof.
- **Creativity claims.** Passing novelty×effectiveness proxies does not prove
  creativity in any historical or human sense. Claim only: composed mechanism
  hypotheses with measured support, coverage and falsifiability.
- **Abstention may rise before generation does.** That is acceptable only if
  missing-structure naming shows exactly what representation/retrieval work
  would convert abstentions into candidates. Silence without diagnosis is not
  progress.
- **No consciousness/human-like claims.** Nothing here changes the honest grade
  by itself. Grade movement requires future blind evidence: mechanism from
  composed generation, transfer mechanism at last, derived tier majority
  non-salad, confidence ranking correctness.

## References

Verification status is stated per source in Section 2. Only sources marked
FULL TEXT READ or PRIMARY TEXT IN SEARCH RESULT support design decisions.

- Falkenhainer, B., Forbus, K. D., & Gentner, D. (1989). The structure-mapping
  engine: Algorithm and examples. *Artificial Intelligence, 41*(1), 1–63.
  https://doi.org/10.1016/0004-3702(89)90077-5
- Fauconnier, G., & Turner, M. (1998). Conceptual integration networks.
  *Cognitive Science, 22*(2), 133–187.
  https://doi.org/10.1016/S0364-0213(99)80038-X
- Forbus, K. D., & Gentner, D. (1989). Structural evaluation of analogies: What
  counts? *Proceedings of the Eleventh Annual Conference of the Cognitive
  Science Society*.
- Forbus, K. D., Gentner, D., Everett, J. O., & Wu, M. (1997). Towards a
  computational model of evaluating and using analogical inferences.
  *Proceedings of the Nineteenth Annual Conference of the Cognitive Science
  Society*, 229–234.
- Forbus, K. D., Gentner, D., & Law, K. (1995). MAC/FAC: A model of
  similarity-based retrieval. *Cognitive Science, 19*(2), 141–205.
- Gentner, D. (1983). Structure-mapping: A theoretical framework for analogy.
  *Cognitive Science, 7*(2), 155–170.
  https://doi.org/10.1207/s15516709cog0702_3
- Gentner, D., Rattermann, M. J., & Forbus, K. D. (1993). The roles of
  similarity in transfer: Separating retrievability from inferential soundness.
  *Cognitive Psychology, 25*(4), 524–575.
- Holyoak, K. J., & Thagard, P. (1989). Analogical mapping by constraint
  satisfaction. *Cognitive Science, 13*(3), 295–355.
  https://doi.org/10.1207/s15516709cog1303_1
- Runco, M. A., & Jaeger, G. J. (2012). The standard definition of creativity.
  *Creativity Research Journal, 24*(1), 92–96.
  https://doi.org/10.1080/10400419.2012.650092
- Thagard, P. (1989). Explanatory coherence. *Behavioral and Brain Sciences,
  12*(3), 435–467.

Abstract/secondary only, excluded from design (Section 2.8):

- Boden, M. A. (2004). *The Creative Mind: Myths and Mechanisms* (2nd ed.).
  Routledge.
- Popper, K. R. (1959). *The Logic of Scientific Discovery*. Hutchinson.
- Ritchie, G. (2007). Some empirical criteria for attributing creativity to a
  computer program. *Minds and Machines, 17*(1), 67–99.
  https://doi.org/10.1007/s11023-007-9066-2

Internal sources: team roster `~/workspace/jagmind-team-roster.md`; blueprints
`~/workspace/user/files/paise_2.txt` (Phase 2, Parts 1–18) and
`~/workspace/user/files/JAGMind_Phase3.txt` (Phase 3, Stages 18–27); class-level
evidence from `qazi-blind5-20261230.md` and `mahnoor-reaudit5-20261230.md`;
read-only code inspection of `task_engine.py`, `predict.py`, `deep_mind.py` at
HEAD `bd85f93`. No blind task content was used as a design target.

— Arham (Research) + Ayaan (Creative & Imagination)
