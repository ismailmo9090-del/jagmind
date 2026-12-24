"""Loneliness, social pain, belonging (round 58).

Loneliness is perceived, not objective, isolation: quality of
bonds over quantity/minutes. A social homeostat -- deficit
against a set-point learned from what actually relieved this
mind, saturating intake so a crowd of shallow contacts cannot
sum to a few caring bonds. Social pain is inclusion prediction
error: expected contact rhythm / responsiveness per person minus
actual, weighted by bond; a specific person's absence creates
person-specific missing that others do not cure. Hypervigilance
rises with deficit+pain and biases ambiguous cues colder, and
the biased reading is what updates expectations -- the
confirmatory loop emerges from the update rule. Drive splits
into approach vs monitor by learned success rate (RAM paradox);
resignation is suppressed drive with deficit still high, never
satiation. Chronic deficit x vigilance taxes cognition.
Functional analogue only.
"""
import math, sqlite3, threading, time


class BelongingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS belonging_state(
              id INTEGER PRIMARY KEY CHECK(id=1), setpoint REAL DEFAULT 1.0,
              deficit REAL DEFAULT 0, pain REAL DEFAULT 0,
              vigilance REAL DEFAULT 0, chronic REAL DEFAULT 0,
              pain_gain REAL DEFAULT 1.0, intake REAL DEFAULT 0,
              last_t REAL DEFAULT 0, n INT DEFAULT 0);
            INSERT OR IGNORE INTO belonging_state(id) VALUES(1);
            CREATE TABLE IF NOT EXISTS bond_expect(
              person TEXT PRIMARY KEY, exp_gap REAL,
              exp_resp REAL DEFAULT 0.5, missing REAL DEFAULT 0,
              attempts INT DEFAULT 0, successes INT DEFAULT 0,
              last_t REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS intake_log(
              id INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, person TEXT,
              quality REAL, objective_min REAL, relief REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _s(self, db):
        return dict(db.execute(
            "SELECT * FROM belonging_state WHERE id=1").fetchone())

    def _save(self, db, s):
        db.execute("UPDATE belonging_state SET setpoint=?,deficit=?,pain=?,"
                   "vigilance=?,chronic=?,pain_gain=?,intake=?,last_t=?,n=? "
                   "WHERE id=1",
                   (s["setpoint"], s["deficit"], s["pain"], s["vigilance"],
                    s["chronic"], s["pain_gain"], s["intake"], s["last_t"],
                    s["n"]))

    def _decay(self, s, now):
        dt = max(0.0, now - s["last_t"]) if s["last_t"] else 0.0
        s["intake"] *= math.exp(-dt / 86400.0)
        s["pain"] *= math.exp(-dt / 21600.0)
        s["vigilance"] *= math.exp(-dt / 172800.0)
        s["deficit"] = max(0.0, 1.0 - (1 - math.exp(
            -s["intake"] / max(s["setpoint"], 1e-6))))
        s["chronic"] += ((s["deficit"] - s["chronic"])
                         * (1 - math.exp(-dt / 1209600.0)))
        s["last_t"] = now
        return s

    def observe_contact(self, person, reciprocity, responsiveness,
                        ambiguity=0.0, bond=0.5, minutes=0.0, relief=0.0,
                        now=None):
        now = now or time.time()
        with self.lock, self._db() as db:
            s = self._decay(self._s(db), now)
            perceived = max(0.0, responsiveness
                            - s["vigilance"] * ambiguity)
            row = db.execute("SELECT * FROM bond_expect WHERE person=?",
                             (person,)).fetchone()
            exp_resp = row["exp_resp"] if row else perceived
            surprise = perceived - exp_resp
            if surprise < 0:
                s["pain"] += -surprise * bond * s["pain_gain"]
            else:
                s["vigilance"] *= math.exp(-surprise * bond)
                s["pain_gain"] += (1.0 - s["pain_gain"]) * 0.05 * surprise
            quality = reciprocity * perceived * (0.25 + 0.75 * bond)
            s["intake"] += quality
            if relief > 0:
                s["setpoint"] += ((s["intake"] - s["setpoint"])
                                  * 0.1 * min(1.0, relief))
            s["n"] += 1
            gap = (now - row["last_t"]) if row and row["last_t"] else None
            exp_gap = (row["exp_gap"] or gap) if row else gap
            if gap and exp_gap:
                exp_gap += (gap - exp_gap) * 0.2
            db.execute(
                "INSERT INTO bond_expect(person,exp_gap,exp_resp,missing,"
                "last_t,n) VALUES(?,?,?,?,?,1) "
                "ON CONFLICT(person) DO UPDATE SET exp_gap=?,"
                "exp_resp=exp_resp+(?-exp_resp)*0.2,missing=0,last_t=?,"
                "n=n+1",
                (person, exp_gap, perceived, 0.0, now,
                 exp_gap, perceived, now))
            db.execute("INSERT INTO intake_log(t,person,quality,"
                       "objective_min,relief) VALUES(?,?,?,?,?)",
                       (now, person, quality, minutes, relief))
            s = self._decay(s, now)
            self._save(db, s)
        return self.state(now)

    def tick(self, now=None):
        now = now or time.time()
        with self.lock, self._db() as db:
            s = self._decay(self._s(db), now)
            for r in db.execute("SELECT * FROM bond_expect "
                                "WHERE exp_gap IS NOT NULL AND last_t "
                                "IS NOT NULL").fetchall():
                overdue = (now - r["last_t"]) / r["exp_gap"] - 1.0
                if overdue > 0:
                    miss = 1 - math.exp(-overdue)
                    db.execute("UPDATE bond_expect SET missing=? "
                               "WHERE person=?", (miss, r["person"]))
                    s["pain"] += miss * 0.1 * s["pain_gain"]
            s["vigilance"] = min(1.0, s["vigilance"]
                                 + (s["deficit"] + s["pain"]) * 0.05
                                 * (1 - s["vigilance"]))
            if s["pain"] > 0:
                s["pain_gain"] += 0.01 * s["pain"]
            self._save(db, s)
        return self.state(now)

    def attempt_outcome(self, person, success):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO bond_expect(person,attempts,successes) "
                       "VALUES(?,1,?) ON CONFLICT(person) DO UPDATE SET "
                       "attempts=attempts+1,successes=successes+?",
                       (person, int(success), int(success)))

    def state(self, now=None):
        now = now or time.time()
        with self._db() as db:
            s = self._decay(self._s(db), now)
            rows = db.execute("SELECT * FROM bond_expect").fetchall()
        rates = [(r["person"], (r["successes"] + 1) / (r["attempts"] + 2))
                 for r in rows]
        best_person, best_rate = max(rates, key=lambda x: x[1],
                                     default=(None, 0.5))
        missing = {r["person"]: round(r["missing"], 3) for r in rows
                   if r["missing"] > 0.01}
        drive = s["deficit"] * best_rate
        return {"deficit": round(s["deficit"], 3),
                "pain": round(s["pain"], 3),
                "vigilance": round(s["vigilance"], 3),
                "chronic": round(s["chronic"], 3),
                "setpoint": round(s["setpoint"], 3),
                "missing": missing,
                "approach_bid": round(drive * best_rate
                                      * (1 - s["vigilance"] * 0.5), 3),
                "monitor_bid": round(drive * s["vigilance"]
                                     * (1 - best_rate), 3),
                "target": best_person,
                "cognitive_tax": round(s["chronic"] * s["vigilance"], 3),
                "neg_recall_weight": round(
                    1.0 + s["chronic"] * s["vigilance"], 3),
                "resigned": bool(s["deficit"] > 0.5 and best_rate < 0.3
                                 and s["chronic"] > 0.5)}

    def stats(self):
        st = self.state()
        with self._db() as db:
            contacts = db.execute("SELECT COUNT(*) FROM intake_log"
                                  ).fetchone()[0]
            bonds = db.execute("SELECT COUNT(*) FROM bond_expect"
                               ).fetchone()[0]
        return {"contacts": contacts, "bonds": bonds, **st}
