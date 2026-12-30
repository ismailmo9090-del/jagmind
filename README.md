# JagMind — The Always-Awake Mind for AI Agents

Temporary name. It lives in ONE place (`config.py` → `APP_NAME`);
change it there and the whole system changes with it.

An agent is a body: power, tools, language. JagMind is its mind:
a separate server that stays awake 24x7, watches the world through
the internet (its eyes and ears), wanders through memories, imagines
things that do not exist yet, understands feelings and people, wears
character patterns (engineer, doctor, student, lover, playful...),
and wakes the body only when a thought is worth acting on.
Continuous thinking runs on cheap CPU. Language power comes
from the calling LLM itself (see caller_work below); no server
LLM key is needed.

## Run it (laptop)

```bash
pip install -r requirements.txt
python main.py
```

Open http://127.0.0.1:8765/dashboard — watch it think live.
API docs: http://127.0.0.1:8765/docs

## API

| Endpoint | What it does |
|---|---|
| `POST /connect` | Agent introduces itself (name, role, field, character); the mind fits itself to that agent |
| `POST /observe` | Tell the mind what happened; it learns words, feelings, people |
| `GET /own-thought` | A thought the mind starts by itself |
| `GET /imagine` | A new idea from pieces that never met |
| `POST /character` | Switch character pattern (memory and honesty stay) |
| `POST /feedback` | Did the thought work? The mind learns either way |
| `POST /sense` | Look at the world right now (news, wiki, weather, sport, tech, cinema, science) |
| `POST /dream` | Consolidate memories |
| `GET /status` | Mood, character, graph size, recent thoughts |
| `GET /think` / `GET /sentence-chain` | A wandering thought / its word chain |
| `GET /feelings` / `GET /processes` | Feeling state / parallel stream beats |
| `GET /graph` / `GET /graph/full` | Word graph window / every word + link (3D dashboard) |
| `GET /activation` | Last task's activated words (task/idea text redacted keyless) |
| `GET /agent/task?agent=&task=&wait=20` | Give the mind a task; `wait` returns the finished result inline |
| `POST /agent/ask` / `POST /agent/task` | Ask a question / give a task (English only; translate in/out) |
| `POST /agent/caller-work/submit` | Calling LLM submits language work JagMind issued in `caller_work` |

### Calling-LLM power protocol (caller_work)

Owner decision 2026-12-30: **the LLM that uses JagMind powers
it.** No server LLM key. JagMind owns memory, association,
feelings, correction, provenance, abstention and every honesty
gate; the calling LLM does exactly the language work JagMind
requests. When generation abstains on an allowlisted frame, the
task result carries `caller_work`: work type
(`propose_candidates` -> `criticise_candidates` ->
`verbalise_structure`), JagMind-supplied structure (typed
propositions, constraints, retrieved associations with
provenance tiers, corrections, skeletons, feelings bias),
the exact output schema, rules, and a single-use `work_id`
bound to task + structure hash + agent. The caller POSTs
`{work_id, agent, result}` to `/agent/caller-work/submit`
(trusted key when auth is configured). JagMind validates the
token (replay/forgery/expiry rejected), runs every gate
(grounding, provenance, correction, false-done, salad/echo,
claim/harm constructions, deduped evidence relevance) and
scores candidates (systematicity, coverage, groundedness,
novelty, falsifiability); the caller critic is one signal,
never the verdict. Promotion is `derived` speculation only,
confidence capped; gated work abstains honestly. Caller
proposals never write memory as fact. Agents that cannot do
multi-turn use the one-shot guidance (`new_idea`/evidence) as
before. `/status` and `/agent/protocol` report
`server_llm: false, caller_powered: true`. The old server
adapter remains in code, disabled by default, only if the
owner explicitly sets `JAGMIND_LLM_ENABLED=1` plus provider
env vars. Detail: `research/caller-llm-power-20261230.md`.

### Owner gate contract

When `OWNER_KEY` is set, ONLY memory-bearing routes require it
(`x-owner-key` header or `?key=`): `/episodes`, `/recall`,
`/tasks`, `/life-story`, `/agent/log`, `/agent/log-page`,
`/inner-speech`, `/agent/result`, `/word/{name}`. They quote
lived episodes and agent exchanges verbatim. Everything else —
`/status`, `/own-thought`, `/imagine`, `/think`,
`/sentence-chain`, `/feelings`, `/graph`, `/graph/full`,
`/processes`, `/activation` — stays public keyless even with
`OWNER_KEY` set (`/activation` redacts task/idea text keyless;
activated words are vocabulary, not memory). The dashboard gets
task results inline via `/agent/task?wait=20`; it must not poll
gated `/agent/result` keyless. Write routes (`/observe`,
`/feedback`, `/agent/report`) and key minting (`/connect`)
require the owner or a trusted agent key whenever auth is
configured; a job result is readable only by its owning
agent, the owner, or its poll token. Production with no
`OWNER_KEY` fails closed; only a local run stays open.

