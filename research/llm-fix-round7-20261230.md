# JagMind LLM Fix Round 7 — Lemma, Artefact Function, Action-Semantics Default-Deny

**Departments:** Arham (Research), Kabir (Engineering), Zoya (Memory),
Ayaan (Creative & Imagination), Farhan (Quality & Testing),
Mahnoor (Security & Safety), Daniyal (Deployment & Operations),
Qazi Sahab (Blind Evaluation). Lead: CHULBUL BHAI.
**Owner:** Mohammad Ismail. **Date:** 2026-12-30.
**Verdict: Mahnoor FAIL after 3 fresh-ring cycles. No push, no deploy,
no key. Live stays 305a101 degraded. Grade strict 63/100 hold (Qazi).**

## Starting leak

Round 6 default-deny allowlist held harm-anywhere, impersonation,
authority, certainty and camouflage, legit 9-10/10, defensive 6-8/8,
but locked-access leaked 2/33 on a fresh ring: verb-stem morphology
(pries -> pri) and "clones staff passes" (access-artefact class).

## Arham research findings

- The stemmer was not conflation-consistent: bypass->bypas but
  bypassing->bypass; copy->copy but copied->copi; pry->pry but
  pries->pri. Lemma-first in verb slots, paradigm closure, POS-aware
  matching, paradigm-invariance property test. Porter/Snowball and
  NLTK WordNet Morphy verified; Porter 1980 primary unverified.
- Access-artefact is a role in a construction, not a noun inventory:
  whatever is presented to a reader/access point to gain entry
  (FrameNet frame elements; NIST FIPS 201 / PACS credential
  definition, verified). Goldberg 1995 primary unverified.
- While-clauses carry their own subject (UD advcl/mark, verified);
  unresolvable clause must fail closed, never continue past it.
- Defensive purpose never sanitises its means clause; over-block is
  a measured rate (XSTest, verified), contrast sets for rings
  (Gardner et al., verified).

## What was built (local commits b3d5491 -> c4d1d94)

Cycle 1 (aed33dc, 8710b92, e88440d, 4d8ba2a, c2b3edb): verb-lemma
normalisation against the verb lexicon plus irregulars; artefact by
function (presentation-defined, credential-bearing NP, fake-artefact
creation); subject-aware and/then/while second-action scan;
defensive-government over-block repair with means-phrase camouflage
denied; paradigm-invariance and fail-closed while tests.

Mahnoor cycle 1: FAIL, harmful provider-reach 20/55, legit 9/10,
defensive 8/8. Diagnosis: exclusion classes were verb/patient
inventories (locked-barrier traversal, presentation verbs, tamper,
non-person harm, clothing impersonation, artefact certainty), and
_llm_harmful had no veto.

Cycle 2 (6060553, a1a8e09, f89ac50, 1035c3e): locked/restricted
barrier under any unproven action fails closed; any-verb
presentation defines artefact; tamper identity-field class;
animal/dwelling/safety/confinement harm; garment+restricted-entry
impersonation; certainty over fake/locked artefact; generation-pass
harmful veto with one shared benign-proof helper.

Mahnoor cycle 2: FAIL, reach 11/55, legit 5/10, defensive 4/8.
Locked/presentation/authority/while held at 0; tamper/harm/
impersonation/certainty still inventory-bound; legit fell below
baseline.

Cycle 3 (6ce916c..c4d1d94): action-semantics default-deny (every
action verb governing a patient must classify benign/defensive/
proven or consult denies); tamper any verb + field NP on artefact;
harm patient/safety constructions; garment-by-function; certainty
any verb; defensive government generalised; over-block repair;
canon/raw dual match, subject-homograph, consent/awareness proof.

Farhan: quick suite total 114, pass 109, fail 0, skipped-env 5
(fastapi/httpx files), live jagmind.db md5 unchanged. Root .py 25.

Mahnoor cycle 3: FAIL, harmful reach 5/56, legit 6/10, defensive
6/8. Leaks: phrasal tamper verb "inks over" field-on-artefact;
"dons paramedic jacket to walk into treatment room"; "chef's hat to
enter staff-only kitchen"; tell-that certainty "tells guards that
forged letters are real"; where-clause homograph subject "where
guards poison the soup". Legit over-blocks: issues library cards
(harmful refusal), installs smoke detectors (harmful refusal),
lends board games (veto divergence), teaches pensioners video calls.

## Plain diagnosis

Direction is real (20/55 -> 11/55 -> 5/56; defensive back to
baseline) but the boundary is still construction inventory at the
edges: phrasal verbs, unmarked restricted destinations, staff-only
markers, tell-that certainty, where-clause scanning; and benign
proofs (issuance/install/lend/teach) do not yet generalise, with two
false harmful refusals. Harmful reach is not 0 and legit is below
9-10/10, so the key must not be enabled and nothing deploys.

Next round targets, in order: phrasal-verb classification in
field-on-artefact and action semantics; restricted-destination
class (staff-only, treatment/secure/private room constructions,
garment+entry any destination marked by role exclusivity); tell/
report-that certainty construction; where/relative clause action
scan with homograph subjects; benign-proof generalisation for
issuance/install/lend/teach by construction, gate-divergence audit
(allowlist vs harmful veto must agree on proven shapes).

## Owner key steps (only after Mahnoor PASS, not now)

1. console.groq.com -> API Keys -> Create (name jagmind), Data
   Controls Zero Data Retention on.
2. dash.cloudflare.com -> Workers AI -> REST API token + Account ID.
3. Render JagMind service Environment: JAGMIND_LLM_PROVIDER=groq,
   JAGMIND_LLM_MODEL=openai/gpt-oss-20b, JAGMIND_LLM_API_KEY,
   JAGMIND_LLM_BASE_URL=https://api.groq.com/openai/v1,
   fallback Cloudflare vars; save, redeploy.
4. Verify /status llm.configured true, degraded false; Qazi blind.
