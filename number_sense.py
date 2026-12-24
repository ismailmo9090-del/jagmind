"""Number sense and magnitude cognition (round 85).

ANS Weber fraction learned, subitizing/counting elbow learned,
log-linear number line mixing, SNARC slope sign learned,
anchoring assimilation/contrast by kind, whole-number ratio
bias. Functional analogue only.
"""
import math, sqlite3, threading, time


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _sig(z):
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


class NumberSenseMind:
    PRIORS = dict(log_w=-1.2, cap=3.0, tau=0.7, rt_sub=60., rt_cnt=280.,
                  err_sub=0.02, log_a=0.0, pow_b=0.85, lam_a=1.0,
                  lam_b=-0.35, snarc=0.0, anch_symbolic=0.25,
                  anch_nonsymbolic=-0.10, anch_prev=0.10,
                  ratio_bias=0.0, conf_a=0.0, conf_b=0.3, lr=0.05)

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS num_state(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS num_trials(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT,
              ctx TEXT, a REAL, b REAL, resp REAL, truth REAL,
              correct INTEGER, rt_ms REAL);
            """)
            for k, v in self.PRIORS.items():
                db.execute("INSERT OR IGNORE INTO num_state VALUES(?,?)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _get(self, db, k):
        return db.execute("SELECT v FROM num_state WHERE k=?",
                          (k,)).fetchone()["v"]

    def _set(self, db, k, v):
        db.execute("UPDATE num_state SET v=? WHERE k=?", (v, k))

    def _log(self, db, kind, ctx, a, b, resp, truth, correct, rt):
        db.execute("INSERT INTO num_trials(ts,kind,ctx,a,b,resp,truth,"
                   "correct,rt_ms) VALUES(?,?,?,?,?,?,?,?,?)",
                   (time.time(), kind, ctx, a, b, resp, truth, correct, rt))

    @property
    def w(self):
        with self._db() as db:
            return math.exp(self._get(db, "log_w"))

    def compare(self, a, b):
        w = self.w
        z = (math.log(a) - math.log(b)) / (math.sqrt(2) * w)
        p = _phi(z)
        return dict(p_a_larger=p, difficulty=1 - abs(2 * p - 1),
                    ratio=min(a, b) / max(a, b))

    def record_comparison(self, a, b, chose_a, rt_ms=None, ctx="number"):
        with self.lock, self._db() as db:
            correct = int((a > b) == bool(chose_a))
            self._log(db, "compare", ctx, a, b, float(chose_a),
                      float(a > b), correct, rt_ms)
            w = math.exp(self._get(db, "log_w"))
            z = (math.log(a) - math.log(b)) / (math.sqrt(2) * w)
            p = _phi(z)
            y = 1.0 if chose_a else 0.0
            dphi = math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
            grad = ((y - p) / (max(p, 1e-9) * max(1 - p, 1e-9))) * dphi * (-z)
            self._set(db, "log_w",
                      self._get(db, "log_w") + self._get(db, "lr") * grad)
            return correct

    def enumerate(self, n):
        with self._db() as db:
            cap = self._get(db, "cap")
            tau = max(self._get(db, "tau"), 1e-3)
            p_sub = _sig((cap - n) / tau)
            rt = (p_sub * self._get(db, "rt_sub") * n
                  + (1 - p_sub) * self._get(db, "rt_cnt") * n)
            w = math.exp(self._get(db, "log_w"))
            rel_err = math.sqrt(p_sub * self._get(db, "err_sub") ** 2
                                + (1 - p_sub) * w ** 2)
            return dict(p_subitize=p_sub, expected_rt_ms=rt,
                        expected_abs_err=rel_err * n)

    def record_enumeration(self, n, reported, rt_ms):
        with self.lock, self._db() as db:
            self._log(db, "enum", "count", n, None, reported, n,
                      int(reported == n), rt_ms)
            rows = db.execute("SELECT a,rt_ms FROM num_trials WHERE "
                              "kind='enum' AND rt_ms IS NOT NULL").fetchall()
            if len(rows) < 8:
                return
            best = None
            for cap in sorted({r["a"] for r in rows}):
                lo = [r["rt_ms"] / r["a"] for r in rows if r["a"] <= cap]
                hi = [r["rt_ms"] / r["a"] for r in rows if r["a"] > cap]
                if not lo or not hi:
                    continue
                ml, mh = sum(lo) / len(lo), sum(hi) / len(hi)
                sse = (sum((x - ml) ** 2 for x in lo)
                       + sum((x - mh) ** 2 for x in hi))
                if best is None or sse < best[0]:
                    best = (sse, cap, ml, mh)
            if best:
                _, cap, ml, mh = best
                self._set(db, "cap", cap)
                self._set(db, "rt_sub", ml)
                self._set(db, "rt_cnt", mh)

    def _lam(self, db, lo, hi):
        return _sig(self._get(db, "lam_a")
                    + self._get(db, "lam_b") * math.log10(hi - lo + 1))

    def place(self, v, lo, hi):
        with self._db() as db:
            lin = (v - lo) / (hi - lo)
            log = math.log1p(v - lo) / math.log1p(hi - lo)
            lam = self._lam(db, lo, hi)
            return dict(fraction=(1 - lam) * lin + lam * log, lam=lam)

    def record_placement(self, v, lo, hi, placed_fraction):
        with self.lock, self._db() as db:
            self._log(db, "place", "line", v, hi - lo, placed_fraction,
                      (v - lo) / (hi - lo), None, None)
            lin = (v - lo) / (hi - lo)
            log = math.log1p(v - lo) / math.log1p(hi - lo)
            lam = self._lam(db, lo, hi)
            pred = (1 - lam) * lin + lam * log
            err = placed_fraction - pred
            g = err * (log - lin) * lam * (1 - lam)
            lr = self._get(db, "lr") * 4
            self._set(db, "lam_a", self._get(db, "lam_a") + lr * g)
            self._set(db, "lam_b", self._get(db, "lam_b")
                      + lr * g * math.log10(hi - lo + 1))

    def spatial_bias(self, v, lo, hi):
        with self._db() as db:
            x = (math.log1p(v - lo) / math.log1p(hi - lo)) - 0.5
            return self._get(db, "snarc") * x

    def record_spatial(self, v, lo, hi, side, rt_ms, baseline_ms):
        with self.lock, self._db() as db:
            x = (math.log1p(v - lo) / math.log1p(hi - lo)) - 0.5
            adv = (baseline_ms - rt_ms) / max(baseline_ms, 1.0)
            self._log(db, "snarc", "space", v, hi - lo, side, adv,
                      None, rt_ms)
            self._set(db, "snarc", self._get(db, "snarc")
                      + self._get(db, "lr") * (adv * side
                                               - self._get(db, "snarc")
                                               * x * x) * x)

    def estimate(self, signal, anchor=None, anchor_kind="symbolic",
                 prev_estimate=None):
        with self._db() as db:
            est = math.exp(self._get(db, "log_a")) * signal ** self._get(
                db, "pow_b")
            if anchor:
                k = self._get(db, "anch_" + anchor_kind)
                est = math.exp((1 - k) * math.log(est)
                               + k * math.log(anchor))
            if prev_estimate:
                k = self._get(db, "anch_prev")
                est = math.exp((1 - k) * math.log(est)
                               + k * math.log(prev_estimate))
            return dict(estimate=est,
                        rel_uncertainty=math.exp(self._get(db, "log_w")))

    def perceive_ratio(self, num, den):
        with self._db() as db:
            total = num + den
            r = num / max(den, 1e-9)
            biased = r * math.exp(self._get(db, "ratio_bias")
                                  * math.log1p(total))
            conf = _sig(self._get(db, "conf_a")
                        + self._get(db, "conf_b") * math.log1p(total))
            return dict(ratio=r, perceived=biased, confidence=conf)

    def record_ratio_choice(self, n1, d1, n2, d2, chose_first):
        with self.lock, self._db() as db:
            true_first = (n1 / d1) > (n2 / d2)
            big_first = (n1 + d1) > (n2 + d2)
            self._log(db, "ratio", "proportion", n1 / d1, n2 / d2,
                      float(chose_first), float(true_first),
                      int(chose_first == true_first), None)
            if true_first != big_first:
                pull = 1.0 if chose_first == big_first else -1.0
                self._set(db, "ratio_bias", self._get(db, "ratio_bias")
                          + self._get(db, "lr") * 0.1 * pull)
                self._set(db, "conf_b", self._get(db, "conf_b")
                          + self._get(db, "lr") * 0.1
                          * (1 if chose_first == true_first else -1))

    def stats(self):
        with self._db() as db:
            s = {r["k"]: round(r["v"], 4) for r in db.execute(
                "SELECT k,v FROM num_state")}
            counts = {r["kind"]: r["c"] for r in db.execute(
                "SELECT kind,COUNT(*) c FROM num_trials GROUP BY kind")}
            acc = db.execute("SELECT AVG(correct) FROM num_trials "
                             "WHERE correct IS NOT NULL").fetchone()[0]
            return dict(weber_fraction=round(
                            math.exp(self._get(db, "log_w")), 4),
                        capacity=s["cap"], snarc_slope=s["snarc"],
                        pow_b=s["pow_b"],
                        anchor_symbolic=s["anch_symbolic"],
                        anchor_nonsymbolic=s["anch_nonsymbolic"],
                        ratio_bias=s["ratio_bias"], trials=counts,
                        accuracy=None if acc is None else round(acc, 3))
