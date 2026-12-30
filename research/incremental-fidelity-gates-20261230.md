# JagMind incremental round — Research notes (Arham, Research Department)
Date: 2026-12-30

Scope and constraints honoured in these notes: JagMind is a thinking system, not an
execution system. Hand parser + rule gates only; no LLM inside, no ML component, no
templates. Analogy is not proof. Simulated material stays labelled simulated.
Current failure picture supplied by coordinator: extraction fidelity all-fields
14/26; derived "salad" confidence indistinguishable from mechanism confidence;
abstention 20/24 in blind evaluation.

Verification method: web search on 2026-12-30; citations below are only to sources
whose title/abstract/text appeared in search results with a full URL returned by
the search tool. Anything I could not verify that way is explicitly marked
UNVERIFIED or EXCLUDED at the end. No citation has been invented; where a number
is quoted it is the number shown in the retrieved source text.

---

## 1. Rule-based semantic role labelling / proposition extraction: error classes and non-ML fixes

### 1.1 Separate clause detection from proposition rendering (ClausIE pattern)
- Finding: ClausIE separates (i) detection of clauses and clause type from
  (ii) generation of propositions from a clause. It uses dependency parsing plus
  "a small set of domain-independent lexica" (e.g. copular verbs), operates
  sentence by sentence, and "requires no training data (whether labeled or
  unlabeled)". English clause types are treated as a small closed inventory
  (e.g. SV, SVC, SVO patterns in the slides).
- Source: Del Corro & Gemulla, "ClausIE: Clause-Based Open Information
  Extraction", WWW 2013. https://dl.acm.org/doi/10.1145/2488388.2488420
  (abstract text retrieved via search result).
- Engineering implication for JagMind: this is the closest published analogue
  to JagMind's hand parser and it is fully rule-based, so it is admissible under
  the no-ML constraint. Incremental fix: make the intermediate representation
  explicit and inspectable — first emit a typed clause record (clause type,
  subject span, verb span, object/complement span, adverbials, source offsets),
  and only then derive typed proposition fields from it. Fidelity failures then
  localise to one stage: wrong clause type vs. wrong field projection. That
  directly attacks the 14/26 all-fields score, because today a single wrong
  field presumably zeroes the whole record with no stage attribution.
- Limitation: ClausIE still depends on a dependency parser, which JagMind does
  not have; JagMind's hand parser must approximate clause typing with its own
  lexica, so ClausIE's reported precision/recall do not transfer. Only the
  architecture (closed clause-type inventory + two stages) transfers.

### 1.2 Two named error classes: incoherent and uninformative extractions (ReVerb)
- Finding: Fader, Soderland & Etzioni report that earlier Open IE output is
  "rife with uninformative and incoherent extractions". Incoherent = relation
  phrase has no meaningful interpretation, arising from word-by-word inclusion
  decisions. Uninformative = critical information omitted, e.g. light-verb
  constructions ("Faust made a deal with the devil" -> (Faust, made, a deal)
  instead of including "made a deal with"). Their fix is a syntactic constraint:
  a multi-word relation phrase must begin with a verb, end with a preposition,
  and be contiguous; plus a lexical constraint against overly-specific relation
  phrases. This "more than doubles the area under the precision-recall curve"
  vs. TextRunner/WOE in their evaluation.
- Source: Fader, Soderland & Etzioni, "Identifying Relations for Open
  Information Extraction", EMNLP 2011, pp. 1535-1545.
  https://aclweb.org/anthology/D11-1142.pdf
- Engineering implication: JagMind's "derived salad" is the analogue of the
  incoherent class: locally plausible words assembled without a contiguity /
  well-formedness constraint. Incremental, non-ML gates to add:
  (a) contiguity/provenance gate — every content word in a derived clause must
  trace to a contiguous source span or to a named mechanism step; a clause
  whose words come from scattered, unrelated spans is salad by construction and
  must be demoted/abstained, not merely scored lower.
  (b) light-verb / verb+noun lexicon — a small hand list (make a deal, take
  part, give rise to, etc.) so the noun is not dropped into the object field
  and the relation is not left uninformative.
  (c) over-specificity cap — relation phrase length / modifier load limit;
  excess modifiers move to separate fields (see 1.3) instead of inflating the
  relation string.
- Limitation: ReVerb's lexical constraint uses corpus frequency of relation
  phrases with distinct arguments; JagMind has no such corpus at inference time,
  so only the syntactic constraint and a hand lexicon are portable. ReVerb is
  binary-relation only; n-ary relations forced into binary form were a residual
  error class in their analysis (per retrieved slide summary — treat the exact
  percentages as UNVERIFIED, see Excluded).

### 1.3 Polarity, modality, attribution, quantity are separate fields, not relation text (MinIE)
- Finding: MinIE, built on ClausIE, represents "polarity, modality,
  attribution, and quantities with semantic annotations instead of in the actual
  extraction", and removes overly-specific constituents. Example from the
  paper's materials: "The Joker believes that Batman was not actually born in
  foggy Gotham City" -> (Batman; was born in; Gotham City) with factuality
  (-, CT) and attribution (The Joker, +, PS); dropped words are kept as
  annotations rather than deleted silently.
- Source: Gashteovski, Gemulla & Del Corro, "MinIE: Minimizing Facts in Open
  Information Extraction", EMNLP 2017, pp. 2630-2640.
  https://aclanthology.org/D17-1278.pdf
- Engineering implication: if JagMind folds negation ("not"), modality
  ("may/probably"), attribution ("X believes/said") or quantities into the
  relation/object strings, all-fields fidelity will keep failing on exactly
  those sentences, and downstream reasoning will treat a believed/possible/
  negated proposition as asserted fact — a mechanism-level error, not a
  wording error. Incremental fix: add four typed fields (polarity, modality,
  attribution, quantity) with a closed value set, defaulting to
  positive/certain/none only when the trigger lexicon is absent; when a trigger
  is present but its scope is ambiguous, set the field to unknown and lower
  tier (see Section 2) instead of guessing. Keep dropped modifiers in a
  `dropped` annotation list so minimisation is auditable and reversible.
- Limitation: MinIE's minimisation modes trade precision against recall
  (aggressive mode loses precision in their table); JagMind should use the
  safe/complete end — annotate, do not aggressively delete — because JagMind's
  problem is fidelity, not compactness. Scope of negation/modality in complex
  sentences remains genuinely hard for rules; unknown is the honest value.

### 1.4 Argument identification is the bottleneck, not role labelling (SRL error analysis)
- Finding: Pradhan et al.'s error analysis: labelling nodes already known to be
  arguments was ~90% accurate, while argument identification achieved only
  ~80% recall at 86% precision; "approximately half of the argument
  identification errors resulted from parse errors in which there was no
  syntactic constituent that aligned with the correct argument."
- Source: Pradhan et al., "Semantic Role Labeling Using Different Syntactic
  Views", ACL 2005, pp. 581-588. https://aclanthology.org/P05-1072.pdf
