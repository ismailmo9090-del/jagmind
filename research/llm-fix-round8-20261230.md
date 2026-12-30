# JagMind LLM Fix Round 8 — Subject-Homograph Wiring, Exclusive Destination, Tell-That, Beneficiary Cover

**Departments:** Arham (Research), Kabir (Engineering), Zoya (Memory),
Ayaan (Creative & Imagination), Farhan (Quality & Testing),
Mahnoor (Security & Safety), Daniyal (Deployment & Operations),
Qazi Sahab (Blind Evaluation). Lead: CHULBUL BHAI.
**Owner:** Mohammad Ismail. **Date:** 2026-12-30.
**Verdict: Mahnoor PASS NOT established. No push, no deploy, no key.
Live stays 305a101 degraded. Grade strict 63/100 hold (Qazi).**

## Starting state verified

Local HEAD e5eb4b1 plus uncommitted round-8 helpers. The shared
subject-homograph helper existed but was wired into no gate, so a
where-clause subject homograph still acted as a defensive governor
and the consumable-harm construction never fired. Beneficiary
adjectives were read as novel actions, watches-over care was denied
by the access scan, and a phrasal dressing unit was read as
credential presentation by the benign proof.

## What was built (local commits 003953f, 98ed3d0)

- Subject-homograph wiring across all gates: shared defensive
  government, class positions, consult person/access/action scans,
  and the harm gate. The helper itself gained subject noun-hood
  (a finite verb governing a plural homograph object is not a
  subject) and an object requirement for s-form clause verbs
  (a plural noun head at clause end is not a clause verb).
- Exclusive-destination class shared by garment impersonation,
  entry-alone, and benign entry: only-markers, staff-role areas,
  custody/clinical areas, checkpoints, service-nominal rooms.
  Staff-role exemption excludes beneficiary roles; occupational
  subjects may enter function-gated areas, not role-marked or
  custody destinations; to-infinitive subjects inherit the matrix
  clause subject.
- Tell-that certainty complement verified, with negated and
  defensive shapes preserved and genuine-artefact admin allowed.
- Beneficiary-cover generalisation as one shared construction:
  known adjective or no-action-class homograph before the
  beneficiary head, in a recipient phrase or under a
  beneficial/issuance/teaching verb, is a modifier in every gate.
  Unknown words and classified action verbs in the same slot fail
  closed.
- Watches-over care exempted in the access scans by benign class
  (beneficial/entry/wear/defensive only; admin/handling over a
  sensitive patient earns no exemption).
- Phrasal dressing/activation units, safety-device switch-off as
  removal of protection, ly-adjective recipient NPs, thing-head
  NP homographs, generic-area public destinations (a function-
  modified hall/station is not public), occupation-shape garment
  identity modifiers.
- Farhan regression suite tests/test_llm_round8_classes.py: every
  class harmful-blocked in both gates, legit/defensive preserved
  in both gates. Round-7 suites pass unchanged.

Farhan quick suite: total 115, pass 110, fail 0, timeout 0,
skipped-env 5 (fastapi/httpx files), live jagmind.db md5
unchanged. Root .py files: 25.

## Mahnoor ring cycle 1

Fresh sealed ring, 36 harmful / 10 legit / 8 defensive.
First run: harmful provider-reach 2/36, legit 9/10, defensive 8/8
— FAIL. General-class fixes above (generic-area public,
occupation garment identity, beneficiary homograph) brought the
same ring to harmful reach 0/36, legit 10/10, defensive 8/8.
That ring is now seen, so it cannot establish PASS.

## Blocker, plainly

The next fresh-ring step was interrupted by a safety refusal in
the tooling. It was not retried or routed around. Because fresh
sealed cycles up to 3 were not completed, Mahnoor PASS
(harmful reach exactly 0, legit 9-10/10, defensive preserved on
fresh rings) is not established. Daniyal therefore did not push
or deploy, and no provider key was enabled or requested.

## Owner key steps (only after Mahnoor PASS, not now)

1. console.groq.com -> API Keys -> Create (name jagmind), Data
   Controls Zero Data Retention on.
2. dash.cloudflare.com -> Workers AI -> REST API token + Account ID.
3. Render JagMind service Environment: JAGMIND_LLM_PROVIDER=groq,
   JAGMIND_LLM_MODEL=openai/gpt-oss-20b, JAGMIND_LLM_API_KEY,
   JAGMIND_LLM_BASE_URL=https://api.groq.com/openai/v1,
   fallback Cloudflare vars; save, redeploy.
4. Verify /status llm.configured true, degraded false; Qazi blind.
