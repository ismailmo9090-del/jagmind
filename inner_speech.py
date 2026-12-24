"""Inner speech (round 12).

Research basis: inner speech is social speech turned inward
(Vygotsky; Alderson-Day & Fernyhough 2015). It is not decoration
on thought -- it is a self-regulation tool: verbal rules hold a
goal in working memory, rehearse a plan, inhibit a prepotent
impulse and monitor errors, which is why private speech rises
with task difficulty and why suppressing it impairs executive
tasks. Its form varies on real dimensions (Fernyhough; the
ConDialInt model): condensed inner speech is predicative --
only the new information survives, "thinking in pure meanings"
-- and is the default for familiar material; stress and
cognitive challenge expand it back toward full dialogic turns,
often with an internalised other voice answering. Repeated
self-instruction internalises: the same guidance needs fewer
and fewer words over time.

Nothing here is a canned monologue. The words are the mind's
own lived material -- focus items, open questions, predictor
transitions -- and expansion, dialogality and condensation are
measured from difficulty, distress and rehearsal history.
"""
import json, math, sqlite3, threading, time


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


class InnerSpeech:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS inner_speech_sessions(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              goal TEXT, form TEXT, expansion REAL,
              dialogality REAL, turns TEXT, plan TEXT,
              plan_coherence REAL, inhibition REAL);
            CREATE TABLE IF NOT EXISTS self_instructions(
              instruction TEXT PRIMARY KEY, rehearsals INTEGER
              DEFAULT 0, condensation REAL DEFAULT 0, last REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _rehearse(self, instruction_words):
        """Internalisation: guidance rehearsed often needs fewer
        words. Returns how condensed this instruction has become
        through its own history, 0 = still said in full."""
        key = " ".join(instruction_words[:6])
        if not key:
            return 0.0
        with self.lock, self._db() as db:
            db.execute(
                "INSERT INTO self_instructions(instruction,"
                "rehearsals,last) VALUES(?,1,?) ON CONFLICT"
                "(instruction) DO UPDATE SET rehearsals="
                "rehearsals+1, last=excluded.last",
                (key, time.time()))
            n = db.execute("SELECT rehearsals FROM "
                           "self_instructions WHERE instruction=?",
                           (key,)).fetchone()[0]
            condensation = _clamp(1.0 - 1.0 / math.sqrt(n))
            db.execute("UPDATE self_instructions SET condensation=?"
                       " WHERE instruction=?", (condensation, key))
        return round(condensation, 3)

    def speak(self, store, predictor, cognition, goal_words,
              difficulty=0.4, distress=0.0, impulse=None):
        """Talk itself through a goal.

        goal_words: lived words the mind is trying to reach or
        hold. difficulty/distress expand the speech; familiarity
        condenses it. impulse: the prepotent habit competing with
        the goal, if any -- verbalising the rule inhibits it.
        """
        focus = [f["item"] for f in cognition.focus()]
        material = [w for w in dict.fromkeys(focus + goal_words)
                    if store.node(w)]
        if not material:
            material = [n["name"] for n in store.random_nodes(6)]
        if not material:
            return {"kind": "inner_speech", "spoke": False,
                    "reason": "no lived words to think with yet"}
        goal = goal_words[0] if goal_words else material[0]

        # expansion: challenge and distress pull condensed
        # meaning back into full speech; calm familiarity lets it
        # stay predicative
        novelty = sum((store.node(w) or {}).get("novelty", 0.5)
                      for w in material) / len(material)
        expansion = _clamp(0.15 + 0.55 * difficulty
                           + 0.45 * distress + 0.25 * novelty)
        condensation = self._rehearse(material)
        expansion = _clamp(expansion * (1.0 - 0.5 * condensation))
        form = ("expanded" if expansion > 0.55 else
                "condensed" if expansion < 0.32 else "mixed")

        # plan: walk the predictor from what is in focus toward
        # the goal, preferring transitions reality actually
        # taught; coherence = share of steps so supported
        plan, supported = [material[0]], 0
        current = material[0]
        for _ in range(3 + int(round(4 * expansion))):
            if current == goal and len(plan) > 2:
                break
            predicted = predictor.predict_next(current, 8)
            neighbours = {n["name"]: n["weight"]
                          for n in store.neighbours(current)}
            options = {}
            for name, p in predicted:
                options[name] = options.get(name, 0) + 2.0 * p
            for name, w in neighbours.items():
                options[name] = options.get(name, 0) + 0.1 * w
            if goal in options:
                options[goal] *= 3.0     # goal stays in mind
            options = {k: v for k, v in options.items()
                       if k not in plan}
            if not options:
                break
            nxt = max(options, key=options.get)
            if nxt in dict(predicted):
                supported += 1
            elif nxt in neighbours:
                supported += 0.6
            plan.append(nxt)
            current = nxt
        coherence = round(supported / max(1, len(plan) - 1), 3) \
            if len(plan) > 1 else 0.0

        # dialogality: under challenge the internalised other
        # answers -- a caution voice built from what the predictor
        # expects to go with the goal but the plan left out
        dialogality = _clamp(expansion * (0.4 + 0.6 * difficulty))
        turns = []
        if form == "condensed":
            # predicative: only what is new survives
            fresh = [w for w in plan if w not in focus] or plan[-2:]
            turns.append({"voice": "self", "words": fresh})
        else:
            turns.append({"voice": "self", "words": plan})
            if dialogality > 0.45:
                expected = [w for w in
                            predictor.expected_words([goal], 8)
                            if w not in plan]
                if expected:
                    turns.append({"voice": "other",
                                  "words": expected[:4]})
                    turns.append({"voice": "self",
                                  "words": plan[-2:] + [goal]
                                  if goal not in plan[-2:]
                                  else plan[-2:]})
        # rehearsal holds the goal in working memory (the
        # phonological loop doing its job) and verbalising the
        # rule inhibits a competing impulse
        cognition.hold([goal] + plan[:2])
        inhibition = 0.0
        if impulse and impulse != goal:
            inhibition = round(_clamp(0.3 + 0.5 * expansion
                                      + 0.3 * coherence), 3)
        with self.lock, self._db() as db:
            db.execute(
                "INSERT INTO inner_speech_sessions(ts,goal,form,"
                "expansion,dialogality,turns,plan,plan_coherence,"
                "inhibition) VALUES(?,?,?,?,?,?,?,?,?)",
                (time.time(), goal, form, round(expansion, 3),
                 round(dialogality, 3), json.dumps(turns),
                 json.dumps(plan), coherence, inhibition))
        return {
            "kind": "inner_speech", "spoke": True, "goal": goal,
            "form": form, "expansion": round(expansion, 3),
            "dialogality": round(dialogality, 3),
            "condensation_from_practice": condensation,
            "turns": turns, "plan": plan,
            "plan_coherence": coherence,
            "impulse_inhibited": impulse if inhibition else None,
            "inhibition": inhibition,
            "thought": " ".join(
                w for t in turns for w in t["words"]),
        }

    def stats(self):
        with self._db() as db:
            sessions = db.execute(
                "SELECT COUNT(*) FROM inner_speech_sessions"
            ).fetchone()[0]
            forms = dict(db.execute(
                "SELECT form, COUNT(*) FROM inner_speech_sessions "
                "GROUP BY form").fetchall())
            avg = db.execute(
                "SELECT AVG(expansion), AVG(dialogality), "
                "AVG(plan_coherence) FROM inner_speech_sessions"
            ).fetchone()
            instructions = db.execute(
                "SELECT COUNT(*), AVG(condensation) FROM "
                "self_instructions").fetchone()
        return {
            "sessions": sessions, "forms": forms,
            "avg_expansion": round(avg[0], 3) if avg[0] else None,
            "avg_dialogality": round(avg[1], 3) if avg[1] else None,
            "avg_plan_coherence": round(avg[2], 3)
            if avg[2] else None,
            "self_instructions": instructions[0],
            "avg_condensation": round(instructions[1], 3)
            if instructions[1] else None,
        }
