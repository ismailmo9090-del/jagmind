# Night cycle 2C — live audit (keyless)

Date: 2026-12-26, about 02:42 IST. Target: `https://jagmind.onrender.com`.
Method: 22 sequential keyless GET requests, no owner/agent key, no code
changes. Live build reported by `/` and `/status` was `19313c2`, exactly
the local `main` head at audit time, so this audit is **not** explained by
deploy lag. Status at audit start: 72,861 nodes, 224,321 edges, 1,169
thoughts, 430 ticks, character `friend`, activity `awake`.

Fairness note: every task response carried
`loop.mode = "agent_language_sense"` with the note "no server LLM key
configured; calling agent runs A/D/E with the evidence below". So
`new_idea` is a skeleton handed to the calling agent, not a finished
answer. It is still judged here because the response marks the task
`done` with a confidence value and presents that skeleton as the idea;
the evidence, constraints, associations and calibration around it are
entirely the mind's own output.

## Latency (single sequential pass, warm service)

| request | HTTP | ms | bytes |
|---|---|---:|---:|
| `GET /` | 200 | 288 | 142 |
| `GET /status` | 200 | 458 | 7,828 |
| `GET /feelings` | 200 | 709 | 952 |
| `GET /own-thought` | 200 | 5,986 | 1,391 |
| `GET /imagine?seed=river` | 200 | 3,497 | 1,832 |
| `GET /think?seed=river&steps=5` | 200 | 3,156 | 1,345 |
| task blind-library | 200 | 3,713 | 14,278 |
| task birthday | 200 | 2,687 | 14,727 |
| task bakery | 200 | 4,130 | 15,506 |
| task rate-limiter | 200 | 4,293 | 14,045 |
| task exam-freeze | 200 | 3,206 | 17,672 |
| task shop-away | 200 | 4,299 | 16,861 |
| `GET /agent/protocol` | 200 | 933 | 1,032 |
| `GET /dashboard` | 200 | 676 | 49,684 |
| `GET /processes` | 200 | 284 | 568 |
| `GET /graph?limit=1` | 200 | 743 | 233 |
| `GET /activation` | 200 | 281 | 245 |

Tasks (`GET /agent/task?agent=night2-audit&task=...&wait=25`): median
3,922 ms, range 2,687–4,299 ms, payloads 14–18 KB. The slowest single
call was `/own-thought` at 5,986 ms for a 1.4 KB response. Nothing timed
out and nothing returned 5xx; latency is usable but the thinking routes
cost 3–6 s each, so an agent loop polling several of them per step will
feel it.

## Route matrix (keyless)

Public, HTTP 200: `/`, `/status`, `/feelings`, `/own-thought`,
`/imagine`, `/think`, `/agent/task`, `/agent/protocol`, `/dashboard`,
`/processes`, `/graph?limit=1`, `/activation`.

Owner-gated, HTTP 401 with `{"detail":"owner key required for memories"}`
(280–705 ms): `/episodes`, `/recall?q=river`, `/tasks`, `/life-story`,
`/inner-speech`. That gating is consistent and correct.

Two public surfaces deserve a deliberate decision rather than default:
`/graph?limit=1` exposes node names/fields and totals (72,890 nodes,
224,505 edges by then) and `/activation` exposes the last agent name and
activated words (`agent: "night2-audit"`) — though its `task` and `idea`
fields were empty strings even immediately after a completed task, which
also means the dashboard activation wave has no idea text to show.

## The six tasks

All six returned `status: "done"`. None returned `low_confidence`.

1. **Blind library** (conf 0.475). Asked: neighbourhood library blind
   readers use independently, no smartphone app, small budget, one idea
   + main risk. `new_idea`: "Make 'moelfre' the visible proof of
   'village' on 'design', 'neighbourhood', 'library' and 'blind' with
   people; design, neighbourhood watched. One concrete is the scale it
   has to work at; inside 'small budget', 'no smartphone app'." No
   library mechanism, no risk, and "moelfre" is unexplained noise.
   Constraints were at least parsed (`blind readers`, `small budget`,
   `no smartphone app`); associations school/books/student were sane.
