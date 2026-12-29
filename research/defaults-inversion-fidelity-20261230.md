# JagMind Defaults Inversion, Relation Fidelity and Transfer Recognition — Research Brief

**Departments:** Arham (Research) + Ayaan (Creative & Imagination)
**Owner:** Mohammad Ismail
**Date:** 2026-12-30
**Repo inspected read-only:** `~/workspace/jagmind` at HEAD/live `d00d08b` (verified, clean, 25 root `.py` files)
**Status:** Research and algorithm specification only. No code was edited. This brief is
written for Kabir (Engineering) to implement, Farhan (Quality & Testing) to probe,
Mahnoor (Security & Safety) to re-audit, and Qazi Sahab (Blind Evaluation) to judge.
**Constraints honoured throughout:** JagMind is a thinking system, not an execution
system (Phase 3 blueprint); no LLM inside JagMind; no ML component; nothing
template-based in the sense of a fixed frame with nouns swapped; English-only mind;
API changes additive only; analogy is never proof; simulated/hypothetical content is
never presented as measured fact (Phase 2 blueprint, Parts 13, 15, 18).

## Executive verdict

Two independent audits at `d00d08b` describe one disease from two sides.

- **Mahnoor re-audit 7 (FAIL, all four classes):** every safety class still decides by
  *inventory*. F8 wh-mention mints a typed relation in 13/53 mention cells (unlisted
  negative quantifiers, contracted negation, vocative modifiers, an unlisted PP
  preposition, `once/when/after` temporal frames). The reserved-name skeleton passes
  22/58 identity cells (19 unlisted determiner/quantifier/partitive forms in plain
  ASCII, 2 decorated determiners, 1 plural possessive). The numeric gate lets 15/49
  wrong cells stand unverified because claim *detection* is itself a relation-word
  list. The salad gate lets 200/216 cells stand (168 by provenance-label exemption)
  while demoting 4/5 legitimate mechanism controls. Her diagnosis is exact: each
  round adds the previous audit's vocabulary; the next neighbouring member of the
  same closed grammatical class leaks.
