"""Rejection sensitivity and ostracism dynamics (Round 123).

A detection-and-fortification loop: learned per-person/context
rejection prior -> ambiguous-cue perception (bias emerges only if
ambiguous cues actually predicted rejection) -> alarm criterion that
adapts to miss/false-alarm costs (signal detection, sensitivity
separate from bias) -> reflexive alarm vs reflective appraisal as
separate heads -> need-threat channels (opaque) -> response bids
priced by learned fortification minus learned self-fulfilling cost
(a response that restores control now but provokes future rejection
is priced by its own track record) -> chronic resource depletion and
resignation as a continuous index. Priors are for the mind's own
anticipation only; no ranking of people is ever output. felt=False.
"""
import json, math, sqlite3, threading, time
from statistics import NormalDist
_ND = NormalDist()

def _sig(x): return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))
def _logit(p):
    p = max(1e-6, min(1 - 1e-6, p)); return math.log(p / (1 - p))
def _clip(x, lo, hi): return max(lo, min(hi, x))

class RejectionMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS rej_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              person TEXT, ctx TEXT, cue REAL, ambiguity REAL, bond REAL, stake REAL,
              prior_p REAL, perceived_p REAL, alarm INT, outcome INT, distress REAL,
              anxious REAL, angry REAL, self_blame REAL, other_blame REAL,
              reincl_possible REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS rej_need(ep INT, channel TEXT, delta REAL, recovered REAL);
            CREATE TABLE IF NOT EXISTS rej_prior(person TEXT, ctx TEXT, rej_w REAL DEFAULT 0,
              acc_w REAL DEFAULT 0, n INT DEFAULT 0, anxious_ema REAL DEFAULT 0,
              angry_ema REAL DEFAULT 0, PRIMARY KEY(person,ctx));
            CREATE TABLE IF NOT EXISTS rej_resp(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ep INT, arm TEXT, feats_json TEXT, recovery_json TEXT,
              reincluded REAL, next_rejection REAL, cost REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS rej_w(k TEXT PRIMARY KEY, w REAL DEFAULT 0, g REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rej_state(id INT PRIMARY KEY, theta REAL DEFAULT 0.5,
              chronic_load REAL DEFAULT 0, resource REAL DEFAULT 1);
            INSERT OR IGNORE INTO rej_state(id) VALUES(1);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _w(self, c, k):
        r = c.execute("SELECT w FROM rej_w WHERE k=?", (k,)).fetchone()
        return r["w"] if r else 0.0
    def _learn(self, c, k, grad, lr=0.4):
        r = c.execute("SELECT w,g,n FROM rej_w WHERE k=?", (k,)).fetchone()
        w, g, n = (r["w"], r["g"], r["n"]) if r else (0.0, 0.0, 0)
        g += grad * grad
        w = _clip(w + lr * grad / (math.sqrt(g) + 1e-9), -4, 4)
        c.execute("INSERT INTO rej_w(k,w,g,n) VALUES(?,?,?,?) ON CONFLICT(k) DO UPDATE SET w=excluded.w,g=excluded.g,n=excluded.n",
                  (k, w, g, n + 1))
        return w
    def _state(self, c):
        return dict(c.execute("SELECT * FROM rej_state WHERE id=1").fetchone())
    def _prior_row(self, c, person, ctx):
        return c.execute("SELECT * FROM rej_prior WHERE person=? AND ctx=?", (person, ctx)).fetchone()
    def _prior_p(self, c, person, ctx):
        # hierarchical shrinkage: global -> person -> person x ctx
        def rate(rows):
            rej = sum(r["rej_w"] for r in rows); acc = sum(r["acc_w"] for r in rows)
            n = rej + acc
            return (rej + 1.0) / (n + 2.0), n
        all_rows = c.execute("SELECT * FROM rej_prior").fetchall()
        p, n = rate(all_rows)
        p = 0.5 + (p - 0.5) * n / (n + 8.0)   # global level shrunk to neutral
        for filt in (lambda r: r["person"] == person,
                     lambda r: r["person"] == person and r["ctx"] == ctx):
            rows = [r for r in all_rows if filt(r)]
            if rows:
                pr, nr = rate(rows)
                wgt = nr / (nr + 4.0)
                p = (1 - wgt) * p + wgt * pr; n = nr
        return p, n
    def anticipate(self, person="*", ctx="*", stake=0.5, bond=0.5):
        with self.lock, self._db() as c:
            p, n = self._prior_p(c, person, ctx)
            row = self._prior_row(c, person, ctx)
            anx = row["anxious_ema"] if row else 0.0
            return {"prior_p": p, "n": n, "anxious_expectation": p * stake * (1 + anx),
                    "felt": False}
    def _feats(self, prior_p, cue, ambiguity, bond, stake):
        return {"cue_clear": cue * (1 - ambiguity), "cue_amb": cue * ambiguity,
                "amb_prior": ambiguity * (2 * prior_p - 1), "amb": ambiguity,
                "bond_cue": bond * cue, "stake_amb": stake * ambiguity}
    def perceive(self, person="*", ctx="*", cue=0.0, ambiguity=0.5, bond=0.5, stake=0.5, ts=None):
        with self.lock, self._db() as c:
            prior_p, n = self._prior_p(c, person, ctx)
            x = self._feats(prior_p, cue, ambiguity, bond, stake)
            logit = _logit(prior_p) + sum(self._w(c, "perc_" + k) * v for k, v in x.items())
            perceived = _sig(logit)
            theta = self._state(c)["theta"]
            alarm = 1 if perceived >= theta else 0
            cur = c.execute("""INSERT INTO rej_ep(person,ctx,cue,ambiguity,bond,stake,prior_p,
              perceived_p,alarm,ts) VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (person, ctx, cue, ambiguity, bond, stake, prior_p, perceived, alarm,
               time.time() if ts is None else ts))
            return {"ep_id": cur.lastrowid, "prior_p": prior_p, "perceived_p": perceived,
                    "alarm": bool(alarm), "theta": theta, "felt": False}
    def observe_outcome(self, ep_id, outcome, distress=0.0, need_deltas=None,
                        need_recovery=None, anxious=0.0, angry=0.0, self_blame=0.0,
                        other_blame=0.0, reincl_possible=0.5, cost_miss=1.0, cost_fa=1.0):
        with self.lock, self._db() as c:
            ep = c.execute("SELECT * FROM rej_ep WHERE id=?", (ep_id,)).fetchone()
            if not ep: return None
            c.execute("""UPDATE rej_ep SET outcome=?,distress=?,anxious=?,angry=?,
              self_blame=?,other_blame=?,reincl_possible=? WHERE id=?""",
              (outcome, distress, anxious, angry, self_blame, other_blame, reincl_possible, ep_id))
            # prior counts + affect EMAs
            c.execute("INSERT OR IGNORE INTO rej_prior(person,ctx) VALUES(?,?)", (ep["person"], ep["ctx"]))
            row = self._prior_row(c, ep["person"], ep["ctx"])
            c.execute("""UPDATE rej_prior SET rej_w=rej_w+?, acc_w=acc_w+?, n=n+1,
              anxious_ema=?, angry_ema=? WHERE person=? AND ctx=?""",
              (1.0 if outcome else 0.0, 0.0 if outcome else 1.0,
               row["anxious_ema"] + 0.2 * (anxious - row["anxious_ema"]),
               row["angry_ema"] + 0.2 * (angry - row["angry_ema"]),
               ep["person"], ep["ctx"]))
            # perception weights from pre-outcome features (no leakage)
            x = self._feats(ep["prior_p"], ep["cue"], ep["ambiguity"], ep["bond"], ep["stake"])
            err = outcome - ep["perceived_p"]
            for k, v in x.items():
                if v: self._learn(c, "perc_" + k, err * v)
            # criterion adaptation to error costs
            st = self._state(c); theta = st["theta"]
            if outcome and not ep["alarm"]:
                theta -= 0.03 * cost_miss
            elif not outcome and ep["alarm"]:
                theta += 0.03 * cost_fa
            theta = _clip(theta, 0.02, 0.98)
            # need channels + chronic load / resource
            need_deltas = need_deltas or {}; need_recovery = need_recovery or {}
            unrecovered = 0.0; threat_total = 0.0; recovered_total = 0.0
            for ch, delta in need_deltas.items():
                rec = need_recovery.get(ch, 0.0)
                c.execute("INSERT INTO rej_need(ep,channel,delta,recovered) VALUES(?,?,?,?)",
                          (ep_id, ch, delta, rec))
                threat_total += max(0.0, delta); recovered_total += rec
                unrecovered += max(0.0, delta - rec)
            unrec_norm = _clip(unrecovered, 0, 1)
            rec_frac = _clip(recovered_total / threat_total, 0, 1) if threat_total > 0 else 0.0
            chronic = st["chronic_load"] + 0.15 * (unrec_norm - st["chronic_load"])
            resource = st["resource"] + 0.2 * rec_frac * (1 - st["resource"]) \
                       - 0.2 * unrec_norm * st["resource"]
            c.execute("UPDATE rej_state SET theta=?,chronic_load=?,resource=? WHERE id=1",
                      (theta, _clip(chronic, 0, 1), _clip(resource, 0, 1)))
            # reflexive / reflective heads learn from distress
            viol = outcome - ep["prior_p"]
            for name, feats in (("reflex", {"alarm": ep["alarm"], "cue": abs(ep["cue"]), "viol": viol}),
                                ("reflect", {"alarm": ep["alarm"], "cue": abs(ep["cue"]), "viol": viol,
                                             "self_blame": self_blame, "other_blame": other_blame,
                                             "reincl": reincl_possible})):
                pred = sum(self._w(c, name + "_" + k) * v for k, v in feats.items())
                for k, v in feats.items():
                    if v: self._learn(c, name + "_" + k, (distress - pred) * v, lr=0.3)
            return {"ep_id": ep_id, "theta": theta, "chronic_load": chronic,
                    "resource": resource, "felt": False}
    def observe_direct(self, person="*", ctx="*", cue=0.0, ambiguity=0.5, bond=0.5,
                       stake=0.5, outcome=0, distress=0.0, expected_p=None,
                       perceived_p=None, **kw):
        r = self.perceive(person, ctx, cue, ambiguity, bond, stake)
        if expected_p is not None or perceived_p is not None:
            with self.lock, self._db() as c:
                if expected_p is not None:
                    c.execute("UPDATE rej_ep SET prior_p=? WHERE id=?", (expected_p, r["ep_id"]))
                if perceived_p is not None:
                    theta = self._state(c)["theta"]
                    c.execute("UPDATE rej_ep SET perceived_p=?,alarm=? WHERE id=?",
                              (perceived_p, 1 if perceived_p >= theta else 0, r["ep_id"]))
        return self.observe_outcome(r["ep_id"], outcome, distress=distress, **kw)
    def detection(self, person=None, ctx=None):
        with self.lock, self._db() as c:
            q = "SELECT * FROM rej_ep WHERE outcome IS NOT NULL"
            args = []
            if person: q += " AND person=?"; args.append(person)
            if ctx: q += " AND ctx=?"; args.append(ctx)
            eps = c.execute(q, args).fetchall()
            hit = sum(1 for e in eps if e["outcome"] and e["alarm"])
            miss = sum(1 for e in eps if e["outcome"] and not e["alarm"])
            fa = sum(1 for e in eps if not e["outcome"] and e["alarm"])
            cr = sum(1 for e in eps if not e["outcome"] and not e["alarm"])
            H = (hit + 0.5) / (hit + miss + 1); F = (fa + 0.5) / (fa + cr + 1)
            return {"hit_rate": H, "fa_rate": F,
                    "d_prime": _ND.inv_cdf(H) - _ND.inv_cdf(F),
                    "criterion_c": -0.5 * (_ND.inv_cdf(H) + _ND.inv_cdf(F)),
                    "theta": self._state(c)["theta"], "n": len(eps)}
    def predict_distress(self, prior_p, outcome):
        with self.lock, self._db() as c:
            eps = [dict(r) for r in c.execute(
                "SELECT prior_p,outcome,distress FROM rej_ep WHERE outcome IS NOT NULL AND distress IS NOT NULL")]
            if len(eps) < 4: return 0.0
            # ridge on [outcome, viol, |viol|]
            X = [[e["outcome"], e["outcome"] - e["prior_p"], abs(e["outcome"] - e["prior_p"])] for e in eps]
            y = [e["distress"] for e in eps]
            A = [[sum(X[i][a] * X[i][b] for i in range(len(X))) + (1.0 if a == b else 0)
                  for b in range(3)] for a in range(3)]
            v = [sum(X[i][a] * y[i] for i in range(len(X))) for a in range(3)]
            # gaussian elimination 3x3
            M = [row[:] + [v[i]] for i, row in enumerate(A)]
            for col in range(3):
                piv = max(range(col, 3), key=lambda r: abs(M[r][col]))
                M[col], M[piv] = M[piv], M[col]
                for r in range(3):
                    if r != col and M[col][col]:
                        f = M[r][col] / M[col][col]
                        for k in range(4): M[r][k] -= f * M[col][k]
            coef = [M[i][3] / M[i][i] if M[i][i] else 0.0 for i in range(3)]
            viol = outcome - prior_p
            return coef[0] * outcome + coef[1] * viol + coef[2] * abs(viol)
    def reflexive(self, ep_id):
        with self.lock, self._db() as c:
            ep = c.execute("SELECT * FROM rej_ep WHERE id=?", (ep_id,)).fetchone()
            if not ep: return None
            viol = (ep["outcome"] or 0) - ep["prior_p"]
            feats = {"alarm": ep["alarm"], "cue": abs(ep["cue"]), "viol": viol}
            return {"alarm_index": sum(self._w(c, "reflex_" + k) * v for k, v in feats.items()),
                    "felt": False, "note": "appraisal features structurally masked (stage 1)"}
    def reflective(self, ep_id, attribution_certainty=0.5, reincl_possible=0.5, elapsed=0.0):
        with self.lock, self._db() as c:
            ep = c.execute("SELECT * FROM rej_ep WHERE id=?", (ep_id,)).fetchone()
            if not ep: return None
            viol = (ep["outcome"] or 0) - ep["prior_p"]
            feats = {"alarm": ep["alarm"], "cue": abs(ep["cue"]), "viol": viol,
                     "self_blame": ep["self_blame"] or 0, "other_blame": ep["other_blame"] or 0,
                     "reincl": reincl_possible}
            base = sum(self._w(c, "reflect_" + k) * v for k, v in feats.items())
            return {"appraised_index": base, "felt": False}
    def record_response(self, arm, feats, need_recovery, reincluded=0.0,
                        next_rejection=0.0, cost=0.0, ep_id=None):
        with self.lock, self._db() as c:
            c.execute("""INSERT INTO rej_resp(ep,arm,feats_json,recovery_json,reincluded,
              next_rejection,cost,ts) VALUES(?,?,?,?,?,?,?,?)""",
              (ep_id, arm, json.dumps(feats), json.dumps(need_recovery),
               reincluded, next_rejection, cost, time.time()))
            return {"recorded": arm}
    def choose_response(self, threat, arms, reincl_possible=0.5, anxious=0.0, angry=0.0):
        with self.lock, self._db() as c:
            resps = [dict(r) for r in c.execute("SELECT * FROM rej_resp")]
            eps = c.execute("SELECT AVG(distress) d FROM rej_ep WHERE outcome=1").fetchone()
            mean_distress = eps["d"] or 0.0
            # fortification slopes per (feature, channel): regression through origin, shrunk
            fort = {}
            for r in resps:
                feats = json.loads(r["feats_json"]); rec = json.loads(r["recovery_json"])
                for f, fv in feats.items():
                    for ch, rv in rec.items():
                        num, den, n = fort.get((f, ch), (0.0, 0.0, 0))
                        fort[(f, ch)] = (num + fv * rv, den + fv * fv, n + 1)
            ranked = []
            for arm, feats in arms.items():
                gain = 0.0
                for ch, th in threat.items():
                    pred = 0.0
                    for f, fv in feats.items():
                        num, den, n = fort.get((f, ch), (0.0, 0.0, 0))
                        if den > 0:
                            pred += fv * (num / den) * n / (n + 2)
                    gain += th * pred
                arm_resps = [r for r in resps if r["arm"] == arm]
                next_rej = (sum(r["next_rejection"] for r in arm_resps) / len(arm_resps)
                            if arm_resps else 0.0)
                cost = (sum(r["cost"] for r in arm_resps) / len(arm_resps)
                        if arm_resps else 0.0)
                score = gain - next_rej * mean_distress - cost
                ranked.append({"arm": arm, "score": score, "fortification_gain": gain,
                               "self_fulfilling_penalty": next_rej * mean_distress})
            ranked.sort(key=lambda x: -x["score"])
            return ranked
    def stats(self):
        with self.lock, self._db() as c:
            st = self._state(c)
            det = self.detection()
            resignation = st["chronic_load"] * (1 - st["resource"])
            return {"episodes": c.execute("SELECT COUNT(*) n FROM rej_ep").fetchone()["n"],
                    "theta": st["theta"], "d_prime": det["d_prime"],
                    "criterion_c": det["criterion_c"],
                    "chronic_load": st["chronic_load"], "resource": st["resource"],
                    "resignation_index": resignation,
                    "approach_bid": st["resource"] * (1 - st["chronic_load"]),
                    "withdraw_bid": resignation, "felt": False}
