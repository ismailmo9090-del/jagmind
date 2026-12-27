# Loop 99 Round 27 — Epistemic Access Operator and Deadline Admission Control

Date: 2026-12-27. Core-generation round (owner priority override in
force). Track B brief: epistemic-deadline-brief.md (parallel-briefs).
Track C live defect hunt the same evening: 5/5 fresh core probes
abstained at identical confidence 0.434 after 2.5–3.8s — no garble or
wall-relax, but epistemic structure unrepresented and abstention the
most expensive path in the system. This round implements the brief's
Part A (propositional epistemic access) and the first Part B wiring
(Tier-0 epistemic/rehearsal early exit, admission control on the
embedding rebuild and per-seed semantic lookups).

## Research

- **Registration vs belief ascription (Apperly & Butterfill 2009;
  Butterfill & Apperly 2013).** A fast, efficient, inflexible system
  registers agent–object–location links from perceptual encountering;
  a slow flexible system ascribes beliefs. Architectural licence for
  cheap access files first (Tier-0), deliberation only when the cheap
  file is incomplete and could change the answer.
- **Curse of knowledge (Birch & Bloom 2007, Psychological Science
  18(5):382–386; Ryskin & Brown-Schmidt 2014, N=3,074, d≈0.20).**
  Privileged knowledge contaminates reasoning about a naive
  perspective even in adults. Engineering rule: a fact outside agent
  X's access set must be structurally absent from X's file and from
  any explanation of X's predicted action.
- **Common ground and grounding (Clark & Brennan 1991; Clark &
  Schaefer 1989; Stalnaker 1978).** Common ground is mutual knowledge
  of a set, updated moment by moment; a contribution is grounded only
  with evidence of understanding (acknowledgement, relevant next
  turn). Sending is not grounding: told-without-acknowledgement is a
  weaker state than told-and-confirmed. Public announcement creates
  second-order knowledge (each knows the others heard); private
  telling does not — coordination mechanisms need the public channel,
  secrecy mechanisms must avoid it.
- **Dynamic epistemic logic (Plaza 1989 public announcement logic;
  Baltag, Moss & Solecki 1998 action models; van Ditmarsch et al.,
  SEP survey).** Public announcement of φ deletes ¬φ-worlds for
  everyone, yielding common knowledge. Private announcement to A
  leaves others with an alternative event where nothing was
  announced, so they do not know A knows. JagMind implements the
  update rules as access-set bookkeeping, not Kripke models, and
  explicitly rejects DEL idealisations: no logical omniscience (no
  inference closure over propositions), no perfect recall (superseded
  beliefs are kept and marked).
- **False belief (Wimmer & Perner 1983; Baron-Cohen et al. 1985) and
  inverse planning (Baker, Saxe & Tenenbaum 2009).** Action prediction
  uses the agent's believed state, which can contradict reality;
  belief plus stated desire jointly predict first action.
- **Anytime algorithms and value of computation (Dean & Boddy 1988;
  Russell & Zilberstein 1991; Russell & Wefald 1991, AI 49:361–395;
  Horvitz 1989).** Quality should degrade gracefully with time; a
  computation is worth only the change it makes to the external
  action minus its time cost. Enforcement must be admission control
  (do not start a stage), never pre-emption of a running stage.
- **Selective prediction / reject option (Chow 1970; Geifman &
  El-Yaniv 2017).** Answering versus abstaining is a cost decision.
  When the missing piece is identifiable from the task text alone,
  abstention should be cheap and early; paying full-tier seconds to
  reach low_confidence buys nothing and delays the clarifying
  question.

## Mechanisms implemented

1. **Propositional epistemic access** (`_epistemic_access` in
   task_engine.py): agents (names, roles, groups), a stated fact or
   correction (changed-from-to, new-X-is-Y), access events (told
   actively/passively, announced publicly, overheard/read/saw,
   absent, not told, kept secret, only-X-knows), acknowledgement
   evidence, and goals (must-know, must-not-know, common ground,
   who-knows questions). Update rules per DEL-lite above. Output
   mechanisms compose from the parsed sets: private-channel split
   with leak check (secrecy), public announcement plus
   acknowledgement round (common ground), correction sweep to false
   believers only (superseded version), direct inform with
   acknowledgement (ignorance, distinguished from false belief),
   acknowledgement completion (ungrounded telling, confidence
   capped). Unstated access on an asked-about agent abstains naming
   the exact access fact needed. Additive `epistemic_access` field.
2. **Tier-0 epistemic/rehearsal early exit**: belief files,
   epistemic access and the rehearsal register are evaluated before
   the operator parse and associative pipeline; complete files
   answer at tier `tier0-epistemic`, incomplete access abstains at
   `tier0-abstain`, skipped stages named. Mixed design tasks still
   fall through to full deliberation.
3. **Deadline admission control, first wiring**: `_Deadline.afford`
   now gates the embedding rebuild (deferred rebuild published in
   skipped_stages) and per-seed semantic-neighbour lookups after the
   first four seeds (anytime incumbent from seeds already lit).
   Mandatory honesty gates never pass through afford.

## Honest limits

Parser covers stated shapes only; pronoun agents, second-order
questions beyond public/private distinction, and fact-identity
merging across paraphrases abstain or fall through rather than
guess. Deadline stage estimates are starting values, not yet
calibrated from stage_ms logs; full-tier bound is budget plus one
stage overrun, not a hard wall. Strict grade unchanged until live
core probes move.