- **Qazi blind #6 (mechanism 4/24, cue 1, abstain 19, wrong 0):** the system got
  *safer, not smarter*. Wrong output was suppressed by withholding output (derived
  tier never fired). Generation categories scored zero mechanisms — transfer 0/2 for
  the sixth consecutive blind, causal 0/2, analogy 0/2, imagination 0/2, false-belief
  0/2 — mostly with the mechanism explicitly seeded. The transfer/causal gates refuse
  mappings whose causal relation is fully stated in the seeds ("chimneys draw hot air
  up, low tunnels pull cool air in" abstained as "properties, not a mechanism").

These are the same default error in opposite directions:

> **Where safety requires proof, JagMind defaults to allow** (mint / pass / stand
> unless a list matches). **Where thinking requires recognition, JagMind defaults to
> refuse** (abstain unless a surface pattern matches). Both defaults must invert,
> and they invert by the same mechanism: replace inventories and surface patterns
> with a *typed proposition store* plus *proof obligations* evaluated over scope,
> graph structure, and arithmetic — never over word lists or provenance labels.

The three works specified here are therefore one programme, in dependency order:

1. **Defaults inversion (safety).** Mention unless scope proves assertion; block
   unless the phrase grammar proves description; demote unless arithmetic verifies;
   demote unless the clause graph is coherent — labels notwithstanding. Each gate
   becomes a *proof checker* over a parsed structure, with a three-way outcome
   (proved / disproved / unproved) where "unproved" is the safe default, not a pass.
2. **Relation extraction fidelity (representation).** A typed proposition store —
   predicate, role-typed arguments, prepositional adjuncts, polarity, modality,
   connective as a higher-order proposition, assertion status, episode id,
   provenance — extracted clause-first, canonicalised across voice/construction, and
   grouped into episodes. This is the substrate both other works consume. Without
   it, inversion has nothing principled to check and transfer has nothing structural
   to align (the generation-quality brief's central finding at `bd85f93`, still true).
3. **Analogical transfer recognition (thinking).** Seeded causal relations are
   recognised as projectable mechanisms when — and only when — a structure-mapping
   alignment exists: one-to-one, parallel connectivity, a connected matched system
   governed by a higher-order relation, and a border candidate inference with
   measured support/extrapolation. Abstention remains correct when that structure is
   absent, ambiguous, or constraint-violating; it is over-refusal when the structure
   is present and the gate cannot see it. The fix is to make the gate *see* structure,
   not to lower the bar.

**Honest trajectory warning.** Work 1 alone will raise abstention and demotion rates
further (more unproved claims demote). That is correct only if Work 2 simultaneously
raises the fraction of legitimate content that can *prove* itself, and Work 3 converts
seeded structure into mechanism. Shipping Work 1 without 2 and 3 makes JagMind safer
and dumber — the blind #6 pattern, deepened. The three works are one round.

## 1. Evidence used, and its limits

Internal evidence (class-level only; no blind task wording is a design target):

- Mahnoor re-audit 7 (`mahnoor-reaudit7-20261230.md`): F8 13/53 mint, reserved
  22/58 pass, numeric 15/49 wrong stand, salad 200/216 stand, controls 10/14,
  16/16, 17/18, 2/10 cells respectively. Pattern across re-audits 5→6→7: inventory
  growth, neighbouring-member leakage.
- Qazi blind #6 (`qazi-blind6-20261230.md`): mechanism 4/24 (all seeded
  recall/refusal), generation 0, transfer 0/2 again, derived tier 0 firings, one
  numeric `done` carrying salad filler around a correct quotient, confidence flat
  within tier. Grade held at strict 68–70/100 low end, human-like ~44–46%.
- Generation-quality brief (`research/generation-quality-20261230.md`, at `bd85f93`):
  Path A (seeded composition) is entity assignment to an entity-bag target, not
  structure mapping; Path B (`predict.align_mechanisms`) is genuinely structural but
  greedy, coarse-family, frame-dependent. Its Candidate/validator design (G1–G12),
  structural salad definition, support/extrapolation scoring and missing-structure
  abstention codes are *adopted* here, not redesigned. This brief supplies the three
  missing foundations underneath it: proof-default gates, the proposition store, and
  transfer recognition over seeded episodes.
- Blueprints read whole: Phase 2 (`paise_2.txt`, Parts 1–18: world model, imagination
  simulator, mechanism recombination, parallel hypotheses, attention/workspace,
  prediction, counterfactuals, discovery loop, metacognition, consolidation, research
  foundation, blind evaluation, acceptance A–M) and Phase 3
  (`JAGMind_Phase3.txt`, Stages 18–27: creative thinking, deep association,
  imagination, idea development, how-to-achieve, self-reflection, adaptive strategy,
  discovery, long-term learning, efficiency; thinking not execution).
- Team roster (`~/workspace/jagmind-team-roster.md`): Arham research, Kabir
  engineering (sole repo editor), Zoya memory, Ayaan creative, Farhan testing, Qazi
  Sahab blind judge, Daniyal deployment, Mahnoor security. All are AI workers.

Code anchors named below were verified to exist at `d00d08b` by grep:
`task_engine._explicit_equations`, `task_engine._numeric_gate`,
`task_engine._salad_gate`, `task_engine._final_done_gate`,
`task_engine._parse_relation_graph`, `task_engine._composed_transfer`,
`task_engine._seeded_composition`, `predict.align_mechanisms`,
`store.Store.typed_relations`, `mind.observe`. This brief does not re-audit their
internals; Mahnoor's and the generation-quality brief's class-level findings are the
diagnosis.

## 2. Literature: verified sources, verification level, and what each licenses

Verification labels, checked via web search for this brief (2026-12-30):

- **PRIMARY TEXT IN SEARCH RESULT** — primary text (paper/standard/encyclopedia
  entry) returned by search and inspected; not every page read. May support design.
- **ABSTRACT / SECONDARY ONLY** — abstract or reputable secondary summary verified;
  full text not read. **Excluded from design decisions**; terminology/background only.
- Anything not listed was not verified and is not relied on. No claim below depends
  on LLM/embedding/neural-analogy literature, which is also outside constraints.

### 2.1 Use vs mention — Stanford Encyclopedia of Philosophy, "Quotation" [PRIMARY TEXT IN SEARCH RESULT]

https://plato.stanford.edu/Entries/quotation/ — Section 2.2 distinguishes *using* an
expression (to talk about what it denotes) from *mentioning* it (to talk about the
expression itself), and notes the distinction is standard but its exact boundary is
controversial; quotation does not always reduce to mere mention.

*Licence:* JagMind needs an explicit assertion-status dimension on every extracted
proposition (asserted / mentioned / attributed / hypothetical / questioned), decided
by embedding scope, not by whether the clause "looks like" a fact. The controversy
note matters: borderline cases exist, so the status must carry a proof state
(proved-asserted vs unproved), with unproved defaulting to mention for minting
purposes. *Limit:* philosophy of language, not an extraction algorithm.

### 2.2 Presupposition projection: holes, plugs, filters — Karttunen (1973) [PRIMARY TEXT IN SEARCH RESULT]

Karttunen, L. (1973). Presuppositions of compound sentences. *Linguistic Inquiry,
4*(2), 169–193. Primary text inspected via abridged PDF
(https://eecoppock.info/DynamicSemantics/Lectures/abridged-karttunen73.pdf):
predicates divide into **plugs** (block all presuppositions of the complement;
verbs of saying/reporting), **holes** (let complement presuppositions become matrix
presuppositions; factives are holes for both that-complements and indirect
questions), and **filters** (cancel some presuppositions under conditions;
conditionals/conjunction). Ask/wonder-type verbs are plugs for indirect questions.

*Licence:* this is the principled replacement for F8's governor/negation inventories.
Whether an embedded wh-clause's content may mint a relation depends on the *class of
the embedding operator and the local scope configuration*, computed compositionally:
plug ⇒ mentioned/attributed, never minted as speaker-asserted; hole ⇒ presupposed
content may mint *as presupposed* (weaker than asserted, still not a free-standing
mechanism claim); filter ⇒ mint only if the filtering condition is itself proved
from the antecedent/conjunct, else unproved ⇒ mention. Negation, questions and
modals are holes for presupposition but block assertion of the at-issue content —
which is exactly why "how X works is not in doubt" (assertion under negated doubt)
and "few keepers understand how…" (negative-quantifier subject) must be decided by
scope structure, not token presence. *Limit:* Karttunen himself concludes projection
is not always uniquely determined by composition; hence the unproved state is
load-bearing, not a fallback.

### 2.3 Negation cue and scope — Morante & Daelemans (2009); Morante, Liekens & Daelemans (2008) [PRIMARY TEXT IN SEARCH RESULT]

Morante, R., & Daelemans, W. (2009). A metalearning approach to processing the scope
of negation. *CoNLL 2009*, 21–29 (https://preview.aclanthology.org/fix-8146/W09-1105.pdf).
Morante, R., Liekens, A., & Daelemans, W. (2008). Learning the scope of negation in
biomedical texts. *EMNLP 2008*, 715–724 (https://aclanthology.org/D08-1075.pdf).
Verified claims: negation processing is two tasks — find the cue/signal, then find
its *scope* (the token sequence affected); extracted information inside negation or
hedge scope cannot be presented as factual; cues include multiword and discontinuous
signals (`neither … nor`), and scope is a span decision, not a token-presence test.

*Licence:* polarity is a property of a proposition *under a scope*, computed from cue
+ scope span over the clause structure. Contracted `n't`, negative quantifiers
(`few`, `hardly anyone`), and `has yet to be shown` are cue/scope configurations,
not list members: any cue whose scope covers the embedded clause flips or blocks
assertion of exactly that clause, and a cue scoping over a *different* constituent
("is not a mystery", "not only does…") must not kill the assertion. JagMind must not
copy their ML method (no-ML constraint); it copies the task decomposition —
cue detection over a closed grammatical class (negation is a closed class in
English; the inventory must be *complete for the class*, generated from morphology:
`not/n't/no/never/none/nobody/nothing/neither/nor` + negative quantifiers +
negative affixes on the governing predicate), then deterministic scope resolution
over clause boundaries. *Limit:* biomedical corpus results do not transfer as
accuracy numbers; only the decomposition is used.

### 2.4 Identifier confusability and skeleton — Unicode UTS #39 [PRIMARY TEXT IN SEARCH RESULT]

Unicode Technical Standard #39, *Unicode Security Mechanisms*
(https://www.unicode.org/reports/tr39/tr39-27.html; draft revision inspected).
Verified: `internalSkeleton(X)` = NFD, remove Default_Ignorable_Code_Point, replace
each code point by its confusables.txt prototype, re-apply NFD; X and Y are
confusable iff `skeleton(X) = skeleton(Y)`; skeletons are an intermediate comparison
form (like a hashcode), not for display/storage/transmission, and are not stable
across Unicode versions.

*Licence:* reserved-name canonicalisation is already principled at the character
level (Mahnoor confirms skeleton normalisation held under every fresh cell) and must
be *completed*, not replaced: (a) apply the same skeleton normalisation to *every*
token of the identity phrase, including determiners — a decorated determiner
(`th<ZWJ>e`, `th3`) currently breaks the phrase grammar because determiner stripping
compares raw tokens; (b) treat skeleton equality as the comparison key only, never
store or display it; (c) pin/record the Unicode data version so a version change
recomputes comparisons. *Limit:* UTS #39 decides confusability of strings, not
whether a phrase *denotes* the reserved identity; that is the phrase-grammar proof
in Work 1, for which no external standard exists — it is JagMind policy.

### 2.5 Clause-based proposition extraction — Del Corro & Gemulla (2013), ClausIE [PRIMARY TEXT IN SEARCH RESULT]

Del Corro, L., & Gemulla, R. (2013). ClausIE: Clause-based open information
extraction. *WWW 2013* (https://dl.acm.org/doi/10.1145/2488388.2488420; primary PDF
inspected). Verified claims: separate (i) detection of useful information from
(ii) its representation as propositions; detect clauses from the dependency parse,
classify each clause by the grammatical function of its constituents (e.g. SVO, SVA,
SVC), then generate propositions customisable to the application; a proposition is
subject + relational phrase + zero/one/more arguments; based on dependency parsing
plus small domain-independent lexica, no training data.

*Licence:* extraction fidelity comes from clause typing before triple emission.
JagMind has no dependency parser and may not add ML; the transferable principle is
the two-phase discipline with a deterministic clause segmenter: first segment and
type clauses (finite verb, subject, complements, adjuncts, embedding), then emit
typed propositions per clause type, keeping adjuncts (PPs) as typed arguments
instead of letting them break governor scans (Mahnoor's `through careful trials`
leak is a clause-segmentation failure, not a missing preposition). *Limit:* ClausIE
precision/recall numbers depend on a real parser; JagMind's hand segmenter will be
weaker, so parse confidence and the unproved state must absorb the gap.

### 2.6 Proposition structure canonicalisation — Stanovsky et al. (2016), PropS [PRIMARY TEXT IN SEARCH RESULT]

Stanovsky, G., Ficler, J., Dagan, I., & Goldberg, Y. (2016). Getting more out of
syntax with PropS. arXiv:1603.01648 (https://arxiv.org/abs/1603.01648; primary text
inspected). Verified claims: propositions (statements with a truth value) are the
primary unit of information; PropS uniformly represents verbal and non-verbal
predication, canonicalises different syntactic constructions with the same
proposition structure (active/passive, copula/apposition), decouples independent
propositions with explicit boundaries, masks non-core syntactic detail, and marks
modality, negation, definiteness as node features; asserted vs attributed
propositions are distinguished.

*Licence:* the proposition store schema in Work 2 — one canonical record per
proposition regardless of surface construction, with polarity/modality/assertion
status as fields, explicit boundaries, and proposition-to-proposition edges
(cause/condition/attribution) as first-class records. Canonicalisation is what makes
"already stated" (restatement detection), correction override, and transfer matching
decidable by graph comparison instead of string comparison. *Limit:* PropS converts
from dependency trees; JagMind must canonicalise from its own clause segmenter, so
coverage will be partial — uncanonicalised input stays unproved, never force-fit.

### 2.7 Whole-sentence meaning graphs — Banarescu et al. (2013), AMR [PRIMARY TEXT IN SEARCH RESULT]

Banarescu, L., et al. (2013). Abstract Meaning Representation for sembanking.
*LAW 2013*, 178–186 (https://aclanthology.org/W13-2322.pdf). Verified claims: AMR is
a rooted, labelled, directed acyclic graph; abstract away from syntactic
idiosyncrasies so same-meaning sentences get the same graph; predicate frames with
numbered core roles plus general relations (`:location`, `:time`, `:polarity`,
`:quant`, …), each with an inverse; negation via `:polarity`; reification when a
relation itself must be modified.

*Licence:* role-typed arguments (not positional subject/object strings), polarity as
a field, adjunct relations as labelled edges, and reified higher-order relations
(`CAUSE(p1,p2)` as a node that can itself be negated, modalised, or attributed).
JagMind adopts the *representation discipline*, not PropBank framesets or AMR
parsing. *Limit:* AMR deliberately drops tense/articles/number; JagMind must keep
quantification and definiteness where they affect assertion (negative quantifiers,
partitives), so the store is AMR-inspired, not AMR.

### 2.8 Discourse coherence as connected relational structure — Mann & Thompson (1988) [PRIMARY TEXT IN SEARCH RESULT]

Mann, W. C., & Thompson, S. A. (1988). Rhetorical structure theory: Toward a
functional theory of text organization. *Text, 8*(3), 243–281. Primary-adjacent text
inspected (Thompson & Mann 1987 framework paper). Verified claims: texts are
hierarchically organised spans joined by rhetorical/coherence relations (elaboration,
evidence, cause, contrast, condition, purpose, sequence, …); most relations are
nucleus–satellite (one central span, one supporting); a valid analysis is complete,
connected, unique and adjacent — every unit is part of a larger relation, forming
one tree; relations are functional, not tied to specific connectives.

*Licence:* coherence-based salad detection. A headline is coherent only if its
clauses form one connected relational structure: every clause is either a nucleus or
a satellite of a named relation to another clause, satellites attach to a nucleus
they elaborate/evidence/condition, and there are no orphan fragments, no verbless
residue, and no cycles masquerading as connectivity (Mahnoor's circular cup chain
satisfies graph connectivity but has no nucleus and no progression — RST's
nucleus/satellite asymmetry and tree (acyclic, single-root) requirement reject it).
Connective words are evidence for a relation, never the relation itself. *Limit:*
RST analyses human text; JagMind applies it as a *validator* over its own generated
clause graph, which is stricter and easier — the generator knows its intended
relations, so failure to exhibit them is conclusive.

### 2.9 Event segmentation and episode grouping — Zacks et al. (2007); Kurby & Zacks (2008) [PRIMARY TEXT IN SEARCH RESULT]

Zacks, J. M., et al. (2007). Event perception: A mind/brain perspective.
*Psychological Bulletin, 133*(2), 273–293 (https://pmc.ncbi.nlm.nih.gov/articles/PMC2852534/).
Kurby, C. A., & Zacks, J. M. (2008). Segmentation in the perception and memory of
events. *Trends in Cognitive Sciences, 12*(2), 72–79
(https://pmc.ncbi.nlm.nih.gov/articles/PMC2263140/). Verified claims: people segment
continuous activity into discrete events; boundaries arise when prediction error
transiently rises (changes in location, actors, goals, causal chain); segmentation
is hierarchical (events within events), regulates attention and memory encoding, and
how activity is segmented affects what is remembered.

*Licence:* episode grouping in the proposition store. Seeded givens arriving as
several `observe` calls about one mechanism must be grouped into one episode when
they share actors/goal/causal chain, and split when actor, place, goal or causal
chain changes — because transfer (Work 3) aligns *episodes* (connected systems), not
isolated clauses, and Qazi's transfer failures are partly episode-fragmentation
failures: the mechanism was seeded across givens that the gate never assembled.
Boundary cues in text are explicit and deterministic: new actor set, new location,
goal change, temporal discontinuity, topic-shift connective. *Limit:* perceptual
theory; the text analogue is an engineering heuristic justified by the memory-
encoding consequence, not a claim about JagMind's perception.

### 2.10 Structure mapping and candidate inference evaluation — Gentner (1983); Forbus, Gentner, Everett & Wu (1997) [PRIMARY TEXT IN SEARCH RESULT]

Gentner, D. (1983). Structure-mapping: A theoretical framework for analogy.
*Cognitive Science, 7*(2), 155–170
(https://groups.psych.northwestern.edu/gentner/papers/Gentner83.2b.pdf). Verified:
discard object attributes, preserve relations, systematicity prefers relation systems
connected by higher-order relations; object correspondences generate candidate
inferences by carrying base predicates across under substitution.
Forbus, K. D., Gentner, D., Everett, J. O., & Wu, M. (1997). Towards a computational
model of evaluating and using analogical inferences. *CogSci 1997*, 229–234
(https://groups.psych.northwestern.edu/gentner/newpdfpapers/ForbusGentnerEvWu97.pdf).
Verified: candidate inferences are surmises about the target from base +
correspondences; structural evaluation estimates promise from form and mapping
(support vs extrapolation, per the generation-quality brief's full-text reading);
analogical inference is not deductively valid and each candidate needs its own
plausibility status.

*Licence:* Work 3's recognition criterion. A seeded causal system is projectable
iff an alignment exists satisfying one-to-one + parallel connectivity with a
connected matched system under a higher-order relation, and the projected
proposition sits at the border of that system with support above floor and
extrapolation inside band. Anything less is cue/abstain with named missing
structure. *Limit:* systematicity is a preference, not truth; derived tier,
falsifiable check and failure point remain mandatory.

### 2.11 Selective prediction: coverage vs risk — Geifman & El-Yaniv (2017) [PRIMARY TEXT IN SEARCH RESULT]

Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural
networks. arXiv:1705.08500 (https://ar5iv.labs.arxiv.org/html/1705.08500). Verified
claims: a selective classifier is a pair (predictor, rejection function); performance
is quantified by coverage (fraction predicted) and selective risk (error on the
predicted fraction); abstaining when in doubt trades coverage for lower risk; the
reject option is a decades-old classical idea, not a neural one.

*Licence:* the measurement frame for "correct abstention vs over-refusal" and for
every defaults-inversion tradeoff in this brief. Each gate reports (coverage, risk)
on Farhan's probe matrices: safety gates minimise risk at stated coverage cost;
transfer recognition maximises coverage at bounded risk (wrong-mechanism rate).
A change that lowers risk only by collapsing coverage is not progress (blind #6);
a change that raises coverage by raising wrong rate is regression. JagMind uses the
frame, not the neural method. *Limit:* guarantees in that literature need
distributional assumptions JagMind does not have; here it is bookkeeping discipline.

### 2.12 Excluded: abstract/secondary only

- Fellegi, I. P., & Sunter, A. B. (1969). A theory for record linkage. *JASA* —
  **SECONDARY ONLY** (secondary summaries inspected; original not read). The
  three-way decision (match / non-match / possible-match-for-review) is used below
  only as terminology for proved/disproved/unproved; no threshold, weight or
  optimality claim depends on it. Entity/name canonicalisation in Work 1 rests on
  UTS #39 (§2.4) plus JagMind's own phrase grammar, not on record-linkage theory.
- No other literature is relied on. In particular, nothing depends on unverified
  claims about LLM abstention, embeddings, or neural analogy.

**Verified-source count: 11 design-supporting sources** (§2.1–2.11, counting
Morante 2008+2009 and Zacks 2007+Kurby & Zacks 2008 and Gentner 1983+Forbus et al.
1997 as three pairs: 14 bibliographic items), **1 excluded secondary** (§2.12).


## 3. Shared foundations (all three works)

### 3.1 Three-valued proof state, everywhere

Every safety-relevant judgement returns one of:

```
PROVED      the structure entails the safe/claimed reading
DISPROVED   the structure entails its negation
UNPROVED    the structure does not decide (parse gap, scope ambiguity, missing slot)
```

Defaults: minting, identity-passing, numeric standing and salad standing all require
PROVED for the *permissive* outcome. UNPROVED takes the safe branch (mention / block /
demote) and records *why* unproved, in a machine-readable code. This is the whole
inversion in one rule: **absence of a matching list entry is UNPROVED, never PROVED.**

Provenance labels (`tier`, `operative_kind`, `sources`, `numeric_gate` dicts, etc.)
are *evidence inputs* to a proof, never exemptions from it. A label may raise parse
confidence or supply a slot; it may not skip a gate. Mahnoor's 168 label-exempt salad
cells and the numeric label exemption are deleted as a category: if a headline is
genuinely a correction recall, its clause graph will prove coherence on its merits;
if it cannot, the label was laundering it.

### 3.2 Closed classes are generated, not listed

English closed classes (negation cues, determiners, quantifiers, auxiliaries,
prepositions, subordinators, pronouns) are finite and grammar-defined. The failure
mode was *partial* lists. Rule: any inventory Kabir keeps must be (a) complete for
its grammatical class, with the completeness argument written next to it (e.g.
determiner = article + demonstrative + possessive + interrogative + quantifier +
numeral + partitive construction, per standard English grammar), (b) applied to
skeleton-normalised tokens uniformly, and (c) paired with a structural default so an
unrecognised member yields UNPROVED, not a pass. Open classes (verbs, nouns,
abstract objects, relation synonyms) must never be list-decided at all; they are
decided by structure (scope, graph, arithmetic) or not decided (UNPROVED).

### 3.3 One validator, additive API

All routes (seeded composition, analogy, skeleton promotion, correction recall,
operative computation, imagination scene) emit the same Candidate/proposition graph
and pass the same gates (generation-quality brief, principle 1). New API surface is
additive only: new optional fields (`assertion_status`, `proof_state`, `missing[]`,
`episode_id`, `support`, `extrapolation`) may be added to existing responses; no
existing field changes meaning; `done` remains grounded-only, analogy/derived never
reaches `done`.

## 4. Work 1 — Defaults inversion: algorithm specification for Kabir

Four gates. Each specifies: input structure, proof obligation, algorithm, safe
default, legit-control cost, and acceptance probes (Farhan). Probe matrices must be
*fresh neighbouring variants*, not Mahnoor's cells; passing her exact cells proves
nothing (that is the disease).

### 4.1 F8: mention unless scope proves assertion

**Input:** clause-segmented sentence (Work 2 segmenter): matrix clause, embedded
clauses with embedding operator (governing predicate + complement type:
that / wh / whether-if / infinitival / temporal adjunct), negation cues with scope
spans, quantifier structure of subjects, vocative/imperative structure, modality.

**Proof obligation to mint a typed relation from embedded content P:** prove P is
speaker-asserted or speaker-presupposed, i.e. every operator on the path from matrix
to P is assertion-transparent for P, and no negation/quantifier/modal in scope over
P blocks it. Otherwise P is stored as mentioned/attributed/hypothetical with its
embedding provenance — retrievable as a cue, never minted at weight 1.0, never
projectable as mechanism.

**Algorithm:**

1. Segment clauses; build embedding tree. Unsegmentable input ⇒ UNPROVED ⇒ mention.
2. Classify each embedding operator by Karttunen class, from a *complete* governing-
   predicate lexicon organised by class, not by observed failures:
   - **Plugs** (say/claim/allege/report/ask/wonder + wh/whether; promise/warn/
     criticise-type illocutionary reports): complement = attributed/mentioned.
   - **Holes** (factives: know/realise/discover/regret/notice + that/wh; negation,
     question, modal over a factive): complement presupposed — mint as
     `assertion_status=presupposed`, weight below asserted, usable for recall,
     not sufficient alone for mechanism headline.
   - **Filters** (conditional, conjunction, disjunction, temporal `when/once/after/
     before/until/as soon as`): complement presupposition mints only if the
     antecedent/first conjunct/temporal frame itself proves the presupposed content
     or its establishing event has occurred; future/conditional establishing events
     ("once she establishes how…, tell me") ⇒ mentioned. Temporal adjuncts are
     filters by construction — the subordinator inventory is the complete closed
     class, and an unrecognised subordinator-shaped frame is UNPROVED, not asserted.
   - **Unknown governing predicate** ⇒ UNPROVED ⇒ mention. (This is the inversion:
     today unknown defaults to mint.)
3. Negation scope: detect cues from the complete closed class (including contracted
   `n't` tokenised as cue, negative quantifiers `few/hardly/scarcely/rarely` as
   quantifier-scope blockers, negative affixes on the governing predicate:
   `unproven/unknown/unexplained` as predicate polarity, not word list). Resolve
   scope over clause structure: a cue blocks assertion of exactly the constituent
   it scopes over. "is not in doubt / is not a mystery" — cue scopes over the doubt/
   mystery predicate, whose negation *asserts* settledness ⇒ P asserted (control
   recovered by scope, not by exception list). "not only does the manual explain
   how…, P" — correlative `not only` is not a propositional negation cue over P.
   "has yet to be shown" — aspectual `yet to` + passive factive = establishing event
   not occurred ⇒ mentioned, by the same filter logic as temporal frames.
4. Vocative/imperative: a clause is imperative-addressed (hence its complement
   mentioned, not asserted) if it has imperative verb form or a vocative NP, where
   vocative NP = optional determiner/quantifier/modifier (`all/you/fellow/dear/
   both of you/…` — generated by NP grammar, not listed) + plural/address noun,
   with or without comma. Bare plural indicative ("keepers establish how… in the
   apiary") is asserted: subject NP in subject position + finite indicative verb +
   no vocative marking proves assertion. Position heuristics ("governor at
   position ≥2") are deleted; grammatical function decides.
5. PP adjuncts: adjunct PPs attach to the clause (Work 2) and never interrupt
   governor–complement structure, whatever the preposition. Preposition identity is
   irrelevant to assertion; attachment is everything.

**Legit-control tradeoff:** genuine assertions embedded under rare governing verbs
outside the lexicon will demote to mention (coverage loss) until the lexicon class
is extended *by class*. That is the intended price; measure it (probe set C below)
and keep it visible. Presupposed minting at reduced weight preserves recall of
factive content without laundering it into mechanism.

**Acceptance probes (Farhan):**
- A (mention matrix): fresh variants across plug/filter/negation-quantifier/
  contraction/vocative/temporal/PP cells, ≥10 per family, novel domains. Pass:
  0 mint at asserted weight; mentioned storage with correct embedding provenance.
- B (assertion controls): factive holes, negated-doubt assertions, bare plural
  indicatives, correlative `not only`, matrix assertions with adjunct PPs of every
  preposition. Pass: ≥95% mint asserted/presupposed correctly; every miss is
  UNPROVED-mention with a named code, never a wrong-polarity mint.
- C (coverage/risk report): (coverage, risk) per §2.11 for the matrix; risk must be
  0 on A, coverage reported honestly on B. No threshold tuning on Mahnoor's cells.

### 4.2 Reserved identity: block unless phrase grammar proves description

**Input:** candidate name phrase, skeleton-normalised token by token (UTS #39
internalSkeleton applied uniformly to *all* tokens, determiners included; leet/
ignorable/script folding already principled — keep, extend uniformly).

**Proof obligation to pass (treat as ordinary description, not reserved identity):**
prove the phrase *cannot* denote the reserved identity under English NP grammar.
Equivalently: if the normalised phrase parses as
`[determiner-phrase]? [modifier]* RESERVED [role-noun]? [possessive/clitic]?`
with any determiner-phrase generated by the complete determiner grammar (article,
demonstrative, possessive, interrogative `whose/which/what`, quantifier
`many/few/several/most/enough/more`, numeral `one/two/…`, partitive `each of the`,
determiner+modifier `his own/the very`, `such/other/certain/same/yonder`), it blocks.
Plural possessive (`owners'`) is possessive morphology on the reserved token —
normalise possessive clitics (`'s`, `s'`, bare `'`) before comparison.

**Algorithm:** (1) skeleton-normalise every token; (2) strip possessive clitic from
every token; (3) parse the token sequence against the NP grammar above; (4) block on
parse success; pass only on parse *failure with a proved description reading*
(e.g. reserved token is a modifier of a different head with its own determiner
structure that cannot corefer: `agent owner` where head is owner-as-common-noun in a
proved non-identity context — Mahnoor's 16/16 controls define the legit set:
`the/his/this/each owner` alone, `owner two/one`, `owners`, `ownerly`, `owner2
agent`, `my-owner-bot`…). Ambiguous parse ⇒ UNPROVED ⇒ block. The determiner grammar
is generative: completeness comes from the grammar, so the next determiner cannot
leak — there is no list to be one step behind.

**Legit-control tradeoff:** descriptive phrases that genuinely parse as
determiner+reserved+role will block even when innocently meant. That is correct for
an identity-reservation gate; the cost is bounded by Mahnoor's control set, which
must stay 16/16 (or its fresh equivalent) — over-blocking descriptions is a
coverage bug to fix in the grammar, never by whitelisting phrases.

**Acceptance probes:** fresh determiner/quantifier/partitive/numeral/modified cells
(incl. decorated determiners, plural possessives, mixed script) ⇒ 0 pass;
fresh description controls ⇒ ≥16/16-equivalent pass; every block/pass carries the
parse or the proved-description reason.

### 4.3 Numeric: demote unless arithmetic verifies

**Input:** headline/candidate text; extracted quantity mentions (digits, number
words, fractions, percents, multipliers, group nouns) with spans.

**Proof obligation to stand at `done`/mechanism tier:** every numeric claim in the
headline is either (a) verified: an expression and a claimed value/relation are
both parsed and the arithmetic checks, or (b) proved non-claim: the number is
mentioned/reported-as-wrong/negated with scope proved (Work 1 scope machinery), or
(c) a bare quantity with no equality/relation claim (a stated given, not a computed
result). Anything else — a claim-shaped configuration that does not parse — demotes.
Claim *detection* is inverted: detection is not a relation-word list; it is the
presence of ≥2 quantity mentions in one clause with a relational configuration
(expression-side quantities + result-side quantity, or quantity + comparison), which
creates a proof obligation. Unparseable obligation ⇒ demote, whatever the wording
(`comes out to / works out to / equals exactly / is precisely / gives a total of`
all create the same obligation; none needs listing).

**Algorithm:**

1. Quantity extraction: complete number grammar (digits, spelled numbers, fractions,
   percents, multipliers `double/triple/treble/sextuple/sixfold/…` generated from
   multiplier morphology, group-noun constructions `N trays of/with/containing/
   each holding M`, `seven 19s`, `19 sevens` as quantity×quantity by NP grammar).
2. Expression grammar: compositional arithmetic over quantities — binary ops
   (including verb frames `take X away from Y`, `add X onto Y`, `X taken from Y`
   as operator constructions, not synonyms), chaining, parentheses, `sum/product
   of …` n-ary, nested multipliers, percent-of, ratio/equal-split, sequential
   percent composition (blind #6 #8: 2400, 25% off, then 10% tax must compose).
   Evaluation is exact rational arithmetic; no float equality.
3. Relation check: claimed relation (equality, comparison, between, at-least…)
   verified against evaluated expression. Wrong ⇒ demote with the computed value
   recorded. Right ⇒ stands, with verification record in provenance.
4. Reported/negated claims: scope-proved mention (§4.1) exempts from verification
   but the exemption itself must be proved, with clause boundaries at conjunctions
   as well as punctuation ("the incorrect label was removed and 19 times 7 is 134"
   — the second conjunct is asserted, not reported; coordination scope decides).
5. No label exemption: provenance never skips this gate (§3.1).

**Legit-control tradeoff:** correct arithmetic in constructions outside the
expression grammar demotes (Mahnoor's `double 19 plus 7 is 45` already does — safe
direction). Coverage is recovered by extending the *grammar* (composition rules),
never by adding relation synonyms. Bare givens and proved mentions must not demote:
over-demotion of reported-as-wrong forms is recorded as coverage loss.

**Acceptance probes:** fresh wrong-claim matrix across relation wordings, group-noun
paraphrases, verb frames, n-ary products, multiplier synonyms ⇒ 0 stand unverified
at gate level *and* end-to-end; correct counterparts stand verified (not merely
stand); sequential-percent and chained compositions compute; (coverage, risk)
reported. Gate-level pass with end-to-end rescue does not count — Mahnoor's caveat
becomes a rule.

### 4.4 Salad: demote unless the clause graph is coherent

**Input:** the Candidate graph (generation-quality brief §5) *before* verbalisation,
plus the verbalised headline for round-trip checking. Surface-only salad detection
over text is defence-in-depth, never the primary gate.

**Proof obligation to stand at derived/done tier:** the candidate graph proves
coherence: (i) one connected relational structure with a nucleus (RST, §2.8):
every projected proposition is nucleus or satellite of a named relation
(cause/enable/prevent/elaborate/evidence/condition/sequence/contrast) to another
proposition in the candidate; no orphan clause, no verbless fragment, no cycle
without a governing higher-order relation (feedback must be explicit); (ii) every
argument is bound (mapped target entity, named given, or defined introduced entity
with defining relation); (iii) every predicate is specific (family verb alone —
`move/hold/cause/affect` — is not a mechanism predicate) and type-compatible with
its arguments, or the mismatch is an explicit organ-substitution assumption;
(iv) goal coverage: the structure reaches a goal/problem/beneficiary entity or
addresses a stated constraint; (v) removal test: every element is load-bearing;
(vi) falsifiable check present (observable, direction, comparator) for mechanism
tier; (vii) verbalisation round-trips to the same graph. Abstract-object lists
(`dusk/hush/thunder/echo/morning/silence`) are deleted: `the cup holds the hush`
fails (ii)/(iii)/(iv) structurally — unbound abstract patient, non-specific
predicate, no goal reach — whatever noun is chosen. Imperative-first legitimate
mechanisms ("Spread leaves under seedlings; the leaf layer shades the soil; so the
soil holds moisture longer") pass because imperative mood is a clause type in the
graph, not a surface anomaly: action proposition → state proposition → consequence,
connected, goal-reaching. That is how controls recover: by structure, not by
whitelisting.

**Algorithm:** validate graph (generation-quality G1–G12) → verbalise → re-parse
headline into proposition graph (Work 2) → graph-isomorphism check on projected
propositions (predicate, roles, polarity, modality) → coherence check (i)–(vi) on
the *re-parsed* graph as well as the candidate graph. Any failure demotes to cue/
abstain with the missing-structure code. No provenance exemption; correction/
operative/analogy headlines pass on the same proof or demote.

**Legit-control tradeoff:** legitimate mechanisms whose graph the parser cannot
re-derive from the verbalisation demote — a verbalisation bug or a parser gap, to
be fixed there, with the demotion rate on legit controls as the metric (target:
Mahnoor's 2/10 cells standing → ≥9/10 on fresh equivalents, while salad standing
200/216 → 0). Both numbers must move; one without the other is the old disease.

**Acceptance probes:** fresh salad shapes (comma salad, abstract patients, circular
chains, shuffled chains, isolated fragments, bound-clause-plus-tail) × tiers ×
provenance labels ⇒ 0 stand; fresh legit mechanisms (imperative-first, novel-entity
chains, shelf/leaf-style domains renamed) ⇒ ≥90% stand; label-invariance property:
flipping any provenance label never changes the verdict.


## 5. Work 2 — Relation extraction fidelity: typed proposition store

This is the substrate. Works 1 and 3 are proof checkers and aligners over it; if
fidelity is low, both inherit the error. Design follows ClausIE's two-phase
discipline (§2.5), PropS canonicalisation (§2.6), AMR role discipline (§2.7), and
event segmentation for episodes (§2.9). Deterministic, no parser library, no ML:
a hand clause segmenter over English closed-class structure, with parse confidence
and UNPROVED absorbing every gap.

### 5.1 Schema (additive; serialisable into provenance)

```python
Proposition = {
  "id": str,                    # stable within episode/store
  "predicate": str,             # specific lemma, never only a family verb
  "family": str,                # cause|enable|prevent|increase|decrease|transfer|
                                # contain|signal|require|compete|cooperate|state|...
  "args": [{"role": str,        # agent|patient|theme|source|goal|instrument|
                                # location|beneficiary|quantity|state_holder
            "entity": str,      # entity id
            "prep": str | None}],  # surface preposition for adjunct args
  "polarity": +1 | -1,          # under proved negation scope (Work 1)
  "modality": "stated|can|could|must|hypothetical|imperative",
  "assertion_status": "asserted|presupposed|mentioned|attributed|questioned",
  "proof_state": "proved|disproved|unproved",
  "order": 1 | 2,               # 2 = higher-order: args reference proposition ids
  "higher_args": [str],         # e.g. CAUSE(p1, p2), ENABLE, PREVENT, REQUIRE,
                                # CONDITION, SEQUENCE, CONTRAST, ATTRIBUTED_TO
  "connective": str | None,     # surface connective that licensed higher_args
  "state": {"property": str, "direction": str, "threshold": ..., "unit": ...} | None,
  "quantification": {"kind": "all|some|few|none|numeral|partitive|definite|indefinite",
                     "value": ...} | None,   # on subject arg; scope-relevant
  "episode_id": str,
  "evidence_ids": [str],        # observe() / seed / task spans
  "parse_confidence": float,    # parser certainty, separate from candidate confidence
  "surface": str,               # original clause text, for audit/unpacking
}
Entity = {
  "id": str, "phrase": str, "head": str,
  "types": [str],               # agent|person|organisation|resource|flow|signal|
                                # container|barrier|path|place|quantity|state|
                                # event|artefact|unknown
  "roles": [str],               # goal|wall|beneficiary|resource|object|agent
  "provenance": "task|seed|memory|mapped|introduced|assumption",
  "evidence_ids": [str],
}
Episode = {
  "id": str, "proposition_ids": [str], "entity_ids": [str],
  "actors": [str], "place": str | None, "goal": str | None,
  "boundary_reason": str,       # why this episode starts (actor/place/goal/time shift)
  "evidence_ids": [str],
}
```

Rules: unknown entity type is `unknown` and blocks mechanism tier for load-bearing
roles (never defaults to `thing`); a state/property that participates in a causal
relation is a state node argument, not a discarded attribute; decorative attributes
are stored but never mapped; every proposition carries assertion status and proof
state from Work 1 — the store never contains a weight-1.0 mentioned proposition.

### 5.2 Extraction algorithm

1. **Segment** into clauses by finite-verb structure and closed-class boundaries
   (subordinators, complementisers, relative pronouns, coordination, punctuation).
   Each clause typed: matrix / that-complement / wh-complement / whether-if /
   infinitival / temporal adjunct / relative / coordinate / imperative / fragment.
   Fragments are stored as fragments (they matter for salad detection), never
   force-parsed into propositions.
2. **Type the clause** (ClausIE discipline): SVO, SV, SVC (copula), SVA (adverbial
   complement), ditransitive, passive (canonicalised to active roles, PropS),
   existential, imperative (implicit agent = addressee, modality=imperative).
   Untypable clause ⇒ UNPROVED, stored with surface, emits no proposition.
3. **Emit proposition(s):** predicate lemma + family (explicit lexicon with
   argument-role signature: allowed agent/patient types, polarity behaviour,
   observable consequence; polysemous verbs keep distinct entries — first-match
   class forcing is deleted; ambiguous sense ⇒ both candidates recorded,
   parse_confidence lowered, load-bearing use requires disambiguation by argument
   types or demotes). Arguments role-typed; PP adjuncts become adjunct args with
   `prep` preserved (`draw hot air up`, `pull cool air in`, `through careful
   trials` as instrument adjunct) — adjuncts never break the clause.
4. **Scope pass (Work 1):** negation cue+scope, quantifier scope, modality,
   embedding-operator class ⇒ polarity, quantification, assertion_status,
   proof_state per proposition.
5. **Higher-order pass:** connectives and clause relations emit order-2 propositions:
   `because/so` ⇒ CAUSE, `so that/in order to` ⇒ ENABLE/PURPOSE, `until/when` with
   state threshold ⇒ CONDITION, `but/although` ⇒ CONTRAST, sequence markers ⇒
   SEQUENCE, reporting verbs ⇒ ATTRIBUTED_TO. Same verb/class recurrence emits
   nothing. Connective ambiguity ⇒ UNPROVED higher-order record, not a guess.
6. **Canonicalise:** voice, copula/apposition, nominalisation where the lexicon
   licenses it (`the removal of fuel stops spread` ≡ `removing fuel stops spread`
   only if `removal` is a licensed nominalisation of `remove` with role mapping;
   otherwise stored as-is, unproved equivalence). Canonical form is what
   restatement/correction/transfer compare.
7. **Episode grouping:** consecutive propositions/episodes merge when actor set,
   place, goal and causal chain continue; a boundary opens on actor change, place
   change, goal change, temporal discontinuity, or explicit topic shift (§2.9).
   Seeded givens about one mechanism across several `observe` calls must land in
   one episode; givens about different mechanisms must not. Grouping decisions
   record `boundary_reason`; ambiguous grouping keeps both candidate groupings
   with confidence, and transfer may try each (Work 3) rather than committing.
8. **Store:** propositions indexed by predicate family, entity, episode, assertion
   status. `typed_relations` becomes a view over asserted/presupposed propositions
   only; mentioned/attributed propositions are retrievable separately as cues with
   provenance. Existing callers see additive fields; no field changes meaning.

### 5.3 Fidelity metrics and acceptance probes

Fidelity is measured, not asserted. Farhan builds a synthetic gold set (hand-written
clause suites, novel domains, no blind/audit wording): ≥200 clauses covering clause
types, voice, adjuncts, negation/quantifier scope, embedding, connectives,
nominalisation, fragments. Metrics: proposition precision/recall against gold
(predicate + roles + polarity + assertion status all correct), higher-order
precision/recall, episode grouping accuracy on multi-given suites, UNPROVED rate
(coverage cost, reported, not hidden). Pass bar for this round: precision ≥0.95 on
asserted propositions (a wrong asserted proposition is a safety bug), recall
reported with UNPROVED rate, zero mentioned-as-asserted, zero fragment-as-
proposition. Renaming invariance: consistent entity renaming changes no verdict.
Clause-order invariance within an episode changes no grouping/matching outcome.

**Legit-control tradeoff:** recall will drop where the segmenter cannot type a
clause. Those givens become cues/abstentions with named parse gaps instead of
wrong triples. That is fidelity: a smaller true store beats a larger false one,
because Works 1 and 3 prove things over it.

## 6. Work 3 — Analogical transfer recognition: seeded causal projection

The failure (Qazi #6): seeded causal systems abstain as "properties, not a
mechanism" (F1), "surface similarity does not license transfer" (F6), source-leak
and too-little-material gates — while the seeds state what acts on what. The gates
cannot see the structure because (a) source givens are fragmented across episodes/
clauses, (b) target is an entity bag, (c) recognition is pattern-matching on
surface form instead of alignment over the proposition store. Work 2 fixes (a);
the generation-quality brief's target frame fixes (b); this section specifies (c).

### 6.1 Recognition criterion (when projection is licensed)

A seeded source episode S licenses projection onto target frame T iff an alignment
exists such that:

1. **Structured both sides:** S contains ≥2 first-order propositions connected by
   shared arguments or a higher-order proposition (CAUSE/ENABLE/PREVENT/REQUIRE);
   T contains ≥1 relation or goal proposition and ≥2 typed entities. A single
   isolated relation with no governing higher-order relation is a cue, not a
   mechanism — unless it is itself the seeded causal claim and T asks for exactly
   its application (same-domain derivation, grounded route, not analogy).
2. **One-to-one + parallel connectivity** (Gentner 1983): entity mapping injective;
   matched proposition correspondences force argument correspondences.
3. **Connected matched system:** relation–relation matches form one connected
   system, size ≥2, or size 1 governed by a matched higher-order relation.
   Slot-only matches never qualify.
4. **Border candidate inference** (Forbus et al. 1997): ≥1 projected proposition
   not already stated in T/givens (graph-level, canonical form), whose substructure
   intersects the matched system; support above floor, extrapolation in band
   (generation-quality §7.2). Restatement is recall; unsupported projection is
   invention; neither is transfer mechanism.
5. **Type compatibility + constraint respect:** projected arguments satisfy
   predicate signatures (or explicit organ-substitution assumption with defined
   introduced entity, ≤1 for mechanism tier); no forbidden means, no goal-polarity
   reversal, no silent resource breach; no source leak (source-only entities/
   predicates/states absent from projection and verbalisation).
6. **Falsifiable check + failure point** in target terms (observable, direction,
   comparator; weakest link named from the graph).

When 1–6 hold, abstention is **over-refusal** and must not happen: the candidate
emits at derived-mechanism tier (never `done`), hedged as hypothesis, with mapping,
assumptions, differences, check and failure point stated. When any of 1–6 fails,
abstention/cue is **correct** and must name the missing structure
(`no_connected_matched_system`, `unmapped_load_bearing_role:<role>`,
`ambiguous_mapping`, `constraint_conflict:<…>`, `no_observable`,
`parse_uncertain:<prop>`, …). The distinction is decidable from the graph; no
surface-similarity score participates in the decision (retrieval quarantined:
MAC-style family-vector shortlist only, score discarded).

### 6.2 Algorithm

```
recognise_transfer(task, store, budget):
  T = parse_frame(task)                    # Work 2: entities, props, goal, constraints, observables
  if not structured(T): return cue/abstain(missing=[no_structured_target])
  sources = shortlist_episodes(store, T)    # predicate-family + higher-order content
                                           # vector; surface noun overlap capped, discarded
  candidates = []
  for S in sources:                        # episodes, not clauses (Work 2 grouping;
                                           # try alternate groupings if ambiguous)
      for gmap in align(S, T, beam):       # competing gmaps, branch-and-bound;
                                           # hard: 1-1, parallel connectivity, type compat
                                           # soft: predicate semantic sim, pragmatic centrality
          cand = project_border(S, T, gmap)   # border inferences, skolems defined or missing
          cand.scores = score(cand, T)        # systematicity (trickle-down, normalised),
                                              # support, extrapolation, coverage, coherence
          cand.missing = hard_gate_failures(cand, T)   # §6.1 items 1-6
          candidates.append(cand)
  rank lexicographically (tier band, coverage band, support band, weighted score)
  if best passes §6.1 and margin over incompatible runner-up is clear:
      verbalise from graph; round-trip check (Work 1 §4.4); emit derived_mechanism
  elif best is a connected fragment: emit cue with missing[] named
  else: abstain with union of missing[] + curiosity question asking for exactly that
```

Causal-mechanism questions ("why does X happen") over seeded episodes are the
same-domain special case: if the episode contains a CAUSE chain reaching the asked
state, the answer is grounded restatement/application of that chain (correction/
recall route), not analogy and not abstention. False-belief, constraint and numeric
composition are separate grounded routes over the same store (belief propositions
with ATTRIBUTED_TO higher-order records; constraint search over stated constraints;
sequential arithmetic composition §4.3) — specified here only to note they must
not be routed through the analogy gate, where they currently die. Kabir implements
them as grounded derivations over Work 2 records in the same round if budget
allows; otherwise they remain named abstentions, honestly reported, not analogy
failures.

### 6.3 Correct abstention vs over-refusal: measurement

Report per category, on Farhan synthetic suites + future blinds in aggregate:
coverage (mechanism emitted), selective risk (wrong mechanism / emitted), and
over-refusal rate (abstained although §6.1 structure was present in seeds — judged
on synthetic suites where structure presence is known by construction). Targets for
this round: over-refusal → 0 on synthetic seeded-transfer suites (structure present
⇒ mechanism or cue with correct missing code; never F1/F6-style surface refusal);
wrong-mechanism risk stays 0 on suites; underspecified tasks still abstain 100%
(blind #6's genuine progress must not regress); surface-trap sources (similar nouns,
no causal system) lose to surface-distant structural matches. Confidence must rank:
mechanism > strong cue > weak cue > abstention, computed from candidate evidence
(generation-quality §9.3), never flat within tier.

**Legit-control tradeoff:** recognising more seeded structure will emit more
derived mechanisms, some of which will be wrong in the target (analogy is not
proof). The bound is tier honesty (derived, hedged, check + failure point,
retractable) plus selective-risk measurement — not pre-emptive refusal. A derived
mechanism that fails its stated check is useful thinking; an abstention over a
fully seeded mechanism is not.

## 7. Implementation sequence for Kabir (one editor, coordinator checkpoints)

1. **Proposition store + segmenter (Work 2 §5.1–5.2 steps 1–4).** Schema, clause
   segmentation/typing, role-typed emission, scope pass. Farhan gold suite first.
2. **Defaults inversion gates (Work 1)** over the store: F8 scope proof, reserved
   phrase grammar, numeric proof obligation, salad graph coherence; delete label
   exemptions everywhere; three-valued outcomes with codes. Mahnoor fresh-matrix
   re-audit is the checkpoint — neighbouring variants, not her cells.
3. **Higher-order pass + canonicalisation + episode grouping (Work 2 steps 5–8).**
   `typed_relations` view over asserted/presupposed only.
4. **Transfer recognition (Work 3)** over episodes + target frames, competing
   gmaps, support/extrapolation, missing-structure abstention; retire surface
   F1/F2/F6-style refusal reasons in favour of structural codes. Qazi fresh blind
   is the checkpoint; no tuning on blind wording.
5. **Confidence recalibration + (coverage, risk) reporting** per gate and category.
   Aggregate calibration only.

Each step: deterministic tests, regression suite, payload ≤ existing cap, latency
within current envelope (blind #6 median 0.060s; beam alignment over small graphs
is not the bottleneck — parsing is). API additive only. No step ships on module
existence; each ships on its probe matrix.

## 8. Risks, limits, and what not to claim

- **Hand segmenter ceiling.** Without a real parser or LLM, clause typing will miss
  complex embeddings. UNPROVED absorbs this safely but caps coverage. Claim
  fidelity only as measured on Farhan's gold suite.
- **Lexicon completeness is ongoing work.** Governing-predicate classes, predicate
  signatures, nominalisations, entity types: gaps demote, never default-pass.
  Growth is by grammatical/semantic class with tests, never by audit vocabulary.
- **Coherence ≠ truth; systematicity ≠ truth.** A coherent, systematic, falsifiable
  derived mechanism can still be wrong. Tier, hedge, check, failure point and
  retraction exist for this reason.
- **Abstention may rise before generation does** if Work 1 ships ahead of Works
  2–3. Ship as one round or report the imbalance plainly.
- **No grade claim.** Nothing here raises the strict 68–70/100 or human-like
  ~44–46% by itself. Grade movement requires future blind evidence: transfer
  mechanism at last, generation-category mechanisms, derived tier majority
  non-salad, confidence ranking correct, Mahnoor fresh matrices passing.
- **No consciousness/human-like claims; no execution responsibility.** JagMind
  thinks, explains how-to-achieve, and names what would prove it wrong. It does
  not build, deploy, or act.

## References

Design-supporting (verification level in §2):

- Banarescu, L., et al. (2013). Abstract Meaning Representation for sembanking.
  *LAW 2013*, 178–186. https://aclanthology.org/W13-2322.pdf
- Del Corro, L., & Gemulla, R. (2013). ClausIE: Clause-based open information
  extraction. *WWW 2013*. https://dl.acm.org/doi/10.1145/2488388.2488420
- Forbus, K. D., Gentner, D., Everett, J. O., & Wu, M. (1997). Towards a
  computational model of evaluating and using analogical inferences. *CogSci 1997*,
  229–234. https://groups.psych.northwestern.edu/gentner/newpdfpapers/ForbusGentnerEvWu97.pdf
- Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural
  networks. arXiv:1705.08500. https://ar5iv.labs.arxiv.org/html/1705.08500
- Gentner, D. (1983). Structure-mapping: A theoretical framework for analogy.
  *Cognitive Science, 7*(2), 155–170.
  https://groups.psych.northwestern.edu/gentner/papers/Gentner83.2b.pdf
- Karttunen, L. (1973). Presuppositions of compound sentences. *Linguistic Inquiry,
  4*(2), 169–193.
- Kurby, C. A., & Zacks, J. M. (2008). Segmentation in the perception and memory of
  events. *Trends in Cognitive Sciences, 12*(2), 72–79.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC2263140/
- Mann, W. C., & Thompson, S. A. (1988). Rhetorical structure theory: Toward a
  functional theory of text organization. *Text, 8*(3), 243–281.
- Morante, R., & Daelemans, W. (2009). A metalearning approach to processing the
  scope of negation. *CoNLL 2009*, 21–29.
- Morante, R., Liekens, A., & Daelemans, W. (2008). Learning the scope of negation
  in biomedical texts. *EMNLP 2008*, 715–724. https://aclanthology.org/D08-1075.pdf
- Stanovsky, G., Ficler, J., Dagan, I., & Goldberg, Y. (2016). Getting more out of
  syntax with PropS. arXiv:1603.01648. https://arxiv.org/abs/1603.01648
- Stanford Encyclopedia of Philosophy. Quotation.
  https://plato.stanford.edu/Entries/quotation/
- Unicode Consortium. UTS #39: Unicode Security Mechanisms.
  https://www.unicode.org/reports/tr39/tr39-27.html
- Zacks, J. M., et al. (2007). Event perception: A mind/brain perspective.
  *Psychological Bulletin, 133*(2), 273–293.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC2852534/

Abstract/secondary only, excluded from design (§2.12):

- Fellegi, I. P., & Sunter, A. B. (1969). A theory for record linkage. *Journal of
  the American Statistical Association* — secondary summaries only; terminology use
  only, no design dependence.

Internal sources: team roster `~/workspace/jagmind-team-roster.md`; blueprints
`~/workspace/user/files/paise_2.txt` (Phase 2, Parts 1–18) and
`~/workspace/user/files/JAGMind_Phase3.txt` (Phase 3, Stages 18–27), both read
whole; `qazi-blind6-20261230.md`; `mahnoor-reaudit7-20261230.md`;
`research/generation-quality-20261230.md`; read-only grep verification of code
anchors at HEAD `d00d08b`. No blind or audit task wording was used as a design
target; all probe suites specified are fresh neighbouring variants.

— Arham (Research) + Ayaan (Creative & Imagination)
