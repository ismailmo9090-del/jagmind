"""Play + development (round 8).

Play is low-cost counterfactual simulation (Gopnik & Walker):
hold a pretend model, intervene, read consequences. What selects
play is learning progress, not novelty (Oudeyer): mastered bores,
unlearnable frustrates, intermediate attracts -- the inverted U
falls out of the signal. Development is a per-region competence
profile (decalage), never an age gate or global stage switch;
stage words are post-hoc readouts. Hypothetical links are
quarantined until real experience confirms them.
"""
import json, random, sqlite3, threading, time

class PlayDevelopment:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.rng = random.Random()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS competence(
              region TEXT PRIMARY KEY, ema_error REAL DEFAULT 0.8,
              ema_prev REAL DEFAULT 0.8, visits INTEGER DEFAULT 0,
              plasticity REAL DEFAULT 1.0, updated REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS play_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, region TEXT,
              intervention TEXT, rollout TEXT, coherence REAL,
              learning_progress REAL, promoted INTEGER DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def observe_error(self, region, error):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM competence WHERE region=?",
                           (region,)).fetchone()
            if r is None:
                db.execute("INSERT INTO competence(region,ema_error,ema_prev,"
                           "visits,updated) VALUES(?,?,?,1,?)",
                           (region, error, error, time.time()))
            else:
                prev = r["ema_error"]
                ema = prev * 0.85 + error * 0.15
                # plasticity: high when new, decays with consolidation,
                # a large real surprise reopens the sensitive period
                plast = r["plasticity"]
                plast = min(1.0, plast * 0.995 + (0.3 if error > 0.85 else 0))
                db.execute("UPDATE competence SET ema_error=?,ema_prev=?,"
                           "visits=visits+1,plasticity=?,updated=? WHERE region=?",
                           (ema, prev, plast, time.time(), region))

    def regions(self):
        with self._db() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM competence")]
        for r in rows:
            r["learning_progress"] = round(r["ema_prev"] - r["ema_error"], 4)
            r["competence"] = round(1 - r["ema_error"], 3)
            # post-hoc label only; behaviour never reads it
            c, v = r["competence"], r["visits"]
            r["stage_like"] = ("formal-like" if c > 0.75 and v > 60 else
                               "concrete-like" if c > 0.55 and v > 25 else
                               "symbolic-like" if v > 8 else "sensorimotor-like")
            r["rollout_depth"] = 1 + int(c * 4)
        return sorted(rows, key=lambda r: -r["learning_progress"])

    def play_drive(self):
        regs = self.regions()
        if not regs:
            return 0.5
        best = regs[0]
        lp = max(0.0, best["learning_progress"])
        return round(min(1.0, 0.35 + lp * 6), 3)

    def play(self, store, predictor):
        regs = self.regions()
        region = regs[0]["region"] if regs else "general"
        depth = regs[0]["rollout_depth"] if regs else 2
        nodes = store.random_nodes(field=None if region == "general" else region,
                                   limit=30) or store.random_nodes(limit=30)
        if len(nodes) < 3:
            return {"kind": "play", "thought": "Too little lived material to play with yet."}
        a, b = self.rng.sample(nodes, 2)
        # intervention: pretend a is b (symbolic substitution), roll out
        rollout, cur, probs = [a["name"]], b["name"], []
        for _ in range(depth):
            nxt = predictor.predict_next(cur, 3)
            if not nxt:
                break
            cur, p = nxt[0]
            rollout.append(cur); probs.append(p)
        coherence = round(sum(probs) / len(probs), 3) if probs else 0.0
        lp = regs[0]["learning_progress"] if regs else 0.0
        intervention = {"pretend": f"{a['name']} is {b['name']}",
                        "hypothetical_link": [a["name"], rollout[-1]]}
        with self.lock, self._db() as db:
            db.execute("INSERT INTO play_episodes(ts,region,intervention,"
                       "rollout,coherence,learning_progress) VALUES(?,?,?,?,?,?)",
                       (time.time(), region, json.dumps(intervention),
                        json.dumps(rollout), coherence, lp))
        thought = (f"Playing in '{region}': pretending {a['name']} is "
                   f"{b['name']}, rolling out {' -> '.join(rollout)} "
                   f"(coherence {coherence}). Hypothetical only; real "
                   f"memory untouched until life confirms it.")
        return {"kind": "play", "thought": thought, "region": region,
                "rollout": rollout, "coherence": coherence,
                "hypothetical_link": intervention["hypothetical_link"]}

    def promote_confirmed(self, store):
        """A play link enters the real graph only if a real episode
        later contains both ends."""
        promoted = 0
        eps_words = []
        for e in store.recent_episodes(200):
            w = json.loads(e["words"]) if isinstance(e["words"], str) else []
            eps_words.append(set(w))
        with self.lock, self._db() as db:
            rows = db.execute("SELECT id,intervention FROM play_episodes "
                              "WHERE promoted=0").fetchall()
            for r in rows:
                link = json.loads(r["intervention"])["hypothetical_link"]
                if any(set(link) <= w for w in eps_words):
                    store.link(link[0], link[1], 0.4)
                    db.execute("UPDATE play_episodes SET promoted=1 WHERE id=?",
                               (r["id"],))
                    promoted += 1
        return promoted

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM play_episodes").fetchone()[0]
            p = db.execute("SELECT COUNT(*) FROM play_episodes WHERE promoted=1").fetchone()[0]
        return {"play_episodes": n, "promoted_links": p,
                "regions": self.regions()[:6]}
