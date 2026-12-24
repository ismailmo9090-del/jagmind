"""SQLite memory: thought graph, thoughts, agents, people, state."""
import json, sqlite3, time
from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes(
  name TEXT PRIMARY KEY, field TEXT DEFAULT 'general',
  novelty REAL DEFAULT 0.5, visits INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS edges(
  a TEXT, b TEXT, weight REAL DEFAULT 1.0, PRIMARY KEY(a,b));
CREATE TABLE IF NOT EXISTS thoughts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT,
  text TEXT, score REAL, chain TEXT);
CREATE TABLE IF NOT EXISTS agents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, role TEXT,
  field TEXT, character TEXT DEFAULT 'friend', api_key TEXT);
CREATE TABLE IF NOT EXISTS people(
  name TEXT PRIMARY KEY, affection REAL DEFAULT 0.5,
  trust REAL DEFAULT 0.5, interactions INTEGER DEFAULT 0, last_seen REAL);
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS tasks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, text TEXT,
  status TEXT DEFAULT 'pending', result TEXT, done_ts REAL);
CREATE TABLE IF NOT EXISTS episodes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, source TEXT,
  person TEXT, text TEXT, words TEXT);
"""

class Store:
    def __init__(self, path=DB_PATH):
        self.db_path = path
        self.db = sqlite3.connect(path, check_same_thread=False,
                                  timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("PRAGMA synchronous=OFF")
        self.db.execute("PRAGMA cache_size=-8000")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        cols = [r[1] for r in self.db.execute("PRAGMA table_info(nodes)")]
        if "last_used" not in cols:
            self.db.execute("ALTER TABLE nodes ADD COLUMN last_used REAL")
        ecols=[r[1] for r in self.db.execute("PRAGMA table_info(episodes)")]
        if "fragile" not in ecols:
            self.db.execute("ALTER TABLE episodes ADD COLUMN fragile INTEGER DEFAULT 1")
        if "replays" not in ecols:
            self.db.execute("ALTER TABLE episodes ADD COLUMN replays INTEGER DEFAULT 0")
        self.db.execute("""CREATE TABLE IF NOT EXISTS somatic_markers(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, thought TEXT,
          chain TEXT, need TEXT, outcome REAL)""")
        self.db.commit()

    # ---- graph ----
    def add_node(self, name, field="general", novelty=0.5):
        name = name.strip().lower()
        if not name:
            return name
        self.db.execute(
            "INSERT INTO nodes(name,field,novelty,created) VALUES(?,?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET novelty=MAX(novelty,excluded.novelty)",
            (name, field, novelty, time.time()))
        self.db.commit()
        return name

    def link(self, a, b, w=1.0):
        a, b = a.strip().lower(), b.strip().lower()
        if a == b or not a or not b:
            return
        for x, y in ((a, b), (b, a)):
            self.db.execute(
                "INSERT INTO edges(a,b,weight) VALUES(?,?,?) "
                "ON CONFLICT(a,b) DO UPDATE SET weight=weight+excluded.weight",
                (x, y, w))
        self.db.commit()

    def neighbours(self, name):
        rows = self.db.execute(
            "SELECT e.b AS name, e.weight, n.field, n.novelty, n.visits "
            "FROM edges e JOIN nodes n ON n.name=e.b WHERE e.a=?",
            (name.lower(),)).fetchall()
        return [dict(r) for r in rows]

    def node(self, name):
        r = self.db.execute("SELECT * FROM nodes WHERE name=?",
                            (name.lower(),)).fetchone()
        return dict(r) if r else None

    def visit(self, name):
        self.db.execute("UPDATE nodes SET visits=visits+1, last_used=?, "
                        "novelty=MAX(0.05, novelty*0.92) WHERE name=?",
                        (time.time(), name.lower()))
        self.db.commit()

    def random_nodes(self, field=None, limit=20):
        q = "SELECT * FROM nodes"
        args = []
        if field:
            q += " WHERE field=?"
            args.append(field)
        q += " ORDER BY RANDOM() LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.db.execute(q, args).fetchall()]

    def counts(self):
        n = self.db.execute("SELECT COUNT(*) c FROM nodes").fetchone()["c"]
        e = self.db.execute("SELECT COUNT(*) c FROM edges").fetchone()["c"]
        t = self.db.execute("SELECT COUNT(*) c FROM thoughts").fetchone()["c"]
        return {"nodes": n, "edges": e // 2, "thoughts": t}

    # ---- thoughts ----
    def save_thought(self, kind, text, score, chain):
        cur = self.db.execute(
            "INSERT INTO thoughts(ts,kind,text,score,chain) VALUES(?,?,?,?,?)",
            (time.time(), kind, text, score, json.dumps(chain)))
        self.db.commit()
        return cur.lastrowid

    def recent_thoughts(self, limit=15):
        rows = self.db.execute(
            "SELECT * FROM thoughts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["chain"] = json.loads(d["chain"] or "[]")
            out.append(d)
        return out

    # ---- state / mood ----
    def get_state(self, key, default=None):
        r = self.db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return json.loads(r["value"]) if r else default

    def set_state(self, key, value):
        self.db.execute("INSERT INTO state(key,value) VALUES(?,?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (key, json.dumps(value)))
        self.db.commit()

    # ---- agents & people ----
    def add_agent(self, name, role, field, character, api_key):
        cur = self.db.execute(
            "INSERT INTO agents(name,role,field,character,api_key) VALUES(?,?,?,?,?)",
            (name, role, field, character, api_key))
        self.db.commit()
        return cur.lastrowid

    def agent(self, agent_id):
        r = self.db.execute("SELECT * FROM agents WHERE id=?", (agent_id,)).fetchone()
        return dict(r) if r else None

    def set_character(self, agent_id, character):
        self.db.execute("UPDATE agents SET character=? WHERE id=?",
                        (character, agent_id))
        self.db.commit()

    def touch_person(self, name, d_affection=0.0, d_trust=0.0):
        self.db.execute(
            "INSERT INTO people(name,affection,trust,interactions,last_seen) "
            "VALUES(?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET "
            "affection=MIN(1,MAX(0,affection+?)), trust=MIN(1,MAX(0,trust+?)), "
            "interactions=interactions+1, last_seen=?",
            (name, 0.5 + d_affection, 0.5 + d_trust, 1, time.time(),
             d_affection, d_trust, time.time()))
        self.db.commit()
        r = self.db.execute("SELECT * FROM people WHERE name=?", (name,)).fetchone()
        return dict(r)


    # ---- graph export for the neural dashboard ----
    def graph(self, limit=220):
        nodes = [dict(r) for r in self.db.execute(
            "SELECT name, field, novelty, visits, created, last_used "
            "FROM nodes ORDER BY visits DESC, novelty DESC LIMIT ?",
            (limit,)).fetchall()]
        names = {n["name"] for n in nodes}
        edges = []
        for r in self.db.execute("SELECT a,b,weight FROM edges WHERE a<b"):
            if r["a"] in names and r["b"] in names:
                edges.append({"a": r["a"], "b": r["b"],
                              "weight": round(r["weight"], 2)})
        for n in nodes:
            n["connections"] = sum(1 for e in edges
                                   if e["a"] == n["name"] or e["b"] == n["name"])
        total_nodes = self.db.execute(
            "SELECT COUNT(*) FROM nodes").fetchone()[0]
        total_edges = self.db.execute(
            "SELECT COUNT(*) FROM edges WHERE a<b").fetchone()[0]
        return {"nodes": nodes, "edges": edges,
                "total_nodes": total_nodes, "total_edges": total_edges}

    def word_detail(self, name):
        node = self.node(name)
        if not node:
            return None
        links = sorted(self.neighbours(name), key=lambda x: -x["weight"])
        thoughts = []
        for t in self.recent_thoughts(200):
            if name.lower() in t["chain"]:
                thoughts.append({"ts": t["ts"], "kind": t["kind"],
                                 "text": t["text"][:160], "score": t["score"]})
            if len(thoughts) >= 8:
                break
        return {"word": node, "connections": links,
                "connection_count": len(links),
                "recent_thoughts_with_it": thoughts}


    # ---- episodic memory: what was seen, where, from which source ----
    def save_episode(self, source, text, words, person=None):
        cur = self.db.execute(
            "INSERT INTO episodes(ts,source,person,text,words) VALUES(?,?,?,?,?)",
            (time.time(), source, person, text[:600], json.dumps(words)))
        self.db.commit()
        return cur.lastrowid

    def recent_episodes(self, limit=30):
        rows = self.db.execute(
            "SELECT * FROM episodes ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
        return [{**dict(r), "words": json.loads(r["words"] or "[]")}
                for r in rows]

    def recall(self, query, limit=8):
        """Recall episodes matching a query: seen where, and when."""
        terms = [t for t in query.lower().split() if len(t) > 2]
        hits = []
        for r in self.db.execute(
                "SELECT * FROM episodes ORDER BY id DESC LIMIT 2000"):
            text = r["text"].lower()
            score = sum(1 for t in terms if t in text)
            if score:
                hits.append((score, {**dict(r),
                                     "words": json.loads(r["words"] or "[]")}))
        hits.sort(key=lambda x: (-x[0], -x[1]["ts"]))
        return [h[1] for h in hits[:limit]]

    def consolidate(self, limit=30):
        """Active systems consolidation: replay fragile/recent episodes
        in order, strengthen, downscale all edges .97, prune <.08,
        3 REM recombinations of distant recent items."""
        eps=list(reversed(self.recent_episodes(limit)))
        replayed=0; recent_words=[]
        for idx,e in enumerate(eps):
            ws=e.get("words") or []
            recent_words += ws
            recency=(idx+1)/max(1,len(eps))
            rc=(e.get("replays") or 0)+1
            for a,b in zip(ws,ws[1:]):
                self.link(a,b,rc*recency*.1); replayed+=1
            self.db.execute("UPDATE episodes SET fragile=0,replays=? WHERE id=?",
                            (rc,e["id"]))
        self.db.execute("UPDATE edges SET weight=weight*0.97")
        cur=self.db.execute("DELETE FROM edges WHERE weight<0.08")
        pruned=cur.rowcount; self.db.commit()
        uniq=list(dict.fromkeys(recent_words))
        rem=[]
        if len(uniq)>=4:
            for i in range(3):
                a=uniq[i % len(uniq)]; b=uniq[-(i+1)]
                if a!=b:
                    self.link(a,b,.2); rem.append([a,b])
        return {"replayed_episodes":len(eps),"replayed_links":replayed,
                "downscale":0.97,"pruned":pruned,"rem_recombinations":rem}
    def add_marker(self,thought,chain,need,outcome):
        self.db.execute("INSERT INTO somatic_markers(ts,thought,chain,need,outcome) VALUES(?,?,?,?,?)",
                        (time.time(),thought,json.dumps(chain),need,outcome)); self.db.commit()
    def marker_bias(self,words):
        rows=self.db.execute("SELECT chain,outcome FROM somatic_markers ORDER BY id DESC LIMIT 200").fetchall()
        ws=set(words); total=0.0; n=0
        for r in rows:
            chain=set(json.loads(r["chain"] or "[]"))
            if chain & ws:
                total+=r["outcome"]*len(chain&ws)/max(1,len(chain)); n+=1
        return round(max(-.2,min(.2,total/max(1,n)*.2)),3) if n else 0.0
    def episode_count(self):
        return self.db.execute("SELECT COUNT(*) c FROM episodes").fetchone()["c"]


    # ---- background work queue ----
    def add_task(self, text):
        cur = self.db.execute(
            "INSERT INTO tasks(ts,text) VALUES(?,?)", (time.time(), text))
        self.db.commit()
        return cur.lastrowid

    def next_task(self):
        row = self.db.execute(
            "SELECT * FROM tasks WHERE status='pending' ORDER BY id "
            "LIMIT 1").fetchone()
        if not row:
            return None
        self.db.execute("UPDATE tasks SET status='working' WHERE id=?",
                        (row["id"],))
        self.db.commit()
        return dict(row)

    def finish_task(self, task_id, result):
        self.db.execute(
            "UPDATE tasks SET status='done', result=?, done_ts=? WHERE id=?",
            (result, time.time(), task_id))
        self.db.commit()

    def tasks(self, limit=15):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM tasks ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()]
