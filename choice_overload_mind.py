"""Choice overload, maximizing facets, satisficing and deferral.

The headline finding of the literature is that there is no
unconditional choice-overload effect: Scheibehenne, Greifeneder &
Todd (2010, 63 conditions) found a mean effect near zero with large
heterogeneity, and Chernev, Boeckenholt & Goodman (2015) showed the
effect appears once four moderators are modelled — choice-set
complexity, task difficulty, preference uncertainty and an
effort-minimizing goal.  So set size enters here only through
learned main effects and separate learned interactions, all
zero-start: a fresh mind predicts no overload at all, and this mind
may learn zero, positive or negative size effects per context.

Structural descriptors are deterministic math with no sign claim:
top-two gap/closeness (deferral is driven by closeness, Dhar 1997),
Pareto dominance, alignability as effective dimensionality of the
option vectors (Gourville & Soman 2005), categorization entropy and
between/within variance (Mogilner et al. 2008), similarity, forgone
mass, and the order-statistic expectation of the best match, which
rises with set size and can lower satisfaction for the same item
through expectation-disconfirmation (Diehl & Poynor 2010) — a path
kept separate from overload via a disconfirmation feature in the
satisfaction head only.

Maximizing is not one trait: high standards, alternative search and
decision difficulty are separable facets (Nenkov et al.), satisficing
is its own dimension rather than low maximizing (Turner et al.
2012), and objective quality dissociates from reported satisfaction
(Iyengar, Wells & Schwartz 2006).  The four states are tracked
separately from behaviour, never summed, and quality vs satisfaction
are separate heads whose residual correlation is reported, never
assumed.  Reversibility gets separate heads pre- and post-choice
because it can reduce deferral yet lower later satisfaction
(Gilbert & Ebert 2002); signs are learned per head.

Satisficing threshold tau starts as None (no preset aspiration),
initialises at the first accepted quality, and adapts by Simon's
operator: easy finds move it toward the accepted quality, exhausted
search moves it toward the best seen.  The reservation value from
the empirical quality distribution and the tau-minus-reservation gap
(over/under-search index) are structural identities; their effect on
satisfaction is learned, not asserted.

Owner gate: an owner-locked episode can never be deferred by this
module and teaches it nothing.  The mind cannot learn to defer an
owner instruction.

Honesty: satisfaction and regret are reported numeric inputs,
predicted as reports; no felt satisfaction or regret is claimed.
No API designs choice sets for others; outputs concern only this
mind's own search, stopping and pruning.  Option vectors are
caller-normalised with higher meaning better per dimension.
"""

import json
import math
import sqlite3
import statistics
import threading
import time

CHOSEN, DEFERRED, NO_CHOICE, DEFAULT, SEARCH_MORE = 0, 1, 2, 3, 4

FEATURES = [
    "logn", "closeness", "dominated_frac", "has_dominant", "nonalign",
    "cat_entropy", "cat_between_ratio", "similarity", "forgone_gap",
    "exp_max", "pref_unc", "familiarity", "ideal_margin",
    "effort_goal", "accuracy_goal", "time_pressure", "task_difficulty",
    "reversible", "foregone_info_shown", "search_cost",
    "logn_x_pref_unc", "logn_x_nonalign", "logn_x_effort_goal",
    "logn_x_task_difficulty", "logn_x_familiarity", "logn_x_cat_entropy",
    "logn_x_has_dominant", "closeness_x_pref_unc",
    "reversible_x_forgone_gap", "reversible_x_foregone_info",
    "exp_max_x_pref_unc",
]
HEADS = ["defer", "default_taken", "search_more", "difficulty_rep",
         "expectation_rep", "satisfaction_rep", "regret_rep",
         "objective_quality", "switch", "latency_log"]


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


