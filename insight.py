"""Insight / representational restructuring (Round 133).

Functional analogue; numeric signatures only, no felt-aha claim.
Impasse is a graded learned signal (repeat rate, progress slope,
criterion failure = required rate - achieved rate, fixation), not a
hard gate. Two fixation stores: element->role dominance (functional
fixedness, attentional gating) and operator pull from prior successes
(Einstellung), both learned and extinguished by counter-evidence.
Restructuring operators: re-encode, elaborate, relax constraint
(cost ~ strength x scope), decompose chunk (cost ~ cohesion), with
learned breakthrough probabilities and transfer. Incubation benefit
is an interaction: fixation at park x delay decay x context change x
(1-filler load) x preparation -- never delay alone. Warmth = progress
closeness; suddenness = jump/(prior slope+eps) + edit distance.
Insight accuracy calibration learned from verified outcomes; false
insights pull calibration down; abstention when calibrated P low.
"""
import json, math, sqlite3, threading, time

def _clip(x, lo, hi): return max(lo, min(hi, x))
def _sigmoid(x): return 1 / (1 + math.exp(-max(-30, min(30, x))))

class InsightMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS ins_problem(problem TEXT PRIMARY KEY, dist REAL DEFAULT 1,
              moves_left REAL DEFAULT 10, prep_attempts INT DEFAULT 0, warmth REAL DEFAULT 0,
              warmth_slope REAL DEFAULT 0, progress_rate REAL DEFAULT 0, n INT DEFAULT 0,
              last_op TEXT, repeat_run INT DEFAULT 0, solved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS ins_role(elem TEXT, role TEXT, n INT DEFAULT 0,
              succ INT DEFAULT 0, strength REAL DEFAULT 0, PRIMARY KEY(elem,role));
            CREATE TABLE IF NOT EXISTS ins_operator(op TEXT PRIMARY KEY, n INT DEFAULT 0,
              succ INT DEFAULT 0, strength REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS ins_constraint(problem TEXT, cid TEXT, scope REAL,
              strength REAL, relaxed INT DEFAULT 0, PRIMARY KEY(problem,cid));
            CREATE TABLE IF NOT EXISTS ins_chunk(problem TEXT, chunk TEXT, cohesion REAL,
              decomposed INT DEFAULT 0, PRIMARY KEY(problem,chunk));
            CREATE TABLE IF NOT EXISTS ins_attempt(id INTEGER PRIMARY KEY AUTOINCREMENT,
              problem TEXT, op TEXT, dist_before REAL, dist_after REAL, outcome REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS ins_cue(problem TEXT, cue TEXT, activation REAL DEFAULT 0,
              PRIMARY KEY(problem,cue));
            CREATE TABLE IF NOT EXISTS ins_rep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              problem TEXT, parent INT, op_type TEXT, target TEXT, edit_dist REAL, outcome TEXT);
            CREATE TABLE IF NOT EXISTS ins_park(problem TEXT PRIMARY KEY, park_ts REAL,
              ctx TEXT, load REAL, fixation_at_park REAL, prep_len INT);
            CREATE TABLE IF NOT EXISTS ins_solution(id INTEGER PRIMARY KEY AUTOINCREMENT,
              problem TEXT, suddenness REAL, edit_dist REAL, warmth_jump REAL, correct INT);
            CREATE TABLE IF NOT EXISTS ins_transfer(kind TEXT, sig TEXT, n INT DEFAULT 0,
              succ INT DEFAULT 0, PRIMARY KEY(kind,sig));
            CREATE TABLE IF NOT EXISTS ins_w(key TEXT PRIMARY KEY, val REAL DEFAULT 0, n INT DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _problem(self, c, problem):
        c.execute("INSERT OR IGNORE INTO ins_problem(problem) VALUES(?)", (problem,))
        return dict(c.execute("SELECT * FROM ins_problem WHERE problem=?", (problem,)).fetchone())
    def _w(self, c, key):
        r = c.execute("SELECT val FROM ins_w WHERE key=?", (key,)).fetchone()
        return r["val"] if r else 0.0
    def _learn(self, c, key, target, feature, lr=0.3):
        if feature == 0: return
        r = c.execute("SELECT val,n FROM ins_w WHERE key=?", (key,)).fetchone()
        v, n = (r["val"], r["n"]) if r else (0.0, 0)
        err = target - v * feature
        v = v + lr * err * feature / (1 + feature * feature) / (1 + n / 50)
        c.execute("INSERT INTO ins_w(key,val,n) VALUES(?,?,1) ON CONFLICT(key) DO UPDATE SET val=excluded.val,n=n+1",
                  (key, v))
    def register(self, problem, dist=1.0, moves_left=10, constraints=None, chunks=None):
        with self.lock, self._db() as c:
            self._problem(c, problem)
            c.execute("UPDATE ins_problem SET dist=?,moves_left=? WHERE problem=?",
                      (dist, moves_left, problem))
            for cid, scope, strength in (constraints or []):
                c.execute("INSERT OR REPLACE INTO ins_constraint VALUES(?,?,?,?,0)",
                          (problem, cid, scope, strength))
            for chunk, cohesion in (chunks or []):
                c.execute("INSERT OR REPLACE INTO ins_chunk VALUES(?,?,?,0)",
                          (problem, chunk, cohesion))
            return {"registered": problem}
    def train_operator(self, op, success):
        with self.lock, self._db() as c:
            r = c.execute("SELECT * FROM ins_operator WHERE op=?", (op,)).fetchone()
            strength = r["strength"] if r else 0.0
            strength = strength + 0.2 * ((1.0 if success else 0.0) - strength)
            c.execute("""INSERT INTO ins_operator(op,n,succ,strength) VALUES(?,1,?,?)
              ON CONFLICT(op) DO UPDATE SET n=n+1,succ=succ+excluded.succ,strength=excluded.strength""",
              (op, 1 if success else 0, strength))
            return {"op": op, "strength": strength}
    def train_role(self, elem, role, success):
        with self.lock, self._db() as c:
            r = c.execute("SELECT * FROM ins_role WHERE elem=? AND role=?", (elem, role)).fetchone()
            strength = r["strength"] if r else 0.0
            strength = strength + 0.2 * ((1.0 if success else 0.0) - strength)
            c.execute("""INSERT INTO ins_role(elem,role,n,succ,strength) VALUES(?,?,1,?,?)
              ON CONFLICT(elem,role) DO UPDATE SET n=n+1,succ=succ+excluded.succ,strength=excluded.strength""",
              (elem, role, 1 if success else 0, strength))
            return {"elem": elem, "role": role, "strength": strength}
    def operator_pull(self, op):
        with self.lock, self._db() as c:
            r = c.execute("SELECT strength FROM ins_operator WHERE op=?", (op,)).fetchone()
            return r["strength"] if r else 0.0
    def role_activation(self, elem, role):
        with self.lock, self._db() as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM ins_role WHERE elem=?", (elem,))]
            if not rows: return 0.5
            total = sum(r["strength"] for r in rows) + 0.1
            mine = next((r["strength"] for r in rows if r["role"] == role), 0.0)
            dominance = max(r["strength"] for r in rows) / total
            # alternative roles suppressed by dominance of customary role
            return _clip((mine + 0.1) / total * (1 - 0.5 * dominance) + 0.1, 0, 1)
    def observe_attempt(self, problem, op, dist_after, moves_left=None, outcome=0,
                        cues=(), ctx="*", elems=()):
        with self.lock, self._db() as c:
            p = self._problem(c, problem)
            dist_before = p["dist"]
            progress = dist_before - dist_after
            warmth = _clip(1 - dist_after, 0, 1)
            warmth_slope = p["warmth_slope"] + 0.3 * ((warmth - p["warmth"]) - p["warmth_slope"])
            progress_rate = p["progress_rate"] + 0.3 * (progress - p["progress_rate"])
            repeat_run = p["repeat_run"] + 1 if p["last_op"] == op else 0
            # inline operator update (same connection; nested would lock)
            orow = c.execute("SELECT * FROM ins_operator WHERE op=?", (op,)).fetchone()
            ostr = orow["strength"] if orow else 0.0
            ostr = ostr + 0.2 * ((1.0 if outcome > 0 else 0.0) - ostr)
            c.execute("""INSERT INTO ins_operator(op,n,succ,strength) VALUES(?,1,?,?)
              ON CONFLICT(op) DO UPDATE SET n=n+1,succ=succ+excluded.succ,
              strength=excluded.strength""",
              (op, 1 if outcome > 0 else 0, ostr))
            for cue in cues:
                c.execute("""INSERT INTO ins_cue(problem,cue,activation) VALUES(?,?,0.5)
                  ON CONFLICT(problem,cue) DO UPDATE SET activation=MIN(1,activation+0.2)""",
                  (problem, cue))
            c.execute("""UPDATE ins_problem SET dist=?,moves_left=?,prep_attempts=prep_attempts+1,
              warmth=?,warmth_slope=?,progress_rate=?,n=n+1,last_op=?,repeat_run=?,
              solved=? WHERE problem=?""",
              (dist_after, moves_left if moves_left is not None else p["moves_left"],
               warmth, warmth_slope, progress_rate, op, repeat_run,
               1 if dist_after <= 0 else p["solved"], problem))
            c.execute("INSERT INTO ins_attempt(problem,op,dist_before,dist_after,outcome,ts) VALUES(?,?,?,?,?,?)",
                      (problem, op, dist_before, dist_after, outcome, time.time()))
            return {"warmth": warmth, "warmth_slope": warmth_slope, "progress": progress,
                    "repeat_run": repeat_run}
    def fixation(self, problem, _c=None):
        if _c is not None:
            return self._fixation(_c, problem)
        with self.lock, self._db() as c:
            return self._fixation(c, problem)
    def _fixation(self, c, problem):
        if True:
            p = self._problem(c, problem)
            cue_act = c.execute("SELECT COALESCE(MAX(activation),0) m FROM ins_cue WHERE problem=?",
                                (problem,)).fetchone()["m"]
            op_pull = self.operator_pull(p["last_op"]) if p["last_op"] else 0.0
            return {"operator_pull": op_pull, "cue_activation": cue_act,
                    "repeat_rate": p["repeat_run"] / max(1, p["n"]),
                    "fixation": _clip(0.4 * op_pull + 0.4 * cue_act +
                                      0.2 * p["repeat_run"] / max(1, p["n"]), 0, 1)}
    def impasse(self, problem):
        with self.lock, self._db() as c:
            p = self._problem(c, problem)
            fix = self._fixation(c, problem)["fixation"]
            required = p["dist"] / max(1.0, p["moves_left"])
            criterion_failure = required - max(0.0, p["progress_rate"])
            score = _sigmoid(2.0 * (p["repeat_run"] / max(1, p["n"]))
                             + 3.0 * criterion_failure + 1.5 * fix
                             - 2.0 * max(0.0, p["progress_rate"]) - 0.5)
            return {"impasse": score, "criterion_failure": criterion_failure,
                    "fixation": fix, "progress_rate": p["progress_rate"]}
    def restructure_candidates(self, problem):
        with self.lock, self._db() as c:
            self._problem(c, problem)
            out = []
            for op_type in ("re_encode", "elaborate", "relax", "decompose"):
                w = self._w(c, f"op:{op_type}")
                n = c.execute("SELECT n FROM ins_w WHERE key=?", (f"op:{op_type}",)).fetchone()
                bonus = 0.2 / math.sqrt(1 + (n["n"] if n else 0))
                out.append({"op_type": op_type, "score": _sigmoid(w) + bonus,
                            "learned_weight": w})
            for r in c.execute("SELECT * FROM ins_constraint WHERE problem=? AND relaxed=0",
                               (problem,)):
                transfer = c.execute("SELECT succ,n FROM ins_transfer WHERE kind='relax' AND sig=?",
                                     (r["cid"],)).fetchone()
                discount = 0.5 * (transfer["succ"] / transfer["n"]) if transfer and transfer["n"] else 0
                out.append({"op_type": "relax", "target": r["cid"],
                            "cost": r["strength"] * r["scope"] * (1 - discount)})
            for r in c.execute("SELECT * FROM ins_chunk WHERE problem=? AND decomposed=0",
                               (problem,)):
                transfer = c.execute("SELECT succ,n FROM ins_transfer WHERE kind='decompose' AND sig=?",
                                     (r["chunk"],)).fetchone()
                discount = 0.5 * (transfer["succ"] / transfer["n"]) if transfer and transfer["n"] else 0
                out.append({"op_type": "decompose", "target": r["chunk"],
                            "cost": r["cohesion"] * (1 - discount)})
            return out
    def apply_restructure(self, problem, op_type, target=None, outcome="partial",
                          edit_dist=0.5):
        with self.lock, self._db() as c:
            self._problem(c, problem)
            parent = c.execute("SELECT MAX(id) m FROM ins_rep WHERE problem=?",
                               (problem,)).fetchone()["m"]
            c.execute("INSERT INTO ins_rep(problem,parent,op_type,target,edit_dist,outcome) VALUES(?,?,?,?,?,?)",
                      (problem, parent, op_type, target, edit_dist, outcome))
            success = 1.0 if outcome in ("partial", "full") else 0.0
            self._learn(c, f"op:{op_type}", success, 1.0)
            if op_type == "relax" and target:
                c.execute("UPDATE ins_constraint SET relaxed=1 WHERE problem=? AND cid=?",
                          (problem, target))
                c.execute("""INSERT INTO ins_transfer(kind,sig,n,succ) VALUES('relax',?,1,?)
                  ON CONFLICT(kind,sig) DO UPDATE SET n=n+1,succ=succ+excluded.succ""",
                  (target, int(success)))
            if op_type == "decompose" and target:
                c.execute("UPDATE ins_chunk SET decomposed=1 WHERE problem=? AND chunk=?",
                          (problem, target))
                c.execute("""INSERT INTO ins_transfer(kind,sig,n,succ) VALUES('decompose',?,1,?)
                  ON CONFLICT(kind,sig) DO UPDATE SET n=n+1,succ=succ+excluded.succ""",
                  (target, int(success)))
            return {"version": c.execute("SELECT MAX(id) m FROM ins_rep").fetchone()["m"],
                    "outcome": outcome}
    def park(self, problem, ctx="*", load=0.0, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as c:
            p = self._problem(c, problem)
            fix = self._fixation(c, problem)["fixation"]
            c.execute("""INSERT OR REPLACE INTO ins_park VALUES(?,?,?,?,?,?)""",
                      (problem, now, ctx, load, fix, p["prep_attempts"]))
            return {"parked": problem, "fixation_at_park": fix, "prep_len": p["prep_attempts"]}
    def resume(self, problem, ctx="*", delay=0.0, load=None):
        with self.lock, self._db() as c:
            r = c.execute("SELECT * FROM ins_park WHERE problem=?", (problem,)).fetchone()
            if not r:
                return {"breakthrough_score": 0.0, "note": "not parked"}
            filler_load = r["load"] if load is None else load
            context_change = 0.0 if ctx == r["ctx"] else 1.0
            decay = 1 - math.exp(-delay / 10.0)
            prep_factor = min(1.0, r["prep_len"] / 10.0)
            benefit = (r["fixation_at_park"] * decay * (0.4 + 0.6 * context_change)
                       * (1 - 0.7 * filler_load) * (0.3 + 0.7 * prep_factor))
            # decay cue fixation
            c.execute("UPDATE ins_cue SET activation=activation*? WHERE problem=?",
                      (1 - 0.8 * benefit, problem))
            return {"breakthrough_score": benefit, "fixation_at_park": r["fixation_at_park"],
                    "context_change": context_change, "delay_decay": decay}
    def solve_signature(self, problem, warmth_before, warmth_after=1.0, edit_dist=0.5,
                        correct=None):
        with self.lock, self._db() as c:
            p = self._problem(c, problem)
            jump = warmth_after - warmth_before
            suddenness = jump / (abs(p["warmth_slope"]) + 0.05) + edit_dist
            conf_raw = _sigmoid(suddenness - 1)
            # calibration: logistic a*suddenness+b learned from verified
            # outcomes (false insights pull it down; never assumed)
            a_cal = self._w(c, "calibration_a"); b_cal = self._w(c, "calibration_b")
            n_cal = c.execute("SELECT COUNT(*) n FROM ins_solution").fetchone()["n"]
            conf_cal = _sigmoid(a_cal * suddenness + b_cal) if n_cal else conf_raw
            if correct is not None:
                c.execute("""INSERT INTO ins_solution(problem,suddenness,edit_dist,warmth_jump,correct)
                  VALUES(?,?,?,?,?)""", (problem, suddenness, edit_dist, jump, 1 if correct else 0))
                y = 1.0 if correct else 0.0
                pred = _sigmoid(a_cal * suddenness + b_cal)
                err = y - pred
                feat = min(suddenness, 5.0)
                for key, grad in (("calibration_a", err * feat), ("calibration_b", err)):
                    r = c.execute("SELECT val,n FROM ins_w WHERE key=?", (key,)).fetchone()
                    v, n = (r["val"], r["n"]) if r else (0.0, 0)
                    v = v + 0.3 * grad / (1 + n / 20)
                    c.execute("""INSERT INTO ins_w(key,val,n) VALUES(?,?,1)
                      ON CONFLICT(key) DO UPDATE SET val=excluded.val,n=n+1""", (key, v))
                a_cal = self._w(c, "calibration_a"); b_cal = self._w(c, "calibration_b")
                conf_cal = _sigmoid(a_cal * suddenness + b_cal)
            return {"suddenness": suddenness, "warmth_jump": jump,
                    "warmth_slope": p["warmth_slope"], "edit_dist": edit_dist,
                    "conf_raw": conf_raw, "conf_calibrated": conf_cal,
                    "abstain": conf_cal < 0.35, "felt_aha_claimed": False}
    def stats(self):
        with self.lock, self._db() as c:
            return {"problems": c.execute("SELECT COUNT(*) n FROM ins_problem").fetchone()["n"],
                    "attempts": c.execute("SELECT COUNT(*) n FROM ins_attempt").fetchone()["n"],
                    "restructures": c.execute("SELECT COUNT(*) n FROM ins_rep").fetchone()["n"],
                    "solutions": c.execute("SELECT COUNT(*) n FROM ins_solution").fetchone()["n"],
                    "felt_aha_claimed": False}
