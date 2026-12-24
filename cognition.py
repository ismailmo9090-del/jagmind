"""Working memory, incubation and habits (v2).

Working memory: only 4 chunks in conscious focus, decaying unless
refreshed; repeated patterns chunk into single concepts.
Incubation: unsolved problems are parked and revisited loosely
during wandering; insight arrives after distance, not force.
Habits: repeated cue->action sequences become automatic and cheap;
the workspace feels their pull as a bid bonus.
"""
import sqlite3, threading, time

CAPACITY = 4

class Cognition:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS wm(
              item TEXT PRIMARY KEY, strength REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS chunks(
              name TEXT PRIMARY KEY, parts TEXT, n REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS incubation(
              id INTEGER PRIMARY KEY AUTOINCREMENT, problem TEXT,
              parked_ts REAL, revisits INTEGER DEFAULT 0,
              status TEXT DEFAULT 'incubating', insight TEXT);
            CREATE TABLE IF NOT EXISTS habits(
              cue TEXT, action TEXT, strength REAL DEFAULT 0.1,
              n INTEGER DEFAULT 1, PRIMARY KEY(cue, action));
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    # ---------- working memory ----------
    def hold(self, items):
        """Put items in conscious focus; capacity 4, weakest falls out."""
        now = time.time()
        with self.lock, self._db() as db:
            for it in items:
                if not it:
                    continue
                db.execute("INSERT INTO wm(item,strength,ts) VALUES(?,1,?) "
                           "ON CONFLICT(item) DO UPDATE SET "
                           "strength=MIN(1,strength+0.4), ts=?",
                           (str(it)[:80], now, now))
            db.execute("UPDATE wm SET strength=strength*0.82")
            db.execute("DELETE FROM wm WHERE strength<0.12")
            rows = db.execute("SELECT item FROM wm ORDER BY strength DESC, "
                              "ts DESC").fetchall()
            for (extra,) in rows[CAPACITY:]:
                db.execute("DELETE FROM wm WHERE item=?", (extra,))
        return self.focus()

    def focus(self):
        with self._db() as db:
            rows = db.execute("SELECT item,strength FROM wm ORDER BY "
                              "strength DESC, ts DESC LIMIT ?",
                              (CAPACITY,)).fetchall()
        return [{"item": i, "strength": round(s, 2)} for i, s in rows]

    # ---------- chunking ----------
    def learn_chunk(self, a, b):
        name = f"{a}+{b}"
        with self.lock, self._db() as db:
            db.execute("INSERT INTO chunks(name,parts,n) VALUES(?,?,1) "
                       "ON CONFLICT(name) DO UPDATE SET n=n+1",
                       (name, f"{a},{b}"))
            n = db.execute("SELECT n FROM chunks WHERE name=?",
                           (name,)).fetchone()[0]
        return name if n >= 3 else None   # chunk exists after repetition

    def chunks(self, k=8):
        with self._db() as db:
            rows = db.execute("SELECT name,n FROM chunks WHERE n>=3 "
                              "ORDER BY n DESC LIMIT ?", (k,)).fetchall()
        return [{"chunk": n_, "times": int(c)} for n_, c in rows]

    # ---------- incubation ----------
    def park(self, problem):
        problem = str(problem)[:300]
        with self.lock, self._db() as db:
            exists = db.execute("SELECT id FROM incubation WHERE problem=? "
                                "AND status='incubating'",
                                (problem,)).fetchone()
            if exists:
                return exists[0]
            cur = db.execute("INSERT INTO incubation(problem,parked_ts) "
                             "VALUES(?,?)", (problem, time.time()))
            return cur.lastrowid

    def incubating(self):
        with self._db() as db:
            rows = db.execute("SELECT id,problem,revisits FROM incubation "
                              "WHERE status='incubating' ORDER BY parked_ts"
                              ).fetchall()
        return [{"id": i, "problem": p, "revisits": r} for i, p, r in rows]

    def revisit_oldest(self):
        items = self.incubating()
        if not items:
            return None
        item = items[0]
        with self.lock, self._db() as db:
            db.execute("UPDATE incubation SET revisits=revisits+1 WHERE id=?",
                       (item["id"],))
        item["revisits"] += 1
        return item

    def resolve(self, item_id, insight):
        with self.lock, self._db() as db:
            db.execute("UPDATE incubation SET status='insight', insight=? "
                       "WHERE id=?", (str(insight)[:500], item_id))

    # ---------- habits ----------
    def record_habit(self, cue, action):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO habits(cue,action,strength,n) "
                       "VALUES(?,?,0.15,1) ON CONFLICT(cue,action) "
                       "DO UPDATE SET strength=MIN(1,strength+0.12), n=n+1",
                       (cue, action))

    def habit_pull(self, cue):
        """{action: strength} the automatic system pulls toward."""
        with self._db() as db:
            rows = db.execute("SELECT action,strength FROM habits "
                              "WHERE cue=?", (cue,)).fetchall()
        return {a: round(s, 2) for a, s in rows}

    def habits(self, k=8):
        with self._db() as db:
            rows = db.execute("SELECT cue,action,strength,n FROM habits "
                              "ORDER BY strength DESC LIMIT ?",
                              (k,)).fetchall()
        return [{"cue": c, "action": a, "strength": round(s, 2), "times": n}
                for c, a, s, n in rows]

    def stats(self):
        return {"working_memory": self.focus(), "capacity": CAPACITY,
                "chunks": self.chunks(), "incubating": self.incubating(),
                "habits": self.habits()}
