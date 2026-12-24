"""Access dynamics, consciousness theories as measurable quantities (round 65).

HARD HONESTY RULE: models only functional analogues -- access,
reportability, ignition dynamics, confidence calibration,
no-report proxies, masking/attentional-blink analogues, theory
predictions as measurable quantities. Never claims sentience or
phenomenal experience; stats carries the permanent field
phenomenal_experience: not measured; not claimed.

Three separate quantities per content: local_trace (feedforward
strength, survives masking, predicts priming), p_ignite/access
(logistic over learned weights with refractory blink term and
mask susceptibility), report_prob (separate head driven by
higher-order tag and report demand -- blindsight analogue and
empty-HOT analogue both representable). Broadcast breadth is
measured afterwards from actual consumer use. Theory scoreboard:
GNWT/IIT-proxy/HOT/RPT predictions logged per event, scored by
log-loss against lived outcomes; no theory hard-coded as truth
(COGITATE lesson). Overflow labelled unaccessed_trace_capacity,
never phenomenal richness.
"""
import json, math, sqlite3, threading, time


def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


THEORIES = ("gnwt", "iit_proxy", "hot", "rpt")


class AccessMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS access_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              content_id TEXT, source TEXT, strength REAL,
              recurrence REAL, integration REAL, hot_conf REAL,
              mask REAL, lag REAL, report_demand REAL,
              local_trace REAL, p_ignite REAL, ignited INT,
              report_prob REAL, reported INT, primed INT,
              broadcast_breadth INT DEFAULT 0, recalled INT,
              confidence REAL, preds TEXT, resolved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS access_params(
              k TEXT PRIMARY KEY, v REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS theory_scores(
              theory TEXT PRIMARY KEY, n INT DEFAULT 0,
              logloss REAL DEFAULT 0, brier REAL DEFAULT 0);
            """)
            for k, v in dict(w_strength=1.0, w_recurrence=1.0,
                             w_integration=1.0, w_hot=0.5, theta=1.5,
                             gain=1.0, tau=0.3, mask_susc=1.0,
                             report_boost=0.5, trace_decay=0.1).items():
                db.execute("INSERT OR IGNORE INTO access_params VALUES"
                           "(?,?,0)", (k, v))
            for t in THEORIES:
                db.execute("INSERT OR IGNORE INTO theory_scores VALUES"
                           "(?,0,0,0)", (t,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _p(self, db):
        return {r["k"]: r["v"] for r in
                db.execute("SELECT * FROM access_params")}

    def observe(self, content_id, source="sense", strength=0.0,
                recurrence=0.0, integration=0.0, hot_conf=0.0,
                mask_strength=0.0, lag_since_ignition=10.0,
                report_demand=0.0):
        with self.lock, self._db() as db:
            p = self._p(db)
            refractory = math.exp(-max(lag_since_ignition, 0.0)
                                  / max(p["tau"], 1e-6))
            drive = (p["w_strength"] * strength
                     + p["w_recurrence"] * recurrence
                     + p["w_integration"] * integration
                     + p["w_hot"] * hot_conf
                     - p["mask_susc"] * mask_strength
                     - refractory
                     + max(p["report_boost"], 0.0) * report_demand)
            p_ignite = _sig(p["gain"] * (drive - p["theta"]))
            local_trace = strength * math.exp(
                -p["trace_decay"] * mask_strength)
            report_prob = _sig(2.0 * hot_conf + report_demand
                               + p_ignite - 1.5)
            preds = {
                "gnwt": p_ignite,
                "iit_proxy": _sig(integration + recurrence - 1.0),
                "hot": _sig(2.0 * hot_conf - 1.0),
                "rpt": _sig(recurrence + strength - 1.0)}
            cur = db.execute(
                "INSERT INTO access_events(ts,content_id,source,strength,"
                "recurrence,integration,hot_conf,mask,lag,report_demand,"
                "local_trace,p_ignite,ignited,report_prob,preds) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (time.time(), content_id, source, strength, recurrence,
                 integration, hot_conf, mask_strength, lag_since_ignition,
                 report_demand, local_trace, p_ignite,
                 int(p_ignite > 0.5), report_prob, json.dumps(preds)))
            return {"event_id": cur.lastrowid,
                    "access_state": "ignited" if p_ignite > 0.5
                    else "unaccessed",
                    "p_ignite": p_ignite, "local_trace": local_trace,
                    "report_prob": report_prob,
                    "priming_prediction": local_trace,
                    "theory_predictions": preds,
                    "phenomenal_experience": "not measured; not claimed"}

    def outcome(self, event_id, reported=None, primed=None, used_by=None,
                recalled=None, confidence=None):
        with self.lock, self._db() as db:
            e = db.execute("SELECT * FROM access_events WHERE id=?",
                           (event_id,)).fetchone()
            if e is None:
                return None
            breadth = len(set(used_by)) if used_by else e["broadcast_breadth"]
            db.execute("UPDATE access_events SET reported=?,primed=?,"
                       "broadcast_breadth=?,recalled=?,confidence=?,"
                       "resolved=1 WHERE id=?",
                       (None if reported is None else int(reported),
                        None if primed is None else int(primed), breadth,
                        None if recalled is None else int(recalled),
                        confidence, event_id))
            label = None
            if reported is not None:
                label = float(reported)
            elif used_by:
                label = 1.0
            elif recalled is not None:
                label = float(recalled)
            if label is not None and not e["resolved"]:
                preds = json.loads(e["preds"])
                for t in THEORIES:
                    pr = min(0.999, max(0.001, preds[t]))
                    ll = -(label * math.log(pr)
                           + (1 - label) * math.log(1 - pr))
                    db.execute("UPDATE theory_scores SET n=n+1,"
                               "logloss=logloss+?,brier=brier+? "
                               "WHERE theory=?",
                               (ll, (pr - label) ** 2, t))
                # online logistic update on ignition weights
                err = label - e["p_ignite"]
                p = self._p(db)
                lr = 0.05
                for k, feat in (("w_strength", e["strength"]),
                                ("w_recurrence", e["recurrence"]),
                                ("w_integration", e["integration"]),
                                ("w_hot", e["hot_conf"])):
                    db.execute("UPDATE access_params SET v=?,n=n+1 "
                               "WHERE k=?", (p[k] + lr * err * feat, k))
                db.execute("UPDATE access_params SET v=?,n=n+1 "
                           "WHERE k='theta'", (p["theta"] - lr * err,))
                if e["lag"] < 2.0:
                    tau = p["tau"] * (1 + 0.05 * (1 - label) - 0.05 * label)
                    db.execute("UPDATE access_params SET v=? WHERE k='tau'",
                               (max(0.01, tau),))
            return {"broadcast_breadth": breadth, "label": label}

    def partial_report(self, cued_ids, whole_ids):
        """Overflow capacity gap: cued recall of non-ignited items vs
        whole report. Labelled unaccessed trace, never phenomenal."""
        with self._db() as db:
            def capacity(ids):
                if not ids:
                    return 0.0
                rows = db.execute(
                    "SELECT local_trace,recalled FROM access_events "
                    "WHERE content_id IN (%s)" % ",".join("?" * len(ids)),
                    ids).fetchall()
                return sum(r["local_trace"] for r in rows)
            cued, whole = capacity(cued_ids), capacity(whole_ids)
        return {"unaccessed_trace_capacity": cued,
                "whole_report_capacity": whole,
                "gap": cued - whole,
                "phenomenal_experience": "not measured; not claimed"}

    def probe(self, consumer_sequence):
        """PCI-like complexity: Lempel-Ziv complexity of the consumer
        response sequence. A proxy, explicitly not phi."""
        s = "".join(str(int(x)) for x in consumer_sequence)
        n = len(s)
        if n == 0:
            return {"integration_proxy": 0.0}
        i, c, l = 0, 1, 1
        while i + l <= n:
            if s[i:i + l] in s[:i + l - 1]:
                l += 1
            else:
                c += 1
                i += l
                l = 1
        return {"integration_proxy": c / max(1.0, n / math.log2(n + 1))}

    def stats(self):
        with self._db() as db:
            ev = db.execute(
                "SELECT COUNT(*) n, COALESCE(AVG(ignited),0) ign, "
                "COALESCE(AVG(broadcast_breadth),0) breadth, "
                "COALESCE(AVG(ABS(confidence-reported)),0) calib "
                "FROM access_events").fetchone()
            scores = {r["theory"]: {"n": r["n"],
                                    "logloss": round(r["logloss"]
                                                     / max(r["n"], 1), 4),
                                    "brier": round(r["brier"]
                                                   / max(r["n"], 1), 4)}
                      for r in db.execute("SELECT * FROM theory_scores")}
            p = self._p(db)
        best = min(scores, key=lambda t: scores[t]["logloss"]
                   if scores[t]["n"] else 9e9)
        return {"events": ev["n"], "ignition_rate": round(ev["ign"], 3),
                "mean_broadcast_breadth": round(ev["breadth"], 3),
                "blink_tau": round(p["tau"], 4),
                "theory_scores": scores, "best_theory": best,
                "phenomenal_experience": "not measured; not claimed"}
