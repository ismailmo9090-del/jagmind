"""Circadian phase dynamics + chronotype (functional analogue only).
No biological clock / melatonin / felt sleepiness claimed. Phase, period,
amplitude and chronotype are estimated from lived activity/light/outcome
timestamps: zero-amplitude start, no preset peak hour, label or channel
rhythm. phi = hours into cycle, 0 = alerting nadir.

Mechanics: phi advances at fitted tau (intrinsic period, ~24.18h in
humans, so default drift is delay); light pulses shift phase via a
phase-response curve whose sign flips at the nadir, with saturating dose
and gain inversely related to amplitude; biological-night light suppresses
amplitude. Per-channel rhythms are learned separately (channels may peak
at opposite phases or not at all — synchrony must be earned from data).
Chronotype is continuous fitted phase; social jetlag is the constrained
vs free schedule mismatch, with learned outcome cost. Ultradian and annual
harmonics are evidence-penalised so absent rhythms stay ~0. Masking
(context) is reported separately from the endogenous component.
sleep_gate() is the two-process interface: Process S (homeostatic
pressure) is owned by the sleep module, Process C (alerting) lives here.
"""
import math, sqlite3, threading

def _sig(x): return 1 / (1 + math.exp(-max(-30, min(30, x))))
def _wrap(x, p=24.0): return (x + p / 2) % p - p / 2

