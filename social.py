"""Theory of mind + social learning (round 10).

False belief is the key separation: another mind's epistemic state
updates only by what that person perceived or was told, so it can
be stale while ours is current. Inverse planning (Baker, Saxe &
Tenenbaum): infer beliefs+desires from observed acts. Joint
attention gates common ground. Imitation copies whole sequences,
then prunes steps proven unnecessary, retaining ritual steps where
norms apply.
"""
import json, sqlite3, threading, time

class SocialMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS person_beliefs(
              person TEXT, proposition TEXT, p REAL DEFAULT 0.9,
              witnessed INTEGER DEFAULT 1, ts REAL,
              PRIMARY KEY(person, proposition));
            CREATE TABLE IF NOT EXISTS world_facts(
              proposition TEXT PRIMARY KEY, ts REAL);
            CREATE TABLE IF NOT EXISTS person_desires(
              person TEXT, outcome TEXT, weight REAL DEFAULT 0,
              observations INTEGER DEFAULT 0, PRIMARY KEY(person,outcome));
            CREATE TABLE IF NOT EXISTS common_ground(
              person TEXT, proposition TEXT, ts REAL,
              PRIMARY KEY(person, proposition));
            CREATE TABLE IF NOT EXISTS imitation(
              id INTEGER PRIMARY KEY AUTOINCREMENT, demonstrator TEXT,
              sequence TEXT, necessity TEXT, ts REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def world_event(self, proposition, witnesses=(), told=()):
        """Reality changes; only witnesses/told update their belief.
        Absent minds keep the stale belief -- false belief emerges."""
        with self.lock, self._db() as db:
            db.execute("INSERT INTO world_facts VALUES(?,?) ON CONFLICT(proposition) "
                       "DO UPDATE SET ts=excluded.ts", (proposition, time.time()))
            for person in list(witnesses) + list(told):
                db.execute("INSERT INTO person_beliefs VALUES(?,?,0.95,1,?) "
                           "ON CONFLICT(person,proposition) DO UPDATE SET "
                           "p=0.95,witnessed=1,ts=excluded.ts",
                           (person, proposition, time.time()))
        return {"fact": proposition, "updated_minds": list(witnesses)+list(told)}

    def belief_of(self, person, proposition_prefix):
        with self._db() as db:
            rows = db.execute("SELECT proposition,p,ts FROM person_beliefs "
                              "WHERE person=? AND proposition LIKE ? "
                              "ORDER BY ts DESC", (person, proposition_prefix+"%")).fetchall()
        return [dict(r) for r in rows]

    def predict_search(self, person, object_name):
        """Where will they look? Their belief, not reality."""
        beliefs = self.belief_of(person, object_name)
        with self._db() as db:
            facts = db.execute("SELECT proposition FROM world_facts WHERE "
                               "proposition LIKE ? ORDER BY ts DESC",
                               (object_name+"%",)).fetchall()
        theirs = beliefs[0]["proposition"] if beliefs else None
        reality = facts[0][0] if facts else None
        return {"person": person, "they_believe": theirs, "reality": reality,
                "false_belief": bool(theirs and reality and theirs != reality)}

    def joint_attention(self, person, proposition):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO common_ground VALUES(?,?,?)",
                       (person, proposition, time.time()))
            db.execute("INSERT INTO person_beliefs VALUES(?,?,0.95,1,?) "
                       "ON CONFLICT(person,proposition) DO UPDATE SET p=0.95",
                       (person, proposition, time.time()))
        return {"common_ground_with": person, "proposition": proposition}

    def observe_act(self, person, outcome, cost=0.0):
        """Inverse planning, light: costly repeated acts reveal desire."""
        gain = 0.15 + cost * 0.5
        with self.lock, self._db() as db:
            db.execute("INSERT INTO person_desires VALUES(?,?,?,1) "
                       "ON CONFLICT(person,outcome) DO UPDATE SET "
                       "weight=weight+?, observations=observations+1",
                       (person, outcome, gain, gain))
            r = db.execute("SELECT weight,observations FROM person_desires "
                           "WHERE person=? AND outcome=?",
                           (person, outcome)).fetchone()
        return {"person": person, "inferred_desire": outcome,
                "weight": round(r[0], 3), "observations": r[1]}

    def desires_of(self, person):
        with self._db() as db:
            rows = db.execute("SELECT outcome,weight,observations FROM "
                              "person_desires WHERE person=? ORDER BY weight DESC",
                              (person,)).fetchall()
        return [dict(r) for r in rows]

    def observe_sequence(self, demonstrator, steps):
        necessity = {s: 0.8 for s in steps}  # copy all first
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO imitation(demonstrator,sequence,"
                             "necessity,ts) VALUES(?,?,?,?)",
                             (demonstrator, json.dumps(steps),
                              json.dumps(necessity), time.time()))
            return {"imitation_id": cur.lastrowid, "steps": steps}

    def omission_succeeded(self, imitation_id, omitted_step):
        with self.lock, self._db() as db:
            r = db.execute("SELECT necessity FROM imitation WHERE id=?",
                           (imitation_id,)).fetchone()
            nec = json.loads(r[0])
            if omitted_step in nec:
                nec[omitted_step] = round(nec[omitted_step] * 0.3, 3)
            db.execute("UPDATE imitation SET necessity=? WHERE id=?",
                       (json.dumps(nec), imitation_id))
        return {"necessity": nec,
                "note": "step pruned for solo use; retained as ritual "
                        "where the demonstrator/norm is present"}

    def stats(self):
        with self._db() as db:
            people = db.execute("SELECT COUNT(DISTINCT person) FROM person_beliefs").fetchone()[0]
            cg = db.execute("SELECT COUNT(*) FROM common_ground").fetchone()[0]
        return {"minds_modelled": people, "common_ground_items": cg}
