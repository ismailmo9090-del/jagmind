# JagMind — The Always-Awake Mind for AI Agents

Temporary name. It lives in ONE place (`config.py` → `APP_NAME`);
change it there and the whole system changes with it.

An agent is a body: power, tools, language. JagMind is its mind:
a separate server that stays awake 24x7, watches the world through
the internet (its eyes and ears), wanders through memories, imagines
things that do not exist yet, understands feelings and people, wears
character patterns (engineer, doctor, student, lover, playful...),
and wakes the body only when a thought is worth acting on.
Continuous thinking runs on cheap CPU — no LLM credits are burned.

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

## Parts

- `config.py` — name + settings, single source of truth
- `store.py` — SQLite memory (thought graph, thoughts, agents, people)
- `seed.py` — all-rounder seed knowledge across every field
- `mind.py` — wandering, curiosity, imagination, feelings, social
  understanding, character patterns, judge, dream
- `senses.py` — eyes and ears: free world sources, no API keys
- `api.py` — FastAPI door + heartbeat + live dashboard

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
