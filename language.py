"""Language from usage (round 18).

Statistical learning segments by transitional probability (Saffran).
Grammar is constructions: form-meaning pairings induced from usage,
item-based first, abstracting with type frequency (Goldberg,
Tomasello). Conversation is joint action: contributions ground into
partner-specific common ground and conceptual pacts (Clark).
Code-switching is structured: a frame language carries grammar,
the other inserts content (Myers-Scotton). No templates seeded:
schemas are induced from heard utterances only.
"""
import json, sqlite3, threading, time
from collections import Counter

class LanguageMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS utterances(
              id INTEGER PRIMARY KEY AUTOINCREMENT, partner TEXT,
              tokens TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS constructions(
              pattern TEXT PRIMARY KEY, token_freq INTEGER DEFAULT 0,
              fillers TEXT DEFAULT '{}', entrenchment REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pacts(
              partner TEXT, referent TEXT, expression TEXT,
              strength REAL DEFAULT 0.5, PRIMARY KEY(partner,referent));
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def hear(self, partner, text):
        tokens = [t.strip(".,!?").lower() for t in text.split() if t.strip()]
        with self.lock, self._db() as db:
            db.execute("INSERT INTO utterances(partner,tokens,ts) VALUES(?,?,?)",
                       (partner, json.dumps(tokens), time.time()))
            # construction induction: align with past utterances,
            # varying position becomes a slot
            past = [json.loads(r[0]) for r in db.execute(
                "SELECT tokens FROM utterances WHERE id != "
                "(SELECT MAX(id) FROM utterances) ORDER BY id DESC LIMIT 200")]
            induced = []
            for old in past:
                if len(old) != len(tokens) or len(tokens) < 3:
                    continue
                diff = [i for i in range(len(tokens)) if old[i] != tokens[i]]
                if len(diff) == 1:
                    i = diff[0]
                    pattern = tokens[:i] + ["<slot>"] + tokens[i+1:]
                    key = " ".join(pattern)
                    r = db.execute("SELECT fillers,token_freq FROM constructions "
                                   "WHERE pattern=?", (key,)).fetchone()
                    fillers = json.loads(r[0]) if r else {}
                    for f in (old[i], tokens[i]):
                        fillers[f] = fillers.get(f, 0) + 1
                    tf = (r[1] + 1) if r else 1
                    entr = min(1.0, tf / 10.0)
                    db.execute("INSERT INTO constructions VALUES(?,?,?,?) "
                               "ON CONFLICT(pattern) DO UPDATE SET "
                               "token_freq=?, fillers=?, entrenchment=?",
                               (key, tf, json.dumps(fillers), entr,
                                tf, json.dumps(fillers), entr))
                    induced.append(key)
        return {"tokens": tokens, "constructions_touched": list(dict.fromkeys(induced))}

    def constructions(self):
        with self._db() as db:
            rows = db.execute("SELECT * FROM constructions ORDER BY "
                              "entrenchment DESC").fetchall()
        out = []
        for r in rows:
            fillers = json.loads(r["fillers"])
            out.append({"pattern": r["pattern"], "token_freq": r["token_freq"],
                        "type_freq": len(fillers), "fillers": fillers,
                        "productive": len(fillers) >= 3,
                        "entrenchment": round(r["entrenchment"], 3)})
        return out

    def can_fill(self, pattern, novel_filler):
        for c in self.constructions():
            if c["pattern"] == pattern:
                # conservative early, productive after type frequency
                return c["productive"]
        return False

    def ground_pact(self, partner, referent, expression, accepted=True):
        with self.lock, self._db() as db:
            delta = 0.2 if accepted else -0.2
            db.execute("INSERT INTO pacts VALUES(?,?,?,?) ON CONFLICT(partner,referent) "
                       "DO UPDATE SET expression=excluded.expression, "
                       "strength=MAX(0,MIN(1,strength+?))",
                       (partner, referent, expression, 0.5 + delta, delta))
        return self.word_for(partner, referent)

    def word_for(self, partner, referent):
        """Audience design: partner-specific entrained term, else None
        (caller must describe fully and ground it)."""
        with self._db() as db:
            r = db.execute("SELECT expression,strength FROM pacts WHERE "
                           "partner=? AND referent=?", (partner, referent)).fetchone()
        if r and r["strength"] > 0.4:
            return {"expression": r["expression"], "pact_strength": round(r["strength"], 2),
                    "form": "short, entrained"}
        return {"expression": None, "form": "full description needed; not in common ground"}

    def stats(self):
        with self._db() as db:
            u = db.execute("SELECT COUNT(*) FROM utterances").fetchone()[0]
        return {"utterances_heard": u, "constructions": self.constructions()[:5]}
