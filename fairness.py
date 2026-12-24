"""Fairness, reciprocity, cooperation (round 64).

Numeric exchanges: who gave what, expected what, alternatives,
witnesses, what happened next. Disadvantageous vs advantageous
inequity sensitivities learned independently from equal neutral
priors -- asymmetry emerges only if lived outcomes justify it
(Fehr-Schmidt form, developmental split). Reference share learned
per context, shifted by entitlement/contribution; intention
(control x kindness vs foregone alternative) separate from
outcome gap, unknown when alternatives unknown. Direct ledger
per partner decayed; indirect image vs standing (refusing a
low-standing recipient damages standing less). Conditional
cooperation expectation per context with restart reset.
Costly punishment learned from whether sanctioning improved
behaviour net of cost, gated by real shortfall (antisocial
punishment guard), others punishing lowers marginal need
(second-order free riding). Partner choice (exit, intention-
weighted) vs partner control (punish, harm-weighted) compared
continuously. Functional analogue only.
"""
import math, sqlite3, threading, time


def _clamp(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


def _sig(x):
    return 1.0 / (1.0 + math.exp(-_clamp(x, -30, 30)))


class FairnessMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS fr_state(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS fr_partner(
              partner TEXT PRIMARY KEY, direct REAL DEFAULT 0,
              direct_n INT DEFAULT 0, image REAL DEFAULT 0,
              image_n INT DEFAULT 0, standing REAL DEFAULT 0,
              standing_n INT DEFAULT 0, sanctions INT DEFAULT 0,
              exits INT DEFAULT 0, last REAL);
            CREATE TABLE IF NOT EXISTS fr_context(
              context TEXT PRIMARY KEY, ref_share REAL, expect_other REAL,
              n INT DEFAULT 0, last REAL);
            CREATE TABLE IF NOT EXISTS fr_event(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT,
              partner TEXT, context TEXT, x REAL, y REAL, z REAL,
              outcome REAL);
            """)
            for k, v in dict(w_dis=.1, w_adv=.1, w_intent=.1, w_direct=.1,
                             w_image=.1, w_standing=.1, match=.5,
                             punish_eff=0., exit_eff=0., repair_eff=0.,
                             global_ref=.5, global_expect=.5,
                             lr=.08).items():
                db.execute("INSERT OR IGNORE INTO fr_state VALUES(?,?)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _get(self, db, k):
        return db.execute("SELECT v FROM fr_state WHERE k=?",
                          (k,)).fetchone()[0]

    def _set(self, db, k, v):
        db.execute("INSERT OR REPLACE INTO fr_state VALUES(?,?)",
                   (k, float(v)))

    def _learn(self, db, k, pred, target, feature):
        if feature:
            self._set(db, k, self._get(db, k)
                      + self._get(db, "lr") * (target - pred) * feature)

    def _partner(self, db, p):
        db.execute("INSERT OR IGNORE INTO fr_partner(partner) VALUES(?)",
                   (p,))
        return db.execute("SELECT * FROM fr_partner WHERE partner=?",
                          (p,)).fetchone()

    def _context(self, db, c):
        db.execute("INSERT OR IGNORE INTO fr_context VALUES(?,?,?,0,NULL)",
                   (c, self._get(db, "global_ref"),
                    self._get(db, "global_expect")))
        return db.execute("SELECT * FROM fr_context WHERE context=?",
                          (c,)).fetchone()

    def begin_context(self, context):
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO fr_context "
                       "VALUES(?,?,?,0,?)",
                       (context, self._get(db, "global_ref"),
                        self._get(db, "global_expect"), time.time()))

    def _features(self, db, context, self_gain, other_gain, self_input=0.,
                  other_input=0., alt_self=None, alt_other=None,
                  control=0.):
        total = max(1e-9, abs(self_gain) + abs(other_gain))
        share = self_gain / total
        ref = self._context(db, context)["ref_share"]
        if self_input + other_input > 0:
            entitled = self_input / (self_input + other_input)
            ref = .5 * ref + .5 * entitled
        dev = share - ref
        dis, adv = max(-dev, 0.), max(dev, 0.)
        unkind = 0.
        if alt_self is not None and alt_other is not None:
            unkind = (_clamp((alt_self - self_gain) / total)
                      * _clamp(control, 0, 1))
        return share, ref, dis, adv, max(unkind, 0.), max(-unkind, 0.)

    def assess(self, context, self_gain, other_gain, **kw):
        with self._db() as db:
            share, ref, dis, adv, unkind, kind = self._features(
                db, context, self_gain, other_gain, **kw)
            distress = (self._get(db, "w_dis") * dis
                        + self._get(db, "w_adv") * adv
                        + self._get(db, "w_intent") * unkind)
        return dict(share=share, reference=ref, disadvantage=dis,
                    advantage=adv, unkindness=unkind, kindness=kind,
                    distress=distress)

    def observe_allocation(self, context, partner, self_gain, other_gain,
                           outcome, other_contribution=None, **kw):
        with self.lock, self._db() as db:
            share, ref, dis, adv, unkind, kind = self._features(
                db, context, self_gain, other_gain, **kw)
            distress = (self._get(db, "w_dis") * dis
                        + self._get(db, "w_adv") * adv
                        + self._get(db, "w_intent") * unkind)
            target = max(0., -outcome)
            self._learn(db, "w_dis", distress, target, dis)
            self._learn(db, "w_adv", distress, target, adv)
            self._learn(db, "w_intent", distress, target, unkind)
            ctx = self._context(db, context)
            n = ctx["n"] + 1
            step = 1.0 / n
            # reference adapts slowly: repeated disadvantage must not
            # silently normalise into the reference itself
            new_ref = ctx["ref_share"] + 0.01 * (share - ctx["ref_share"])
            expect = ctx["expect_other"]
            if other_contribution is not None:
                pred = self._get(db, "match") * other_contribution
                self._learn(db, "match", pred, max(0., outcome),
                            other_contribution)
                expect += step * (other_contribution - expect)
                self._set(db, "global_expect",
                          .98 * self._get(db, "global_expect")
                          + .02 * other_contribution)
            db.execute("UPDATE fr_context SET ref_share=?,expect_other=?,"
                       "n=?,last=? WHERE context=?",
                       (new_ref, expect, n, time.time(), context))
            self._set(db, "global_ref",
                      .98 * self._get(db, "global_ref") + .02 * share)
            db.execute("INSERT INTO fr_event(ts,kind,partner,context,x,y,z,"
                       "outcome) VALUES(?,?,?,?,?,?,?,?)",
                       (time.time(), "allocation", partner, context,
                        dis, adv, unkind, outcome))
            return dict(share=share, reference=ref, disadvantage=dis,
                        advantage=adv, unkindness=unkind, kindness=kind,
                        distress=distress)

    def observe_exchange(self, partner, gave, received, witnessed=False,
                         recipient_standing=None, third_party=False):
        with self.lock, self._db() as db:
            p = self._partner(db, partner)
            now = time.time()
            decay = math.exp(-max(0., now - (p["last"] or now)) / 86400.0)
            if third_party:
                help_sign = _clamp(gave - received)
                image = p["image"] * decay + help_sign
                rs = (0. if recipient_standing is None
                      else _clamp(recipient_standing))
                if help_sign >= 0:
                    delta = help_sign * ((0.5 + 0.5 * max(rs, 0.)) + .5)
                else:
                    delta = help_sign * (0.5 + 0.5 * max(rs, 0.))
                db.execute("UPDATE fr_partner SET image=?,"
                           "image_n=image_n+1,standing=?,"
                           "standing_n=standing_n+1,last=? WHERE partner=?",
                           (image, p["standing"] * decay + delta, now,
                            partner))
            else:
                direct = p["direct"] * decay + _clamp(received - gave)
                db.execute("UPDATE fr_partner SET direct=?,"
                           "direct_n=direct_n+1,last=? WHERE partner=?",
                           (direct, now, partner))

    def observe_return(self, partner, returned):
        with self.lock, self._db() as db:
            p = self._partner(db, partner)
            pred = (self._get(db, "w_direct") * p["direct"]
                    + self._get(db, "w_image") * p["image"]
                    + self._get(db, "w_standing") * p["standing"])
            for k, f in [("w_direct", p["direct"]),
                         ("w_image", p["image"]),
                         ("w_standing", p["standing"])]:
                self._learn(db, k, pred, _clamp(returned), f)

    def cooperation_drive(self, context, partner, cost, benefit,
                          audience=0.):
        with self._db() as db:
            p = self._partner(db, partner)
            ctx = self._context(db, context)
            reputation_gain = audience * (self._get(db, "w_image")
                                          + self._get(db, "w_standing"))
            score = (self._get(db, "w_direct") * p["direct"]
                     + self._get(db, "w_image") * p["image"]
                     + self._get(db, "w_standing") * p["standing"]
                     + self._get(db, "match") * ctx["expect_other"]
                     + reputation_gain - cost + benefit)
        return _sig(score)

    def respond(self, partner, harm, unkindness, punish_cost, exit_cost,
                alternative_value=0., future_meetings=1.,
                others_punishing=0., target_shortfall=0.):
        with self._db() as db:
            punish = (-1e9 if target_shortfall <= 0 else
                      self._get(db, "punish_eff") * future_meetings * harm
                      + self._get(db, "w_intent") * unkindness
                      - punish_cost - others_punishing)
            exit_ = (self._get(db, "exit_eff") + alternative_value
                     + self._get(db, "w_intent") * unkindness * 1.5
                     - exit_cost)
            repair = self._get(db, "repair_eff") - harm * .5
        vals = dict(punish=punish, exit=exit_, repair=repair, wait=0.)
        return dict(values=vals, best=max(vals, key=vals.get))

    def observe_response_outcome(self, partner, action, improved,
                                 cost_paid=0.):
        key = {"punish": "punish_eff", "exit": "exit_eff",
               "repair": "repair_eff"}[action]
        with self.lock, self._db() as db:
            self._learn(db, key, self._get(db, key),
                        _clamp(improved - cost_paid), 1.)
            col = {"punish": "sanctions", "exit": "exits"}.get(action)
            if col:
                self._partner(db, partner)
                db.execute(f"UPDATE fr_partner SET {col}={col}+1 "
                           "WHERE partner=?", (partner,))

    def standing_of(self, partner):
        with self._db() as db:
            return self._partner(db, partner)["standing"]

    def expect_other(self, context):
        with self._db() as db:
            return self._context(db, context)["expect_other"]

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            w_dis, w_adv = self._get(db, "w_dis"), self._get(db, "w_adv")
            return dict(
                events=q("SELECT COUNT(*) FROM fr_event"),
                partners=q("SELECT COUNT(*) FROM fr_partner"),
                contexts=q("SELECT COUNT(*) FROM fr_context"),
                w_disadvantage=round(w_dis, 4),
                w_advantage=round(w_adv, 4),
                asymmetry=round(w_dis / w_adv, 3) if w_adv else None,
                w_intent=round(self._get(db, "w_intent"), 4),
                match=round(self._get(db, "match"), 4),
                punish_eff=round(self._get(db, "punish_eff"), 4),
                exit_eff=round(self._get(db, "exit_eff"), 4),
                sanctions=q("SELECT COALESCE(SUM(sanctions),0) "
                            "FROM fr_partner"),
                exits=q("SELECT COALESCE(SUM(exits),0) FROM fr_partner"))
