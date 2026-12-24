"""Cognitive flexibility / set shifting: task-set inertia, backward
inhibition, asymmetric + residual + mixing costs, learned context x
task readiness/stability (2-D), hierarchical rules, perseveration.

Functional analogue. Tasks are opaque IDs + numeric vectors; magnitudes
(strength, inhibition, pair cost, readiness, stability, cue reliability,
mixing coefficient) are learned from lived observe() outcomes. Numeric
constants are weak scale priors shrunk/overwritten by data. No templates,
keywords, or presets."""
import json, math, sqlite3, threading

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def _cos(a, b):
    n = min(len(a), len(b)); a, b = a[:n], b[:n]
    d = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(x * x for x in b))
    return _clip(sum(x * y for x, y in zip(a, b)) / d, -1, 1) if d else 0.0

class FlexibilityMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS flex_task(task TEXT PRIMARY KEY,
              vec TEXT, parent TEXT, level INTEGER DEFAULT 0, n INTEGER DEFAULT 0,
              strength REAL DEFAULT 0, activation REAL DEFAULT 0,
              inhibition REAL DEFAULT 0, support REAL DEFAULT 0,
              base_lat REAL DEFAULT 1.0, persev INTEGER DEFAULT 0,
              neg_streak INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS flex_pair(a TEXT, b TEXT,
              n INTEGER DEFAULT 0, cost_ema REAL DEFAULT 0, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS flex_ctx(ctx TEXT, task TEXT,
              n INTEGER DEFAULT 0, readiness REAL DEFAULT 0.25,
              stability REAL DEFAULT 0.25, cue_rel REAL DEFAULT 0.5,
              PRIMARY KEY(ctx,task));
            CREATE TABLE IF NOT EXISTS flex_state(id INTEGER PRIMARY KEY
              CHECK(id=1), prev TEXT, prev2 TEXT, run_len INTEGER DEFAULT 0,
              events INTEGER DEFAULT 0, mix_coef REAL DEFAULT 0.08);
            INSERT OR IGNORE INTO flex_state(id) VALUES(1);""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def register(self, task, vec, parent=None, level=0):
        with self.lock, self._db() as db:
            db.execute("""INSERT INTO flex_task(task,vec,parent,level)
              VALUES(?,?,?,?) ON CONFLICT(task) DO UPDATE SET
              vec=excluded.vec,parent=excluded.parent,level=excluded.level""",
              (task, json.dumps([float(x) for x in vec]), parent, int(level)))

    def _task(self, db, task):
        r = db.execute("SELECT * FROM flex_task WHERE task=?", (task,)).fetchone()
        if r is None: raise KeyError(f"unregistered task {task!r}")
        d = dict(r); d["vec"] = json.loads(d["vec"] or "[]"); return d

    def _ctx(self, db, ctx, task):
        r = db.execute("SELECT * FROM flex_ctx WHERE ctx=? AND task=?",
                       (ctx, task)).fetchone()
        d = dict(r) if r else {"n": 0, "readiness": 0.25,
                               "stability": 0.25, "cue_rel": 0.5}
        w = d["n"] / (d["n"] + 2.0)
        for k, p in (("readiness", .25), ("stability", .25), ("cue_rel", .5)):
            d[k] = w * d[k] + (1 - w) * p
        return d

    def predict(self, task, context="*", prep=0.0, n_alternatives=0):
        with self.lock, self._db() as db:
            t = self._task(db, task)
            st = dict(db.execute("SELECT * FROM flex_state WHERE id=1").fetchone())
            prev = self._task(db, st["prev"]) if st["prev"] else None
            cx = self._ctx(db, context, task)
            others = [dict(r) for r in db.execute(
                "SELECT strength FROM flex_task WHERE task!=?", (task,))]
            pair = db.execute("SELECT * FROM flex_pair WHERE a=? AND b=?",
                              (st["prev"], task)).fetchone()
        switch = prev is not None and prev["task"] != task
        overlap = max(0.0, _cos(prev["vec"], t["vec"])) if prev else 0.0
        dist = (1 - overlap) if switch else 0.0
        if switch and prev["parent"] and prev["parent"] == t["parent"]:
            dist *= 0.7
        if switch:
            dist += 0.15 * abs(t["level"] - prev["level"])
        inertia = prev["activation"] * overlap if switch else 0.0
        learned = (pair["n"] / (pair["n"] + 4.0) * pair["cost_ema"]
                   if pair else 0.0)
        proactive = _clip(prep) * cx["readiness"] * cx["cue_rel"]
        eff_inhib = t["inhibition"] * (1 - 0.8 * cx["readiness"])
        residual = 0.25 * dist + eff_inhib + 0.5 * learned if switch else 0.0
        reducible = (0.5 * dist + 0.25 * inertia) if switch else 0.0
        switch_cost = ((residual + reducible *
                        math.exp(-_clip(prep) - 2 * proactive))
                       * (1 - 0.5 * cx["readiness"])) if switch else 0.0
        mean_other = (sum(o["strength"] for o in others) / len(others)
                      if others else 0.0)
        mixing = (max(st["mix_coef"], 0.01) * math.log1p(max(0, n_alternatives))
                  * (0.6 + 0.4 * mean_other) * (1 - 0.25 * cx["stability"]))
        return {"task": task, "is_switch": switch, "base": round(t["base_lat"], 4),
                "switch_cost": round(switch_cost, 4),
                "residual": round(residual * (1 - .5 * cx["readiness"]), 4),
                "mixing_cost": round(mixing, 4), "inertia": round(inertia, 4),
                "inhibition": round(eff_inhib, 4),
                "readiness": round(cx["readiness"], 4),
                "stability": round(cx["stability"], 4),
                "proactive": round(proactive, 4),
                "reactive_need": round(residual, 4),
                "stay_pull": round(t["support"], 4),
                "total": round(t["base_lat"] + switch_cost + mixing, 4)}

    def observe(self, task, context="*", prep=0.0, n_alternatives=0,
                latency=1.0, error=0, feedback=0, conflict=0.0):
        pred = self.predict(task, context, prep, n_alternatives)
        with self.lock, self._db() as db:
            st = dict(db.execute("SELECT * FROM flex_state WHERE id=1").fetchone())
            cur, prev_id = self._task(db, task), st["prev"]
            prev = self._task(db, prev_id) if prev_id else None
            switch = prev is not None and prev_id != task
            db.execute("UPDATE flex_task SET activation=activation*0.6,"
                       " inhibition=inhibition*0.55")
            if switch:
                ov = max(0.0, _cos(prev["vec"], cur["vec"]))
                db.execute("UPDATE flex_task SET inhibition=inhibition+? "
                           "WHERE task=?", (0.35 * prev["strength"] * ov, prev_id))
                excess = max(0.0, latency - cur["base_lat"])
                db.execute("""INSERT INTO flex_pair(a,b,n,cost_ema) VALUES(?,?,1,?)
                  ON CONFLICT(a,b) DO UPDATE SET n=n+1,
                  cost_ema=cost_ema+0.3*(excluded.cost_ema-cost_ema)""",
                  (prev_id, task, excess))
            for o in db.execute("SELECT * FROM flex_task WHERE task!=?", (task,)):
                o = dict(o)
                if o["strength"] > cur["strength"]:
                    ov = max(0.0, _cos(json.loads(o["vec"]), cur["vec"]))
                    db.execute("UPDATE flex_task SET inhibition=inhibition+? "
                               "WHERE task=?",
                               (0.6 * (o["strength"] - cur["strength"]) * ov,
                                o["task"]))
            persev = bool(feedback < 0 and not switch and st["run_len"] >= 3
                          and cur["support"] > 0.3)
            support = cur["support"]
            neg_streak = cur["neg_streak"]
            if feedback > 0:
                support += 0.25 * (1 - support); neg_streak = 0
            elif feedback < 0:
                # repeated negative feedback signals a rule change:
                # letting-go accelerates (change-point), strong sets
                # still resist the first few failures (perseveration)
                neg_streak += 1
                support = max(0.0, support - 0.22 / (0.4 + cur["strength"])
                              * (1 + 0.35 * neg_streak))
            strength = cur["strength"] + 0.18 * ((1 - error) - cur["strength"])
            lr = 0.3 if (not switch and not n_alternatives) else 0.05
            base = cur["base_lat"] + lr * (latency - cur["base_lat"])
            db.execute("""UPDATE flex_task SET n=n+1,activation=1,strength=?,
              support=?,base_lat=?,persev=persev+?,neg_streak=? WHERE task=?""",
              (strength, support, base, int(persev), neg_streak, task))
            cx = db.execute("SELECT * FROM flex_ctx WHERE ctx=? AND task=?",
                            (context, task)).fetchone()
            cx = dict(cx) if cx else {"n": 0, "readiness": .25,
                                      "stability": .25, "cue_rel": .5}
            cx["readiness"] += 0.25 * ((1.0 if switch else 0.0) - cx["readiness"])
            cx["stability"] += 0.25 * (_clip(conflict) - cx["stability"])
            if prep > 0: cx["cue_rel"] += 0.25 * ((1 - error) - cx["cue_rel"])
            db.execute("""INSERT INTO flex_ctx VALUES(?,?,?,?,?,?)
              ON CONFLICT(ctx,task) DO UPDATE SET n=n+1,
              readiness=excluded.readiness,stability=excluded.stability,
              cue_rel=excluded.cue_rel""",
              (context, task, 1, cx["readiness"], cx["stability"], cx["cue_rel"]))
            mix = st["mix_coef"]
            if not switch and n_alternatives:
                tgt = _clip(max(0.0, latency - cur["base_lat"])
                            / math.log1p(n_alternatives), 0.0, 2.0)
                mix += 0.3 * (tgt - mix)
            db.execute("""UPDATE flex_state SET prev2=?,prev=?,run_len=?,
              events=events+1,mix_coef=? WHERE id=1""",
              (prev_id, task, 1 if switch else st["run_len"] + 1, mix))
        return {**pred, "perseverative": persev}

    def choose(self, candidates, context="*", prep=0.0, n_alternatives=0):
        best, scores = None, {}
        with self.lock, self._db() as db:
            rows = {c: self._task(db, c) for c in candidates}
        for c in candidates:
            p, r = self.predict(c, context, prep, n_alternatives), rows[c]
            scores[c] = round(2 * r["support"]
                              + 0.3 * r["activation"] * r["support"]
                              - 0.15 * r["neg_streak"]
                              - p["inhibition"] - p["switch_cost"]
                              - p["mixing_cost"]
                              + 0.7 / math.sqrt(1 + r["n"]), 4)
            if best is None or scores[c] > scores[best]: best = c
        return {"choice": best, "scores": scores}

    def stats(self):
        with self.lock, self._db() as db:
            st = dict(db.execute("SELECT * FROM flex_state WHERE id=1").fetchone())
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return {"tasks": q("SELECT COUNT(*) FROM flex_task"),
                    "events": st["events"], "current": st["prev"],
                    "previous": st["prev2"], "run_len": st["run_len"],
                    "pairs_learned": q("SELECT COUNT(*) FROM flex_pair"),
                    "mean_pair_cost": round(q(
                        "SELECT AVG(cost_ema) FROM flex_pair"), 4),
                    "mean_readiness": round(q(
                        "SELECT AVG(readiness) FROM flex_ctx"), 4),
                    "mean_stability": round(q(
                        "SELECT AVG(stability) FROM flex_ctx"), 4),
                    "perseverative_errors": q(
                        "SELECT SUM(persev) FROM flex_task"),
                    "mix_coef": round(st["mix_coef"], 4)}
