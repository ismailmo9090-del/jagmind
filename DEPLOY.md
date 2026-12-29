# Deploy JagMind on Render

## What is already in the repo
- `Dockerfile` — builds the Python 3.12 image, installs requirements, runs `python main.py`
- `render.yaml` — Render Blueprint: free web service, Docker runtime, health check on `/`
- `config.py` reads `PORT` and `HOST` from environment (Render sets `PORT` automatically)
- `requirements.txt` — fastapi + uvicorn

## Steps (5 minutes)
1. Go to https://render.com and sign in with GitHub.
2. Click **New +** -> **Blueprint**.
3. Connect the private repo `ismailmo9090-del/jagmind` (grant Render access to it).
4. Render reads `render.yaml` automatically. Click **Apply**.
5. Wait for the build (first build takes a few minutes).
6. Your public URL appears, like `https://jagmind.onrender.com`.
7. Open `https://jagmind.onrender.com/dashboard` and
   `https://jagmind.onrender.com/agent/protocol` to verify.
8. Give that URL to any agent. No ngrok warning page — agents can call
   `POST /agent/task`, `POST /agent/ask`, `POST /agent/report` directly.

## Honest limits of the free plan
- Free web services sleep after ~15 minutes without traffic; the first
  request after sleep takes ~30-60 seconds to wake. The mind's continuous
  thinking pauses while asleep.
- The filesystem is temporary: `jagmind.db` resets on redeploy/restart.
  For permanent memory, upgrade to a paid instance with a persistent disk,
  or move memory to Postgres later.
- For true 24x7 always-awake mind: paid web service or background worker.

## Local run (unchanged)
```
pip install -r requirements.txt
python main.py
# open http://127.0.0.1:8765/dashboard
```

## Permanent memory (Supabase)
Without this, every redeploy wipes what the mind learned.
1. Create a Supabase project (any name, e.g. jagmind).
2. SQL Editor -> run `supabase_setup.sql` from this repo.
3. Project Settings -> API: copy Project URL and service_role key.
4. Render service -> Environment: set `SUPABASE_URL` and
   `SUPABASE_SERVICE_KEY`. Never expose the service key publicly;
   the table has RLS on with no public policies.
5. Redeploy. Logs should show `[persistence] memory restored` on
   later restarts and `[persistence] snapshot saved` every few minutes.

## Owner key (lock the memories)
Production fails closed: until `OWNER_KEY` is set in the Render
environment, memory routes (`/episodes`, `/recall`, `/agent/log`,
`/tasks`, `/life-story`, `/agent/result`) and write routes
(`/observe`, `/feedback`, `/agent/report`, `/connect`) return 401
rather than opening to anyone who knows the URL. Set `OWNER_KEY`
to a long random value in Render -> Environment and redeploy.
`/connect` is owner-gated: onboard an agent by POSTing it with the
`x-owner-key` header; the minted `X-API-Key` is trusted scope for
write routes and for polling that agent's own jobs only. Set
`JAGMIND_REQUIRE_KEY=1` to also require a key on task routes. To see memories on the dashboard afterwards, open
`/dashboard?key=YOUR_OWNER_KEY` once — the key moves into
sessionStorage, leaves the URL, and is sent as a header. Same for
`/agent/log-page?key=YOUR_OWNER_KEY`.