- Engineering implication: JagMind should score and log identification
  (did we find the right spans?) separately from classification (did we label
  the span's role/field correctly?). A single all-fields 14/26 hides which one
  is failing. If identification dominates — as in the literature — the fix is
  span-boundary rules (noun-phrase chunk boundaries, PP-attachment decisions,
  coordination splitting), not more role rules. Also: when no candidate span
  aligns cleanly (boundary ambiguity), that is a principled abstain/unknown
  trigger rather than a forced choice.
- Limitation: those numbers come from a supervised SVM system on PropBank/WSJ;
  the qualitative ordering (identification harder than labelling) is the
  transferable claim, not the percentages. JagMind must measure its own split.

### 1.5 Shared arguments across predicates; multi-predicate sentences
- Finding: In PropBank, ">80% sentences carry multiple predicates" (per the
  retrieved text), and one constituent can be shared with different roles for
  different predicates (their example: "the justices" as A1 for "force" and A0
  for "reconsider" — role transition). Ignoring predicate interaction causes
  identification errors.
- Source: "Multi-Predicate Semantic Role Labeling", EMNLP 2014, pp. 363-373.
  https://aclanthology.org/D14-1041.pdf
- Engineering implication: JagMind's parser should not assume one proposition
  per sentence. Incremental fix: allow one span to fill fields in two clause
  records with different roles, and explicitly handle coordination and control/
  raising patterns ("X forced Y to reconsider" -> Y is object of force, subject
  of reconsider) with a small hand rule set. Forcing a single assignment is a
  predictable fidelity leak on multi-clause inputs, which blind tasks likely
  contain.
- Limitation: their remedy is learned features/reranking (ML — excluded for
  JagMind). Only the error class and the shared-argument representation are
  portable; coverage will be limited to patterns JagMind hand-codes, and
  unhandled patterns should abstain rather than misassign.

### 1.6 Implicit (null-instantiated) arguments: mark unknown, do not invent
- Finding: SRL traditionally only finds overt arguments inside the sentence;
  implicit arguments inferable from discourse are a separate, hard task.
  FrameNet distinguishes definite null instantiations (recoverable from
  context) from indefinite ones (generic/unknown). Retrieved text cites
  Gerber & Chai (2010) via NomBank: implicit arguments "can add up to 65% to
  the coverage of the instantiations" (secondary citation inside the retrieved
  paper — treat the 65% as reported, not independently verified by me).
- Source: Laparra & Rigau-line work retrieved as "Sources of Evidence for
  Implicit Argument Resolution", ACL workshop 2013.
  https://aclanthology.org/W13-0114.pdf ; also Roth & Frank, "Inducing Implicit
  Arguments from Comparable Texts", Computational Linguistics 41(4), 2015
  (pre-edited PDF retrieved). https://www.cl.uni-heidelberg.de/~frank/papers/article_pre-edited.pdf
- Engineering implication: when a required field (agent, source, location) is
  not overtly present, JagMind must emit `implicit_unknown` (or
  `implicit_definite` only if a unique antecedent span exists in the provided
  context and is cited by offset), never a plausible filler. Invented fillers
  are exactly how derived salad acquires mechanism-like confidence. This also
  gives the calling agent an honest signal: it may supply context, JagMind may
  not hallucinate it. (Blueprint-consistent: thinking system; simulated/
  inferred material labelled as such.)
- Limitation: definite-null resolution is coreference-hard; a rule system will
  resolve only the easy, unique-antecedent cases. That is acceptable if the
  rest abstain — coverage loss is the price of fidelity.

### 1.7 SRL-style extraction vs. shallow extraction quality
- Finding: Christensen, Mausam, Soderland & Etzioni found an SRL-based Open IE
  extractor (SRL-IE) "robust to noisy heterogeneous Web data and outperforms
  TEXTRUNNER on extraction quality", while shallow TextRunner was far faster;
  semantically labelled arguments "almost always correspond" to Open IE
  arguments.
- Source: "Semantic Role Labeling for Open Information Extraction", NAACL
  workshop 2010. https://www.cse.iitd.ac.in/~mausam/papers/naaclwork10a.pdf
- Engineering implication: depth of syntactic/semantic analysis buys extraction
  quality; there is no shallow shortcut that keeps fidelity. For JagMind this
  argues for investing the incremental round in clause typing + field typing
  (1.1-1.3) rather than in more downstream generation rules on top of a leaky
  extraction layer.
- Limitation: SRL-IE used a trained SRL system (ML — excluded). The finding is
  used here only as evidence about where quality comes from, not as a component
  JagMind can adopt.

---

## 2. Confidence calibration and selective prediction (abstention) for rule systems

### 2.1 The core diagnosis: a confidence signal that does not separate right from wrong is useless at any threshold
- Finding: Selective prediction pairs a predictor with a selection (reject)
  function; performance is measured by selective risk (error among answered)
  vs. coverage (fraction answered) — the risk-coverage curve (El-Yaniv &
  Wiener 2010 framing, as cited inside Fisch et al. and Geifman & El-Yaniv).
  If the confidence signal does not rank correct above incorrect, abstaining
  more does not reduce risk; the curve is flat.
