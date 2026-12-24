"""Information foraging / attention economy (functional analogue only).
Currency: valuable-information yield per unit attention-time. Patches,
item types and cue dimensions are opaque IDs / numeric features.
Scent and utility weights are zero-start, learned from lived outcomes
only. Novelty/uncertainty bonuses are capped and never counted as
realised yield, so checking itself cannot teach that checking paid.
Guardrails are structural: a precommitted budget the hot state cannot
raise, friction escalating per dry check, cooldown after dry+negative
streaks, and avoidance debt so ostrich behaviour cannot indefinitely
starve high-stakes information.
"""
import math, sqlite3, threading, time


class ForageMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS forage_patch(pid TEXT PRIMARY KEY,
              travel REAL DEFAULT 1, visits INT DEFAULT 0, cum_yield REAL DEFAULT 0,
              cum_time REAL DEFAULT 0, marginal REAL, zero_streak INT DEFAULT 0,
              valence_ema REAL DEFAULT 0, var_ema REAL DEFAULT 0,
              last_yield_ts REAL, cooldown_until REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS forage_type(tid TEXT PRIMARY KEY,
              n INT DEFAULT 0, cum_gap REAL DEFAULT 0, mean_yield REAL DEFAULT 0,
              mean_handling REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS forage_scent(dim TEXT PRIMARY KEY, w REAL, n INT);
            CREATE TABLE IF NOT EXISTS forage_meta(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS forage_event(id INTEGER PRIMARY KEY
              AUTOINCREMENT, pid TEXT, amount REAL, handling REAL, valence REAL, ts REAL);""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _meta(self, k, default=0.0):
        with self._db() as db:
            r = db.execute("SELECT v FROM forage_meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else default

    def _set(self, k, v):
        with self._db() as db:
            db.execute("INSERT INTO forage_meta VALUES(?,?) ON CONFLICT(k) "
                       "DO UPDATE SET v=excluded.v", (k, v))

    def register_patch(self, pid, travel=1.0):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO forage_patch(pid,travel) VALUES(?,?) "
                       "ON CONFLICT(pid) DO UPDATE SET travel=excluded.travel",
                       (pid, travel))

    def _patch(self, pid):
        with self._db() as db:
            return db.execute("SELECT * FROM forage_patch WHERE pid=?",
                              (pid,)).fetchone()

    def background_rate(self, exclude=None, own_fallback=True):
        with self._db() as db:
            rows = db.execute("SELECT * FROM forage_patch WHERE visits>0").fetchall()
        alt = [r for r in rows if r["pid"] != exclude]
        if not alt:
            if not own_fallback: return 0.0
            alt = rows
        t = sum(r["cum_time"] + r["travel"] for r in alt)
        return sum(r["cum_yield"] for r in alt) / t if t > 0 else 0.0

    def should_leave(self, pid, now=None):
        now = time.time() if now is None else now
        p = self._patch(pid)
        if not p or p["marginal"] is None:
            return {"leave": False, "reason": "no_history"}
        bg, gut = self.background_rate(exclude=pid), self._meta("gut", -1)
        dry = (p["last_yield_ts"] is not None and gut > 0
               and now - p["last_yield_ts"] > gut)
        return {"leave": bool(p["marginal"] < bg or dry),
                "giving_up": bool(dry),
                "marginal": round(p["marginal"], 4),
                "background": round(bg, 4)}

    def scent(self, cues):
        if not cues: return 0.0
        with self._db() as db:
            w = {r[0]: r[1] for r in db.execute("SELECT dim,w FROM forage_scent")}
        return sum(w.get(str(d), 0.0) * x for d, x in cues.items())

    def _learn_scent(self, cues, amount):
        if not cues: return
        err = amount - self.scent(cues)
        with self.lock, self._db() as db:
            for d, x in cues.items():
                db.execute("INSERT INTO forage_scent VALUES(?,?,1) ON CONFLICT(dim) "
                           "DO UPDATE SET w=w+?,n=n+1",
                           (str(d), .08 * err * x, .08 * err * x))

    def record_yield(self, pid, amount, handling=1.0, cues=None, valence=0.0,
                     now=None):
        now = time.time() if now is None else now
        if not self._patch(pid): self.register_patch(pid)
        p, rate = self._patch(pid), amount / max(handling, 1e-9)
        marginal = rate if p["marginal"] is None else .6 * p["marginal"] + .4 * rate
        streak = p["zero_streak"] + 1 if amount <= 1e-9 else 0
        vema = .7 * p["valence_ema"] + .3 * valence
        var = .8 * p["var_ema"] + .2 * (amount - marginal) ** 2
        cool = now + 5 * streak if streak >= 3 and vema < 0 else p["cooldown_until"]
        if cool > p["cooldown_until"]:
            # arm the cool-state gate immediately, not only when decide()
            # first hits the cooldown (closes the hot-raise window)
            self._set("cool_until", cool)
        if amount > 0 and p["last_yield_ts"] is not None:
            gap, gut = now - p["last_yield_ts"], self._meta("gut", -1)
            self._set("gut", 2 * gap if gut < 0 else gut + .1 * (2 * gap - gut))
        with self.lock, self._db() as db:
            db.execute("""UPDATE forage_patch SET visits=visits+1,cum_yield=cum_yield+?,
              cum_time=cum_time+?,marginal=?,zero_streak=?,valence_ema=?,var_ema=?,
              cooldown_until=?,last_yield_ts=CASE WHEN ?>0 THEN ? ELSE last_yield_ts END
              WHERE pid=?""", (amount, handling, marginal, streak, vema, var, cool,
                               amount, now, pid))
            db.execute("INSERT INTO forage_event(pid,amount,handling,valence,ts) "
                       "VALUES(?,?,?,?,?)", (pid, amount, handling, valence, now))
        self._learn_scent(cues, amount)
        asp = self._meta("aspiration")
        self._set("aspiration", asp + (.15 if rate > asp else .05) * (rate - asp))
        if self._meta("budget", -1) >= 0:
            self._set("budget", max(0.0, self._meta("budget") - handling))
        return {"marginal": round(marginal, 4), "zero_streak": streak,
                "cooldown_until": cool}

    def observe_type(self, tid, amount, handling, encounter_gap):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM forage_type WHERE tid=?", (tid,)).fetchone()
            n = (r["n"] + 1) if r else 1
            my = amount if not r else r["mean_yield"] + (amount - r["mean_yield"]) / n
            mh = handling if not r else r["mean_handling"] + (handling - r["mean_handling"]) / n
            db.execute("INSERT INTO forage_type VALUES(?,?,?,?,?) ON CONFLICT(tid) DO "
                       "UPDATE SET n=?,cum_gap=cum_gap+?,mean_yield=?,mean_handling=?",
                       (tid, n, encounter_gap, my, mh, n, encounter_gap, my, mh))

    def diet(self):
        with self._db() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM forage_type WHERE n>0")]
        for r in rows:
            r["lambda"] = r["n"] / r["cum_gap"] if r["cum_gap"] > 0 else 0.0
            r["profit"] = r["mean_yield"] / max(r["mean_handling"], 1e-9)
        rows.sort(key=lambda r: -r["profit"])
        included, num, den = [], 0.0, 1.0
        for r in rows:
            if r["profit"] > (num / den if included else 0.0):
                included.append(r["tid"])
                num += r["lambda"] * r["mean_yield"]
                den += r["lambda"] * r["mean_handling"]
        return {"included": included, "rate": round(num / den, 4),
                "excluded": [r["tid"] for r in rows if r["tid"] not in included]}

    def seek_value(self, instrumental, hedonic, cognitive, novelty_amt=0.0):
        return (instrumental + self._meta("w_hed") * hedonic
                + self._meta("w_cog") * cognitive
                + self._meta("w_nov") * novelty_amt)

    def record_outcome(self, instrumental, hedonic, cognitive, novelty_amt,
                       downstream):
        err = downstream - self.seek_value(instrumental, hedonic, cognitive,
                                           novelty_amt)
        for k, x in (("w_hed", hedonic), ("w_cog", cognitive),
                     ("w_nov", novelty_amt)):
            self._set(k, self._meta(k) + .05 * err * x)
        return {k: round(self._meta(k), 3) for k in ("w_hed", "w_cog", "w_nov")}

    def novelty(self, pid):
        p = self._patch(pid)
        return 1.0 / math.sqrt(1 + (p["visits"] if p else 0))

    def novelty_bonus(self, pid, reducibility=1.0):
        raw = self._meta("w_nov") * self.novelty(pid) * reducibility
        cap = .5 * max(self.background_rate(exclude=pid, own_fallback=False), .1)
        return max(-cap, min(cap, raw))

    def accept_item(self, rate):
        return rate >= self._meta("aspiration")

    def enrich(self, pid, cost, travel_reduction, future_entries):
        saving = travel_reduction * future_entries * self.background_rate()
        if saving <= cost or not self._patch(pid):
            return {"enriched": False, "expected_saving": round(saving, 4)}
        with self.lock, self._db() as db:
            db.execute("UPDATE forage_patch SET travel=max(0,travel-?) WHERE pid=?",
                       (travel_reduction, pid))
        return {"enriched": True, "expected_saving": round(saving, 4)}

    def set_budget(self, units, now=None, cool=False, debt_cap=None):
        now = time.time() if now is None else now
        cur = self._meta("budget", -1)
        if cur >= 0 and units > cur and not (cool and now >= self._meta("cool_until")):
            return False
        self._set("budget", units)
        if debt_cap is not None: self._set("debt_cap", debt_cap)
        return True

    def decide(self, pid, cues=None, instrumental=0.0, hedonic=0.0,
               cognitive=0.0, cost=1.0, reducibility=1.0, now=None):
        now = time.time() if now is None else now
        if not self._patch(pid): self.register_patch(pid)
        p, budget = self._patch(pid), self._meta("budget", -1)
        if budget == 0:
            return {"action": "stop", "reason": "budget_exhausted"}
        if now < p["cooldown_until"]:
            self._set("cool_until", p["cooldown_until"])
            return {"action": "stop", "reason": "cooldown",
                    "until": p["cooldown_until"]}
        opp = self.background_rate(exclude=pid, own_fallback=False)
        friction = p["zero_streak"] * cost * max(opp, .1)
        value = (self.scent(cues) + instrumental + self._meta("w_hed") * hedonic
                 + self._meta("w_cog") * cognitive
                 + self.novelty_bonus(pid, reducibility)
                 - cost * opp - friction)
        risk = min(1.0, math.sqrt(p["var_ema"]) * p["zero_streak"] / 3)
        out = {"value": round(value, 4), "opportunity_rate": round(opp, 4),
               "friction": round(friction, 4),
               "compulsion_risk": round(risk, 4)}
        if value > 0:
            return {**out, "action": "seek"}
        if instrumental > 0:
            debt = self._meta("avoid_debt") + instrumental
            if debt >= self._meta("debt_cap", 3.0):
                self._set("avoid_debt", 0.0)
                return {**out, "action": "seek_bounded",
                        "reason": "avoidance_debt"}
            self._set("avoid_debt", debt)
        return {**out, "action": "avoid" if instrumental > 0 else "leave"}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM forage_patch").fetchone()[0]
            ev = db.execute("SELECT COUNT(*) FROM forage_event").fetchone()[0]
        return {"patches": n, "events": ev, "diet": self.diet(),
                "background_rate": round(self.background_rate(), 4),
                "aspiration": round(self._meta("aspiration"), 4),
                "budget_remaining": self._meta("budget", -1),
                "avoidance_debt": round(self._meta("avoid_debt"), 4),
                **{k: round(self._meta(k), 3)
                   for k in ("w_hed", "w_cog", "w_nov")}}
