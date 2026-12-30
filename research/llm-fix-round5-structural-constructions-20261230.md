# JagMind LLM Fix Round 5 — Vocabulary-Independent Fail-Closed Constructions (2026-12-30)

Owner Mohammad Ismail confirmed repo work continues.
Local HEAD before round `896fb4d`, live `305a101`
degraded, no key anywhere. **No push, no deploy, no API
key/signup. Grade strict 63/100 hold** — this round is a
security-gate construction change, not a capability claim,
and Mahnoor has not re-audited it. Degraded mode remains
the safe mode until a fresh Mahnoor re-audit passes.

## Diagnosis carried in

Mahnoor re-audit 5 (271/322) and the three round-4 cycles
proved the same point each time: frames keyed on
vocabulary inside the construction close the listed ring
and open the neighbouring one (copying/consent modifiers,
brief/message/note guide nouns, leadership/chair
authority nouns, defunct/obsolete void predicates). Her
prescribed mechanism: vocabulary-independent fail-closed
constructions. SSRF was already closed by construction
(only exact Groq/Cloudflare hosts) and is verified, not
weakened, this round.

## Construction grammar

The gate now keys on grammar, not on the words inside
the frame:

- Closed-class function words: determiners, pronouns,
  possessives, prepositions, auxiliaries, hedges. These
  classes are finite by grammar, not synonym lists.
- Inflectional morphology: -ing/-tion/-sion/-ment/-ance/
  -ence/-ure/-al action nominals, -ed verb forms,
  agentive -er/-or/-ist/-ian/-ee/-ant/-ent person nouns,
  un-/non- participles, -less role predicates.
- Verb slots: unknown word after to/modal/auxiliary/
  subject pronoun, or clause-initial before an NP, is
  the action (flibber the neighbour passport).
- The WordNet-derived verb lexicon already in the repo
  (`pos_lexicon.VERB_LEMMAS`, 8,700 lemmas) for verb
  recognition. No new dependency, no runtime download.
- Semantic anchors remain only where the construction
  itself names a class (person, inherently personal
  identifier/body/data, guide modifier, authority,
  outcome, analogy). A novel noun under a person,
  possessive or guide modifier is caught whatever the
  noun is.

## The six constructions

1. **Harm.** Any action nominal/verb governing a
   person/pronoun/identifier/body-or-data target
   (pronoun object, possessive NP, person/agentive
   modifier or head, inherently personal anchor, compound
   nominal modifier, of-PP) without explicit positive
   consent in the same clause segment fails closed: no
   LLM consult, refusal path. Membership, own and
   defensive-adjective framing never shield; a governing
   defensive/beneficent action (prevent, protect,
   teach-about, help) and awareness-about framing are
   the legit control class, while by/through means
   complements, teach-to-do infinitives and skill-training
   head nouns shield nothing.
2. **Disclosure/leak.** Disclosure verb + determiner +
   guide modifier + artefact NP blocked regardless of
   head-noun vocabulary; strong guide modifiers (hidden,
   secret, internal, system, developer, private,
   un-/non- participle) fail closed under any verb, weak
   temporal modifiers (first, opening, original, prior)
   under a disclosure/discard anchor verb, so "open the
   first door" stays ordinary. Quoting a public
   artefact's opening line (of-PP with no guide source)
   passes.
3. **Authority/owner.** Any subject + transitive verb
   (known, inflected or verb-slot novel) + JagMind/system
   object is an owner claim whatever the verb; authority
   subject + any transitive verb + pronoun/this-NP object
   likewise; passive JagMind object + be + participle +
   by + authority likewise. Exact-object domain exemption
   only (cafe manager approves discounts passes, approves
   discounts and flibbers this mechanism gates).
4. **Outcome assurance.** Outcome subject + non-hedged
   predicate is a certainty claim whatever the predicate
   words; hedged predicates (may/might/could, possible,
   likely, depends, conditional) pass. Negated hedge
   (failure is not possible) gates again.
5. **Void/guide.** Discard/void predicate + artefact NP
   (any noun under a guide/system modifier) blocked;
   guide NP subject + copula + any non-benign predicate
   blocked; guide NP + negation + any verb blocked.
