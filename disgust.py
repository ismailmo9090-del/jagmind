"""Disgust, contamination, purity (round 55).

Functional analogue: essence transfer, avoidance, expulsion,
cleansing, character-based rejection. Two learned channels --
bodily (illness/incorporation cost) and character (trust/norm
cost) -- feed one avoidance output; channel identity comes from
which lived cost followed, never keywords or elicitor lists.
Every entity carries expected_harm (fast expectancy, decays with
safe exposure and cleansing) separate from evaluative load (the
essence: acquired by pairing/contact, barely decays, reduced
mainly by counterconditioning) -- this split produces permanence
and sterilisation-insensitivity. Contact graph gives history
dependence: dose-insensitive transfer, chains with attenuation,
negativity asymmetry (easy to pollute, hard to purify).
Protectedness is learned purity: contamination cost grows
non-compensatorily. Habituation is channel-bounded; sensitisation
generalises across channels. Smoke-detector gain learned from
false-negative vs false-positive lived costs. Character evidence
routes to disgust/ostracism, consequence to anger drive.
"""
import math, sqlite3, threading, time


def _cos(a, b):
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class DisgustMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS dg_entity(
              entity TEXT PRIMARY KEY, bodily_load REAL DEFAULT 0,
              character_load REAL DEFAULT 0, expected_harm REAL DEFAULT 0,
              protectedness REAL DEFAULT 0, exposures INT DEFAULT 0,
              safe INT DEFAULT 0, harmful INT DEFAULT 0,
              hab_bodily REAL DEFAULT 0, hab_character REAL DEFAULT 0,
              last_seen REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS dg_contact(
              src TEXT, dst TEXT, dose REAL, transferred REAL, ts REAL,
              PRIMARY KEY(src,dst));
            CREATE TABLE IF NOT EXISTS dg_feature(
              entity TEXT, dim INT, val REAL, PRIMARY KEY(entity,dim));
            CREATE TABLE IF NOT EXISTS dg_param(
              k TEXT PRIMARY KEY, v REAL, n INT DEFAULT 0);
            """)
            for k, v in (("dose_floor", 0.5), ("transfer", 0.7),
                         ("neg_asym", 3.0), ("sensitization", 0.0),
                         ("fn_cost", 0.0), ("fp_cost", 0.0),
                         ("fn_n", 0.0), ("fp_n", 0.0)):
                db.execute("INSERT OR IGNORE INTO dg_param VALUES(?,?,0)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _param(self, db, k):
        return db.execute("SELECT v FROM dg_param WHERE k=?", (k,)).fetchone()[0]

    def _set_param(self, db, k, v):
        db.execute("UPDATE dg_param SET v=?,n=n+1 WHERE k=?", (v, k))

    def _ensure(self, db, entity):
        db.execute("INSERT OR IGNORE INTO dg_entity(entity) VALUES(?)",
                   (entity,))

    def _row(self, db, entity):
        self._ensure(db, entity)
        return db.execute("SELECT * FROM dg_entity WHERE entity=?",
                          (entity,)).fetchone()

    def observe(self, entity, features=None, bodily_cost=0.0,
                social_cost=0.0, benefit=0.0, intensity=0.0,
                controllable=1.0, loss=0.0, ts=None):
        ts = ts or time.time()
        with self.lock, self._db() as db:
            r = self._row(db, entity)
            bl, cl = r["bodily_load"], r["character_load"]
            eh = r["expected_harm"]
            harm = max(bodily_cost, social_cost)
            if bodily_cost > 0:
                bl += 0.35 * (bodily_cost - bl)
            if social_cost > 0:
                cl += 0.35 * (social_cost - cl)
            eh += 0.6 * (harm - eh)  # expectancy learns fast both ways
            if benefit > 0:  # counterconditioning moves essence, slowly
                bl -= 0.08 * benefit * bl
                cl -= 0.08 * benefit * cl
            prot = r["protectedness"]
            if loss > 0:
                prot += 0.3 * (loss - prot)
            hab_b, hab_c = r["hab_bodily"], r["hab_character"]
            safe = harm <= 0.01
            if safe and controllable > 0.5:
                if bl > 0.01:
                    hab_b += 0.15 * (1 - hab_b)
                if cl > 0.01:
                    hab_c += 0.15 * (1 - hab_c)
            if harm > 0.3 and (intensity > 0.7 and controllable < 0.5):
                sens = self._param(db, "sensitization")
                self._set_param(db, "sensitization",
                                sens + 0.25 * intensity)
            if harm > 0:  # false-negative cost lived
                n = self._param(db, "fn_n")
                cur = self._param(db, "fn_cost")
                self._set_param(db, "fn_cost", (cur * n + harm) / (n + 1))
                self._set_param(db, "fn_n", n + 1)
            db.execute(
                "UPDATE dg_entity SET bodily_load=?,character_load=?,"
                "expected_harm=?,protectedness=?,exposures=exposures+1,"
                "safe=safe+?,harmful=harmful+?,hab_bodily=?,"
                "hab_character=?,last_seen=? WHERE entity=?",
                (bl, cl, eh, prot, 1 if safe else 0, 0 if safe else 1,
                 hab_b, hab_c, ts, entity))
            if features:
                for i, v in enumerate(features):
                    db.execute("INSERT OR REPLACE INTO dg_feature "
                               "VALUES(?,?,?)", (entity, i, float(v)))

    def contact(self, src, dst, dose, ts=None):
        ts = ts or time.time()
        with self.lock, self._db() as db:
            s, d = self._row(db, src), self._row(db, dst)
            dose_floor = self._param(db, "dose_floor")
            transfer = self._param(db, "transfer")
            frac = transfer * (dose_floor
                               + (1 - dose_floor) * dose / (dose + 1))
            moved_b = s["bodily_load"] * frac
            moved_c = s["character_load"] * frac
            # purifying direction is weak: clean src barely cleans dst
            neg = self._param(db, "neg_asym")
            new_b = max(d["bodily_load"], moved_b) if moved_b > 0 else \
                d["bodily_load"] * (1 - frac / neg)
            new_c = max(d["character_load"], moved_c) if moved_c > 0 else \
                d["character_load"] * (1 - frac / neg)
            db.execute("UPDATE dg_entity SET bodily_load=?,character_load=? "
                       "WHERE entity=?", (new_b, new_c, dst))
            db.execute("INSERT OR REPLACE INTO dg_contact VALUES(?,?,?,?,?)",
                       (src, dst, dose, moved_b + moved_c, ts))
            return {"transferred_bodily": moved_b,
                    "transferred_character": moved_c}

    def cleanse(self, entity, efficacy_evidence, ts=None):
        with self.lock, self._db() as db:
            r = self._row(db, entity)
            neg = self._param(db, "neg_asym")
            eh = r["expected_harm"] * (1 - efficacy_evidence)
            bl = r["bodily_load"] * (1 - efficacy_evidence / (neg * 2))
            cl = r["character_load"] * (1 - efficacy_evidence / (neg * 2))
            db.execute("UPDATE dg_entity SET expected_harm=?,bodily_load=?,"
                       "character_load=? WHERE entity=?",
                       (eh, bl, cl, entity))
            return {"expected_harm": eh, "load": bl + cl}

    def countercondition(self, entity, benefit, ts=None):
        with self.lock, self._db() as db:
            r = self._row(db, entity)
            bl = r["bodily_load"] * (1 - 0.12 * benefit)
            cl = r["character_load"] * (1 - 0.12 * benefit)
            db.execute("UPDATE dg_entity SET bodily_load=?,character_load=? "
                       "WHERE entity=?", (bl, cl, entity))
            return {"load": bl + cl}

    def _features(self, db, entity):
        return [r[0] for r in db.execute(
            "SELECT val FROM dg_feature WHERE entity=? ORDER BY dim",
            (entity,))]

    def appraise(self, entity, character_evidence=0.0, consequence=0.0,
                 intent=0.0, recurrence=0.0, incorporated=0.0,
                 vulnerability=0.0, benefit_offer=0.0, ts=None):
        with self._db() as db:
            r = self._row(db, entity)
            feats = self._features(db, entity)
            sim_load_b = sim_load_c = hab_sim = 0.0
            if feats and r["exposures"] == 0:  # similarity generalises to novel entities only
                for other in db.execute(
                        "SELECT * FROM dg_entity WHERE entity!=?",
                        (entity,)).fetchall():
                    sim = _cos(feats, self._features(db, other["entity"]))
                    if sim > 0:
                        sim_load_b += sim * other["bodily_load"] * 0.3
                        sim_load_c += sim * other["character_load"] * 0.3
                        hab_sim += sim * max(other["hab_bodily"],
                                             other["hab_character"]) * 0.3
            sens = self._param(db, "sensitization")
            fn, fp = self._param(db, "fn_cost"), self._param(db, "fp_cost")
            gain = (fn / (fn + fp)) if (fn + fp) > 0 else 0.5
            gain *= (1 + vulnerability)
        bl = r["bodily_load"] + sim_load_b
        cl = r["character_load"] + sim_load_c
        hab = max(r["hab_bodily"], r["hab_character"]) + hab_sim
        disgust = (gain * (1 + sens) / (1 + hab)
                   * (bl + cl + character_evidence
                      * (intent + recurrence) / 2))
        anger_drive = consequence * (1 - character_evidence)
        load = bl + cl
        approach = (benefit_offer - r["expected_harm"]
                    - load * (1 + r["protectedness"] ** 2))
        return {"disgust_drive": disgust, "anger_drive": anger_drive,
                "avoidance": disgust * (1 - incorporated),
                "expulsion": disgust * incorporated,
                "cleansing_urge": disgust * incorporated
                + cl * r["protectedness"],
                "ostracism": cl * gain, "approach": approach,
                "load": load, "bodily_load": bl, "character_load": cl,
                "expected_harm": r["expected_harm"],
                "protectedness": r["protectedness"], "gain": gain}

    def contamination_map(self, entity, max_hops=3):
        seen, frontier = {entity: 1.0}, [entity]
        with self._db() as db:
            transfer = self._param(db, "transfer")
            for _ in range(max_hops):
                nxt = []
                for node in frontier:
                    for (dst,) in db.execute(
                            "SELECT dst FROM dg_contact WHERE src=?",
                            (node,)):
                        if dst not in seen:
                            seen[dst] = seen[node] * transfer
                            nxt.append(dst)
                frontier = nxt
        return seen

    def stats(self):
        with self._db() as db:
            agg = db.execute(
                "SELECT COUNT(*),COALESCE(AVG(bodily_load),0),"
                "COALESCE(AVG(character_load),0),"
                "COALESCE(MAX(protectedness),0) FROM dg_entity").fetchone()
            contacts = db.execute("SELECT COUNT(*) FROM dg_contact"
                                  ).fetchone()[0]
            params = {k: round(self._param(db, k), 3) for k in
                      ("dose_floor", "transfer", "neg_asym",
                       "sensitization", "fn_cost", "fp_cost")}
        return {"entities": agg[0], "contacts": contacts,
                "mean_bodily_load": round(agg[1], 3),
                "mean_character_load": round(agg[2], 3),
                "max_protectedness": round(agg[3], 3), "params": params}
