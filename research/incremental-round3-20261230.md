# Arham Research — JagMind Incremental Round 3 (2026-12-30)

**Department:** Research (Arham) · **Owner:** Mohammad Ismail · **Repo:** read-only, not edited.
**Question for this round:** how to design *principled* gates — not inventory lists of
allowed/blocked surface forms — that let legitimate correction and composition through
while blocking seed-echo and derived salad, given the observed tradeoff between
over-refusal (abstaining on answerable/correctable tasks) and false-done (claiming a
mechanism that is only echo/salad).

**Verification rule used:** every source below was checked by web search in this round
for authors, year and venue. Sources that could not be verified that way are excluded
(§8). Sources seen only as abstract/publisher page are marked **[abstract-only]** and
no claim below rests on their full text. Two bibliographic corrections fell out of the
checking and are worth recording because earlier informal citations had them wrong:
AGM (Alchourrón, Gärdenfors & Makinson 1985) is in *The Journal of Symbolic Logic*,
not *Erkenntnis*; Dolan & Brockett's paraphrase-corpus paper is IWP **2005**, not 2004.
Hedberg (2000) issue number is reported inconsistently by secondary sources, so it is
omitted rather than guessed.

---

## 0. The one-sentence synthesis

All six topics converge on the same architecture: **canonicalise the input into typed
propositions, require every claimed conclusion to carry a checkable derivation
(provenance DAG) over those propositions, and make the accept/abstain decision on
separated confidences with an explicit cost ratio — never on surface resemblance to
known-good or known-bad strings.** Echo and salad are what you get when resemblance
substitutes for derivation; over-refusal is what you get when a gate that cannot tell
the difference is tightened globally instead of being given a better discriminator.

Three separations do most of the work, and each section below is an instance of one:

1. **Parse confidence ≠ derivation confidence ≠ world confidence.** A sentence can be
   parsed certainly and still support no mechanism; a derivation can be valid over
   premises that are themselves only user-asserted. Collapsing these into one score is
   what makes a single threshold simultaneously too strict (corrections, clefts) and
   too lax (fluent salad).
2. **Identity of proposition ≠ identity of wording.** Clefts, extraposition, paraphrase
   and particle alternation change wording without changing (or while changing) the
   proposition. Gates must compare canonical propositions, not strings.
3. **Adjacency/sequence ≠ causation, and mention ≠ assertion.** Discourse relations,
   presupposition and attribution are fields on a proposition, not decorations.

---

## 1. Over-refusal vs false-done: risk–coverage / selective prediction

### 1.1 What the literature establishes

- Chow (1970) **[abstract-only]** framed classification with a reject option as an
  error/reject tradeoff with an optimum rejection rule: reject when the best
  posterior is below a threshold set by the relative costs of error, rejection and
  correct recognition. The threshold is therefore a *cost statement*, not a quality
  constant.
- El-Yaniv & Wiener (2010) named the **risk–coverage (RC) tradeoff**: selective
  classification trades coverage for accuracy, and the object of study is the whole
  RC curve — risk as a function of coverage — not a single operating point.
- Geifman & El-Yaniv (2019, SelectiveNet) showed empirically that integrating the
  reject option into the model (optimising prediction and selection jointly for a
  target coverage) beats thresholding a confidence score bolted onto a frozen model,
  i.e. *where* abstention is decided matters as much as the threshold.
- Röttger et al. (2024, XSTest) measured over-refusal directly: 250 safe prompts that
  a well-calibrated model should not refuse, paired with 200 unsafe contrasts, across
  ten prompt types (homonyms, figurative language, safe targets, …). Their diagnosis
  was **lexical overfitting** — refusal triggered by surface words rather than by the
  request's actual content — and their method was *contrast pairs*: minimally
  different items on opposite sides of the boundary.

### 1.2 Design implications for JagMind

1. **Report the curve, not the point.** For each task family (correction, composition,
   transfer, generation), evaluation should report risk (false-done + wrong) at
   several coverages, plus over-refusal rate on the answerable subset. A round that
   lowers false-done by abstaining on everything has moved along the curve, not
   improved the system; only a curve shift (lower risk at same coverage) is progress.
   This is the formal version of "safer, not smarter" and should be stated that way.
