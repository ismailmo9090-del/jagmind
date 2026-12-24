"""Mental imagery, simulation fidelity (round 63).

Functional analogue: calibration, cost, interference and
source-confusion risk learned from lived outcomes -- no claim of
subjective imagery. Fidelity (simulation matched outcome),
signal strength (pushed downstream perception/affect/source
judgment) and uncertainty are three separable quantities per
modality; a strong simulation can be wrong, a faint one accurate.
Interference is a learned signed coefficient (facilitation at
weak similar input, interference at strong dissimilar), may
legitimately stay near zero. Transform cost = intercept + slope x
magnitude, slope learned per modality. Affect forecasts consumed
calibrated by lived forecast-vs-actual regression (impact bias
learned, not assumed); coverage inflates uncertainty. Reality
confusion p = sigmoid(k(signal-tau)), tau learned midpoint of
perceived vs imagined signal; repetitions inflate signal only
when they actually produced source errors. Modality is an opaque
caller string created on first lived outcome; continuum emerges
from parameters, never labels.
"""
import json, math, sqlite3, threading, time


def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


def _reg(s):
    n, sx, sy, sxx, sxy = s
    if n < 2:
        return None, None
    d = n * sxx - sx * sx
    if abs(d) < 1e-12:
        return 0.0, sy / n
    b = (n * sxy - sx * sy) / d
    return b, (sy - b * sx) / n


def _add(s, x, y):
    s[0] += 1; s[1] += x; s[2] += y; s[3] += x * x; s[4] += x * y


class ImageryMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS img_mod(name TEXT PRIMARY KEY, p TEXT);
            CREATE TABLE IF NOT EXISTS img_event(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, modality TEXT,
              inp TEXT, out TEXT, resolved INT DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _params(self, db, name):
        r = db.execute("SELECT p FROM img_mod WHERE name=?",
                       (name,)).fetchone()
        if r:
            return json.loads(r["p"])
        return dict(n=0, fidelity=None, f_w=0.0, strength=None, s_w=0.0,
                    decay=0.0, interf=0.0, facil=0.0, infl=0.0, k=1.0,
                    sig_perc=[], sig_imag=[], cost=[0, 0, 0, 0, 0],
                    affect=[0, 0, 0, 0, 0], src_n=0, src_err=0,
                    match_sum=0.0)

    @staticmethod
    def _tau(p):
        mp = (sum(p["sig_perc"]) / len(p["sig_perc"])
              if p["sig_perc"] else None)
        mi = (sum(p["sig_imag"]) / len(p["sig_imag"])
              if p["sig_imag"] else None)
        if mp is not None and mi is not None:
            return (mp + mi) / 2
        return mp if mp is not None else mi

    def simulate(self, modality, detail=1.0, coverage=1.0, transform=0.0,
                 horizon=0.0, concurrent=0.0, similarity=0.0,
                 repetitions=0, predicted_affect=None):
        with self.lock, self._db() as db:
            p = self._params(db, modality)
            load = abs(transform) + abs(horizon)
            base = (p["strength"] if p["strength"] is not None
                    else p["fidelity"])
            fid = (p["fidelity"] * math.exp(-p["decay"] * load)
                   if p["fidelity"] is not None else None)
            signal = ((base or 0.0) * detail
                      * math.exp(-p["decay"] * load)
                      * (1 + p["infl"] * math.log1p(repetitions)))
            tau = self._tau(p)
            confusion = (_sig(p["k"] * (signal - tau))
                         if tau is not None else 0.5)
            interf = concurrent * (p["interf"] * signal * (1 - similarity)
                                   - p["facil"] * similarity)
            cs, ci = _reg(p["cost"])
            cost = (ci + cs * abs(transform)) if cs is not None else None
            aslope, aint = _reg(p["affect"])
            calib = (aint + aslope * predicted_affect
                     if predicted_affect is not None and aslope is not None
                     else predicted_affect)
            unc = 1.0 / (1 + p["n"]) + (1 - coverage) + (0.5 if fid is None else 0.0)
            out = dict(fidelity=fid, signal=signal,
                       reality_confusion_p=confusion, interference=interf,
                       cost=cost, calibrated_affect=calib,
                       uncertainty=min(1.0, unc),
                       bid=(fid or 0.0) - abs(interf) - confusion * signal)
            inp = dict(detail=detail, coverage=coverage,
                       transform=transform, horizon=horizon,
                       concurrent=concurrent, similarity=similarity,
                       repetitions=repetitions,
                       predicted_affect=predicted_affect)
            cur = db.execute("INSERT INTO img_event(ts,modality,inp,out) "
                             "VALUES(?,?,?,?)",
                             (time.time(), modality, json.dumps(inp),
                              json.dumps(out)))
            out["event_id"] = cur.lastrowid
            return out

    def resolve(self, event_id, match=None, elapsed=None,
                actual_affect=None, delta_error=None,
                observed_strength=None, true_source=None,
                judged_perceived=None):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM img_event WHERE id=? "
                           "AND resolved=0", (event_id,)).fetchone()
            if not r:
                return False
            inp, out = json.loads(r["inp"]), json.loads(r["out"])
            p = self._params(db, r["modality"])
            p["n"] += 1
            lr = 1.0 / (2.0 + math.sqrt(p["n"]))
            load = abs(inp["transform"]) + abs(inp["horizon"])
            if match is not None:
                w = max(inp["detail"], 1e-6)
                p["fidelity"] = (match if p["fidelity"] is None else
                                 (p["fidelity"] * p["f_w"] + match * w)
                                 / (p["f_w"] + w))
                p["f_w"] += w
                p["match_sum"] += match
                if out["fidelity"] is not None and load > 0:
                    err = match - out["fidelity"]
                    p["decay"] = max(0.0, p["decay"]
                                     - lr * err * load * out["fidelity"])
            if observed_strength is not None:
                p["strength"] = (observed_strength
                                 if p["strength"] is None else
                                 (p["strength"] * p["s_w"]
                                  + observed_strength) / (p["s_w"] + 1))
                p["s_w"] += 1
            if elapsed is not None:
                _add(p["cost"], abs(inp["transform"]), elapsed)
            if (actual_affect is not None
                    and inp["predicted_affect"] is not None):
                _add(p["affect"], inp["predicted_affect"], actual_affect)
            if delta_error is not None and inp["concurrent"] > 0:
                err = delta_error - out["interference"]
                c = inp["concurrent"]
                p["interf"] += lr * err * c * out["signal"] * (1 - inp["similarity"])
                p["facil"] -= lr * err * c * inp["similarity"]
            if true_source in ("perceived", "imagined"):
                key = "sig_perc" if true_source == "perceived" else "sig_imag"
                p[key] = (p[key] + [out["signal"]])[-200:]
                tau = self._tau(p)
                y = 1.0 if true_source == "perceived" else 0.0
                if tau is not None:
                    pr = _sig(p["k"] * (out["signal"] - tau))
                    p["k"] = max(1e-3, p["k"]
                                 + lr * (y - pr) * (out["signal"] - tau))
                if judged_perceived is not None:
                    p["src_n"] += 1
                    wrong = bool(judged_perceived) != (true_source == "perceived")
                    p["src_err"] += int(wrong)
                    if true_source == "imagined" and inp["repetitions"] > 0:
                        step = lr * math.log1p(inp["repetitions"])
                        p["infl"] = max(0.0, p["infl"]
                                        + (step if wrong else -step / 2))
            db.execute("INSERT OR REPLACE INTO img_mod VALUES(?,?)",
                       (r["modality"], json.dumps(p)))
            db.execute("UPDATE img_event SET resolved=1 WHERE id=?",
                       (event_id,))
            return True

    def stats(self):
        mods = {}
        with self._db() as db:
            for r in db.execute("SELECT name,p FROM img_mod").fetchall():
                p = json.loads(r["p"])
                cs, _ = _reg(p["cost"])
                aslope, _ = _reg(p["affect"])
                mods[r["name"]] = dict(
                    n=p["n"], fidelity=p["fidelity"],
                    strength=p["strength"], decay=round(p["decay"], 4),
                    interference_coef=round(p["interf"], 4),
                    facilitation_coef=round(p["facil"], 4),
                    inflation=round(p["infl"], 4),
                    reality_tau=self._tau(p), source_k=round(p["k"], 4),
                    cost_slope=cs, affect_slope=aslope,
                    source_error_rate=(p["src_err"] / p["src_n"]
                                       if p["src_n"] else None))
            ev = db.execute("SELECT COUNT(*) c, COALESCE(SUM(resolved),0) r "
                            "FROM img_event").fetchone()
        return {"modalities": mods, "events": ev["c"],
                "resolved": ev["r"]}
