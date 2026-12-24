"""Mental fatigue, restoration, cognitive endurance (round 66).

Functional analogue: pricing continued effort, degrading capacity
with sustained demand, restoring through the right disengagement.
Two latent variables, never one energy bar: load (slow real
capacity cost per demand channel, clears mainly with genuine
disengagement/sleep) and felt fatigue (fast opportunity-cost
signal comparing current value vs alternatives, re-priced
instantly by incentive). Incentive raises deployment and lowers
felt fatigue but never reduces load; masking debt grows and is
revealed when incentive is removed. Decrement rate learned per
channel. Break restoration learned from delayed rebound credit
(next bout opening quality), features continuous (overlap,
variety, detachment, mastery, control) -- no break-type labels.
Sleep pressure input blunts wake recovery, steepens accumulation,
owned by sleep module. Boredom consumed as input: fatigue ->
rest offline, boredom -> explore. Endurance grows only on
maintained-quality sustained bouts followed by recovery.
"""
import json, math, sqlite3, threading, time


def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


class FatigueMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS fat_channels(
              name TEXT PRIMARY KEY, alpha REAL DEFAULT 0.05,
              endurance REAL DEFAULT 0, load REAL DEFAULT 0,
              n INT DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS fat_weights(
              k TEXT PRIMARY KEY, v REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS fat_bouts(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, demand TEXT,
              minutes REAL, value REAL, incentive REAL, sleep_p REAL,
              boredom REAL, quality_slope REAL, latency_ratio REAL,
              pred_slope REAL);
            CREATE TABLE IF NOT EXISTS fat_breaks(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              features TEXT, minutes REAL, pre_load REAL, rebound REAL);
            CREATE TABLE IF NOT EXISTS fat_state(k TEXT PRIMARY KEY, v REAL);
            """)
            for k, v in dict(w_load=1.0, w_alt=0.5, w_value=0.5,
                             w_sleep=0.5, w_blunt=0.5, sleep_clear=0.8,
                             br_overlap=-0.5, br_variety=0.5,
                             br_detachment=0.5, br_mastery=0.2,
                             br_control=0.2).items():
                db.execute("INSERT OR IGNORE INTO fat_weights VALUES"
                           "(?,?,0)", (k, v))
            for k in ("masking_debt", "pending_break", "felt_fatigue",
                      "last_capacity"):
                db.execute("INSERT OR IGNORE INTO fat_state VALUES(?,0)",
                           (k,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _w(self, db):
        return {r["k"]: r["v"] for r in
                db.execute("SELECT * FROM fat_weights")}

    def _chan(self, db, name):
        db.execute("INSERT OR IGNORE INTO fat_channels(name) VALUES(?)",
                   (name,))
        return db.execute("SELECT * FROM fat_channels WHERE name=?",
                          (name,)).fetchone()

    def _state(self, db, k):
        return db.execute("SELECT v FROM fat_state WHERE k=?",
                          (k,)).fetchone()[0]

    def _set_state(self, db, k, v):
        db.execute("INSERT OR REPLACE INTO fat_state VALUES(?,?)", (k, v))

    def _capacity(self, db, sleep_pressure):
        rows = db.execute("SELECT load FROM fat_channels").fetchall()
        if not rows:
            cap = 1.0
        else:
            cap = sum(1 / (1 + r["load"]) for r in rows) / len(rows)
        return cap * (1 - 0.5 * sleep_pressure)

    def work(self, demand, minutes, value, incentive=0.0,
             sleep_pressure=0.0, boredom=0.0, alt_value=0.0, now=None):
        with self.lock, self._db() as db:
            w = self._w(db)
            deployment = min(1.5, 0.7 + 0.3 * (value + incentive))
            for name, d in demand.items():
                c = self._chan(db, name)
                dl = (c["alpha"] / (1 + c["endurance"]) * d * minutes
                      * (1 + w["w_sleep"] * sleep_pressure)
                      * (0.7 + 0.3 * deployment))
                db.execute("UPDATE fat_channels SET load=load+?,n=n+1,"
                           "last_ts=? WHERE name=?",
                           (dl, now or time.time(), name))
            capacity = self._capacity(db, sleep_pressure)
            observed = min(1.0, capacity * deployment)
            loads = [r["load"] for r in
                     db.execute("SELECT load FROM fat_channels")]
            mean_load = sum(loads) / len(loads) if loads else 0.0
            felt = (w["w_load"] * mean_load + w["w_alt"] * alt_value
                    - w["w_value"] * (value + incentive)
                    + w["w_sleep"] * sleep_pressure)
            debt = self._state(db, "masking_debt") + max(
                0.0, deployment - 1.0) * minutes * 0.01
            self._set_state(db, "masking_debt", debt)
            self._set_state(db, "felt_fatigue", felt)
            self._set_state(db, "last_capacity", capacity)
            pred_slope = -mean_load * 0.1
            cur = db.execute(
                "INSERT INTO fat_bouts(ts,demand,minutes,value,incentive,"
                "sleep_p,boredom,pred_slope) VALUES(?,?,?,?,?,?,?,?)",
                (now or time.time(), json.dumps(demand), minutes, value,
                 incentive, sleep_pressure, boredom, pred_slope))
            rec = self._recommend(db, felt, boredom, alt_value,
                                  sleep_pressure)
            return {"bout_id": cur.lastrowid, "capacity": capacity,
                    "observed_factor": observed, "felt_fatigue": felt,
                    "masking_debt": debt, "mean_load": mean_load,
                    "recommend": rec}

    def _recommend(self, db, felt, boredom, alt_value, sleep_pressure):
        utils = {"continue": 1.0 - felt,
                 "rest_offline": felt,
                 "explore_switch": boredom + 0.3 * alt_value,
                 "sleep": sleep_pressure * 1.5 + felt * 0.5}
        return max(utils, key=utils.get)

    def recommend(self, boredom=0.0, alt_value=0.0, sleep_pressure=0.0):
        with self._db() as db:
            felt = self._state(db, "felt_fatigue")
            return self._recommend(db, felt, boredom, alt_value,
                                   sleep_pressure)

    def rest(self, features, minutes, sleep_pressure=0.0, now=None):
        with self.lock, self._db() as db:
            w = self._w(db)
            pre = [r["load"] for r in
                   db.execute("SELECT load FROM fat_channels")]
            pre_load = sum(pre) / len(pre) if pre else 0.0
            score = (w["br_overlap"] * features.get("demand_overlap", 0)
                     + w["br_variety"] * features.get("sensory_variety", 0)
                     + w["br_detachment"] * features.get("detachment", 0)
                     + w["br_mastery"] * features.get("mastery", 0)
                     + w["br_control"] * features.get("control", 0))
            efficacy = _sig(score) * (1 - w["w_blunt"] * sleep_pressure)
            overlap = features.get("demand_overlap", 0)
            for r in db.execute("SELECT name,load FROM fat_channels"
                                ).fetchall():
                new = r["load"] * math.exp(
                    -efficacy * minutes * 0.05 * (1 - overlap))
                db.execute("UPDATE fat_channels SET load=? WHERE name=?",
                           (new, r["name"]))
            debt = self._state(db, "masking_debt") * math.exp(
                -efficacy * minutes * 0.05)
            self._set_state(db, "masking_debt", debt)
            cur = db.execute("INSERT INTO fat_breaks(ts,features,minutes,"
                             "pre_load) VALUES(?,?,?,?)",
                             (now or time.time(), json.dumps(features),
                              minutes, pre_load))
            self._set_state(db, "pending_break", cur.lastrowid)
            loads = [r["load"] for r in
                     db.execute("SELECT load FROM fat_channels")]
            return {"break_id": cur.lastrowid, "efficacy": efficacy,
                    "mean_load": sum(loads) / len(loads) if loads else 0.0,
                    "masking_debt": debt}

    def sleep(self, minutes, quality, now=None):
        with self.lock, self._db() as db:
            w = self._w(db)
            frac = w["sleep_clear"] * quality * (1 - math.exp(-minutes / 240))
            for r in db.execute("SELECT name,load FROM fat_channels"
                                ).fetchall():
                db.execute("UPDATE fat_channels SET load=? WHERE name=?",
                           (r["load"] * (1 - frac), r["name"]))
            self._set_state(db, "masking_debt",
                            self._state(db, "masking_debt") * (1 - frac))
            loads = [r["load"] for r in
                     db.execute("SELECT load FROM fat_channels")]
            return {"cleared_fraction": frac,
                    "mean_load": sum(loads) / len(loads) if loads else 0.0}

    def observe_bout(self, quality_slope, latency_ratio=1.0,
                     opening_quality=None, sustained=False,
                     recovered=False):
        with self.lock, self._db() as db:
            bout = db.execute("SELECT * FROM fat_bouts ORDER BY id DESC "
                              "LIMIT 1").fetchone()
            if bout is None:
                return
            db.execute("UPDATE fat_bouts SET quality_slope=?,"
                       "latency_ratio=? WHERE id=?",
                       (quality_slope, latency_ratio, bout["id"]))
            demand = json.loads(bout["demand"])
            err = quality_slope - (bout["pred_slope"] or 0)
            for name, d in demand.items():
                c = self._chan(db, name)
                lr = 1.0 / (c["n"] + 5)
                alpha = max(0.001, c["alpha"] - lr * err * d)
                endurance = c["endurance"]
                if sustained and quality_slope >= -0.01 and recovered:
                    endurance += 0.05
                db.execute("UPDATE fat_channels SET alpha=?,endurance=? "
                           "WHERE name=?", (alpha, endurance, name))
            pending = int(self._state(db, "pending_break"))
            if pending and opening_quality is not None:
                br = db.execute("SELECT * FROM fat_breaks WHERE id=?",
                                (pending,)).fetchone()
                if br is not None and br["rebound"] is None:
                    rebound = opening_quality - 0.5
                    db.execute("UPDATE fat_breaks SET rebound=? WHERE id=?",
                               (rebound, pending))
                    feats = json.loads(br["features"])
                    w = self._w(db)
                    for fk, wk in (("demand_overlap", "br_overlap"),
                                   ("sensory_variety", "br_variety"),
                                   ("detachment", "br_detachment"),
                                   ("mastery", "br_mastery"),
                                   ("control", "br_control")):
                        db.execute("UPDATE fat_weights SET v=?,n=n+1 "
                                   "WHERE k=?",
                                   (w[wk] + 0.1 * rebound
                                    * feats.get(fk, 0), wk))
                self._set_state(db, "pending_break", 0)

    def stats(self):
        with self._db() as db:
            chans = {r["name"]: {"alpha": round(r["alpha"], 4),
                                 "endurance": round(r["endurance"], 3),
                                 "load": round(r["load"], 3), "n": r["n"]}
                     for r in db.execute("SELECT * FROM fat_channels")}
            bouts = db.execute("SELECT COUNT(*) FROM fat_bouts"
                               ).fetchone()[0]
            breaks = db.execute("SELECT COUNT(*),COALESCE(AVG(rebound),0) "
                                "FROM fat_breaks").fetchone()
            return {"channels": chans, "bouts": bouts,
                    "breaks": breaks[0],
                    "mean_rebound": round(breaks[1], 3),
                    "felt_fatigue": round(self._state(db, "felt_fatigue"), 3),
                    "masking_debt": round(
                        self._state(db, "masking_debt"), 4),
                    "last_capacity": round(
                        self._state(db, "last_capacity"), 3)}
