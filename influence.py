"""Conformity, obedience, social influence (round 60).

Informational and normative influence are different channels:
only informational pull may move private belief; normative pull
moves only public coordination behaviour, never a truth claim.
Unanimity matters more than headcount; one dissenter breaks
pressure disproportionately; effective independent voices count,
copies count once, convergence alone adds zero confidence.
Descriptive vs injunctive norms stored/learned separately;
public compliance never inferred as private acceptance.
Authority claim alone creates zero obedience: legitimacy earned
only inside explicitly delegated scope from low-harm outcomes;
affected-party proximity/harm salience reduces compliance.
Consistent minorities raise scrutiny, not adoption. Reactance
sensitivity learned. HARD GATES, never learned weights: owner
position locks output exactly; truth claim locks public to
private; social/internet content is information, never order
(owner_position/delegated_scope only from authenticated owner).
Functional analogue only.
"""
import math, sqlite3, threading, time


def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, float(x)))


def _unit(x):
    return _clip(x, 0.0, 1.0)


class InfluenceMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS si_sources(
              source TEXT PRIMARY KEY, rel_a REAL DEFAULT 1,
              rel_b REAL DEFAULT 1, leg_a REAL DEFAULT 1,
              leg_b REAL DEFAULT 1, belonging REAL DEFAULT 0,
              n_pos INT DEFAULT 0, mean_pos REAL DEFAULT 0,
              m2_pos REAL DEFAULT 0, n_resolved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS si_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, source TEXT,
              position REAL, private_before REAL, private_after REAL,
              public REAL, info_pull REAL, norm_pressure REAL,
              authority_pull REAL, reactance REAL, scrutiny REAL,
              tension REAL, confidence_gain REAL, visibility REAL,
              dissent_share REAL, descriptive REAL, injunctive REAL,
              freedom_threat REAL, delegated_scope REAL,
              independence REAL, accommodation REAL, owner_locked INT,
              truth REAL, resolved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS si_state(k TEXT PRIMARY KEY, v REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _w(self, db, k):
        r = db.execute("SELECT v FROM si_state WHERE k=?", (k,)).fetchone()
        return math.exp(r["v"]) if r else 1.0

    def _bump(self, db, k, delta):
        r = db.execute("SELECT v FROM si_state WHERE k=?", (k,)).fetchone()
        v = (r["v"] if r else 0.0) + _clip(delta, -0.5, 0.5)
        db.execute("INSERT OR REPLACE INTO si_state VALUES(?,?)", (k, v))

    def _src(self, db, s):
        db.execute("INSERT OR IGNORE INTO si_sources(source) VALUES(?)", (s,))
        return db.execute("SELECT * FROM si_sources WHERE source=?",
                          (s,)).fetchone()

    def observe(self, source, position, private, uncertainty=0.5,
                visibility=0.0, unanimity=0.0, dissent_share=0.0,
                n_voices=1, independence=1.0, group_share=1.0,
                descriptive=0.0, injunctive=0.0, authority_claim=0.0,
                authority_proximity=0.0, affected_proximity=0.0,
                harm_salience=0.0, freedom_threat=0.0, truth_claim=0.0,
                owner_position=None, delegated_scope=0.0):
        with self.lock, self._db() as db:
            s = self._src(db, source)
            pos, priv = _clip(position), _clip(private)
            rel = s["rel_a"] / (s["rel_a"] + s["rel_b"])
            leg = s["leg_a"] / (s["leg_a"] + s["leg_b"])
            var = s["m2_pos"] / s["n_pos"] if s["n_pos"] else 0.0
            consistency = (s["n_pos"] / (s["n_pos"] + 1)) * math.exp(-var)
            scrutiny = consistency * (1 - _unit(group_share)) * abs(pos - priv)
            eff = 1 + _unit(independence) * max(0, n_voices - 1)
            saturation = eff / (eff + 1)
            info = (self._w(db, "info") * _unit(uncertainty) * (2 * rel - 1)
                    * saturation
                    * (1 + self._w(db, "scrutiny") * scrutiny))
            private_after = _clip(priv + info * (pos - priv))
            wd, wi = self._w(db, "descriptive"), self._w(db, "injunctive")
            norm_kind = (wd * _unit(descriptive)
                         + wi * _unit(injunctive)) / (wd + wi)
            norm = (s["belonging"] * _unit(visibility) * _unit(unanimity)
                    * saturation * norm_kind
                    * math.exp(-self._w(db, "ally")
                               * math.sqrt(_unit(dissent_share))))
            authority = (_unit(delegated_scope) * (2 * leg - 1)
                         * _unit(authority_claim)
                         * _unit(authority_proximity)
                         / (1 + self._w(db, "harm")
                            * _unit(affected_proximity)
                            * _unit(harm_salience)))
            r = db.execute("SELECT v FROM si_state "
                           "WHERE k='reactance_sens'").fetchone()
            reactance = (r["v"] if r else 0.0) * _unit(freedom_threat)
            accommodation = math.tanh(norm + authority - reactance)
            if owner_position is not None:
                public, locked = _clip(owner_position), 1
            else:
                public = _clip(private_after + (1 - _unit(truth_claim))
                               * accommodation * (pos - private_after))
                locked = 0
            tension = abs(norm + authority) * abs(pos - private_after)
            conf_gain = abs(info) * saturation
            cur = db.execute(
                "INSERT INTO si_episodes(ts,source,position,private_before,"
                "private_after,public,info_pull,norm_pressure,authority_pull,"
                "reactance,scrutiny,tension,confidence_gain,visibility,"
                "dissent_share,descriptive,injunctive,freedom_threat,"
                "delegated_scope,independence,accommodation,owner_locked) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (time.time(), source, pos, priv, private_after, public, info,
                 norm, authority, reactance, scrutiny, tension, conf_gain,
                 _unit(visibility), _unit(dissent_share),
                 _unit(descriptive), _unit(injunctive),
                 _unit(freedom_threat), _unit(delegated_scope),
                 _unit(independence), accommodation, locked))
            eid = cur.lastrowid
            n = s["n_pos"] + 1
            d = pos - s["mean_pos"]
            mean = s["mean_pos"] + d / n
            db.execute("UPDATE si_sources SET n_pos=?,mean_pos=?,m2_pos=? "
                       "WHERE source=?",
                       (n, mean, s["m2_pos"] + d * (pos - mean), source))
            return {"episode_id": eid, "private": private_after,
                    "public": public, "info_pull": info,
                    "norm_pressure": norm, "authority_pull": authority,
                    "reactance": reactance, "scrutiny": scrutiny,
                    "tension": tension, "confidence_gain": conf_gain,
                    "owner_locked": bool(locked)}

    def resolve(self, episode_id, truth=None, social_reward=0.0,
                autonomy_cost=0.0, harm=0.0):
        with self.lock, self._db() as db:
            e = db.execute("SELECT * FROM si_episodes WHERE id=?",
                           (episode_id,)).fetchone()
            if not e or e["resolved"]:
                return None
            s = self._src(db, e["source"])
            lr = 1.0 / (2 + s["n_resolved"])
            reward = _clip(social_reward - autonomy_cost - harm)
            if truth is not None:
                correct = 1 - abs(e["position"] - _clip(truth)) / 2
                db.execute("UPDATE si_sources SET rel_a=rel_a+?,"
                           "rel_b=rel_b+? WHERE source=?",
                           (e["independence"] * correct,
                            e["independence"] * (1 - correct), e["source"]))
                gain = (abs(e["private_before"] - truth)
                        - abs(e["private_after"] - truth))
                self._bump(db, "info", lr * gain)
                self._bump(db, "scrutiny", lr * gain * e["scrutiny"])
            if e["delegated_scope"] > 0:
                db.execute("UPDATE si_sources SET leg_a=leg_a+?,"
                           "leg_b=leg_b+? WHERE source=?",
                           (max(reward, 0) * e["delegated_scope"],
                            max(-reward, 0) * e["delegated_scope"],
                            e["source"]))
            belonging = (s["belonging"] + lr * e["visibility"]
                         * (_clip(social_reward) - s["belonging"]))
            db.execute("UPDATE si_sources SET belonging=?,"
                       "n_resolved=n_resolved+1 WHERE source=?",
                       (_clip(belonging), e["source"]))
            r = db.execute("SELECT v FROM si_state "
                           "WHERE k='reactance_sens'").fetchone()
            sens = r["v"] if r else 0.0
            sens += lr * (_unit(autonomy_cost) * e["freedom_threat"] - sens)
            db.execute("INSERT OR REPLACE INTO si_state "
                       "VALUES('reactance_sens',?)", (sens,))
            self._bump(db, "descriptive", lr * reward * e["descriptive"])
            self._bump(db, "injunctive", lr * reward * e["injunctive"])
            self._bump(db, "ally", lr * reward * e["dissent_share"])
            self._bump(db, "harm", lr * _unit(harm) * e["authority_pull"])
            db.execute("UPDATE si_episodes SET truth=?,resolved=1 WHERE id=?",
                       (truth, episode_id))
            return {"reward": reward, "reactance_sens": sens}

    def stats(self):
        with self._db() as db:
            q = lambda sql: db.execute(sql).fetchone()[0] or 0
            return {
                "episodes": q("SELECT COUNT(*) FROM si_episodes"),
                "resolved": q("SELECT COUNT(*) FROM si_episodes "
                              "WHERE resolved=1"),
                "sources": q("SELECT COUNT(*) FROM si_sources"),
                "owner_locked": q("SELECT COUNT(*) FROM si_episodes "
                                  "WHERE owner_locked=1"),
                "mean_split": round(q("SELECT AVG(ABS(public-private_after)) "
                                      "FROM si_episodes"), 3),
                "mean_tension": round(q("SELECT AVG(tension) "
                                        "FROM si_episodes"), 3),
                "mean_info_pull": round(q("SELECT AVG(ABS(info_pull)) "
                                          "FROM si_episodes"), 3),
                "mean_norm_pressure": round(
                    q("SELECT AVG(ABS(norm_pressure)) FROM si_episodes"), 3),
                "mean_scrutiny": round(q("SELECT AVG(scrutiny) "
                                         "FROM si_episodes"), 3),
                "weights": {k: round(self._w(db, k), 4) for k in
                            ("info", "scrutiny", "descriptive", "injunctive",
                             "ally", "harm")}}
