"""Learning science: per-item retention prediction + study scheduling.

Per-item power-law forgetting curve in log space: z = u - exp(v)*log1p(dt)
+ w_tap*cos(enc_process, test_process) + w_ctx*ctx_match, R = sigmoid(z).
u/v start at the neutral origin (honest ignorance, R=0.5 at dt=0 before
evidence); no imported scheduler constants. Study-event features
(retrieval success/failure, restudy, generation, elaboration, dual coding
as min(verbal,visual), interleave switch x similarity/variability,
feedback information x delay x error, worked example x expertise x
intrinsic load, load interaction, spacing x retrieval) are credited
causally from the NEXT recall outcome via one-step backprop through the
stability deposit. Desirable-difficulty gate: deposit = (w.phi)*(1-R),
so massed restudy at R~1 deposits ~0 and hard successful retrieval
deposits most — but only once w is earned from lived outcomes; every
weight zero-start and can go negative (module can learn interleaving,
feedback delay, or worked examples hurt here). Due dates invert the
curve to a caller-chosen target retention; intervals expand only if u
actually grows. Session planner respects a caller load budget and
orders interleave-vs-block by the learned sign. Fluency/JOL debiasing
learned from confident-but-forgotten episodes. No felt-experience claim.
"""
import json, math, sqlite3, threading, time

FEATS = ("retrieval_y", "retrieval_fail", "restudy", "generation",
         "elaboration", "dual", "switch", "switch_x_sim",
         "switch_x_withinvar", "fb_info", "fb_x_logdelay", "fb_x_err",
         "worked", "worked_x_exp", "worked_x_intr", "intrinsic",
         "extraneous", "intr_x_extr", "spacing_x_retrieval")

def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))

def _cos(a, b):
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(x * x for x in a[:n]))
    nb = math.sqrt(sum(x * x for x in b[:n]))
    return dot / (na * nb) if na and nb else 0.0

class StudyMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS stud_item(item TEXT PRIMARY KEY,
              cat TEXT, u REAL DEFAULT 0, v REAL DEFAULT 0,
              n INT DEFAULT 0, lapses INT DEFAULT 0, last_t REAL,
              enc TEXT DEFAULT '[]', pending TEXT DEFAULT '{}',
              prev_jol REAL, prev_flu REAL DEFAULT 0,
              load_i REAL DEFAULT 0, load_e REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS stud_w(feat TEXT PRIMARY KEY,
              w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS stud_ep(id INTEGER PRIMARY KEY
              AUTOINCREMENT, item TEXT, t REAL, dt REAL, pred REAL,
              y REAL, brier REAL);
            CREATE TABLE IF NOT EXISTS stud_state(id INT PRIMARY KEY
              CHECK(id=1), n INT DEFAULT 0, brier REAL DEFAULT 0);
            INSERT OR IGNORE INTO stud_state(id) VALUES(1);
            """)
            for f in FEATS + ("w_tap", "w_ctx", "jol_bias", "jol_flu"):
                db.execute("INSERT OR IGNORE INTO stud_w(feat) VALUES(?)",
                           (f,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _w(self, db, feat):
        r = db.execute("SELECT w FROM stud_w WHERE feat=?", (feat,)).fetchone()
        return r[0] if r else 0.0

    def _learn_w(self, db, feat, delta):
        db.execute("UPDATE stud_w SET w=w+?,n=n+1 WHERE feat=?",
                   (delta, feat))

    def _item(self, db, item):
        r = db.execute("SELECT * FROM stud_item WHERE item=?",
                       (str(item),)).fetchone()
        if r is None:
            raise KeyError(f"unknown item {item!r}")
        return dict(r)

    def encode(self, item, cat="default", process=(), intrinsic=0.0,
               extraneous=0.0, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            db.execute("INSERT INTO stud_item(item,cat,last_t,enc,load_i,"
                       "load_e) VALUES(?,?,?,?,?,?) ON CONFLICT(item) "
                       "DO UPDATE SET cat=excluded.cat,load_i=excluded.load_i,"
                       "load_e=excluded.load_e",
                       (str(item), str(cat), now, json.dumps(list(process)),
                        intrinsic, extraneous))
        return self.get(item)

    def _predict_R(self, db, it, now, process, ctx_match):
        dt = max(0.0, now - (it["last_t"] if it["last_t"] is not None else now))
        tap = _cos(json.loads(it["enc"] or "[]"), list(process)) \
            if process else 0.0
        z = it["u"] - math.exp(it["v"]) * math.log1p(dt) \
            + self._w(db, "w_tap") * tap + self._w(db, "w_ctx") * ctx_match
        return _sig(z), dt, tap

    def predict(self, item, now=None, process=(), ctx_match=0.0):
        now = time.time() if now is None else now
        with self._db() as db:
            it = self._item(db, item)
            R, dt, tap = self._predict_R(db, it, now, process, ctx_match)
            half = math.expm1(it["u"] / math.exp(it["v"])) \
                if it["u"] > 0 else 0.0
            return {"item": str(item), "R": round(R, 4), "dt": round(dt, 4),
                    "u": round(it["u"], 4), "v": round(it["v"], 4),
                    "half_life": round(half, 4), "tap": round(tap, 4)}

    def observe(self, item, y, now=None, retrieval=0, generation=0,
                elaboration=0, verbal=0, visual=0, switch=0, between_sim=0,
                within_var=0, fb_info=0, fb_delay=0, worked=0, expertise=0,
                intrinsic=0, extraneous=0, process=None, ctx_match=0.0,
                jol=None, fluency=0):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            it = self._item(db, item)
            R, dt, tap = self._predict_R(
                db, it, now, process if process is not None else (),
                ctx_match)
            err = y - R
            eta = 1.0 / (1 + math.log1p(it["n"] + 1))
            u = it["u"] + eta * err
            v = it["v"] + eta * err * (-math.exp(it["v"]) * math.log1p(dt))
            v = max(-1.0, min(3.0, v))
            self._learn_w(db, "w_tap", eta * err * tap)
            self._learn_w(db, "w_ctx", eta * err * ctx_match)
            # causal credit for previous study event
            pending = json.loads(it["pending"] or "{}")
            for feat, g in pending.items():
                self._learn_w(db, feat, eta * err * g)
            # JOL / fluency debiasing from previous judgement
            if it["prev_jol"] is not None:
                pred_bias = self._w(db, "jol_bias") \
                    + self._w(db, "jol_flu") * it["prev_flu"]
                e = (it["prev_jol"] - pred_bias) - y
                self._learn_w(db, "jol_bias", eta * e)
                self._learn_w(db, "jol_flu", eta * e * it["prev_flu"])
            phi = {
                "retrieval_y": retrieval * y,
                "retrieval_fail": retrieval * (1 - y),
                "restudy": 1 - retrieval,
                "generation": generation, "elaboration": elaboration,
                "dual": min(verbal, visual), "switch": switch,
                "switch_x_sim": switch * between_sim,
                "switch_x_withinvar": switch * within_var,
                "fb_info": fb_info,
                "fb_x_logdelay": fb_info * math.log1p(fb_delay),
                "fb_x_err": fb_info * (1 - y),
                "worked": worked, "worked_x_exp": worked * expertise,
                "worked_x_intr": worked * intrinsic,
                "intrinsic": intrinsic, "extraneous": extraneous,
                "intr_x_extr": intrinsic * extraneous,
                "spacing_x_retrieval": retrieval * math.log1p(dt),
            }
            deposit = max(-2.0, min(2.0, sum(self._w(db, f) * phi[f] for f in FEATS) * (1 - R)))
            u += deposit
            new_pending = {f: (1 - R) * phi[f] for f in FEATS if phi[f]}
            db.execute("UPDATE stud_item SET u=?,v=?,n=n+1,lapses=lapses+?,"
                       "last_t=?,enc=?,pending=?,prev_jol=?,prev_flu=?,"
                       "load_i=?,load_e=? WHERE item=?",
                       (u, v, int(y < 0.5), now,
                        json.dumps(list(process)) if process is not None
                        else it["enc"],
                        json.dumps(new_pending), jol, fluency,
                        intrinsic, extraneous, str(item)))
            db.execute("INSERT INTO stud_ep(item,t,dt,pred,y,brier) "
                       "VALUES(?,?,?,?,?,?)",
                       (str(item), now, dt, R, y, (y - R) ** 2))
            st = db.execute("SELECT * FROM stud_state WHERE id=1").fetchone()
            db.execute("UPDATE stud_state SET n=n+1,brier=? WHERE id=1",
                       (st["brier"] + ((y - R) ** 2 - st["brier"])
                        / (st["n"] + 1),))
            return {"item": str(item), "pred": round(R, 4), "y": y,
                    "deposit": round(deposit, 4), "u": round(u, 4),
                    "v": round(v, 4)}

    def due(self, item, target_R, now=None, process=()):
        now = time.time() if now is None else now
        with self._db() as db:
            it = self._item(db, item)
            tap = _cos(json.loads(it["enc"] or "[]"), list(process)) \
                if process else 0.0
            logit = math.log(target_R / (1 - target_R))
            log_dt = (it["u"] + self._w(db, "w_tap") * tap - logit) \
                / math.exp(it["v"])
            interval = math.expm1(max(0.0, log_dt))
            due_t = (it["last_t"] if it["last_t"] is not None else now) + interval
            return {"item": str(item), "interval": round(interval, 4),
                    "due_t": round(due_t, 4), "overdue": now >= due_t}

    def plan(self, now=None, target_R=0.8, load_budget=99, sim=0.0):
        now = time.time() if now is None else now
        with self._db() as db:
            items = [dict(r) for r in db.execute("SELECT * FROM stud_item")]
            scored = []
            for it in items:
                R, dt, tap = self._predict_R(db, it, now, (), 0.0)
                if R <= target_R:
                    scored.append((R, it))
            scored.sort(key=lambda s: (s[0], s[1]["item"]))
            chosen, load = [], 0.0
            for R, it in scored:
                cost = it["load_i"] + it["load_e"]
                if load + cost <= load_budget:
                    chosen.append(it)
                    load += cost
            m = self._w(db, "switch") + self._w(db, "switch_x_sim") * sim
            if m > 0:
                ordered, pool = [], list(chosen)
                last_cat = None
                while pool:
                    nxt = next((it for it in pool
                                if it["cat"] != last_cat), pool[0])
                    ordered.append(nxt)
                    pool.remove(nxt)
                    last_cat = nxt["cat"]
                chosen = ordered
            elif m < 0:
                chosen.sort(key=lambda it: (it["cat"], it["item"]))
            return [it["item"] for it in chosen]

    def guidance(self, expertise=0.0, intrinsic=0.0, fb_delay=0.0):
        with self._db() as db:
            return {"worked": round(self._w(db, "worked")
                                    + self._w(db, "worked_x_exp") * expertise
                                    + self._w(db, "worked_x_intr")
                                    * intrinsic, 4),
                    "fb_delay_slope": round(
                        self._w(db, "fb_x_logdelay"), 4)}

    def debias_jol(self, jol, fluency):
        with self._db() as db:
            return round(jol - (self._w(db, "jol_bias")
                                + self._w(db, "jol_flu") * fluency), 4)

    def get(self, item):
        with self._db() as db:
            it = self._item(db, item)
            return {"item": it["item"], "cat": it["cat"],
                    "u": round(it["u"], 4), "v": round(it["v"], 4),
                    "n": it["n"], "lapses": it["lapses"]}

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return {"items": q("SELECT COUNT(*) FROM stud_item"),
                    "episodes": q("SELECT COUNT(*) FROM stud_ep"),
                    "mean_brier": round(q(
                        "SELECT brier FROM stud_state"), 4),
                    "mean_u": round(q("SELECT AVG(u) FROM stud_item"), 4),
                    "mean_v": round(q("SELECT AVG(v) FROM stud_item"), 4),
                    "weights": {r["feat"]: round(r["w"], 4) for r in
                                db.execute("SELECT * FROM stud_w")}}
