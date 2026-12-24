"""Uncertainty, ambiguity, exploration attitudes (round 62).

Risk (known variance) != ambiguity (unknown probability, Ellsberg)
!= reducible gap. Ambiguity attitude is a learned,
context-conditioned coefficient interacting with competence and
valence, not a preset penalty. Reducible epistemic uncertainty
drives directed exploration scaled by horizon; irreducible noise
does not (no noisy-TV). Curiosity is an information gap with
inverted-U shape, peak scale fitted from where learning actually
occurred; appraisal (coping x valence) flips seeking to
avoidance (ostrich effect). Directed exploration (bias) and
random exploration (temperature from lived choice inconsistency)
are separate. Prospective IU (checking) vs inhibitory IU
(paralysis) separate learned propensities. Neophobia habituates
with exposures at a learned rate. All weights zero-start, fit by
pairwise logistic regression on lived choice logs. Functional
analogue only.
"""
import json, math, sqlite3, threading


def _sig(x):
    return 1 / (1 + math.exp(-max(-35, min(35, x))))


class UncertaintyMind:
    N = 13

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS unc_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, context TEXT,
              chosen TEXT, acted INT, checked INT);
            CREATE TABLE IF NOT EXISTS unc_opt(
              ep INT, oid TEXT, mean REAL, known_var REAL, ambiguity REAL,
              novelty REAL, gap REAL, valence REAL, coping REAL,
              competence REAL, horizon REAL, exposures REAL,
              info_gain REAL, amb_after REAL);
            CREATE TABLE IF NOT EXISTS unc_meta(k TEXT PRIMARY KEY, v TEXT);
            """)
            m = {r["k"]: json.loads(r["v"])
                 for r in db.execute("SELECT * FROM unc_meta")}
        self.w = m.get("w", [0.0] * self.N)
        self.w_check = m.get("w_check", [0.0] * 5)
        self.w_act = m.get("w_act", [0.0] * 5)
        self.scale = m.get("scale")
        self.tau = m.get("tau", 1.0)
        self.red = m.get("red", {})

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def log_choice(self, ts, context, options, chosen_id, acted=1,
                   checked=0):
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO unc_ep(ts,context,chosen,acted,"
                             "checked) VALUES(?,?,?,?,?)",
                             (ts, context, chosen_id, acted, checked))
            ep = cur.lastrowid
            for o in options:
                exp = o.get("exposures")
                if exp is None:
                    exp = db.execute("SELECT COUNT(*) FROM unc_opt "
                                     "WHERE oid=?", (o["id"],)).fetchone()[0]
                db.execute("INSERT INTO unc_opt VALUES"
                           "(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (ep, o["id"], o.get("mean", 0),
                            o.get("known_var", 0), o.get("ambiguity", 0),
                            o.get("novelty", 0), o.get("gap", 0),
                            o.get("valence", 0), o.get("coping", 0),
                            o.get("competence", 0), o.get("horizon", 0),
                            exp, o.get("info_gain"), o.get("amb_after")))
            return ep

    def _U(self, gap):
        s = self.scale
        return gap * math.exp(-gap / s) if s else gap / (1 + gap)

    def _phi(self, o, context):
        amb = o.get("ambiguity", 0) or 0
        nov = o.get("novelty", 0) or 0
        gap = o.get("gap", 0) or 0
        cop = o.get("coping", 0) or 0
        val = o.get("valence", 0) or 0
        red = self.red.get(context, self.red.get("*", 0.0))
        u = self._U(gap)
        return [o.get("mean", 0) or 0,
                math.sqrt(max(o.get("known_var", 0) or 0, 0)), amb,
                amb * (o.get("competence", 0) or 0),
                amb * red * math.log1p(max(o.get("horizon", 0) or 0, 0)),
                nov, nov * math.log1p(max(o.get("exposures", 0) or 0, 0)),
                u, u * cop, val, val * cop, nov * cop, amb * val]

    def _episodes(self):
        with self._db() as db:
            eps = {r["id"]: (r, []) for r in
                   db.execute("SELECT * FROM unc_ep ORDER BY id")}
            for r in db.execute("SELECT * FROM unc_opt ORDER BY ep"):
                o = dict(r)
                o["id"] = o.pop("oid")
                eps[r["ep"]][1].append(o)
        return list(eps.values())

    def refit(self, epochs=300):
        with self.lock:
            eps = self._episodes()
            num = den = 0.0
            for _, opts in eps:
                for o in opts:
                    if o["info_gain"]:
                        num += o["gap"] * o["info_gain"]
                        den += o["info_gain"]
            if den:
                self.scale = num / den
            agg = {}
            for ep, opts in eps:
                for o in opts:
                    if o["amb_after"] is not None and o["ambiguity"] > 0:
                        shrink = o["ambiguity"] - o["amb_after"]
                        for k in (ep["context"], "*"):
                            a = agg.setdefault(k, [0.0, 0.0])
                            a[0] += shrink
                            a[1] += o["ambiguity"]
            self.red = {k: min(1, max(0, v[0] / v[1]))
                        for k, v in agg.items() if v[1]}
            pairs = []
            for ep, opts in eps:
                ch = [o for o in opts if o["id"] == ep["chosen"]]
                if ch:
                    pc = self._phi(ch[0], ep["context"])
                    pairs += [[a - b for a, b in
                               zip(pc, self._phi(o, ep["context"]))]
                              for o in opts if o["id"] != ep["chosen"]]
            for e in range(epochs):
                lr = 0.2 / (1 + 0.02 * e)
                for d in pairs:
                    p = _sig(sum(w * x for w, x in zip(self.w, d)))
                    self.w = [w + lr * ((1 - p) * x - 1e-4 * w)
                              for w, x in zip(self.w, d)]
            for attr, key in ((self.w_check, "checked"),
                              (self.w_act, "acted")):
                rows = []
                for ep, opts in eps:
                    ch = [o for o in opts if o["id"] == ep["chosen"]]
                    if ch:
                        o = ch[0]
                        rows.append(([1, o["ambiguity"], self._U(o["gap"]),
                                      o["valence"], o["coping"]], ep[key]))
                for e in range(epochs):
                    lr = 0.2 / (1 + 0.02 * e)
                    for x, y in rows:
                        p = _sig(sum(w * xi for w, xi in zip(attr, x)))
                        attr[:] = [w + lr * ((y - p) * xi - 1e-4 * w)
                                   for w, xi in zip(attr, x)]
            flips = tot = 0
            diffs = []
            for ep, opts in eps:
                vals = {o["id"]: self.value(o, ep["context"])["total"]
                        for o in opts}
                if ep["chosen"] in vals and len(vals) > 1:
                    tot += 1
                    flips += vals[ep["chosen"]] < max(vals.values())
                    diffs.append(max(vals.values()) - min(vals.values()))
            if tot and diffs:
                f = flips / tot
                avg = sum(diffs) / len(diffs)
                self.tau = max(1e-9, avg * math.sqrt(f / (1 - f))
                               if f < 1 else avg)
            with self._db() as db:
                for k, v in dict(w=self.w, w_check=self.w_check,
                                 w_act=self.w_act, scale=self.scale,
                                 tau=self.tau, red=self.red).items():
                    db.execute("INSERT OR REPLACE INTO unc_meta VALUES(?,?)",
                               (k, json.dumps(v)))
            return self

    def value(self, o, context="*"):
        phi = self._phi(o, context)
        parts = [w * x for w, x in zip(self.w, phi)]
        return {"total": sum(parts), "exploit": parts[0],
                "risk": parts[1],
                "ambiguity": parts[2] + parts[3] + parts[12],
                "directed": parts[4],
                "novelty": parts[5] + parts[6] + parts[11],
                "information": parts[7] + parts[8] + parts[9] + parts[10]}

    def probs(self, options, context="*"):
        vs = [self.value(o, context)["total"] / self.tau for o in options]
        m = max(vs)
        es = [math.exp(v - m) for v in vs]
        s = sum(es)
        return [e / s for e in es]

    def seek(self, o, context="*"):
        v = self.value(o, context)
        return v["information"] + v["directed"]

    def tolerance(self, o):
        x = [1, o.get("ambiguity", 0), self._U(o.get("gap", 0)),
             o.get("valence", 0), o.get("coping", 0)]
        return {"p_check": _sig(sum(w * xi
                                    for w, xi in zip(self.w_check, x))),
                "p_act": _sig(sum(w * xi
                                  for w, xi in zip(self.w_act, x)))}

    def stats(self):
        with self._db() as db:
            eps = db.execute("SELECT COUNT(*) FROM unc_ep").fetchone()[0]
        return {"episodes": eps, "weights": [round(w, 3) for w in self.w],
                "gap_scale": self.scale, "tau": round(self.tau, 3),
                "reducibility": {k: round(v, 3)
                                 for k, v in self.red.items()}}
