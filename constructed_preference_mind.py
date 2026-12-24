"""Constructed preferences: ordering as a function of elicitation procedure.

Normatively equivalent elicitation methods systematically produce
different orderings, so preferences are often constructed in the
process of elicitation rather than revealed; one pre-existing
ordering cannot be what every procedure reads out.  But construction
is not absence: preferences stabilise with tradeoff experience.
First valuations can be imprinted by arbitrary anchors while later
differences look coherent.  Preference reversals between choice and
pricing are primarily procedure-invariance failure, explained by
scale compatibility and contingent weighting, with strategy
compatibility and prominence as separable mechanisms; change-of-process
accounts add that combination rules themselves differ by mode.
Joint versus separate evaluation reverses through evaluability.
Attraction is the most robust context effect, compromise and
similarity conditional and heterogeneous; intransitivity is real
under engineered conditions and rare as a default.  Every effect is
conditional, so coefficients are zero-start and sign-free.

Audit: existing modules assumed one ordering per context; mode, set
geometry, evaluability and transitivity were unrepresented.
Representation: shared base attribute weights plus per-mode deltas,
so procedure invariance is the exact null delta equals zero and a
reversal is learned deltas producing opposite orderings.  Raw score
magnitudes are never compared across modes, only within-mode
orderings.  Structural operators describe set geometry (dominance,
extremeness, flanked, advantage/disadvantage masses, similarity,
range/frequency position, compatibility, prominence, evaluability,
interaction); learned signs decide whether any of it matters here.
A cold mind gives identical zero ordering in every mode, regularity
and transitivity hold exactly, and predict abstains.  Owner-locked
episodes return the owner option and teach nothing.  Descriptive
audit only: no API recommends a set, decoy, frame or mode to steer
anyone, and audits show all modes and leave-one-out variants.
"""

import json
import math
import sqlite3
import threading

MODE_CHOICE = 0
MODE_PRICING = 1
MODE_RATING = 2
MODE_RANKING = 3
MODE_MATCHING = 4
FEATURES = ("compat", "prom", "dom_out", "dominated", "extremeness",
            "flanked", "adv_mass", "dis_mass", "sim_max", "sim_mean",
            "range_pos", "freq_pos", "hard_joint", "hard_sep", "inter",
            "justify_dom", "justify_flanked", "unc_dom", "unc_extreme",
            "unc_compat", "order_pos")


