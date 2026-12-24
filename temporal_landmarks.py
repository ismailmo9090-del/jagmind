"""Temporal landmarks and fresh starts, initiation separated from persistence.

Aspirational behaviour rises after temporal landmarks in archival
data, plausibly because landmarks open new mental accounting periods
and distance the imperfect past self, but only when the landmark
signals a beginning; salience is idiosyncratic, not calendrical rank,
and placebo framing does nothing.  Initiation is not persistence:
fresh-start reminders failed to improve medication adherence in a
large trial, and framed texts did not beat unframed.  Resets are
double-edged, helping after weak performance and hurting after
strong, because clean slates destroy evidence of competence too.
Anticipated landmarks can license intrapersonal loafing on ongoing
goals without later compensation, mitigated by routine reminders;
deadlines in another period weaken starting now; chosen post-boundary
starts underestimate obstacles.  Logged streaks become goals in
themselves, breaks hurt more when self-attributed, and initiation
read as progress licenses while read as commitment it reinforces.

Audit: future_time carried a minimal landmark head with caller-asserted
salience and no registry, periods, asymmetry or anticipation heads;
this module supersedes it for landmark dynamics and the two should
not train on the same episodes.  Structural: period segmentation and
ledger bookkeeping (history is re-filed, never erased), streak
counting, basis kernels over days since/until, counterfactual lift
as prediction minus kernels-zeroed, owner-rule filtering.  Learned,
zero-start: every coefficient and per-landmark offset, including
whether kernels help, whether prior failure helps more than prior
success hurts, whether anticipation licenses, whether reminders
mitigate, and whether broken streaks abandon.  Owner deferral/reset
rules are hard filters above learned propensity.  No felt renewal is
claimed.
"""

import json
import math
import sqlite3
import threading

HEADS = ("initiation", "persistence", "pre_effort", "distance",
         "plan_utility", "abandonment", "scope", "compensation")
LOGISTIC = {"initiation", "persistence", "pre_effort", "abandonment"}
KERNELS = (1.0, 7.0, 30.0)


def _kernels(days):
    if days is None:
        return [0.0, 0.0, 0.0]
    return [math.exp(-max(0.0, float(days)) / b) for b in KERNELS]


