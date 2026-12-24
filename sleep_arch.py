"""Sleep architecture / offline scheduling (round 77).

Scheduler only; plasticity/dream modules execute phase work.
Two-process analogue: homeostatic pressure + learned circadian
gate; ordered select->integrate cycles, phase shares continuous
in pressure/debts, early select-heavy later integrate-heavy;
stage-specific select/integrate debts; chronic debt objective
integrator separate from fatigue; TMR cues only light/deep;
insight edge value encoded x unsolved; wake inertia by depth,
readiness ramp; parameters learned from outcomes. Functional
analogue only, no felt sleepiness/dreaming claimed.
"""
import json, math, sqlite3, threading, time


def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


class SleepArchMind:
    PRIORS = dict(cycle=90.0, tau_rise=240.0, tau_decay=90.0,
                  tau_inertia=18.0, wake_span=480.0, circ_phase=3.0,
                  circ_amp=0.6, w_select=1.0, w_integrate=1.0,
                  w_edge=0.7, w_ready=0.8, w_inertia=1.2, w_frag=0.5,
                  cue_rate=0.08)

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS slp_state(
              id INT PRIMARY KEY CHECK(id=1), pressure REAL, debt REAL,
              select_debt REAL, integrate_debt REAL, inertia REAL,
              last_wake REAL, updated REAL);
            CREATE TABLE IF NOT EXISTS slp_params(
              k TEXT PRIMARY KEY, v REAL, n INT);
            CREATE TABLE IF NOT EXISTS slp_plans(
              id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL,
              mode TEXT, duration REAL, cycles REAL, expected REAL,
              wake_depth REAL, detail TEXT, done INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS slp_cues(
              item TEXT PRIMARY KEY, tag REAL, charge REAL,
              cues INT DEFAULT 0, done INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS slp_outcomes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id INT,
              gain REAL, readiness REAL, insight REAL, hour REAL,
              created REAL);
            INSERT OR IGNORE INTO slp_state VALUES(1,0,0,0,0,0,0,0);
            """)
            for k, v in self.PRIORS.items():
                db.execute("INSERT OR IGNORE INTO slp_params VALUES(?,?,0)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _p(self, db, k):
        return db.execute("SELECT v FROM slp_params WHERE k=?",
                          (k,)).fetchone()["v"]

    def _learn(self, db, k, target, rate=0.08):
        row = db.execute("SELECT v,n FROM slp_params WHERE k=?",
                         (k,)).fetchone()
        step = rate / (1.0 + 0.02 * row["n"])
        db.execute("UPDATE slp_params SET v=?,n=n+1 WHERE k=?",
                   (row["v"] + step * (target - row["v"]), k))

    def _state(self, db):
        return dict(db.execute("SELECT * FROM slp_state WHERE id=1")
                    .fetchone())

    def _save(self, db, s):
        db.execute("UPDATE slp_state SET pressure=?,debt=?,select_debt=?,"
                   "integrate_debt=?,inertia=?,last_wake=?,updated=? "
                   "WHERE id=1",
                   (s["pressure"], s["debt"], s["select_debt"],
                    s["integrate_debt"], s["inertia"], s["last_wake"],
                    time.time()))

    def observe_wake(self, dt, load=0.0, novelty=0.0, charge=0.0,
                     unsolved=0.0):
        with self.lock, self._db() as db:
            s, cyc = self._state(db), self._p(db, "cycle")
            drive = 0.25 + load + novelty + 0.7 * charge
            s["pressure"] += (1 - s["pressure"]) * (
                1 - math.exp(-dt * drive / self._p(db, "tau_rise")))
            excess = max(0.0, dt - self._p(db, "wake_span"))
            s["debt"] = s["debt"] * math.exp(-dt / (20 * cyc)) + excess / cyc
            s["select_debt"] += dt / cyc * (load + novelty)
            s["integrate_debt"] += dt / cyc * (charge + unsolved
                                               + 0.35 * novelty)
            s["inertia"] *= math.exp(-dt / self._p(db, "tau_inertia"))
            self._save(db, s)
            return s

    def circadian(self, hour):
        with self._db() as db:
            return self._p(db, "circ_amp") * math.cos(
                2 * math.pi * (hour - self._p(db, "circ_phase")) / 24.0)

    def propensity(self, hour, opportunity=0.0):
        with self._db() as db:
            s = self._state(db)
            circ = self._p(db, "circ_amp") * math.cos(
                2 * math.pi * (hour - self._p(db, "circ_phase")) / 24.0)
            return _sig(2.2 * s["pressure"] + circ
                        + 0.8 * math.tanh(s["debt"])
                        + 0.5 * math.tanh(s["select_debt"]
                                          + s["integrate_debt"])
                        - opportunity - 1.1)

    @staticmethod
    def _cycle_phases(pressure, sel_d, int_d):
        deep = 0.12 + 0.48 * _sig(2.0 * pressure + math.tanh(sel_d) - 1.2)
        integ = 0.10 + 0.42 * _sig(-1.6 * pressure + math.tanh(int_d) - 0.4)
        edge, light = 0.06, max(0.08, 1.0 - deep - integ - 0.06)
        total = edge + light + deep + integ
        return {k: v / total for k, v in dict(
            edge=edge, light=light, deep=deep, integrate=integ).items()}

    def inertia_at(self, wake_depth):
        with self._db() as db:
            s = self._state(db)
            return wake_depth * (0.35 + s["pressure"]
                                 + 0.5 * math.tanh(s["debt"]))

    def _candidate(self, db, duration, cycles, hour, encoded, unsolved,
                   emotional, opportunity):
        s, cyc = self._state(db), self._p(db, "cycle")
        pressure, phases = s["pressure"], []
        deep_t = int_t = edge_t = 0.0
        whole = int(cycles)
        for _ in range(whole):
            ph = self._cycle_phases(pressure, s["select_debt"],
                                    s["integrate_debt"])
            phases.append(ph)
            deep_t += ph["deep"] * cyc
            int_t += ph["integrate"] * cyc
            edge_t += ph["edge"] * cyc
            pressure *= math.exp(-cyc / self._p(db, "tau_decay"))
        frac = cycles - whole
        wake_depth = 0.0
        if frac > 0:
            ph = self._cycle_phases(pressure, s["select_debt"],
                                    s["integrate_debt"])
            phases.append({k: v * frac for k, v in ph.items()})
            deep_t += ph["deep"] * cyc * frac
            edge_t += ph["edge"] * cyc * frac
            acc = 0.0
            for share, depth in [(ph["edge"], .25), (ph["light"], .45),
                                 (ph["deep"], 1.0),
                                 (ph["integrate"], .65)]:
                acc += share
                if frac <= acc:
                    wake_depth = depth
                    break
        select_gain = 1 - math.exp(-deep_t / (0.45 * cyc))
        integ_gain = (1 - math.exp(-int_t / (0.40 * cyc))) * (
            0.35 + emotional + unsolved)
        sequence_bonus = math.sqrt(max(0.0, select_gain * integ_gain))
        edge_gain = (1 - math.exp(-edge_t / (0.08 * cyc))) * encoded * unsolved
        ready_gain = s["pressure"] - pressure
        inertia = wake_depth * (0.35 + s["pressure"]
                                + 0.5 * math.tanh(s["debt"]))
        circ = self._p(db, "circ_amp") * math.cos(
            2 * math.pi * (hour - self._p(db, "circ_phase")) / 24.0)
        utility = (self._p(db, "w_select") * select_gain
                   + self._p(db, "w_integrate") * sequence_bonus
                   + self._p(db, "w_edge") * edge_gain
                   + self._p(db, "w_ready") * ready_gain
                   + 0.25 * circ - self._p(db, "w_inertia") * inertia
                   - opportunity * duration / cyc)
        return dict(duration=duration, cycles=cycles, phases=phases,
                    expected=utility, wake_depth=wake_depth,
                    inertia=inertia, deep=deep_t, integrate=int_t)

    def plan(self, budget, hour, encoded=0.0, unsolved=0.0,
             emotional=0.0, opportunity=0.0):
        with self.lock, self._db() as db:
            cyc = self._p(db, "cycle")
            shapes = [0.10, 0.22, 0.55, 1.0, 2.0, 3.0, 4.0, 6.0]
            cands = [self._candidate(db, f * cyc, f, hour, encoded,
                                     unsolved, emotional, opportunity)
                     for f in shapes if f * cyc <= budget]
            if not cands:
                return dict(mode="defer", duration=0.0, phases=[],
                            expected=0.0, inertia=0.0, cycles=0.0,
                            deep=0.0, integrate=0.0, plan_id=None)
            best = max(cands, key=lambda x: x["expected"])
            if best["expected"] <= 0 and self._state(db)["debt"] < 1.0:
                best = dict(best, mode="defer", duration=0.0, phases=[])
            else:
                best["mode"] = ("micro" if best["cycles"] < 0.3 else
                                "light" if best["cycles"] < 0.8 else
                                "truncated" if best["cycles"] % 1 else
                                "full")
            cur = db.execute(
                "INSERT INTO slp_plans(created,mode,duration,cycles,"
                "expected,wake_depth,detail) VALUES(?,?,?,?,?,?,?)",
                (time.time(), best["mode"], best["duration"],
                 best["cycles"], best["expected"], best["wake_depth"],
                 json.dumps(best["phases"])))
            best["plan_id"] = cur.lastrowid
            best["cue_budget"] = int(self._p(db, "cue_rate")
                                     * (best["deep"]
                                        + 0.5 * best["duration"]))
            return best

    def add_cue(self, item, tag, charge=0.0):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO slp_cues(item,tag,charge) VALUES(?,?,?) "
                       "ON CONFLICT(item) DO UPDATE SET "
                       "tag=max(tag,excluded.tag),charge=excluded.charge",
                       (str(item), tag, charge))

    def cues_due(self, phase, limit=5):
        if phase not in ("light", "deep"):
            return []
        with self.lock, self._db() as db:
            rows = db.execute(
                "SELECT item FROM slp_cues WHERE done=0 "
                "ORDER BY tag/(1+cues) DESC LIMIT ?", (limit,)).fetchall()
            items = [r["item"] for r in rows]
            for item in items:
                db.execute("UPDATE slp_cues SET cues=cues+1 WHERE item=?",
                           (item,))
            return items

    def execute(self, plan):
        with self.lock, self._db() as db:
            s, cyc = self._state(db), self._p(db, "cycle")
            dur = plan["duration"]
            s["pressure"] *= math.exp(-dur / self._p(db, "tau_decay"))
            s["select_debt"] = max(0.0, s["select_debt"]
                                   - plan.get("deep", 0) / cyc)
            s["integrate_debt"] = max(0.0, s["integrate_debt"]
                                      - plan.get("integrate", 0) / cyc)
            s["debt"] = max(0.0, s["debt"] - 0.35 * dur / cyc)
            s["inertia"] = plan.get("inertia", 0.0)
            s["last_wake"] = time.time()
            self._save(db, s)
            if plan.get("plan_id"):
                db.execute("UPDATE slp_plans SET done=1 WHERE id=?",
                           (plan["plan_id"],))
            return s

    def readiness(self, dt_since_wake):
        with self._db() as db:
            s = self._state(db)
            return max(0.0, 1.0 - s["inertia"] * math.exp(
                -dt_since_wake / self._p(db, "tau_inertia")))

    def record_outcome(self, plan_id, gain, readiness, insight=0.0,
                       hour=0.0):
        with self.lock, self._db() as db:
            row = db.execute("SELECT * FROM slp_plans WHERE id=?",
                             (plan_id,)).fetchone()
            if row is None:
                return
            db.execute("INSERT INTO slp_outcomes(plan_id,gain,readiness,"
                       "insight,hour,created) VALUES(?,?,?,?,?,?)",
                       (plan_id, gain, readiness, insight, hour,
                        time.time()))
            err = gain - row["expected"]
            for k in ("w_select", "w_integrate", "w_ready"):
                self._learn(db, k, max(0.05, self._p(db, k) + 0.15 * err))
            self._learn(db, "w_inertia",
                        max(0.05, self._p(db, "w_inertia")
                            + 0.2 * (1.0 - readiness)))
            if row["cycles"] >= 1 and readiness > 0.75:
                self._learn(db, "cycle", row["duration"] / row["cycles"])
            if gain > 0:
                delta = ((hour - self._p(db, "circ_phase") + 12) % 24) - 12
                self._learn(db, "circ_phase",
                            (self._p(db, "circ_phase") + 0.05 * delta) % 24)
            if insight > 0:
                self._learn(db, "w_edge", self._p(db, "w_edge")
                            + 0.1 * insight)

    def stats(self):
        with self._db() as db:
            s = self._state(db)
            q = lambda sql: db.execute(sql).fetchone()[0] or 0
            return dict(pressure=round(s["pressure"], 4),
                        chronic_debt=round(s["debt"], 4),
                        select_debt=round(s["select_debt"], 4),
                        integrate_debt=round(s["integrate_debt"], 4),
                        inertia=round(s["inertia"], 4),
                        learned_cycle=round(self._p(db, "cycle"), 2),
                        circ_phase=round(self._p(db, "circ_phase"), 2),
                        plans=q("SELECT COUNT(*) FROM slp_plans"),
                        plans_done=q("SELECT COUNT(*) FROM slp_plans "
                                     "WHERE done=1"),
                        outcomes=q("SELECT COUNT(*) FROM slp_outcomes"),
                        cues_pending=q("SELECT COUNT(*) FROM slp_cues "
                                       "WHERE done=0"),
                        felt_sleepiness=False)
