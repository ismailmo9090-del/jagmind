"""Flow / optimal experience (round 45).

Flow is ordered consciousness (Csikszentmihalyi): clear proximal
goals, immediate feedback, challenge-skill balance AT A HIGH LEVEL
(low-low matched is apathy, not flow). Balance alone does not
define flow (Engeser & Rheinberg) -- antecedents, phenomenology
and autotelic outcome are measured separately. Boredom triggers
challenge creation, anxiety triggers scaffolding, flow is
protected; as skill rises demand ramps to climb the diagonal.
Intrinsic reward is distinct from external reward. Body gate:
depleted reserve blocks entry however perfect the balance.
"""
import math, sqlite3, threading

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class FlowMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS flow_activities(
              activity TEXT PRIMARY KEY, autotelic_value REAL DEFAULT 0,
              episodes INTEGER DEFAULT 0, flow_ticks INTEGER DEFAULT 0,
              challenge_created INTEGER DEFAULT 0,
              scaffolded INTEGER DEFAULT 0, skill REAL DEFAULT 0.3);
            CREATE TABLE IF NOT EXISTS flow_state(
              id INTEGER PRIMARY KEY CHECK(id=1), activity TEXT,
              streak INTEGER DEFAULT 0, in_flow INTEGER DEFAULT 0);
            INSERT OR IGNORE INTO flow_state(id) VALUES(1);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _row(self, db, activity):
        r = db.execute("SELECT * FROM flow_activities WHERE activity=?",
                       (activity,)).fetchone()
        if r is None:
            db.execute("INSERT INTO flow_activities(activity) VALUES(?)",
                       (activity,))
            r = db.execute("SELECT * FROM flow_activities WHERE activity=?",
                           (activity,)).fetchone()
        return dict(r)

    def assess(self, activity, demand, skill, goal_clarity=0.8,
               feedback_latency=0.1, feedback_ambiguity=0.1,
               importance=0.6, reserve=0.8, needs_rest=False,
               concentration=0.7, self_monitoring=0.3,
               learning_progress=0.1, activity_cost=0.05):
        demand, skill = _clip(demand), _clip(skill)
        balance = 1 - abs(demand - skill)
        height = min(demand, skill)
        feedback = 1 / (1 + feedback_latency) * (1 - _clip(feedback_ambiguity))
        potential = (balance * height * _clip(goal_clarity) * feedback
                     * (0.7 + 0.3 * _clip(importance)))
        if needs_rest or reserve < 0.18:
            potential *= 0.1
        # phenomenology measured independently of antecedents
        phenomenology = _clip(0.5 * _clip(concentration)
                              + 0.3 * (1 - _clip(self_monitoring))
                              + 0.2 * balance)
        flow_score = _clip(math.sqrt(max(0.0, potential)) * phenomenology
                           * 1.6)
        if skill - demand > 0.15:
            channel = "boredom"
        elif demand - skill > 0.15:
            channel = "anxiety"
        elif height < 0.3:
            channel = "apathy"
        else:
            channel = "flow_channel"
        with self.lock, self._db() as db:
            row = self._row(db, activity)
            st = dict(db.execute("SELECT * FROM flow_state WHERE id=1").fetchone())
            streak = st["streak"] + 1 if (st["activity"] == activity
                                          and flow_score > 0.45) else \
                (1 if flow_score > 0.45 else 0)
            in_flow = 1 if streak >= 3 else 0
            r_intrinsic = flow_score * max(0.0, learning_progress) \
                - activity_cost
            db.execute("UPDATE flow_activities SET autotelic_value="
                       "autotelic_value*0.9+?,episodes=episodes+1,"
                       "flow_ticks=flow_ticks+?,skill=? WHERE activity=?",
                       (r_intrinsic, in_flow, skill, activity))
            db.execute("UPDATE flow_state SET activity=?,streak=?,in_flow=? "
                       "WHERE id=1", (activity, streak, in_flow))
        # controller: autotelic moves, not switching away
        if channel == "boredom":
            action = {"move": "create_challenge",
                      "new_demand": round(_clip(skill + 0.15), 3)}
            with self.lock, self._db() as db:
                db.execute("UPDATE flow_activities SET challenge_created="
                           "challenge_created+1 WHERE activity=?", (activity,))
        elif channel == "anxiety":
            action = {"move": "scaffold",
                      "new_demand": round(_clip(skill + 0.1), 3),
                      "feedback_frequency_up": True}
            with self.lock, self._db() as db:
                db.execute("UPDATE flow_activities SET scaffolded="
                           "scaffolded+1 WHERE activity=?", (activity,))
        elif channel == "apathy":
            action = {"move": "raise_importance_or_switch"}
        else:
            action = {"move": "protect_flow",
                      "new_demand": round(_clip(skill + 0.18), 3),
                      "suppress_peripheral": bool(in_flow)}
        return {"activity": activity, "channel": channel,
                "flow_score": round(flow_score, 3),
                "potential": round(potential, 3),
                "in_flow": bool(in_flow), "streak": streak,
                "intrinsic_reward": round(r_intrinsic, 3),
                "controller": action}

    def autotelic_bid(self, activity):
        with self._db() as db:
            row = self._row(db, activity)
        return round(row["autotelic_value"], 3)

    def choose(self, activities):
        """Return to autotelic activities even with zero external reward."""
        scored = [{"activity": a, "bid": self.autotelic_bid(a)}
                  for a in activities]
        return max(scored, key=lambda s: s["bid"]) if scored else None

    def stats(self):
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM flow_activities ORDER BY autotelic_value "
                "DESC LIMIT 5")]
            st = dict(db.execute("SELECT * FROM flow_state WHERE id=1").fetchone())
        return {"in_flow": bool(st["in_flow"]), "activity": st["activity"],
                "activities": [{"activity": r["activity"],
                                "autotelic": round(r["autotelic_value"], 3),
                                "flow_ticks": r["flow_ticks"]}
                               for r in rows]}
