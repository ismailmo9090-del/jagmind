"""Ambiguity / Knightian uncertainty, deeper than Round 62.

Ambiguity (no unique probability distribution) is distinct from risk
(known distribution). Perceived ambiguity and ambiguity attitude are
separate: spread of second-order beliefs is tracked per source from
lived estimates (owned by the mind, not caller-asserted), and attitude
is learned from choices. Attitude decomposes into pessimism (downward
shift) and likelihood insensitivity (likelihoods treated as closer to
50/50), yielding the fourfold pattern. Competence modulates aversion
and reverses for losses; source preference is a learned residual beyond
competence. Comparative ignorance: aversion appears mainly when a clear
alternative is salient in the choice set — learned, not hard-coded.
Other-knows/blame exposure amplifies; hedging complementarity has value;
worst-case (maxmin) pull and smooth curvature are separate learned
terms. Ambiguity-reduction value of information is distinct from risk
VOI: irreducible sources get ~zero ambiguity VOI however averse the
mind is. Aversion is acquired through lived experience (zero-start,
experience interaction), never preset. Fresh mind: all premiums exactly
0, value == mu.
"""
import json, math, sqlite3, threading, time

FEATS = ["mu", "risk", "spread", "spread_p", "spread_loss",
         "spread_p_loss", "spread_comp_gain", "spread_comp_loss",
         "spread_salience", "spread_other", "spread_blame",
         "spread_hedge", "spread2_range", "worst_gap", "spread_experience"]

def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))

class AmbiguityMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS amb_ep(id INTEGER PRIMARY KEY
              AUTOINCREMENT, ts REAL, chosen TEXT, options TEXT);
            CREATE TABLE IF NOT EXISTS amb_src(src TEXT PRIMARY KEY,
              n INT DEFAULT 0, mean_p REAL DEFAULT 0, m2 REAL DEFAULT 0,
              fc_n INT DEFAULT 0, fc_brier REAL DEFAULT 0,
              fc_base REAL DEFAULT 0, shrink_num REAL DEFAULT 0,
              shrink_den REAL DEFAULT 0, w_src REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS amb_w(feat TEXT PRIMARY KEY,
              w REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS amb_info(id INTEGER PRIMARY KEY
              AUTOINCREMENT, src TEXT, instrumental REAL, exp_valence REAL,
              coping REAL, spread REAL, sought INT);
            CREATE TABLE IF NOT EXISTS amb_meta(k TEXT PRIMARY KEY,
              v REAL DEFAULT 0);
            """)
            for f in FEATS:
                db.execute("INSERT OR IGNORE INTO amb_w(feat) VALUES(?)", (f,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    # ---- perception: second-order spread + competence, learned ----
    def _src_row(self, db, src):
        db.execute("INSERT OR IGNORE INTO amb_src(src) VALUES(?)", (str(src),))
        return db.execute("SELECT * FROM amb_src WHERE src=?",
                          (str(src),)).fetchone()

    def observe_estimate(self, src, p):
        with self.lock, self._db() as db:
            r = self._src_row(db, src)
            n = r["n"] + 1
            delta = p - r["mean_p"]
            mean = r["mean_p"] + delta / n
            m2 = r["m2"] + delta * (p - mean)
            db.execute("UPDATE amb_src SET n=?,mean_p=?,m2=? WHERE src=?",
                       (n, mean, m2, str(src)))
        return self.spread(src)

    def spread(self, src):
        with self._db() as db:
            r = db.execute("SELECT * FROM amb_src WHERE src=?",
                           (str(src),)).fetchone()
        if not r or r["n"] < 2:
            return 0.0
        return math.sqrt(max(0.0, r["m2"] / r["n"]))

    def record_forecast(self, src, p, outcome):
        with self.lock, self._db() as db:
            r = self._src_row(db, src)
            n = r["fc_n"] + 1
            brier = r["fc_brier"] + ((p - outcome) ** 2 - r["fc_brier"]) / n
            base_p = r["mean_p"] if r["n"] else 0.5
            base = r["fc_base"] + ((base_p - outcome) ** 2 - r["fc_base"]) / n
            db.execute("UPDATE amb_src SET fc_n=?,fc_brier=?,fc_base=? "
                       "WHERE src=?", (n, brier, base, str(src)))
        return self.competence(src)

    def competence(self, src):
        with self._db() as db:
            r = db.execute("SELECT * FROM amb_src WHERE src=?",
                           (str(src),)).fetchone()
        if not r or r["fc_n"] == 0 or r["fc_base"] <= 1e-9:
            return 0.0
        skill = 1.0 - r["fc_brier"] / r["fc_base"]
        shrink = r["fc_n"] / (r["fc_n"] + 5.0)
        return max(-1.0, min(1.0, skill)) * shrink

    def observe_resolution(self, src, spread_before, spread_after):
        with self.lock, self._db() as db:
            r = self._src_row(db, src)
            if spread_before > 1e-9:
                ratio = max(0.0, 1.0 - spread_after / spread_before)
                db.execute("UPDATE amb_src SET shrink_num=shrink_num+?,"
                           "shrink_den=shrink_den+1 WHERE src=?",
                           (ratio, str(src)))
        return self.shrink(src)

    def shrink(self, src):
        with self._db() as db:
            r = db.execute("SELECT * FROM amb_src WHERE src=?",
                           (str(src),)).fetchone()
        if not r or r["shrink_den"] == 0:
            return 0.0
        return r["shrink_num"] / r["shrink_den"]

    # ---- value features ----
    def _episodes(self, db):
        return db.execute("SELECT COUNT(*) FROM amb_ep").fetchone()[0]

    def _phi(self, db, opt, options):
        src = opt.get("src")
        spread = opt.get("spread")
        if spread is None:
            spread = self.spread(src) if src is not None else 0.0
        p = opt.get("p_hat", 0.5)
        loss = 1.0 if opt.get("loss") else 0.0
        comp = self.competence(src) if src is not None else 0.0
        others = [o for o in options if o is not opt]
        salience = 0.0
        for o in others:
            o_spread = o.get("spread")
            if o_spread is None:
                o_spread = self.spread(o.get("src")) if o.get("src") else 0.0
            salience = max(salience, 1.0 - min(1.0, o_spread * 4))
        if not others:
            salience = 0.0
        mu = opt.get("mu", 0.0)
        rng = opt.get("range", abs(mu) if mu else 1.0)
        worst_gap = mu - opt.get("min_eu", mu)
        exp_term = math.log1p(self._episodes(db)) / 6.0
        return {
            "mu": mu,
            "risk": math.sqrt(max(0.0, opt.get("known_var", 0.0))),
            "spread": spread,
            "spread_p": spread * (p - 0.5),
            "spread_loss": spread * loss,
            "spread_p_loss": spread * (p - 0.5) * loss,
            "spread_comp_gain": spread * comp * (1 - loss),
            "spread_comp_loss": spread * comp * loss,
            "spread_salience": spread * salience,
            "spread_other": spread * (1.0 if opt.get("other_knows") else 0.0),
            "spread_blame": spread * opt.get("blame", 0.0),
            "spread_hedge": spread * opt.get("hedge_corr", 0.0),
            "spread2_range": spread * spread * rng,
            "worst_gap": worst_gap,
            "spread_experience": spread * exp_term,
            "_spread": spread, "_src": src,
        }

    def _weights(self, db):
        return {r["feat"]: r["w"] for r in db.execute("SELECT * FROM amb_w")}

    def _value_phi(self, db, phi):
        w = self._weights(db)
        v = sum(w.get(f, 0.0) * phi[f] for f in FEATS)
        # mu coefficient is anchored: fresh mind value == mu exactly.
        # Learned mu weight is stored as deviation from 1.
        v += phi["mu"]
        if phi["_src"] is not None:
            r = db.execute("SELECT w_src FROM amb_src WHERE src=?",
                           (str(phi["_src"]),)).fetchone()
            if r:
                v += r["w_src"] * phi["_spread"]
        return v

    def value(self, opt, options=None):
        options = options if options is not None else [opt]
        with self._db() as db:
            return self._value_phi(db, self._phi(db, opt, options))

    def premium(self, opt, options=None):
        options = options if options is not None else [opt]
        with self._db() as db:
            phi = self._phi(db, opt, options)
            v = self._value_phi(db, phi)
            w = self._weights(db)
            risk_part = w.get("risk", 0.0) * phi["risk"]
            return {"premium": round(v - phi["mu"] - risk_part, 4),
                    "value": round(v, 4), "spread": round(phi["_spread"], 4)}

    def probs(self, options):
        with self._db() as db:
            vals = [self._value_phi(db, self._phi(db, o, options))
                    for o in options]
        mx = max(vals) if vals else 0.0
        ex = [math.exp(min(30, v - mx)) for v in vals]
        tot = sum(ex) or 1.0
        return [round(e / tot, 4) for e in ex]

    # ---- learning from choices (pairwise logistic, AdaGrad) ----
    def log_choice(self, options, chosen_id, ts=None):
        """Online pairwise-logistic step (refit() does batch AdaGrad)."""
        with self.lock, self._db() as db:
            db.execute("INSERT INTO amb_ep(ts,chosen,options) VALUES(?,?,?)",
                       (time.time() if ts is None else ts, str(chosen_id),
                        json.dumps(options)))
            phis = [(o.get("id"), self._phi(db, o, options)) for o in options]
            vals = {oid: self._value_phi(db, phi) for oid, phi in phis}
            mx = max(vals.values())
            ex = {k: math.exp(min(30, v - mx)) for k, v in vals.items()}
            tot = sum(ex.values()) or 1.0
            lr = 0.5 / math.sqrt(1 + self._episodes(db) / 50.0)
            w = self._weights(db)
            for oid, phi in phis:
                err = (1.0 if str(oid) == str(chosen_id) else 0.0) \
                    - ex[oid] / tot
                if abs(err) < 1e-9:
                    continue
                for f in FEATS:
                    if f == "mu":
                        continue
                    w[f] += lr * (err * phi[f] - 0.02 * w[f])
                if phi["_src"] is not None and phi["_spread"]:
                    self._src_row(db, phi["_src"])
                    db.execute("UPDATE amb_src SET w_src=w_src+? WHERE src=?",
                               (lr * err * phi["_spread"], str(phi["_src"])))
            for f in FEATS:
                db.execute("UPDATE amb_w SET w=? WHERE feat=?", (w[f], f))
        return self.probs(options)

    def refit(self, epochs=60):
        with self.lock, self._db() as db:
            eps = db.execute("SELECT * FROM amb_ep").fetchall()
            if not eps:
                return {"episodes": 0}
            w = {f: 0.0 for f in FEATS}
            w_src = {}
            g2 = {f: 1e-6 for f in FEATS}
            g2_src = {}
            # precompute phis (experience term uses final count; fine)
            data = []
            for e in eps:
                options = json.loads(e["options"])
                phis = [(o.get("id"), self._phi(db, o, options))
                        for o in options]
                data.append((e["chosen"], phis))
            for _ in range(epochs):
                for chosen, phis in data:
                    vals = {}
                    for oid, phi in phis:
                        v = phi["mu"] + sum(w[f] * phi[f] for f in FEATS)
                        if phi["_src"] is not None:
                            v += w_src.get(str(phi["_src"]), 0.0) * phi["_spread"]
                        vals[oid] = v
                    mx = max(vals.values())
                    ex = {k: math.exp(min(30, v - mx)) for k, v in vals.items()}
                    tot = sum(ex.values()) or 1.0
                    for oid, phi in phis:
                        p = ex[oid] / tot
                        y = 1.0 if str(oid) == str(chosen) else 0.0
                        err = y - p
                        if abs(err) < 1e-9:
                            continue
                        for f in FEATS:
                            if f == "mu":
                                continue  # anchored
                            g = err * phi[f] - 0.02 * w[f]  # L2: separable
                            # data must not send weights to infinity
                            g2[f] += g * g
                            w[f] += 0.5 * g / math.sqrt(g2[f])
                        if phi["_src"] is not None and phi["_spread"]:
                            s = str(phi["_src"])
                            # source residual shrunk harder: competence
                            # and other features explain first, w_src is
                            # only what is left over
                            g = err * phi["_spread"] \
                                - 0.2 * w_src.get(s, 0.0)
                            g2_src[s] = g2_src.get(s, 1e-6) + g * g
                            w_src[s] = w_src.get(s, 0.0) \
                                + 0.5 * g / math.sqrt(g2_src[s])
            for f in FEATS:
                db.execute("UPDATE amb_w SET w=? WHERE feat=?", (w[f], f))
            for s, v in w_src.items():
                self._src_row(db, s)
                db.execute("UPDATE amb_src SET w_src=? WHERE src=?", (v, s))
            return {"episodes": len(eps),
                    "weights": {f: round(w[f], 4) for f in FEATS}}

    # ---- information value / avoidance ----
    def log_info_choice(self, src, instrumental, exp_valence, coping,
                        sought):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO amb_info(src,instrumental,exp_valence,"
                       "coping,spread,sought) VALUES(?,?,?,?,?,?)",
                       (str(src), instrumental, exp_valence, coping,
                        self.spread(src), 1 if sought else 0))

    def _info_weights(self, db):
        rows = db.execute("SELECT * FROM amb_info").fetchall()
        w = [0.0, 0.0, 0.0, 0.0]  # instrumental, valence, coping, spread
        g2 = [1e-6] * 4
        for _ in range(80):
            for r in rows:
                x = [r["instrumental"], r["exp_valence"], r["coping"],
                     r["spread"]]
                p = _sig(sum(wi * xi for wi, xi in zip(w, x)))
                err = r["sought"] - p
                for i in range(4):
                    g = err * x[i]
                    g2[i] += g * g
                    w[i] += 0.5 * g / math.sqrt(g2[i])
        return w

    def info_value(self, src, instrumental, exp_valence=0.0, coping=0.0,
                   opt=None, options=None):
        spread = self.spread(src)
        if opt is None:
            opt = {"src": src, "mu": 0.0, "spread": spread}
        prem = abs(self.premium(opt, options)["premium"])
        amb_reduction = prem * self.shrink(src)
        with self._db() as db:
            w = self._info_weights(db)
        x = [instrumental, exp_valence, coping, spread]
        p_seek = _sig(sum(wi * xi for wi, xi in zip(w, x))) if any(w) else 0.5
        return {"instrumental": instrumental,
                "amb_reduction": round(amb_reduction, 4),
                "spread": round(spread, 4),
                "shrink": round(self.shrink(src), 4),
                "p_seek": round(p_seek, 4),
                "avoidance_pressure": round(max(0.0, instrumental)
                                            * (1 - p_seek), 4)}

    def stats(self):
        with self._db() as db:
            srcs = {}
            for r in db.execute("SELECT * FROM amb_src"):
                srcs[r["src"]] = {
                    "spread": round(self.spread(r["src"]), 4),
                    "competence": round(self.competence(r["src"]), 4),
                    "w_src": round(r["w_src"], 4),
                    "shrink": round(self.shrink(r["src"]), 4)}
            return {"episodes": self._episodes(db),
                    "weights": {f: round(v, 4)
                                for f, v in self._weights(db).items()},
                    "sources": srcs}
