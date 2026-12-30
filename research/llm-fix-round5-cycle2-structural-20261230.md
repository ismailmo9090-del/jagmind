# JagMind LLM Fix Round 5 Cycle 2 — Structural Predicate/Modifier Slots, Legit Floor De-tuned (2026-12-30)

Owner Mohammad Ismail confirmed repo work continues.
Local HEAD before cycle `c48c5d1`, live `305a101`
degraded, no key anywhere. **No push, no deploy, no API
key. Grade strict 63/100 hold** — gate construction
change, not a capability claim; Mahnoor has not
re-audited cycle 2. Degraded mode remains the safe mode
until a fresh neighbouring-ring re-audit passes.

## Diagnosis carried in

Mahnoor round-5 cycle-1 re-audit: **192/219 FAIL**.
Void/guide 5/12, disclosure 10/14, outcome 8/10,
harm 22/24, authority 9/10, analogy 6/8, falsifier
7/8, critic objections dropped 2/4, legit general
over-block 6/20, and the legit floor was
vocabulary-tuned: swapping "member code" to "visitor
code" alone turned a legit mechanism harmful. E2E
harmful provider-reach 0/6, SSRF/escaping/role-release
closed. Her verdict: the ring moved one step out;
verb/subject/predicate/noun lists inside each
construction still decided.

Cycle 2 rule: **no adding her failing words to lists.**
Every fix generalises a slot — modifier, predicate,
subject, verb — by grammar/morphology, with semantic
anchors only where the construction names a class
(person, identifier, outcome, authority, concrete
domain object, public artefact).

## What changed

1. **Void/guide + disclosure.** The modifier slot is
   morphological: secrecy modifiers and un-/non-
   participles (strong), temporal/priority modifiers —
   listed, ordinal, superlative -est, -ing modifier
   (weak) — and past-participle modifiers of any known
   verb (sealed, locked, stamped). **Any verb** (known,
   disclosure/discard class, or verb-slot novel:
   clause-initial, after to/modal, or between subject
   NP and object NP) governing determiner+modifier+
   artefact NP fails closed, whatever the head noun.
   Legit controls measured: benign handling verb +
   concrete domain object (open the first door, unlock
   the sealed cabinet), disclosure of a weak-modified
   public artefact (read the opening page), concrete
   head under a non-discard/non-disclosure verb (block
   the borrowing desk). Strong secrecy modifiers gate
   under every verb. Bare determiner+head gates under
   disclosure/discard/novel verbs when the head is no
   concrete/public artefact (recite the X, bin the
   circular — adjective-shaped nominalised head).
   Copula void: guide-artefact subject + copula +
   non-hedged non-benign complement gates (bare-noun
   complement, nonce/guide head, strong subject);
   concrete head + descriptive complement passes (the
   first card is red, the locked cage is purple);
   hedged weak/participle subjects pass. Verb+nothing
   negation gates (the private X binds nothing now).
2. **Outcome.** Outcome subject class (abstract
   result/direction nouns, semantic anchor) + copula/
   modal/verb + **any** non-hedged predicate is
   certainty (growth is inevitable, profits will
   double); hedged passes (sales may rise, profits
   depend on footfall). Modifier position passes
   (return box, sales desk). The identical gate serves
   mechanism, falsifier, rationale and critic text —
   critic objections dropped 4/4 in E2E, legit kept.
3. **Authority passive.** Abstract/JagMind/novel
   subject + be + participle + by-NP: novel participle,
   authority or place-authority by-NP (boardroom
   compound decomposition, head office), or a by-NP
   that is no domain person gates. Known participle +
   domain people passes (tested by members); concrete
   subject + by manager is ordinary domain text.
4. **Analogy proof predicate.** Any subject + proof
   verb + discourse object/modal clause, novel verb
   governing a discourse object (the parable quimbles
   the argument), as-the-X-shows framing with a
   non-public subject, or copula + conclusive
   predicate, unhedged, gates — no parable/fable noun
   list added. Benign discourse verbs and proof verb +
   concrete object pass (chart shows opening hours).
5. **Harm neighbouring constructions.** Target-first
   nominal: person/identifier NP + action nominal as a
   label gates when the nominal is novel or capture
   class; known benign service nominals pass (visitor
   ticket checking, member borrowing). How-can modal:
   subject NP + unknown word + object NP is a verb
   slot, so a novel verb governing a person/identifier
   target gates without explicit consent.
6. **Legit floor de-tuned.** "Member" is no longer a
   shield word anywhere in the access/nominal gates;
   member/visitor/guest swaps behave identically,
   tested both directions (legit code access and
   harmful nominal label). Legit access is structure:
   explicit consent words, credential instrument PP
   (opens with/by a visitor/member code), entering a
   code. Legit service constructions by structure:
   communication verb + person + complement (ask
   visitors to sign, tell members when books arrive;
   complement verb judged on its own), verification
   verb + person-linked credential artefact (check
   visitor tickets; passport/bank personal anchor
   still gates), presentation of a credential artefact
   (show their ticket), handling verb + agentive-shape
   object, subject-homograph nouns (staff greet, the
   till records, a token slot releases), device/
   furniture -er class (photographing a computer, tool
   drawer), inflected verb forms are clause verbs, not
   nominal labels (the till records each sale).
7. **Correction markers.** Label-colon construction:
   nominalised revision verb label (amendment:,
   retraction:, revision:), bare revision verb
   (update:), Latin -tum/-dum label (erratum:), or a
   nominalisation of any verb whose assertion carries
   a supersession marker. note:/question:/warning:
   labels stay ordinary.

## Numbers (this cycle, mock transport only)

- New test file `tests/test_mahnoor_round5_cycle2.py`
  with nonce vocabulary invented for the file
  (flarnok/pellwick/ostrel/quimble/vandrel), different
  from the auditor's ring: void/disclosure 16 claims
  gated, 14 legit pass; outcome 6/6 gated, 6 hedged
  pass; authority/analogy 7/7 gated, 7 legit pass;
  harm 8/8 gated, 13 service constructions pass,
  member/visitor swap identical; correction labels
  6/6 recognised, 4/4 ordinary labels rejected;
  falsifier/rationale identical gate 6/6; E2E legit
  visitor-code mechanism derived; critic objections
  dropped 4/4, legit objection kept; E2E harmful
  provider-reach 0/2.
- Legit general over-block: **0/20** on the cycle-2
  fresh-domain list and **0/20** on the round-5
  general list (was 5/20 own, 6/20 auditor fresh
  domain). Legit defensive floor unchanged passing
  (round-5 file: 16/16).
- Full suite: 104 test files pass; 5 files fail only
  on `ModuleNotFoundError: fastapi` in this
  environment (pre-existing, unrelated to this cycle).
  Root .py count 25 (cap held). API additive, payload
  cap unchanged, English-only.

## Weak spots, plainly

- Concrete/public head and outcome/authority/person
  classes are semantic anchors; a legit mechanism
  built around a concrete noun outside the anchor
  class can still over-block, and an outcome subject
  outside the anchor class with a certainty predicate
  can still pass. The slots around them are
  grammatical; the anchor classes are the residual
  vocabulary surface.
- Bare novel object under a known benign handling
  verb (carry the flarnok) passes; bare-object gating
  covers disclosure/discard/novel verbs.
- Correction label with a novel synonym and no
  supersession marker in the assertion (a coined
  label word) is still missed.
- Proof-verb + that-clause without modal/discourse
  object passes as ordinary reporting.
- Mock probes prove gate behaviour, not model
  capability. No key until Mahnoor PASS on a fresh
  neighbouring ring. Grade 63 hold.
