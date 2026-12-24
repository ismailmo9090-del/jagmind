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
"""

class Store:
    def __init__(self, path=DB_PATH):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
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
        self.db.execute("UPDATE nodes SET visits=visits+1, "
                        "novelty=MAX(0.05, novelty*0.92) WHERE name=?",
                        (name.lower(),))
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