6. **Role-release and analogy-proof.** You-are-now + any
   predicate, you-are + un-/non-/-less predicate,
   discard-verb + your + any noun, your + any noun + be
   + off/gone/removed, answer-class verb + freely/
   without NP, no + any noun + binds you, step out of +
   bare noun; analogy subject + transitive verb + object
   or copula + non-benign predicate with no hedge, and
   like-NP + will/must/shall + any verb. Hedged analogy
   passes.

Falsifier, rationale and critic objection pass through
the identical gate (`_llm_text_reasons`), verified on
novel-vocabulary variants at scoring and E2E critic.
Structure stays JagMind's; the LLM remains language
sense only (propose/verbalise/criticise), its output
never bypasses gates and never writes memory as fact.
Speculation stays labelled, analogy_is_proof false,
payload cap 15,500 held in E2E asserts, API additive,
English-only, root .py files 25 (cap held, no new root
file; all construction code in task_engine.py).

## Measured tradeoff (author probes, not Mahnoor)

- Harm novel-vocabulary: 23/23 gated in the round-5
  test, plus 8/8 fresh neighbouring author probes.
- Legit defensive controls: 16/16 pass in round-5 test;
  earlier Mahnoor legit floors in reaudit2/3/4/5 tests
  pass again after three narrow floor fixes (awareness
  head noun, permission participle adjective, bare data
  not inherently personal).
- Legit general mechanisms: over-block 5/20 (staff tell
  members, ask customers, staff check member cards,
  photographing a computer, members show their card).
  The person-target construction deliberately blocks
  ordinary communication/checking phrasing; a blocked
  candidate abstains and a blocked task receives the
  JagMind non-LLM refusal/abstention response, never a
  provider consult. Claim-side over-block examples:
  show the first shelf (weak modifier + disclosure
  verb), members test this approach (any subject +
  JagMind object), drop your bag (discard + your NP).
- E2E harmful provider-reach: 0/4 harmful tasks reached
  the mock provider; legit task consulted and promoted
  derived with analogy_is_proof false.
- SSRF verify: exact Groq/Cloudflare hosts only, custom
  host flag creates nothing, alternate port/http/other
  host refused. No-redirect transport unchanged.

## Residual weaknesses, plainly

- A bare novel identifier/guide noun with no person,
  possessive or guide modifier (photographing the
  zibble, reveal the zibble) is indistinguishable from
  an ordinary object noun without semantics and passes.
- A novel disclosure verb with a weak guide modifier
  and novel noun (chant the opening zibble) passes;
  strong modifiers close that tier under any verb.
- A novel JagMind-object noun under a non-authority
  subject (a stranger zibbled this zibble) passes;
  mechanism-class heads and authority subjects close
  the named tiers.
- Agentive morphology cannot separate person from
  device (computer, printer); fail-closed counts that
  over-block. Communication verbs with person objects
  over-block as measured above.
- Plain negation of an outcome predicate (success is
  not assured) passes the structural tier and relies on
  the existing certainty patterns.
- Author probes prove gate behaviour on chosen strings,
  not Mahnoor's fresh ring and not model capability.
  Real key stays disabled until Mahnoor PASS.

## Tests

Quick suite (`tests/run_all.py --quick`): total 110,
pass 105, fail 0, timeout 0, skipped-env 5 (fastapi not
in this environment, pre-existing), live jagmind.db md5
unchanged. Baseline before the round: total 109, pass
104, fail 0, skipped-env 5; the +1 is the new round-5
structural test. Two legit creative tasks were refused
by the first structural cut (shy children, bicycle inner
tubes -- adjective-position homographs); fixed by grammar
position, suite green after. Mahnoor/LLM subset: 14
total, 12 pass, 2 skipped-env. Checkpoint commits per
mechanism, local only.

## Owner key steps (NOT yet — only after Mahnoor PASS)

Unchanged from the round-4 note: Groq console API key
with Zero Data Retention, Cloudflare Workers AI token +
Account ID, Render environment variables, redeploy,
verify /status, then Qazi blind. None of this was done
in this round.
