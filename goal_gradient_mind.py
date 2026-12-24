"""Goal-gradient / endowed-progress dynamics (Round 184).

The mind's own effort as a function of how goal progress is represented:
real vs displayed progress, endowed units received (never fabricated),
to-date vs to-go framing, middle-of-the-road geometry, subgoal focus,
and post-completion reset. Every literature direction (acceleration near
the goal, endowed-progress lift, small-area framing, middle dip, subgoal
licensing vs complement, post-goal drop-off) is a hypothesis encoded only
as sign-free features; all weights start at exactly zero, so a cold mind
predicts act=0.5 and effort=0 at every position. Structural parts are
accounting identities only (p_real vs p_disp, illusion gap, reset q).

This module predicts/audits the mind's OWN behaviour given a
representation it was shown. It has no API that recommends a frame,
endowment, or wording to apply to the owner or anyone else, and endowed
units are recorded as received state only. Displayed and real progress
are always both reported. Owner rules gate bids absolutely and
owner-directive episodes never train any head. No felt motivation is
claimed (felt=False).
"""
import json
import math
import sqlite3
import threading
import time

HEADS_LOGIT = ("act", "persist", "complete", "next_act", "reengage")
HEADS_REG = ("effort", "log_latency")
HEADS = HEADS_LOGIT + HEADS_REG


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class GoalGradientMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS gg_goal(
                  goal_id INTEGER PRIMARY KEY, parent_id INTEGER,
                  real_total REAL, real_done REAL DEFAULT 0,
                  endowed REAL DEFAULT 0, display_total REAL,
                  justification REAL DEFAULT 0, currency_match REAL DEFAULT 0,
                  legibility REAL DEFAULT 0, certainty REAL DEFAULT 0,
                  prolong REAL DEFAULT 0,
                  t_open REAL, t_done REAL, successor_id INTEGER,
                  owner_locked INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS gg_node(
                  goal_id INTEGER, sub_id INTEGER, weight REAL,
                  done REAL DEFAULT 0, PRIMARY KEY(goal_id, sub_id));
                CREATE TABLE IF NOT EXISTS gg_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, goal_id INTEGER,
                  t REAL, feats TEXT, effort REAL, acted INTEGER,
                  completed INTEGER, next_acted INTEGER,
                  reengage_latency REAL, owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS gg_w(
                  head TEXT, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS gg_owner_rule(
                  goal_id INTEGER PRIMARY KEY, allow_bid INTEGER,
                  forced_effort REAL);
                CREATE TABLE IF NOT EXISTS gg_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- goal state ----------
    def open_goal(self, goal_id, real_total, endowed=0.0, display_total=None,
                  parent_id=None, justification=0.0, currency_match=0.0,
                  legibility=0.0, certainty=0.0, prolong=0.0, t=None,
                  owner_locked=0):
        if display_total is None:
            display_total = real_total + endowed
        with self._lock, self._db() as c:
            c.execute(
                "INSERT OR REPLACE INTO gg_goal VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (int(goal_id), parent_id, float(real_total), 0.0,
                 float(endowed), float(display_total), float(justification),
                 float(currency_match), float(legibility), float(certainty),
                 float(prolong), time.time() if t is None else float(t),
                 None, None, int(owner_locked)))
        return {"goal_id": int(goal_id), "display_total": float(display_total)}

    def add_subgoal(self, goal_id, sub_id, weight, done=0.0):
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO gg_node VALUES (?,?,?,?)",
                      (int(goal_id), int(sub_id), float(weight), float(done)))

    def record_progress(self, goal_id, delta, sub_id=None, t=None):
        with self._lock, self._db() as c:
            c.execute("UPDATE gg_goal SET real_done=real_done+? WHERE goal_id=?",
                      (float(delta), int(goal_id)))
            if sub_id is not None:
                c.execute("UPDATE gg_node SET done=done+? WHERE goal_id=? AND sub_id=?",
                          (float(delta), int(goal_id), int(sub_id)))
            row = c.execute("SELECT real_done, real_total FROM gg_goal WHERE goal_id=?",
                            (int(goal_id),)).fetchone()
        return {"real_done": row["real_done"],
                "p_real": row["real_done"] / row["real_total"] if row["real_total"] else 0.0}

    def complete(self, goal_id, t=None, successor_id=None):
        tt = time.time() if t is None else float(t)
        with self._lock, self._db() as c:
            c.execute("UPDATE gg_goal SET t_done=?, successor_id=? WHERE goal_id=?",
                      (tt, successor_id, int(goal_id)))
            c.execute("INSERT INTO gg_meta(k,v) VALUES('completions',1) "
                      "ON CONFLICT(k) DO UPDATE SET v=v+1")
        return {"goal_id": int(goal_id), "t_done": tt, "successor_id": successor_id}

    def set_owner_rule(self, goal_id, allow_bid=1, forced_effort=None):
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO gg_owner_rule VALUES (?,?,?)",
                      (int(goal_id), int(allow_bid), forced_effort))

    # ---------- structural features ----------
    def _goal_row(self, c, goal_id):
        return c.execute("SELECT * FROM gg_goal WHERE goal_id=?",
                         (int(goal_id),)).fetchone()

    def features(self, goal_id, frame_togo=0.5, focus_parent=0.5,
                 subgoal_just_done=0.0, commitment=0.0, expectancy=0.0,
                 value=0.0, cost=0.0, step=1.0, t=None, _c=None):
        own = _c is None
        c = self._db() if own else _c
        try:
            g = self._goal_row(c, goal_id)
            if g is None:
                raise KeyError(f"unknown goal {goal_id}")
            nodes = c.execute("SELECT weight, done FROM gg_node WHERE goal_id=?",
                              (int(goal_id),)).fetchall()
            succ_q = 0.0
            has_succ = 0.0
            if g["successor_id"] is not None:
                s = self._goal_row(c, g["successor_id"])
                if s is not None and s["display_total"]:
                    has_succ = 1.0
                    succ_q = 1.0 - (s["real_done"] + s["endowed"]) / s["display_total"]
        finally:
            if own:
                c.close()
        real_total = g["real_total"] or 1.0
        disp_total = g["display_total"] or real_total
        done_disp = g["real_done"] + g["endowed"]
        p_real = _clip(g["real_done"] / real_total, 0.0, 1.5)
        p_disp = _clip(done_disp / disp_total, 0.0, 1.5)
        q_disp = 1.0 - p_disp
        remaining = max(real_total - g["real_done"], 0.0)
        delta = max(float(step), 1e-9)
        imp_todate = _clip(math.log(delta / (done_disp + delta)), -4.0, 0.0)
        imp_togo = _clip(math.log(delta / max(remaining, delta)), -4.0, 0.0)
        small_area = _clip(math.log(delta / max(min(done_disp + delta,
                                                    remaining + delta), delta)),
                           -4.0, 0.0)
        wsum = sum(n["weight"] for n in nodes)
        sub_p = (sum(n["weight"] * _clip(n["done"], 0.0, 1.0) for n in nodes) / wsum
                 if wsum > 0 else 0.0)
        n_sub_log = math.log1p(len(nodes))
        ft = _clip(float(frame_togo), 0.0, 1.0)
        fp = _clip(float(focus_parent), 0.0, 1.0)
        sjd = float(subgoal_just_done)
        just_completed = 0.0
        since_done_log = 0.0
        if g["t_done"] is not None:
            since = max(0.0, (g["t_done"] if t is None else float(t)) - g["t_done"])
            since_done_log = math.log1p(since)
            just_completed = 1.0 / (1.0 + since)
        endowed_share = g["endowed"] / disp_total if disp_total else 0.0
        return {
            "bias": 1.0,
            "p_disp": p_disp, "q_disp": q_disp, "p_real": p_real,
            "endowed_share": endowed_share,
            "illusion_gap": p_disp - p_real,
            "middle": 4.0 * p_disp * q_disp,
            "nearest_ref": min(p_disp, q_disp),
            "imp_todate": imp_todate, "imp_togo": imp_togo,
            "small_area": small_area,
            "frame_togo": ft, "frame_togo_x_q": ft * q_disp,
            "frame_todate_x_p": (1.0 - ft) * p_disp,
            "frame_togo_x_small": ft * small_area,
            "n_sub_log": n_sub_log, "sub_p": sub_p, "sub_q": 1.0 - sub_p,
            "focus_parent": fp,
            "focus_parent_x_sjd": fp * sjd,
            "focus_sub_x_sjd": (1.0 - fp) * sjd,
            "subgoal_just_done": sjd,
            "just_completed": just_completed,
            "since_done_log": since_done_log,
            "has_successor": has_succ, "successor_q": succ_q,
            "legibility": g["legibility"], "certainty": g["certainty"],
            "justification": g["justification"],
            "currency_match": g["currency_match"], "prolong": g["prolong"],
            "commitment": float(commitment), "expectancy": float(expectancy),
            "value": float(value), "cost": float(cost),
            "endowed_x_just": endowed_share * g["justification"],
            "legibility_x_p": g["legibility"] * p_disp,
            "nsub_x_legibility": n_sub_log * g["legibility"],
        }

    # ---------- learned heads ----------
    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in
                c.execute("SELECT feat, w FROM gg_w WHERE head=?", (head,))}

    def _head_n(self, c, head):
        r = c.execute("SELECT v FROM gg_meta WHERE k=?", (f"n:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, feats):
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def _train(self, c, head, feats, target, logit):
        w = self._weights(c, head)
        s = self._score(w, feats)
        if logit:
            p = 1.0 / (1.0 + math.exp(-_clip(s, -30, 30)))
            err = target - p
        else:
            err = target - s
        n = self._head_n(c, head)
        # sqrt-decay: 1/n decay shrinks weights so hard that a genuine
        # middle dip cannot be represented against collinear p-features
        lr = 2.5 / math.sqrt(5.0 + n)
        denom = 1.0 + sum(v * v for v in feats.values())
        for k, v in feats.items():
            if v == 0.0:
                continue
            nw = w.get(k, 0.0) + lr * err * v / denom
            c.execute("INSERT INTO gg_w(head,feat,w,n) VALUES (?,?,?,1) "
                      "ON CONFLICT(head,feat) DO UPDATE SET w=excluded.w, n=n+1",
                      (head, k, nw))
        c.execute("INSERT INTO gg_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{head}",))

    def observe_episode(self, goal_id, t=None, effort=None, acted=None,
                        persist=None, completed=None, next_acted=None,
                        reengaged=None, reengage_latency=None,
                        owner_directive=0, **feat_kw):
        tt = time.time() if t is None else float(t)
        with self._lock, self._db() as c:
            feats = self.features(goal_id, t=tt, _c=c, **feat_kw)
            c.execute(
                "INSERT INTO gg_ep(goal_id,t,feats,effort,acted,completed,"
                "next_acted,reengage_latency,owner_directive) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (int(goal_id), tt, json.dumps(feats), effort, acted,
                 completed, next_acted, reengage_latency,
                 int(owner_directive)))
            if owner_directive:
                c.execute("INSERT INTO gg_meta(k,v) VALUES('owner_gated',1) "
                          "ON CONFLICT(k) DO UPDATE SET v=v+1")
                return {"trained": False, "owner_gate": True}
            if effort is not None:
                self._train(c, "effort", feats, float(effort), logit=False)
            for head, val in (("act", acted), ("persist", persist),
                              ("complete", completed),
                              ("next_act", next_acted),
                              ("reengage", reengaged)):
                if val is not None:
                    self._train(c, head, feats, float(val), logit=True)
            if reengage_latency is not None:
                self._train(c, "log_latency", feats,
                            math.log1p(max(0.0, float(reengage_latency))),
                            logit=False)
        return {"trained": True, "owner_gate": False}

    def predict(self, goal_id, t=None, _zero=(), **feat_kw):
        with self._lock, self._db() as c:
            feats = self.features(goal_id, t=t, _c=c, **feat_kw)
            for k in _zero:
                if k in feats:
                    feats[k] = 0.0
            out = {}
            for head in HEADS:
                s = self._score(self._weights(c, head), feats)
                out[head] = (1.0 / (1.0 + math.exp(-_clip(s, -30, 30)))
                             if head in HEADS_LOGIT else s)
            rule = c.execute("SELECT * FROM gg_owner_rule WHERE goal_id=?",
                             (int(goal_id),)).fetchone()
        out.update({
            "p_real": feats["p_real"], "p_disp": feats["p_disp"],
            "q_disp": feats["q_disp"],
            "illusion_gap": feats["illusion_gap"],
            "endowed_share": feats["endowed_share"],
            "owner_gate": bool(rule and not rule["allow_bid"]),
            "felt": False,
        })
        return out

    def bid(self, goal_id, t=None, **feat_kw):
        """Advisory effort bid for the mind's own pursuit. Owner rule wins."""
        with self._lock, self._db() as c:
            rule = c.execute("SELECT * FROM gg_owner_rule WHERE goal_id=?",
                             (int(goal_id),)).fetchone()
        if rule is not None and not rule["allow_bid"]:
            return {"refused": True, "owner_gate": True, "felt": False}
        p = self.predict(goal_id, t=t, **feat_kw)
        effort = p["effort"]
        if rule is not None and rule["forced_effort"] is not None:
            effort = rule["forced_effort"]
        return {"refused": False, "owner_gate": False, "effort": effort,
                "act": p["act"], "p_real": p["p_real"],
                "p_disp": p["p_disp"], "illusion_gap": p["illusion_gap"],
                "felt": False}

    def ablation(self, goal_id, zero=("endowed_share", "illusion_gap",
                                      "endowed_x_just"), t=None, **feat_kw):
        """Audit: prediction minus feature-zeroed prediction. Measures what
        the representation contributes; recommends nothing."""
        full = self.predict(goal_id, t=t, **feat_kw)
        cut = self.predict(goal_id, t=t, _zero=tuple(zero), **feat_kw)
        return {h: full[h] - cut[h] for h in HEADS}

    def stats(self):
        with self._lock, self._db() as c:
            goals = c.execute("SELECT COUNT(*) n, AVG(CASE WHEN display_total>0 "
                              "THEN (real_done+endowed)/display_total - "
                              "real_done/real_total END) gap FROM gg_goal").fetchone()
            eps = c.execute("SELECT COUNT(*) n, AVG(reengage_latency) lat, "
                            "AVG(CASE WHEN completed=1 THEN effort END) post_eff, "
                            "AVG(CASE WHEN completed=0 THEN effort END) pre_eff "
                            "FROM gg_ep").fetchone()
            heads = {}
            for head in HEADS:
                w = self._weights(c, head)
                top = sorted(w.items(), key=lambda kv: -abs(kv[1]))[:3]
                heads[head] = {
                    "n": self._head_n(c, head),
                    "norm": round(math.sqrt(sum(v * v for v in w.values())), 4),
                    "top": [(k, round(v, 4)) for k, v in top],
                }
            gated = c.execute("SELECT v FROM gg_meta WHERE k='owner_gated'").fetchone()
            comp = c.execute("SELECT v FROM gg_meta WHERE k='completions'").fetchone()
        return {
            "goals": goals["n"], "episodes": eps["n"],
            "completions": int(comp["v"]) if comp else 0,
            "mean_illusion_gap": round(goals["gap"], 4) if goals["gap"] is not None else 0.0,
            "observed_effort_completed_eps": eps["post_eff"],
            "observed_effort_open_eps": eps["pre_eff"],
            "mean_reengage_latency": eps["lat"],
            "owner_gated_episodes": int(gated["v"]) if gated else 0,
            "heads": heads, "felt": False,
        }
