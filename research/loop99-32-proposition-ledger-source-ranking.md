# Loop 99 Round 32 — Proposition Ledger and Source Ranking

Date: 2026-12-28. Core-generation round, implementing steps 1-2 of the
epistemic-aggregate decomposition brief (proposition ledger, source
ranking, computed completeness/confidence guard). Aggregate
decomposition (brief steps 4-5) is not in this round.

## Defect

Epistemic inversion was a family, not one wording. The deception fix
from round 29 fired only with an explicit deception verb plus one
evidence phrasing. Without the verb, the generic path promoted the
last told clause to fact, made hearers of the asserted claim
"knowers" of it, and returned complete=true at confidence 0.74 —
highest confidence exactly when the parse was thinnest. Verified
locally before the fix: evidence-plus-opposite-telling inverted;
omission and rumour shapes returned nothing; an assertion-only
"who knows the truth?" answered done at 0.74; two conflicting
notices picked the first as fact.

## Research

- **Source monitoring (Johnson, Hashtroudi & Lindsay 1993,
  Psychological Bulletin 114(1):3-28).** People attribute where a
  mental content came from — perceived, told, imagined, inferred —
  by evaluating source characteristics; content memory and source
  attribution are separable and the attribution is fallible (the
  misinformation effect is a source-monitoring failure). Verified
  this round by web search; original DOI
  https://psycnet.apa.org/doi/10.1037/0033-2909.114.1.3 and the
  Mitchell & Johnson 2009 review
  http://memlab.yale.edu/sites/default/files/files/2009_Mitchell_Johnson_PsychBull.pdf
  Design rule: every proposition carries its channel and source
  agent as first-class fields; content is never promoted across
  channels by repetition.
- **Testimony (epistemology of testimony, Stanford Encyclopedia).**
  Asserting p gives the hearer a belief; knowledge transmits only
  when the speaker actually knows p, and a testimonial chain must
  bottom out in someone who knows directly, e.g. by perception.
  Speakers can lie, err, or pass on rumour.
  https://seop.lovelace.illc.uva.nl/entries/testimony-episprob/index.html
  Design rule: told creates belief by default; it creates knowledge
  only when the teller held the same proposition before asserting.
- **False belief and the curse of knowledge (Birch & Bloom 2007,
  Psychological Science 18(5)).** Privileged knowledge contaminates
  reasoning about another agent's representation; quarantine must be
  structural. https://psycnet.apa.org/record/2007-09389-004
  Design rule: completeness is computed from classification
  coverage — an unclassified named agent means incomplete, whatever
  else parsed.
- **Dynamic epistemic logic.** Truthful public announcement creates
  common ground; private announcement updates only the recipient;
  a false assertion is not an announcement of the fact — it updates
  hearers' beliefs to the claim while the world proposition is
  unchanged. https://plato.stanford.edu/entries/dynamic-epistemic/
  Logical omniscience and perfect recall are rejected, as before.
- **Belief revision (AGM).** New information conflicting with held
  beliefs requires revision with minimal change; revision (old info
  less reliable) differs from update (world changed).
  https://en.wikipedia.org/wiki/Belief_revision
  Design rule: later evidence revises a false belief to knowledge
  with the superseded claim retained as history, and the earlier
  teller is not retroactively a deceiver.

## Mechanism (task_engine.py, inside _epistemic_access)

- Proposition ledger: every content clause is parsed in text order
  with pos, source_kind (narrator_correction / narrator_fact /
  evidence_artifact / perception / knows_that / assertion /
  rumour / omission), source agent and audience. Channels are
  generalised: evidence artifacts (notice/board/letter/report/…)
  with saying/stating/showing/said, overheard-say, pretended-to,
  did-not-tell omission, rumour-said, narrator "actually"
  correction, kinship and possessive recipients ("told her
  father", "told her coach"), pronoun/continuation tellers resolved
  to the last named subject.
- Conflict detection between propositions: shared subject tokens
  plus an incompatible value on one dimension — generic dimension
  pairs (open/closed, shut/open, full/empty, cancelled/running,
  postponed/tomorrow, dry/has-water, flooded/open, early/late, …),
  numeric / number-word / weekday / time-of-day value mismatch, or
  hazard-vs-reassurance. No shared subject and no dimension pair
  means no conflict is invented.
- Source ranking within a topic: narrator correction/fact (5) >
  evidence artifact and perception (4) > knows-that (3) >
  assertion (2) > rumour (1). The highest-ranked proposition is
  the fact candidate; lower-ranked conflicting ones are claims.
  Two same-rank conflicting evidence propositions abstain naming
  both. An assertion-only truth question abstains naming the
  missing observation — a repeated claim is not independent
  confirmation.
- Temporal classification per agent: perception/evidence/knows-that
  holders know; assertion hearers hold false belief when the claim
  conflicts with the fact, knowledge only via a grounded testimony
  chain; deceiver flag only when the teller held the fact before
  asserting or a deception verb attaches, otherwise mistaken
  believer; omission flags withheld and never makes the other party
  a knower; rumour holders are false believers under a narrator
  correction even with no liar; later direct evidence revises.
- Computed completeness/confidence: complete only when every
  relevant named agent is classified; confidence 0.74 for
  evidence/narrator facts, 0.68 knows-that only, capped 0.62 with
  any unstated agent, 0.35 abstentions. The generic path also caps
  confidence on unstated agents and on an agent token inside the
  fact string, and no longer asserts complete=true unconditionally
  for question tasks. A partial ledger answer with text and
  confidence above 0.5 is returned as done with its incompleteness
  stated, instead of being discarded as a wholesale abstention.
- API additive only: inner_state.epistemic_access gains
  propositions[], fact_source and agent_flags (via / deceiver /
  withheld / revised_from). Existing fields keep names and types.
- Anti-template: wording is composed from which classification sets
  are non-empty and which rules fired — deceiver, omission, rumour
  correction and revision necessarily read differently. Tests assert
  structure (sets, flags, fact source, completeness), not sentences.

## Verification

- tests/test_epistemic_access.py: 8 new structure tests (no-lie-verb
  contradiction, omission, rumour correction, later-evidence
  revision, overheard+pretended, assertion-only abstention,
  same-rank conflict abstention, kinship recipients) plus all prior
  tests pass. tests/test_theory_of_mind.py passes.
- Full test_mind and bench200 numbers are reported in the round
  report; live verification uses fresh probe wordings.

## Remaining

Aggregate multi-part decomposition (sub-demand ledger, shared
resources, 100%-coverage rule, Tier-0 route) is the next slice of
the same brief. Grade stays strict ~60-63 until live fresh probes,
bench and a blind eval move it; no movement is claimed here.
