# Analogical mechanism-headline generation — research brief

Date: 2026-12-29. Authors: Arham (Research Dept) + Ayaan
(Creative & Imagination Dept), JagMind team. Owner: Mohammad
Ismail. Repo HEAD at writing: 57d97c7. Read-only on code: this
brief + PDF only; no commit (Kabir/Daniyal commit).

Blueprint: JAGMind_Phase3.txt read entirely. Relevant stages:
18 advanced creative thinking, 19 deep associative intelligence
(original mechanism, underlying principle, similarities,
differences, adaptation, why it might work, where the analogy
fails), 20 imagination, 21 idea development, 22 how-to-achieve,
23 critical evaluation, 24 adaptive strategy, 25 discovery.
JagMind is a THINKING system, not execution. Analogy is never
proof; simulated is never measurement.

Target weakness (Phase 3 mini, author-scored): done 1/12,
abstain 11, wrong 0. Structured cues and critical scaffolding
surface, but no mechanism headline is generated on creative /
association / transfer tasks. This brief designs that missing
step from verified literature. Constraints held throughout:
no LLM inside JagMind, no ML component, no templates (no fixed
frame with nouns swapped), English-only mind, calling agent
verbalises/proposes/criticises; JagMind supplies structure.

## 1. Diagnosis: why the headline abstains today (code-grounded)

1. Candidates are word bags, not mechanisms.
   `compose_candidates` (task_engine.py:6190) builds entities
   from memory word lists + goal words; its moves carry bridge
   relation types `combined_with`, `transferred_to`, `inverted`,
   `relaxed_constraint`, `decomposed_goal`
   (task_engine.py:6263-6391). `_candidate` marks exactly those
   types thin (task_engine.py:6151-6188).
2. Recombination then strips what little structure exists.
   `extract_mechanism` (predict.py:1431) correctly refuses to
   mint relations from word adjacency: untyped bridge labels
   yield no relations, so a typical creative candidate extracts
   to entities only, `thin=True`. `recombine_mechanisms`
   (predict.py:1513) runs its eight operators over that empty
   structure; `template_only` is set when actions+relations=0
   (predict.py:1596), and the differentiation gate collapses
   identical resulting mechanisms (predict.py:1764). Honest,
   but nothing headline-shaped can come out.
3. Role mapping is order-based, not constraint-based.
   `_map_entity` (predict.py:1481) maps source entities to
   target entities round-robin (`len(mapping) % len(targets)`),
   which can map two source roles onto one target entity and
   ignores relational position. Only action preconditions get
   property-fit mapping (`_transfer_actions`, predict.py:1491).
   This violates one-to-one correspondence and parallel
   connectivity (Section 3), so even a typed source would map
   arbitrarily.
4. Stage 19 analysis is not in the production path and does
   not compute a mapping. `deep_association_analysis`
   (predict.py:1814) is called only from
   tests/test_phase3_cognition.py:19, never from task_engine.
   Its `underlying_principle` is the first relation's label or
   None (predict.py:1831), `similarities` is entity word
   overlap (surface, not relational), `adaptation` is a list
   of unmapped roles (`role_mapping_needed`), and failure
   points are three fixed strings. It describes an analogy;
   it does not perform one.
5. Idea development wraps candidates without a headline slot.
   `idea_development` (predict.py:1979) attaches framing,
   how-to-achieve (predict.py:1930) and critical evaluation
   (predict.py:1881) to each candidate, wired in the loop at
   task_engine.py:7188, but no field carries a projected
   mechanism statement. Scaffolding without a claim.
6. The headline path needs a lived lever. `_synthesise_idea`
   (task_engine.py:2710) headlines an actionable episode or a
   lever/outcome arrow quoted from evidence; a creative task
   with no such unit returns empty and the caller falls to
   hypothesis/operator routes or abstains
   (task_engine.py:14317-14410). `_idea_anchor_gate`
   (task_engine.py:9496) then requires any headline to name
   the task's domain, goal and defining anchors — so a
   source-domain wording would fail even if generated.