class ChoiceOverloadMind:
    """Option-set episodes, learned moderator heads, tau stopping."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS chov_ep(
                    ep INTEGER PRIMARY KEY, ctx INTEGER, ts REAL,
                    feats TEXT, struct TEXT, reversible REAL,
                    owner_locked INTEGER, closed INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS chov_opt(
                    ep INTEGER, opt INTEGER, vec TEXT, mu REAL,
                    sd REAL, cat INTEGER, PRIMARY KEY(ep, opt));
                CREATE TABLE IF NOT EXISTS chov_search(
                    ep INTEGER, pos INTEGER, opt INTEGER,
                    accepted INTEGER, PRIMARY KEY(ep, pos));
                CREATE TABLE IF NOT EXISTS chov_ctx(
                    ctx INTEGER PRIMARY KEY, tau REAL, ideal TEXT,
                    ideal_n INTEGER DEFAULT 0, standards REAL DEFAULT 0,
                    alt_search REAL DEFAULT 0, difficulty REAL DEFAULT 0,
                    satisfice REAL DEFAULT 0, n_ep INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS chov_w(
                    ctx INTEGER, head TEXT, feat INTEGER, w REAL,
                    n INTEGER, PRIMARY KEY(ctx, head, feat));
                CREATE TABLE IF NOT EXISTS chov_out(
                    ep INTEGER PRIMARY KEY, code INTEGER, chosen INTEGER,
                    quality REAL, satisfaction_rep REAL, regret_rep REAL,
                    expectation_rep REAL, switched INTEGER, latency REAL,
                    res_quality REAL, res_satisfaction REAL, ts REAL);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- structure -------------------------------------------------------
    @staticmethod
    def _structure(options):
        """options: list of dicts {vec, mu, sd, cat}. Deterministic."""
        n = len(options)
        mus = [o["mu"] for o in options]
        sds = [o.get("sd", 0.1) for o in options]
        vecs = [o["vec"] for o in options]
        d = len(vecs[0]) if vecs else 0
        order = sorted(range(n), key=lambda i: -mus[i])
        if n >= 2:
            gap = ((mus[order[0]] - mus[order[1]])
                   / math.sqrt(sds[order[0]] ** 2 + sds[order[1]] ** 2
                               + 1e-9))
        else:
            gap = 10.0
        closeness = 1.0 / (1.0 + max(0.0, gap))
        dominated = 0
        has_dominant = 0
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                if all(vecs[j][k] >= vecs[i][k] for k in range(d)) and \
                        any(vecs[j][k] > vecs[i][k] for k in range(d)):
                    dominated += 1
                    break
        for i in range(n):
            if all(all(vecs[i][k] >= vecs[j][k] for k in range(d))
                   for j in range(n) if j != i) and n > 1:
                has_dominant = 1
        # alignability: effective dimensionality of covariance
        if n > 1 and d > 0:
            means = [sum(v[k] for v in vecs) / n for k in range(d)]
            cov = [[sum((v[a] - means[a]) * (v[b] - means[b])
                        for v in vecs) / n for b in range(d)]
                   for a in range(d)]
            tr = sum(cov[k][k] for k in range(d))
            fro = sum(cov[a][b] ** 2 for a in range(d) for b in range(d))
            eff_dim = (tr * tr / fro) if fro > 0 else 0.0
        else:
            eff_dim = 0.0
        nonalign = eff_dim / d if d else 0.0
        cats = {}
        for o in options:
            cats.setdefault(o.get("cat", 0), []).append(o["mu"])
        cat_entropy = 0.0
        for vals in cats.values():
            p = len(vals) / n
            cat_entropy -= p * math.log(p + 1e-12)
        grand = sum(mus) / n if n else 0.0
        between = sum(len(v) * (sum(v) / len(v) - grand) ** 2
                      for v in cats.values())
        within = sum(sum((x - sum(v) / len(v)) ** 2 for x in v)
                     for v in cats.values())
        cat_between = between / (between + within) if between + within > 0 else 0.0
        sims = []
        for i in range(n):
            for j in range(i + 1, n):
                a, b = vecs[i], vecs[j]
                na = math.sqrt(sum(x * x for x in a))
                nb = math.sqrt(sum(x * x for x in b))
                if na > 0 and nb > 0:
                    sims.append(sum(x * y for x, y in zip(a, b)) / (na * nb))
        similarity = sum(sims) / len(sims) if sims else 0.0
        forgone_top = mus[order[1]] if n >= 2 else 0.0
        exp_max = grand
        if n >= 2:
            z = statistics.NormalDist().inv_cdf(n / (n + 1.0))
            exp_max = grand + (sum(sds) / n) * z
        return {
            "n": n, "d": d, "logn": math.log1p(n), "gap": gap,
            "closeness": closeness,
            "dominated_frac": dominated / n if n else 0.0,
            "has_dominant": float(has_dominant),
            "frontier_frac": 1.0 - (dominated / n if n else 0.0),
            "eff_dim": eff_dim, "nonalign": nonalign,
            "n_cat": len(cats), "cat_entropy": cat_entropy,
            "cat_between_ratio": cat_between, "similarity": similarity,
            "forgone_top": forgone_top,
            "forgone_gap": max(0.0, forgone_top - mus[order[0]]) if n else 0.0,
            "exp_max": exp_max, "best_mu": mus[order[0]] if n else 0.0,
        }

    def _ctx_row(self, c, ctx):
        row = c.execute("SELECT * FROM chov_ctx WHERE ctx=?",
                        (ctx,)).fetchone()
        if row is None:
            c.execute("INSERT INTO chov_ctx(ctx) VALUES(?)", (ctx,))
            row = c.execute("SELECT * FROM chov_ctx WHERE ctx=?",
                            (ctx,)).fetchone()
        return row

    def open_episode(self, ctx, options, pref_unc=0.0, effort_goal=0.0,
                     accuracy_goal=0.0, time_pressure=0.0,
                     task_difficulty=0.0, reversible=0.0,
                     foregone_info_shown=0.0, search_cost=0.0,
                     owner_locked=False, ts=None):
        opts = [{"vec": [float(x) for x in o["vec"]],
                 "mu": float(o["mu"]), "sd": float(o.get("sd", 0.1)),
                 "cat": int(o.get("cat", 0))} for o in options]
        if not opts:
            raise ValueError("empty option set")
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            ctxrow = self._ctx_row(c, ctx)
            st = self._structure(opts)
            # ideal-point margin: nearest two distances to ideal
            ideal_margin = 0.0
            if ctxrow["ideal"]:
                ideal = json.loads(ctxrow["ideal"])
                dists = sorted(
                    math.sqrt(sum((x - y) ** 2
                                  for x, y in zip(o["vec"], ideal)))
                    for o in opts)
                if len(dists) >= 2:
                    ideal_margin = dists[1] - dists[0]
            familiarity = math.log1p(ctxrow["n_ep"])
            base = {
                "logn": st["logn"], "closeness": st["closeness"],
                "dominated_frac": st["dominated_frac"],
                "has_dominant": st["has_dominant"],
                "nonalign": st["nonalign"],
                "cat_entropy": st["cat_entropy"],
                "cat_between_ratio": st["cat_between_ratio"],
                "similarity": st["similarity"],
                "forgone_gap": st["forgone_gap"],
                "exp_max": st["exp_max"], "pref_unc": float(pref_unc),
                "familiarity": familiarity,
                "ideal_margin": ideal_margin,
                "effort_goal": float(effort_goal),
                "accuracy_goal": float(accuracy_goal),
                "time_pressure": float(time_pressure),
                "task_difficulty": float(task_difficulty),
                "reversible": float(reversible),
                "foregone_info_shown": float(foregone_info_shown),
                "search_cost": float(search_cost),
            }
            base["logn_x_pref_unc"] = base["logn"] * base["pref_unc"]
            base["logn_x_nonalign"] = base["logn"] * base["nonalign"]
            base["logn_x_effort_goal"] = base["logn"] * base["effort_goal"]
            base["logn_x_task_difficulty"] = (base["logn"]
                                              * base["task_difficulty"])
            base["logn_x_familiarity"] = base["logn"] * familiarity
            base["logn_x_cat_entropy"] = base["logn"] * base["cat_entropy"]
            base["logn_x_has_dominant"] = base["logn"] * base["has_dominant"]
            base["closeness_x_pref_unc"] = (base["closeness"]
                                            * base["pref_unc"])
            base["reversible_x_forgone_gap"] = (base["reversible"]
                                                * base["forgone_gap"])
            base["reversible_x_foregone_info"] = (
                base["reversible"] * base["foregone_info_shown"])
            base["exp_max_x_pref_unc"] = base["exp_max"] * base["pref_unc"]
            feats = [base[name] for name in FEATURES]
            cur = c.execute(
                "INSERT INTO chov_ep(ctx,ts,feats,struct,reversible,"
                "owner_locked) VALUES(?,?,?,?,?,?)",
                (ctx, ts, json.dumps(feats), json.dumps(st),
                 float(reversible), 1 if owner_locked else 0))
            ep = cur.lastrowid
            for i, o in enumerate(opts):
                c.execute("INSERT INTO chov_opt VALUES(?,?,?,?,?,?)",
                          (ep, i, json.dumps(o["vec"]), o["mu"], o["sd"],
                           o["cat"]))
            return {"ep": ep, "structure": st}

    def structure(self, ep):
        with self._lock, self._db() as c:
            row = c.execute("SELECT struct FROM chov_ep WHERE ep=?",
                            (ep,)).fetchone()
            return json.loads(row["struct"]) if row else None

    # -- learned heads -----------------------------------------------------
    def _weights(self, c, ctx, head, k):
        rows = c.execute(
            "SELECT feat, w FROM chov_w WHERE ctx=? AND head=?",
            (ctx, head)).fetchall()
        w = [0.0] * k
        for r in rows:
            if 0 <= r["feat"] < k:
                w[r["feat"]] = r["w"]
        n = c.execute(
            "SELECT COALESCE(MAX(n),0) m FROM chov_w WHERE ctx=? AND head=?",
            (ctx, head)).fetchone()["m"]
        return w, n

    def _train(self, c, ctx, head, feats, target):
        w, n = self._weights(c, ctx, head, len(feats))
        pred = sum(wi * fi for wi, fi in zip(w, feats))
        err = target - pred
        eta = 1.0 / math.sqrt(1 + n)
        norm = 1.0 + sum(f * f for f in feats)
        for i, f in enumerate(feats):
            if f == 0.0:
                continue
            w[i] += eta * err * f / norm * 4.0
            c.execute(
                "INSERT INTO chov_w VALUES(?,?,?,?,?) "
                "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=?, n=?",
                (ctx, head, i, w[i], n + 1, w[i], n + 1))
        return pred

    def _predict_head(self, c, ctx, head, feats):
        w, n = self._weights(c, ctx, head, len(feats))
        return sum(wi * fi for wi, fi in zip(w, feats)), n

    def predict(self, ep):
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM chov_ep WHERE ep=?",
                            (ep,)).fetchone()
            if row is None:
                return {"ok": False}
            feats = json.loads(row["feats"])
            preds, total_n = {}, 0
            for head in HEADS:
                f = feats + [0.0] if head == "satisfaction_rep" else feats
                p, n = self._predict_head(c, row["ctx"], head, f)
                preds[head] = p
                total_n += n
            abstain = total_n == 0
            owner_locked = bool(row["owner_locked"])
            defer_action = 0
            if not owner_locked and not abstain and preds["defer"] > 0.5:
                defer_action = 1
            return {"ok": True, "predictions": preds,
                    "defer_logit": preds["defer"],
                    "defer_action": defer_action, "abstain": abstain,
                    "owner_locked": owner_locked,
                    "felt_satisfaction_claimed": False,
                    "felt_regret_claimed": False}

    def observe_search(self, ep, opt, accepted):
        with self._lock, self._db() as c:
            pos = c.execute(
                "SELECT COUNT(*) n FROM chov_search WHERE ep=?",
                (ep,)).fetchone()["n"]
            c.execute("INSERT INTO chov_search VALUES(?,?,?,?)",
                      (ep, pos, int(opt), 1 if accepted else 0))
            return {"pos": pos}

    def close_episode(self, ep, code, chosen=None, quality=None,
                      satisfaction_rep=None, regret_rep=None,
                      expectation_rep=None, switched=None, latency=None,
                      difficulty_rep=None, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM chov_ep WHERE ep=?",
                            (ep,)).fetchone()
            if row is None or row["closed"]:
                return {"ok": False}
            ctx = row["ctx"]
            feats = json.loads(row["feats"])
            st = json.loads(row["struct"])
            opts = c.execute(
                "SELECT * FROM chov_opt WHERE ep=? ORDER BY opt",
                (ep,)).fetchall()
            mus = [o["mu"] for o in opts]
            search = c.execute(
                "SELECT * FROM chov_search WHERE ep=? ORDER BY pos",
                (ep,)).fetchall()
            # pre-training predictions for residuals / difficulty facet
            pred_defer, _ = self._predict_head(c, ctx, "defer", feats)
            pred_q, _ = self._predict_head(c, ctx, "objective_quality",
                                           feats)
            pred_s, _ = self._predict_head(
                c, ctx, "satisfaction_rep", feats + [0.0])
            res_q = (quality - pred_q) if quality is not None else None
            res_s = (satisfaction_rep - pred_s
                     if satisfaction_rep is not None else None)
            c.execute(
                "INSERT INTO chov_out VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (ep, int(code), chosen, quality, satisfaction_rep,
                 regret_rep, expectation_rep,
                 None if switched is None else int(switched), latency,
                 res_q, res_s, ts))
            c.execute("UPDATE chov_ep SET closed=1 WHERE ep=?", (ep,))
            if row["owner_locked"]:
                return {"ok": True, "learned": False,
                        "owner_locked": True}
            # train heads
            self._train(c, ctx, "defer", feats,
                        1.0 if code == DEFERRED else 0.0)
            self._train(c, ctx, "default_taken", feats,
                        1.0 if code == DEFAULT else 0.0)
            self._train(c, ctx, "search_more", feats,
                        1.0 if code == SEARCH_MORE else 0.0)
            if difficulty_rep is not None:
                self._train(c, ctx, "difficulty_rep", feats,
                            float(difficulty_rep))
            if expectation_rep is not None:
                self._train(c, ctx, "expectation_rep", feats,
                            float(expectation_rep))
            if satisfaction_rep is not None:
                disconf = ((quality - expectation_rep)
                           if quality is not None
                           and expectation_rep is not None else 0.0)
                self._train(c, ctx, "satisfaction_rep",
                            feats + [disconf], float(satisfaction_rep))
            if regret_rep is not None:
                self._train(c, ctx, "regret_rep", feats, float(regret_rep))
            if quality is not None:
                self._train(c, ctx, "objective_quality", feats,
                            float(quality))
            if switched is not None:
                self._train(c, ctx, "switch", feats, float(switched))
            if latency is not None:
                self._train(c, ctx, "latency_log", feats,
                            math.log1p(max(0.0, float(latency))))
            # facets + tau + ideal
            ctxrow = self._ctx_row(c, ctx)
            tau = ctxrow["tau"]
            standards = ctxrow["standards"]
            alt = ctxrow["alt_search"]
            difficulty = ctxrow["difficulty"]
            satisfice = ctxrow["satisfice"]
            ideal = json.loads(ctxrow["ideal"]) if ctxrow["ideal"] else None
            ideal_n = ctxrow["ideal_n"]
            accepted_mu = None
            accept_pos = None
            for s in search:
                if s["accepted"]:
                    accepted_mu = mus[s["opt"]]
                    accept_pos = s["pos"]
                    break
            if chosen is not None and mus:
                quantile = (sum(1 for m in mus if m <= mus[chosen])
                            / len(mus))
                standards += 0.2 * (quantile - standards)
                vec = json.loads(opts[chosen]["vec"])
                if ideal is None:
                    ideal, ideal_n = vec, 1
                else:
                    ideal_n += 1
                    ideal = [iv + (v - iv) / ideal_n
                             for iv, v in zip(ideal, vec)]
            if tau is not None and search:
                first_ok = None
                for s in search:
                    if mus[s["opt"]] >= tau:
                        first_ok = s["pos"]
                        break
                if first_ok is not None:
                    after = max(0, len(search) - 1 - first_ok)
                    alt += 0.2 * (after / max(1, len(mus)) - alt)
                    sat = 1.0 if accept_pos == first_ok else 0.0
                    satisfice += 0.2 * (sat - satisfice)
            obs_defer = 1.0 if code == DEFERRED else 0.0
            difficulty += 0.2 * ((obs_defer - _sigmoid(pred_defer))
                                 - difficulty)
            # Simon tau operator
            if accepted_mu is not None:
                if tau is None:
                    tau = accepted_mu
                elif accept_pos is not None and \
                        accept_pos < max(1, math.ceil(len(mus) / 4)):
                    tau += 0.2 * (accepted_mu - tau)
            elif search and tau is not None:
                best_seen = max(mus[s["opt"]] for s in search)
                tau += 0.2 * (best_seen - tau)
            c.execute(
                "UPDATE chov_ctx SET tau=?, ideal=?, ideal_n=?,"
                " standards=?, alt_search=?, difficulty=?, satisfice=?,"
                " n_ep=n_ep+1 WHERE ctx=?",
                (tau, json.dumps(ideal) if ideal else None, ideal_n,
                 standards, alt, difficulty, satisfice, ctx))
            return {"ok": True, "learned": True, "tau": tau}

    # -- threshold / reservation / facets ----------------------------------
    def threshold(self, ctx):
        with self._lock, self._db() as c:
            return self._ctx_row(c, ctx)["tau"]

    def reservation(self, ctx, search_cost=0.0, current_best=None):
        with self._lock, self._db() as c:
            mus = [r["mu"] for r in c.execute(
                "SELECT o.mu FROM chov_opt o JOIN chov_ep e ON o.ep=e.ep "
                "WHERE e.ctx=?", (ctx,)).fetchall()]
            tau = self._ctx_row(c, ctx)["tau"]
            if not mus:
                return {"tau": tau, "tau_reservation": None, "gap": None,
                        "continue_value": None}
            def gain(t):
                return sum(max(0.0, m - t) for m in mus) / len(mus)
            lo, hi = min(mus) - 1.0, max(mus) + 1.0
            for _ in range(60):
                mid = (lo + hi) / 2
                if gain(mid) > search_cost:
                    lo = mid
                else:
                    hi = mid
            tau_res = (lo + hi) / 2
            best = tau if current_best is None else current_best
            cont = (gain(best) - search_cost) if best is not None else None
            return {"tau": tau, "tau_reservation": tau_res,
                    "gap": (tau - tau_res) if tau is not None else None,
                    "continue_value": cont, "gain_at_tau": gain(tau)
                    if tau is not None else None}

    def dimensions(self, ctx):
        with self._lock, self._db() as c:
            row = self._ctx_row(c, ctx)
            return {"standards": row["standards"],
                    "alt_search": row["alt_search"],
                    "difficulty": row["difficulty"],
                    "satisfice": row["satisfice"], "n_ep": row["n_ep"]}

    def weights(self, ctx, head):
        with self._lock, self._db() as c:
            k = len(FEATURES) + (1 if head == "satisfaction_rep" else 0)
            w, n = self._weights(c, ctx, head, k)
            names = FEATURES + (["disconfirmation"]
                                if head == "satisfaction_rep" else [])
            return dict(zip(names, w)), n

    def stats(self):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT res_quality, res_satisfaction FROM chov_out "
                "WHERE res_quality IS NOT NULL "
                "AND res_satisfaction IS NOT NULL").fetchall()
            corr = None
            if len(rows) >= 3:
                xs = [r["res_quality"] for r in rows]
                ys = [r["res_satisfaction"] for r in rows]
                mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
                num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
                den = math.sqrt(sum((x - mx) ** 2 for x in xs)
                                * sum((y - my) ** 2 for y in ys))
                corr = num / den if den > 0 else None
            return {
                "episodes": c.execute(
                    "SELECT COUNT(*) n FROM chov_ep").fetchone()["n"],
                "closed": c.execute(
                    "SELECT COUNT(*) n FROM chov_ep WHERE closed=1"
                ).fetchone()["n"],
                "contexts": c.execute(
                    "SELECT COUNT(*) n FROM chov_ctx").fetchone()["n"],
                "quality_satisfaction_residual_corr": corr,
                "felt_satisfaction_claimed": False,
                "felt_regret_claimed": False,
            }
