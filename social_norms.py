"""Social norms psychology (Round 136).

Descriptive/injunctive/stated channels never pooled; focus state gates
which channel drives prediction; descriptive norm is a magnet to the
average (boomerang signed relative to own position). Distinct-person
counting with diminishing repeat increments (visibility bias measured).
Second-order beliefs vs private attitudes = pluralistic ignorance,
signed with uncertainty. Dynamic trend level+slope separate,
preconformity forecast. Internalisation from unobserved/autonomous/
costly compliance; coerced compliance does not raise endorsement.
Enforcement learned Q-heads, antisocial guard structural (compliant
actor sanction score zero), proportionality cap. Tipping interval
learned from flip episodes, no universal constant. Hard gates: owner
position locks output, truth claim locks public=private, norms are
information never orders, no cross-group ranking.
"""
import json, math, sqlite3, threading

def _clip(x, lo, hi): return max(lo, min(hi, x))
def _sigmoid(x): return 1 / (1 + math.exp(-max(-30, min(30, x))))

class SocialNormMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS snorm_norm(group_id TEXT, norm_id TEXT,
              emp_a REAL DEFAULT 1, emp_b REAL DEFAULT 1, inj_a REAL DEFAULT 1,
              inj_b REAL DEFAULT 1, stated_a REAL DEFAULT 1, stated_b REAL DEFAULT 1,
              act_mean REAL DEFAULT 0, act_m2 REAL DEFAULT 0, act_n INT DEFAULT 0,
              sanction_a REAL DEFAULT 1, sanction_b REAL DEFAULT 1,
              second_norm_sum REAL DEFAULT 0, second_n INT DEFAULT 0,
              private_sum REAL DEFAULT 0, private_n INT DEFAULT 0,
              endorsement REAL DEFAULT 0, compliance_ema REAL DEFAULT 0,
              trend_n INT DEFAULT 0, trend_st REAL DEFAULT 0, trend_sy REAL DEFAULT 0,
              trend_sty REAL DEFAULT 0, trend_stt REAL DEFAULT 0,
              focus_desc REAL DEFAULT 0.33, focus_inj REAL DEFAULT 0.33,
              focus_dyn REAL DEFAULT 0.34, tip_lo REAL DEFAULT 0, tip_hi REAL DEFAULT 1,
              PRIMARY KEY(group_id,norm_id));
            CREATE TABLE IF NOT EXISTS snorm_actor(group_id TEXT, norm_id TEXT, actor_id TEXT,
              n_events INT DEFAULT 0, n_comply INT DEFAULT 0,
              PRIMARY KEY(group_id,norm_id,actor_id));
            CREATE TABLE IF NOT EXISTS snorm_source(source_id TEXT PRIMARY KEY,
              rel_a REAL DEFAULT 1, rel_b REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS snorm_w(head TEXT, feat TEXT, w REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(head,feat));
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _norm(self, c, group_id, norm_id):
        c.execute("INSERT OR IGNORE INTO snorm_norm(group_id,norm_id) VALUES(?,?)",
                  (group_id, norm_id))
        return dict(c.execute("SELECT * FROM snorm_norm WHERE group_id=? AND norm_id=?",
                              (group_id, norm_id)).fetchone())
    def _save(self, c, n):
        cols = [k for k in n if k not in ("group_id", "norm_id")]
        c.execute(f"UPDATE snorm_norm SET {','.join(k+'=?' for k in cols)} WHERE group_id=? AND norm_id=?",
                  [n[k] for k in cols] + [n["group_id"], n["norm_id"]])
    def observe_behaviour(self, group_id, norm_id, actor_id, comply, ts=0.0, act_value=None):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            c.execute("INSERT OR IGNORE INTO snorm_actor VALUES(?,?,?,0,0)",
                      (group_id, norm_id, actor_id))
            actor = dict(c.execute("""SELECT * FROM snorm_actor WHERE group_id=? AND norm_id=?
              AND actor_id=?""", (group_id, norm_id, actor_id)).fetchone())
            increment = 1.0 / (1 + actor["n_events"])
            if comply:
                n["emp_a"] += increment
            else:
                n["emp_b"] += increment
            c.execute("""UPDATE snorm_actor SET n_events=n_events+1,n_comply=n_comply+?
              WHERE group_id=? AND norm_id=? AND actor_id=?""",
              (1 if comply else 0, group_id, norm_id, actor_id))
            value = act_value if act_value is not None else (1.0 if comply else 0.0)
            n["act_n"] += 1
            delta = value - n["act_mean"]
            n["act_mean"] += delta / n["act_n"]
            n["act_m2"] += delta * (value - n["act_mean"])
            level = n["emp_a"] / (n["emp_a"] + n["emp_b"])
            # trend tracks raw behaviour over time (dynamic norm slope),
            # not the cumulative posterior level
            n["trend_n"] += 1; n["trend_st"] += ts; n["trend_sy"] += value
            n["trend_sty"] += ts * value; n["trend_stt"] += ts * ts
            self._save(c, n)
            return {"descriptive": level}
    def observe_stated_rule(self, group_id, norm_id, source_id, strength, speaker_cost=0.0):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            c.execute("INSERT OR IGNORE INTO snorm_source(source_id) VALUES(?)", (source_id,))
            src = dict(c.execute("SELECT * FROM snorm_source WHERE source_id=?",
                                 (source_id,)).fetchone())
            reliability = src["rel_a"] / (src["rel_a"] + src["rel_b"])
            weight = reliability * (0.3 + 0.7 * speaker_cost)
            n["stated_a"] += weight * strength
            n["stated_b"] += weight * (1 - strength)
            self._save(c, n)
            return {"stated": n["stated_a"] / (n["stated_a"] + n["stated_b"])}
    def observe_reaction(self, group_id, norm_id, approve, sanctioned=False, severity=0.0):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            if approve:
                n["inj_a"] += 1
            else:
                n["inj_b"] += 1
            if sanctioned:
                n["sanction_a"] += 1
            else:
                n["sanction_b"] += 1
            self._save(c, n)
            return {"injunctive": n["inj_a"] / (n["inj_a"] + n["inj_b"])}
    def observe_second_order(self, group_id, norm_id, est_norm):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            n["second_norm_sum"] += est_norm; n["second_n"] += 1
            self._save(c, n)
    def observe_private(self, group_id, norm_id, stance):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            n["private_sum"] += stance; n["private_n"] += 1
            self._save(c, n)
    def observe_focus(self, group_id, norm_id, channel, intensity):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            key = {"descriptive": "focus_desc", "injunctive": "focus_inj",
                   "dynamic": "focus_dyn"}[channel]
            n[key] = n[key] + 0.5 * (intensity - n[key])
            total = n["focus_desc"] + n["focus_inj"] + n["focus_dyn"]
            for k in ("focus_desc", "focus_inj", "focus_dyn"):
                n[k] /= total
            self._save(c, n)
            return {"focus": {k: n[k] for k in ("focus_desc", "focus_inj", "focus_dyn")}}
    def observe_own_compliance(self, group_id, norm_id, complied, observed=True,
                               coerced=False, autonomy=0.5, cost=0.0):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            n["compliance_ema"] += 0.2 * ((1.0 if complied else 0.0) - n["compliance_ema"])
            if complied and not coerced:
                gain = autonomy * (0.5 + cost) * (1.0 if not observed else 0.4)
                n["endorsement"] = _clip(n["endorsement"] + 0.15 * gain * (1 - n["endorsement"]), 0, 1)
            elif complied and coerced:
                n["endorsement"] = _clip(n["endorsement"] - 0.02, 0, 1)
            self._save(c, n)
            return {"endorsement": n["endorsement"], "compliance": n["compliance_ema"]}
    def _trend_slope(self, n):
        denom = n["trend_n"] * n["trend_stt"] - n["trend_st"] ** 2
        if n["trend_n"] < 2 or denom == 0:
            return 0.0
        return (n["trend_n"] * n["trend_sty"] - n["trend_st"] * n["trend_sy"]) / denom
    def belief(self, group_id, norm_id):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            descriptive = n["emp_a"] / (n["emp_a"] + n["emp_b"])
            injunctive = n["inj_a"] / (n["inj_a"] + n["inj_b"])
            stated = n["stated_a"] / (n["stated_a"] + n["stated_b"])
            actors = [dict(r) for r in c.execute(
                "SELECT * FROM snorm_actor WHERE group_id=? AND norm_id=?", (group_id, norm_id))]
            total_events = sum(a["n_events"] for a in actors)
            exposure = sum(a["n_comply"] for a in actors) / total_events if total_events else 0.0
            person = (sum(1 for a in actors if a["n_comply"] > a["n_events"] / 2) / len(actors)
                      if actors else 0.0)
            second = n["second_norm_sum"] / n["second_n"] if n["second_n"] else None
            private = n["private_sum"] / n["private_n"] if n["private_n"] else None
            pi = (second - private) if second is not None and private is not None else None
            slope = self._trend_slope(n)
            sanction_p = n["sanction_a"] / (n["sanction_a"] + n["sanction_b"])
            return {"descriptive": descriptive, "injunctive": injunctive, "stated": stated,
                    "exposure_share": exposure, "person_share": person,
                    "visibility_bias": exposure - person,
                    "stated_observed_gap": stated - descriptive,
                    "second_order": second, "private": private,
                    "pluralistic_ignorance": pi, "trend_slope": slope,
                    "sanction_p": sanction_p, "endorsement": n["endorsement"],
                    "compliance": n["compliance_ema"],
                    "persistence_unobserved": _clip(0.7 * n["endorsement"] +
                                                    0.3 * n["compliance_ema"], 0, 1),
                    "tip_interval": [n["tip_lo"], n["tip_hi"]],
                    "focus": {"descriptive": n["focus_desc"], "injunctive": n["focus_inj"],
                              "dynamic": n["focus_dyn"]}}
    def forecast(self, group_id, norm_id, horizon=10.0):
        b = self.belief(group_id, norm_id)
        return {"level": b["descriptive"], "slope": b["trend_slope"],
                "forecast": _clip(b["descriptive"] + b["trend_slope"] * horizon, 0, 1)}
    def predict(self, group_id, norm_id, own_position=0.5, horizon=10.0,
                owner_position=None, truth_claim=0):
        if owner_position is not None:
            return {"predicted": owner_position, "locked": "owner"}
        b = self.belief(group_id, norm_id)
        dynamic = _clip(b["descriptive"] + b["trend_slope"] * horizon, 0, 1)
        # descriptive magnet: pull toward average signed vs own position
        desc_pull = own_position + 0.8 * (b["descriptive"] - own_position)
        predicted = (b["focus"]["descriptive"] * desc_pull
                     + b["focus"]["injunctive"] * b["injunctive"]
                     + b["focus"]["dynamic"] * dynamic)
        if truth_claim:
            return {"predicted": predicted, "public": predicted, "private": predicted,
                    "locked": "truth"}
        return {"predicted": _clip(predicted, 0, 1), "descriptive_pull": desc_pull,
                "dynamic_forecast": dynamic}
    def violation(self, group_id, norm_id, act, intent=0.5, harm=0.5):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            var = n["act_m2"] / n["act_n"] if n["act_n"] > 1 else 0.25
            deviation = act - n["act_mean"]
            z = abs(deviation) / math.sqrt(var + 0.01)
            clarity = abs(n["inj_a"] / (n["inj_a"] + n["inj_b"]) - 0.5) * 2
            return {"deviation": deviation, "z": z,
                    "salience": z * (0.5 + clarity) * (0.5 + intent) * (0.5 + harm)}
    def _enforce_feats(self, deviation, intent, harm, repetition, others_enforce,
                       sanction_of_enforcer, cost):
        return {"deviation": deviation, "intent": intent, "harm": harm,
                "repetition": repetition, "others_enforce": others_enforce,
                "sanction_of_enforcer": sanction_of_enforcer, "cost": cost, "const": 1.0}
    def _train_w(self, c, head, feats, y):
        w = {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM snorm_w WHERE head=?", (head,))}
        pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
        err = y - pred
        for name, x in feats.items():
            if x == 0: continue
            r = c.execute("SELECT w,n FROM snorm_w WHERE head=? AND feat=?",
                          (head, name)).fetchone()
            cur, n = (r["w"], r["n"]) if r else (0.0, 0)
            cur = cur + (2.0 / (10 + n)) * err * x
            c.execute("""INSERT INTO snorm_w(head,feat,w,n) VALUES(?,?,?,1)
              ON CONFLICT(head,feat) DO UPDATE SET w=excluded.w,n=n+1""", (head, name, cur))
    def decide_enforce(self, group_id, norm_id, deviation, intent=0.5, harm=0.5,
                       repetition=0.0, others_enforce=0.5, sanction_of_enforcer=0.0,
                       cost=0.2, deception=0, disproportionate=0):
        if deception or disproportionate:
            return {"action": "refuse", "sanction_p": 0.0, "gate": "hard"}
        if deviation <= 0:
            return {"action": "ignore", "sanction_p": 0.0,
                    "note": "compliant actor never sanctioned"}
        with self.lock, self._db() as c:
            feats = self._enforce_feats(deviation, intent, harm, repetition,
                                        others_enforce, sanction_of_enforcer, cost)
            w = {r["feat"]: r["w"] for r in c.execute(
                "SELECT feat,w FROM snorm_w WHERE head='enforce'")}
            score = sum(w.get(k, 0.0) * v for k, v in feats.items())
            sanction_p = _sigmoid(score)
            max_severity = deviation * harm
            return {"action": "sanction" if sanction_p > 0.5 else "remind",
                    "sanction_p": sanction_p, "max_severity": max_severity}
    def resolve_enforcement(self, deviation, intent, harm, repetition, others_enforce,
                            sanction_of_enforcer, cost, outcome):
        with self.lock, self._db() as c:
            feats = self._enforce_feats(deviation, intent, harm, repetition,
                                        others_enforce, sanction_of_enforcer, cost)
            self._train_w(c, "enforce", feats, outcome)
            return {"trained": True}
    def observe_flip(self, group_id, norm_id, minority_share, flipped):
        with self.lock, self._db() as c:
            n = self._norm(c, group_id, norm_id)
            if flipped:
                n["tip_hi"] = min(n["tip_hi"], minority_share)
            else:
                n["tip_lo"] = max(n["tip_lo"], minority_share)
            self._save(c, n)
            return {"tip_interval": [n["tip_lo"], n["tip_hi"]]}
    def tipping(self, group_id, norm_id, minority_share, committed=0.5):
        b = self.belief(group_id, norm_id)
        lo, hi = b["tip_interval"]
        mid = (lo + hi) / 2
        return {"flip_p": _sigmoid(8 * (minority_share - mid) + committed - 0.5),
                "tip_interval": [lo, hi], "width": hi - lo}
    def stats(self):
        with self.lock, self._db() as c:
            return {"norms": c.execute("SELECT COUNT(*) n FROM snorm_norm").fetchone()["n"],
                    "actors": c.execute("SELECT COUNT(*) n FROM snorm_actor").fetchone()["n"],
                    "cross_group_ranking": False, "felt": False}