Conclusion: the missing organ is analogical projection —
align a typed source mechanism with the task's stated target
frame, project the unmapped part of the source system onto
target entities as a candidate inference, and verbalise that
projection from its slots. The literature below is exactly
the science of that organ.

## 2. Verified literature (20 works)

Verification rule (Arham): authors, year, venue checked via
web search against publisher/author/university copies.
Unverified works are excluded. Access marks: [full] author or
university full text seen; [abstract] paywalled, abstract /
metadata only — claims below stay within the abstract.

Structure-mapping and alignment:
- Gentner (1983), Structure-mapping: A theoretical framework
  for analogy, Cognitive Science 7(2), 155-170. [full]
- Falkenhainer, Forbus & Gentner (1989), The structure-mapping
  engine: Algorithm and examples, Artificial Intelligence 41,
  1-63. [full]
- Clement & Gentner (1991), Systematicity as a selection
  constraint in analogical mapping, Cognitive Science 15(1),
  89-132. [full]
- Gentner & Markman (1997), Structure mapping in analogy and
  similarity, American Psychologist 52(1), 45-56. [full]
- Gentner (2010), Bootstrapping the mind: Analogical processes
  and symbol systems, Cognitive Science 34(5), 752-775. [full]
- Forbus, Gentner & Law (1995), MAC/FAC: A model of
  similarity-based retrieval, Cognitive Science 19(2),
  141-205. [full]

Analogical problem solving, schema induction, constraints:
- Gick & Holyoak (1980), Analogical problem solving,
  Cognitive Psychology 12(3), 306-355. [full]
- Gick & Holyoak (1983), Schema induction and analogical
  transfer, Cognitive Psychology 15(1), 1-38. [full]
- Catrambone & Holyoak (1989), Overcoming contextual
  limitations on problem-solving transfer, J. Experimental
  Psychology: Learning, Memory, and Cognition 15(6),
  1147-1156. [full]
- Holyoak & Thagard (1989), Analogical mapping by constraint
  satisfaction, Cognitive Science 13(3), 295-355. [full]
- Spellman & Holyoak (1996), Pragmatics in analogical
  mapping, Cognitive Psychology 31(3), 307-346. [full]

Relational abstraction / schema induction, computational:
- Kuehne, Forbus, Gentner & Quinn (2000), SEQL: Category
  learning as progressive abstraction using structure mapping,
  Proc. Cognitive Science Society 2000. [full]
- Doumas, Hummel & Sandhofer (2008), A theory of the
  discovery and predication of relational concepts,
  Psychological Review 115(1), 1-43. [full]

Conceptual blending:
- Fauconnier & Turner (1998), Conceptual integration
  networks, Cognitive Science 22(2), 133-187. [full]
- Veale & O'Donoghue (2000), Computation and blending,
  Cognitive Linguistics 11(3/4), 253-281. [abstract]

Design-by-analogy:
- Goel (1997), Design, analogy, and creativity, IEEE Expert
  12(3), 62-70. [abstract]
- Chakrabarti, Sarkar, Leelavathamma & Nataraju (2005), A
  functional representation for aiding biomimetic and
  artificial inspiration of new ideas, AI EDAM 19(2), 113-132.
  [abstract]
- Chan, Fu, Schunn, Cagan, Wood & Kotovsky (2011), On the
  benefits and pitfalls of analogies for innovative design,
  J. Mechanical Design 133(8), 081004. [full]
- Fu, Murphy, Yang, Otto, Jensen & Wood (2015), Design-by-
  analogy: Experimental evaluation of a functional analogy
  search methodology, Research in Engineering Design 26(1),
  77-95 (online 2014). [abstract]
- Vasconcelos & Crilly (2016), Inspiration and fixation:
  Questions, methods, findings, and challenges, Design
  Studies 42, 1-32. [abstract/open-access record]

## 3. Mechanism -> computational design for JagMind

### 3.1 Relations map, attributes do not (Gentner 1983;
### Gentner & Markman 1997)

Finding: an analogy asserts that a relational structure from
a base domain applies in a target domain. Object attributes
do not transfer; relations, and relations between relations
(higher-order relations such as cause), do. Literal similarity
shares attributes + relations; analogy shares relations only.
Alignable differences are differences connected to the common
system; they matter more than non-alignable ones.