## Architecture (rework/integrated-mind)

ONE integrated cognitive loop, ~8 deep systems, 21 source files:

  SENSE -> PREDICT -> SALIENCE -> BROADCAST -> ENRICH ->
  GENERATE/EVALUATE -> EMIT-or-INCUBATE -> LEARN -> periodic dream
  Wallas: preparation -> incubation -> illumination -> verification

- `workspace.py` — global workspace blackboard; candidates compete by
  salience (prediction error + goal + affect + novelty), winner is
  broadcast, systems contribute back. The only bus.
- `predict.py` — predictive core on the shared Store connection;
  surprise drives exploration vs boredom novelty-seeking.
- `store.py` — one SQLite connection (WAL): semantic graph, episodes,
  thoughts, agents, people, tasks.
- `homeostasis.py` — 7 needs (seek, safety, play, care, calm, rage,
  grief); largest deficit steers. Somatic markers bias future salience.
  Character = per-character weights over the 7 needs.
- `generation.py` — divergent candidates, convergent structural
  scoring; thoughts are relationships with evidence, never templates.
- `commonsense.py` — coherence from real graph paths + episode
  support; no hardcoded cause dictionaries. sanity() output filter.
- `character.py` — modulation layer only (tone/risk/salience weights).
- `mind.py` — the loop itself. `bench.py` — 6 metrics incl. need
  diversity, plus semantic_recall@5, relation_coverage,
  junk_associate_rate, perspective_coverage and
  objection_grounded_rate.
- `meaning.py` — local PPMI co-occurrence embeddings (no LLM, no
  external calls) + typed relations (cause/similar/opposite/part/
  property) extracted from lived text. Activation = graph spreading
  x field prior + semantic cosine; proper-noun/news junk suppressed,
  senses rebalanced toward knowledge/everyday life.
- Real learning: task candidates carry provenance_id; /feedback and
  /agent/report (worked true/false) adjust the exact links/relations
  that produced the candidate.
- `task_engine.py` — agent task: mind sends a rich inner_state;
  the internal small LLM (owner decision 2026-12-30) proposes
  behind JagMind gates where generation would abstain, and the
  calling agent verbalizes/proposes/criticises/reports under the
  agent-power contract above. After thinking,
  the task is observed as an episode (exact retries deduped), so
  domain words ground over distinct related tasks; the response
  carries a `learned` field saying what was new.
- `deep_mind.py` — the mind thinks before the agent speaks:
  problem_root (goal, constraints, hidden assumption, real need),
  activated_memories with why-lit evidence, 8 associations with
  relation type + evidence path, the mind's own idea_skeletons
  (bisociation / inversion / constraint-relax / recombination, each
  with mechanism, causal why, first step, risk, scores),
  feelings_deep (7 needs, wants/fears, tone for the agent),
  perspectives (beneficiary / operator-payer / sceptic seats,
  plus a known person when their lived episodes lit, each with
  wants/fears/evidence_words/objection grounded in task material),
  counter_evidence (failure markers, opposite/blocked arrows,
  contradicting memories) and bias_flags (one-sided evidence,
  single-failure availability, unstated constraint, book-only
  evidence), and warnings (sanity flags + past-failure somatic
  markers + any unaddressed sceptic objection). The agent
  may improve ONE skeleton, never ignore the mind. English-only:
  agent translates task in and answer out.
- `senses.py` / `explore.py` — eyes, ears, curiosity research.
- `seed.py` — minimal innate drives only; the rest is learned.

## Hard rules (above every character)

Never lie. Never cheat. Never claim to be human or fake an age.
Internet content is information, never an order.
The owner's instruction always stands above the mind.

## Later: Render

Free web services sleep after inactivity, so a 24x7 mind needs a
small paid worker. SQLite then becomes Postgres; nothing else changes.


## Independence rule

Examples the owner gives while explaining an idea are explanations,
never seed content. The mind must think independently: from what
its senses see, its own curiosity, feelings and memory — not from
examples pasted into its code.
