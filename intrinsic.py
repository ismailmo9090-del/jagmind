"""Intrinsic motivation / overjustification / SDT dynamics.

Functional analogue: per-activity latent interest learned from free-choice
episodes (behaviour after reward removal is the readout, not self-report);
expected tangible contingent rewards shift attribution external
(undermining, proportional to interest^2 — nothing to undermine when
interest is low, so the same reward flips sign by interest level);
informational/competence signals enhance; performance-contingency is
sign-ambiguous and discounted by informational framing, reflecting the
contested literature. Transient break-debt (post-incentive dip, decays
with rest) is separate from lasting interest loss (no auto-recovery).
Need satisfaction and frustration are separate traces that can co-occur.
Regulation is a learned mixture (external/introjected/identified/
integrated/intrinsic), interest phases are derived soft scores.
Controlling-vs-informational framing is learned per source. Opaque IDs,
numeric inputs; never claims felt enjoyment.
"""
import math, sqlite3, threading

def _c(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class IntrinsicMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS intr_act(act TEXT PRIMARY KEY,
              interest REAL DEFAULT 0, externality REAL DEFAULT 0,
              competence REAL DEFAULT 0, aut_sat REAL DEFAULT 0,
              aut_frust REAL DEFAULT 0, comp_sat REAL DEFAULT 0,
              comp_frust REAL DEFAULT 0, rel_sat REAL DEFAULT 0,
              rel_frust REAL DEFAULT 0, stored REAL DEFAULT 0,
              value_ema REAL DEFAULT 0, self_init REAL DEFAULT 0,
              novelty_ema REAL DEFAULT 0, eng_ema REAL DEFAULT 0,
              break_debt REAL DEFAULT 0, reward_scale REAL DEFAULT 1,
              reg_ext REAL DEFAULT 0, reg_introj REAL DEFAULT 0,
              reg_ident REAL DEFAULT 0, reg_integ REAL DEFAULT 0,
              reg_intr REAL DEFAULT 0, n INTEGER DEFAULT 0,
              free_n INTEGER DEFAULT 0, pend_feat REAL DEFAULT 0,
              pend_info REAL DEFAULT 0, pend_pred REAL DEFAULT -1);
            CREATE TABLE IF NOT EXISTS intr_ctx(source TEXT PRIMARY KEY,
              ctrl REAL DEFAULT 0, info REAL DEFAULT 0, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS intr_state(id INTEGER PRIMARY KEY
              CHECK(id=1), w_under REAL DEFAULT 0.35, w_info REAL DEFAULT 0.25,
              events INTEGER DEFAULT 0);
            INSERT OR IGNORE INTO intr_state(id) VALUES(1);""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _act(self, db, act):
        db.execute("INSERT OR IGNORE INTO intr_act(act) VALUES(?)", (act,))
        return dict(db.execute("SELECT * FROM intr_act WHERE act=?",
                               (act,)).fetchone())

    def _save(self, db, a):
        cols = [k for k in a if k != "act"]
        db.execute(f"UPDATE intr_act SET {','.join(k + '=?' for k in cols)} "
                   "WHERE act=?", [a[k] for k in cols] + [a["act"]])

    def _bid(self, a):
        return _c(a["interest"] * (1 - 0.45 * a["externality"])
                  + 0.15 * a["competence"] * a["interest"]
                  - 0.30 * a["break_debt"]
                  + 0.10 * a["aut_sat"] - 0.18 * a["aut_frust"], -1, 1)

    def observe(self, act, source=None, voluntary=0, engagement=0.0,
                quality=0.0, effort=0.0, reward_mag=0.0, expected=0.0,
                tangible=0.0, task_cont=0.0, perf_cont=0.0, controlling=0.0,
                informational=0.0, autonomy_support=0.0,
                competence_feedback=0.0, relatedness=0.0, pressure=0.0,
                value=0.0, identity_fit=0.0, novelty=0.0,
                self_initiated=0.0, knowledge_gain=0.0):
        with self.lock, self._db() as db:
            a = self._act(db, act)
            st = dict(db.execute("SELECT * FROM intr_state WHERE id=1").fetchone())
            ctrl, info = float(controlling), float(informational)
            if source is not None:
                db.execute("INSERT OR IGNORE INTO intr_ctx(source) VALUES(?)",
                           (source,))
                cx = dict(db.execute("SELECT * FROM intr_ctx WHERE source=?",
                                     (source,)).fetchone())
                if cx["n"]:
                    ctrl = _c(0.65 * ctrl + 0.35 * cx["ctrl"])
                    info = _c(0.65 * info + 0.35 * cx["info"])
                cx["ctrl"] += 0.25 * (controlling - cx["ctrl"])
                cx["info"] += 0.25 * (informational - cx["info"])
                cx["n"] += 1
                db.execute("UPDATE intr_ctx SET ctrl=?,info=?,n=? WHERE source=?",
                           (cx["ctrl"], cx["info"], cx["n"], source))
            free = voluntary and reward_mag <= 0
            if free and a["pend_pred"] >= 0:
                err = engagement - a["pend_pred"]
                st["w_under"] = _c(st["w_under"] - 0.05 * err * a["pend_feat"],
                                   0.02, 0.8)
                st["w_info"] = _c(st["w_info"] + 0.05 * err * a["pend_info"],
                                  0.02, 0.8)
                a["pend_pred"] = -1
            salience = math.tanh(reward_mag / max(0.2, a["reward_scale"])) \
                if reward_mag > 0 else 0.0
            feature = (expected * tangible * salience * ctrl
                       * (task_cont + 0.5 * perf_cont * (1 - info))
                       * (1 - 0.6 * autonomy_support)) if reward_mag > 0 else 0.0
            if reward_mag > 0:
                a["pend_feat"], a["pend_pred"] = feature, self._bid(a)
                a["pend_info"] = info * max(0.0, competence_feedback)
                a["reward_scale"] = 0.8 * a["reward_scale"] + 0.2 * reward_mag
                a["interest"] -= st["w_under"] * feature * a["interest"] ** 2
                a["interest"] += 0.06 * engagement * quality * (1 - a["interest"])
                a["externality"] += 0.30 * feature * (1 - a["externality"])
                a["break_debt"] = _c(a["break_debt"] + 0.25 * effort)
            elif free:
                target = engagement * (0.4 + 0.6 * quality)
                a["interest"] += 0.25 * (target - a["interest"])
                a["externality"] *= 0.85; a["free_n"] += 1
            else:
                a["interest"] += 0.06 * engagement * quality * (1 - a["interest"])
            if competence_feedback:
                fb = max(-1.0, min(1.0, competence_feedback))
                a["competence"] += 0.2 * ((0.5 + 0.5 * fb) - a["competence"])
                a["interest"] += (st["w_info"] * info * max(0.0, fb)
                                  * (0.3 + 0.7 * perf_cont) * (1 - a["interest"]))
                a["interest"] -= 0.15 * max(0.0, -fb) * (0.5 + 0.5 * ctrl) \
                    * a["interest"]
                a["comp_sat"] += 0.2 * (max(0.0, fb) - a["comp_sat"])
                a["comp_frust"] += 0.2 * (max(0.0, -fb) - a["comp_frust"])
            if controlling or autonomy_support:
                a["aut_sat"] += 0.2 * (autonomy_support - a["aut_sat"])
                a["aut_frust"] += 0.2 * (ctrl - a["aut_frust"])
            if relatedness:
                a["rel_sat"] += 0.2 * (max(0.0, relatedness) - a["rel_sat"])
                a["rel_frust"] += 0.2 * (max(0.0, -relatedness) - a["rel_frust"])
            a["externality"] *= (1 - 0.3 * autonomy_support)
            for k, v in (("stored", knowledge_gain), ("value_ema", value),
                         ("self_init", self_initiated),
                         ("novelty_ema", novelty), ("eng_ema", engagement)):
                a[k] += 0.2 * (v - a[k])
            cues = dict(reg_ext=expected * tangible * max(task_cont, perf_cont),
                        reg_introj=pressure, reg_ident=value,
                        reg_integ=identity_fit,
                        reg_intr=(quality if voluntary else 0.0))
            tot = sum(cues.values())
            if tot > 0:
                for k, v in cues.items():
                    a[k] += 0.25 * (v / tot - a[k])
            a["interest"] = _c(a["interest"]); a["n"] += 1
            self._save(db, a)
            st["events"] += 1
            db.execute("UPDATE intr_state SET w_under=?,w_info=?,events=? "
                       "WHERE id=1", (st["w_under"], st["w_info"], st["events"]))
            return self._report(a)

    def tick(self, act, rest=1.0):
        with self.lock, self._db() as db:
            a = self._act(db, act)
            a["break_debt"] *= 0.35 ** rest
            self._save(db, a)
            return self._report(a)

    def _report(self, a):
        regs = {k[4:]: a[k] for k in ("reg_ext", "reg_introj", "reg_ident",
                                      "reg_integ", "reg_intr")}
        tot = sum(regs.values()) or 1.0
        phases = {
            "triggered": a["novelty_ema"] * (1 - a["stored"]) * (1 - a["self_init"]),
            "maintained": a["eng_ema"] * (1 - a["self_init"])
                          * (0.5 + 0.5 * a["stored"]),
            "emerging": a["self_init"] * (0.4 + 0.6 * a["value_ema"])
                        * (1 - 0.7 * a["stored"]),
            "well_developed": a["self_init"] * a["stored"]
                              * (0.5 + 0.5 * a["value_ema"]) * a["interest"]}
        return dict(
            interest=round(a["interest"], 4),
            externality=round(a["externality"], 4),
            competence=round(a["competence"], 4),
            intrinsic_bid=round(self._bid(a), 4),
            break_debt=round(a["break_debt"], 4),
            autonomous_share=round(
                (regs["ident"] + regs["integ"] + regs["intr"]) / tot, 4),
            regulation={k: round(v / tot, 4) for k, v in regs.items()},
            needs={k: round(a[k], 4) for k in
                   ("aut_sat", "aut_frust", "comp_sat", "comp_frust",
                    "rel_sat", "rel_frust")},
            phase=max(phases, key=phases.get),
            phase_scores={k: round(v, 4) for k, v in phases.items()})

    def bid(self, act, reward_offered=0.0, expected=0.0):
        with self.lock, self._db() as db:
            a = self._act(db, act)
        r = self._report(a)
        ext = 0.4 * math.tanh(reward_offered / max(0.2, a["reward_scale"])) \
            * expected
        r["total_bid"] = round(r["intrinsic_bid"] + ext, 4)
        return r

    def stats(self):
        with self.lock, self._db() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM intr_act")]
            st = dict(db.execute("SELECT * FROM intr_state WHERE id=1").fetchone())
        return dict(activities=len(rows), events=st["events"],
                    w_under=round(st["w_under"], 4),
                    w_info=round(st["w_info"], 4),
                    mean_interest=round(
                        sum(r["interest"] for r in rows) / len(rows), 4)
                        if rows else 0.0,
                    mean_externality=round(
                        sum(r["externality"] for r in rows) / len(rows), 4)
                        if rows else 0.0)
