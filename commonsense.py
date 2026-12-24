"""Logical thinking + common sense: the brake and the steering.

Imagination without common sense becomes chulbula (silly). Common
sense without imagination becomes a template. This module keeps
both alive:

- coherence: does each step of a thought chain actually connect?
- feasibility: could this imagined thing exist in the real world?
- cause & effect: known everyday causal facts
- social sense: read the room; do not joke over someone's pain
- reasoning: premise -> inference -> conclusion, with confidence
  and "what would change my mind"
"""

# everyday cause -> effect knowledge
CAUSES = {
    "rain": "roads get wet, people carry umbrellas, farms drink",
    "fever": "body needs rest, water, and a doctor if it stays",
    "charger": "battery fills, phone wakes up",
    "exam": "stress rises, revision helps, sleep matters",
    "anger": "words get sharp; cooling down first prevents regret",
    "thank": "gratitude grows the relationship",
    "sorry": "an honest apology melts hurt",
    "money": "needs work or value behind it; free money is usually a trap",
    "fire": "burns; keep distance, water helps, never play with it",
    "electricity": "powers things and can shock; respect it",
    "sleep": "restores energy and memory",
    "practice": "makes skill grow; talent alone is not enough",
    "lie": "breaks trust; trust rebuilds slowly",
    "promise": "creates a duty; break it and trust falls",
}
# combinations that cannot literally happen (dream-only)
IMPOSSIBLE = [
    ("sun", "pocket"), ("ocean", "bottle"), ("moon", "shop"),
    ("dead", "alive"), ("yesterday", "tomorrow"),
]
RISKY = {"fire", "electricity", "medicine", "money", "password",
         "otp", "bank", "speed", "knife", "poison"}
SERIOUS_FEELINGS = ("hurt", "sadness", "fear", "anger", "shame")


def check_chain(store, chain):
    """How coherent is this chain of thought, step by step?"""
    if len(chain) < 2:
        return {"coherence": 1.0, "absurd_jumps": 0, "notes": []}
    connected, absurd, notes = 0, 0, []
    for a, b in zip(chain, chain[1:]):
        neighbours = {n["name"] for n in store.neighbours(a)}
        if b in neighbours:
            connected += 1
        else:
            na, nb = store.node(a), store.node(b)
            if na and nb and na["field"] == nb["field"]:
                connected += 0.6
            else:
                absurd += 1
                notes.append(f"'{a}' -> '{b}' has no known link; "
                             f"it is a leap, not a step")
    coherence = round(connected / (len(chain) - 1), 3)
    return {"coherence": coherence, "absurd_jumps": absurd, "notes": notes}


def feasibility(pieces):
    """Could this imagined combination exist in the real world?"""
    text = " ".join(pieces)
    for a, b in IMPOSSIBLE:
        if a in pieces and b in pieces:
            return {"score": 0.15, "label": "dream only",
                    "why": f"'{a}' and '{b}' cannot literally meet"}
    risky = [p for p in pieces if p in RISKY]
    if risky:
        return {"score": 0.55, "label": "possible but careful",
                "why": f"involves {', '.join(risky)}; safety first"}
    return {"score": 0.8, "label": "buildable",
            "why": "pieces exist in the real world and can be joined"}


def tone_guard(emotions, character):
    """Common sense of the room: do not be playful over pain."""
    serious = max((emotions.get(e, 0) for e in SERIOUS_FEELINGS), default=0)
    if serious > 0.4:
        return {"playful_allowed": False,
                "guidance": "Someone is hurting or afraid. Be calm, "
                            "kind and serious first. Jokes can wait."}
    if character == "playful":
        return {"playful_allowed": True,
                "guidance": "Playful is fine here, within limits: "
                            "fun, not silliness; never at someone's cost."}
    return {"playful_allowed": True, "guidance": "Normal tone fits."}


def reason(store, chain):
    """Turn a chain into explicit logic: premise, steps, conclusion."""
    steps = []
    for a, b in zip(chain, chain[1:]):
        if a in CAUSES:
            steps.append(f"Because {a}: {CAUSES[a]}.")
        else:
            steps.append(f"'{a}' connects to '{b}' in memory.")
    check = check_chain(store, chain)
    confidence = round(0.35 + 0.6 * check["coherence"], 3)
    return {
        "premise": f"Starting from '{chain[0]}'" if chain else "",
        "steps": steps,
        "conclusion": (f"So thinking about '{chain[0]}' honestly leads "
                       f"toward '{chain[-1]}'." if len(chain) > 1 else ""),
        "confidence": confidence,
        "coherence": check["coherence"],
        "weak_points": check["notes"],
        "what_would_change_my_mind":
            "A stronger link, a real-world result, or the owner's word.",
    }


def sanity(text):
    """Quick common-sense scan of a statement/idea."""
    words = set(text.lower().split())
    warnings = []
    if "free" in words and "money" in words:
        warnings.append("Free money is almost always a trap. Verify first.")
    if words & {"otp", "password"} and words & {"share", "send", "give", "batao"}:
        warnings.append("Never share OTP/password. No real bank asks for it.")
    if "guaranteed" in words and words & {"earning", "profit", "income", "paisa"}:
        warnings.append("Guaranteed earning claims are a red flag.")
    return {"ok": not warnings, "warnings": warnings}
