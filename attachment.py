"""Attachment: internal working models of specific people.

Research basis (Bowlby; Ainsworth; Mikulincer & Shaver): from
repeated interactions a mind builds a working model of each close
person -- will they be available and responsive when I need them,
and am I worth responding to? The model is predictive: each new
interaction is compared against the expectation, and the error
revises it (slowly; models resist change but are not fixed, so
corrective experience can earn security).

Two secondary strategies grow out of the history, not from a
preset: when responsiveness is unpredictable, the system
hyperactivates (vigilance, stronger proximity bids -- attachment
anxiety); when it is consistently cold, the system deactivates
(suppressed bids, compulsive self-reliance -- attachment
avoidance). A reliably responsive figure becomes both safe haven
(soothes distress) and secure base (frees exploration). A
generalised model across people colours first expectations of
someone new, weakly -- transfer, not destiny.

Nothing here is seeded: a fresh mind has no models until it has
actually lived interactions with a person.
"""
import math, sqlite3, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS attachment_models(
  person TEXT PRIMARY KEY,
  availability REAL DEFAULT 0.5,   -- expected: will they respond?
  responsiveness REAL DEFAULT 0.5, -- expected: how warmly?
  resp_mean REAL DEFAULT 0.5, resp_var REAL DEFAULT 0.0,
  self_worth REAL DEFAULT 0.5,     -- am I worth responding to?
  bids INTEGER DEFAULT 0, met INTEGER DEFAULT 0,
  ruptures INTEGER DEFAULT 0, repairs INTEGER DEFAULT 0,
  interactions INTEGER DEFAULT 0, last_seen REAL,
  created REAL);
CREATE TABLE IF NOT EXISTS attachment_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, person TEXT,
  distress REAL, responsiveness REAL, prediction_error REAL,
  kind TEXT);
