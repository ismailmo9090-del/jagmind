"""Self-conscious emotions (round 48).

Shame/guilt/embarrassment/pride require self-representation
evaluated against identity standards, then attribution of scope,
stability and controllability (Tracy & Robins). Shame: global+
stable, withdraw/defend -- but reparability flips shame to
constructive approach (Leach & Cidam). Guilt: specific+unstable+
controllable behaviour, repair. Embarrassment: audience-dependent,
low harm, appeasement. Authentic pride: merited effort/evidence,
audience-invariant feeling. Hubris modelled as credit-gap/display
risk, not confident felt emotion. Audience amplifies, never
classifies. Norm strength per community learned from sanctions.
Spiral load discharges on corrective evidence, not time.
"""
import math, sqlite3, threading, time

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class SelfConsciousMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sce_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, domain TEXT,
              community TEXT, context TEXT, congruence REAL,
              identity_rel REAL, internality REAL, scope REAL,
              stability REAL, controllability REAL, audience REAL,
              harm REAL, effort REAL, evidence REAL, claimed REAL,
              witnessed REAL, shame REAL, guilt REAL,
              embarrassment REAL, authentic REAL, hubris REAL);
            CREATE TABLE IF NOT EXISTS sce_stats(
              key TEXT PRIMARY KEY, repair_ok REAL DEFAULT 0,
              repair_bad REAL DEFAULT 0, sanction_sum REAL DEFAULT 0,
              sanction_n REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sce_learn(
              key TEXT PRIMARY KEY, value REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sce_spiral(
              id INTEGER PRIMARY KEY CHECK(id=1), load REAL DEFAULT 0);
            INSERT OR IGNORE INTO sce_spiral(id) VALUES(1);
            INSERT OR IGNORE INTO sce_learn(key) VALUES('log_audience_gain');
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _stat(self, db, key):
        db.execute("INSERT OR IGNORE INTO sce_stats(key) VALUES(?)", (key,))
        return db.execute("SELECT repair_ok,repair_bad,sanction_sum,"
                          "sanction_n FROM sce_stats WHERE key=?",
                          (key,)).fetchone()

    def appraise(self, domain, community, congruence, identity_rel=1.0,
                 internality=1.0, scope=0.5, stability=0.5,
                 controllability=0.5, audience=0.0, harm=0.0, effort=0.0,
                 evidence=0.0, claimed=0.0, witnessed=0.0):
        with self.lock, self._db() as db:
            rows = db.execute("SELECT domain,congruence FROM sce_episodes").fetchall()
            if rows:
                doms = {r[0] for r in rows}
                neg = {r[0] for r in rows if r[1] < 0}
                hist_scope = len(neg) / len(doms)
                hist_stab = sum(r[0] == domain for r in rows) / len(rows)
                n = len(rows)
                scope = (scope + n * hist_scope) / (n + 1)
                stability = (stability + n * hist_stab) / (n + 1)
            ok, bad, ss, sn = self._stat(db, f"{community}:{domain}")
            ok2, bad2, _, _ = self._stat(db, domain)
            reparability = (ok + ok2 + 1) / (ok + ok2 + bad + bad2 + 2)
            norm = 1 + (ss / sn if sn else 0.0)
            gain = math.exp(db.execute(
                "SELECT value FROM sce_learn WHERE key='log_audience_gain'"
            ).fetchone()[0])
            load = db.execute("SELECT load FROM sce_spiral WHERE id=1").fetchone()[0]
        spiral = 1 + load / (1 + load)
        neg = max(0.0, -congruence) * identity_rel * internality * norm
        pos = max(0.0, congruence) * identity_rel * internality * norm
        gs = _clip(scope) * _clip(stability)
        shame = neg * gs * (1 + gain * audience) * spiral
        guilt = neg * (1 - gs) * _clip(controllability) * (1 + harm)
        embarrassment = (identity_rel * max(0.0, -congruence) * audience
                         * (1 - _clip(harm)) * (1 - gs) * norm)
        credit_gap = max(0.0, claimed - witnessed)
        authentic = pos * effort * evidence * (1 - credit_gap)
        hubris = pos * gs * max(credit_gap, claimed * (1 - evidence))
        return {"scope": round(scope, 3), "stability": round(stability, 3),
                "reparability": round(reparability, 3),
                "norm": round(norm, 3),
                "shame": round(shame, 3), "guilt": round(guilt, 3),
                "embarrassment": round(embarrassment, 3),
                "authentic_pride": round(authentic, 3),
                "hubris_risk": round(hubris, 3),
                "repair": round((guilt + shame) * reparability
                                - shame * (1 - reparability), 3),
                "withdraw": round(shame * (1 - reparability)
                                  + embarrassment * (1 - reparability), 3),
                "appease": round(embarrassment
                                 + shame * audience * reparability, 3),
                "share": round(authentic, 3),
                "defend": round(shame * (1 - reparability) * audience, 3)}

    def record(self, context="", **e):
        a = self.appraise(**e)
        with self.lock, self._db() as db:
            cur = db.execute(
                "INSERT INTO sce_episodes(ts,domain,community,context,"
                "congruence,identity_rel,internality,scope,stability,"
                "controllability,audience,harm,effort,evidence,claimed,"
                "witnessed,shame,guilt,embarrassment,authentic,hubris) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (time.time(), e["domain"], e["community"], context,
                 e["congruence"], e.get("identity_rel", 1),
                 e.get("internality", 1), a["scope"], a["stability"],
                 e.get("controllability", 0.5), e.get("audience", 0),
                 e.get("harm", 0), e.get("effort", 0), e.get("evidence", 0),
                 e.get("claimed", 0), e.get("witnessed", 0), a["shame"],
                 a["guilt"], a["embarrassment"], a["authentic_pride"],
                 a["hubris_risk"]))
            return cur.lastrowid, a

    def outcome(self, ep_id, devaluation=0.0, sanction=None,
                repair_attempted=False, repair_accepted=None, lr=0.1):
        with self.lock, self._db() as db:
            dom, com, aud, shame = db.execute(
                "SELECT domain,community,audience,shame FROM sce_episodes "
                "WHERE id=?", (ep_id,)).fetchone()
            for k in (f"{com}:{dom}", dom):
                self._stat(db, k)
                if repair_attempted:
                    col = "repair_ok" if repair_accepted else "repair_bad"
                    db.execute(f"UPDATE sce_stats SET {col}={col}+1 "
                               "WHERE key=?", (k,))
                if sanction is not None and ":" in k:
                    db.execute("UPDATE sce_stats SET sanction_sum="
                               "sanction_sum+?,sanction_n=sanction_n+1 "
                               "WHERE key=?", (sanction, k))
            db.execute("UPDATE sce_learn SET value=value+? WHERE "
                       "key='log_audience_gain'",
                       (lr * (devaluation - shame) * aud,))
            if repair_accepted:
                db.execute("UPDATE sce_spiral SET load=load*(1-?) WHERE id=1",
                           (float(repair_accepted),))
            load = db.execute("SELECT load FROM sce_spiral WHERE id=1").fetchone()[0]
        return {"spiral_load": round(load, 3)}

    def revisit(self, ep_id, corrective=0.0):
        """Rumination without new information feeds the spiral;
        corrective evidence discharges it."""
        with self.lock, self._db() as db:
            shame = db.execute("SELECT shame FROM sce_episodes WHERE id=?",
                               (ep_id,)).fetchone()[0]
            db.execute("UPDATE sce_spiral SET load=load*(1-?)+?*(1-?) "
                       "WHERE id=1", (corrective, shame, corrective))
            load = db.execute("SELECT load FROM sce_spiral WHERE id=1").fetchone()[0]
        return round(load, 3)

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM sce_episodes").fetchone()[0]
            load = db.execute("SELECT load FROM sce_spiral WHERE id=1").fetchone()[0]
        return {"episodes": n, "spiral_load": round(load, 3)}
