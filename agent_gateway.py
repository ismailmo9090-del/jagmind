"""Agent gateway: how any AI agent (body) connects to the mind,
asks it questions, receives guidance, and reports back the power
(action/result) it exercised. Every exchange is logged and visible.
"""
import threading, time, json
from predict import _Shared

class Gateway:
    def __init__(self, db):
        self.db = db  # ONE Store connection
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS agent_log(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              agent TEXT, kind TEXT, direction TEXT,
              question TEXT, answer TEXT, power TEXT, meta TEXT)""")

    def _db(self):
        return _Shared(self.db)

    def log(self, agent, kind, direction, question="", answer="",
            power="", meta=None):
        with self.lock, self._db() as db:
            cur = db.execute(
                "INSERT INTO agent_log(ts,agent,kind,direction,question,"
                "answer,power,meta) VALUES(?,?,?,?,?,?,?,?)",
                (time.time(), agent, kind, direction, str(question)[:2000],
                 str(answer)[:4000], str(power)[:2000],
                 json.dumps(meta or {})))
            return cur.lastrowid

    def entries(self, limit=100):
        with self._db() as db:
            rows = db.execute(
                "SELECT id,ts,agent,kind,direction,question,answer,power,meta "
                "FROM agent_log ORDER BY id DESC LIMIT ?",
                (limit,)).fetchall()
        out = []
        for r in rows:
            out.append({"id": r[0], "ts": r[1], "agent": r[2], "kind": r[3],
                        "direction": r[4], "question": r[5], "answer": r[6],
                        "power": r[7], "meta": json.loads(r[8] or "{}")})
        return out

def log_page(app_name):
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{app_name} · Agent Exchange Log</title>
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;background:#faf8f4;
color:#1c2733;margin:0;padding:24px}}
h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#66727e;font-size:14px;margin-bottom:20px}}
.card{{background:#fff;border:1px solid #e6e0d4;border-radius:12px;
padding:16px 18px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}
.meta{{font-size:12px;color:#8a94a0;margin-bottom:8px}}
.q{{background:#eef3fb;border-radius:8px;padding:10px 12px;margin:6px 0;white-space:pre-wrap}}
.a{{background:#f2f7ee;border-radius:8px;padding:10px 12px;margin:6px 0;white-space:pre-wrap}}
.p{{background:#fdf3e7;border-radius:8px;padding:10px 12px;margin:6px 0;white-space:pre-wrap}}
.lbl{{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#66727e}}
</style></head><body>
<h1>{app_name} — Agent Exchange Log</h1>
<div class="sub">Every request between the agent (body) and the mind, live.
Auto-refreshes every 3 seconds.</div>
<div id="log">Loading…</div>
<script>
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
const OWNER_KEY=(()=>{{try{{const q=new URLSearchParams(location.search).get('key');
 if(q){{sessionStorage.setItem('jagmind_owner_key',q);
  history.replaceState(null,'',location.pathname);}}
 return sessionStorage.getItem('jagmind_owner_key')||'';}}catch(e){{return '';}}}})();
async function load(){{
  const r = await fetch('/agent/log',
   {{headers:OWNER_KEY?{{'x-owner-key':OWNER_KEY}}:{{}}}});
  const d = await r.json();
  if(!d.entries){{document.getElementById('log').innerHTML=
   '<div class="card">Exchange log is owner-locked — open this page once with ?key=OWNER_KEY.</div>';
   return;}}
  document.getElementById('log').innerHTML = d.entries.map(e => `
   <div class="card"><div class="meta">#${{e.id}} · ${{new Date(e.ts*1000).toLocaleTimeString()}}
   · agent: <b>${{esc(e.agent)}}</b> · ${{esc(e.kind)}} · ${{esc(e.direction)}}</div>
   ${{e.question?`<div class="lbl">Agent asked</div><div class="q">${{esc(e.question)}}</div>`:''}}
   ${{e.answer?`<div class="lbl">Mind answered</div><div class="a">${{esc(e.answer)}}</div>`:''}}
   ${{e.power?`<div class="lbl">Power / action reported</div><div class="p">${{esc(e.power)}}</div>`:''}}
   </div>`).join('') || '<div class="card">No exchanges yet.</div>';
}}
load(); setInterval(load, 3000);
</script></body></html>"""
