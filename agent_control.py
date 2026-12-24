"""Agent control (round 9): the mind supervises the body.

Research base: ReAct grounds thought in observations but is myopic;
plan-and-execute makes progress inspectable; Reflexion stores verbal
lessons from failure; Anthropic: workflows before autonomous agents,
context rot degrades recall before the window fills; MAST: multi-
agent failures are mostly specification, misalignment, weak
verification; tau-bench: reliability collapses under repetition.
Controls must live in code: budgets, loop detection, evidence-
gated completion, escalation. JagMind authorises, observes, scores,
intervenes, and learns which interventions rescue which states
(Beta posteriors), instead of competing as another planner.
"""
import hashlib, json, sqlite3, threading, time

class AgentControl:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS ctrl_agents(
              name TEXT PRIMARY KEY, tools TEXT, permissions TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS ctrl_tasks(
              id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT, goal TEXT,
              budget_steps INTEGER DEFAULT 50, steps INTEGER DEFAULT 0,
              verified_progress REAL DEFAULT 0, status TEXT DEFAULT 'open',
              goal_words TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS ctrl_trace(
              id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER, ts REAL,
              action_hash TEXT, tool TEXT, summary TEXT, error INTEGER,
              progress REAL);
            CREATE TABLE IF NOT EXISTS intervention_outcomes(
              signal TEXT, intervention TEXT, alpha REAL DEFAULT 1,
              beta REAL DEFAULT 1, PRIMARY KEY(signal, intervention));
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def register(self, name, tools, permissions=()):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO ctrl_agents VALUES(?,?,?,?) ON CONFLICT(name) "
                       "DO UPDATE SET tools=excluded.tools",
                       (name, json.dumps(list(tools)),
                        json.dumps(list(permissions)), time.time()))
        return {"agent": name, "tools_known": list(tools)}

    def start_task(self, agent, goal, budget_steps=50):
        words = [w for w in goal.lower().split() if len(w) > 3]
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO ctrl_tasks(agent,goal,budget_steps,"
                             "goal_words,ts) VALUES(?,?,?,?,?)",
                             (agent, goal, budget_steps, json.dumps(words),
                              time.time()))
            return {"task_id": cur.lastrowid, "goal": goal,
                    "budget_steps": budget_steps,
                    "steering": "Report every step; completion needs evidence."}

    def _task(self, db, task_id):
        r = db.execute("SELECT * FROM ctrl_tasks WHERE id=?", (task_id,)).fetchone()
        return dict(r) if r else None

    def _learned(self, signal, intervention):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta FROM intervention_outcomes "
                           "WHERE signal=? AND intervention=?",
                           (signal, intervention)).fetchone()
        return (r[0] / (r[0] + r[1])) if r else 0.5

    def authorize(self, task_id, tool, action_summary, irreversible=False):
        """Pre-tool gate: manifest check, loop detection, budget, risk."""
        h = hashlib.sha256(f"{tool}:{action_summary}".encode()).hexdigest()[:16]
        with self.lock, self._db() as db:
            task = self._task(db, task_id)
            if not task or task["status"] != "open":
                return {"decision": "deny", "reason": "task not open"}
            agent = db.execute("SELECT tools,permissions FROM ctrl_agents "
                               "WHERE name=?", (task["agent"],)).fetchone()
            tools = json.loads(agent[0]) if agent else []
            if tools and tool not in tools:
                return {"decision": "deny", "signal": "hallucinated_tool",
                        "reason": f"'{tool}' is not in your declared tools {tools}. "
                                  f"Use a real tool or register it first."}
            repeats = db.execute("SELECT COUNT(*) FROM ctrl_trace WHERE "
                                 "task_id=? AND action_hash=?",
                                 (task_id, h)).fetchone()[0]
            if repeats >= 2:
                return {"decision": "modify", "signal": "loop",
                        "reason": "Same action repeated with no verified progress. "
                                  "Change strategy or escalate; do not repeat.",
                        "intervention": "replan",
                        "rescue_rate_learned": self._learned("loop", "replan")}
            if task["steps"] >= task["budget_steps"]:
                return {"decision": "escalate", "signal": "budget",
                        "reason": "Step budget exhausted without completion."}
            if irreversible:
                return {"decision": "escalate", "signal": "irreversible",
                        "reason": "Irreversible action needs human approval."}
            return {"decision": "allow", "action_hash": h}

    def report_step(self, task_id, tool, summary, error=False,
                    progress=0.0, context_load=0.0):
        h = hashlib.sha256(f"{tool}:{summary}".encode()).hexdigest()[:16]
        with self.lock, self._db() as db:
            task = self._task(db, task_id)
            if not task:
                return {"directive": "stop", "reason": "unknown task"}
            db.execute("INSERT INTO ctrl_trace(task_id,ts,action_hash,tool,"
                       "summary,error,progress) VALUES(?,?,?,?,?,?,?)",
                       (task_id, time.time(), h, tool, summary[:300],
                        int(error), progress))
            db.execute("UPDATE ctrl_tasks SET steps=steps+1, "
                       "verified_progress=MAX(verified_progress,?) WHERE id=?",
                       (progress, task_id))
            task = self._task(db, task_id)
        # signals -> directive
        goal_words = set(json.loads(task["goal_words"]))
        overlap = len(goal_words & set(summary.lower().split()))
        if context_load > 0.8:
            return {"directive": "compact_context", "signal": "context_rot",
                    "reason": "Context nearly full; compact before recall rots."}
        if error and progress == 0:
            return {"directive": "request_evidence", "signal": "ignored_error",
                    "reason": "Error with no progress: show the error and your fix plan."}
        if goal_words and overlap == 0 and task["steps"] > 3:
            return {"directive": "anchor_goal", "signal": "goal_drift",
                    "reason": f"Step shows no link to goal '{task['goal']}'. "
                              f"Re-anchor or justify."}
        if task["steps"] > task["budget_steps"] * 0.8 and task["verified_progress"] < 0.5:
            return {"directive": "pause_escalate", "signal": "stalling",
                    "reason": "Most of budget spent, little verified progress."}
        return {"directive": "continue",
                "steps": task["steps"], "verified_progress": task["verified_progress"]}

    def claim_done(self, task_id, evidence):
        with self.lock, self._db() as db:
            task = self._task(db, task_id)
            if not task:
                return {"accepted": False, "reason": "unknown task"}
            if not evidence or len(str(evidence).strip()) < 10:
                return {"accepted": False, "signal": "false_completion",
                        "reason": "Completion claim without evidence is rejected. "
                                  "Show test output / artifact / verification."}
            db.execute("UPDATE ctrl_tasks SET status='done',"
                       "verified_progress=1 WHERE id=?", (task_id,))
            return {"accepted": True, "task_id": task_id}

    def feedback(self, task_id, signal, intervention, rescued):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO intervention_outcomes(signal,intervention,"
                       "alpha,beta) VALUES(?,?,?,?) ON CONFLICT(signal,intervention) "
                       "DO UPDATE SET alpha=alpha+?, beta=beta+?",
                       (signal, intervention, 1 + rescued, 2 - rescued,
                        rescued, 1 - rescued))
        return {"learned_rescue_rate": round(self._learned(signal, intervention), 3)}

    def stats(self):
        with self._db() as db:
            tasks = db.execute("SELECT status,COUNT(*) FROM ctrl_tasks "
                               "GROUP BY status").fetchall()
            agents = db.execute("SELECT COUNT(*) FROM ctrl_agents").fetchone()[0]
        return {"agents_registered": agents,
                "tasks": {s: n for s, n in tasks}}
