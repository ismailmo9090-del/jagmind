"""Sensation seeking / risk propensity: stimulation as reward, risk as price.

Neighbours own perception (risk_perception), boredom state (boredom),
wanting (desire), ambiguity pricing (uncertainty); missing was a
stimulation-value term that can offset perceived risk, and the DOSPERT
decomposition of choice into expected benefit vs perceived risk vs
residual propensity vs stimulation gain, per domain with global
shrinkage (untrained domains inherit only the global vector). Preferred
stimulation is a learned utility curve over intensity fitted from
realised intensity x valence outcomes -- optimal-arousal physiology is
explicitly not asserted, no age/sex/genetic prior is encoded, facets
emerge as learned weights over numeric affordances (intensity gain,
novelty/complexity, social release, repetition aversion), never preset
labels. All weights zero-start: cold options score exactly 0, p=0.5,
profile None until lived choices exist. Bid-only: ranks caller options,
hard veto when analytic harm exceeds owner limits regardless of learned
propensity, stimulation satisfiable by safe high-novelty substitutes,
never wired to seek real danger. felt_thrill=False always.
"""
import json
import math
import sqlite3
import threading
import time

FEATS = ("intercept", "benefit", "neg_perceived_risk", "gain", "novelty",
         "complexity", "social_release", "neg_repetition", "peer_present",
         "peer_stance", "peer_stance_x_gain", "affect_x_social",
         "neg_cost", "boredom_x_gain", "dev_linear", "dev_quad")


class SensationSeekingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sseek_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              domain_id INTEGER, lived_mass REAL, state TEXT,
              chosen_id INTEGER);
            CREATE TABLE IF NOT EXISTS sseek_opt(
              ep INTEGER, option_id INTEGER, features TEXT);
            CREATE TABLE IF NOT EXISTS sseek_w(
              scope INTEGER, domain_id INTEGER, idx INTEGER,
              w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(scope, domain_id, idx));
            CREATE TABLE IF NOT EXISTS sseek_params(
              name TEXT PRIMARY KEY, value REAL DEFAULT 0,
              n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sseek_outcome(
              ep INTEGER, option_id INTEGER, realised_intensity REAL,
              realised_valence REAL, harm REAL, benefit REAL, ts REAL);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _param(self, c, name):
        r = c.execute("SELECT value,n FROM sseek_params WHERE name=?",
                      (name,)).fetchone()
        return (r["value"], r["n"]) if r else (0.0, 0)

    def _mu_precision(self, c):
        theta, n = self._param(c, "theta_mu")
        logp, _ = self._param(c, "log_precision")
        return 1.0 / (1.0 + math.exp(-theta)), math.exp(max(-2.0, min(2.0, logp))), n

    def _weights(self, c, domain_id):
        w = [0.0] * len(FEATS)
        for scope, dom in ((0, 0), (1, domain_id)):
            for r in c.execute("SELECT idx,w FROM sseek_w WHERE scope=? "
                               "AND domain_id=?", (scope, dom)):
                w[r["idx"]] += r["w"]
        return w

    def _x(self, c, opt, state):
        mu, prec, _ = self._mu_precision(c)
        cur = float(state.get("current_stimulation", 0.3))
        intensity = float(opt.get("intensity", 0.0))
        after = cur + intensity * (1.0 - cur)
        gain = (-(after - mu) ** 2 + (cur - mu) ** 2) * prec
        lived = float(state.get("lived_mass", 0.0))
        L = math.log1p(max(0.0, lived))
        peer_stance = float(state.get("peer_stance", 0.0))
        x = [1.0, float(opt.get("expected_benefit", 0.0)),
             -float(opt.get("perceived_risk", 0.0)), gain,
             float(opt.get("novelty", 0.0)),
             float(opt.get("complexity", 0.0)),
             float(opt.get("social_release", 0.0)),
             -float(opt.get("repetition", 0.0)),
             float(state.get("peer_present", 0.0)), peer_stance,
             peer_stance * gain,
             float(state.get("affect_intensity", 0.0))
             * float(opt.get("social_release", 0.0)),
             -float(opt.get("cost", 0.0)),
             float(state.get("boredom", 0.0)) * gain, L, L * L]
        return x, gain

    def score_options(self, domain_id, options, state=None,
                      owner_harm_limit=1.0, owner_irreversible_limit=0.5):
        state = state or {}
        with self._lock, self._db() as c:
            w = self._weights(c, domain_id)
            out = []
            for opt in options:
                x, gain = self._x(c, opt, state)
                comp = {FEATS[i]: w[i] * x[i] for i in range(len(FEATS))}
                raw = sum(comp.values())
                harm = float(opt.get("analytic_harm", 0.0))
                allowed = not (harm > owner_harm_limit or
                               (opt.get("irreversible") and
                                harm > owner_irreversible_limit))
                out.append({
                    "option_id": opt.get("option_id"),
                    "raw_bid": raw,
                    "effective_bid": raw if allowed else 0.0,
                    "allowed": allowed,
                    "p_choose": 1.0 / (1.0 + math.exp(-raw)),
                    "gain": gain,
                    "benefit_component": comp["benefit"],
                    "perception_component": comp["neg_perceived_risk"],
                    "stimulation_component": comp["gain"]
                    + comp["boredom_x_gain"] + comp["peer_stance_x_gain"],
                    "novelty_component": comp["novelty"] + comp["complexity"],
                    "social_component": comp["social_release"]
                    + comp["affect_x_social"],
                    "repetition_component": comp["neg_repetition"],
                    "peer_component": comp["peer_present"]
                    + comp["peer_stance"],
                    "propensity_residual": comp["intercept"]
                    + comp["dev_linear"] + comp["dev_quad"],
                })
            return out

    def log_choice(self, domain_id, options, chosen_id, state=None, ts=None):
        state = state or {}
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute("INSERT INTO sseek_ep(ts,domain_id,lived_mass,"
                            "state,chosen_id) VALUES(?,?,?,?,?)",
                            (ts, domain_id,
                             float(state.get("lived_mass", 0.0)),
                             json.dumps(state), chosen_id))
            ep = cur.lastrowid
            w = self._weights(c, domain_id)
            for opt in options:
                c.execute("INSERT INTO sseek_opt VALUES(?,?,?)",
                          (ep, opt.get("option_id"), json.dumps(opt)))
                x, _ = self._x(c, opt, state)
                raw = sum(w[i] * x[i] for i in range(len(FEATS)))
                p = 1.0 / (1.0 + math.exp(-raw))
                y = 1.0 if opt.get("option_id") == chosen_id else 0.0
                denom = 1.0 + sum(v * v for v in x)
                for scope, dom in ((0, 0), (1, domain_id)):
                    for i, v in enumerate(x):
                        if v == 0.0:
                            continue
                        r = c.execute("SELECT w,n FROM sseek_w WHERE "
                                      "scope=? AND domain_id=? AND idx=?",
                                      (scope, dom, i)).fetchone()
                        cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
                        lr = 0.5 / math.sqrt(1.0 + cn)
                        nw = max(-8.0, min(8.0, cw + lr * (y - p) * v
                                           / denom * 4.0))
                        c.execute("INSERT INTO sseek_w VALUES(?,?,?,?,1) "
                                  "ON CONFLICT(scope,domain_id,idx) DO "
                                  "UPDATE SET w=excluded.w, n=n+1",
                                  (scope, dom, i, nw))
            return ep

    def record_outcome(self, episode_id, option_id, realised_intensity,
                       realised_valence, harm=0.0, benefit=0.0, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            c.execute("INSERT INTO sseek_outcome VALUES(?,?,?,?,?,?,?)",
                      (episode_id, option_id, realised_intensity,
                       realised_valence, harm, benefit, ts))
            theta, n = self._param(c, "theta_mu")
            mu = 1.0 / (1.0 + math.exp(-theta))
            lr = 0.08 / math.sqrt(1.0 + n)
            # good outcomes pull preference toward that intensity,
            # bad outcomes push it away; nothing preset.
            theta = max(-4.0, min(4.0, theta + lr * realised_valence
                                  * (realised_intensity - mu) * 2.0))
            c.execute("INSERT INTO sseek_params VALUES('theta_mu',?,1) "
                      "ON CONFLICT(name) DO UPDATE SET "
                      "value=excluded.value, n=n+1", (theta,))
            if harm > 0:
                # lived harm teaches caution on perceived-risk weight
                idx = FEATS.index("neg_perceived_risk")
                for scope, dom in ((0, 0),):
                    r = c.execute("SELECT w,n FROM sseek_w WHERE scope=? "
                                  "AND domain_id=? AND idx=?",
                                  (scope, dom, idx)).fetchone()
                    cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
                    nw = max(-8.0, min(8.0, cw + 0.1 * harm
                                       / math.sqrt(1.0 + cn)))
                    c.execute("INSERT INTO sseek_w VALUES(?,?,?,?,1) "
                              "ON CONFLICT(scope,domain_id,idx) DO UPDATE "
                              "SET w=excluded.w, n=n+1",
                              (scope, dom, idx, nw))
            mu2 = 1.0 / (1.0 + math.exp(-theta))
            return {"preferred_intensity": mu2, "outcomes": n + 1}

    def profile(self, domain_id=None):
        with self._lock, self._db() as c:
            n = c.execute("SELECT COUNT(*) n FROM sseek_ep").fetchone()["n"]
            if n < 10:
                return None
            w = self._weights(c, domain_id or 0)
            mu, prec, on = self._mu_precision(c)
            return {"choices": n,
                    "intensity_gain_weight": w[FEATS.index("gain")],
                    "novelty_weight": w[FEATS.index("novelty")]
                    + w[FEATS.index("complexity")],
                    "social_release_weight": w[FEATS.index("social_release")],
                    "repetition_aversion_weight":
                        w[FEATS.index("neg_repetition")],
                    "preferred_intensity": mu if on else None,
                    "labels": None}

    def stats(self):
        with self._lock, self._db() as c:
            e = c.execute("SELECT COUNT(*) n FROM sseek_ep").fetchone()["n"]
            o = c.execute("SELECT COUNT(*) n FROM sseek_outcome").fetchone()["n"]
            mu, prec, on = self._mu_precision(c)
            return {"choices": e, "outcomes": o,
                    "preferred_intensity": round(mu, 4) if on else None,
                    "felt_thrill": False,
                    "physiological_arousal_claimed": False}
