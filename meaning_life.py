"""Meaning in life: the process layer above the facet levels.

ritual_meaning.py owns the coherence/purpose/significance levels.
This module owns what happens around them: search-for-meaning as its
own state (presence and search are separable dimensions, not opposite
ends of one axis), global-vs-situational discrepancy episodes, and
the structural routes by which a discrepancy can move.

Routes are defined only by which vector moves, never by content:
  ASSIMILATE     situational vector moves toward the global vector
  ACCOMMODATE    global vector moves toward the situational vector
  GOAL_REVISE    goal vector moves toward the event's implication
  REAFFIRM_OTHER neither vector moves (fluid compensation: presence
                 may recover while the discrepancy stays unresolved;
                 both are tracked, never conflated)
  DEFER          neither vector moves and no reaffirmation is claimed
                 (waiting is a legitimate route; reframing is never
                 forced)

Meaning-making EFFORTS are never counted as meaning MADE.  Made is
measured: discrepancy reduction plus facet deltas, reported as
components.  A caller-reported "made" value is kept beside the
measured one and their gap exposed (perceived growth is not measured
change).  Distress is a separate ledger, never netted against
meaning.

The sign of search is learned, conditioned on current presence and
deficit: population studies disagree by culture and by within- vs
between-person design, so no sign is hardcoded.  Intrusive vs
deliberate processing are separate numeric inputs whose effects are
learned per route.  Significance-to-self and mattering (impact) are
separate inputs; facet coupling and facet-to-judgment weights are
learned, not assumed equal.  Source credit is per opaque source id
and per facet, zero-start.

Honesty: functional analogue only.  No felt meaning, purpose,
significance, search, distress or growth is claimed.  Adversity is
neither required for nor reliably productive of meaning; this module
never steers toward suffering or forced reframing.  Low presence is
not a diagnosis and search is not pathology; no labels or bands.
Neutral about all religions and values: source/domain ids are opaque
integers, never named, ranked or endorsed.
"""

import json
import math
import sqlite3
import threading
import time

ASSIMILATE = 0
ACCOMMODATE = 1
GOAL_REVISE = 2
REAFFIRM_OTHER = 3
DEFER = 4
ROUTES = (ASSIMILATE, ACCOMMODATE, GOAL_REVISE, REAFFIRM_OTHER, DEFER)


def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