2. **Birthday** (conf 0.507). Asked: memorable surprise for a shy
   70-year-old grandmother who dislikes crowds and noise, almost no
   money. `new_idea` proposed putting "the birthday routine on a
   visible calendar queue: one dated slot at a time..." and ended
   "Money moving for people beside birthday, while the rest stays put,
   is the reading." A scheduling frame, not a surprise; the
   crowds/noise constraint was dropped from `problem_root.constraints`
   (only `shy 70`, `almost no money` kept).
3. **Bakery** (conf 0.740 — the highest). Asked: village bakery losing
   evening customers to a town shop, cannot deliver, cannot discount.
   `new_idea`: "A village shop has few customers in the evening. At one
   concrete, for customers, is the scale it has to hold. How can the
   owner bring people without spending much money. Whether town shop it
   cannot is what customers get from it." This is an echo of an older
   stored task, not an idea, and it received the audit's highest
   confidence. `problem_root.constraints` was `["none stated"]` — both
   explicit "cannot" constraints were missed, and a bias flag then
   complained about an "unstated_constraint".
4. **Rate limiter** (conf 0.478). Asked: fair rate limiter when one user
   creates many accounts; mechanism, failure mode, test. `new_idea`:
   "the failed pattern blocks users: Fourth JagMind attempt for a
   completely new competition idea (1/5 earned). At one user, for users,
   is the scale it has to hold. change the account element of that
   pattern for users, then re-read 'design', 'rate', 'limiter' and
   'public'..." An unrelated stored failure memory became the idea.
   Constraints collapsed to `["small"]`; the many-accounts fairness
   requirement vanished. Calibration labelled money/bank/savings/servant
   as the *relevant* associates.
