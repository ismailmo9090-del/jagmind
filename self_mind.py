"""Self + identity (round 31).

Self-schema from lived episodes, resistant to counterschematic
info (Markus). Possible selves hoped/feared/expected motivate when
balanced + strategy-linked. Sociometer: self-esteem gauges
perceived relational value, personal attribution gates it (Leary).
"""
import json, sqlite3, threading, time

class SelfMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS self_schema(
              word TEXT PRIMARY KEY, support INTEGER DEFAULT 0,
              counter INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sociometer(
              id INTEGER PRIMARY KEY CHECK(id=1), state REAL DEFAULT 0.5,
              trait REAL DEFAULT 0.5);
            INSERT OR IGNORE INTO sociometer(id) VALUES(1);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def evidence(self, word, supports=True):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO self_schema VALUES(?,?,?) ON CONFLICT(word) "
                       "DO UPDATE SET support=support+?, counter=counter+?",
                       (word, 1 if supports else 0, 0 if supports else 1,
                        1 if supports else 0, 0 if supports else 1))
        return self.schema(word)

    def schema(self, word):
        with self._db() as db:
            r = db.execute("SELECT * FROM self_schema WHERE word=?", (word,)).fetchone()
        if not r:
            return {"word": word, "schematic": False, "confidence": 0}
        conf = r["support"] / (r["support"] + r["counter"] + 2)
        return {"word": word, "support": r["support"], "counter": r["counter"],
                "confidence": round(conf, 3),
                "schematic": r["support"] >= 3,
                "resistance": round(conf * r["support"] / (1 + r["support"]), 3)}

    def social_feedback(self, relational_value, personal=True, bond=0.5):
        """Sociometer needle: devaluation moves ~2x faster, personal only."""
        with self.lock, self._db() as db:
            r = db.execute("SELECT state,trait FROM sociometer WHERE id=1").fetchone()
            state, trait = r[0], r[1]
            if personal:
                delta = (relational_value - state) * bond
                if delta < 0:
                    delta *= 2
                state = max(0.0, min(1.0, state + delta * 0.4))
            trait = trait * 0.98 + state * 0.02
            state = state * 0.95 + trait * 0.05  # decay toward trait
            db.execute("UPDATE sociometer SET state=?,trait=? WHERE id=1",
                       (state, trait))
        return {"state_esteem": round(state, 3), "trait_esteem": round(trait, 3),
                "repair_pull": round(max(0.0, trait - state), 3)}

    def possible_self_bid(self, kind, vividness, plausibility, discrepancy,
                          balanced=False, strategy_linked=False):
        inverted_u = 4 * discrepancy * (1 - discrepancy)
        bid = vividness * plausibility * inverted_u
        if balanced:
            bid *= 1.3
        if strategy_linked:
            bid *= 1.25
        affect = ("dejection risk" if kind == "hoped" and discrepancy > 0.6 else
                  "agitation risk" if kind == "feared" and discrepancy < 0.3 else
                  "motivating")
        return {"kind": kind, "motivation_bid": round(min(1.0, bid), 3),
                "affect": affect}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM self_schema WHERE support>=3").fetchone()[0]
            s = db.execute("SELECT state,trait FROM sociometer WHERE id=1").fetchone()
        return {"schematic_words": n, "state_esteem": round(s[0], 3),
                "trait_esteem": round(s[1], 3)}