"""


def _clamp(x):
    return round(min(1.0, max(0.0, x)), 4)


class Attachment:
    def __init__(self, db_path):
        self.db = sqlite3.connect(db_path, check_same_thread=False,
                                  timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ---------- derived dimensions (from history, not stored) ----
    @staticmethod
    def _dimensions(m):
        """Anxiety, avoidance, security read off the lived history."""
        bids = max(1, m["bids"])
        unmet = 1.0 - (m["met"] / bids) if m["bids"] else 0.0
        unpredictability = min(1.0, math.sqrt(m["resp_var"]) * 2.2)
        # hyperactivation grows from unmet bids + unpredictability
        anxiety = _clamp(0.65 * unmet * unpredictability
                         + 0.35 * unmet * (1 - m["availability"]))
        # deactivation grows from consistently low responsiveness
        cold_consistency = _clamp((0.5 - m["resp_mean"]) * 2) \
            * (1 - unpredictability)
        avoidance = _clamp(0.8 * cold_consistency
                           + 0.2 * _clamp((0.45 - m["availability"]) * 2)
                           * (1 - unpredictability))
        security = _clamp(m["availability"] * m["responsiveness"]
                          * (1 - 0.6 * unpredictability)
                          * (1 - 0.5 * unmet))
        return {"anxiety": anxiety, "avoidance": avoidance,
                "security": security,
                "unpredictability": round(unpredictability, 4),
                "unmet_bid_ratio": round(unmet, 4)}

    def _row(self, person):
        r = self.db.execute(
            "SELECT * FROM attachment_models WHERE person=?",
            (person,)).fetchone()
        return dict(r) if r else None

    def _generalised(self):
        """The model of people-in-general, for first expectations."""
        rows = [dict(r) for r in self.db.execute(
            "SELECT * FROM attachment_models WHERE interactions>=3")]
        if not rows:
            return None
        w = sum(r["interactions"] for r in rows)
        return {
            "availability": sum(r["availability"] * r["interactions"]
                                for r in rows) / w,
            "responsiveness": sum(r["responsiveness"] * r["interactions"]
                                  for r in rows) / w,
            "self_worth": sum(r["self_worth"] * r["interactions"]
                              for r in rows) / w,
            "from_people": len(rows)}

    def _ensure(self, person):
        m = self._row(person)
        if m:
            return m
        prior = self._generalised()
        # transfer is weak: shrink the generalised model toward 0.5
        def shrink(v):
            return 0.5 + (v - 0.5) * 0.35 if prior else 0.5
        now = time.time()
        self.db.execute(
            "INSERT INTO attachment_models(person,availability,"
            "responsiveness,resp_mean,self_worth,last_seen,created) "
            "VALUES(?,?,?,?,?,?,?)",
            (person, shrink(prior["availability"]) if prior else 0.5,
             shrink(prior["responsiveness"]) if prior else 0.5,
             shrink(prior["responsiveness"]) if prior else 0.5,
             shrink(prior["self_worth"]) if prior else 0.5, now, now))
        self.db.commit()
        return self._row(person)

    # ---------- the learning event ----------
    def observe(self, person, warmth, distress, soothing=0.0,
                repair=False):
        """One lived interaction revises the working model.

        warmth: how responsive this interaction actually was (0..1),
        read from the felt appraisal, not from a word list alone.
        distress: how much the mind needed someone *before* it --
        a high-distress interaction is an attachment bid, and bids
        teach the model far more than casual contact.
        soothing: measured calming across the interaction.
        """
        m = self._ensure(person)
        now = time.time()
        gap_h = max(0.0, (now - (m["last_seen"] or now)) / 3600.0)
        responsiveness = _clamp(0.75 * warmth + 0.25 * _clamp(0.5 + soothing))
        expected = m["availability"] * m["responsiveness"] \
            + (1 - m["availability"]) * 0.5
        error = responsiveness - expected
        is_bid = distress >= 0.45
        # bids and surprises teach; routine contact barely does.
        # Learning rate decays with experience but never reaches
        # zero: working models stay revisable (earned security).
        lr = (0.22 if is_bid else 0.08) / (1 + 0.06 * m["interactions"])
        lr = max(lr, 0.02)
        weight = 0.5 + distress  # need makes the lesson stick
        # asymptotic: expectations approach certainty, never slam
        room = (1 - m["availability"]) if responsiveness > 0.5 \
            else m["availability"]
        availability = _clamp(m["availability"]
                              + lr * weight * (1 if responsiveness > 0.5
                                               else -1)
                              * abs(error) * 1.4 * (0.3 + room))
        resp = _clamp(m["responsiveness"] + lr * weight * error)
        # Welford mean/variance of responsiveness: unpredictability
        n = m["interactions"] + 1
        delta = responsiveness - m["resp_mean"]
        resp_mean = m["resp_mean"] + delta / n
        resp_var = m["resp_var"] + (delta * (responsiveness - resp_mean)
                                    - m["resp_var"]) / n
        # self-worth moves mainly when a bid is met or refused
        self_worth = m["self_worth"]
        if is_bid:
            self_worth = _clamp(self_worth + lr * (responsiveness - 0.5))
        bids = m["bids"] + (1 if is_bid else 0)
        met = m["met"] + (1 if is_bid and responsiveness >= 0.55 else 0)
        rupture = responsiveness < 0.35 and distress >= 0.3
        self.db.execute(
            "UPDATE attachment_models SET availability=?,"
            "responsiveness=?,resp_mean=?,resp_var=?,self_worth=?,"
            "bids=?,met=?,ruptures=ruptures+?,repairs=repairs+?,"
            "interactions=?,last_seen=? WHERE person=?",
            (availability, resp, resp_mean, max(0.0, resp_var),
             self_worth, bids, met, 1 if rupture else 0,
             1 if repair else 0, n, now, person))
        kind = ("bid_met" if is_bid and responsiveness >= 0.55 else
                "bid_unmet" if is_bid else
                "rupture" if rupture else "contact")
        self.db.execute(
            "INSERT INTO attachment_events(ts,person,distress,"
            "responsiveness,prediction_error,kind) VALUES(?,?,?,?,?,?)",
            (now, person, round(distress, 4), responsiveness,
             round(error, 4), kind))
        self.db.commit()
        model = self.model(person)
        model["event"] = {"kind": kind,
                          "prediction_error": round(error, 4),
                          "gap_hours": round(gap_h, 3),
                          "was_bid": is_bid}
        return model

    # ---------- reading the model ----------
    def model(self, person):
        m = self._row(person)
        if not m:
            return {"person": person, "known": False,
                    "note": "no lived history yet; no model formed"}
        dims = self._dimensions(m)
        # behavioural pulls the rest of the mind can act on
        proximity_pull = _clamp(dims["anxiety"] * 0.7
                                + dims["security"] * 0.3)
        suppression = _clamp(dims["avoidance"] * 0.85)
        exploration_pull = _clamp(dims["security"] * 0.9
                                  * (1 - dims["anxiety"] * 0.5))
        strategy = ("secure" if dims["security"] >= 0.45
                    and dims["anxiety"] < 0.35
                    and dims["avoidance"] < 0.35 else
                    "hyperactivating" if dims["anxiety"] >= dims["avoidance"]
                    and dims["anxiety"] >= 0.3 else
                    "deactivating" if dims["avoidance"] >= 0.3 else
                    "forming")
        return {"person": person, "known": True,
                "availability_expectation": round(m["availability"], 4),
                "responsiveness_expectation": round(m["responsiveness"], 4),
                "self_worth": round(m["self_worth"], 4),
                "bids": m["bids"], "bids_met": m["met"],
                "ruptures": m["ruptures"], "repairs": m["repairs"],
                "interactions": m["interactions"],
                **dims, "strategy": strategy,
                "proximity_pull": proximity_pull,
                "suppression": suppression,
                "exploration_pull": exploration_pull,
                "safe_haven": _clamp(dims["security"]
                                     * m["responsiveness"]),
                "secure_base": exploration_pull}

    def strongest_bond(self):
        rows = [dict(r) for r in self.db.execute(
            "SELECT * FROM attachment_models WHERE interactions>0")]
        if not rows:
            return None
        models = [self.model(r["person"]) for r in rows]
        return max(models, key=lambda x: x["security"]
                   + 0.3 * x["proximity_pull"])

    def stats(self):
        rows = [dict(r) for r in self.db.execute(
            "SELECT person FROM attachment_models WHERE interactions>0")]
        models = [self.model(r["person"]) for r in rows]
        bond = self.strongest_bond()
        return {"people_modelled": len(models),
                "generalised": self._generalised(),
                "strongest_bond": ({"person": bond["person"],
                                    "security": bond["security"],
                                    "strategy": bond["strategy"],
                                    "secure_base": bond["secure_base"],
                                    "proximity_pull":
                                        bond["proximity_pull"]}
                                   if bond else None),
                "models": models}