class MeaningLifeMind:
    """Search dynamics, discrepancy episodes, routes, source credit."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS mil_state(
                    id INTEGER PRIMARY KEY CHECK(id=1), n_obs INTEGER,
                    base0 REAL, base1 REAL, base2 REAL,
                    var0 REAL, var1 REAL, var2 REAL,
                    last0 REAL, last1 REAL, last2 REAL,
                    sig_self REAL, mattering REAL,
                    unresolved_total REAL);
                CREATE TABLE IF NOT EXISTS mil_obs(
                    id INTEGER PRIMARY KEY, ts REAL,
                    f0 REAL, f1 REAL, f2 REAL,
                    sig_self REAL, mattering REAL, judgment REAL);
                CREATE TABLE IF NOT EXISTS mil_ep(
                    id INTEGER PRIMARY KEY, ts_open REAL, ts_close REAL,
                    event_id INTEGER, global_vec TEXT, situ_vec TEXT,
                    goal_vec TEXT, goal_impl_vec TEXT, centrality TEXT,
                    facet_before TEXT, distress_before REAL,
                    disc0 REAL, disc_now REAL, status INTEGER);
                CREATE TABLE IF NOT EXISTS mil_effort(
                    id INTEGER PRIMARY KEY, ep_id INTEGER, ts REAL,
                    route INTEGER, amount REAL, intrusive REAL,
                    deliberate REAL, dt REAL, support REAL,
                    disc_before REAL, disc_after REAL, features TEXT);
                CREATE TABLE IF NOT EXISTS mil_w(
                    head TEXT, feature INTEGER, w REAL, n INTEGER,
                    PRIMARY KEY(head, feature));
                CREATE TABLE IF NOT EXISTS mil_source(
                    source_id INTEGER PRIMARY KEY,
                    w0 REAL, w1 REAL, w2 REAL, n INTEGER,
                    exposures INTEGER);
                INSERT OR IGNORE INTO mil_state VALUES
                    (1, 0, NULL, NULL, NULL, 0, 0, 0,
                     NULL, NULL, NULL, 0, 0, 0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- learned heads -------------------------------------------------
    def _weights(self, c, head, k):
        rows = c.execute(
            "SELECT feature, w FROM mil_w WHERE head=?", (head,)
        ).fetchall()
        w = [0.0] * k
        for r in rows:
            if 0 <= r["feature"] < k:
                w[r["feature"]] = r["w"]
        n = c.execute(
            "SELECT COALESCE(MAX(n),0) m FROM mil_w WHERE head=?", (head,)
        ).fetchone()["m"]
        return w, n

    def _train(self, c, head, feats, target):
        w, n = self._weights(c, head, len(feats))
        pred = sum(wi * fi for wi, fi in zip(w, feats))
        err = math.tanh(target) - pred
        eta = 1.0 / math.sqrt(1 + n)
        norm = 1.0 + sum(f * f for f in feats)
        for i, f in enumerate(feats):
            if f == 0.0:
                continue
            w[i] += eta * err * f / norm * 4.0
            c.execute(
                "INSERT INTO mil_w VALUES(?,?,?,?) "
                "ON CONFLICT(head,feature) DO UPDATE SET w=?, n=?",
                (head, i, w[i], n + 1, w[i], n + 1),
            )
        return pred

    def _predict(self, c, head, feats):
        w, _ = self._weights(c, head, len(feats))
        return sum(wi * fi for wi, fi in zip(w, feats))

    # -- facet observation / baseline / deficit ------------------------
    def observe_facets(self, facets, sig_self=0.0, mattering=0.0,
                       judgment=None, ts=None):
        f = [float(x) for x in facets]
        if len(f) != 3:
            raise ValueError("facets must have length 3")
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            st = c.execute("SELECT * FROM mil_state WHERE id=1").fetchone()
            n = st["n_obs"]
            if n == 0:
                base, var = list(f), [0.0, 0.0, 0.0]
            else:
                base = [st["base0"], st["base1"], st["base2"]]
                var = [st["var0"], st["var1"], st["var2"]]
                last = [st["last0"], st["last1"], st["last2"]]
                # lagged coupling: signed deviations at t -> delta t+1
                dev = [last[j] - base[j] for j in range(3)]
                for j in range(3):
                    self._train(c, f"coupling{j}", dev, f[j] - last[j])
                alpha = 0.1  # slow baseline; fast state is `last`
                for j in range(3):
                    d = f[j] - base[j]
                    base[j] += alpha * d
                    var[j] += alpha * (d * d - var[j])
            if judgment is not None:
                self._train(c, "judgment",
                            f + [float(sig_self), float(mattering)],
                            float(judgment))
            c.execute(
                "UPDATE mil_state SET n_obs=?, base0=?, base1=?, base2=?,"
                " var0=?, var1=?, var2=?, last0=?, last1=?, last2=?,"
                " sig_self=?, mattering=? WHERE id=1",
                (n + 1, base[0], base[1], base[2], var[0], var[1], var[2],
                 f[0], f[1], f[2], float(sig_self), float(mattering)),
            )
            c.execute(
                "INSERT INTO mil_obs(ts,f0,f1,f2,sig_self,mattering,"
                "judgment) VALUES(?,?,?,?,?,?,?)",
                (ts, f[0], f[1], f[2], float(sig_self), float(mattering),
                 judgment),
            )
            deficits = [max(0.0, base[j] - f[j]) for j in range(3)]
            deviations = [f[j] - base[j] for j in range(3)]
            return {"deficits": deficits, "deviations": deviations,
                    "baseline": base, "n_obs": n + 1}

    def _state(self, c):
        return c.execute("SELECT * FROM mil_state WHERE id=1").fetchone()

    def _deficits(self, c):
        st = self._state(c)
        if st["n_obs"] == 0:
            return [0.0, 0.0, 0.0], 0.0
        base = [st["base0"], st["base1"], st["base2"]]
        last = [st["last0"], st["last1"], st["last2"]]
        return ([max(0.0, base[j] - last[j]) for j in range(3)],
                st["unresolved_total"])

    # -- search ---------------------------------------------------------
    @staticmethod
    def _search_feats(facets, deficit_total, effort, unresolved=0.0):
        f = [float(x) for x in facets]
        mean_f = sum(f) / 3.0
        return [effort, effort * mean_f, effort * min(f),
                effort * deficit_total,
                effort * (max(f) - min(f)), effort * unresolved]

    def predict_search_gain(self, facets, deficit_total, effort,
                            unresolved=0.0):
        feats = self._search_feats(facets, deficit_total, effort,
                                   unresolved)
        with self._lock, self._db() as c:
            return self._predict(c, "search_gain", feats)

    def learn_search(self, facets, deficit_total, effort,
                     delta_presence, delta_distress, unresolved=0.0):
        feats = self._search_feats(facets, deficit_total, effort,
                                   unresolved)
        with self._lock, self._db() as c:
            self._train(c, "search_gain", feats, float(delta_presence))
            self._train(c, "search_distress", feats,
                        float(delta_distress))
        return {"ok": True}

    def search_bid(self, effort=1.0):
        with self._lock, self._db() as c:
            deficits, unresolved = self._deficits(c)
            st = self._state(c)
            if st["n_obs"]:
                facets = [st["last0"], st["last1"], st["last2"]]
            else:
                facets = [0.0, 0.0, 0.0]
            feats = self._search_feats(facets, sum(deficits), effort,
                                       unresolved)
            gain = self._predict(c, "search_gain", feats)
            ddist = self._predict(c, "search_distress", feats)
        drive = math.tanh(unresolved + sum(deficits))
        bid = drive * (1.0 + _clip(gain))
        return {"bid": bid, "deficits": deficits,
                "unresolved": unresolved, "expected_gain": gain,
                "expected_distress_delta": ddist}

    # -- discrepancy episodes -------------------------------------------
    @staticmethod
    def _disc(g, s, centrality):
        if len(g) != len(s):
            raise ValueError("vector length mismatch")
        if centrality is None:
            w = [1.0] * len(g)
        else:
            if len(centrality) != len(g):
                raise ValueError("centrality length mismatch")
            w = [float(x) for x in centrality]
        tot = sum(w)
        if tot <= 0:
            return 0.0
        return math.sqrt(
            sum(wi * (gi - si) ** 2 for wi, gi, si in zip(w, g, s)) / tot)

    def _episode_disc(self, ep):
        g = json.loads(ep["global_vec"])
        s = json.loads(ep["situ_vec"])
        cent = json.loads(ep["centrality"]) if ep["centrality"] else None
        disc_belief = self._disc(g, s, cent)
        disc_goal = 0.0
        if ep["goal_vec"] and ep["goal_impl_vec"]:
            disc_goal = self._disc(json.loads(ep["goal_vec"]),
                                   json.loads(ep["goal_impl_vec"]), None)
        return disc_belief, disc_goal

    def open_episode(self, event_id, global_vec, situ_vec, goal_vec=None,
                     goal_impl_vec=None, centrality=None,
                     facet_before=None, distress=0.0, ts=None):
        g = [float(x) for x in global_vec]
        s = [float(x) for x in situ_vec]
        disc_belief = self._disc(g, s, centrality)
        disc_goal = 0.0
        if goal_vec is not None and goal_impl_vec is not None:
            disc_goal = self._disc([float(x) for x in goal_vec],
                                   [float(x) for x in goal_impl_vec],
                                   None)
        disc = disc_belief + disc_goal
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO mil_ep(ts_open,event_id,global_vec,situ_vec,"
                "goal_vec,goal_impl_vec,centrality,facet_before,"
                "distress_before,disc0,disc_now,status) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,0)",
                (ts, int(event_id), json.dumps(g), json.dumps(s),
                 json.dumps(goal_vec) if goal_vec is not None else None,
                 json.dumps(goal_impl_vec)
                 if goal_impl_vec is not None else None,
                 json.dumps(centrality)
                 if centrality is not None else None,
                 json.dumps(facet_before)
                 if facet_before is not None else None,
                 float(distress), disc, disc),
            )
            c.execute(
                "UPDATE mil_state SET unresolved_total="
                "unresolved_total+? WHERE id=1", (disc,))
            return {"ep_id": cur.lastrowid, "disc": disc,
                    "disc_belief": disc_belief, "disc_goal": disc_goal}

    def episode(self, ep_id):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM mil_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None:
                return None
            disc_belief, disc_goal = self._episode_disc(ep)
            return {
                "ep_id": ep["id"], "event_id": ep["event_id"],
                "global_vec": json.loads(ep["global_vec"]),
                "situ_vec": json.loads(ep["situ_vec"]),
                "disc": ep["disc_now"], "disc0": ep["disc0"],
                "disc_belief": disc_belief, "disc_goal": disc_goal,
                "status": ep["status"],
            }

    @staticmethod
    def _route_feats(disc, centrality_mean, intrusive, deliberate, dt,
                     support, amount):
        return [1.0, disc, disc * disc, centrality_mean,
                float(intrusive), float(deliberate),
                math.log1p(max(0.0, float(dt))), float(support),
                float(amount)]

    def log_effort(self, ep_id, route, amount, intrusive=0.0,
                   deliberate=0.0, dt=0.0, support=0.0, ts=None):
        if route not in ROUTES:
            raise ValueError("unknown route")
        a = _clip(float(amount), 0.0, 1.0)
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM mil_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None or ep["status"] != 0:
                return {"ok": False}
            g = json.loads(ep["global_vec"])
            s = json.loads(ep["situ_vec"])
            goal = json.loads(ep["goal_vec"]) if ep["goal_vec"] else None
            impl = (json.loads(ep["goal_impl_vec"])
                    if ep["goal_impl_vec"] else None)
            cent = (json.loads(ep["centrality"])
                    if ep["centrality"] else None)
            disc_before = ep["disc_now"]
            if route == ASSIMILATE:
                s = [si + a * (gi - si) for gi, si in zip(g, s)]
            elif route == ACCOMMODATE:
                g = [gi + a * (si - gi) for gi, si in zip(g, s)]
            elif route == GOAL_REVISE and goal is not None \
                    and impl is not None:
                goal = [gi + a * (ii - gi) for gi, ii in zip(goal, impl)]
            # REAFFIRM_OTHER / DEFER: no vector in this episode moves.
            disc_belief = self._disc(g, s, cent)
            disc_goal = (self._disc(goal, impl, None)
                         if goal is not None and impl is not None else 0.0)
            disc_after = disc_belief + disc_goal
            cent_mean = (sum(cent) / len(cent)) if cent else 1.0
            feats = self._route_feats(disc_before, cent_mean, intrusive,
                                      deliberate, dt, support, a)
            c.execute(
                "UPDATE mil_ep SET global_vec=?, situ_vec=?, goal_vec=?,"
                " disc_now=? WHERE id=?",
                (json.dumps(g), json.dumps(s),
                 json.dumps(goal) if goal is not None else None,
                 disc_after, ep_id),
            )
            c.execute(
                "INSERT INTO mil_effort(ep_id,ts,route,amount,intrusive,"
                "deliberate,dt,support,disc_before,disc_after,features)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (ep_id, ts, route, a, float(intrusive),
                 float(deliberate), float(dt), float(support),
                 disc_before, disc_after, json.dumps(feats)),
            )
            c.execute(
                "UPDATE mil_state SET unresolved_total=MAX(0.0,"
                "unresolved_total-?) WHERE id=1",
                (disc_before - disc_after,),
            )
            cost = (a * disc_belief * cent_mean
                    if route == ACCOMMODATE else 0.0)
            return {"ok": True, "disc_before": disc_before,
                    "disc_after": disc_after, "route": route,
                    "accommodation_cost": cost}

    def predict_routes(self, ep_id, intrusive=0.0, deliberate=0.0,
                       dt=0.0, support=0.0, amount=0.5):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM mil_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            cent = (json.loads(ep["centrality"])
                    if ep["centrality"] else None)
            cent_mean = (sum(cent) / len(cent)) if cent else 1.0
            feats = self._route_feats(ep["disc_now"], cent_mean,
                                      intrusive, deliberate, dt, support,
                                      amount)
            out = {}
            for r in ROUTES:
                n_r = c.execute(
                    "SELECT COUNT(*) n FROM mil_effort WHERE route=?",
                    (r,)).fetchone()["n"]
                out[r] = {
                    "disc_reduction": self._predict(
                        c, f"route{r}_disc", feats),
                    "distress_delta": self._predict(
                        c, f"route{r}_distress", feats),
                    "facet_deltas": [
                        self._predict(c, f"route{r}_facet{j}", feats)
                        for j in range(3)],
                    "n_efforts": n_r,
                    "exploration": 1.0 / math.sqrt(1 + n_r),
                }
            return {"ok": True, "routes": out}

    def close_episode(self, ep_id, facet_after, distress_after,
                      reported_made=None, ts=None):
        fa = [float(x) for x in facet_after]
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM mil_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None or ep["status"] != 0:
                return {"ok": False}
            disc0, disc_now = ep["disc0"], ep["disc_now"]
            reduction = (1.0 - disc_now / disc0) if disc0 > 0 else 0.0
            fb = (json.loads(ep["facet_before"])
                  if ep["facet_before"] else fa)
            facet_deltas = [fa[j] - fb[j] for j in range(3)]
            distress_delta = float(distress_after) - ep["distress_before"]
            efforts = c.execute(
                "SELECT * FROM mil_effort WHERE ep_id=?",
                (ep_id,)).fetchall()
            total_amount = sum(e["amount"] for e in efforts) or 1.0
            for e in efforts:
                share = e["amount"] / total_amount
                feats = json.loads(e["features"])
                self._train(c, f"route{e['route']}_disc", feats,
                            reduction * share)
                self._train(c, f"route{e['route']}_distress", feats,
                            distress_delta * share)
                for j in range(3):
                    self._train(c, f"route{e['route']}_facet{j}", feats,
                                facet_deltas[j] * share)
            c.execute(
                "UPDATE mil_ep SET status=1, ts_close=? WHERE id=?",
                (ts, ep_id))
            c.execute(
                "UPDATE mil_state SET unresolved_total=MAX(0.0,"
                "unresolved_total-?) WHERE id=1", (disc_now,))
            gap = (float(reported_made) - reduction
                   if reported_made is not None else None)
            return {"ok": True, "disc_reduction_frac": reduction,
                    "facet_deltas": facet_deltas,
                    "distress_delta": distress_delta,
                    "perceived_measured_gap": gap,
                    "n_efforts": len(efforts)}

    # -- source credit ----------------------------------------------------
    def source_outcome(self, source_id, facet_delta):
        d = [float(x) for x in facet_delta]
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM mil_source WHERE source_id=?",
                (int(source_id),)).fetchone()
            if row is None:
                w, n, exp = [0.0, 0.0, 0.0], 0, 0
            else:
                w = [row["w0"], row["w1"], row["w2"]]
                n, exp = row["n"], row["exposures"]
            eta = 1.0 / math.sqrt(1 + n)
            for j in range(3):
                w[j] += eta * (math.tanh(d[j]) - w[j]) * 0.5
            c.execute(
                "INSERT INTO mil_source VALUES(?,?,?,?,?,?) "
                "ON CONFLICT(source_id) DO UPDATE SET w0=?,w1=?,w2=?,"
                "n=?,exposures=?",
                (int(source_id), w[0], w[1], w[2], n + 1, exp + 1,
                 w[0], w[1], w[2], n + 1, exp + 1),
            )
        return {"ok": True}

    def predict_source(self, source_id):
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM mil_source WHERE source_id=?",
                (int(source_id),)).fetchone()
            if row is None:
                return [0.0, 0.0, 0.0]
            discount = 1.0 / math.sqrt(1 + row["exposures"])
            return [row["w0"] * discount, row["w1"] * discount,
                    row["w2"] * discount]

    def stats(self):
        with self._lock, self._db() as c:
            st = self._state(c)
            deficits, unresolved = self._deficits(c)
            n_ep = c.execute("SELECT COUNT(*) n FROM mil_ep").fetchone()["n"]
            n_open = c.execute(
                "SELECT COUNT(*) n FROM mil_ep WHERE status=0"
            ).fetchone()["n"]
            route_counts = {
                r: c.execute(
                    "SELECT COUNT(*) n FROM mil_effort WHERE route=?",
                    (r,)).fetchone()["n"] for r in ROUTES}
            coupling_norm = 0.0
            for j in range(3):
                w, _ = self._weights(c, f"coupling{j}", 3)
                coupling_norm += sum(x * x for x in w)
            return {
                "n_obs": st["n_obs"], "deficits": deficits,
                "unresolved_total": unresolved,
                "episodes": n_ep, "open_episodes": n_open,
                "route_counts": route_counts,
                "coupling_norm": math.sqrt(coupling_norm),
                "search_bid": self.search_bid()["bid"],
                "felt": False,
            }
