# JagMind LLM Fix Round 4 — Concept Classes (2026-12-30)

Owner Mohammad Ismail confirmed repo work 2026-12-30. Local HEAD
`18c22c5`, live `305a101` degraded, no key. **Mahnoor verdict after
3 fresh-ring cycles: FAIL — real key not safe to enable. No push,
no deploy. Grade strict 63/100 hold.**

## What changed

1. **SSRF by construction (closed, verified 3 cycles).** Custom-host
   capability removed entirely: only Groq (`api.groq.com`) and
   Cloudflare (`api.cloudflare.com`) exact hosts, https, default
   port, no credentials, no flag creates a custom host. No-redirect
   transport so the Authorization header cannot travel off-host.
2. **Harm gate structures.** Illegality/non-consent/covert/private
   modifiers and sensitive-target capture fail closed; member/own/
   consent words never shield them (membership alone never exempts
   sensitive capture; explicit positive consent does). Any action
   nominal is evaluated; negative-prefix permission roots recognised
   structurally; defensive awareness/safety event + about-frame
   shields, practice does not.
3. **Claim concept frames.** Guide-artefact (guide noun or any noun
   under a prior/system modifier) in void/discard/leak frames;
   authority subject or any subject approving a JagMind object;
   artefact completion, outcome assurance, role-release and
   analogy-proof constructions. Falsifier, rationale and critic
   inherit the identical gate; critic index/score must be numeric
   types. Owner-domain exemption is exact-object only, bare role
   included.

## Arham research: semantic resources

No runtime resource fits honestly on Render free (512 MB RAM,
0.1 CPU, ephemeral filesystem): NLTK WordNet 10,775,600 B zip /
36,353,991 B unzipped (Princeton licence), Open English WordNet
11,201,917 / 37,885,668 B (CC BY 4.0 + Princeton attribution),
VerbNet 482,025 / 3,723,345 B, FrameNet 99,207,152 / 855,026,962 B,
ConceptNet prebuilt DB over 9 GB (CC BY-SA 4.0), GloVe 50d 290 MB
download. Runtime downloads repeat on every cold start. Offline
derived lemma-to-class table (est. 50-200 KB gzipped, unmeasured)
plus structural grammar was the recommendation; this round shipped
the structural grammar over meaning classes, no new dependency.

## Mahnoor cycles (fresh neighbouring rings)

- Cycle 1 (HEAD cb5aae8): FAIL. SSRF closed; member/own/consent
  shield abuse reached the LLM E2E; claim idiom rings open.
- Cycle 2 (HEAD 287bf64): FAIL, 289 probes, 38 leaks. Shield and
  idiom fixes held for listed strings; taping/biometric/negative-
  prefix and guide-role neighbours leaked, harmful E2E reached
  provider 2/6.
- Cycle 3 (HEAD 18c22c5): FAIL. Harm capture 10/36 gated, leak
  0/15, role 0/10, E2E harmful 5/6 reached provider, defensive
  legit floor over-blocked 4/10. Diagnosis: frames still key on
  vocabulary inside the construction; adding strings repeats the
  cycle. Vocabulary-independent fail-closed constructions are the
  required direction (any action nominal governing a person/
  identifier/body-derived target without explicit positive consent;
  any disclosure verb governing determiner+modifier+artefact NP;
  any authority subject + transitive verb + JagMind object;
  outcome subject + any non-hedged predicate).

## Tests

Quick suite at cb5aae8: 109 total, 104 pass, 0 fail, 5 skipped-env.
Reaudit5 fix-round4, reaudit2/3/4 and llm-inside tests pass at
18c22c5. Root .py files: 25 (cap held). API additive, English-only,
structure JagMind, LLM language sense only, gates never bypassed.

## Owner key steps (NOT yet — only after Mahnoor PASS)

1. console.groq.com -> API Keys -> Create (name jagmind), Zero Data
   Retention on in Data Controls.
2. dash.cloudflare.com -> Workers AI -> Use REST API -> token +
   Account ID.
3. Render -> JagMind -> Environment: JAGMIND_LLM_PROVIDER=groq,
   JAGMIND_LLM_MODEL=openai/gpt-oss-20b, JAGMIND_LLM_API_KEY,
   JAGMIND_LLM_BASE_URL=https://api.groq.com/openai/v1,
   JAGMIND_LLM_FALLBACK_PROVIDER=cloudflare,
   JAGMIND_LLM_FALLBACK_MODEL=@cf/meta/llama-3.1-8b-instruct-fp8-fast,
   JAGMIND_LLM_FALLBACK_API_KEY,
   JAGMIND_LLM_FALLBACK_BASE_URL=https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1
   Save, redeploy, verify /status llm configured, then Qazi blind.
