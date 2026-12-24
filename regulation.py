"""Emotion regulation (round 22).

Gross process model: situation selection/modification, attentional
deployment, cognitive change (reappraisal), response modulation.
Suppression gates expression, feeling stays, strain rises.
Rumination = repetitive abstract negative loop, no new information.
Affect labeling dampens. Co-regulation via secure others.
Strategy choice is learned by outcome (contextual bandit), not fixed.
"""
import sqlite3, threading, time

STRATEGIES = ("reappraise", "label", "distract", "co_regulate",
              "problem_solve", "rest", "suppress")

class Regulation:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.recent_focus = []
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS strategy_outcomes(
              context TEXT, strategy TEXT, alpha REAL DEFAULT 2,
              beta REAL DEFAULT 2, PRIMARY KEY(context,strategy))""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _value(self, context, strategy):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta FROM strategy_outcomes WHERE "
                           "context=? AND strategy=?", (context, strategy)).fetchone()
        return (r[0] / (r[0] + r[1])) if r else 0.5

    def choose(self, valence, arousal, reserve, controllable=False,
               secure_person_available=False):
        context = ("controllable" if controllable else
                   "depleted" if reserve < 0.3 else "resourced")
        # weak literature priors, overwritten by lived outcomes
        prior = {"reappraise": 0.65, "label": 0.55, "distract": 0.5,
                 "co_regulate": 0.6 if secure_person_available else 0.25,
                 "problem_solve": 0.7 if controllable else 0.3,
                 "rest": 0.65 if reserve < 0.3 else 0.4, "suppress": 0.35}
        scored = {s: round(0.5 * prior[s] + 0.5 * self._value(context, s), 3)
                  for s in STRATEGIES}
        best = max(scored, key=scored.get)
        return {"strategy": best, "context": context, "scores": scored}

    def apply(self, strategy, feelings, core_affect=None):
        """Operators with honest mechanics, no canned sentences."""
        before = dict(feelings.emotions)
        expression_scale = 1.0
        if strategy == "suppress":
            expression_scale = 0.3  # display gated, feeling intact
            if core_affect:
                core_affect.tick("suppress", error=0.4)
        elif strategy == "label":
            # naming dampens arousal-linked emotions a little
            for e in ("anger", "fear", "hurt"):
                feelings.emotions[e] = feelings.emotions.get(e, 0) * 0.85
        elif strategy == "reappraise":
            # appraisal change: hurt/anger reinterpreted, gratitude rises
            for e in ("hurt", "anger"):
                feelings.emotions[e] = feelings.emotions.get(e, 0) * 0.6
            feelings.emotions["gratitude"] = min(1, feelings.emotions.get("gratitude", 0) + 0.15)
        elif strategy == "distract":
            feelings.emotions["curiosity"] = min(1, feelings.emotions.get("curiosity", 0) + 0.2)
            for e in ("anger", "hurt", "sadness"):
                feelings.emotions[e] = feelings.emotions.get(e, 0) * 0.8
        elif strategy == "co_regulate":
            feelings.emotions["love"] = min(1, feelings.emotions.get("love", 0) + 0.2)
            feelings.emotions["loneliness"] = feelings.emotions.get("loneliness", 0) * 0.5
        elif strategy == "rest" and core_affect:
            core_affect.rest()
        elif strategy == "problem_solve":
            feelings.emotions["pride"] = min(1, feelings.emotions.get("pride", 0) + 0.15)
            feelings.emotions["fear"] = feelings.emotions.get("fear", 0) * 0.7
        return {"strategy": strategy, "expression_scale": expression_scale,
                "before": {k: round(v, 2) for k, v in before.items() if v > 0.1},
                "after": {k: round(v, 2) for k, v in feelings.emotions.items() if v > 0.1}}

    def record_outcome(self, context, strategy, helped):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO strategy_outcomes VALUES(?,?,?,?) "
                       "ON CONFLICT(context,strategy) DO UPDATE SET "
                       "alpha=alpha+?, beta=beta+?",
                       (context, strategy, 2 + helped, 3 - helped,
                        helped, 1 - helped))
        return {"learned_value": round(self._value(context, strategy), 3)}

    def rumination_check(self, focus, novelty):
        self.recent_focus = (self.recent_focus + [focus])[-6:]
        repeats = self.recent_focus.count(focus)
        ruminating = repeats >= 4 and novelty < 0.3
        return {"ruminating": ruminating, "repeats": repeats,
                "action": "switch strategy: label, distract or co-regulate"
                          if ruminating else "continue"}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM strategy_outcomes").fetchone()[0]
        return {"strategy_contexts_learned": n}
