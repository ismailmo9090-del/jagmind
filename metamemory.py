"""Metamemory monitoring & control (Nelson & Narens).

Judgment kinds never pooled -- EOL, JOL, FOK (predicts recognition,
never recall), retrospective confidence, TOT -- separate weight sets
per kind, learned from resolved outcomes; cues are numeric only
(cue familiarity, partial amount, interloper, fluency, attempt
success/latency, delay, cue-only, target-present, past success, reps,
search) with interactions (delay x cue-only, fluency x target-present,
partial x search, familiarity x search staging) and a prev-judgment
anchor feature (underconfidence-with-practice mechanism). Whether
fluency/delay/partial information are diagnostic here is learned,
including negative weights; delayed-JOL effect never hard-coded.
Calibration (bias, governs termination) and resolution (exact pairwise
AUC/gamma, governs selection) reported separately, bias by cycle.
Control: gain-rate model g(p) quadratic zero-start -- region of
proximal learning inverted-U, discrepancy-reduction monotonic, or flat
emerges only from lived gains; felt rate earns its weight against
actual gain. allocate() greedy by value x gain / cost (agenda term),
stopping at caller opportunity cost; no gain evidence -> empty +
unknown, never default hardest-first. Outputs are model predictions,
not felt knowing; reactivity and selection-bias caveats in stats.
"""
import json
import math
import sqlite3
import threading

KINDS = {"EOL": 0, "JOL": 1, "FOK": 2, "RCJ": 3, "TOT": 4}
CUES = ("cue_fam", "partial_amt", "interloper", "fluency",
        "attempt_success", "attempt_latency", "delay_log", "cue_only",
        "target_present", "past_success", "log_reps", "search_log")


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


class MetamemoryMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS mm_w(
              kind INTEGER, feat TEXT, w REAL DEFAULT 0,
              n INTEGER DEFAULT 0, PRIMARY KEY(kind, feat));
            CREATE TABLE IF NOT EXISTS mm_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT,
              kind INTEGER, ctx TEXT, cycle INTEGER, feats TEXT,
              j REAL, y REAL, resolved INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS mm_item(
              item TEXT PRIMARY KEY, prev_j REAL, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS mm_gain_w(
              k TEXT PRIMARY KEY, w REAL DEFAULT 0, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS mm_gain_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT,
              p_before REAL, gain_rate REAL);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _kind(self, kind):
        return KINDS[kind] if isinstance(kind, str) else int(kind)

    def _feats(self, c, item, cues, cycle):
        f = {k: float(cues.get(k, 0.0)) for k in CUES}
        f["delay_x_cueonly"] = f["delay_log"] * f["cue_only"]
        f["fluency_x_target"] = f["fluency"] * f["target_present"]
        f["partial_x_search"] = f["partial_amt"] * f["search_log"]
        f["fam_x_search"] = f["cue_fam"] * f["search_log"]
        f["log_cycle"] = math.log1p(cycle)
        r = c.execute("SELECT prev_j FROM mm_item WHERE item=?",
                      (str(item),)).fetchone()
        f["prev_j_anchor"] = (r["prev_j"] - 0.5) if r and \
            r["prev_j"] is not None else 0.0
        return f

    def judge(self, item, kind, ctx, cues=None, cycle=0):
        kind = self._kind(kind)
        cues = cues or {}
        with self._lock, self._db() as c:
            feats = self._feats(c, item, cues, cycle)
            w = {r["feat"]: r["w"] for r in c.execute(
                "SELECT feat,w FROM mm_w WHERE kind=?", (kind,))}
            j = _sigmoid(sum(w.get(k, 0.0) * v for k, v in feats.items()))
            n_ev = c.execute("SELECT COUNT(*) n FROM mm_ep WHERE kind=? "
                             "AND resolved=1", (kind,)).fetchone()["n"]
            cur = c.execute("INSERT INTO mm_ep(item,kind,ctx,cycle,feats,j) "
                            "VALUES(?,?,?,?,?,?)",
                            (str(item), kind, str(ctx), cycle,
                             json.dumps(feats), j))
            return {"episode_id": cur.lastrowid, "judgment": j,
                    "n_evidence": n_ev, "ignorance": n_ev == 0}

    def record_judgment(self, item, kind, ctx, judgment, y, cycle=0):
        """Externally supplied judgment + outcome, for metrics/control."""
        kind = self._kind(kind)
        with self._lock, self._db() as c:
            cur = c.execute("INSERT INTO mm_ep(item,kind,ctx,cycle,feats,j,"
                            "y,resolved) VALUES(?,?,?,?,?,?,?,1)",
                            (str(item), kind, str(ctx), cycle, "{}",
                             judgment, y))
            c.execute("INSERT INTO mm_item(item,prev_j,n) VALUES(?,?,1) "
                      "ON CONFLICT(item) DO UPDATE SET prev_j=excluded.prev_j,"
                      " n=n+1", (str(item), judgment))
            return {"episode_id": cur.lastrowid}

    def resolve(self, episode_id, y):
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM mm_ep WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            feats = json.loads(e["feats"])
            w = {r["feat"]: r["w"] for r in c.execute(
                "SELECT feat,w FROM mm_w WHERE kind=?", (e["kind"],))}
            j = _sigmoid(sum(w.get(k, 0.0) * v for k, v in feats.items()))
            n = c.execute("SELECT COUNT(*) n FROM mm_ep WHERE kind=? AND "
                          "resolved=1", (e["kind"],)).fetchone()["n"]
            lr = 0.5 / (1.0 + 0.01 * n)
            denom = 1.0 + sum(v * v for v in feats.values())
            for k, v in feats.items():
                if v == 0.0:
                    continue
                nw = max(-8.0, min(8.0, w.get(k, 0.0)
                                   + lr * (y - j) * v / denom * 4.0))
                c.execute("INSERT INTO mm_w(kind,feat,w,n) VALUES(?,?,?,1) "
                          "ON CONFLICT(kind,feat) DO UPDATE SET "
                          "w=excluded.w, n=n+1", (e["kind"], k, nw))
            c.execute("UPDATE mm_ep SET y=?, resolved=1 WHERE id=?",
                      (y, episode_id))
            c.execute("INSERT INTO mm_item(item,prev_j,n) VALUES(?,?,1) "
                      "ON CONFLICT(item) DO UPDATE SET prev_j=excluded.prev_j,"
                      " n=n+1", (e["item"], e["j"]))
            return {"trained": True, "j_before": j, "y": y}

    def metrics(self, kind, ctx=None):
        kind = self._kind(kind)
        with self._lock, self._db() as c:
            q = "SELECT j,y,cycle FROM mm_ep WHERE kind=? AND resolved=1"
            args = [kind]
            if ctx is not None:
                q += " AND ctx=?"
                args.append(str(ctx))
            rows = c.execute(q, args).fetchall()
            if not rows:
                return {"n": 0, "bias": None, "brier": None, "auc": None,
                        "gamma": None, "base_rate": None,
                        "bias_by_cycle": {}}
            n = len(rows)
            bias = sum(r["j"] - r["y"] for r in rows) / n
            brier = sum((r["j"] - r["y"]) ** 2 for r in rows) / n
            base = sum(r["y"] for r in rows) / n
            pos = [r["j"] for r in rows if r["y"] >= 0.5]
            neg = [r["j"] for r in rows if r["y"] < 0.5]
            if pos and neg:
                wins = sum(1.0 if p > q else 0.5 if p == q else 0.0
                           for p in pos for q in neg)
                auc = wins / (len(pos) * len(neg))
                gamma = 2 * auc - 1
            else:
                auc = gamma = None
            by_cycle = {}
            for r in rows:
                by_cycle.setdefault(r["cycle"], []).append(r["j"] - r["y"])
            return {"n": n, "bias": bias, "brier": brier, "auc": auc,
                    "gamma": gamma, "base_rate": base,
                    "bias_by_cycle": {k: sum(v) / len(v)
                                      for k, v in sorted(by_cycle.items())}}

    # -- control -----------------------------------------------------------
    def _gain_feats(self, p, felt_rate, judged):
        return {"intercept": 1.0, "p": p, "p2": p * p,
                "felt_rate": felt_rate, "judged": float(judged)}

    def observe_gain(self, item, p_before, p_after, dt=1.0, felt_rate=0.0,
                     judged=0):
        gain_rate = (p_after - p_before) / max(1e-9, dt)
        with self._lock, self._db() as c:
            feats = self._gain_feats(p_before, felt_rate, judged)
            w = {r["k"]: r["w"] for r in c.execute("SELECT k,w FROM mm_gain_w")}
            pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
            n = c.execute("SELECT COUNT(*) n FROM mm_gain_ep").fetchone()["n"]
            lr = 0.5 / (1.0 + n / 100.0)
            denom = 1.0 + sum(v * v for v in feats.values())
            for k, v in feats.items():
                if v == 0.0:
                    continue
                nw = max(-6.0, min(6.0, w.get(k, 0.0)
                                   + lr * (gain_rate - pred) * v / denom
                                   * 4.0))
                c.execute("INSERT INTO mm_gain_w(k,w,n) VALUES(?,?,1) "
                          "ON CONFLICT(k) DO UPDATE SET w=excluded.w, n=n+1",
                          (k, nw))
            c.execute("INSERT INTO mm_gain_ep(item,p_before,gain_rate) "
                      "VALUES(?,?,?)", (str(item), p_before, gain_rate))
            return {"gain_rate": gain_rate, "predicted": pred}

    def gain_rate(self, p, felt_rate=0.0, judged=0):
        with self._lock, self._db() as c:
            w = {r["k"]: r["w"] for r in c.execute("SELECT k,w FROM mm_gain_w")}
            feats = self._gain_feats(p, felt_rate, judged)
            return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def allocate(self, candidates, budget, quantum=1.0, goal=1.0,
                 opp_cost=0.0):
        """candidates: (item, p, value, cost). Greedy value*gain/cost."""
        with self._lock, self._db() as c:
            n_gain = c.execute("SELECT COUNT(*) n FROM mm_gain_ep") \
                .fetchone()["n"]
            prange = c.execute("SELECT MIN(p_before) lo, MAX(p_before) hi "
                               "FROM mm_gain_ep").fetchone()
        if n_gain == 0:
            return {"allocation": {}, "unknown": True,
                    "reason": "no_gain_evidence"}
        state = {item: p for item, p, value, cost in candidates}
        meta = {item: (value, cost) for item, p, value, cost in candidates}
        alloc = {item: 0.0 for item in state}
        remaining = budget
        while remaining >= quantum - 1e-9:
            best, best_score = None, opp_cost
            for item, p in state.items():
                if p >= goal:
                    continue
                value, cost = meta[item]
                score = value * self.gain_rate(p) / max(1e-9, cost)
                if score > best_score:
                    best, best_score = item, score
            if best is None:
                break
            alloc[best] += quantum
            state[best] = min(goal, state[best]
                              + self.gain_rate(state[best]) * quantum)
            remaining -= quantum
        return {"allocation": alloc, "unknown": False,
                "final_p": state,
                "evidence_p_range": [prange["lo"], prange["hi"]]}

    def persist(self, judgment, reward, search_cost):
        return {"continue": judgment * reward > search_cost,
                "expected_value": judgment * reward - search_cost}

    def stats(self):
        with self._lock, self._db() as c:
            eps = c.execute("SELECT COUNT(*) n, SUM(resolved) r FROM mm_ep") \
                .fetchone()
            gains = c.execute("SELECT COUNT(*) n FROM mm_gain_ep") \
                .fetchone()["n"]
            gw = {r["k"]: round(r["w"], 4) for r in
                  c.execute("SELECT k,w FROM mm_gain_w")}
            return {"episodes": eps["n"], "resolved": eps["r"] or 0,
                    "gain_episodes": gains, "gain_weights": gw,
                    "felt_knowing_claimed": False,
                    "fok_predicts": "recognition_only"}