- Sources: Geifman & El-Yaniv, "Selective Classification for Deep Neural
  Networks", NeurIPS 2017 (arXiv:1705.08500). https://arxiv.org/abs/1705.08500
  Fisch, Jaakkola & Barzilay, "Calibrated Selective Classification" (arXiv
  version retrieved). https://arxiv.org/html/2208.12084v2/
- Engineering implication: JagMind's stated problem — derived-salad confidence
  indistinguishable from mechanism confidence — is precisely a flat
  risk-coverage curve for the derived tier. No threshold tuning can fix it.
  The fix must be a better ranking signal, built from provenance features that
  salad cannot fake: fraction of content words with source-span provenance,
  clause-type match strength, presence of polarity/modality/attribution
  triggers handled vs. unhandled, entity-continuity score (Section 3), and
  whether every field is overt vs. implicit. Mechanism-tier outputs have these
  by construction; salad does not. Until the tiers separate on a held-out set,
  they must not share one numeric confidence scale — report tier + separate
  within-tier score, and let the gate treat derived as abstain-by-default for
  headline claims.
- Limitation: selective-classification theory assumes a labelled calibration/
  test distribution; JagMind's blind sets are tiny (n=24) and adversarially
  chosen, so curves will be coarse and guarantees (2.3) will not hold. Use the
  curve as a diagnostic, not as a certificate.

### 2.2 Calibration means stated confidence equals empirical frequency; measure with bins/ECE
- Finding: A calibrated system that says 80% is right ~80% of the time.
  Guo et al. measure miscalibration with reliability diagrams and Expected
  Calibration Error (ECE: bin predictions by confidence, weighted average
  |accuracy - confidence| per bin; they use 15 bins) and show accuracy does
  not imply calibration. Their fix, temperature scaling (one scalar fitted on
  held-out data), does not change predictions, only confidences.
- Source: Guo, Pleiss, Sun & Weinberger, "On Calibration of Modern Neural
  Networks", ICML 2017, PMLR 70. http://proceedings.mlr.press/v70/guo17a/guo17a.pdf
- Engineering implication: JagMind should publish, per tier, a small
  reliability table from its own held-out (non-blind, non-tuning) tasks:
  confidence bin -> n, empirical correctness. With small n, use few wide bins
  (e.g. 3-4) and show counts, not just ECE. A single monotone remapping of
  scores (the rule-system analogue of temperature scaling: e.g. piecewise
  mapping fitted on held-out data, then frozen) is admissible — it is a fixed
  lookup, not an ML component inside the mind — but it must be fitted on data
  that is neither the blind set nor the tuning set, or it is contamination.
  If no such held-out set exists yet, the honest output is tier labels without
  pseudo-probabilities.
- Limitation: ECE is binning-sensitive and meaningless at very small n; Guo et
  al.'s results are for neural classifiers. Only the measurement discipline
  transfers. Fitting any mapping on blind tasks would invalidate future blind
  rounds — explicitly do not do this.

### 2.3 Risk-controlled abstention: choose the threshold from an explicit risk/coverage contract
- Finding: Geifman & El-Yaniv construct a selective classifier where the user
  sets a desired risk level and the system rejects as needed to grant it with
  high probability, choosing the threshold on held-out labelled data (their
  ImageNet example: 2% top-5 error guaranteed with 99.9% probability at almost
  60% coverage). Fisch et al. add selective calibration: abstain not only on
  uncertain predictions but on "uncertain uncertainties" — cases where the
  confidence estimate itself is unreliable — so that accepted predictions have
  well-calibrated confidences.