class TemporalLandmarkMind:
    """Landmark registry, accounting periods, learned fresh-start heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS tlm_landmark(
                    lid INTEGER PRIMARY KEY, ts REAL,
                    distinctiveness REAL, sharedness REAL,
                    context_change REAL, recurrence_days REAL,
                    highlight REAL, n_seen INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS tlm_period(
                    pid INTEGER PRIMARY KEY AUTOINCREMENT,
                    stream_id INTEGER, opened_by INTEGER,
                    t_open REAL, t_close REAL);
                CREATE TABLE IF NOT EXISTS tlm_ledger(
                    stream_id INTEGER, pid INTEGER,
                    success_mass REAL DEFAULT 0,
                    failure_mass REAL DEFAULT 0,
                    effort_mass REAL DEFAULT 0,
                    lapse_count INTEGER DEFAULT 0,
                    PRIMARY KEY(stream_id, pid));
                CREATE TABLE IF NOT EXISTS tlm_episode(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
                    stream_id INTEGER, goal_id INTEGER, lid INTEGER,
                    feats TEXT);
                CREATE TABLE IF NOT EXISTS tlm_streak(
                    stream_id INTEGER PRIMARY KEY,
                    current_len INTEGER DEFAULT 0,
                    best_len INTEGER DEFAULT 0, last_ts REAL,
                    broken_ts REAL, displayed INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS tlm_plan(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    goal_id INTEGER, lid INTEGER, delay_days REAL,
                    obstacle_forecast REAL, obstacle_actual REAL,
                    initiated INTEGER);
                CREATE TABLE IF NOT EXISTS tlm_owner_rule(
                    stream_id INTEGER PRIMARY KEY,
                    allow_defer INTEGER DEFAULT 1, max_wait_days REAL,
                    allow_reset INTEGER DEFAULT 1);
                CREATE TABLE IF NOT EXISTS tlm_w(
                    head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS tlm_lid_w(
                    lid INTEGER, head TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(lid, head));
                CREATE TABLE IF NOT EXISTS tlm_meta(
                    k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- registry and periods ---------------------------------------------------------
    def register_landmark(self, lid, ts, distinctiveness=0.0,
                          sharedness=0.0, context_change=0.0,
                          recurrence_days=None, highlight=0.0):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO tlm_landmark VALUES(?,?,?,?,?,?,?,0) "
                "ON CONFLICT(lid) DO UPDATE SET ts=?, "
                "distinctiveness=?, sharedness=?, context_change=?, "
                "recurrence_days=?, highlight=?",
                (lid, ts, distinctiveness, sharedness, context_change,
                 recurrence_days, highlight, ts, distinctiveness,
                 sharedness, context_change, recurrence_days, highlight))
        return {"ok": True}

    def set_owner_rule(self, stream_id, allow_defer=None,
                       max_wait_days=None, allow_reset=None):
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM tlm_owner_rule WHERE stream_id=?",
                (stream_id,)).fetchone()
            defer = allow_defer if allow_defer is not None else (
                row["allow_defer"] if row else 1)
            wait = max_wait_days if max_wait_days is not None else (
                row["max_wait_days"] if row else None)
            reset = allow_reset if allow_reset is not None else (
                row["allow_reset"] if row else 1)
            c.execute(
                "INSERT INTO tlm_owner_rule VALUES(?,?,?,?) "
                "ON CONFLICT(stream_id) DO UPDATE SET allow_defer=?, "
                "max_wait_days=?, allow_reset=?",
                (stream_id, int(defer), wait, int(reset), int(defer),
                 wait, int(reset)))
        return {"ok": True}

    def _owner_rule(self, c, stream_id):
        return c.execute(
            "SELECT * FROM tlm_owner_rule WHERE stream_id=?",
            (stream_id,)).fetchone()

    def open_period(self, stream_id, lid, ts):
        with self._lock, self._db() as c:
            rule = self._owner_rule(c, stream_id)
            if rule is not None and not rule["allow_reset"]:
                return {"refused": True, "owner_gate": True, "felt": False}
            c.execute(
                "UPDATE tlm_period SET t_close=? WHERE stream_id=? AND "
                "t_close IS NULL", (ts, stream_id))
            cur = c.execute(
                "INSERT INTO tlm_period(stream_id,opened_by,t_open) "
                "VALUES(?,?,?)", (stream_id, lid, ts))
            pid = cur.lastrowid
            c.execute("INSERT INTO tlm_ledger VALUES(?,?,0,0,0,0)",
                      (stream_id, pid))
            return {"refused": False, "pid": pid, "felt": False}

    def _current_pid(self, c, stream_id, ts=0.0):
        row = c.execute(
            "SELECT pid FROM tlm_period WHERE stream_id=? AND "
            "t_close IS NULL ORDER BY pid DESC LIMIT 1",
            (stream_id,)).fetchone()
        if row is not None:
            return row["pid"]
        cur = c.execute(
            "INSERT INTO tlm_period(stream_id,opened_by,t_open) "
            "VALUES(?,NULL,?)", (stream_id, ts))
        pid = cur.lastrowid
        c.execute("INSERT INTO tlm_ledger VALUES(?,?,0,0,0,0)",
                  (stream_id, pid))
        return pid

    def record_outcome(self, stream_id, success=0.0, failure=0.0,
                       effort=0.0, lapse=0, ts=0.0):
        with self._lock, self._db() as c:
            pid = self._current_pid(c, stream_id, ts)
            c.execute(
                "UPDATE tlm_ledger SET success_mass=success_mass+?, "
                "failure_mass=failure_mass+?, effort_mass=effort_mass+?, "
                "lapse_count=lapse_count+? WHERE stream_id=? AND pid=?",
                (success, failure, effort, int(lapse), stream_id, pid))
        return {"ok": True, "pid": pid}

    def period_ledger(self, stream_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT l.*, p.t_open, p.t_close FROM tlm_ledger l "
                "JOIN tlm_period p ON p.pid=l.pid WHERE l.stream_id=? "
                "ORDER BY l.pid", (stream_id,)).fetchall()
            def pack(row):
                if row is None:
                    return {"success_mass": 0.0, "failure_mass": 0.0,
                            "effort_mass": 0.0, "lapse_count": 0}
                return {"success_mass": row["success_mass"],
                        "failure_mass": row["failure_mass"],
                        "effort_mass": row["effort_mass"],
                        "lapse_count": row["lapse_count"]}
            current = pack(rows[-1]) if rows else pack(None)
            prior = pack(rows[-2]) if len(rows) >= 2 else pack(None)
            lifetime = {
                "success_mass": sum(r["success_mass"] for r in rows),
                "failure_mass": sum(r["failure_mass"] for r in rows),
                "effort_mass": sum(r["effort_mass"] for r in rows),
                "lapse_count": sum(r["lapse_count"] for r in rows),
            }
            return {"current": current, "prior": prior,
                    "lifetime": lifetime, "periods": len(rows),
                    "contamination": current["failure_mass"],
                    "felt": False}

    # -- features and heads --------------------------------------------------------------
    @staticmethod
    def _features(days_since=None, days_until=None, prior_success=0.0,
                  prior_failure=0.0, highlight=0.0, distinctiveness=0.0,
                  sharedness=0.0, context_change=0.0, clean_slate=1.0,
                  ongoing=0.0, future_ideal_gap=0.0, future_negative=0.0,
                  routine_reminder=0.0, landmark_between_deadline=0.0,
                  deadline_proximity=0.0, progress_signal=0.0,
                  commitment_signal=0.0, post_initiation=0.0,
                  streak_len=0, displayed=0, broken=0,
                  self_attribution=0.0, repair_available=0.0,
                  delay_days=0.0, obstacle_forecast=0.0,
                  start_to_landmark_days=None):
        feats = {"bias": 1.0}
        for i, k in enumerate(_kernels(days_since)):
            feats[f"post{i}"] = k
            feats[f"post{i}_highlight"] = k * highlight
            feats[f"post{i}_distinct"] = k * distinctiveness
            feats[f"post{i}_shared"] = k * sharedness
            feats[f"post{i}_ctx"] = k * context_change
            feats[f"post{i}_prior_failure"] = k * prior_failure
            feats[f"post{i}_prior_success"] = k * prior_success
            feats[f"post{i}_clean"] = k * clean_slate
        for i, k in enumerate(_kernels(days_until)):
            feats[f"pre{i}"] = k
            feats[f"pre{i}_ongoing"] = k * ongoing
            feats[f"pre{i}_ideal"] = k * future_ideal_gap
            feats[f"pre{i}_negative"] = k * future_negative
            feats[f"pre{i}_reminder"] = k * routine_reminder
            feats[f"pre{i}_between"] = k * landmark_between_deadline
            feats[f"pre{i}_deadline"] = k * deadline_proximity
        feats["log_streak"] = math.log1p(max(0, streak_len))
        feats["displayed_log_streak"] = displayed * feats["log_streak"]
        feats["broken_displayed"] = broken * displayed
        feats["broken_self"] = broken * self_attribution
        feats["broken_repair"] = broken * repair_available
        feats["progress_signal"] = progress_signal
        feats["commitment_signal"] = commitment_signal
        feats["progress_x_post_init"] = progress_signal * post_initiation
        feats["log_delay"] = math.log1p(max(0.0, delay_days))
        start_k = _kernels(start_to_landmark_days)[1] \
            if start_to_landmark_days is not None else 0.0
        feats["start_kernel"] = start_k
        feats["obstacle_forecast"] = obstacle_forecast
        feats["start_x_obstacle"] = start_k * obstacle_forecast
        return feats

    def _weights(self, c, head):
        rows = c.execute("SELECT feat, w, n FROM tlm_w WHERE head=?",
                         (head,)).fetchall()
        return ({r["feat"]: r["w"] for r in rows},
                max((r["n"] for r in rows), default=0))

    def _predict(self, c, head, feats, lid=None):
        weights, n = self._weights(c, head)
        raw = sum(weights.get(k, 0.0) * v for k, v in feats.items())
        if lid is not None:
            row = c.execute(
                "SELECT w FROM tlm_lid_w WHERE lid=? AND head=?",
                (lid, head)).fetchone()
            if row is not None:
                raw += row["w"]
        if head in LOGISTIC:
            return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw)))), n
        return raw, n

    def _train(self, c, head, feats, target, lid=None):
        pred, n = self._predict(c, head, feats, lid)
        lr = 1.0 / (10.0 + n)
        norm = 1.0 + sum(v * v for v in feats.values())
        err = float(target) - pred
        weights, _ = self._weights(c, head)
        for key, value in feats.items():
            if value == 0.0:
                continue
            w = max(-6.0, min(6.0, weights.get(key, 0.0)
                              + lr * err * value / norm * 4.0))
            c.execute(
                "INSERT INTO tlm_w VALUES(?,?,?,?) "
                "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                (head, key, w, n + 1, w, n + 1))
        if lid is not None:
            row = c.execute(
                "SELECT w, n FROM tlm_lid_w WHERE lid=? AND head=?",
                (lid, head)).fetchone()
            w0, n0 = (row["w"], row["n"]) if row else (0.0, 0)
            w = max(-6.0, min(6.0, w0 + err / (20.0 + n0)))
            c.execute(
                "INSERT INTO tlm_lid_w VALUES(?,?,?,?) "
                "ON CONFLICT(lid,head) DO UPDATE SET w=?, n=?",
                (lid, head, w, n0 + 1, w, n0 + 1))
        return pred

    def observe_episode(self, stream_id=0, goal_id=0, lid=None, ts=0.0,
                        initiated=None, effort=None, abandoned=None,
                        scope=None, distance_proxy=None, compensation=None,
                        **feature_kwargs):
        feats = self._features(**feature_kwargs)
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO tlm_episode(ts,stream_id,goal_id,lid,feats) "
                "VALUES(?,?,?,?,?)",
                (ts, stream_id, goal_id, lid, json.dumps(feats)))
            trained = []
            if initiated is not None:
                self._train(c, "initiation", feats, initiated, lid)
                trained.append("initiation")
            if effort is not None:
                head = ("pre_effort"
                        if feature_kwargs.get("days_until") is not None
                        else "persistence")
                self._train(c, head, feats, effort, lid)
                trained.append(head)
            if abandoned is not None:
                self._train(c, "abandonment", feats, abandoned, lid)
                trained.append("abandonment")
            if scope is not None:
                self._train(c, "scope", feats, scope, lid)
                trained.append("scope")
            if distance_proxy is not None:
                self._train(c, "distance", feats, distance_proxy, lid)
                trained.append("distance")
            if compensation is not None:
                self._train(c, "compensation", feats, compensation, lid)
                trained.append("compensation")
            return {"ok": True, "trained": trained, "felt": False}

    def _lift(self, head, lid, feature_kwargs, zero_keys):
        feats = self._features(**feature_kwargs)
        counter_kwargs = dict(feature_kwargs)
        for key in zero_keys:
            counter_kwargs[key] = None
        counter_feats = self._features(**counter_kwargs)
        with self._lock, self._db() as c:
            pred, n = self._predict(c, head, feats, lid)
            counter, _ = self._predict(c, head, counter_feats, lid)
        return {"pred": pred, "counterfactual": counter,
                "lift": pred - counter, "evidence_n": n, "felt": False,
                "renewal_claimed": False}

    def initiation_lift(self, stream_id=0, lid=None, **kwargs):
        return self._lift("initiation", lid, kwargs, ("days_since",))

    def anticipation_effect(self, stream_id=0, lid=None, **kwargs):
        return self._lift("pre_effort", lid, kwargs, ("days_until",))

    def abandonment_risk(self, stream_id=0, lid=None, **kwargs):
        feats = self._features(**kwargs)
        with self._lock, self._db() as c:
            pred, n = self._predict(c, "abandonment", feats, lid)
        return {"pred": pred, "evidence_n": n, "felt": False}

    # -- streaks ---------------------------------------------------------------------------
    def record_streak_event(self, stream_id, performed, displayed=0,
                            self_attribution=0.0, repair_available=0.0,
                            ts=0.0):
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM tlm_streak WHERE stream_id=?",
                (stream_id,)).fetchone()
            current = row["current_len"] if row else 0
            best = row["best_len"] if row else 0
            broken_ts = row["broken_ts"] if row else None
            if performed:
                current += 1
                best = max(best, current)
            else:
                if current > 0:
                    broken_ts = ts
                current = 0
            c.execute(
                "INSERT INTO tlm_streak VALUES(?,?,?,?,?,?) "
                "ON CONFLICT(stream_id) DO UPDATE SET current_len=?, "
                "best_len=?, last_ts=?, broken_ts=?, displayed=?",
                (stream_id, current, best, ts, broken_ts, int(displayed),
                 current, best, ts, broken_ts, int(displayed)))
            return {"current_len": current, "best_len": best,
                    "broken_ts": broken_ts, "felt": False}

    # -- planning -----------------------------------------------------------------------------
    def _plan_feats(self, candidate):
        lid, delay, obstacle = candidate
        return self._features(delay_days=delay, obstacle_forecast=obstacle,
                              start_to_landmark_days=0.0 if lid is not None
                              else None)

    def observe_plan(self, goal_id, chosen, rejected,
                     obstacle_actual=None, initiated=None, ts=0.0):
        chosen_feats = self._plan_feats(chosen)
        rejected_feats = self._plan_feats(rejected)
        delta = {k: chosen_feats.get(k, 0.0) - rejected_feats.get(k, 0.0)
                 for k in set(chosen_feats) | set(rejected_feats)}
        with self._lock, self._db() as c:
            # pairwise logistic: target 1 for chosen over rejected
            weights, n = self._weights(c, "plan_utility")
            raw = sum(weights.get(k, 0.0) * v for k, v in delta.items())
            p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw))))
            lr = 1.0 / (10.0 + n)
            norm = 1.0 + sum(v * v for v in delta.values())
            err = 1.0 - p
            for key, value in delta.items():
                if value == 0.0:
                    continue
                w = max(-6.0, min(6.0, weights.get(key, 0.0)
                                  + lr * err * value / norm * 4.0))
                c.execute(
                    "INSERT INTO tlm_w VALUES(?,?,?,?) "
                    "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                    ("plan_utility", key, w, n + 1, w, n + 1))
            c.execute(
                "INSERT INTO tlm_plan(goal_id,lid,delay_days,"
                "obstacle_forecast,obstacle_actual,initiated) "
                "VALUES(?,?,?,?,?,?)",
                (goal_id, chosen[0], chosen[1], chosen[2],
                 obstacle_actual, initiated))
            return {"ok": True, "p_chosen_before": p, "felt": False}

    def advise_start(self, goal_id, candidates, stream_id=0):
        with self._lock, self._db() as c:
            rule = self._owner_rule(c, stream_id)
            allowed = []
            for cand in candidates:
                lid, delay, obstacle = cand
                if rule is not None:
                    if not rule["allow_defer"] and delay > 0:
                        continue
                    if rule["max_wait_days"] is not None \
                            and delay > rule["max_wait_days"]:
                        continue
                allowed.append(cand)
            if not allowed:
                allowed = [(None, 0.0, 0.0)]
            scored = []
            for cand in allowed:
                feats = self._plan_feats(cand)
                utility, n = self._predict(c, "plan_utility", feats)
                scored.append((utility, -cand[1], cand, n))
            scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
            best = scored[0]
            return {"lid": best[2][0], "delay_days": best[2][1],
                    "utility": best[0], "evidence_n": best[3],
                    "advisory_only": True, "felt": False}

    def stats(self):
        with self._lock, self._db() as c:
            ns = {}
            for head in HEADS:
                _, ns[head] = self._weights(c, head)
            plans = c.execute(
                "SELECT obstacle_forecast, obstacle_actual FROM "
                "tlm_plan WHERE obstacle_actual IS NOT NULL").fetchall()
            return {"episodes_per_head": ns,
                    "periods_opened": c.execute(
                        "SELECT COUNT(*) n FROM tlm_period").fetchone()["n"],
                    "landmarks": c.execute(
                        "SELECT COUNT(*) n FROM tlm_landmark").fetchone()["n"],
                    "mean_obstacle_forecast_error": (
                        sum(r["obstacle_actual"] - r["obstacle_forecast"]
                            for r in plans) / len(plans) if plans else None),
                    "streaks": {r["stream_id"]: r["current_len"]
                                for r in c.execute(
                                    "SELECT * FROM tlm_streak").fetchall()},
                    "felt": False, "renewal_claimed": False,
                    "owner_gate": True}