class CircadianMind:
    PRIORS = dict(phi=0.0, tau=24.0, amp=0.0, last_ts=-1.0, peak_h=-1.0,
                  fit_r2=0.0, ultra_tau=0.0, ultra_a=0.0, ultra_b=0.0,
                  ultra_ev=0.0, season_a=0.0, season_b=0.0, w_s=1.0, w_c=1.0,
                  mask=0.0, prc_gain=1.2, base_q=0.0, cost=0.0,
                  last_shift=0.0, marker_ts=-1.0, marker_phi=-1.0)

    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS circ_params(k TEXT PRIMARY KEY, v REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS circ_obs(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, channel TEXT, value REAL, weight REAL, context REAL);
            CREATE TABLE IF NOT EXISTS circ_channels(name TEXT PRIMARY KEY,
              mu REAL DEFAULT 0, a REAL DEFAULT 0, b REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS circ_schedule(id INTEGER PRIMARY KEY AUTOINCREMENT,
              constrained REAL, midpoint_h REAL, duration_h REAL);""")
            for k, v in self.PRIORS.items():
                db.execute("INSERT OR IGNORE INTO circ_params VALUES(?,?,0)", (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _g(self, db, k):
        return db.execute("SELECT v FROM circ_params WHERE k=?", (k,)).fetchone()[0]

    def _s(self, db, k, v):
        db.execute("UPDATE circ_params SET v=?,n=n+1 WHERE k=?", (v, k))

    def _advance(self, db, ts):
        last, tau = self._g(db, "last_ts"), self._g(db, "tau")
        if last >= 0 and ts > last:
            dt = (ts - last) / 3600.0
            self._s(db, "phi", (self._g(db, "phi") + dt) % tau)
            amp = self._g(db, "amp")
            tgt = math.sqrt(max(0.0, self._g(db, "fit_r2")))
            self._s(db, "amp", amp + (tgt - amp) * (1 - math.exp(-dt / 72.0)))
        if ts > last: self._s(db, "last_ts", ts)
        return self._g(db, "phi")

    def _phi_at(self, db, ts):
        last = self._g(db, "last_ts")
        return (self._g(db, "phi")
                + ((ts - last) / 3600.0 if last >= 0 else 0)) % self._g(db, "tau")

    def observe(self, ts, channel, value, weight=1.0, context=0.0):
        with self.lock, self._db() as db:
            phi, tau = self._advance(db, ts), self._g(db, "tau")
            db.execute("INSERT INTO circ_obs(ts,channel,value,weight,context) "
                       "VALUES(?,?,?,?,?)", (ts, channel, value, weight, context))
            db.execute("INSERT OR IGNORE INTO circ_channels(name) VALUES(?)",
                       (channel,))
            r = db.execute("SELECT * FROM circ_channels WHERE name=?",
                           (channel,)).fetchone()
            th = 2 * math.pi * phi / tau; c, s = math.cos(th), math.sin(th)
            pred = r["mu"] + r["a"] * c + r["b"] * s + self._g(db, "mask") * context
            err, lr = value - pred, 0.08 * weight / (1 + 0.01 * r["n"])
            db.execute("UPDATE circ_channels SET mu=?,a=?,b=?,n=n+1 WHERE name=?",
                       (r["mu"] + lr * err, r["a"] + lr * err * c,
                        r["b"] + lr * err * s, channel))
            self._s(db, "mask", self._g(db, "mask") + lr * err * context)
            return {"phase_h": round(phi, 3), "pred": round(pred, 4),
                    "err": round(err, 4)}

    def observe_light(self, ts, lux, minutes, daylength_h=None):
        with self.lock, self._db() as db:
            phi, tau, amp = (self._advance(db, ts), self._g(db, "tau"),
                             self._g(db, "amp"))
            dose = (lux / (lux + 120.0)) * (1 - math.exp(-minutes / 45.0))
            shift = max(-3.0, min(3.0, self._g(db, "prc_gain") * dose
                                  * math.sin(2 * math.pi * phi / tau)
                                  / (0.35 + amp)))
            self._s(db, "phi", (phi + shift) % tau)
            self._s(db, "last_shift", shift)
            night = max(0.0, math.cos(2 * math.pi * phi / tau))
            self._s(db, "amp", amp * math.exp(-0.35 * dose * night))
            db.execute("INSERT INTO circ_obs(ts,channel,value,weight,context) "
                       "VALUES(?,?,?,?,?)",
                       (ts, "__light", dose, 1.0, daylength_h or 0.0))
            return {"shift_h": round(shift, 4), "dose": round(dose, 4),
                    "phase_h": round(self._g(db, "phi"), 3),
                    "amp": round(self._g(db, "amp"), 4)}

    def observe_phase_marker(self, ts, observed_phi):
        with self.lock, self._db() as db:
            phi, tau = self._advance(db, ts), self._g(db, "tau")
            err = _wrap(observed_phi - phi, tau)
            if self._g(db, "marker_phi") < 0:
                self._s(db, "phi", observed_phi % tau); err = 0.0
            else:
                self._s(db, "phi", (phi + 0.7 * err) % tau)
            mt, mp = self._g(db, "marker_ts"), self._g(db, "marker_phi")
            if mt >= 0 and abs(_wrap(observed_phi - mp, tau)) < 0.5 \
                    and ts - mt > 20 * 3600:
                tau_obs = (ts - mt) / 3600.0 / max(1, round((ts - mt) / 3600.0 / 24.0))
                if 22.5 < tau_obs < 26:
                    self._s(db, "tau", tau + 0.3 * (tau_obs - tau))
            ls = self._g(db, "last_shift")
            if abs(ls) > 0.05:
                g = self._g(db, "prc_gain") + 0.05 * err * (1 if ls > 0 else -1)
                self._s(db, "prc_gain", max(0.05, min(2.0, g)))
                self._s(db, "last_shift", 0.0)
            self._s(db, "marker_ts", ts); self._s(db, "marker_phi", observed_phi)
            return {"err_h": round(err, 3), "tau": round(self._g(db, "tau"), 3)}

    @staticmethod
    def _fit_harm(ts_h, ys, period):
        w = 2 * math.pi / period; cc = cs = ss = cy = sy = 0.0
        for t, y in zip(ts_h, ys):
            c, s = math.cos(w * t), math.sin(w * t)
            cc += c * c; cs += c * s; ss += s * s; cy += c * y; sy += s * y
        det = cc * ss - cs * cs
        if abs(det) < 1e-9: return 0.0, 0.0, sum(y * y for y in ys)
        a, b = (cy * ss - sy * cs) / det, (sy * cc - cy * cs) / det
        return a, b, max(0.0, sum(y * y for y in ys) - (a * cy + b * sy))

    def refit(self):
        with self.lock, self._db() as db:
            rows = db.execute("SELECT ts,channel,value FROM circ_obs "
                              "WHERE channel!='__light'").fetchall()
            if len(rows) < 24: return {"n": len(rows), "confidence": 0.0}
            groups = {}
            for r in rows: groups.setdefault(r["channel"], []).append(r)
            mus = {ch: sum(r["value"] for r in rs) / len(rs)
                   for ch, rs in groups.items()}
            data = {ch: ([r["ts"] / 3600.0 for r in rs],
                         [r["value"] - mus[ch] for r in rs])
                    for ch, rs in groups.items()}
            syy = sum(v * v for _, ys in data.values() for v in ys) or 1e-9
            t_all = [r["ts"] / 3600.0 for r in rows]
            span = max(t_all) - min(t_all)
            best, tau_c = None, 23.0
            while tau_c <= 25.601:
                sse, fits = 0.0, {}
                for ch, (tt, yy) in data.items():
                    a, b, e = self._fit_harm(tt, yy, tau_c)
                    fits[ch] = (a, b); sse += e
                if best is None or sse < best[2]: best = (tau_c, fits, sse)
                tau_c += 0.02
            tau_c, fits, sse = best
            r2 = max(0.0, 1 - sse / syy); conf = r2 * min(1.0, span / 240.0)
            self._s(db, "tau", self._g(db, "tau") + conf * (tau_c - self._g(db, "tau")))
            a, b = max(fits.values(), key=lambda ab: math.hypot(*ab))
            # amplitude = rhythm magnitude x fit quality: a tiny-but-clean
            # rhythm is still a weak pacemaker and shifts easily
            self._s(db, "fit_r2", r2)
            self._s(db, "amp", math.sqrt(r2) * min(1.0, math.hypot(a, b)))
            self._s(db, "peak_h", (math.atan2(b, a) / (2 * math.pi / tau_c)) % tau_c)
            w = 2 * math.pi / tau_c
            resid = [(r["value"] - mus[r["channel"]])
                     - (fits[r["channel"]][0] * math.cos(w * r["ts"] / 3600.0)
                        + fits[r["channel"]][1] * math.sin(w * r["ts"] / 3600.0))
                     for r in rows]
            ub, p = None, 0.5
            while p <= 3.001:
                ua, ub_, usse = self._fit_harm(t_all, resid, p)
                if ub is None or usse < ub[3]: ub = (p, ua, ub_, usse)
                p += 0.05
            ev = (sse - ub[3]) / syy - 2 * math.log(len(rows)) / len(rows)
            for k, v in dict(ultra_tau=ub[0], ultra_a=ub[1], ultra_b=ub[2],
                             ultra_ev=ev).items():
                self._s(db, k, v)
            resid2 = resid
            if ev > 0.02:
                wu = 2 * math.pi / ub[0]
                resid2 = [r - (ub[1] * math.cos(wu * ti) + ub[2] * math.sin(wu * ti))
                          for ti, r in zip(t_all, resid)]
            if span > 24 * 300:
                sa, sb, _ = self._fit_harm(t_all, resid2, 24 * 365.25)
                self._s(db, "season_a", sa); self._s(db, "season_b", sb)
            return {"n": len(rows), "tau_fit": round(tau_c, 3),
                    "r2": round(r2, 3), "confidence": round(conf, 3),
                    "peak_h": round(self._g(db, "peak_h"), 2),
                    "ultra_tau": round(ub[0], 2),
                    "ultra_evidence": round(ev, 3),
                    "season_amp": round(math.hypot(self._g(db, "season_a"),
                                                   self._g(db, "season_b")), 3)}

    def predict(self, channel, ts, context=0.0):
        with self._db() as db:
            phi, tau = self._phi_at(db, ts), self._g(db, "tau")
            r = db.execute("SELECT * FROM circ_channels WHERE name=?",
                           (channel,)).fetchone()
            mu, a, b = (r["mu"], r["a"], r["b"]) if r else (0.0, 0.0, 0.0)
            th = 2 * math.pi * phi / tau
            endo = mu + a * math.cos(th) + b * math.sin(th)
            if self._g(db, "ultra_ev") > 0.02 and self._g(db, "ultra_tau") > 0:
                wu, tu = 2 * math.pi / self._g(db, "ultra_tau"), ts / 3600.0
                endo += (self._g(db, "ultra_a") * math.cos(wu * tu)
                         + self._g(db, "ultra_b") * math.sin(wu * tu))
            wa, ta = 2 * math.pi / (24 * 365.25), ts / 3600.0
            endo += (self._g(db, "season_a") * math.cos(wa * ta)
                     + self._g(db, "season_b") * math.sin(wa * ta))
            return {"endogenous": round(endo, 4),
                    "masked": round(endo + self._g(db, "mask") * context, 4),
                    "phase_h": round(phi, 3), "amp": round(self._g(db, "amp"), 3),
                    "channel_amp": round(math.hypot(a, b), 4)}

    def alerting(self, channel, ts):
        with self._db() as db:
            r = db.execute("SELECT * FROM circ_channels WHERE name=?",
                           (channel,)).fetchone()
            if not r or math.hypot(r["a"], r["b"]) < 1e-6: return 0.0
            th = 2 * math.pi * self._phi_at(db, ts) / self._g(db, "tau")
            unit = (r["a"] * math.cos(th) + r["b"] * math.sin(th)) \
                / math.hypot(r["a"], r["b"])
            return round(self._g(db, "amp") * unit, 4)

    def sleep_gate(self, s_pressure, ts, channel="alertness"):
        with self._db() as db:
            c = self.alerting(channel, ts)
            return {"propensity": round(_sig(self._g(db, "w_s") * s_pressure
                                             - self._g(db, "w_c") * c), 4),
                    "process_c": c,
                    "wake_maintenance": round(max(0.0, c) * s_pressure, 4)}

    def observe_sleep(self, ts, asleep, s_pressure, channel="alertness"):
        with self.lock, self._db() as db:
            c = self.alerting(channel, ts)
            p = _sig(self._g(db, "w_s") * s_pressure - self._g(db, "w_c") * c)
            err = (1.0 if asleep else 0.0) - p
            self._s(db, "w_s", max(0.0, self._g(db, "w_s") + 0.1 * err * s_pressure))
            self._s(db, "w_c", max(0.0, self._g(db, "w_c") - 0.1 * err * c))
            return {"p": round(p, 4)}

    def record_schedule(self, constrained, midpoint_h, duration_h):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO circ_schedule(constrained,midpoint_h,duration_h) "
                       "VALUES(?,?,?)", (constrained, midpoint_h % 24, duration_h))

    def chronotype(self):
        with self._db() as db:
            out = {}
            for key, cond in (("free", "constrained<0.5"),
                              ("constrained", "constrained>=0.5")):
                rows = db.execute(
                    f"SELECT midpoint_h,duration_h FROM circ_schedule WHERE {cond}"
                ).fetchall()
                if rows:
                    ang = [2 * math.pi * r[0] / 24 for r in rows]
                    m = math.atan2(sum(map(math.sin, ang)), sum(map(math.cos, ang)))
                    out[key] = ((m * 24 / (2 * math.pi)) % 24,
                                sum(r[1] for r in rows) / len(rows), len(rows))
            if "free" not in out:
                return {"chronotype_midpoint_h": None, "social_jetlag_h": None}
            mid, dur_f, _ = out["free"]; chron, jetlag = mid, 0.0
            if "constrained" in out:
                avg = (dur_f * out["free"][2]
                       + out["constrained"][1] * out["constrained"][2]) \
                    / (out["free"][2] + out["constrained"][2])
                if dur_f > avg: chron = (mid - (dur_f - avg) / 2) % 24
                jetlag = abs(_wrap(mid - out["constrained"][0]))
            return {"chronotype_midpoint_h": round(chron, 2),
                    "social_jetlag_h": round(jetlag, 2),
                    "free_midpoint_h": round(mid, 2)}

    def observe_outcome(self, ts, quality, mismatch_h=None):
        with self.lock, self._db() as db:
            jet = (self.chronotype()["social_jetlag_h"] or 0.0) \
                if mismatch_h is None else abs(mismatch_h)
            err = quality - (self._g(db, "base_q") - self._g(db, "cost") * jet)
            self._s(db, "base_q", self._g(db, "base_q") + 0.05 * err)
            self._s(db, "cost", max(0.0, self._g(db, "cost") - 0.05 * err * jet))
            return {"jetlag_h": jet, "cost": round(self._g(db, "cost"), 4)}

    def days_to_shift(self, delta_h):
        with self._db() as db:
            cap = self._g(db, "prc_gain") * 0.95 / (0.35 + self._g(db, "amp"))
            drift = self._g(db, "tau") - 24.0
            return round(abs(delta_h)
                         / max(0.05, (cap - drift) if delta_h > 0 else (cap + drift)), 2)

    def stats(self):
        with self._db() as db:
            ch = {r["name"]: round(math.hypot(r["a"], r["b"]), 3)
                  for r in db.execute("SELECT * FROM circ_channels")}
            return {"module": "circadian",
                    "n_obs": db.execute("SELECT COUNT(*) FROM circ_obs").fetchone()[0],
                    "tau_h": round(self._g(db, "tau"), 3),
                    "phase_h": round(self._g(db, "phi"), 2),
                    "amp": round(self._g(db, "amp"), 3),
                    "peak_h": round(self._g(db, "peak_h"), 2),
                    "fit_r2": round(self._g(db, "fit_r2"), 3),
                    "channel_amps": ch,
                    "ultra_tau_h": round(self._g(db, "ultra_tau"), 2),
                    "ultra_evidence": round(self._g(db, "ultra_ev"), 3),
                    "season_amp": round(math.hypot(self._g(db, "season_a"),
                                                   self._g(db, "season_b")), 3),
                    **self.chronotype(),
                    "felt_sleepiness": False,
                    "biological_clock_claimed": False}
