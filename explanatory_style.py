"""Explanatory style: habitual valence-specific causal explanation.

Attribution owns locus evidence/responsibility, hope owns expectancy,
belief owns evidence posterior, self-compassion owns self-relating;
missing was the habit: internal/stable/global/controllable/consequence/
self-implication dimensions learned separately for good and bad events
(never one bipolar optimism score, no population positivity prior),
domain cells plus slower global pool, prior precision capped so strong
evidence always wins, habit ledger separate from calibration ledger
(recurrence/spread/intervention/locus/consequence resolutions), relief
reinforcement recorded as reinforcement never evidence. Hopelessness
load is an interaction (negative x importance x stable/global x
consequence x self x low changeability), zero for positive events or
zero importance, continuous never a diagnosis. Repair vs shame split
by controllability; externalising never erases responsibility elsewhere;
credit discounted by locus calibration. Intervention success is the
strongest control learner (control is learned, passivity default).
felt_hopelessness=False, felt_optimism=False always.
"""
import json
import math
import sqlite3
import threading
import time

DIMS = ("locus", "stability", "globality", "control", "consequence",
        "self_implication")


class ExplanatoryStyleMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS exsty_style(
              valence_sign INTEGER, domain_id INTEGER, dim TEXT,
              mean REAL DEFAULT 0, precision REAL DEFAULT 0,
              n INTEGER DEFAULT 0,
              PRIMARY KEY(valence_sign, domain_id, dim));
            CREATE TABLE IF NOT EXISTS exsty_events(
              event_id INTEGER PRIMARY KEY, domain_id INTEGER,
              valence REAL, importance REAL, posterior TEXT,
              resolved INTEGER DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS exsty_calibration(
              dim TEXT PRIMARY KEY, error_ema REAL DEFAULT 0,
              n INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _cell(self, c, vsign, domain, dim):
        r = c.execute("SELECT mean,precision,n FROM exsty_style WHERE "
                      "valence_sign=? AND domain_id=? AND dim=?",
                      (vsign, domain, dim)).fetchone()
        return (r["mean"], r["precision"], r["n"]) if r else (0.0, 0.0, 0)

    def _update_cell(self, c, vsign, domain, dim, target, rate):
        mean, prec, n = self._cell(c, vsign, domain, dim)
        new_mean = mean + rate * (target - mean)
        new_mean = max(-1.0, min(1.0, new_mean))
        c.execute("INSERT INTO exsty_style VALUES(?,?,?,?,?,1) "
                  "ON CONFLICT(valence_sign,domain_id,dim) DO UPDATE SET "
                  "mean=excluded.mean, precision=precision+excluded.precision, "
                  "n=n+1", (vsign, domain, dim, new_mean, rate))

    def _cal_factor(self, c):
        rows = c.execute("SELECT error_ema FROM exsty_calibration").fetchall()
        if not rows:
            return 1.0
        mean_err = sum(r["error_ema"] for r in rows) / len(rows)
        return 1.0 / (1.0 + 2.0 * mean_err)

    def style(self, domain_id, valence):
        vsign = 1 if valence >= 0 else -1
        with self._lock, self._db() as c:
            out = {}
            for dim in DIMS:
                gm, gp, gn = self._cell(c, vsign, 0, dim)
                dm, dp, dn = self._cell(c, vsign, domain_id, dim)
                out[dim] = {"mean": max(-1.0, min(1.0, gm + dm))
                            if domain_id != 0 else gm,
                            "global_mean": gm, "domain_mean": dm,
                            "precision": gp + dp, "n": gn + dn}
            return out

    def appraise(self, event_id, domain_id, valence, evidence=None,
                 importance=0.5, evidence_precision=1.0, pathways=0.5,
                 agency=0.5, identity_load=0.0, ts=None):
        ts = time.time() if ts is None else ts
        evidence = evidence or {}
        vsign = 1 if valence >= 0 else -1
        with self._lock, self._db() as c:
            cal = self._cal_factor(c)
            posterior, prior = {}, {}
            prior_weights = []
            for dim in DIMS:
                gm, gp, _ = self._cell(c, vsign, 0, dim)
                dm, dp, _ = self._cell(c, vsign, domain_id, dim)
                prior_mean = max(-1.0, min(1.0, gm + dm))
                prior_prec = min(2.0, gp + dp) * cal
                ev = float(evidence.get(dim, 0.0))
                denom = prior_prec + evidence_precision
                post = (prior_mean * prior_prec + ev * evidence_precision) \
                    / denom if denom > 0 else 0.0
                posterior[dim] = post
                prior[dim] = prior_mean
                prior_weights.append(prior_prec / denom if denom else 0.0)
            prior_weight = sum(prior_weights) / len(prior_weights)
            # habit ledger: style moves toward explanation actually used
            rate = 0.15 * (0.5 + importance)
            for dim in DIMS:
                self._update_cell(c, vsign, domain_id, dim,
                                  posterior[dim], rate)
                self._update_cell(c, vsign, 0, dim, posterior[dim],
                                  rate * 0.3)
            c.execute("INSERT OR REPLACE INTO exsty_events VALUES"
                      "(?,?,?,?,?,0,?)",
                      (event_id, domain_id, valence, importance,
                       json.dumps(posterior), ts))
            neg = max(0.0, -valence)
            pos = max(0.0, valence)
            changeability = max(0.0, min(1.0,
                0.5 + 0.25 * posterior["control"]
                + 0.25 * (pathways - 0.5) + 0.15 * (agency - 0.5)))
            hopeless = 0.0
            if valence < 0 and importance > 0:
                hopeless = (neg * importance
                            * (posterior["stability"] + 1) / 2
                            * (posterior["globality"] + 1) / 2
                            * (posterior["consequence"] + 1) / 2
                            * (posterior["self_implication"] + 1) / 2
                            * (1 - changeability))
            cal_rows = {r["dim"]: r["error_ema"] for r in c.execute(
                "SELECT dim,error_ema FROM exsty_calibration")}
            credit = (pos * max(0.0, posterior["locus"])
                      * max(0.0, posterior["stability"])
                      * max(0.0, posterior["globality"])
                      / (1.0 + cal_rows.get("locus", 0.0)))
            return {
                "posterior": posterior, "prior": prior,
                "prior_weight": prior_weight,
                "recurrence_expectancy": (posterior["stability"] + 1) / 2,
                "spread_expectancy": (posterior["globality"] + 1) / 2,
                "changeability": changeability,
                "hopelessness_load": hopeless,
                "credit_consolidation": credit,
                "repair_drive": neg * max(0.0, posterior["locus"])
                * max(0.0, posterior["control"]) * importance,
                "shame_load": neg * max(0.0, posterior["locus"])
                * max(0.0, -posterior["control"])
                * max(0.0, posterior["self_implication"]),
                "withdrawal_drive": neg * max(0.0, posterior["stability"])
                * max(0.0, posterior["globality"])
                * max(0.0, -posterior["control"])
                * (1 - pathways),
                "persistence_drive": changeability * importance,
                "felt_hopelessness": False, "felt_optimism": False,
            }

    def resolve(self, event_id, recurred=None, spread_fraction=None,
                intervention_effect=None, locus_validated=None,
                consequence_actual=None, relief=0.0,
                social_reinforcement=0.0):
        truth = {"stability": None if recurred is None else 2 * recurred - 1,
                 "globality": None if spread_fraction is None
                 else 2 * spread_fraction - 1,
                 "control": None if intervention_effect is None
                 else 2 * intervention_effect - 1,
                 "locus": None if locus_validated is None
                 else 2 * locus_validated - 1,
                 "consequence": None if consequence_actual is None
                 else 2 * consequence_actual - 1}
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM exsty_events WHERE event_id=?",
                          (event_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            posterior = json.loads(e["posterior"])
            vsign = 1 if e["valence"] >= 0 else -1
            for dim, t in truth.items():
                if t is None:
                    continue
                err = abs(posterior[dim] - t)
                r = c.execute("SELECT error_ema,n FROM exsty_calibration "
                              "WHERE dim=?", (dim,)).fetchone()
                if r:
                    ema = r["error_ema"] + 0.2 * (err - r["error_ema"])
                    c.execute("UPDATE exsty_calibration SET error_ema=?, "
                              "n=n+1 WHERE dim=?", (ema, dim))
                else:
                    c.execute("INSERT INTO exsty_calibration VALUES(?,?,1)",
                              (dim, err))
                # lived resolution shapes habit; intervention success is
                # the strongest control learner
                rate = 0.35 if dim == "control" else 0.15
                self._update_cell(c, vsign, e["domain_id"], dim, t, rate)
                self._update_cell(c, vsign, 0, dim, t, rate * 0.3)
            # relief/social reinforcement: habit only, capped, recorded
            # as reinforcement never evidence
            reinf = max(-0.1, min(0.1, relief + social_reinforcement))
            if reinf != 0.0:
                for dim in DIMS:
                    self._update_cell(c, vsign, e["domain_id"], dim,
                                      posterior[dim], abs(reinf))
            c.execute("UPDATE exsty_events SET resolved=1 WHERE event_id=?",
                      (event_id,))
            return {"trained": True}

    def observe_modelled(self, domain_id, valence, dims, plasticity=0.1):
        vsign = 1 if valence >= 0 else -1
        with self._lock, self._db() as c:
            for dim, v in dims.items():
                if dim in DIMS:
                    self._update_cell(c, vsign, domain_id, dim, v,
                                      plasticity)
                    self._update_cell(c, vsign, 0, dim, v,
                                      plasticity * 0.3)
            return {"observed": True}

    def stats(self):
        with self._lock, self._db() as c:
            e = c.execute("SELECT COUNT(*) n FROM exsty_events").fetchone()["n"]
            cal = {r["dim"]: round(r["error_ema"], 4) for r in c.execute(
                "SELECT dim,error_ema FROM exsty_calibration")}
            return {"events": e, "calibration_error": cal,
                    "felt_hopelessness": False, "felt_optimism": False,
                    "diagnosis_claimed": False}
