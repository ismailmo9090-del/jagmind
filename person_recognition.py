"""Person recognition analogue: identity resolution upstream of
attribution/mentalizing. biometric_identification=False always.

Inputs are opaque person IDs + abstract numeric vectors supplied by the
caller (agent/avatar appearance descriptors). No image input, no
embedding extraction, no identification of real people, no facial-
recognition templates: only a running centroid + variance per identity
node, never raw exemplars. Real biometric embeddings must not be fed in.

Featural vs configural channels separate (inversion discount on the
configural channel learned, sign/size from outcomes); face-space density
(crowding/typicality) makes individuation harder in dense regions as
learned; person identity node with modality convergence (face/voice),
voice weaker and congruence learned; familiarity (graded match) vs
recollection (context reinstatement) separate channels; name binding is
a single arbitrary link while semantic links get associative context
support, so tip-of-the-tongue emerges structurally; drift robustness
grows with varied familiar exposure as learned; uncanny eeriness proxy
from realism inconsistency vs category uncertainty, zero-start weights
decided by own aesthetic outcomes, never a felt claim. recognize()
takes no cohort argument; own-error audit is measure-only. Ability
profile (configural reliance, inversion cost, criterion) is measured
parameters, never a preset label.
"""
import json, math, sqlite3, threading, time

def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def _dist(a, b):
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(n)) / n)

def _cos(a, b):
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(x * x for x in a[:n]))
    nb = math.sqrt(sum(x * x for x in b[:n]))
    return dot / (na * nb) if na and nb else 0.0

LR = 0.2
WEIGHTS = ("w_feat", "w_config", "w_inv", "w_voice", "w_cong", "w_dens",
           "w_rob", "w_theta", "w_assoc", "w_unc", "w_cat")

class PersonRecognitionMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS prec_person(person TEXT PRIMARY KEY,
              feat_json TEXT, config_json TEXT, voice_json TEXT,
              var REAL DEFAULT 0, n INT DEFAULT 0, fam REAL DEFAULT 0,
              last_ts REAL);
            CREATE TABLE IF NOT EXISTS prec_link(person TEXT, kind TEXT,
              token TEXT, strength REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(person,kind,token));
            CREATE TABLE IF NOT EXISTS prec_episode(id INTEGER PRIMARY KEY
              AUTOINCREMENT, person TEXT, ctx_json TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS prec_w(k TEXT PRIMARY KEY,
              w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS prec_trial(id INTEGER PRIMARY KEY
              AUTOINCREMENT, pred TEXT, payload_json TEXT, correct INT,
              ts REAL);
            CREATE TABLE IF NOT EXISTS prec_audit(cohort TEXT PRIMARY KEY,
              n INT DEFAULT 0, errors INT DEFAULT 0,
              conf_sum REAL DEFAULT 0, exposure INT DEFAULT 0);
            """)
            for k in WEIGHTS:
                db.execute("INSERT OR IGNORE INTO prec_w(k) VALUES(?)", (k,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _weights(self, db):
        return {r["k"]: r["w"] for r in db.execute("SELECT * FROM prec_w")}

    def _learn_w(self, db, k, delta):
        db.execute("UPDATE prec_w SET w=w+?,n=n+1 WHERE k=?", (delta, k))

    def enrol(self, person, feat, config, voice=None, name_token=None,
              semantic_tokens=(), context=None):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM prec_person WHERE person=?",
                           (str(person),)).fetchone()
            if r is None:
                db.execute("INSERT INTO prec_person VALUES(?,?,?,?,0,1,0,?)",
                           (str(person), json.dumps(feat), json.dumps(config),
                            json.dumps(voice) if voice else None,
                            time.time()))
            else:
                alpha = max(0.05, 1 / (1 + 0.1 * r["n"]))
                def ema(old_json, new):
                    if new is None:
                        return old_json
                    old = json.loads(old_json) if old_json else new
                    return json.dumps([o + alpha * (n - o)
                                       for o, n in zip(old, new)])
                var = r["var"] + alpha * (_dist(feat, json.loads(
                    r["feat_json"])) - r["var"])
                db.execute("UPDATE prec_person SET feat_json=?,config_json=?,"
                           "voice_json=?,var=?,n=n+1,last_ts=? WHERE person=?",
                           (ema(r["feat_json"], feat),
                            ema(r["config_json"], config),
                            ema(r["voice_json"], voice), var, time.time(),
                            str(person)))
            if name_token:
                db.execute("INSERT OR IGNORE INTO prec_link(person,kind,"
                           "token) VALUES(?,'name',?)",
                           (str(person), str(name_token)))
            for tok in semantic_tokens:
                db.execute("INSERT OR IGNORE INTO prec_link(person,kind,"
                           "token) VALUES(?,'semantic',?)",
                           (str(person), str(tok)))
            if context is not None:
                db.execute("INSERT INTO prec_episode(person,ctx_json,ts) "
                           "VALUES(?,?,?)",
                           (str(person), json.dumps(context), time.time()))
                db.execute("DELETE FROM prec_episode WHERE person=? AND id "
                           "NOT IN (SELECT id FROM prec_episode WHERE "
                           "person=? ORDER BY id DESC LIMIT 20)",
                           (str(person), str(person)))
            return {"person": str(person)}

    def _candidates(self, db, feat, config, voice, orientation, drift,
                    context):
        w = self._weights(db)
        persons = [dict(r) for r in db.execute("SELECT * FROM prec_person")]
        mus = {p["person"]: json.loads(p["feat_json"]) for p in persons}
        face_best = voice_best = None
        raw = {}
        for p in persons:
            d_f = _dist(feat, mus[p["person"]])
            d_c = _dist(config, json.loads(p["config_json"]))
            d_v = _dist(voice, json.loads(p["voice_json"])) \
                if voice and p["voice_json"] else None
            raw[p["person"]] = (d_f, d_c, d_v)
        if raw:
            face_best = min(raw, key=lambda k: raw[k][0] + raw[k][1])
            with_voice = {k: v[2] for k, v in raw.items() if v[2] is not None}
            if with_voice:
                voice_best = min(with_voice, key=with_voice.get)
        out = []
        for p in persons:
            pid = p["person"]
            d_f, d_c, d_v = raw[pid]
            density = sum(math.exp(-_dist(mus[pid], mus[q]) ** 2 / 2)
                          for q in mus if q != pid)
            basis = {
                "w_feat": -d_f, "w_config": -d_c,
                "w_inv": -orientation * d_c,
                "w_voice": -d_v if d_v is not None else 0.0,
                "w_cong": 1.0 if (face_best == pid and voice_best == pid)
                else 0.0,
                "w_dens": -density,
                "w_rob": drift * math.log1p(p["n"]) * (d_f + d_c),
            }
            score = -(d_f + d_c) + sum(w[k] * basis[k] for k in basis)
            familiarity = _sig(score - w["w_theta"])
            recollection = 0.0
            if context is not None:
                eps = db.execute("SELECT ctx_json FROM prec_episode WHERE "
                                 "person=?", (pid,)).fetchall()
                if eps:
                    recollection = max(_clip(_cos(context,
                                                  json.loads(e[0])))
                                       for e in eps)
            links = {r["kind"]: r["strength"] for r in db.execute(
                "SELECT kind,MAX(strength) strength FROM prec_link WHERE "
                "person=? GROUP BY kind", (pid,))}
            name_act = familiarity * links.get("name", 0.0)
            sem_act = familiarity * (links.get("semantic", 0.0)
                                     + w["w_assoc"] * recollection)
            out.append({"person": pid, "score": score, "basis": basis,
                        "familiarity": familiarity,
                        "recollection": recollection,
                        "name_activation": name_act,
                        "semantic_activation": sem_act,
                        "tot": bool(familiarity > 0.5 and name_act < 0.5
                                    <= sem_act)})
        return out, w

    def recognize(self, feat, config, voice=None, orientation=0.0,
                  drift=0.0, context=None, realism=None):
        with self.lock, self._db() as db:
            cands, w = self._candidates(db, feat, config, voice,
                                        orientation, drift, context)
            scores = [c["score"] for c in cands] + [w["w_theta"]]
            mx = max(scores)
            ex = [math.exp(s - mx) for s in scores]
            tot = sum(ex)
            probs = [e / tot for e in ex]
            for c, p in zip(cands, probs):
                c["prob"] = p
            cands.sort(key=lambda c: -c["score"])
            decision = cands[0]["person"] if cands and \
                cands[0]["score"] > w["w_theta"] else "novel"
            payload = {"feat": feat, "config": config, "voice": voice,
                       "orientation": orientation, "drift": drift,
                       "context": context,
                       "cands": [{"person": c["person"], "basis": c["basis"],
                                  "prob": c["prob"]} for c in cands],
                       "p_novel": probs[-1]}
            cur = db.execute("INSERT INTO prec_trial(pred,payload_json,ts) "
                             "VALUES(?,?,?)",
                             (decision, json.dumps(payload), time.time()))
            result = {"trial_id": cur.lastrowid, "decision": decision,
                      "candidates": [{k: (round(v, 4)
                                          if isinstance(v, float) else v)
                                      for k, v in c.items() if k != "basis"}
                                     for c in cands]}
            if cands:
                result["familiarity"] = round(cands[0]["familiarity"], 4)
                result["recollection"] = round(cands[0]["recollection"], 4)
            if realism is not None:
                result["eeriness_proxy"] = round(
                    self._eeriness(db, realism), 4)
            return result

    def _eeriness(self, db, realism):
        w = self._weights(db)
        mean = sum(realism) / len(realism)
        var = sum((x - mean) ** 2 for x in realism) / len(realism)
        return _sig(w["w_unc"] * mean * math.sqrt(var)
                    + w["w_cat"] * (1 - abs(2 * mean - 1)))

    def eeriness(self, realism):
        with self._db() as db:
            return round(self._eeriness(db, realism), 4)

    def learn_aesthetic(self, realism, eeriness_outcome):
        with self.lock, self._db() as db:
            pred = self._eeriness(db, realism)
            err = eeriness_outcome - pred
            mean = sum(realism) / len(realism)
            var = sum((x - mean) ** 2 for x in realism) / len(realism)
            self._learn_w(db, "w_unc",
                          LR * err * mean * math.sqrt(var) * 4)
            self._learn_w(db, "w_cat",
                          LR * err * (1 - abs(2 * mean - 1)) * 4)
            return {"eeriness_proxy": round(self._eeriness(db, realism), 4)}

    def resolve(self, trial_id, true_person):
        with self.lock, self._db() as db:
            tr = db.execute("SELECT * FROM prec_trial WHERE id=?",
                            (trial_id,)).fetchone()
            if tr is None:
                return None
            payload = json.loads(tr["payload_json"])
            correct = int((tr["pred"] == "novel" and true_person is None)
                          or tr["pred"] == true_person)
            for c in payload["cands"]:
                y = 1.0 if c["person"] == true_person else 0.0
                for k, basis in c["basis"].items():
                    # robustness credit only from confirmed familiar
                    # recognition under drift; wrong-candidate penalty
                    # would confound it with enrolment count
                    if k == "w_rob" and y == 0:
                        continue
                    self._learn_w(db, k, LR * (y - c["prob"]) * basis)
            y_novel = 1.0 if true_person is None else 0.0
            self._learn_w(db, "w_theta",
                          LR * (y_novel - payload["p_novel"]))
            db.execute("UPDATE prec_trial SET correct=? WHERE id=?",
                       (correct, trial_id))
            if true_person is not None:
                r = db.execute("SELECT n FROM prec_person WHERE person=?",
                               (str(true_person),)).fetchone()
                if r:
                    db.execute("UPDATE prec_person SET fam=fam+0.2*(1-fam) "
                               "WHERE person=?", (str(true_person),))
            return {"correct": bool(correct)}

    def recall(self, person, context=None):
        with self._db() as db:
            w = self._weights(db)
            p = db.execute("SELECT * FROM prec_person WHERE person=?",
                           (str(person),)).fetchone()
            if p is None:
                return {"person": str(person), "known": False}
            familiarity = _sig(p["fam"] * 2 - 0.5)
            recollection = 0.0
            if context is not None:
                eps = db.execute("SELECT ctx_json FROM prec_episode WHERE "
                                 "person=?", (str(person),)).fetchall()
                if eps:
                    recollection = max(_clip(_cos(context,
                                                  json.loads(e[0])))
                                       for e in eps)
            links = {r["kind"]: r["strength"] for r in db.execute(
                "SELECT kind,MAX(strength) strength FROM prec_link WHERE "
                "person=? GROUP BY kind", (str(person),))}
            name_act = familiarity * links.get("name", 0.0)
            sem_act = familiarity * (links.get("semantic", 0.0)
                                     + w["w_assoc"] * recollection)
            return {"person": str(person), "known": True,
                    "familiarity": round(familiarity, 4),
                    "recollection": round(recollection, 4),
                    "name_activation": round(name_act, 4),
                    "semantic_activation": round(sem_act, 4),
                    "tot": bool(familiarity > 0.5 and name_act < 0.5
                                <= sem_act)}

    def learn_recall(self, person, kind, success, context=None):
        with self.lock, self._db() as db:
            db.execute("UPDATE prec_link SET strength=strength+0.2*(?-strength),"
                       "n=n+1 WHERE person=? AND kind=?",
                       (1.0 if success else 0.0, str(person), kind))
            if kind == "semantic" and context is not None:
                self._learn_w(db, "w_assoc",
                              LR * ((1.0 if success else 0.0) - 0.5))
            return self.recall(person, context=context)

    def audit_record(self, cohort, correct, confidence, exposure=0):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO prec_audit VALUES(?,1,?,?,?) "
                       "ON CONFLICT(cohort) DO UPDATE SET n=n+1,"
                       "errors=errors+?,conf_sum=conf_sum+?,"
                       "exposure=exposure+?",
                       (str(cohort), int(not correct), confidence, exposure,
                        int(not correct), confidence, exposure))

    def audit_disparity(self):
        with self._db() as db:
            rows = db.execute("SELECT * FROM prec_audit WHERE n>0").fetchall()
            if len(rows) < 2:
                return {"cohorts": len(rows), "own_error_disparity": 0.0}
            rates = [r["errors"] / r["n"] for r in rows]
            return {"cohorts": len(rows),
                    "own_error_disparity": round(max(rates) - min(rates), 4),
                    "exposure": {r["cohort"]: r["exposure"] for r in rows}}

    def forget(self, person):
        with self.lock, self._db() as db:
            for table, col in (("prec_person", "person"),
                               ("prec_link", "person"),
                               ("prec_episode", "person")):
                db.execute(f"DELETE FROM {table} WHERE {col}=?",
                           (str(person),))
            return {"forgotten": str(person)}

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            w = self._weights(db)
            resolved = q("SELECT COUNT(*) FROM prec_trial "
                         "WHERE correct IS NOT NULL")
            acc = q("SELECT AVG(correct) FROM prec_trial "
                    "WHERE correct IS NOT NULL")
            return {"persons": q("SELECT COUNT(*) FROM prec_person"),
                    "trials": q("SELECT COUNT(*) FROM prec_trial"),
                    "resolved": resolved,
                    "accuracy": round(acc, 4) if resolved else None,
                    "weights": {k: round(v, 4) for k, v in w.items()},
                    "w_config": round(w["w_config"], 4),
                    "w_inv": round(w["w_inv"], 4),
                    "audit": self.audit_disparity(),
                    "felt_experience": False,
                    "biometric_identification": False}
