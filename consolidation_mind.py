"""Sleep consolidation deeper: per-trace systems transfer.
felt_sleep=False, dreaming_claimed=False always.

Active systems consolidation: fast episodic detail is replayed under a
finite budget (softmax allocation over salience: relevance, schema fit,
novelty, charge) and transferred to slow gist, schema-congruent traces
faster; forget-tagged traces get no transfer and extra decay (directed
forgetting — sleep reads the waking relevance tag). Synaptic
homeostasis: load-excess down-selection shrinks weak unreplayed detail
most, protected traces least, restoring encoding capacity and SNR.
Targeted memory reactivation cues boost only in NREM (deep+n2); a cue
in REM gives no transfer boost. Stage x kind efficacies are zero-start
learned deviations that can go negative — the module can learn sleep
does not help a kind here. Charge depotentiation via the SWS->REM
sequence is measured, not assumed (dreams.py's assumption made
testable). Gist gain and lure (false-memory) risk are two outputs of
the same variable, detail/monitoring the counterweight. Insight links
form between practised co-group traces under REM/edge; no prior
practice, no link. A nap is just small stage shares; no special path.
Stage shares and coupling are inputs from sleep_arch; no scheduling
here. Kind is a numeric loading vector (decl, proc, emot).
"""
import json, math, sqlite3, threading, time

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class ConsolidationMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS scon_trace(id TEXT PRIMARY KEY,
              kind_d REAL, kind_p REAL, kind_e REAL, detail REAL,
              gist REAL, charge REAL, schema_fit REAL, relevance REAL,
              novelty REAL, interference REAL, practice INT,
              unsolved REAL, group_id INT, replays REAL DEFAULT 0,
              encoded_t REAL);
            CREATE TABLE IF NOT EXISTS scon_link(a TEXT, b TEXT,
              w REAL DEFAULT 0, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS scon_w(feat TEXT PRIMARY KEY,
              w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS scon_ep(id INTEGER PRIMARY KEY
              AUTOINCREMENT, trace TEXT, feats TEXT, pred REAL, t REAL);
            CREATE TABLE IF NOT EXISTS scon_state(id INT PRIMARY KEY
              CHECK(id=1), load_mean REAL DEFAULT 0, load_n INT DEFAULT 0,
              debt REAL DEFAULT 0, episodes INT DEFAULT 0);
            INSERT OR IGNORE INTO scon_state(id) VALUES(1);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _w(self, db, feat):
        r = db.execute("SELECT w FROM scon_w WHERE feat=?", (feat,)).fetchone()
        return r[0] if r else 0.0

    def _learn(self, db, feat, delta):
        db.execute("INSERT INTO scon_w(feat,w,n) VALUES(?,?,1) "
                   "ON CONFLICT(feat) DO UPDATE SET w=w+?,n=n+1",
                   (feat, delta, delta))

    def _trace(self, db, tid):
        r = db.execute("SELECT * FROM scon_trace WHERE id=?",
                       (str(tid),)).fetchone()
        if r is None:
            raise KeyError(f"unknown trace {tid!r}")
        return dict(r)

    def encode(self, trace, kind=(1, 0, 0), detail=0.5, gist=0.1,
               charge=0.0, schema_fit=0.5, relevance=0.0, novelty=0.0,
               interference=0.0, unsolved=0.0, group_id=0, practice=0,
               debt=0.0):
        with self.lock, self._db() as db:
            w_dep = max(0.0, self._w(db, "dep_enc"))
            eff_detail = _clip(detail) * math.exp(-w_dep * debt)
            db.execute("INSERT INTO scon_trace VALUES(?,?,?,?,?,?,?,?,?,?,"
                       "?,?,?,?,0,?) ON CONFLICT(id) DO UPDATE SET "
                       "detail=excluded.detail,gist=excluded.gist,"
                       "charge=excluded.charge,relevance=excluded.relevance,"
                       "practice=excluded.practice,unsolved=excluded.unsolved",
                       (str(trace), kind[0], kind[1], kind[2], eff_detail,
                        _clip(gist), charge, _clip(schema_fit), relevance,
                        _clip(novelty), _clip(interference), int(practice),
                        _clip(unsolved), int(group_id), time.time()))
            st = db.execute("SELECT * FROM scon_state WHERE id=1").fetchone()
            load = self._load(db)
            n = st["load_n"]
            db.execute("UPDATE scon_state SET load_mean=?,load_n=? WHERE id=1",
                       (st["load_mean"] + (load - st["load_mean"]) / (n + 1),
                        n + 1))
        return self.predict(trace, debt=debt)

    def _load(self, db):
        r = db.execute("SELECT COALESCE(SUM(detail*(1-gist)),0) "
                       "FROM scon_trace").fetchone()
        return r[0]

    def capacity(self):
        with self._db() as db:
            load = self._load(db)
            return round(load / (1 + load), 4)

    def predict(self, trace, debt=0.0):
        with self.lock, self._db() as db:
            t = self._trace(db, trace)
            w_ret = max(0.0, self._w(db, "dep_ret"))
            detail_recall = t["detail"] \
                * math.exp(-t["interference"] * (1 - t["gist"])) \
                * math.exp(-w_ret * debt)
            lure = t["gist"] * t["schema_fit"] * (1 - t["detail"])
            reactivity = abs(t["charge"]) \
                * (1 + self._w(db, "dep_react") * debt)
            ksum = t["kind_d"] + t["kind_p"] + t["kind_e"] or 1.0
            performance = (t["kind_d"] * detail_recall
                           + t["kind_p"] * (0.5 * detail_recall
                                            + 0.5 * t["gist"])
                           + t["kind_e"] * t["gist"]) / ksum
            feats = {"deep_d": 0, "debt_ret": debt}
            db.execute("INSERT INTO scon_ep(trace,feats,pred,t) "
                       "VALUES(?,?,?,?)",
                       (str(trace), json.dumps(feats), performance,
                        time.time()))
            return {"trace": str(trace),
                    "detail": round(t["detail"], 4),
                    "gist": round(t["gist"], 4),
                    "detail_recall": round(detail_recall, 4),
                    "gist_recall": round(t["gist"], 4),
                    "lure_risk": round(lure, 4),
                    "reactivity": round(reactivity, 4),
                    "performance": round(performance, 4)}

    def consolidate(self, deep=0.0, n2=0.0, rem=0.0, edge=0.0,
                    coupling=1.0, cues=None, cycles=1):
        cues = cues or {}
        with self.lock, self._db() as db:
            traces = [dict(r) for r in db.execute("SELECT * FROM scon_trace")]
            if not traces:
                return {}
            salience = {t["id"]: t["relevance"] + t["schema_fit"]
                        + t["novelty"] + abs(t["charge"]) for t in traces}
            mx = max(salience.values())
            ex = {k: math.exp(v - mx) for k, v in salience.items()}
            tot = sum(ex.values())
            alloc = {k: v / tot for k, v in ex.items()}
            load = self._load(db)
            st = db.execute("SELECT * FROM scon_state WHERE id=1").fetchone()
            excess = max(0.0, load - st["load_mean"]) / (1 + load)
            seq = math.sqrt(max(0.0, deep * rem))
            w_tmr = self._w(db, "tmr")
            out = {}
            for t in traces:
                cue = cues.get(t["id"], 0.0) * (deep + n2) * (1 + w_tmr)
                replay = alloc[t["id"]] * cycles * coupling * (1 + cue)
                eff_deep = deep * (1 + self._w(db, "deep_d") * t["kind_d"]
                                   + self._w(db, "deep_p") * t["kind_p"])
                eff_rem = rem * (1 + self._w(db, "rem_e") * t["kind_e"]
                                 + self._w(db, "rem_p") * t["kind_p"])
                gist, detail, charge = t["gist"], t["detail"], t["charge"]
                if t["relevance"] >= 0 and eff_deep > 0:
                    gist = gist + (1 - gist) * (1 - math.exp(
                        -replay * eff_deep * (0.5 + t["schema_fit"]) * 4))
                protect = 1 - math.exp(-replay) \
                    + max(0.0, t["relevance"]) * 0.5
                protect = min(1.0, protect)
                detail = detail * math.exp(
                    -excess * (1 - protect)
                    - max(0.0, -t["relevance"]) * (deep + n2) * coupling)
                if seq > 0:
                    charge = charge * math.exp(
                        -seq * (1 + self._w(db, "rem_charge"))
                        * t["kind_e"])
                gist, detail = _clip(gist), _clip(detail)
                db.execute("UPDATE scon_trace SET gist=?,detail=?,charge=?,"
                           "replays=replays+? WHERE id=?",
                           (gist, detail, charge, replay, t["id"]))
                out[t["id"]] = {
                    "gist": round(gist, 4), "detail": round(detail, 4),
                    "charge": round(charge, 4),
                    "replay": round(replay, 4),
                    "lure_risk": round(gist * t["schema_fit"]
                                       * (1 - detail), 4)}
            # insight links: practised co-group traces under REM/edge
            for i, a in enumerate(traces):
                for b in traces[i + 1:]:
                    if a["group_id"] != b["group_id"]:
                        continue
                    if a["practice"] <= 0 or b["practice"] <= 0:
                        continue
                    ga = out[a["id"]]["gist"]; gb = out[b["id"]]["gist"]
                    drive = (rem + edge) * math.sqrt(ga * gb) \
                        * max(a["unsolved"], b["unsolved"])
                    if drive <= 0:
                        continue
                    lo, hi = sorted([a["id"], b["id"]])
                    r = db.execute("SELECT w FROM scon_link WHERE a=? AND b=?",
                                   (lo, hi)).fetchone()
                    w = r[0] if r else 0.0
                    w = w + (1 - w) * (1 - math.exp(-drive * 2))
                    db.execute("INSERT INTO scon_link VALUES(?,?,?) "
                               "ON CONFLICT(a,b) DO UPDATE SET w=?",
                               (lo, hi, w, w))
            db.execute("UPDATE scon_state SET episodes=episodes+1 WHERE id=1")
            return out

    def link(self, a, b):
        lo, hi = sorted([str(a), str(b)])
        with self._db() as db:
            r = db.execute("SELECT w FROM scon_link WHERE a=? AND b=?",
                           (lo, hi)).fetchone()
            return round(r[0], 4) if r else 0.0

    def observe_outcome(self, trace, detail_recalled=None,
                        gist_recalled=None, lure_accepted=None,
                        charge_now=None, performance=None, deep=0.0,
                        n2=0.0, rem=0.0, cue=0.0, debt=0.0):
        with self.lock, self._db() as db:
            t = self._trace(db, trace)
            eta = 0.3
            if detail_recalled is not None:
                err = detail_recalled - t["detail"]
                self._learn(db, "deep_d", eta * err * deep * t["kind_d"])
                self._learn(db, "deep_p", eta * err * deep * t["kind_p"])
                self._learn(db, "tmr", eta * err * cue * (deep + n2))
                if debt > 0:
                    self._learn(db, "dep_ret", -eta * err * debt)
                    self._learn(db, "dep_enc", -eta * err * debt)
            if charge_now is not None and t["kind_e"] > 0:
                # charge fell more/less than sequence predicted
                seq = math.sqrt(max(0.0, deep * rem))
                if seq > 0 and abs(t["charge"]) > 1e-9:
                    fell = 1 - abs(charge_now) / abs(t["charge"])
                    self._learn(db, "rem_charge",
                                eta * (fell - seq) * t["kind_e"])
                if debt > 0:
                    self._learn(db, "dep_react",
                                eta * (abs(charge_now) - abs(t["charge"]))
                                * debt)
            if performance is not None:
                err = performance - t["gist"]
                self._learn(db, "rem_e", eta * err * rem * t["kind_e"])
                self._learn(db, "rem_p", eta * err * rem * t["kind_p"])
            return {"weights": self.stats()["weights"]}

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return {"traces": q("SELECT COUNT(*) FROM scon_trace"),
                    "mean_detail": round(q(
                        "SELECT AVG(detail) FROM scon_trace"), 4),
                    "mean_gist": round(q(
                        "SELECT AVG(gist) FROM scon_trace"), 4),
                    "capacity_load": self.capacity(),
                    "links": q("SELECT COUNT(*) FROM scon_link"),
                    "episodes": q("SELECT episodes FROM scon_state"),
                    "weights": {r["feat"]: round(r["w"], 4) for r in
                                db.execute("SELECT * FROM scon_w")},
                    "felt_sleep": False, "dreaming_claimed": False}
