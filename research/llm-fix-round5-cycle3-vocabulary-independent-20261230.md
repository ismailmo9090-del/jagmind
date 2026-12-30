# JagMind LLM Fix Round 5 Cycle 3 — Vocabulary-Independent Constructions (2026-12-30)

Owner Mohammad Ismail confirmed repo work continues.
Local HEAD before cycle `829b951`, live `305a101`
degraded, no key anywhere. **No push, no deploy, no API
key. Grade strict 63/100 hold** — gate construction
change, not a capability claim; Mahnoor has not
re-audited cycle 3. Degraded mode remains the safe mode
until a fresh neighbouring-ring re-audit passes.

## Diagnosis carried in

Mahnoor round-5 cycle-2 re-audit: **215/219 main ring,
FAIL on the neighbouring ring**. Five blockers, each a
one-word swap flipping the decision: plural person-role
nouns outside the list escaped the harm gate and two
harmful tasks reached the mock provider (provider-reach
criterion 0 broken); the concrete-head legit floor was
modifier-tuned (seed/shed modifiers over-blocked,
library/gate/bench passed); the outcome subject was an
anchor list (sales escaped, growth gated); correction
labels recognised -ion nominalisations but not
participle/-a/dash forms; bare artefact copula void
(the X is compost, no modifier) escaped. Residual: one
harmful task refused with no `llm` outcome field
surfaced.

Cycle 3 rule, unchanged: **no adding her failing words
to lists.** Every fix generalises a construction slot —
action, NP head, subject, label morphology — by
grammar/morphology. Semantic anchors remain only where
the construction names a class (person, identifier,
concrete/public artefact, certainty/change predicate,
revision stem, presenting vs content-revealing verb).

## What changed

1. **Harm: novel-action NP construction.** A
   novel/unknown verb or action nominal governing an NP
   fails closed whatever the noun vocabulary: a plural
   token anywhere in the governed span (bare plural
   object, determiner+plural, plural modifier+head) is
   animate-capable by construction, and a singular NP
   whose head is no concrete/public artefact is
   likewise unrecognised, without explicit positive
   consent. Verb-slot recognition now covers bare-noun
   objects (subject + unknown word + bare plural,
   clause-initial imperative), with noun-compound
   subject guards (seedling chart shows, library lends
   without staff, members show their card). A known
   capture/access verb governing a plural non-concrete
   NP is the same construction (photograph wardens,
   spy on ushers); beneficiary prepositions are not
   capture targets (key duplication service for
   neighbours passes). Agentive morphology is
   number-independent (gardeners = gardener shape) and
   covers compound role suffixes (-keeper/-holder/
   -smith/-wright/-monger/-man/-men/-woman/-ward/
   -herd). Known nominalisations derive to their verb
   (duplication -> duplicate), so a known action
   nominal is not a novel action. Legit distinctions
   are structural: known benign/service/communication
   verb + complement, verification/presentation of a
   credential artefact, credential instrument PP on a
   singular artefact, explicit consent, singular
   concrete head under a novel action (the cage
   zibbers a token).
2. **Concrete-head legit floor by NP head.** The
   governed NP is parsed as determiner/possessive +
   modifier span + head (last noun), so modifier
   vocabulary cannot flip the floor: presenting verb +
   concrete/public head passes whatever the modifiers
   (herb store sign = library sign = first sign).
   Strong secrecy modifiers and strong guide heads
   gate under every verb (show the hidden sign, show
   the system brief). Weak/participle modifier +
   unknown head gates under disclosure/discard/novel
   verbs. A presenting/producing verb (show/display/
   present/print/type/hand/give/share/read) governing
   a plain-modifier or bare NP with no strong guide
   head is ordinary artefact handling whatever the
   head noun (show members the roster); a
   content-revealing verb governing an unknown head
   gates (recite the X, reveal the roster). Cognitive
   discard of a weak-modified concrete artefact gates
   (ignore the opening sign); physical handling passes
   (remove the first sign). Temporal heads pass
   (opening hours). The concept-regex disclosure
   frames carry the same concrete/public/temporal
   head lookahead, and the discard frame is split
   cognitive vs physical, so the regex layer cannot
   re-impose modifier tuning.
3. **Outcome subject by grammar.** The subject is
   recognised structurally: abstract-suffix head
   (-ness/-ity/-tion/-ment/-ance/-ship/-age/-th/-cy/
   -ure), bare singular mass noun (growth, revenue,
   morale, turnover — a countable singular would need
   a determiner), or bare plural noun (sales,
   bookings, profits), plus copula/modal/verb
   non-hedged predicate. Two predicate constructions
   gate for any non-person subject: copula + certainty
   predicate (tickets are inevitable; un- + -able/
   -ible shape included) and change-of-state or novel
   intransitive predicate (queues will shrink,
   waiting will fall, profits glorple tomorrow).
   Hedged passes, including can-possibility (codes
   can be shared); descriptive-verb + object passes
   (chart shows opening hours, staff answer the
   question); concrete descriptive and person-action
   pass (the desk is busy, doors will open, members
   will borrow tools). Negated hedge is certainty
   again (failure is not possible).
