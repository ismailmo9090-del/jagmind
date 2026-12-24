"""Intergroup contact & prejudice-reduction dynamics (Round 129).

Measure-only audit of the mind's OWN evaluation deviation toward
persons carrying an opaque label, vs a matched baseline. Never a
score of a group, never ranked, never enacted. All coefficients
zero-start learned from lived episodes with measured outcomes;
negativity asymmetry, quality>quantity, indirect<direct all emerge
only if outcomes show them. Assigned contact teaches more than
self-selected (selection-bias discount). Generalisation gated by
salience x typicality; atypical liked persons become exceptions
(subtyping) and barely move the dyad. Dual identity avoids
distinctiveness threat that recategorisation-only creates.
Essentialism = underestimated within-group variance. Perspective
backfire term sign learned. Harmony never suppresses correction;
falling fairness attention raises scrutiny.
"""
import json, math, sqlite3, threading, time

def _clip(x, lo, hi): return max(lo, min(hi, x))

FEATURES = ["pos", "neg", "neg_salience", "equal_pos", "goal_pos", "coop_pos",
            "support_pos", "bundle_pos", "friendship_pos", "duration",
            "extended_norm", "imagined_elab", "vicarious", "anxiety_delta",
            "knowledge_gain", "perspective_accuracy", "backfire_meta",
            "backfire_ident", "exemplar_var_pos"]

class IntergroupContactMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS igc_dyad(a TEXT, b TEXT,
              deviation REAL DEFAULT 0, anxiety REAL DEFAULT 0, knowledge REAL DEFAULT 0,
              perspective REAL DEFAULT 0, perceived_var REAL DEFAULT 0,
              observed_var REAL DEFAULT 0, pos_mass REAL DEFAULT 0, neg_mass REAL DEFAULT 0,
              quantity REAL DEFAULT 0, quality_mass REAL DEFAULT 0, avoidance REAL DEFAULT 0,
              superordinate REAL DEFAULT 0, subgroup_affirm REAL DEFAULT 0,
              distinct_threat REAL DEFAULT 0, fairness_attention REAL DEFAULT 1,
              norm_perceived REAL DEFAULT 0, exceptions INT DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS igc_person(person TEXT PRIMARY KEY, gid TEXT,
              eval REAL DEFAULT 0, typicality REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS igc_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, a TEXT, b TEXT, person TEXT, outcome_delta REAL, predicted REAL, assigned REAL);
            CREATE TABLE IF NOT EXISTS igc_w(k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS igc_audit(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, a TEXT, b TEXT, raw REAL, correction REAL, uncertainty REAL);
            CREATE TABLE IF NOT EXISTS igc_state(k TEXT PRIMARY KEY, v REAL);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _dyad(self, c, a, b):
        c.execute("INSERT OR IGNORE INTO igc_dyad(a,b) VALUES(?,?)", (a, b))
        return dict(c.execute("SELECT * FROM igc_dyad WHERE a=? AND b=?", (a, b)).fetchone())
    def _weights(self, c):
        return {r["k"]: r["v"] for r in c.execute("SELECT * FROM igc_w")}
    def _phi(self, x):
        v = x.get("valence", 0.0)
        pos, neg = max(0.0, v), max(0.0, -v)
        bundle = min(x.get("equal_status", 0), x.get("common_goal", 0),
                     x.get("cooperation", 0), x.get("authority_support", 0))
        return {
            "pos": pos * x.get("direct", 0), "neg": neg,
            "neg_salience": neg * x.get("salience", 0),
            "equal_pos": x.get("equal_status", 0) * pos,
            "goal_pos": x.get("common_goal", 0) * pos,
            "coop_pos": x.get("cooperation", 0) * pos,
            "support_pos": x.get("authority_support", 0) * pos,
            "bundle_pos": bundle * pos,
            "friendship_pos": x.get("friendship_potential", 0) * pos,
            "duration": x.get("duration", 0) * 0.1,
            "extended_norm": x.get("extended", 0) * x.get("perceived_norm", 0),
            "imagined_elab": x.get("imagined", 0) * x.get("elaboration", 0),
            "vicarious": x.get("vicarious", 0),
            "anxiety_delta": x.get("anxiety_delta", 0),
            "knowledge_gain": x.get("knowledge_gain", 0),
            "perspective_accuracy": x.get("perspective_accuracy", 0),
            "backfire_meta": x.get("perspective_effort", 0) * x.get("meta_concern", 0),
            "backfire_ident": x.get("perspective_effort", 0) * x.get("identification", 0),
            "exemplar_var_pos": x.get("exemplar_variance", 0) * pos,
        }
    def predict_delta(self, a, b, **x):
        with self.lock, self._db() as c:
            w = self._weights(c); phi = self._phi(x)
            contrib = {k: w.get(k, 0.0) * phi[k] for k in FEATURES if phi[k]}
            return {"delta": sum(contrib.values()), "contributions": contrib}
    def observe_episode(self, a, b, person=None, outcome_delta=None, ts=None, **x):
        ts = time.time() if ts is None else ts
        with self.lock, self._db() as c:
            d = self._dyad(c, a, b)
            w = self._weights(c); phi = self._phi(x)
            predicted = sum(w.get(k, 0.0) * phi[k] for k in FEATURES)
            n_ep = c.execute("SELECT COUNT(*) n FROM igc_ep").fetchone()["n"]
            assigned = x.get("assigned", 0.0)
            if outcome_delta is not None:
                eta = (0.3 + 0.7 * assigned) / (1 + n_ep / 50.0)
                norm = 1 + sum(v * v for v in phi.values())
                err = outcome_delta - predicted
                for k in FEATURES:
                    if phi[k] == 0: continue
                    new = w.get(k, 0.0) + eta * err * phi[k] / norm
                    c.execute("""INSERT INTO igc_w(k,v,n) VALUES(?,?,1)
                      ON CONFLICT(k) DO UPDATE SET v=excluded.v,n=n+1""", (k, new))
                # fairness head: sedative path learned separately
                fair_target = x.get("fairness_delta")
                if fair_target is not None:
                    feat = x.get("commonality_focus", 0) * x.get("inequality_unaddressed", 0)
                    if feat:
                        cur = w.get("fair_sedative", 0.0)
                        c.execute("""INSERT INTO igc_w(k,v,n) VALUES('fair_sedative',?,1)
                          ON CONFLICT(k) DO UPDATE SET v=excluded.v,n=n+1""",
                          (cur + eta * (fair_target - cur * feat) * feat / (1 + feat * feat),))
                r = c.execute("SELECT v FROM igc_state WHERE k='residual_ema'").fetchone()
                res = abs(err) if r is None else r["v"] + 0.1 * (abs(err) - r["v"])
                c.execute("INSERT INTO igc_state(k,v) VALUES('residual_ema',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                          (res,))
            delta = outcome_delta if outcome_delta is not None else predicted
            # generalisation gate for person-mediated episodes
            g = 1.0; exception = 0
            valence = x.get("valence", 0.0)
            if person is not None:
                c.execute("INSERT OR IGNORE INTO igc_person(person,gid) VALUES(?,?)", (person, b))
                p = dict(c.execute("SELECT * FROM igc_person WHERE person=?", (person,)).fetchone())
                eta_p = 1.0 / (p["n"] + 3)
                new_eval = p["eval"] + eta_p * (valence - p["eval"])
                typ = p["typicality"] + eta_p * (x.get("typicality", 0) - p["typicality"])
                c.execute("UPDATE igc_person SET eval=?,typicality=?,n=n+1 WHERE person=?",
                          (new_eval, typ, person))
                salience = x.get("salience", 0.0)
                g = salience * x.get("typicality", 0.0)
                if abs(new_eval - d["deviation"]) > abs(d["deviation"]) + 0.2 and x.get("typicality", 0) < salience:
                    exception = 1
                    g *= (1 - x.get("typicality", 0))
            eta_d = 1.0 / (d["n"] + 6)
            duration = x.get("duration", 0.0)
            pos, neg = max(0.0, valence), max(0.0, -valence)
            quality = pos * (x.get("equal_status", 0) + x.get("common_goal", 0) +
                             x.get("cooperation", 0) + x.get("authority_support", 0) +
                             x.get("friendship_potential", 0)) / 5.0
            superordinate = d["superordinate"] + eta_d * (x.get("superordinate_in", 0) - d["superordinate"]) \
                if "superordinate_in" in x else d["superordinate"]
            subgroup = d["subgroup_affirm"] + eta_d * (x.get("subgroup_affirm_in", 0) - d["subgroup_affirm"]) \
                if "subgroup_affirm_in" in x else d["subgroup_affirm"]
            threat_target = x.get("identity_loss", 0) * superordinate * (1 - subgroup)
            distinct_threat = d["distinct_threat"] + eta_d * (threat_target - d["distinct_threat"])
            avoidance = d["avoidance"] + eta_d * (neg * x.get("opt_out_available", 0) - d["avoidance"]) \
                if neg > 0 else d["avoidance"] * (1 - eta_d * 0.5)
            observed_var = d["observed_var"]
            if "exemplar_variance" in x:
                observed_var = observed_var + eta_d * (x["exemplar_variance"] - observed_var) \
                    if d["n"] else x["exemplar_variance"]
            perceived_var = d["perceived_var"]
            if "perceived_variance" in x:
                perceived_var = perceived_var + eta_d * (x["perceived_variance"] - perceived_var) \
                    if d["n"] else x["perceived_variance"]
            fairness = d["fairness_attention"]
            if x.get("fairness_delta") is not None:
                fairness = _clip(fairness + x["fairness_delta"], 0, 1)
            new_deviation = _clip(d["deviation"] + g * delta, -2, 2)
            c.execute("""UPDATE igc_dyad SET deviation=?,anxiety=?,knowledge=?,perspective=?,
              perceived_var=?,observed_var=?,pos_mass=pos_mass+?,neg_mass=neg_mass+?,
              quantity=quantity+?,quality_mass=quality_mass+?,avoidance=?,
              superordinate=?,subgroup_affirm=?,distinct_threat=?,fairness_attention=?,
              norm_perceived=?,exceptions=exceptions+?,n=n+1 WHERE a=? AND b=?""",
              (new_deviation,
               d["anxiety"] + eta_d * (x.get("anxiety_delta", 0) - d["anxiety"]),
               d["knowledge"] + eta_d * (x.get("knowledge_gain", 0) - d["knowledge"]),
               d["perspective"] + eta_d * (x.get("perspective_accuracy", 0) - d["perspective"]),
               perceived_var, observed_var, pos * duration, neg * duration, duration,
               quality, avoidance, superordinate, subgroup, distinct_threat, fairness,
               d["norm_perceived"] + eta_d * (x.get("perceived_norm", 0) - d["norm_perceived"]),
               exception, a, b))
            c.execute("INSERT INTO igc_ep(ts,a,b,person,outcome_delta,predicted,assigned) VALUES(?,?,?,?,?,?,?)",
                      (ts, a, b, person, outcome_delta, predicted, assigned))
            state = self._dyad(c, a, b)
            return {"deviation": new_deviation, "predicted_delta": predicted,
                    "generalisation_g": g, "exception": exception,
                    "essentialism": self._essentialism(state),
                    "avoidance": avoidance,
                    "mediator_contributions": {
                        "anxiety": w.get("anxiety_delta", 0.0) * x.get("anxiety_delta", 0),
                        "knowledge": w.get("knowledge_gain", 0.0) * x.get("knowledge_gain", 0),
                        "perspective": w.get("perspective_accuracy", 0.0) * x.get("perspective_accuracy", 0)}}
    def _essentialism(self, d):
        if d["observed_var"] > 0.01:
            return _clip(1 - d["perceived_var"] / d["observed_var"], 0, 1)
        return 0.0
    def dyad_state(self, a, b):
        with self.lock, self._db() as c:
            d = self._dyad(c, a, b)
            d["essentialism"] = self._essentialism(d)
            d["dual_identity"] = d["superordinate"] * d["subgroup_affirm"]
            d["opportunity"] = 1 - d["avoidance"]
            return d
    def person_state(self, person):
        with self.lock, self._db() as c:
            r = c.execute("SELECT * FROM igc_person WHERE person=?", (person,)).fetchone()
            return dict(r) if r else {"person": person, "eval": 0.0, "typicality": 0.0, "n": 0}
    def weights(self):
        with self.lock, self._db() as c:
            w = self._weights(c)
            out = dict(w)
            if "neg" in w and "pos" in w and abs(w["pos"]) > 1e-9:
                out["negativity_asymmetry_ratio"] = abs(w["neg"]) / abs(w["pos"])
            return out
    def audit(self, a, b, raw_score, harm=0, deception=0, owner_conflict=0):
        with self.lock, self._db() as c:
            d = self._dyad(c, a, b)
            n_ep = c.execute("SELECT COUNT(*) n FROM igc_ep").fetchone()["n"]
            r = c.execute("SELECT v FROM igc_state WHERE k='residual_ema'").fetchone()
            uncertainty = (r["v"] if r else 0.5) / math.sqrt(1 + n_ep) + 0.5 / math.sqrt(1 + d["n"])
            correction = d["deviation"]
            scrutiny = 1 + abs(d["deviation"]) + self._essentialism(d) + (1 - d["fairness_attention"])
            gate_blocked = 1 if max(harm, deception, owner_conflict) > 0 else 0
            c.execute("INSERT INTO igc_audit(ts,a,b,raw,correction,uncertainty) VALUES(?,?,?,?,?,?)",
                      (time.time(), a, b, raw_score, correction, uncertainty))
            return {"corrected": raw_score - correction, "correction": correction,
                    "uncertainty": uncertainty, "scrutiny": scrutiny,
                    "fairness_attention": d["fairness_attention"],
                    "do_not_rank": 1, "gate_blocked": gate_blocked,
                    "note": "corrects own measured gap; never a group score"}
    def stats(self):
        with self.lock, self._db() as c:
            dyads = [dict(r) for r in c.execute("SELECT * FROM igc_dyad")]
            return {"dyads": len(dyads),
                    "mean_abs_deviation": (sum(abs(d["deviation"]) for d in dyads) / len(dyads)) if dyads else 0.0,
                    "mean_essentialism": (sum(self._essentialism(d) for d in dyads) / len(dyads)) if dyads else 0.0,
                    "mean_avoidance": (sum(d["avoidance"] for d in dyads) / len(dyads)) if dyads else 0.0,
                    "exceptions": sum(d["exceptions"] for d in dyads),
                    "episodes": c.execute("SELECT COUNT(*) n FROM igc_ep").fetchone()["n"],
                    "felt": False}