Design: JagMind's source pool for headline generation admits
only typed relational structure — relations with named
arguments, actions with preconditions/effects, constraints —
never word overlap. This keeps the existing honesty rule in
`extract_mechanism` (predict.py:1443) and extends it: entity
word overlap (`similarities` in predict.py:1834) is demoted
to a retrieval cue, never evidence. Alignable differences
(mapped role, different stated property/constraint in target)
become the named `analogy_failure_points`, replacing the
three fixed strings at predict.py:1844.

### 3.2 Structural alignment: kernels, one-to-one, parallel
### connectivity, systematicity (Falkenhainer et al. 1989;
### Clement & Gentner 1991)

Finding: SME builds local match hypotheses between base and
target predicates, coalesces them into structurally
consistent kernels, merges kernels into maximal mappings, and
projects candidate inferences. Constraints: one-to-one
correspondence (each element maps to at most one counterpart)
and parallel connectivity (arguments of matching predicates
must themselves correspond). Systematicity: a predicate
embedded in a common system of relations — especially under a
higher-order causal relation — is preferred over an isolated
match (Clement & Gentner 1991, three experiments).

Design (new alignment step, predict.py, beside
`recombine_mechanisms`):
- Inputs: source mechanism (typed relations/actions) and
  target frame (Section 4, Stage A). Both are small
  (entities capped at 8 today), so exact search is cheap.
- Match hypotheses: source relation <-> target relation or
  target slot when predicate family matches (cause / enable /
  prevent / block / flow / contain / transform / compare —
  an explicit, inspectable family table, not learned) and
  argument roles are compatible. Attribute matches score 0.
- Kernels: a match plus the argument correspondences it
  forces (parallel connectivity). Merge kernels greedily by
  systematicity score; reject any merge that breaks
  one-to-one. This replaces round-robin `_map_entity`
  (predict.py:1481) for headline generation; property-fit
  (predict.py:1491) becomes one compatibility signal among
  several, not the only one.
- Systematicity score: connected mapped relations weighted
  by depth under higher-order relations; isolated single
  relation = low. This score, not word overlap, ranks
  candidate sources and sets confidence tier.
- Candidate inference: a source relation whose arguments are
  mapped (or map onto the goal/wall slot) but which has no
  target counterpart. That projection IS the mechanism
  headline content. No candidate inference -> no headline,
  cue tier only. This is the single most important addition:
  today nothing projects.

### 3.3 Multi-constraint mapping: structure, semantics,
### pragmatics (Holyoak & Thagard 1989; Spellman & Holyoak
### 1996)

