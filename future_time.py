"""Future time perspective and temporal orientation (Round 126).

No type labels, no ideal profile: orientation is descriptive mass
over lived episodes (signed temporal distance x valence x agency),
balance reported as flexibility components only. Discounting is
learned from own choices: generalised hyperbola shape alpha,
present-bias term, log-magnitude and sign coefficients, EFT /
future-self features (similarity, vividness, positivity separate) --
all zero-start, signs learned never asserted; cold mind discounts
nothing. Opportunities and limitations are separate EMAs, never
netted. Fresh-start lift, waiting ratio, deadline effect and time
affluence are learned with cold-start exactly zero / no
recommendation. felt=False.
"""
import json, math, sqlite3, threading, time

def _sig(x): return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))
def _softplus(x): return math.log1p(math.exp(-abs(x))) + max(x, 0.0)
DISC_FEATS = ["bias", "logmag", "is_loss", "vivid", "similarity", "positivity",
              "scene_valence", "goal_related", "scarcity", "uncertainty"]

class FutureTimeMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS ftp_w(k TEXT PRIMARY KEY, w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS ftp_orient(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, ctx TEXT, tau REAL, valence REAL, agency REAL, mass REAL, outcome REAL);
            CREATE TABLE IF NOT EXISTS ftp_choice(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, x TEXT, chose_later INT, pred REAL);
            CREATE TABLE IF NOT EXISTS ftp_landmark(id TEXT PRIMARY KEY, ts REAL, salience REAL);
            CREATE TABLE IF NOT EXISTS ftp_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, kind TEXT, x TEXT, y REAL, pred REAL);
            CREATE TABLE IF NOT EXISTS ftp_meta(k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _w(self, c, k):
        r = c.execute("SELECT w FROM ftp_w WHERE k=?", (k,)).fetchone()
        return r["w"] if r else 0.0
    def _set_w(self, c, k, w):
        c.execute("INSERT INTO ftp_w(k,w,n) VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET w=excluded.w,n=n+1",
                  (k, max(-6.0, min(6.0, w))))
    def _meta(self, c, k):
        r = c.execute("SELECT v FROM ftp_meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0
    def _meta_set(self, c, k, v):
        c.execute("INSERT INTO ftp_meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))

    # ---------- discounting ----------
    def _disc_params(self, c, amount, feats):
        x = {"bias": 1.0, "logmag": math.log1p(abs(amount)) / 4.0,
             "is_loss": 1.0 if amount < 0 else 0.0}
        for f in DISC_FEATS[3:]:
            x[f] = float(feats.get(f, 0.0))
        k = min(0.5, max(0.0, _softplus(sum(self._w(c, "disc:" + f) * x[f] for f in DISC_FEATS)) - math.log(2)))
        xb = {"bias": 1.0, "vivid": x["vivid"], "similarity": x["similarity"]}
        b = min(2.0, max(0.0, _softplus(sum(self._w(c, "discb:" + f) * v for f, v in xb.items())) - math.log(2)))
        alpha = _sig(self._w(c, "disc_alpha"))
        return k, b, alpha, x
    def _D(self, c, amount, delay, feats):
        if delay <= 0:
            return 1.0
        k, b, alpha, _ = self._disc_params(c, amount, feats)
        d = delay / 30.0   # k is per month: keeps gradients sane
        base = math.exp(-k * d) if alpha < 1e-3 else (1 + alpha * k * d) ** (-1.0 / alpha)
        return math.exp(-b) * base
    def discount_factor(self, amount, delay_days, **feats):
        with self.lock, self._db() as c:
            return self._D(c, amount, delay_days, feats)
    def discount(self, amount, delay_days, **feats):
        return amount * self.discount_factor(amount, delay_days, **feats)
    def choice_prob(self, sooner_amt, sooner_delay, later_amt, later_delay, **feats):
        with self.lock, self._db() as c:
            vs = sooner_amt * self._D(c, sooner_amt, sooner_delay, feats)
            vl = later_amt * self._D(c, later_amt, later_delay, feats)
            scale = max(abs(sooner_amt), abs(later_amt), 1.0)
            return _sig((vl - vs) / scale * 4.0)
    def observe_choice(self, sooner_amt, sooner_delay, later_amt, later_delay, chose_later, **feats):
        with self.lock, self._db() as c:
            keys = (["disc:" + f for f in DISC_FEATS]
                    + ["discb:" + f for f in ("bias", "vivid", "similarity")]
                    + ["disc_alpha"])
            def loss():
                vs = sooner_amt * self._D(c, sooner_amt, sooner_delay, feats)
                vl = later_amt * self._D(c, later_amt, later_delay, feats)
                scale = max(abs(sooner_amt), abs(later_amt), 1.0)
                p = _sig((vl - vs) / scale * 4.0)
                p = max(1e-9, min(1 - 1e-9, p))
                return -(chose_later * math.log(p) + (1 - chose_later) * math.log(1 - p)), p
            base_loss, pred = loss()
            n = self._meta(c, "n_choice")
            lr = 0.05 / (1 + n / 50.0)
            eps = 1e-4
            for k in keys:
                w0 = self._w(c, k)
                base_loss, _ = loss()   # recompute: earlier keys already moved
                self._set_w(c, k, w0 + eps)
                l1, _ = loss()
                self._set_w(c, k, w0)
                grad = max(-5.0, min(5.0, (l1 - base_loss) / eps))
                if grad:
                    self._set_w(c, k, w0 - lr * grad)
            self._meta_set(c, "n_choice", n + 1)
            c.execute("INSERT INTO ftp_choice(ts,x,chose_later,pred) VALUES(?,?,?,?)",
                      (time.time(), json.dumps(feats), chose_later, pred))
            return {"pred": pred}

    # ---------- orientation / horizon ----------
    def observe_orientation(self, tau, valence=0.0, agency=0.5, mass=1.0, ctx="*", outcome=None):
        with self.lock, self._db() as c:
            c.execute("INSERT INTO ftp_orient(ts,ctx,tau,valence,agency,mass,outcome) VALUES(?,?,?,?,?,?,?)",
                      (time.time(), ctx, tau, valence, agency, mass, outcome))
    def orientation(self, ctx=None):
        with self.lock, self._db() as c:
            q = "SELECT * FROM ftp_orient" + (" WHERE ctx=?" if ctx else "") + " ORDER BY id"
            eps = [dict(r) for r in c.execute(q, (ctx,) if ctx else ())]
            bins = {"past_positive": 0.0, "past_negative": 0.0, "present_hedonistic": 0.0,
                    "present_fatalistic": 0.0, "future": 0.0}
            seq = []
            for e in eps:
                if e["tau"] < -0.5:
                    b = "past_positive" if e["valence"] >= 0 else "past_negative"
                elif e["tau"] > 0.5:
                    b = "future"
                else:
                    b = "present_fatalistic" if e["agency"] < 0.5 and e["valence"] < 0 else "present_hedonistic"
                bins[b] += e["mass"]; seq.append(b)
            total = sum(bins.values())
            masses = {k: (v / total if total else 0.0) for k, v in bins.items()}
            entropy = None; switch = None
            if total:
                entropy = -sum(p * math.log(p) for p in masses.values() if p > 0)
            if len(seq) > 1:
                switch = sum(1 for a, b in zip(seq, seq[1:]) if a != b) / (len(seq) - 1)
            fut = [e for e in eps if e["tau"] > 0.5]
            past = [e for e in eps if e["tau"] < -0.5]
            def wmedian(rows):
                if not rows: return None
                rows = sorted(rows, key=lambda e: abs(e["tau"]))
                half = sum(e["mass"] for e in rows) / 2; acc = 0.0
                for e in rows:
                    acc += e["mass"]
                    if acc >= half: return math.expm1(abs(e["tau"]))
                return math.expm1(abs(rows[-1]["tau"]))
            return {"masses": masses, "entropy": entropy, "switch_rate": switch,
                    "mean_tau": sum(e["tau"] * e["mass"] for e in eps) / total if total else None,
                    "future_agency": (sum(e["agency"] * e["mass"] for e in fut) / sum(e["mass"] for e in fut)) if fut else None,
                    "horizon_days": wmedian(fut), "past_depth_days": wmedian(past),
                    "n": len(eps), "note": "descriptive masses only; no type or ideal profile"}
    def observe_horizon(self, opportunities, limitations):
        with self.lock, self._db() as c:
            for k, v in (("opportunities", opportunities), ("limitations", limitations)):
                cur = self._meta(c, k); n = self._meta(c, k + "_n")
                self._meta_set(c, k, cur + (v - cur) / (n + 1) if n else v)
                self._meta_set(c, k + "_n", n + 1)
            return {"opportunities": self._meta(c, "opportunities"),
                    "limitations": self._meta(c, "limitations")}

    # ---------- generic learned heads ----------
    def _head_learn(self, c, prefix, feats, y, logistic=False):
        pred_raw = sum(self._w(c, prefix + ":" + f) * x for f, x in feats.items())
        pred = _sig(pred_raw) if logistic else pred_raw
        err = y - pred
        norm = sum(x * x for x in feats.values())
        for f, x in feats.items():
            if x == 0: continue
            k = prefix + ":" + f
            r = c.execute("SELECT n FROM ftp_w WHERE k=?", (k,)).fetchone()
            lr = 1.0 / (10 + (r["n"] if r else 0))
            self._set_w(c, k, self._w(c, k) + lr * err * x / (1 + norm) * 4)
        return pred
    def _head_pred(self, c, prefix, feats, logistic=False):
        raw = sum(self._w(c, prefix + ":" + f) * x for f, x in feats.items())
        return _sig(raw) if logistic else raw

    # landmarks / fresh start
    def landmark(self, landmark_id, ts=None, salience=1.0):
        with self.lock, self._db() as c:
            c.execute("INSERT INTO ftp_landmark(id,ts,salience) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET ts=excluded.ts,salience=excluded.salience",
                      (landmark_id, time.time() if ts is None else ts, salience))
    def _lm_feats(self, c, days_since, days_until, salience, prior_perf):
        tau = math.exp(self._w(c, "lm:logtau")) * 14.0
        return {"bias": 1.0,
                "lift": salience * math.exp(-max(0.0, days_since) / tau) if days_since is not None else 0.0,
                "pre": math.exp(-max(0.0, days_until) / tau) if days_until is not None else 0.0,
                "int": salience * prior_perf}
    def observe_action(self, days_since=None, days_until=None, salience=1.0, prior_perf=0.0, acted=0):
        with self.lock, self._db() as c:
            feats = self._lm_feats(c, days_since, days_until, salience, prior_perf)
            return {"pred": self._head_learn(c, "lm", feats, acted, logistic=True)}
    def fresh_start_lift(self, days_since, salience=1.0, prior_perf=0.0):
        with self.lock, self._db() as c:
            if self._meta(c, "n_action") == 0 and all(self._w(c, "lm:" + f) == 0 for f in ("bias", "lift", "pre", "int")):
                return 0.0
            with_lm = self._head_pred(c, "lm", self._lm_feats(c, days_since, None, salience, prior_perf), True)
            without = self._head_pred(c, "lm", self._lm_feats(c, 10 ** 6, None, 0.0, 0.0), True)
            return with_lm - without
    # waiting
    def observe_wait(self, actual, perceived, uncertainty=0.0, occupied=0.0, explained=0.0,
                     fair=1.0, anxiety=0.0, pre_process=0.0, solo=0.0):
        feats = {"uncertainty": uncertainty, "unoccupied": 1 - occupied,
                 "unexplained": 1 - explained, "unfair": 1 - fair, "anxiety": anxiety,
                 "pre_process": pre_process, "solo": solo}
        with self.lock, self._db() as c:
            y = math.log(max(1e-9, perceived) / max(1e-9, actual))
            return {"pred_ratio": math.exp(self._head_learn(c, "wait", feats, y))}
    def perceived_wait(self, actual, uncertainty=0.0, occupied=0.0, explained=0.0,
                       fair=1.0, anxiety=0.0, pre_process=0.0, solo=0.0):
        feats = {"uncertainty": uncertainty, "unoccupied": 1 - occupied,
                 "unexplained": 1 - explained, "unfair": 1 - fair, "anxiety": anxiety,
                 "pre_process": pre_process, "solo": solo}
        with self.lock, self._db() as c:
            return actual * math.exp(self._head_pred(c, "wait", feats))
    # deadlines
    def observe_deadline(self, lead_days=7.0, interim_count=0, self_set=0.0,
                         binding_cost=0.0, completed=0, quality=None):
        feats = {"bias": 1.0, "interim": min(1.0, interim_count / 3.0),
                 "self_set": self_set, "binding_cost": binding_cost,
                 "lead": math.log1p(lead_days) / 4.0}
        with self.lock, self._db() as c:
            self._meta_set(c, "n_deadline", self._meta(c, "n_deadline") + 1)
            return {"pred": self._head_learn(c, "dl", feats, completed, logistic=True)}
    def deadline_effect(self, interim_count=0, lead_days=7.0, self_set=0.0, binding_cost=0.0):
        with self.lock, self._db() as c:
            if self._meta(c, "n_deadline") == 0:
                return 0.0
            def feats(ic):
                return {"bias": 1.0, "interim": min(1.0, ic / 3.0), "self_set": self_set,
                        "binding_cost": binding_cost, "lead": math.log1p(lead_days) / 4.0}
            return (self._head_pred(c, "dl", feats(interim_count), True)
                    - self._head_pred(c, "dl", feats(0), True))
    # affluence
    def observe_affluence(self, slack_ratio=0.5, autonomy=0.5, goal_conflict=0.0,
                          gave_time=0.0, reported=0.5):
        feats = {"bias": 1.0, "slack": slack_ratio, "autonomy": autonomy,
                 "conflict": goal_conflict, "gave": gave_time}
        with self.lock, self._db() as c:
            self._meta_set(c, "n_affluence", self._meta(c, "n_affluence") + 1)
            return {"pred": self._head_learn(c, "aff", feats, reported)}
    def affluence(self, slack_ratio=0.5, autonomy=0.5, goal_conflict=0.0, gave_time=0.0):
        feats = {"bias": 1.0, "slack": slack_ratio, "autonomy": autonomy,
                 "conflict": goal_conflict, "gave": gave_time}
        with self.lock, self._db() as c:
            if self._meta(c, "n_affluence") == 0:
                return {"predicted": None, "slack_ratio": slack_ratio}
            return {"predicted": self._head_pred(c, "aff", feats), "slack_ratio": slack_ratio}
    def stats(self):
        with self.lock, self._db() as c:
            ori = self.orientation()
            k, b, alpha, _ = self._disc_params(c, 10, {})
            return {"choices": int(self._meta(c, "n_choice")), "alpha": alpha,
                    "present_bias": b, "k_reference": k,
                    "orientation": ori["masses"], "entropy": ori["entropy"],
                    "horizon_days": ori["horizon_days"],
                    "opportunities": self._meta(c, "opportunities") or None,
                    "limitations": self._meta(c, "limitations") or None,
                    "felt": False}