2. **Costs are asymmetric per speech act, so thresholds must be too.** Chow's rule
   makes this explicit: threshold = f(cost of error / cost of rejection). For a
   *mechanism claim*, false-done is the expensive error (it corrupts the grade and
   the user's trust), so the bar is high. For an *explicit user correction*, refusing
   to apply it is the expensive error (the system keeps reasoning from a value the
   user just retracted — a guaranteed wrong), so the bar for applying a well-formed
   correction should be low, with abstention reserved for genuine target ambiguity
   (§2). One global confidence threshold cannot express both; that is a principled
   reason the current gate oscillates between over-refusal and false-done.
3. **Build XSTest-style contrast pairs for the gate itself.** For every salad/echo
   pattern the gate blocks, there should exist a minimally different legitimate item
   it must pass (same vocabulary, real derivation), and vice versa. If a proposed gate
   change cannot be stated as separating such pairs by a *structural* feature
   (derivation shape, role binding, relation type), it is lexical overfitting in
   Röttger et al.'s sense and will buy false-done reduction with over-refusal.
4. **Integrate selection with derivation, don't bolt it on.** SelectiveNet's lesson
   translated to a rule system: the abstain decision should be made by the same
   machinery that builds the derivation (it knows which premise is missing, which
   parse is ambiguous), producing a *reason-coded* abstention
   (`missing-premise`, `ambiguous-target`, `sequence-only`, `parse-ambiguous`), not
   by a post-hoc score over the finished headline. Reason codes are also what let the
   calling agent rescue intelligently instead of guessing.

---

## 2. Correction application and belief-revision gating

### 2.1 What the literature establishes

- Alchourrón, Gärdenfors & Makinson (1985, AGM) formalised theory change:
  **contraction** (remove a proposition and whatever depends on it, preserving as
  much else as possible — partial meet over maximal consistent subsets), **revision**
  via the Levi identity (contract by ¬x, then expand with x), and postulates including
  *success* (the new proposition is in the revised theory), *consistency*, and
  *minimal change* (nothing unrelated is lost).
- Katsuno & Mendelzon (1991) showed AGM describes **revision** (new information about
  a static world — the old belief was wrong) but not **update** (the world itself
  changed — the old belief was right, then). The operators differ: revision selects
  the closest models of the new fact; update moves each old model minimally. Applying
  the wrong operator gives wrong inferences (their examples turn on exactly this).
- Lewandowsky et al. (2012) **[abstract-only]** and Ecker et al. (2022) review the
  **continued influence effect**: corrected misinformation keeps influencing reasoning
  even when the correction is remembered and believed, because the original
  information is not erased/replaced and because retraction leaves a coherence gap.
  Corrections work better when they supply an **alternative causal explanation** that
  fills the gap, rather than merely negating.
- Schegloff, Jefferson & Sacks (1977) analysed **repair** in conversation: repair
  *initiation* (locating the trouble source) is distinct from repair *outcome*, and
  other-initiated repair typically only locates the trouble, leaving the correction
  itself to the speaker. A correction that does not identify its trouble source is
  structurally incomplete.
- Clark & Schaefer (1989) modelled **grounding**: a contribution is added to common
  ground only after presentation *and* acceptance — mutual belief that it was
  understood well enough for current purposes. Assertion alone does not ground.

### 2.2 Design implications

1. **A correction is a typed operation, not a new fact to append.** Gate it on
   structure, not vocabulary: (a) a *target* — an existing proposition/slot it
   replaces, identified explicitly (old value, negation, "not X but Y") or by unique
   match on slot type + entity + unit; (b) a *replacement* of the same slot type;
   (c) *scope* (this instance / henceforth / in general). If (a) is uniquely
   resolvable, apply it — this is the low-bar case of §1.2. If (a) matches several
   targets, abstain *narrowly* with `ambiguous-target` and name the candidates;
   do not reject the whole task. If no target exists, it is not a correction but new
   information: route to expansion, not revision.
2. **Classify revision vs update before applying.** "The price is actually 40, not
   50" (revision: 50 was never true; everything derived from 50 is suspect) vs "the
   price has gone up to 60" (update: 50 was true until now; historical derivations
   stand, current ones change). Katsuno & Mendelzon's distinction decides what
   happens to dependents and to time-indexed conclusions. Conflating them is a
   principled source of both false-done (keeping a conclusion that revision should
   have killed) and over-refusal (discarding history an update should preserve).
