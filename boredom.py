"""Boredom, mind-wandering regulation, stimulation homeostasis (round 57).

Boredom is wanting to engage but failing (Eastwood): desire x
[attentional mismatch + meaning mismatch + set-point deviation +
opportunity cost + information stagnation] (MAC model, Westgate
& Wilson; opportunity-cost account, Agrawal et al.). Low desire
is apathy, not boredom. Per-context engagement set-point learned
from payoffs, allostatic expectation recalibration. Signed
stimulation error: under seeks challenge, over reduces
stimulation -- both can bore, different remedy. Novelty priced
by learned alternative value, never chased raw. Deliberate vs
spontaneous wandering regulated separately, priced by stakes,
spare capacity, open problems, meta-awareness and learned
payoff; creativity credit only after return-and-verify. Trait
proneness is a slow learned aggregate, never a preset.
Functional analogue only.
"""
import sqlite3, threading


def _c(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, float(x)))


class BoredomMind:
    ACTIONS = ("stay", "increase_challenge", "reduce_stimulation",
               "explore_switch", "deliberate_wander", "refocus")

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS bh_contexts(
              ctx TEXT PRIMARY KEY, n INT, out_n INT, mu_eng REAL,
              mu_stim REAL, band REAL, expect REAL, achievable REAL,
              base_info REAL);
            CREATE TABLE IF NOT EXISTS bh_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ctx TEXT, boredom REAL,
              engagement REAL, stimulation REAL, f_attn REAL, f_mean REAL,
              f_dev REAL, f_opp REAL, f_stag REAL);
            CREATE TABLE IF NOT EXISTS bh_q(
              ctx TEXT, action TEXT, q REAL, n INT,
              PRIMARY KEY(ctx,action));
            CREATE TABLE IF NOT EXISTS bh_meta(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS bh_weights(
              i INT PRIMARY KEY, w REAL);
            """)
            for i in range(5):
                db.execute("INSERT OR IGNORE INTO bh_weights VALUES(?,1.0)",
                           (i,))
            for k in ("trait", "total", "unrecovered", "recovered"):
                db.execute("INSERT OR IGNORE INTO bh_meta VALUES(?,0.0)",
                           (k,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _meta(self, db, k):
        return db.execute("SELECT v FROM bh_meta WHERE k=?", (k,)).fetchone()[0]

    def _ctx(self, db, ctx):
        r = db.execute("SELECT * FROM bh_contexts WHERE ctx=?",
                       (ctx,)).fetchone()
        if r is None:
            db.execute("INSERT INTO bh_contexts VALUES(?,0,0,.5,.5,.25,.5,0,0)",
                       (ctx,))
            r = db.execute("SELECT * FROM bh_contexts WHERE ctx=?",
                           (ctx,)).fetchone()
        return r

    def _q(self, db, ctx, action):
        r = db.execute("SELECT q FROM bh_q WHERE ctx=? AND action=?",
                       (ctx, action)).fetchone()
        return r[0] if r else 0.0

    def observe(self, ctx, *, desire, engagement, demand, capacity,
                meaning, stimulation, info_gain=0.0, current_value=0.0,
                alt_uncertainty=0.0, alt_gain=0.0, stakes=0.0, spare=0.0,
                open_problem=0.0, meta_awareness=0.0):
        with self.lock, self._db() as db:
            c = self._ctx(db, ctx)
            attn = _c(abs(demand - capacity))
            mean_m = _c(1.0 - meaning)
            dev = _c(abs(engagement - c["mu_eng"]))
            opp = _c(alt_uncertainty * alt_gain - current_value)
            stag = _c(c["base_info"] - info_gain)
            feats = [attn, mean_m, dev, opp, stag]
            w = [r[0] for r in db.execute(
                "SELECT w FROM bh_weights ORDER BY i")]
            raw = sum(wi * f for wi, f in zip(w, feats)) / sum(w)
            boredom = _c(desire) * raw
            under = max(0.0, c["mu_stim"] - stimulation)
            over = max(0.0, stimulation - c["mu_stim"])
            total = self._meta(db, "total") + 1
            db.execute("UPDATE bh_meta SET v=? WHERE k='total'", (total,))
            trait = (self._meta(db, "trait")
                     + (boredom - self._meta(db, "trait")) / (total + 9.0))
            db.execute("UPDATE bh_meta SET v=? WHERE k='trait'", (trait,))
            eta = 1.0 / (c["n"] + 2.0)
            db.execute("UPDATE bh_contexts SET n=n+1, "
                       "base_info=base_info+?*(?-base_info) WHERE ctx=?",
                       (eta, info_gain, ctx))
            cur = db.execute(
                "INSERT INTO bh_episodes(ctx,boredom,engagement,stimulation,"
                "f_attn,f_mean,f_dev,f_opp,f_stag) VALUES(?,?,?,?,?,?,?,?,?)",
                (ctx, boredom, engagement, stimulation, *feats))
            eid = cur.lastrowid
            q = {a: self._q(db, ctx, a) for a in
                 self.ACTIONS + ("spontaneous_wander",)}
            wander_allow = (q["deliberate_wander"] - q["spontaneous_wander"]
                            + spare * (1 - stakes) * open_problem
                            + meta_awareness * spare
                            - stakes * (1 - spare))
            scores = {
                "stay": q["stay"] + engagement * meaning - boredom,
                "increase_challenge": q["increase_challenge"] + under - over,
                "reduce_stimulation": q["reduce_stimulation"] + over - under,
                "explore_switch": q["explore_switch"] + boredom * opp + under,
                "deliberate_wander": q["deliberate_wander"]
                    + spare * (1 - stakes) * open_problem
                    + meta_awareness * spare - stakes * (1 - spare),
                "refocus": q["refocus"] + stakes
                           - q["spontaneous_wander"] * stakes}
            return {"episode_id": eid, "boredom": boredom,
                    "attn_mismatch": attn, "meaning_mismatch": mean_m,
                    "setpoint_deviation": dev, "opportunity_cost": opp,
                    "stagnation": stag, "under_stimulation": under,
                    "over_stimulation": over, "trait_proneness": trait,
                    "wander_allow_score": wander_allow,
                    "action_scores": scores,
                    "recommended_action": max(scores, key=scores.get)}

    def record_outcome(self, episode_id, action, outcome,
                       engagement_after=None, stimulation_after=None):
        with self.lock, self._db() as db:
            e = db.execute("SELECT * FROM bh_episodes WHERE id=?",
                           (episode_id,)).fetchone()
            if e is None:
                return
            ctx, out = e["ctx"], max(-1.0, min(1.0, float(outcome)))
            r = db.execute("SELECT q,n FROM bh_q WHERE ctx=? AND action=?",
                           (ctx, action)).fetchone()
            qv, n = (r["q"], r["n"]) if r else (0.0, 0)
            db.execute("INSERT OR REPLACE INTO bh_q VALUES(?,?,?,?)",
                       (ctx, action, qv + (out - qv) / (n + 1.0), n + 1))
            c = self._ctx(db, ctx)
            eta = 1.0 / (c["out_n"] + 2.0)
            eng = (e["engagement"] if engagement_after is None
                   else engagement_after)
            stim = (e["stimulation"] if stimulation_after is None
                    else stimulation_after)
            if out > 0:
                db.execute(
                    "UPDATE bh_contexts SET out_n=out_n+1,"
                    " mu_eng=mu_eng+?*(?-mu_eng),"
                    " mu_stim=mu_stim+?*(?-mu_stim),"
                    " band=band+?*(?-band), expect=expect+?*(?-expect),"
                    " achievable=max(achievable,?) WHERE ctx=?",
                    (eta * out, eng, eta * out, stim, eta * out,
                     abs(eng - c["mu_eng"]), eta * out, eng, eng, ctx))
                db.execute("UPDATE bh_meta SET v=v+1 WHERE k='recovered'")
            else:
                db.execute("UPDATE bh_contexts SET out_n=out_n+1,"
                           " expect=expect+?*(achievable-expect) "
                           "WHERE ctx=?", (eta, ctx))
                if e["boredom"] > self._meta(db, "trait"):
                    db.execute("UPDATE bh_meta SET v=v+1 "
                               "WHERE k='unrecovered'")
            if action in ("explore_switch", "deliberate_wander",
                          "increase_challenge"):
                err = out - e["boredom"]
                feats = [e["f_attn"], e["f_mean"], e["f_dev"],
                         e["f_opp"], e["f_stag"]]
                for i, f in enumerate(feats):
                    db.execute("UPDATE bh_weights SET "
                               "w=max(0.01,w+?*?*?) WHERE i=?",
                               (eta, err, f, i))

    def stats(self):
        with self._db() as db:
            ctxs = [dict(r) for r in db.execute("SELECT * FROM bh_contexts")]
            ep = db.execute("SELECT COUNT(*) n, AVG(boredom) b "
                            "FROM bh_episodes").fetchone()
            un = self._meta(db, "unrecovered")
            rec = self._meta(db, "recovered")
            return {"episodes": ep["n"],
                    "mean_boredom": round(ep["b"] or 0.0, 3),
                    "trait_proneness": round(self._meta(db, "trait"), 3),
                    "recovery_rate": (round(rec / (rec + un), 3)
                                      if rec + un else None),
                    "weights": [round(r[0], 3) for r in db.execute(
                        "SELECT w FROM bh_weights ORDER BY i")],
                    "contexts": {c["ctx"]: round(c["mu_eng"], 3)
                                 for c in ctxs}}