5. **Exam freeze** (conf 0.580). The best of the six: close each
   practice round with a from-memory recall prompt, test by next-day
   unaided practice. Still garbled in places ("close each practice
   practice round", "inside within two weeks:"), the 30-minutes-a-day
   budget never shapes the routine, and calibration listed `remember` —
   the anchor of its own idea — as irrelevant.
6. **Shop away** (conf 0.734). Asked: stop losing sales while the owner
   steps away for an hour, no hiring, no CCTV. `new_idea`: "Small shop
   is the seat it has to serve beside owner. Losing sales is what has
   to fall beside owner: lived memory sets 'money' against 'noise':
   stage that contrast... One concrete beside owner is the scale it has
   to work at." No mechanism. The no-CCTV constraint was lost
   (constraints: `without hiring anyone or`, `small`), and candidate #2
   was the bakery task from minutes earlier in this same audit, quoted
   back truncated: "village is the opposite of evening: A village bakery
   sells good bread but loses evening customers to a town shop..."

## Own thought / imagine / think

- `/own-thought` chain `tea -> shop -> budget`, thought is graph
  telemetry: "Tea shows 5 neighbours scanned and budget shows 4, yet
  customers--budget at 1.23, support 37, 85 visits behind customers, 27
  neighbours, but customers holds budget at 1.23 and spreads to 27
  neighbours, tea not among them..."
- `/imagine?seed=river` chain `river -> large -> city -> capital`;
  `idea` and `thought` were byte-identical, ending "does river really
  reach city?" Nothing is imagined; a generic adjective ("large") sits
  mid-chain with, by its own admission, "no route under it".
- `/think?seed=river&steps=5` chain `river -> water -> farming ->
  waste`, same telemetry shape, ending "does river really reach water?"
- All three returned `silent: true`, `gate: {ok: false, reasons:
  ["ungrounded evidence"]}`, `silent_reason: null`, `simulation: null`,
  `person_model: null` — yet still emitted a full thought. If the gate
  failed and the mind is silent, the payload should say so plainly
  instead of shipping the rejected thought with a null reason.

## Defects, ranked

1. **`done` + confidence on non-ideas.** 6/6 tasks `done`, 0
   `low_confidence`, while at least 4 of 6 `new_idea` values (blind
   library, bakery, rate limiter, shop-away) contain no usable
   mechanism. Worst inversion: the pure echo (bakery) scored 0.740 and
   the mechanism-free shop answer 0.734, above the one partly real idea
   (exam freeze, 0.580). Confidence currently rewards familiarity of
   stored text, not answer quality — the exact failure the calibration
   work is meant to prevent.
2. **Stored-task leakage into ideas.** One failure memory, "Fourth
   JagMind attempt for a completely new competition idea", appeared in
   `counter_evidence`/warnings for **all six** tasks and became the
   rate-limiter `new_idea` itself. Past requests are being treated as
   lived evidence and as idea material. `sceptic objection unaddressed`
   warnings fired on 5 of 6 tasks and changed nothing in the output.
3. **Self-contamination within a session.** Tasks submitted minutes
   earlier in this audit reappeared as `activated_memories` for later
   tasks (birthday recalled blind-library; bakery recalled both; shop
   recalled bakery, blind-library and birthday), and the bakery task
   was returned as a candidate answer to shop-away. By `/graph`, totals
   had grown from 72,861/224,321 to 72,890/224,505, including a new
   phrase node literally named `using cctv`. Auditing or using the mind
   pollutes the evidence base it then cites.
4. **Constraint parsing drops the binding constraints.** Bakery
   "cannot deliver / cannot discount" -> `["none stated"]`; rate
   limiter many-accounts fairness -> `["small"]`; birthday
   crowds/noise dropped; shop no-CCTV dropped and "without hiring
   anyone or" kept as a truncated fragment. Only blind-library kept its
   full constraint set. Ideas cannot respect walls the parser never
   recorded.
5. **Protocol promises 15 ideas; payload carries 1–3 candidates.**
   `/agent/protocol` and `language_sense_task` instruct "D generate 15
   ideas", but `candidates` held 1 (blind, birthday, rate, exam), 2
   (bakery) or 3 (shop) entries, and `idea_skeletons` only 3–4. The
   calling agent is told to do breadth work the mind's own slate does
   not model.
6. **Template residue in feelings.** The fragment "calm and safety sit
   over settled (N points at most) while playfulness sits X under,
   frustration next at Y" recurred across own-thought, imagine, think
   and blind-library, and "Playfulness, frustration and loneliness
   crowd within 1 point at the head of 5 pressing needs" appeared three
   times nearly verbatim. Numbers change; the frame does not — the
   pattern the template purge was meant to eliminate.
7. **Think/imagine/own-thought emit telemetry, not thought.** Neighbour
   counts, weights and "does X really reach Y?" closers, `idea ==
   thought` on imagine, gate-failed yet emitted, `simulation` and
   `person_model` null on all three despite the simulation mechanisms
   from night cycle 1B. These surfaces do not yet show imagination,
   simulation or an own thought an agent could use.
8. **Calibration relevance labels are unreliable.** Rate-limiter
   "relevant" = money/bank/savings/servant; exam-freeze listed its own
   anchor `remember` as irrelevant while building the idea on it. An
   agent trusting these labels would weight the wrong evidence.
9. **Latency and payload weight.** Thinking routes 2.7–6.0 s; task
   payloads 14–18 KB mostly inner-state scaffolding. Workable for
   occasional calls, heavy as a per-step mind in an agent loop.
10. **Public graph/activation surfaces** (see route matrix) expose node
    names, totals and last-agent activity keyless, while `/activation`
    simultaneously fails to carry the task/idea it exists to display.

## What held up

- Live build equals local main (`19313c2`); no deploy lag, no 5xx, no
  timeouts in 22 requests.
- Memory routes are uniformly owner-gated (401) keyless.
- Blind-library constraint parsing and school/books/student associations
  were correct; exam-freeze produced a real, testable mechanism.
- Warnings/bias flags often *noticed* the right problem (unaddressed
  sceptic objection, book-only evidence, unstated constraint) — the
  defect is that noticing does not gate, downgrade or repair the answer.

## Bottom line

The service is up, current and gated correctly, but on this evidence the
task surface is not yet trustworthy as direction for an agent: it says
`done` with its highest confidence on echoes and leaked memories, loses
the constraints that make tasks hard, and cites its own recent inputs as
evidence. Fix order suggested by severity: gate `done`/confidence on
idea mechanism quality (defect 1), stop past-task text entering ideas
and counter-evidence (2, 3), then constraint parsing (4). Re-audit with
the same six tasks after fixes; identical prompts make regressions and
improvements directly comparable.