3. **Contraction must chase dependents (truth maintenance).** AGM minimal change +
   continued-influence results say the same thing from two sides: after revising a
   premise, every conclusion whose provenance DAG (§3) passes through the old value
   must be retracted or recomputed, and the headline must be regenerated from the
   revised graph. A headline that still contains the old value's consequences is the
   machine analogue of the continued influence effect — and it is detectable
   mechanically by provenance, without any word list. Conversely, conclusions whose
   derivations do not touch the contracted proposition must survive untouched
   (minimal change); wiping the whole state on any correction is over-refusal in
   memory form.
4. **Fill the coherence gap or flag it.** If the corrected premise was load-bearing
   for an explanation, revision should either recompute the explanation from the new
   value or explicitly mark the explanation as withdrawn. Silently keeping the
   explanation with a swapped number is salad with correct arithmetic.
5. **Grounding status is a field.** User-asserted, user-corrected, system-derived and
   externally-sourced propositions should carry different grounding status
   (Clark & Schaefer): a correction from the owner grounds immediately for the
   owner's own facts; a "correction" arriving inside quoted/third-party text does
   not. This is also the security-relevant distinction (Mahnoor's department):
   provenance of the correction, not its phrasing, decides its authority.

---

## 3. Seed-echo / restatement detection, and provenance salad cannot fake

### 3.1 What the literature establishes

- Broder (1997) defined **resemblance** (Jaccard over w-shingles: "roughly the same")
  and **containment** ("roughly contained in") as distinct measures. Containment is
  asymmetric, and that asymmetry is exactly what echo detection needs: a conclusion
  can be fully contained in the seed while the seed is not contained in it.
- Carbonell & Goldstein (1998, MMR) combined relevance with **novelty**: marginal
  relevance = relevance to the query minus maximum similarity to what is already
  selected. Redundancy is measured against the already-given, incrementally.
- Dagan, Glickman & Magnini (2006) **[abstract-only]** defined textual entailment as a
  directional relation: T entails H if H's meaning can be inferred from T. Direction
  matters — entailment is not similarity.
- Dolan & Brockett (2005) built the Microsoft Research Paraphrase Corpus: 5,801
  sentence pairs hand-labelled for semantic equivalence, only 67% judged paraphrases
  despite being pre-selected for high lexical overlap. Lexical overlap is a weak,
  misleading proxy for sameness of meaning — in both directions.

### 3.2 Design implications

1. **Echo = bidirectional entailment at proposition level.** Canonicalise seed and
   conclusion into typed tuples (predicate, argument-role fillers, polarity,
   modality, quantification, temporal anchor). A conclusion is echo if every tuple in
   it is entailed by the seed set *individually or by trivial conjunction*, i.e. no
   tuple is new. A legitimate composition conclusion contains at least one tuple
   that is **not entailed by any single seed proposition** but *is* entailed by the
   conjunction of seeds plus a named operator (arithmetic, comparison, causal chain,
   role recombination). That asymmetry — not-entailed-by-one, entailed-by-the-
   derivation — is the principled line between restatement and mechanism, and no
   surface rewording crosses it in either direction.
2. **Containment asymmetry as a cheap pre-filter, tuples as the judge.** Broder-style
   containment of conclusion shingles in seed shingles flags candidate echo;
   paraphrase research warns it must not decide alone (high overlap can be a real
   correction — "not 50 but 40" — and low overlap can be pure echo in synonyms).
   Decide on tuples; use containment only to route scrutiny.
3. **Novelty is marginal and question-relative (MMR at tuple level).** Score a
   candidate conclusion by relevance to the asked slot minus its maximum tuple-level
   similarity to seed propositions. A conclusion can be novel but irrelevant
   (salad's favourite disguise: true, new, and not an answer) or relevant but not
   novel (echo). Mechanism requires both terms.
4. **Provenance features salad cannot fake.** Require each claimed conclusion to ship
   a derivation DAG whose leaves are seed/correction proposition IDs and whose
   internal nodes are operators with typed preconditions. Then run checks that are
   cheap for a real derivation and impossible to satisfy by fluency:
   - **Role binding:** the same entity ID must fill consistent roles across steps
     (the thing that increases is the thing whose increase causes the effect).
     Salad typically reuses nouns without binding them.
   - **Deletion test:** removing any load-bearing premise must collapse support for
     the conclusion. If the headline survives deletion of its supposed premises, it
     was never derived from them.
   - **Perturbation sensitivity:** changing a seed value/entity in a way the operator
     is sensitive to must change the conclusion predictably; echo is invariant to
     such changes (or changes only cosmetically), and salad changes arbitrarily.
   - **Renaming invariance:** systematically renaming entities must leave the
     derivation valid. A "mechanism" that only works with the original nouns was
     memorised phrasing, not structure.
   - **Arity/type discipline:** every operator's arguments must be present, of the
     right type and unit, with polarity/modality preserved through the step.
     Salad characteristically drops a qualifier (modal, negation, quantifier) at
     exactly the step where it becomes inconvenient.
   - **Source independence:** two premises that are paraphrases of one seed count as
     one source. Counting echo as corroboration inflates confidence (§6).
5. **Correction is the controlled exception to echo-blocking.** A correction
   conclusion *should* be highly contained in the seed plus the correction turn —
   that is what applying it means. The gate must therefore evaluate echo relative to
   the *task type*: for correction, the novelty is the slot change and the retraction
   of dependents; for generation/composition, novelty must be a new tuple. Applying
   the generation echo test to corrections is a direct cause of correction
   over-refusal.

---

## 4. Sequence vs causation in discourse (RST and neighbours)

### 4.1 What the literature establishes

- Mann & Thompson (1988) **[abstract-only]** founded Rhetorical Structure Theory:
  texts decompose into nucleus–satellite spans joined by rhetorical relations, each
  relation defined by constraints on nucleus, satellite and their combination, plus
  its intended effect on the reader. Nuclearity is the load-bearing idea: the nucleus
  carries the main point; the satellite supports it.
- Taboada & Mann (2006) review RST's open problems, including reliability of
  analyses and the nature of relations — a warning that relation labels assigned
  without constraint-checking are not reproducible, even for humans.
- Asher & Lascarides (2003) **[abstract-only, book]** (SDRT) separate **Narration**
  (events in sequence, the second a consequence in the loose narrative sense) from
  **Explanation/Result** (a causal relation between events), with defeasible rules
  whose application depends on causal knowledge, not on adjacency or tense alone.
- Prasad et al. (2008, PDTB 2.0) annotate discourse relations lexically: explicit
  connectives, implicit relations between adjacent sentences, AltLex, and crucially
  **EntRel** (entity coherence only) and **NoRel** categories — i.e. the corpus
  explicitly records that adjacency often carries *no* causal (or any) relation, and
  sense annotation is hierarchical (class → type → subtype) with agreement dropping
  as senses get finer.

### 4.2 Design implications

1. **Default for adjacency is sequence/entity-coherence, never cause.** Two adjacent
   propositions get `sequence` (or EntRel) unless positive causal evidence exists:
   an explicit causal connective *in its causal sense*, a mechanism linking the
   events through bound roles (§3.2), or counterfactual dependence the system can
   state ("had X not happened, Y would not have, because …"). Temporal order is
   necessary for causation and nowhere near sufficient; a gate that upgrades
   "after" to "because" manufactures mechanism — the classic false-done.
2. **Relation labels must be earned by constraints, RST-style.** Assigning `Cause`
   should require checking the relation's constraints (cause precedes effect, same
   or linked participants, a plausible transmission path) the way Mann & Thompson
   define relations, not pattern-matching a connective list. Connectives are
   polysemous ("since" temporal/causal, "so" result/discourse-marker, "then"
   sequence/inference); the sense must be disambiguated by the constraint check,
   and unresolved polysemy is a reason-coded abstention on that edge, not a guess.
3. **Nuclearity disciplines the headline.** The headline/mechanism claim must be
   built from nuclei; a satellite (background, elaboration, concession) promoted to
   headline is a structural false-done even if every word is true. Conversely,
   refusing to answer because satellites are unresolved, when the nucleus chain is
   complete, is over-refusal — answer from the nuclei and mark satellite uncertainty.
4. **Implicit relations are the ambiguous case; price them accordingly.** PDTB's
   agreement gradient (explicit > implicit; class > subtype) is empirical evidence
   that implicit causal readings are genuinely uncertain. Confidence for a causal
   edge should therefore depend on its evidence type (explicit connective >
   mechanism-derived > adjacency-inferred), and adjacency-inferred causation should
   rarely clear a mechanism-claim threshold on its own.

---

## 5. Cleft / extraposition proposition identity

### 5.1 What the literature establishes

- Prince (1978) **[abstract-only]** showed wh-clefts and it-clefts are not
  interchangeable: the presupposed clause of a wh-cleft is information the hearer is
  assumed to be thinking about; it-cleft presuppositions may be merely known, or
  even not known to the hearer but presented as known fact (informative-presupposition
  it-clefts).
- Hedberg (2000) **[abstract-only]** analysed the cleft pronoun + cleft clause as a
  discontinuous definite description, sharing existential and **exhaustiveness**
  conditions with definites; the cleft clause is an extraposed complement of the
  pronoun.
- Lambrecht (2001) defined the cleft's defining property as **a single proposition
  expressed via biclausal syntax**: matrix and subordinate clause divide labour —
  the relative-clause predicator assigns the shared argument its semantic role, the
  matrix assigns it the pragmatic role of focus. The canonical (non-cleft)
  counterpart has the same truth conditions.
- Kaltenböck (2004, book; corpus study of ICE-GB) showed it-extraposition
  ("It is surprising that …") is the statistically unmarked variant, chosen by
  information structure and end-weight, and that extraposed and non-extraposed
  variants are not generally interchangeable in authentic text.
- Huddleston & Pullum (2002) **[abstract-only, grammar]** treat extrapositional *it*
  as dummy subject with the content clause as extraposed subject (interpreted
  semantically as subject), and the it-cleft as foregrounding one element as
  complement of *be* while backgrounding the rest in a relative-like clause.

### 5.2 Design implications

1. **Canonicalise clefts to one proposition plus information-structure fields.**
   "It was the valve that failed" → proposition `fail(valve)`, focus = valve,
   presupposition = ∃x fail(x), exhaustiveness flag set (Hedberg). The proposition
   is then *identical* to the canonical "The valve failed" for echo/derivation
   purposes (§3), while focus/exhaustiveness remain available for answering
   "which one?" questions. Without canonicalisation, a cleft restatement of the seed
   sails past string-based echo checks (false-done), and a cleft correction
   ("It was the pump, not the valve, that failed") fails to match its target
   (correction over-refusal). Both failures are the same missing normalisation.
2. **Distinguish the three *it* constructions by structure, not by the word *it*.**
   (a) It-cleft: *it + be + focused constituent + relative clause* — one proposition,
   focus on the constituent. (b) Extraposition: *it + be + evaluative predicate +
   that-clause* — two layers: an evaluation/stance predicate over an embedded
   proposition; the embedded proposition is mentioned-and-evaluated, and its truth
   status depends on the predicate (factive "it is clear that P" vs non-factive
   "it is possible that P"). (c) Referential *it*: an ordinary pronoun needing an
   antecedent. The discriminator is syntactic (what follows *be*, whether the clause
   has a gap linked to the focused constituent), so it generalises; a list of
   adjectives that "take extraposition" does not, and will misfire on novel
   predicates in both directions.
3. **Presupposed ≠ asserted, and neither is automatically new.** Prince's
   informative-presupposition clefts present new content *as if* known. For
   provenance, presupposed content in a cleft should be marked
   `presupposed-in-source`: it can be used, but it cannot count as independently
   corroborated, and a conclusion that merely extracts the presupposition is echo
   (§3), however it is dressed. Exhaustiveness, likewise, is a separate claim
   ("only the valve") that needs its own support; importing it silently from cleft
   form into a mechanism headline overclaims.
4. **Extraposition evaluation is stance, not mechanism.** "It is surprising that
   pressure rose" contributes `surprising(pressure-rose)`; the mechanism, if any,
   must come from elsewhere. Treating the evaluative matrix as a causal step is
   salad; refusing the whole sentence because the matrix is evaluative, instead of
   extracting the embedded proposition with its factivity status, is over-refusal.

---

## 6. Bare-plural and particle parsing ambiguity

### 6.1 What the literature establishes

- Carlson (1977) argued English bare plurals are unified: they denote **kinds**
  (proper-name-like), and the generic vs existential readings ("Dogs bark" vs
  "Dogs are in the yard") arise from how the predicate/context acts on the kind
  denotation, not from an ambiguity in the NP itself; the null determiner is not a
  plural indefinite article.
- Chierchia (1998) gave the neo-Carlsonian account: nouns can denote kinds, with
  type-shifting between kind and instance readings; English bare plurals shift to
  kind where defined and to existential quantification otherwise, with predicate
  class deciding.
- Dayal (2004) linked number marking and (in)definiteness in kind terms: in English
  plural/mass kinds can be bare while singular kinds require the definite
  determiner; indefinite readings of kind terms are derivative on the kind reading.
- Bolinger (1971) **[abstract-only, book]** treated the phrasal verb as a lexical
  unit whose meaning is not simply the sum of verb + particle, on a gradient of
  cohesion. Dehé (2002) **[abstract-only, book]** analysed transitive particle verbs
  and the continuous/discontinuous alternation ("hand in the manuscript" / "hand
  the manuscript in") as information-structure-driven, not optional.
  Gries (1999) showed particle placement is multifactorial (syntactic, semantic,
  pragmatic factors jointly), and gave the classic diagnostics separating particle
  from preposition: alternation availability, pronoun placement (pronoun object
  precedes a particle, follows a preposition), and stress.
- Sag, Baldwin, Bond, Copestake & Flickinger (2002) surveyed multiword expressions
  as idiosyncratic interpretations crossing word boundaries, needing distinct
  treatments (listing, hierarchical lexicons, restricted rules, statistical
  affinity) — no single mechanism covers the class.

### 6.2 Design implications

1. **Bare plural: store the reading, decided by predicate class, with ambiguity
   preserved.** Kind-level predicates ("be extinct", "be widespread", "evolve")
   force the kind reading; stage-level/episodic predicates ("are barking", "were
   delivered yesterday") force existential instances; individual-level/generic
   contexts ("Dogs bark", habitual aspect) give the generic reading over instances.
   The parser should output `reading ∈ {kind, generic, existential}` plus the
   deciding feature, and when the predicate does not decide, keep both readings
   with split confidence instead of forcing one. Forcing is what creates both
   error types: reading a kind claim as existential invents instances (false-done
   mechanism about particular dogs/valves), and refusing every bare plural as
   "ambiguous" is over-refusal of perfectly determinate kind/generic statements.
   Scope behaviour (bare plurals take narrow scope under negation/quantifiers,
   Carlson) should be respected in tuple canonicalisation so that "Dogs are not
   here" is not split into contradictory instance claims.
2. **Particle vs preposition: decide by construction tests, not by a verb list.**
   A particle has no complement of its own; a preposition takes an NP complement.
   Diagnostics that generalise to unseen combinations: (a) if the following NP can
   be the verb's object and the particle can follow it ("look the number up"),
   particle; if the NP is complement of the preposition and cannot move
   ("look up the chimney" ≠ *"look the chimney up" in that sense), preposition;
   (b) pronoun placement ("look it up" vs "look up it" ungrammatical for particle
   reading; "look at it" for preposition); (c) whether verb+particle has an
   idiomatic/aspectual meaning not composed from parts (Bolinger's gradient,
   Sag et al.'s MWE classes) — if so it must be one lexical predicate in the tuple,
   because splitting "put up with" / "turn down" (reject) into verb + spatial
   particle fabricates a mechanism. A memorised phrasal-verb inventory fails on
   novel combinations and on literal uses of listed ones ("turn down the road");
   the construction tests do not.
3. **Ambiguity that does not affect the asked slot must not cause abstention.**
   If both parses agree on the proposition the question asks about, answer with the
   shared content and note the ambiguity; abstain only when the readings diverge on
   the asked slot (e.g. kind vs existential matters for "how many?"). This is the
   general form of §1's cost logic applied inside the parser: uncertainty is priced
   by its effect on the answer, not by its mere presence. The same rule covers
   cleft/extraposition ambiguity (§5) and connective polysemy (§4).

---

## 7. Consolidated gate design (what to build, in priority order)

1. **Canonical proposition layer first.** Every input sentence → typed tuples with
   fields: predicate (lexical unit, particles included), role-bound arguments,
   polarity, modality, quantification/reading (kind/generic/existential), temporal
   anchor, discourse status (asserted/presupposed/attributed/evaluated), grounding
   status, source span IDs. Clefts and extraposition canonicalise here (§5);
   bare plurals and particles resolve or split here (§6). All downstream gates
   compare these tuples, never strings.
2. **Derivation-required conclusions.** A mechanism/composition headline must ship a
   provenance DAG (leaves = proposition IDs, internal nodes = typed operators).
   No DAG, no mechanism claim — the system may still answer descriptively or
   abstain with a reason code. Run deletion, perturbation, renaming, role-binding
   and arity checks on the DAG (§3.2). These are the features salad cannot fake,
   because they test counterfactual behaviour of the derivation, not fluency of
   the headline.
3. **Echo test at tuple level, task-relative.** Bidirectional-entailment/containment
   over tuples; novelty = a tuple entailed by the derivation but by no single seed;
   relevance = answering the asked slot (MMR's two terms). Corrections exempted by
   design and judged on slot-change + dependent-retraction instead (§2, §3.2.5).
4. **Correction as revision/update operator with dependent retraction.** Target
   resolution, slot-type match, revision-vs-update classification, contraction of
   dependents via provenance, coherence-gap handling, grounding/authority field
   (§2.2). Low bar when target is unique; narrow reason-coded abstention when not.
5. **Discourse edges earned by constraints.** Adjacency defaults to sequence;
   causation requires connective-sense + constraint satisfaction or a mechanism
   path; headline from nuclei; edge confidence by evidence type (§4.2).
6. **Separated confidences, cost-set thresholds, reason-coded abstention.**
   Parse / derivation / world confidence kept apart; thresholds set per speech act
   from explicit error-vs-rejection costs (Chow); abstentions carry reason codes
   the caller can act on (§1.2). Calibration measured per stratum (task family ×
   evidence type), because a single pooled calibration hides exactly the strata
   where false-done lives.
7. **Contrast-pair evaluation as the acceptance test for gate changes.** Every gate
   change must be evaluated on minimally different legit-vs-salad and
   legit-vs-echo pairs (XSTest method), reporting risk–coverage curves per task
   family, over-refusal on answerable items, and false-done on blocked items.
   A change that only moves along the curve is reported as such, not as progress.

**What this does not solve:** none of the above creates genuine cross-domain
transfer or new mechanism invention where the seed contains no composable structure;
it makes the boundary honest. If generation remains at zero mechanism under these
gates, that is evidence about the generator's ceiling (as prior blind rounds
suggest), not a reason to loosen the gate — loosening converts honest abstention
into false-done at a known exchange rate (§1).

---

## 8. Unverified / excluded

- OR-Bench and other recent over-refusal benchmarks: not verified in this round
  (authors/venue not checked by search), excluded rather than cited from memory.
- Hedberg (2000) issue number: secondary sources conflict (76(2) vs 76(4));
  journal, year and pages 891–920 are consistent and are what is cited.
- Any source whose claims below would need full text but was only seen as abstract
  is marked **[abstract-only]** and used only for what its abstract/publisher
  description states.

## 9. References (verified by web search, 2026-12-30)

1. Chow, C. K. (1970). On optimum recognition error and reject tradeoff. *IEEE
   Transactions on Information Theory*, 16(1), 41–46. **[abstract-only]**
2. El-Yaniv, R., & Wiener, Y. (2010). On the foundations of noise-free selective
   classification. *Journal of Machine Learning Research*, 11, 1605–1641.
3. Geifman, Y., & El-Yaniv, R. (2019). SelectiveNet: A deep neural network with an
   integrated reject option. *Proceedings of ICML 2019* (PMLR 97).
4. Röttger, P., Kirk, H. R., Vidgen, B., Attanasio, G., Bianchi, F., & Hovy, D.
   (2024). XSTest: A test suite for identifying exaggerated safety behaviours in
   large language models. *Proceedings of NAACL 2024*, 5377–5400.
5. Alchourrón, C. E., Gärdenfors, P., & Makinson, D. (1985). On the logic of theory
   change: Partial meet contraction and revision functions. *The Journal of
   Symbolic Logic*, 50(2). (Page range not confirmed in this round's search;
   omitted rather than guessed.)
6. Katsuno, H., & Mendelzon, A. O. (1991). On the difference between updating a
   knowledge base and revising it. *Proceedings of KR 1991*; also in *Belief
   Revision* (Cambridge University Press).
7. Lewandowsky, S., Ecker, U. K. H., Seifert, C. M., Schwarz, N., & Cook, J.
   (2012). Misinformation and its correction: Continued influence and successful
   debiasing. *Psychological Science in the Public Interest*, 13(3), 106–131.
   **[abstract-only]**
8. Ecker, U. K. H., Lewandowsky, S., Cook, J., Schmid, P., Fazio, L. K., Brashier,
   N., Kendeou, P., Vraga, E. K., & Amazeen, M. A. (2022). The psychological
   drivers of misinformation belief and its resistance to correction. *Nature
   Reviews Psychology*, 1, 13–29.
9. Schegloff, E. A., Jefferson, G., & Sacks, H. (1977). The preference for
   self-correction in the organization of repair in conversation. *Language*,
   53(2), 361–382.
10. Clark, H. H., & Schaefer, E. F. (1989). Contributing to discourse. *Cognitive
    Science*, 13, 259–294.
11. Broder, A. Z. (1997). On the resemblance and containment of documents.
    *Proceedings of SEQUENCES 1997*, 21–29.
12. Carbonell, J., & Goldstein, J. (1998). The use of MMR, diversity-based
    reranking for reordering documents and producing summaries. *Proceedings of
    SIGIR 1998*.
13. Dagan, I., Glickman, O., & Magnini, B. (2006). The PASCAL recognising textual
    entailment challenge. In *Machine Learning Challenges*, LNCS 3944, 177–190,
    Springer. **[abstract-only]**
14. Dolan, W. B., & Brockett, C. (2005). Automatically constructing a corpus of
    sentential paraphrases. *Third International Workshop on Paraphrasing
    (IWP 2005)*.
15. Mann, W. C., & Thompson, S. A. (1988). Rhetorical structure theory: Toward a
    functional theory of text organization. *Text*, 8(3), 243–281.
    **[abstract-only]**
16. Taboada, M., & Mann, W. C. (2006). Rhetorical Structure Theory: Looking back
    and moving ahead. *Discourse Studies*, 8(3), 423–459.
17. Asher, N., & Lascarides, A. (2003). *Logics of Conversation*. Cambridge
    University Press. **[abstract-only]**
18. Prasad, R., Dinesh, N., Lee, A., Miltsakaki, E., Robaldo, L., Joshi, A., &
    Webber, B. (2008). The Penn Discourse TreeBank 2.0. *Proceedings of LREC 2008*.
19. Prince, E. F. (1978). A comparison of wh-clefts and it-clefts in discourse.
    *Language*, 54(4), 883–906. **[abstract-only]**
20. Hedberg, N. (2000). The referential status of clefts. *Language*, 76, 891–920.
    **[abstract-only]**
21. Lambrecht, K. (2001). A framework for the analysis of cleft constructions.
    *Linguistics*, 39(3), 463–516.
22. Kaltenböck, G. (2004). *It-extraposition and Non-extraposition in English: A
    Study of Syntax in Spoken and Written Texts*. Wilhelm Braumüller (Austrian
    Studies in English 90). **[abstract-only: publisher/review descriptions]**
23. Huddleston, R., & Pullum, G. K. (2002). *The Cambridge Grammar of the English
    Language*. Cambridge University Press. **[abstract-only]**
24. Carlson, G. N. (1977). A unified analysis of the English bare plural.
    *Linguistics and Philosophy*, 1(3), 413–457.
25. Chierchia, G. (1998). Reference to kinds across languages. *Natural Language
    Semantics*, 6, 339–405.
26. Dayal, V. (2004). Number marking and (in)definiteness in kind terms.
    *Linguistics and Philosophy*, 27(4), 393–450.
27. Bolinger, D. (1971). *The Phrasal Verb in English*. Harvard University Press.
    **[abstract-only]**
28. Dehé, N. (2002). *Particle Verbs in English: Syntax, Information Structure and
    Intonation*. John Benjamins. **[abstract-only]**
29. Gries, S. Th. (1999). Particle movement: A cognitive and functional approach.
    *Cognitive Linguistics*, 10(2), 105–145.
30. Sag, I. A., Baldwin, T., Bond, F., Copestake, A., & Flickinger, D. (2002).
    Multiword expressions: A pain in the neck for NLP. *CICLing 2002*, LNCS 2276,
    1–15, Springer.