- Sources: Geifman & El-Yaniv 2017 (above); Fisch et al. (above).
- Engineering implication: JagMind's 20/24 abstention is not by itself a
  failure or a success; it is an operating point. The coordinator/owner should
  state the contract explicitly (e.g. "headline mechanism claims: selective
  risk near zero, coverage whatever it is; cue-tier: higher coverage allowed,
  clearly labelled"), and thresholds follow from that contract instead of from
  round numbers. Fisch et al.'s twist maps directly onto salad: when the
  provenance features disagree (e.g. high lexical overlap but broken entity
  continuity), the uncertainty estimate itself is uncertain -> abstain or demote
  tier even if the raw score is high. Concretely: gate = (tier is mechanism)
  AND (provenance complete) AND (no unhandled trigger) AND (coherence check
  passes); anything else is cue/derived/abstain with the failing condition
  named in the output.
- Limitation: the statistical guarantee needs i.i.d. held-out data from the
  deployment distribution; blind tasks are neither large nor i.i.d. JagMind can
  adopt the contract-and-threshold discipline but must not claim a guaranteed
  risk level. Coverage will stay low until extraction fidelity (Section 1)
  rises; lowering the threshold to raise coverage before the signal separates
  (2.1) only converts abstentions into wrong answers.

### 2.4 Cost-based threshold (Chow's rule) — secondary, use with care
- Finding (as reported in secondary sources retrieved): Chow's optimal reject
  rule answers only when P(correct) exceeds a threshold set by the relative
  cost of error vs. abstention.
- Source status: UNVERIFIED primary — I retrieved only secondary summaries
  (blog/wiki pages), not Chow 1957/1970 itself. Listed here because the
  principle is also implicit in Geifman & El-Yaniv's risk contract, which I did
  verify. Do not cite Chow directly from these notes.
- Engineering implication: if the owner can state relative costs (a wrong
  mechanism headline vs. an abstention), the threshold is determined, not
  guessed. If costs cannot be stated, use the risk-contract form (2.3).
- Limitation: requires calibrated P(correct) — which JagMind does not yet have
  (2.2). Applying the formula to uncalibrated scores gives false precision.

---

## 3. Coherence checking for generated clause chains

### 3.1 Entity grid: track entity role transitions across clauses (S/O/X/absent)
- Finding: Barzilay & Lapata represent a text as an entity grid: rows are
  sentences/clauses, columns are discourse entities, cells record grammatical
  role (Subject, Object, other/X, absent). The distribution of entity
  transition sequences distinguishes coherent from incoherent orderings and
  correlates with human coherence judgements; the representation is computable
  automatically from raw text and inspired by Centering Theory. (ACL 2005
  conference version; journal version Computational Linguistics 2008 — both
  appeared in search results; the abstract page retrieved is the authors'
  project page.)
- Source: Barzilay & Lapata, "Modeling Local Coherence: An Entity-Based
  Approach". https://groups.csail.mit.edu/rbg/code/entity_grid.html
  (abstract + code page retrieved via search).
- Engineering implication: this is a fully rule-computable coherence check for
  JagMind's generated clause chains, no ML needed if JagMind uses hand-set
  transition penalties instead of a learned ranking function. Concrete gate:
  build the grid over the generated chain using JagMind's own typed fields
  (subject field = S, object field = O, other mention = X). Flag salad
  signatures: entities that appear once and vanish without role (dangling
  mentions), subject switching every clause with no shared entity between
  adjacent clauses, and entities introduced in object position that never
  become subject/topic when the chain claims to be about them. Adjacent clauses
  sharing zero entities and zero typed relation (3.2) should fail the gate.
  A cheap weighted variant (shared subject > shared object > shared other)
  is described in the Guinaudeau & Strube line of work as summarised in a
  retrieved secondary source — treat exact weights as UNVERIFIED; JagMind
  should set and justify its own.
- Limitation: entity grids measure local coherence (adjacent clauses), not
  truth, not mechanism validity, and not global structure. A fluent salad can
  be locally coherent. Coherence is therefore a necessary gate for headline
  output, never a sufficient one — and it must not be used to raise confidence
  in the mechanism claim itself, only to veto incoherent chains. Coreference
  errors (pronouns, synonyms) will cause false flags; restrict the grid to
  exact/typed entity IDs from JagMind's own extraction to keep it deterministic.

### 3.2 Every adjacent clause pair needs a named discourse relation, or it is a list, not a chain
- Finding: Rhetorical Structure Theory (Mann & Thompson, 1988) explains
  coherence via a hierarchical structure of rhetorical relations (elaboration,
  background, cause, evidence, contrast, concession, etc.) between adjacent
  spans, most of them nucleus-satellite: the nucleus carries the central point,
  the satellite supports it and is often incomprehensible alone; deleting
  satellites leaves a still-understandable core.
- Source status: SECONDARY ONLY — I retrieved encyclopaedia/summary pages, not
  the 1988 primary text. https://en.wikipedia.org/wiki/Rhetorical_structure_theory
  Use as a pointer to the theory; verify against the primary source before
  citing RST formally in JagMind documentation.
- Engineering implication: require each generated clause after the first to
  declare (a) its relation to the previous clause from a small closed inventory
  (cause, evidence, elaboration, contrast, condition, sequence, concession),
  (b) which clause is nucleus, and (c) the typed fields that license the
  relation (e.g. cause requires a mechanism step or an explicit causal marker
  in source; evidence requires a cited observation). If no relation can be
  licensed, the chain is a list — demote to cue tier or abstain. The
  satellite-deletion test is a cheap self-check: delete satellites; if the
  remaining nuclei do not form a standalone claim, the headline was being
  carried by decoration. This directly targets derived salad, which typically
  concatenates clauses with connective words ("therefore", "thus") that no
  typed field licenses — connective present but relation unlicensed = flag.
- Limitation: RST relations are functional/intentional, not purely syntactic;
  the same connective can signal different relations, and relations can hold
  with no connective. A rule gate will be conservative (false demotions).
  That bias is correct for JagMind's current risk profile. Also: analogy
  relations must be labelled analogy and can never license a cause/evidence
  relation (blueprint: analogy is not proof); simulated clauses must be
  labelled simulated and cannot serve as evidence satellites for a real claim.

### 3.3 Coherence models do not validate content; keep the checks independent
- Finding: Later work (e.g. neural entity-grid models, ACL 2017) improves
  coherence discrimination but remains a model of text organisation, evaluated
  on ordering/insertion/rating tasks — not on factual or mechanistic
  correctness.
- Source: "A Neural Local Coherence Model", ACL 2017, pp. 1320-1330.
  https://aclanthology.org/P17-1121.pdf
- Engineering implication: keep three independent gates and report them
  separately — extraction fidelity (Section 1), confidence/tier (Section 2),
  coherence (Section 3). Do not let a coherence pass compensate for a fidelity
  or provenance fail in a single blended score; blended scores are how salad
  becomes indistinguishable from mechanism. The neural model itself is
  EXCLUDED for JagMind (ML inside), cited only for the task definition.
- Limitation: independent gates lower coverage further. That is the honest
  trade at current fidelity; coverage should be recovered by fixing extraction,
  not by blending gates.

---

## Prioritised incremental fixes implied by the literature (for coordinator)

1. Typed clause record + two-stage projection (1.1); score identification vs.
   classification separately (1.4). Expected effect: fidelity failures become
   attributable; 14/26 becomes diagnosable instead of a single opaque number.
2. Polarity/modality/attribution/quantity as typed fields with unknown state
   (1.3); implicit arguments as implicit_unknown, never invented (1.6).
   Expected effect: fewer mechanism-level errors where believed/possible/
   negated content is treated as fact.
3. Provenance/contiguity gate + light-verb lexicon + over-specificity cap
   (1.2). Expected effect: salad becomes detectable by construction.
4. Split confidence by tier; no shared numeric scale until separation is shown
   on held-out data; publish per-tier reliability counts; explicit
   risk/coverage contract per tier; abstain on "uncertain uncertainty"
   (feature disagreement) (2.1-2.3). Expected effect: abstention 20/24 becomes
   an interpretable operating point; wrong-headline risk drops before coverage
   rises.
5. Entity-grid + licensed-relation coherence gate, reported separately, veto
   only (3.1-3.3). Expected effect: incoherent chains demoted; coherence never
   inflates mechanism confidence.

Honest ceiling note: none of this literature shows a hand-rule system reaching
high open-domain extraction fidelity; ClausIE/MinIE/ReVerb all plateau with
residual argument-boundary and scope errors, and SRL quality in the literature
comes from trained models JagMind excludes. These fixes should raise fidelity
and, more importantly, make confidence honest — they will not by themselves
close the generation/transfer gap. That remains an owner-level constraint
decision, not a research finding.

## UNVERIFIED / EXCLUDED (do not cite as verified)
- Chow (1957/1970) reject rule: only secondary summaries retrieved; primary not
  opened. Principle used via Geifman & El-Yaniv instead.
- Mann & Thompson (1988) RST primary text: only secondary summaries retrieved.
- ReVerb residual-error percentages from slide summaries (e.g. 65%/52%):
  secondary slides, not verified against the paper's error-analysis section.
- Gerber & Chai 65% implicit-argument coverage figure: secondary citation
  inside a retrieved paper; not independently verified.
- Guinaudeau & Strube (2013) entity-grid weighting scheme: known only via a
  retrieved secondary summary; exact weights unverified.
- Blog/wiki explainers of selective prediction, calibration and coherence
  retrieved during search: used for orientation only, EXCLUDED as sources.
- Neural/ML methods (trained SRL, neural coherence model, temperature scaling
  as a learned component, learned reranking): EXCLUDED as JagMind components
  under the no-ML-inside constraint; cited only for error classes, task
  definitions, or measurement discipline, as noted per item.
- Barzilay & Lapata venue details: search results show both ACL 2005 and
  Computational Linguistics 2008 versions; I verified the abstract/project
  page, not the journal PDF. Cite as 2005/2008 with that caveat until the
  primary PDF is opened.

## Verified sources used
1. Fader, Soderland & Etzioni (2011), EMNLP. https://aclweb.org/anthology/D11-1142.pdf
2. Del Corro & Gemulla (2013), WWW (ClausIE). https://dl.acm.org/doi/10.1145/2488388.2488420
3. Gashteovski, Gemulla & Del Corro (2017), EMNLP (MinIE). https://aclanthology.org/D17-1278.pdf
4. Pradhan et al. (2005), ACL. https://aclanthology.org/P05-1072.pdf
5. Multi-Predicate Semantic Role Labeling (2014), EMNLP. https://aclanthology.org/D14-1041.pdf
6. Christensen, Mausam, Soderland & Etzioni (2010), NAACL workshop (SRL-IE). https://www.cse.iitd.ac.in/~mausam/papers/naaclwork10a.pdf
7. Sources of Evidence for Implicit Argument Resolution (2013). https://aclanthology.org/W13-0114.pdf
8. Roth & Frank (2015), Computational Linguistics (pre-edited PDF). https://www.cl.uni-heidelberg.de/~frank/papers/article_pre-edited.pdf
9. Geifman & El-Yaniv (2017), NeurIPS / arXiv:1705.08500. https://arxiv.org/abs/1705.08500
10. Fisch, Jaakkola & Barzilay, Calibrated Selective Classification (arXiv version). https://arxiv.org/html/2208.12084v2/
11. Guo, Pleiss, Sun & Weinberger (2017), ICML. http://proceedings.mlr.press/v70/guo17a/guo17a.pdf
12. Barzilay & Lapata, Modeling Local Coherence (abstract/project page). https://groups.csail.mit.edu/rbg/code/entity_grid.html
13. A Neural Local Coherence Model (2017), ACL. https://aclanthology.org/P17-1121.pdf
14. Open IE survey (orientation for ClausIE/MinIE lineage). https://ar5iv.labs.arxiv.org/abs/1806.05599
