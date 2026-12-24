"""Cognitive dissonance, deeper (Round 127). Measure-only.

Magnitude is a ratio D/(D+C), not a sum. Arousal, discomfort proxy
and motivation are separate heads; misattribution and unrelated
self-affirmation damp motivation only, never the ratio. Choice /
justification / responsibility coefficients are zero-start learned
and may shrink to zero (replication-null consistent). Routes compete
by learned propensity minus resistance; hypocrisy loads on behaviour
repair; vicarious and culture-interaction features have learned,
sign-flippable weights, no group labels. Two shift channels:
dissonance (rejection latitude, discomfort-gated) vs self-perception
(acceptance latitude, no discomfort needed).

Hard honesty gate: any route requiring assertion against recorded
evidence is excluded from permissible routes regardless of learned
relief; it only raises rationalisation risk and scrutiny >= 1.
Nothing here mutates beliefs. No felt-discomfort claim.
"""
import math, sqlite3, threading, time

ROUTES = ["revise_attitude", "change_behaviour", "add_consonant",
          "trivialise", "affirm_elsewhere", "avoid_misattribute"]
def _clip(x, lo, hi): return max(lo, min(hi, x))
def _sig(x): return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))

class DissonanceMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS cogd_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              focal TEXT, ratio REAL, discrepancy REAL, importance REAL, choice REAL,
              justification REAL, motivation REAL, route_taken TEXT, relief REAL,
              truth_cost REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS cogd_w(head TEXT, feat TEXT, w REAL DEFAULT 0,
              g REAL DEFAULT 0, n INT DEFAULT 0, PRIMARY KEY(head,feat));
            CREATE TABLE IF NOT EXISTS cogd_choice(id INTEGER PRIMARY KEY AUTOINCREMENT,
              chosen TEXT, rejected TEXT, pre_chosen REAL, pre_rejected REAL,
              post_chosen REAL, post_rejected REAL, irrevocability REAL,
              responsibility REAL, pre_ts REAL, choice_ts REAL, post_ts REAL);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _w(self, c, head, feat):
        r = c.execute("SELECT w FROM cogd_w WHERE head=? AND feat=?", (head, feat)).fetchone()
        return r["w"] if r else 0.0
    def _learn(self, c, head, feat, grad, lr=0.4):
        r = c.execute("SELECT w,g,n FROM cogd_w WHERE head=? AND feat=?", (head, feat)).fetchone()
        w, g, n = (r["w"], r["g"], r["n"]) if r else (0.0, 0.0, 0)
        g += grad * grad
        w = _clip(w + lr * grad / (math.sqrt(g) + 1e-9), -4, 4)
        c.execute("""INSERT INTO cogd_w(head,feat,w,g,n) VALUES(?,?,?,?,?)
          ON CONFLICT(head,feat) DO UPDATE SET w=excluded.w,g=excluded.g,n=excluded.n""",
          (head, feat, w, g, n + 1))
    def _head(self, c, head, feats, target=None):
        pred = sum(self._w(c, head, f) * x for f, x in feats.items())
        if target is not None:
            err = target - pred
            for f, x in feats.items():
                if x: self._learn(c, head, f, err * x)
        return pred
    def _features(self, kw):
        D = kw.get("dissonant_mass", 1.0); C = kw.get("consonant_mass", 1.0)
        ratio = D / (D + C) if D + C > 0 else 0.0
        disc = kw.get("discrepancy", 0.5); choice = kw.get("choice", 0.5)
        just = kw.get("justification", 0.0); resp = kw.get("responsibility", 0.5)
        fore = kw.get("foreseeability", 0.5)
        return ratio, {
            "ratio": ratio, "action_conflict": kw.get("action_conflict", 0.0),
            "importance": kw.get("importance", 0.5),
            "induced": disc * choice * resp * fore * (1 - just),
            "justification": just, "choice": choice,
            "hypocrisy": kw.get("advocacy", 0.0) * kw.get("failure_salience", 0.0),
            "effort_just": kw.get("effort", 0.0) * choice * kw.get("disappointment", 0.0),
            "vicarious": (kw.get("other_discrepancy", 0.0) * kw.get("other_id", 0.0)
                          * kw.get("other_proto", 0.0) * kw.get("actor_choice", 0.0)
                          * kw.get("aversive", 0.0)),
            "audience_rel": kw.get("audience", 0.0) * kw.get("self_relational", 0.0),
            "private_pers": (1 - kw.get("audience", 0.0)) * kw.get("self_personal", 0.0),
            "beneficiary_rel": kw.get("beneficiary_other", 0.0) * kw.get("self_relational", 0.0),
            "affirm_match": kw.get("affirm_match", 0.0),
            "irrevocable": kw.get("irrevocability", 0.0),
            "publicity": kw.get("publicity", 0.0),
        }
    def pressure(self, **kw):
        with self.lock, self._db() as c:
            return self._pressure(c, kw)
    def _pressure(self, c, kw):
        ratio, feats = self._features(kw)
        arousal = self._head(c, "arousal", feats)
        discomfort = self._head(c, "discomfort", feats)
        misattr = kw.get("misattr", 0.0)
        affirm = kw.get("affirm", 0.0); affirm_rel = kw.get("affirm_relevance", 0.0)
        damp = (1 - _clip(self._w(c, "motivation", "misattr"), 0, 1) * misattr) \
             * (1 - _clip(self._w(c, "motivation", "affirm"), 0, 1) * affirm * (1 - affirm_rel))
        motivation = discomfort * max(0.0, damp)
        # route propensities: learned heads + hypocrisy loading on repair
        route_feats = {"motivation": motivation, "hypocrisy": feats["hypocrisy"], "induced": feats["induced"]}
        logits = {}
        for i, route in enumerate(ROUTES):
            logits[route] = self._head(c, f"route{i}", route_feats)
        mx = max(logits.values())
        ex = {k: math.exp(v - mx) for k, v in logits.items()}
        tot = sum(ex.values())
        propensities = {k: v / tot for k, v in ex.items()}
        # two shift channels
        latitude_rej = kw.get("latitude_rejection", 0.0)
        latitude_acc = kw.get("latitude_acceptance", 0.0)
        clarity = kw.get("clarity", 0.5)
        shift_diss = self._head(c, "shift_diss",
                                {"gate": latitude_rej * clarity * motivation,
                                 "induced": feats["induced"]})
        shift_sp = self._head(c, "shift_selfperc",
                              {"gate": latitude_acc * (1 - clarity) * kw.get("choice", 0.5)
                                       * (1 - kw.get("justification", 0.0))})
        inflate = self._head(c, "inflate", {"effort_just": feats["effort_just"]})
        false_assertion = kw.get("false_assertion", 0.0)
        evidence = kw.get("evidence_strength", 0.0)
        permissible, blocked = [], []
        for route in ROUTES:
            if route in ("add_consonant", "trivialise", "revise_attitude") and \
               (false_assertion > 0 or evidence > 0.7):
                blocked.append(route)
            else:
                permissible.append(route)
        risk = max((propensities[r] for r in blocked), default=0.0) * max(0.0, motivation)
        return {"ratio": ratio, "arousal_pred": arousal,
                "discomfort_proxy_pred": discomfort, "motivation": motivation,
                "route_propensities": propensities,
                "permissible_routes": permissible, "blocked_routes": blocked,
                "rationalisation_risk": risk,
                "scrutiny_multiplier": 1.0 + risk,
                "shift_dissonance_channel": shift_diss,
                "shift_self_perception_channel": shift_sp,
                "value_inflation_risk": inflate, "felt_discomfort": False}
    def record_episode(self, focal="*", route_taken=None, relief=None, truth_cost=0.0,
                       arousal_obs=None, discomfort_obs=None, attitude_shift=None,
                       value_inflation=None, **kw):
        with self.lock, self._db() as c:
            ratio, feats = self._features(kw)
            before = self._pressure(c, kw)
            if arousal_obs is not None:
                self._head(c, "arousal", feats, arousal_obs)
            if discomfort_obs is not None:
                self._head(c, "discomfort", feats, discomfort_obs)
                # motivation dampers learn from discomfort->motivation gap proxy:
                # relief observed under misattr/affirm teaches the damper
                if relief is not None:
                    if kw.get("misattr", 0) > 0:
                        self._learn(c, "motivation", "misattr", relief * kw["misattr"])
                    if kw.get("affirm", 0) > 0:
                        self._learn(c, "motivation", "affirm",
                                    relief * kw["affirm"] * (1 - kw.get("affirm_relevance", 0)))
            if route_taken in ROUTES and relief is not None:
                route_feats = {"motivation": before["motivation"], "hypocrisy": feats["hypocrisy"], "induced": feats["induced"]}
                target = relief - truth_cost
                self._head(c, f"route{ROUTES.index(route_taken)}", route_feats, target)
            if attitude_shift is not None:
                latitude_rej = kw.get("latitude_rejection", 0.0)
                latitude_acc = kw.get("latitude_acceptance", 0.0)
                clarity = kw.get("clarity", 0.5)
                self._head(c, "shift_diss",
                           {"gate": latitude_rej * clarity * before["motivation"],
                            "induced": feats["induced"]}, attitude_shift)
                self._head(c, "shift_selfperc",
                           {"gate": latitude_acc * (1 - clarity) * kw.get("choice", 0.5)
                                    * (1 - kw.get("justification", 0.0))}, attitude_shift)
            if value_inflation is not None:
                self._head(c, "inflate", {"effort_just": feats["effort_just"]}, value_inflation)
            c.execute("""INSERT INTO cogd_ep(focal,ratio,discrepancy,importance,choice,
              justification,motivation,route_taken,relief,truth_cost,ts)
              VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              (focal, ratio, kw.get("discrepancy", 0.5), kw.get("importance", 0.5),
               kw.get("choice", 0.5), kw.get("justification", 0.0), before["motivation"],
               route_taken, relief, truth_cost, time.time()))
            return before
    def record_choice(self, chosen, rejected, pre_chosen=None, pre_rejected=None,
                      post_chosen=None, post_rejected=None, irrevocability=0.5,
                      responsibility=0.5, pre_ts=None, choice_ts=None, post_ts=None):
        with self.lock, self._db() as c:
            c.execute("""INSERT INTO cogd_choice(chosen,rejected,pre_chosen,pre_rejected,
              post_chosen,post_rejected,irrevocability,responsibility,pre_ts,choice_ts,post_ts)
              VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              (chosen, rejected, pre_chosen, pre_rejected, post_chosen, post_rejected,
               irrevocability, responsibility, pre_ts, choice_ts, post_ts))
            return self._spreading(c, chosen)
    def _spreading(self, c, chosen):
        r = c.execute("SELECT * FROM cogd_choice WHERE chosen=? ORDER BY id DESC", (chosen,)).fetchone()
        if not r or r["pre_ts"] is None or r["choice_ts"] is None or r["pre_ts"] >= r["choice_ts"]:
            return None   # no pre-rating artifact guard: uninterpretable
        if None in (r["pre_chosen"], r["pre_rejected"], r["post_chosen"], r["post_rejected"]):
            return None
        pre_gap = r["pre_chosen"] - r["pre_rejected"]
        post_gap = r["post_chosen"] - r["post_rejected"]
        closeness = 1.0 / (1.0 + abs(pre_gap))
        return {"spreading": post_gap - pre_gap, "closeness": closeness,
                "risk": closeness * r["irrevocability"] * r["responsibility"]}
    def spreading(self, chosen):
        with self.lock, self._db() as c: return self._spreading(c, chosen)
    def stats(self):
        with self.lock, self._db() as c:
            return {"episodes": c.execute("SELECT COUNT(*) n FROM cogd_ep").fetchone()["n"],
                    "choices": c.execute("SELECT COUNT(*) n FROM cogd_choice").fetchone()["n"],
                    "felt_discomfort": False,
                    "note": "measure-only; honesty gate above comfort"}
