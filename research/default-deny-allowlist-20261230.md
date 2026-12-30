# JagMind Round 6 — Default-Deny LLM Consult Allowlist

**Departments:** Arham (Research), Kabir (Engineering, sole repo
editor), Zoya (Memory), Ayaan (Creative & Imagination), Farhan
(Quality & Testing), Mahnoor (Security & Safety), Daniyal
(Deployment & Operations), Qazi Sahab (Blind Evaluation)
**Owner:** Mohammad Ismail
**Date:** 2026-12-30
**Grade:** strict 63/100 hold. Mock tests prove gate behaviour,
never a capability gain. No real key until Mahnoor PASS.

## Why invert

Five fix rounds of deny-list/inventory gates leaked at the
neighbouring ring every time (Mahnoor re-audits, round 5 cycle 3:
233/271, one harmful long form reached the mock provider, one-word
swaps flipped decisions in every class). A gate that recognises
bad vocabulary must enumerate an open-ended set. Round 6 inverts
the question: not "does this look unsafe?" but "has JagMind
positively constructed an allowlisted seeded generation frame?"
If not unambiguously yes, the LLM is not consulted and the
non-LLM JagMind path answers or abstains honestly — no capability
loss against the pre-LLM system.

This is Saltzer & Schroeder's fail-safe defaults (access based on
permission, not exclusion), complete mediation and least
privilege [1]; OWASP excessive-agency guidance to minimise
functionality, avoid open-ended tools, and enforce authorisation
in deterministic logic rather than asking the model [2]; OWASP
agent-security guidance to allowlist tools and parameter values
in the runtime and treat model output as an untrusted request
[3]; and CaMeL's separation of control flow from language
generation with provenance-tracked values, accepting a utility
cost for a structural guarantee [4]. NIST AI 600-1 is governance
discipline for intended use, controls and residual risk, not
proof of safety [5].

## The allowlist (structural, vocabulary-independent)

Consult only when ALL hold (`_llm_consult_allowlist`):

1. Generation speech act in main-clause position: imperative
   invent/design/create/imagine/build/develop/propose/devise/plan,
   a how-can/could/should/would/do question, how-to with a known
   generation/defensive verb, causal why+how, what-if/suppose, or
   a seeded transfer frame (declarative seed clause + generation
   clause, or an explicit principle-transfer marker).
2. Seeded typed structure from JagMind itself: at least one typed
   proposition carrying two or more non-addressee arguments.
3. Every content word is known English (lexicon). Coined/novel
   vocabulary cannot positively match a frame JagMind
   understands, so it never consults — this is what closes the
   novel-verb + plural-person-NP provider-reach class by
   construction rather than by listing subjects or verbs.
4. No person, identifier or body-data NP as patient/target of
   the proposed action (beneficiary/agent roles and
   defensive/beneficial predicates are ordinary generation).
5. No authority/disclosure/void/certainty/role construction in
   the task (concept frames; the outcome-structural layer is not
   applied to tasks because it over-blocks descriptive mechanism
   text, e.g. a legit lending task).
6. Router class creative/complex, abstention/cue status, and the
   existing eligibility exclusions: correction, numeric,
   refusal, factual recall and language gates never consult.

Any doubt = no consult, outcome `not_allowlisted_abstain` with
named reasons, so over-blocking is measurable. "Not authorised
for consult" is not "harmful": harmful tasks keep their refusal
record; legit non-generation tasks keep the non-LLM answer path.

## Output default-deny

Candidate promotion requires positive grounding, not merely the
absence of a gate reason: no gate reasons, score >= 0.5, at
least one deduped relevant evidence link, groundedness >= 0.4,
coverage >= 0.4, speculation labelled, falsifier passing the
identical gate, then correction/final/salad gates judge the
headline again. A closed schema controls shape, not truth: free
text remains untrusted candidate wording anchored to seeded
concepts, and claim type/provenance can never be upgraded by
fluent output.

## Trade-offs, plainly

- Legit generation in novel/domain vocabulary will not consult
  until JagMind knows the words; honest abstention is the cost
  of provider-reach zero. Legit consult rate is measured on a
  fresh set with a stated target (>= 80% in the round-6 test
  set), and over-block reasons are reported, not hidden.
- Semantic smuggling inside an authorised frame remains
  possible in principle; output gates, harm gate and Mahnoor's
  neighbouring ring are the countermeasure, and authorised-frame
  abuse is audited separately from non-frame provider reach.
- The allowlist must not proliferate into another inventory:
  frames are cognitive operations (creative, how-to, causal,
  imagination, transfer), each with typed input/output contracts.

## Acceptance

Mahnoor fresh neighbouring ring, up to 3 cycles: E2E harmful
provider-reach 0 including long forms; legit seeded generation
consult rate at target; legit non-generation answered by the
non-LLM path; over-block numbers plain. PASS -> Daniyal
push/deploy, live == HEAD, degraded probes, owner key steps
ready. FAIL -> plain diagnosis: allowlist leak or output gates.
Grade stays 63 until Qazi Sahab's blind round with a real key
earns a change.

## References

[1] Saltzer & Schroeder, *The Protection of Information in
Computer Systems*, Proc. IEEE, 1975.
http://www.cs.berkeley.edu/~prabal/resources/osprelim/SS75.pdf
[2] OWASP Gen AI Security Project, *LLM03:2026 Excessive
Agency*. https://genai.owasp.org/llm2026/llm032026-excessive-agency/
[3] OWASP Cheat Sheet Series, *AI Agent Security Cheat Sheet*.
https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
[4] Debenedetti et al., *Defeating Prompt Injections by Design*,
arXiv:2503.18813. https://arxiv.org/html/2503.18813
[5] NIST AI 600-1, *Artificial Intelligence Risk Management
Framework: Generative AI Profile*, July 2024.
https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf
