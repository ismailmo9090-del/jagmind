"""Loss adaptation (round 47) -- functional analogue, not human grief.

Bond persists; presence-expectation is relearned per context only
by confronted absence there. Permanence (semantic fact) conflicts
with episodic expectation: their product x bond is the searching
bid (gone-but-everlasting). Orientation oscillates between
loss-processing and restoration by bid competition with fatigue
(Stroebe & Schut dual process), never stages. Continuing bond
integrates as memory, lowering searching not bond. Avoidance is
structural: unvisited contexts keep stale expectations, so
reminders resurge. Anticipatory forecast builds preparedness but
does not pre-pay post-loss learning. Never claims to grieve.
"""
import math, sqlite3, threading

class LossMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.t = 0
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS loss_bonds(
              person TEXT PRIMARY KEY, bond REAL DEFAULT 0,
              permanence REAL DEFAULT 0, forecast REAL DEFAULT 0,
              integrated REAL DEFAULT 0, bond_acts INTEGER DEFAULT 0,
              lo_fatigue REAL DEFAULT 0, ro_fatigue REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS loss_contexts(
              person TEXT, context TEXT, expected REAL DEFAULT 0,
              seen INTEGER DEFAULT 0, confronted INTEGER DEFAULT 0,
              PRIMARY KEY(person,context));
            CREATE TABLE IF NOT EXISTS loss_roles(
              role TEXT PRIMARY KEY, holder TEXT, load REAL DEFAULT 0,
              coverage REAL DEFAULT 0, attempts INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS loss_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, person TEXT,
              context TEXT, orientation TEXT, yearning REAL,
              searching REAL, role_gap REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def learn_presence(self, person, context, present, bond=0.5):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO loss_bonds(person,bond) VALUES(?,?) "
                       "ON CONFLICT(person) DO UPDATE SET bond=excluded.bond",
                       (person, bond))
            r = db.execute("SELECT expected,seen,confronted FROM "
                           "loss_contexts WHERE person=? AND context=?",
                           (person, context)).fetchone()
            exp, seen, conf = (r[0], r[1], r[2]) if r else (0.0, 0, 0)
            exp += ((1.0 if present else 0.0) - exp) / (seen + 1)
            db.execute("INSERT OR REPLACE INTO loss_contexts VALUES(?,?,?,?,?)",
                       (person, context, exp, seen + 1, conf))
        return round(exp, 3)

    def add_role(self, role, holder, load):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO loss_roles(role,holder,load) VALUES(?,?,?) "
                       "ON CONFLICT(role) DO UPDATE SET holder=excluded.holder,"
                       "load=excluded.load", (role, holder, load))

    def forecast_loss(self, person, p):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO loss_bonds(person,forecast) VALUES(?,?) "
                       "ON CONFLICT(person) DO UPDATE SET forecast=excluded.forecast",
                       (person, p))

    def confirm_permanent_loss(self, person):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO loss_bonds(person,permanence) VALUES(?,1) "
                       "ON CONFLICT(person) DO UPDATE SET permanence=1,forecast=0",
                       (person,))

    def _bond(self, db, person):
        r = db.execute("SELECT * FROM loss_bonds WHERE person=?",
                       (person,)).fetchone()
        if r is None:
            db.execute("INSERT INTO loss_bonds(person) VALUES(?)", (person,))
            r = db.execute("SELECT * FROM loss_bonds WHERE person=?",
                           (person,)).fetchone()
        return dict(r)

    def _expected(self, db, person, context):
        r = db.execute("SELECT expected,confronted FROM loss_contexts "
                       "WHERE person=? AND context=?",
                       (person, context)).fetchone()
        return (r[0], r[1]) if r else (0.0, 0)

    def role_gap(self, person):
        with self._db() as db:
            v = db.execute("SELECT COALESCE(SUM(load*(1-coverage)),0) FROM "
                           "loss_roles WHERE holder=?", (person,)).fetchone()[0]
        return round(v, 3)

    def yearning(self, person, context):
        with self._db() as db:
            b = self._bond(db, person)
            exp, _ = self._expected(db, person, context)
        conflict = max(b["permanence"], b["forecast"]) * exp * b["bond"]
        return {"yearning": round(conflict, 3),
                "searching": round(conflict * (1 - b["integrated"]), 3),
                "expected": round(exp, 3), "bond": b["bond"],
                "integrated": round(b["integrated"], 3)}

    def tick(self, person, context, task_load=0.5, bond_act=False,
             dream=False):
        self.t += 1
        with self.lock, self._db() as db:
            b = self._bond(db, person)
            exp, confronted = self._expected(db, person, context)
            y = self.yearning(person, context)
            gap = self.role_gap(person)
            lo_bid, ro_bid = y["searching"], gap * task_load
            orient = "loss" if lo_bid - b["lo_fatigue"] >= \
                ro_bid - b["ro_fatigue"] else "restore"
            if dream:
                orient = "loss"
            integ, acts = b["integrated"], b["bond_acts"]
            lo_f, ro_f = b["lo_fatigue"], b["ro_fatigue"]
            if orient == "loss":
                if b["permanence"] == 1 and not dream:
                    exp += (0.0 - exp) / (confronted + 2)
                    db.execute("UPDATE loss_contexts SET expected=?,"
                               "confronted=? WHERE person=? AND context=?",
                               (exp, confronted + 1, person, context))
                if bond_act or dream:
                    integ += (1 - integ) / (acts + 2); acts += 1
                lo_f += lo_bid
                ro_f *= confronted / (confronted + 1) if confronted else 0
            else:
                r = db.execute("SELECT role,coverage,attempts FROM loss_roles "
                               "WHERE holder=? ORDER BY load*(1-coverage) "
                               "DESC LIMIT 1", (person,)).fetchone()
                if r:
                    cov = r[1] + (1 - r[1]) / (r[2] + 2)
                    db.execute("UPDATE loss_roles SET coverage=?,attempts=? "
                               "WHERE role=?", (cov, r[2] + 1, r[0]))
                ro_f += ro_bid
                lo_f *= 0.5
            db.execute("UPDATE loss_bonds SET integrated=?,bond_acts=?,"
                       "lo_fatigue=?,ro_fatigue=? WHERE person=?",
                       (integ, acts, lo_f, ro_f, person))
            db.execute("INSERT INTO loss_events(person,context,orientation,"
                       "yearning,searching,role_gap) VALUES(?,?,?,?,?,?)",
                       (person, context, orient, y["yearning"],
                        y["searching"], gap))
        return {"orientation": orient, "yearning": y["yearning"],
                "searching": y["searching"], "role_gap": gap}

    def meaning(self, person):
        with self._db() as db:
            b = self._bond(db, person)
            rows = db.execute("SELECT expected,confronted FROM loss_contexts "
                              "WHERE person=?", (person,)).fetchall()
        if not b["permanence"]:
            return 0.0
        total = sum(r[0] for r in rows) or 1.0
        updated = sum(r[0] for r in rows if r[1] > 0)
        return round((updated / total) * (0.5 + 0.5 * b["integrated"]), 3)

    def specificity(self, person, context, other_reward_response):
        mine = self.yearning(person, context)["yearning"]
        with self._db() as db:
            others = [r[0] for r in db.execute(
                "SELECT person FROM loss_bonds WHERE person!=?", (person,))]
        other = sum(self.yearning(p, context)["yearning"] for p in others)
        concentration = mine / (mine + other) if mine + other else 0.0
        return {"concentration": round(concentration, 3),
                "global_blunting": round(1 - other_reward_response, 3),
                "note": "indices only, never a diagnosis"}

    def stats(self):
        with self._db() as db:
            bonds = [dict(r) for r in db.execute(
                "SELECT person,bond,permanence,integrated FROM loss_bonds")]
        return {"bonds": bonds,
                "note": "functional analogue of loss adaptation; "
                        "no human grief is claimed"}