Finding: ACME treats mapping as constraint satisfaction
among structural isomorphism, semantic similarity of
predicates, and pragmatic centrality (elements important to
the analogist's purpose). Goals influence mapping itself,
not only pre/post stages (Spellman & Holyoak 1996); many-to-
one mappings occur in humans but signal goal-irrelevant
material.

Design: score each kernel merge with three named terms —
structural (systematicity, 3.2), semantic (predicate-family
distance; identical predicate > same family > unrelated=0),
pragmatic (mapped element touches goal outcome, stated wall,
or beneficiary slot). Fixed weights, bounded deterministic
relaxation or greedy merge with tie-break by total score;
this is arithmetic over explicit constraints, not ML.
Many-to-one is forbidden in headline generation (stricter
than human): a many-to-one need is reported as an unmapped
role, not silently collapsed — that collapse is precisely
today's round-robin bug.

### 3.4 Noticing, mapping, applying; schema induction needs
### comparison (Gick & Holyoak 1980, 1983; Catrambone &
### Holyoak 1989)

Finding: transfer fails mostly at noticing. A hint to use the
source raised solution rates sharply (1980). Inducing a
schema from a single analog via summarisation, a verbal
principle statement, or a diagram did not notably help;
comparing two analogs and describing their similarities did,
and schema quality predicted transfer (1983). Transfer
survived context shift and delay when three analogs, schema-
oriented questions, and target wording emphasising the shared
structural feature were combined (Catrambone & Holyoak 1989).

Design:
- Noticing is JagMind's job, not the caller's: retrieval
  (3.5) must surface sources by relational/function overlap
  even with zero surface overlap, and the record must say
  why this source was noticed (shared predicate system).
- Principle extraction: with >=2 sources sharing a relational
  system, the principle is their intersection — common
  relations kept, differing entities replaced by role
  variables (eliminative induction). With one source, the
  principle is the higher-order relation governing its
  system, labelled `single_source`, confidence capped lower.
  A verbal principle alone never headlines (1983 warning):
  headline requires the mapped system + candidate inference.
- Schema-oriented questions become internal checks before
  projection: what changes, what blocks it, what does it
  cost, who benefits — answered from slots or named unknown.
  These reuse `critical_evaluation` questions
  (predict.py:1917) as gates, not decoration.

### 3.5 Retrieval: cheap filter, structural filter (Forbus,
### Gentner & Law 1995)

Finding: MAC/FAC — a non-structural content-vector stage
filters memory cheaply; SME then structurally matches the
handful that pass. Retrieval in humans is surface-biased;
purely structural remindings are rare but real.

Design: two-stage source retrieval over memories, procedures
and world-model mechanisms. Stage 1 (MAC-like): deterministic
predicate/function count vectors (relation types, action
effect properties, function verbs) — dot product against the
target frame's needed functions; keep top-k plus any source
sharing a higher-order relation with the target. Stage 2
(FAC-like): full alignment (3.2) on survivors only. Latency
stays bounded; surface-similar but structurally empty sources
are filtered by Stage 2 and reported as such. No embeddings,
no ML: counts over explicit predicates.

### 3.6 Progressive abstraction and relational predication
### (Kuehne et al. 2000; Doumas et al. 2008; Gentner 2010)

Finding: SEQL forms generalisations by successive structural
comparison: expressions found across exemplars are kept with
probabilities; the generalisation is the abstracted common
structure. DORA: comparing two instances and mapping
corresponding elements lets shared role structure be isolated
as an explicit predicate that can take new arguments;
comparison bootstraps relation discovery. Gentner (2010):
comparison yields abstraction, re-representation, inference
projection and difference detection; relational language
supports alignment.

Design: JagMind stores induced schemas as first-class memory
records: role variables, relation system, support count,
source memory ids, per-relation support proportion (SEQL-
style, deterministic counting). A schema with support >=2 is
a reusable source for future tasks — this is how creative
performance compounds instead of restarting per task.
Re-representation: when alignment fails, retry once with
target entities re-described by their stated roles
(beneficiary / resource / wall / outcome) before abstaining;
the retry is named in the record. Speculation never becomes
fact in consolidation (Phase 3 Stage 26): schemas carry
provenance and maturity, never `proven`.

### 3.7 Conceptual blending: selective projection, emergent
### structure (Fauconnier & Turner 1998; Veale & O'Donoghue
### 2000)

Finding: blending projects structure selectively from input
spaces into a blend, guided by a generic space of shared
structure; through completion and elaboration the blend
develops emergent structure present in neither input.
Optimality principles include integration, topology
(relations preserved), unpacking (inputs recoverable from
the blend) and relevance. Veale & O'Donoghue argue a
computational model (Sapper) can run integration networks
over structured descriptions. [Veale: abstract only]

Design: the blend record is the developed idea: input 1 =
source mechanism, input 2 = target frame, generic space =
induced schema / shared relation system, blend = projected
mechanism instantiated on target entities. Selective
projection is explicit: list projected relations and dropped
source relations with reasons (attribute, wall conflict,
unmapped role). Emergent structure — e.g. an interaction
effect between projected mechanism and a stated target
constraint — is allowed but labelled `emergent_hypothesis`,
never evidence. Unpacking check: from the blend record alone,
source and target must be reconstructable (provenance ids +
mapping table); if not, the blend is rejected as a fake
bridge. Topology check = parallel connectivity already
enforced in 3.2.

### 3.8 Design-by-analogy: function-first search, distance,
### fixation (Goel 1997; Chakrabarti et al. 2005; Chan et al.
### 2011; Fu et al. 2015; Vasconcelos & Crilly 2016)

Findings: Goel frames creative design analogy over
structure-behaviour-function models: remind, map, transfer,
adapt. SAPPhIRE represents systems causally (State change,
Action, Part, Phenomenon, Input, oRgan, Effects) so biological
and artificial systems can be searched at matched abstraction
levels [abstract]. Far-field, less-common examples raised
novelty and quality variability; near/common examples risk
fixation (Chan et al. 2011). Functional-vector analogy search
over patents improved novelty, not quantity (Fu et al. 2015)
[abstract]. Example exposure can fixate: ideas conform to the
stimulus, fluency/diversity drop (Vasconcelos & Crilly 2016
review) [abstract].

Design:
- Slot schema for mechanisms borrows SAPPhIRE-lite:
  state_change, action, part/organ, effect/phenomenon, input,
  output — mapped onto existing action preconditions/effects
  (predict.py:1491) so no new representation is invented.
  Search matches at the same abstraction level: function/
  effect first, part last.
- Distance policy: prefer far-field sources (different domain
  vocabulary) with strong systematicity for novelty, but keep
  one near source when feasibility is thin; report distance
  and commonness (support count) on the record (Chan et al.).
- Fixation guard: source surface entities never appear in the
  headline unless task-stated; candidate set must span >=2
  distinct relation systems or the record says diversity
  failed. Quantity is not the metric; one mechanism headline
  + named alternatives beats eight relabelled copies (the
  existing differentiation gate, predict.py:1764, stays).

## 4. Concrete pipeline for Kabir (Engineering)

All inside existing files (25 root .py cap respected):
alignment + projection in predict.py beside
`recombine_mechanisms` (predict.py:1513) and
`deep_association_analysis` (predict.py:1814); wiring in
task_engine.py loop beside recombination (task_engine.py:7135)
and idea development (task_engine.py:7188). Additive API
fields only; payload cap 15500 unchanged — compact projection
like `_compact_idea_development` (task_engine.py:7474).

Stage A — Target frame (slots from the task itself).
Extract only what the task states: beneficiary, object/
system, goal outcome, wall/constraint, forbidden means,
resource, stated quantities, stated relations (existing
parsers: goal terms, negated terms, domain words behind
`_idea_anchor_gate`, task_engine.py:9496). Unstated slots are
named unknowns, never filled. Frame = target dgroup:
entities with roles + stated relations + needed function.

Stage B — Source mechanisms (slots from memory).
Candidates: retrieved memories, stored procedures
(`procedures_for`, used at task_engine.py:6324), world-model
actions, stored schemas (3.6). Admit only typed structure:
>=2 connected relations, or 1 higher-order relation + an
action with precondition/effect. Word-bag sources stay cue
material. Each source carries memory ids (provenance).

Stage C — Retrieval (MAC/FAC, 3.5). Predicate/function count
filter -> top-k; structural alignment on survivors. Report
noticed-because: shared predicate system, distance,
commonness.

Stage D — Alignment (3.2 + 3.3). Match hypotheses, kernels,
one-to-one + parallel connectivity enforced, systematicity +
semantic + pragmatic scoring. Output: mapping table
(source role -> target entity), mapped relation system,
alignable differences, unmapped roles.

Stage E — Principle / schema (3.4 + 3.6). >=2 aligned sources
-> intersection schema with role variables and support
proportions; 1 source -> governing higher-order relation,
`single_source` cap. Store schema record with provenance.

Stage F — Projection / adaptation (candidate inference).
Project each unmapped source relation whose arguments map
(or land on goal/wall slots) onto target entities. Adaptation
repairs are explicit and named: organ/part substitution
(target entity filling a part role), quantity scaling to
stated numbers, polarity kept unless task states inversion.
Each repair adds a named assumption with confidence. Check
against wall, forbidden means, stated quantities; a
projection contradicting the wall is rejected, not reworded.
Blend record assembled per 3.7 with selective-projection and
emergent-hypothesis labels.

Stage G — Headline verbalisation without templates.
Compose from slots the way `_synthesise_idea`
(task_engine.py:2710) composes from evidence units:
construction is selected by the projected relation type,
its polarity, the constraint kind and the goal verb — cause-
first when the higher-order relation is causal and the wall
is the defining anchor, beneficiary-first when the trait/
beneficiary is the defining anchor, constraint-first when a
stated quantity binds. Every content word carries provenance:
task-stated / mapped-role / source-relation. Source surface
nouns are banned unless task-stated (fixation guard, 3.8).
The headline must pass `_idea_anchor_gate`
(task_engine.py:9496) unchanged — domain, goal and defining
anchors named in the task's own terms. If composition cannot
name them from slots, abstain to cue tier; never pad with
generic words. Calling agent may re-verbalise; JagMind's
slots are the claim.

Stage H — Tiering, confidence, abstention (wrong stays 0).
- mechanism tier (headline, status done): >=2 mapped
  connected relations OR 1 higher-order + candidate
  inference; one-to-one and parallel connectivity hold;
  anchor gate passes; wall not contradicted; thin=False;
  template_only=False. Confidence derived from systematicity,
  schema support, alignable-difference penalty, and simulated
  robustness when the projected actions instantiate on the
  world model (existing simulation path, predict.py:1543).
  Maturity tier from `_maturity` (predict.py:1804): analogy
  alone is at most theoretical/plausible, never evidenced.
- cue tier (structured slots, low_confidence with named
  missing slot): alignment partial, single isolated relation,
  unmapped load-bearing role, or no candidate inference.
  This is today's behaviour, kept honest.
- abstain: no typed source, surface-only similarity, or
  projection contradicts wall/forbidden. Reason names the
  exact missing structure so curiosity/exploration dispatch
  can ask for it (Stage 24, predict.py:2020).

Wire `deep_association_analysis` into the loop as the Stage
19 surface over the real alignment (mapping table replaces
`role_mapping_needed`; alignable differences replace fixed
failure strings; `underlying_principle` = Stage E schema,
not first relation label). Keep `analogy_is_proof=False`.

## 5. Failure points and fake-bridge guards

- Surface lure: high word overlap, no shared relation system
  -> Stage 2 alignment score near zero; cue at most.
  (Gentner 1983; MAC/FAC surface bias, Forbus et al. 1995.)
- Word-adjacency minting: bridge path words are not relations
  (existing rule, predict.py:1443) — keep; headline path must
  not reintroduce it via headline_rels or skeletons.
- Many-to-one collapse: forbidden (3.3); unmapped role named.
- Transfer-to-self: source == target domain/entities ->
  rejected as cross-domain (existing guard,
  task_engine.py:6284); same for schema support counting.
- Isolated-relation headline: single relation without system
  -> cue tier (Clement & Gentner 1991 systematicity).
- Principle-only headline: verbal principle without mapped
  system -> cue tier (Gick & Holyoak 1983).
- Fixation: source nouns in headline, single relation system
  across candidates, near/common source only -> diversity
  failure named (Chan et al. 2011; Vasconcelos & Crilly 2016).
- Emergent-structure smuggling: blend novelty labelled
  hypothesis; unpacking check must reconstruct inputs
  (Fauconnier & Turner 1998).
- Template drift: batch frame-share audit over headlines
  (existing anti-template tests); construction must vary with
  relation type/polarity/anchor kind, and noun-swap must not
  change structure validity. A fixed frame with swapped nouns
  fails review even if each headline reads well.
- Confidence inflation: analogy != proof, simulation !=
  measurement, schema support != truth. Maturity caps hold.

## 6. Acceptance tests (Farhan; Qazi Sahab judges blind)

Unit (fresh fixtures, no tuning on blind tasks):
1. Alignment constraints: cross-mapping case (identical
   surface entity in different roles) maps by role, not by
   name; many-to-one merge rejected; parallel-connectivity
   violation rejected.
2. Systematicity: embedded relation beats isolated equally
   plausible relation in source ranking.
3. Surface lure: word-overlap source with no typed relations
   yields cue/abstain, never headline; word-bag candidate
   stays thin/template_only (regression: recombination
   honesty tests).
4. Projection: source system with one unmapped relation
   whose arguments map produces exactly that candidate
   inference on target entities; wall-contradicting projection
   rejected with reason.
5. Schema induction: two sources sharing a system induce
   role-variable schema with support counts; single source
   capped `single_source`; schema reuse on a third task.
6. Headline gates: anchor gate pass required; source surface
   noun absent unless task-stated; provenance for every
   content word; noun-swap invariance; frame-share across a
   batch below the existing anti-template threshold.
7. Payload/latency: compact record, cap 15500 holds,
   alignment bounded (entities <=8, top-k sources), deep
   tasks only (selective activation, Stage 24/27).

Blind evaluation (independent, fresh tasks, mechanism / cue /
abstain / wrong counted separately):
- Creative, distant-association, cross-domain transfer,
  hypothetical, novel-idea and how-to-achieve categories
  (Phase 3 Section 5), baseline vs new build, same tasks.
- Success = mechanism-tier headlines rise from the Phase 3
  mini baseline (done 1/12, abstain 11) with wrong not rising
  above 0 on the creative set and no regression on numeric/
  roster/tradeoff sets. Cue-tier answers count as cue, never
  rounded up to mechanism. Author-scored minis are labelled
  author-scored; only Qazi Sahab's blind count is the grade.
- Report raw counts, methodology, limitations. No grade
  inflation; transformation is claimed only on blind evidence.

## 7. Honest limits

- Literature is human cognition + symbolic models; it
  licenses the design, not a performance promise. SME/ACME
  assume structured representations are given — JagMind's
  bottleneck remains extracting typed relations from memory
  text without an LLM. Where extraction is thin, cue tier is
  the correct output, and headline rate will stay bounded by
  memory structure quality (Zoya's selective encoding and
  procedural records are load-bearing here).
- Four design/blending sources are abstract-only (marked);
  no design element rests solely on them — SAPPhIRE-lite and
  fixation guards are corroborated by full-text sources.
- Blending's emergent structure is the least constrained
  step; the unpacking + labelling guards are mandatory, and
  Mahnoor (Security & Safety) should audit emergent claims
  for template/jhooth before any headline ships.

## 8. References

Chan, J. et al. (2011). J. Mechanical Design 133(8), 081004.
Catrambone, R. & Holyoak, K. J. (1989). JEP:LMC 15(6),
1147-1156.
Chakrabarti, A. et al. (2005). AI EDAM 19(2), 113-132.
[abstract]
Clement, C. A. & Gentner, D. (1991). Cognitive Science 15(1),
89-132.
Doumas, L. A. A., Hummel, J. E. & Sandhofer, C. M. (2008).
Psychological Review 115(1), 1-43.
Falkenhainer, B., Forbus, K. D. & Gentner, D. (1989).
Artificial Intelligence 41, 1-63.
Fauconnier, G. & Turner, M. (1998). Cognitive Science 22(2),
133-187.
Forbus, K. D., Gentner, D. & Law, K. (1995). Cognitive
Science 19(2), 141-205.
Fu, K. et al. (2015). Research in Engineering Design 26(1),
77-95. [abstract]
Gentner, D. (1983). Cognitive Science 7(2), 155-170.
Gentner, D. (2010). Cognitive Science 34(5), 752-775.
Gentner, D. & Markman, A. B. (1997). American Psychologist
52(1), 45-56.
Gick, M. L. & Holyoak, K. J. (1980). Cognitive Psychology
12(3), 306-355.
Gick, M. L. & Holyoak, K. J. (1983). Cognitive Psychology
15(1), 1-38.
Goel, A. K. (1997). IEEE Expert 12(3), 62-70. [abstract]
Holyoak, K. J. & Thagard, P. (1989). Cognitive Science 13(3),
295-355.
Kuehne, S. E. et al. (2000). Proc. Cognitive Science Society.
Spellman, B. A. & Holyoak, K. J. (1996). Cognitive Psychology
31(3), 307-346.
Vasconcelos, L. A. & Crilly, N. (2016). Design Studies 42,
1-32. [abstract]
Veale, T. & O'Donoghue, D. (2000). Cognitive Linguistics
11(3/4), 253-281. [abstract]