class ConstructedPreferenceMind:
    """Base plus mode-delta weights, context geometry, reversal audit."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS cpref_ep(
                    ep INTEGER PRIMARY KEY AUTOINCREMENT, ctx INTEGER,
                    ts REAL, mode INTEGER, scale_dim INTEGER,
                    joint REAL, justify REAL, link_id INTEGER,
                    owner_locked INTEGER, owner_opt INTEGER,
                    closed INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS cpref_opt(
                    ep INTEGER, opt INTEGER, vec TEXT, pos INTEGER,
                    PRIMARY KEY(ep, opt));
                CREATE TABLE IF NOT EXISTS cpref_out(
                    ep INTEGER PRIMARY KEY, chosen INTEGER, vals TEXT,
                    matched REAL, latency REAL, conf_rep REAL, ts REAL);
                CREATE TABLE IF NOT EXISTS cpref_aw(
                    ctx INTEGER, mode INTEGER, dim INTEGER, w REAL,
                    n INTEGER, PRIMARY KEY(ctx, mode, dim));
                CREATE TABLE IF NOT EXISTS cpref_bw(
                    ctx INTEGER, mode INTEGER, feat TEXT, w REAL,
                    n INTEGER, PRIMARY KEY(ctx, mode, feat));
                CREATE TABLE IF NOT EXISTS cpref_pw(
                    ctx INTEGER, dim INTEGER, u REAL, v REAL,
                    n INTEGER, PRIMARY KEY(ctx, dim));
                CREATE TABLE IF NOT EXISTS cpref_pair(
                    ctx INTEGER, mode INTEGER, lo INTEGER, hi INTEGER,
                    wins_lo INTEGER DEFAULT 0, wins_hi INTEGER DEFAULT 0,
                    ties INTEGER DEFAULT 0,
                    PRIMARY KEY(ctx, mode, lo, hi));
                CREATE TABLE IF NOT EXISTS cpref_dim(
                    ctx INTEGER, dim INTEGER, n INTEGER DEFAULT 0,
                    mean REAL DEFAULT 0, m2 REAL DEFAULT 0,
                    PRIMARY KEY(ctx, dim));
                CREATE TABLE IF NOT EXISTS cpref_ctx(
                    ctx INTEGER PRIMARY KEY, n_ep INTEGER DEFAULT 0,
                    n_tradeoff INTEGER DEFAULT 0,
                    n_owner_locked INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS cpref_first(
                    ctx INTEGER, scale_dim INTEGER, value REAL,
                    ts REAL, PRIMARY KEY(ctx, scale_dim));
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- weights ---------------------------------------------------------------------
    def _attr_weights(self, c, ctx, mode):
        base, delta, n = {}, {}, 0
        for row in c.execute(
                "SELECT mode, dim, w, n FROM cpref_aw WHERE ctx=? AND "
                "mode IN (-1, ?)", (ctx, mode)).fetchall():
            if row["mode"] == -1:
                base[row["dim"]] = row["w"]
            else:
                delta[row["dim"]] = row["w"]
            n = max(n, row["n"])
        dims = set(base) | set(delta)
        return {d: base.get(d, 0.0) + delta.get(d, 0.0) for d in dims}, \
            base, delta, n

    def _beta(self, c, ctx, mode):
        rows = c.execute(
            "SELECT feat, w, n FROM cpref_bw WHERE ctx=? AND mode=?",
            (ctx, mode)).fetchall()
        return ({r["feat"]: r["w"] for r in rows},
                max((r["n"] for r in rows), default=0))

    def weights(self, ctx):
        with self._lock, self._db() as c:
            out = {"base": {}, "deltas": {}, "beta": {},
                   "delta_norms": {}}
            _, base, _, _ = self._attr_weights(c, ctx, MODE_CHOICE)
            out["base"] = base
            for mode in range(5):
                _, _, delta, _ = self._attr_weights(c, ctx, mode)
                out["deltas"][mode] = delta
                out["delta_norms"][mode] = math.sqrt(
                    sum(w * w for w in delta.values()))
                beta, _ = self._beta(c, ctx, mode)
                out["beta"][mode] = beta
            return out

    # -- structural features --------------------------------------------------------------
    def _features(self, c, ctx, mode, options, scale_dim, joint, justify):
        weights, _, _, _ = self._attr_weights(c, ctx, MODE_CHOICE)
        prominent = (max(weights, key=lambda d: abs(weights[d]))
                     if weights and any(weights.values()) else None)
        dim_n = {r["dim"]: r["n"] for r in c.execute(
            "SELECT dim, n FROM cpref_dim WHERE ctx=?", (ctx,)).fetchall()}
        ndim = max((len(o["vec"]) for o in options), default=0)
        means = []
        for d in range(ndim):
            vals = [o["vec"][d] for o in options]
            means.append(sum(vals) / len(vals))
        # episode uncertainty: weight uncertainty plus closeness
        var_sum = sum(1.0 / (1.0 + dim_n.get(d, 0)) for d in range(ndim))
        unc = math.sqrt(var_sum / ndim) if ndim else 0.0
        feats = {}
        for idx, option in enumerate(options):
            vec = option["vec"]
            others = [o for j, o in enumerate(options) if j != idx]
            dom_out = 0.0
            dominated = 0.0
            adv = dis = 0.0
            sims = []
            for other in others:
                ov = other["vec"]
                if all(vec[d] >= ov[d] for d in range(ndim)) and \
                        any(vec[d] > ov[d] for d in range(ndim)):
                    dom_out += 1.0
                if all(ov[d] >= vec[d] for d in range(ndim)) and \
                        any(ov[d] > vec[d] for d in range(ndim)):
                    dominated = 1.0
                adv += sum(max(0.0, vec[d] - ov[d]) for d in range(ndim))
                dis += sum(max(0.0, ov[d] - vec[d]) for d in range(ndim))
                dot = sum(vec[d] * ov[d] for d in range(ndim))
                na = math.sqrt(sum(v * v for v in vec))
                nb = math.sqrt(sum(v * v for v in ov))
                sims.append(dot / (na * nb) if na and nb else 0.0)
            if others:
                dom_out /= len(others)
                adv /= len(others)
                dis /= len(others)
            extremeness = flanked = range_pos = freq_pos = 0.0
            if ndim:
                for d in range(ndim):
                    vals = [o["vec"][d] for o in options]
                    lo, hi = min(vals), max(vals)
                    pos = (vec[d] - lo) / (hi - lo) if hi > lo else 0.5
                    extremeness += abs(2 * pos - 1) / ndim
                    range_pos += pos / ndim
                    rank = sum(1 for v in vals if v < vec[d])
                    freq_pos += (rank / max(1, len(vals) - 1)) / ndim \
                        if len(vals) > 1 else 0.5 / ndim
                    if any(v < vec[d] for v in vals) and \
                            any(v > vec[d] for v in vals):
                        flanked += 1.0 / ndim
            hard = sum((1.0 - (1.0 - 1.0 / math.sqrt(
                1.0 + dim_n.get(d, 0)))) * (vec[d] - means[d])
                for d in range(ndim))
            inter = 0.0
            pairs = 0
            for d in range(ndim):
                for e in range(d + 1, ndim):
                    inter += (vec[d] - means[d]) * (vec[e] - means[e])
                    pairs += 1
            if pairs:
                inter /= pairs
            compat = (vec[scale_dim] - means[scale_dim]
                      if 0 <= scale_dim < ndim else 0.0)
            prom = (vec[prominent] - means[prominent]
                    if prominent is not None else 0.0)
            feats[option["opt"]] = {
                "compat": compat, "prom": prom, "dom_out": dom_out,
                "dominated": dominated, "extremeness": extremeness,
                "flanked": flanked, "adv_mass": adv, "dis_mass": dis,
                "sim_max": max(sims) if sims else 0.0,
                "sim_mean": sum(sims) / len(sims) if sims else 0.0,
                "range_pos": range_pos, "freq_pos": freq_pos,
                "hard_joint": joint * hard, "hard_sep": (1 - joint) * hard,
                "inter": inter, "justify_dom": justify * dom_out,
                "justify_flanked": justify * flanked,
                "unc_dom": unc * dom_out,
                "unc_extreme": unc * extremeness,
                "unc_compat": unc * compat,
                "order_pos": idx / len(options) if options else 0.0,
            }
        return feats, unc

    def _scores(self, c, ctx, mode, options, scale_dim, joint, justify):
        weights, _, _, n_aw = self._attr_weights(c, ctx, mode)
        beta, n_bw = self._beta(c, ctx, mode)
        feats, unc = self._features(c, ctx, mode, options, scale_dim,
                                    joint, justify)
        scores = {}
        for option in options:
            score = sum(weights.get(d, 0.0) * v
                        for d, v in enumerate(option["vec"]))
            score += sum(beta.get(k, 0.0) * v
                         for k, v in feats[option["opt"]].items())
            scores[option["opt"]] = score
        return scores, feats, max(n_aw, n_bw), unc

    # -- episodes ------------------------------------------------------------------------------
    def open_episode(self, ctx, mode, options, scale_dim=-1, joint=1.0,
                     justify=0.0, link_id=0, owner_locked=False,
                     owner_opt=None, ts=0.0):
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO cpref_ep(ctx,ts,mode,scale_dim,joint,"
                "justify,link_id,owner_locked,owner_opt) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (ctx, ts, mode, scale_dim, joint, justify, link_id,
                 int(owner_locked), owner_opt))
            ep = cur.lastrowid
            for pos, option in enumerate(options):
                c.execute("INSERT INTO cpref_opt VALUES(?,?,?,?)",
                          (ep, option["opt"], json.dumps(option["vec"]),
                           pos))
            c.execute(
                "INSERT INTO cpref_ctx VALUES(?,1,0,?) "
                "ON CONFLICT(ctx) DO UPDATE SET n_ep=n_ep+1, "
                "n_owner_locked=n_owner_locked+?",
                (ctx, int(owner_locked), int(owner_locked)))
            feats, _ = self._features(c, ctx, mode, options, scale_dim,
                                      joint, justify)
            return {"ep": ep, "features": feats, "felt": False}

    def _episode(self, c, ep):
        row = c.execute("SELECT * FROM cpref_ep WHERE ep=?",
                        (ep,)).fetchone()
        if row is None:
            return None, []
        options = [{"opt": r["opt"], "vec": json.loads(r["vec"])}
                   for r in c.execute(
                       "SELECT * FROM cpref_opt WHERE ep=? ORDER BY pos",
                       (ep,)).fetchall()]
        return row, options

    def predict(self, ep):
        with self._lock, self._db() as c:
            row, options = self._episode(c, ep)
            if row is None:
                return {"ok": False}
            scores, feats, n, unc = self._scores(
                c, row["ctx"], row["mode"], options, row["scale_dim"],
                row["joint"], row["justify"])
            peak = max(scores.values()) if scores else 0.0
            exps = {k: math.exp(v - peak) for k, v in scores.items()}
            total = sum(exps.values()) or 1.0
            probs = {k: v / total for k, v in exps.items()}
            out = {"scores": scores, "probabilities": probs,
                   "abstain": n == 0, "evidence_n": n,
                   "uncertainty": unc, "felt": False,
                   "descriptive_only": True}
            if row["owner_locked"]:
                out["locked_outcome"] = row["owner_opt"]
            if len(options) == 2:
                out["pair_score"] = self._pair_score(
                    c, row["ctx"], options[0], options[1])
            return out

    def _pair_score(self, c, ctx, a, b):
        total = 0.0
        for d in range(min(len(a["vec"]), len(b["vec"]))):
            row = c.execute(
                "SELECT u, v FROM cpref_pw WHERE ctx=? AND dim=?",
                (ctx, d)).fetchone()
            if row is None:
                continue
            dim_row = c.execute(
                "SELECT n, m2 FROM cpref_dim WHERE ctx=? AND dim=?",
                (ctx, d)).fetchone()
            sd = (math.sqrt(dim_row["m2"] / dim_row["n"])
                  if dim_row and dim_row["n"] > 1 and dim_row["m2"] > 0
                  else 0.0)
            diff = a["vec"][d] - b["vec"][d]
            total += row["u"] * diff
            if sd > 0:
                total += row["v"] * math.tanh(diff / sd)
        return total

    def _update_attr(self, c, ctx, mode, dim, delta_w, n):
        # split update between base and mode delta
        for target_mode, frac in ((-1, 0.5), (mode, 0.5)):
            row = c.execute(
                "SELECT w FROM cpref_aw WHERE ctx=? AND mode=? AND dim=?",
                (ctx, target_mode, dim)).fetchone()
            w = (row["w"] if row else 0.0) + frac * delta_w
            w = max(-8.0, min(8.0, w))
            c.execute(
                "INSERT INTO cpref_aw VALUES(?,?,?,?,?) "
                "ON CONFLICT(ctx,mode,dim) DO UPDATE SET w=?, n=?",
                (ctx, target_mode, dim, w, n + 1, w, n + 1))

    def _update_beta(self, c, ctx, mode, feat, delta_w, n):
        row = c.execute(
            "SELECT w FROM cpref_bw WHERE ctx=? AND mode=? AND feat=?",
            (ctx, mode, feat)).fetchone()
        w = max(-8.0, min(8.0, (row["w"] if row else 0.0) + delta_w))
        c.execute(
            "INSERT INTO cpref_bw VALUES(?,?,?,?,?) "
            "ON CONFLICT(ctx,mode,feat) DO UPDATE SET w=?, n=?",
            (ctx, mode, feat, w, n + 1, w, n + 1))

    def close_episode(self, ep, chosen=None, vals=None, matched=None,
                      latency=None, conf_rep=None, ts=0.0):
        with self._lock, self._db() as c:
            row, options = self._episode(c, ep)
            if row is None or row["closed"]:
                return {"ok": False, "trained": False}
            c.execute("UPDATE cpref_ep SET closed=1 WHERE ep=?", (ep,))
            c.execute(
                "INSERT INTO cpref_out VALUES(?,?,?,?,?,?,?)",
                (ep, chosen, json.dumps(vals) if vals else None, matched,
                 latency, conf_rep, ts))
            if row["owner_locked"]:
                return {"ok": True, "trained": False, "felt": False}
            ctx, mode = row["ctx"], row["mode"]
            scores, feats, n, _ = self._scores(
                c, ctx, mode, options, row["scale_dim"], row["joint"],
                row["justify"])
            eta = 1.0 / math.sqrt(1.0 + n)
            if mode in (MODE_CHOICE, MODE_RANKING) and chosen is not None:
                peak = max(scores.values())
                exps = {k: math.exp(v - peak) for k, v in scores.items()}
                total = sum(exps.values())
                for option in options:
                    p = exps[option["opt"]] / total
                    y = 1.0 if option["opt"] == chosen else 0.0
                    err = y - p
                    norm = 1.0 + sum(v * v for v in option["vec"]) + sum(
                        v * v for v in feats[option["opt"]].values())
                    for d, v in enumerate(option["vec"]):
                        self._update_attr(c, ctx, mode, d,
                                          eta * err * v / norm * 4.0, n)
                    for key, v in feats[option["opt"]].items():
                        if v:
                            self._update_beta(c, ctx, mode, key,
                                              eta * err * v / norm * 4.0, n)
                # pairwise head + pair counts for binary sets
                if len(options) == 2:
                    a, b = options
                    outcome = 1.0 if chosen == a["opt"] else -1.0
                    self._train_pair_conn(c, ctx, a, b, outcome)
                    self._record_pair_conn(c, ctx, mode, a["opt"],
                                           b["opt"], outcome)
            elif vals:
                for option in options:
                    key = option["opt"]
                    target = vals.get(key, vals.get(str(key)))
                    if target is None:
                        continue
                    err = float(target) - scores[key]
                    norm = 1.0 + sum(v * v for v in option["vec"]) + sum(
                        v * v for v in feats[key].values())
                    for d, v in enumerate(option["vec"]):
                        self._update_attr(c, ctx, mode, d,
                                          eta * err * v / norm * 4.0, n)
                    for fkey, v in feats[key].items():
                        if v:
                            self._update_beta(c, ctx, mode, fkey,
                                              eta * err * v / norm * 4.0, n)
                if row["scale_dim"] >= 0:
                    first_val = next(iter(vals.values()))
                    c.execute(
                        "INSERT OR IGNORE INTO cpref_first VALUES"
                        "(?,?,?,?)",
                        (ctx, row["scale_dim"], float(first_val), ts))
            # dim exposure/dispersion and tradeoff counter
            for option in options:
                for d, v in enumerate(option["vec"]):
                    dim_row = c.execute(
                        "SELECT n, mean, m2 FROM cpref_dim WHERE ctx=? "
                        "AND dim=?", (ctx, d)).fetchone()
                    if dim_row is None:
                        c.execute("INSERT INTO cpref_dim VALUES"
                                  "(?,?,1,?,0)", (ctx, d, v))
                    else:
                        nn = dim_row["n"] + 1
                        delta = v - dim_row["mean"]
                        mean = dim_row["mean"] + delta / nn
                        m2 = dim_row["m2"] + delta * (v - mean)
                        c.execute(
                            "UPDATE cpref_dim SET n=?, mean=?, m2=? "
                            "WHERE ctx=? AND dim=?",
                            (nn, mean, m2, ctx, d))
            if len(options) >= 2:
                ordered = sorted(options, key=lambda o: -scores[o["opt"]])
                top, second = ordered[0]["vec"], ordered[1]["vec"]
                dominates = all(top[d] >= second[d]
                                for d in range(len(top))) or all(
                                    second[d] >= top[d]
                                    for d in range(len(top)))
                if not dominates:
                    c.execute(
                        "UPDATE cpref_ctx SET n_tradeoff=n_tradeoff+1 "
                        "WHERE ctx=?", (ctx,))
            return {"ok": True, "trained": True, "felt": False}

    def _train_pair_conn(self, c, ctx, a, b, outcome):
        pred = self._pair_score(c, ctx, a, b)
        err = outcome - math.tanh(pred)
        for d in range(min(len(a["vec"]), len(b["vec"]))):
            row = c.execute(
                "SELECT u, v, n FROM cpref_pw WHERE ctx=? AND dim=?",
                (ctx, d)).fetchone()
            u, v, n = (row["u"], row["v"], row["n"]) if row else (0, 0, 0)
            diff = a["vec"][d] - b["vec"][d]
            eta = 1.0 / math.sqrt(1.0 + n)
            u = max(-8.0, min(8.0, u + eta * err * diff))
            v = max(-8.0, min(8.0, v + eta * err * math.tanh(diff)))
            c.execute(
                "INSERT INTO cpref_pw VALUES(?,?,?,?,?) "
                "ON CONFLICT(ctx,dim) DO UPDATE SET u=?, v=?, n=?",
                (ctx, d, u, v, n + 1, u, v, n + 1))

    def _record_pair_conn(self, c, ctx, mode, a, b, outcome):
        lo, hi = min(a, b), max(a, b)
        wins_lo = wins_hi = ties = 0
        if outcome == 0:
            ties = 1
        elif (outcome > 0 and a == lo) or (outcome < 0 and b == lo):
            wins_lo = 1
        else:
            wins_hi = 1
        c.execute(
            "INSERT INTO cpref_pair VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(ctx,mode,lo,hi) DO UPDATE SET "
            "wins_lo=wins_lo+?, wins_hi=wins_hi+?, ties=ties+?",
            (ctx, mode, lo, hi, wins_lo, wins_hi, ties, wins_lo,
             wins_hi, ties))

    def record_pairwise(self, ctx, mode, a, b, outcome, owner_locked=False):
        if owner_locked:
            return {"ok": True, "trained": False}
        with self._lock, self._db() as c:
            self._record_pair_conn(c, ctx, mode, a, b, outcome)
        return {"ok": True, "trained": True}

    # -- audits ------------------------------------------------------------------------------
    def invariance_audit(self, ctx, options, scale_dim=-1, justify=0.0):
        with self._lock, self._db() as c:
            variants = {}
            for mode in range(5):
                scores, _, n, _ = self._scores(c, ctx, mode, options,
                                               scale_dim, 1.0, justify)
                variants[f"mode_{mode}"] = scores
            scores, _, _, _ = self._scores(c, ctx, MODE_CHOICE, options,
                                           scale_dim, 0.0, justify)
            variants["separate"] = scores
            leave_one_out = {}
            if len(options) >= 3:
                for option in options:
                    rest = [o for o in options if o["opt"] != option["opt"]]
                    scores, _, _, _ = self._scores(
                        c, ctx, MODE_CHOICE, rest, scale_dim, 1.0, justify)
                    leave_one_out[f"without_{option['opt']}"] = scores
            cold = {o["opt"]: 0.0 for o in options}
            orderings = {}
            for name, scores in variants.items():
                orderings[name] = sorted(scores, key=lambda k: -scores[k])
            reversal = len({tuple(v) for v in orderings.values()}) > 1
            return {"variants": variants, "orderings": orderings,
                    "leave_one_out": leave_one_out, "cold_baseline": cold,
                    "reversal_present": reversal, "felt": False,
                    "descriptive_only": True, "set_design_api": False}

    def reversal_audit(self, link_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT ep, mode FROM cpref_ep WHERE link_id=? AND "
                "owner_locked=0", (link_id,)).fetchall()
            orderings = {}
            for row in rows:
                _, options = self._episode(c, row["ep"])
                ep_row = c.execute(
                    "SELECT * FROM cpref_ep WHERE ep=?",
                    (row["ep"],)).fetchone()
                scores, _, _, _ = self._scores(
                    c, ep_row["ctx"], row["mode"], options,
                    ep_row["scale_dim"], ep_row["joint"],
                    ep_row["justify"])
                orderings[row["mode"]] = sorted(
                    scores, key=lambda k: -scores[k])
            flips = 0
            pairs = 0
            modes = list(orderings)
            for i in range(len(modes)):
                for j in range(i + 1, len(modes)):
                    pairs += 1
                    if orderings[modes[i]] != orderings[modes[j]]:
                        flips += 1
            return {"orderings": orderings, "flip_rate": (
                flips / pairs if pairs else None),
                "reversal_present": flips > 0, "felt": False}

    def cycle_audit(self, ctx, mode):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT * FROM cpref_pair WHERE ctx=? AND mode=?",
                (ctx, mode)).fetchall()
            beats = {}
            margins = {}
            nodes = set()
            for row in rows:
                nodes.add(row["lo"])
                nodes.add(row["hi"])
                if row["wins_lo"] > row["wins_hi"]:
                    beats[(row["lo"], row["hi"])] = True
                    margins[(row["lo"], row["hi"])] = (
                        row["wins_lo"] - row["wins_hi"])
                elif row["wins_hi"] > row["wins_lo"]:
                    beats[(row["hi"], row["lo"])] = True
                    margins[(row["hi"], row["lo"])] = (
                        row["wins_hi"] - row["wins_lo"])
            cycles = []
            nodes = sorted(nodes)
            for i, a in enumerate(nodes):
                for b in nodes[i + 1:]:
                    for d in nodes:
                        if d in (a, b):
                            continue
                        if beats.get((a, b)) and beats.get((b, d)) \
                                and beats.get((d, a)):
                            cycles.append({
                                "cycle": [a, b, d],
                                "strength": min(margins[(a, b)],
                                                margins[(b, d)],
                                                margins[(d, a)])})
            return {"cycles": cycles, "count": len(cycles),
                    "felt": False}

    def stats(self):
        with self._lock, self._db() as c:
            by_mode = {r["mode"]: r["n"] for r in c.execute(
                "SELECT mode, COUNT(*) n FROM cpref_ep GROUP BY mode"
            ).fetchall()}
            ctx_rows = c.execute("SELECT * FROM cpref_ctx").fetchall()
            return {"episodes_by_mode": by_mode,
                    "contexts": {r["ctx"]: {
                        "n_ep": r["n_ep"], "n_tradeoff": r["n_tradeoff"],
                        "n_owner_locked": r["n_owner_locked"]}
                        for r in ctx_rows},
                    "descriptive_only": True, "set_design_api": False,
                    "felt_preference_claimed": False, "felt": False,
                    "owner_gate": True}