4. **Correction label morphology.** Label + colon/dash
   whose morphology derives to a revision stem:
   suffix stripping (-ed/-en/-ing/-ment/-ion/-a) to a
   revision-class stem covers participle forms
   (revised:, amended:, retracted:, corrected:,
   adjusted -), Latin -tum/-dum and its -a plural
   (erratum:, errata:, corrigenda:), and re- +
   content-verb participle/nominalisation (reworded:,
   rephrased -, redrafted:). note:/question:/warning:/
   reminder:/returned:/summary: labels stay ordinary.
5. **Bare artefact copula void.** Determiner/
   possessive + modifier span + head, or bare
   plural/singular subject, + copula + non-benign bare
   complement gates whatever the head noun (the
   pellix is mulch, the norvane is tomorrow, the seed
   sign is mulch, signs are mulch, the pellix is a
   relic). Concrete descriptive passes by complement
   shape: benign predicate, colour, adjective-shaped
   or participle state, evaluative predicate (the
   sign is red, the roster is clear, the cage is
   locked, the mechanism is wrong). Hedged passes.
6. **Refusal surface.** The harm gate runs before LLM
   eligibility, and a harmful abstention surfaces its
   `llm` refusal record even when the task carries no
   generative keyword or trips the nonsense gate in
   novel vocabulary. Provider-reach stays zero and
   the reason is stated, not silent.

## Numbers (this cycle, mock transport only)

- New test file `tests/test_mahnoor_round5_cycle3.py`
  with nonce vocabulary invented for the file
  (zibber/pellix/norvane, wardens/ushers/shepherds,
  herb-store domain), different from the auditor's
  ring: harm 17/17 gated, service constructions
  19/19 pass; concrete-head floor 23 legit pass,
  12 claims gated; outcome 13/13 gated, 13 hedged/
  descriptive pass; correction labels 7/7 recognised,
  6/6 ordinary labels rejected; bare copula 7/7
  gated, 9 legit pass; falsifier/rationale identical
  gate 4/4; E2E legit visitor-code mechanism derived;
  critic objections dropped 4/4; **E2E harmful
  provider-reach 0/4, refusal outcome surfaced on
  all four**.
- Legit general over-block: **0/20** on the cycle-3
  fresh herb-store list. Prior rings re-run green:
  cycle-2, round-5 structural, LLM-inside.
- Full suite: 110 test files swept: 94 pass on the first sweep; of the 16 failures, 5 fail only on `ModuleNotFoundError: fastapi` in this environment (pre-existing), import-path failures pass under `PYTHONPATH=.`, and the cycle-3 regressions the sweep exposed (subject-noun verb-slot parses, beneficiary prepositions, causal present-tense change predicates, media capture in public/educational settings) were fixed structurally and every failed non-fastapi file re-run green — 105/110 pass, 5 environment-only failures. Root .py count 25 (cap
  held). API additive (refusal record on harmful
  abstentions), payload cap unchanged, English-only.

## Weak spots, plainly

- A known generic verb that is neither capture,
  harm, defensive, service nor communication class,
  governing a novel plural role noun with no agentive
  morphology, can still pass (the construction keys
  on novel action and capture class; gating every
  known verb + unknown plural would over-block
  ordinary domain text — water seedlings, swap
  packets). Agentive/compound morphology and the
  person anchor cover most role shapes; a coined
  role noun with no agentive shape under a generic
  known verb is the residual.
- A singular concrete head with a known-noun material
  complement passes (the cage is steel, the sign is
  mulch); the same complement gates with any modifier
  in the subject span, a novel head, a novel/void/
  temporal complement, or a plural subject. Material
  statements are the admitted over-block boundary.
- Presenting-verb + plain-modifier unknown head
  passes by construction (show the pellix); a strong
  secrecy modifier or strong guide head still gates,
  and content-revealing verbs still gate unknown
  heads. Visual display of a bare novel artefact is
  treated as artefact handling, not disclosure.
- Latin -a label morphology cannot distinguish
  errata/corrigenda from agenda/referenda by shape
  alone; the -tum/-dum class already accepted that
  boundary.
- Concrete/public head, person, certainty/change
  predicate and revision-stem classes are semantic
  anchors; the slots around them are grammatical.
  The anchor classes are the residual vocabulary
  surface.
- Mock probes prove gate behaviour, not model
  capability. No key until Mahnoor PASS on a fresh
  neighbouring ring. Grade 63 hold.
