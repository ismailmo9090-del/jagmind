"""Wise reasoning gate (round 32).

Berlin paradigm + Grossmann: intellectual humility measured as
calibration distance, perspective-getting not taking, self-
distancing, compromise bounded by harm floors, emodiversity.
Facets kept separate; no self-declared wisdom score.
"""
import math

class WisdomGate:
    def check(self, confidence, calibration_gap, calibration_n,
              affected_known=True, stakes=0.5, reversible=True,
              emotions=None, self_interest_flip=False):
        shrink = calibration_gap * calibration_n / (calibration_n + 5)
        adjusted = round(max(0.05, min(0.99, confidence - shrink)), 3)
        facets = {}
        facets["humility"] = "gather_evidence" if shrink > 0.15 else "ok"
        facets["perspective"] = "ask" if not affected_known else "ok"
        facets["self_distancing"] = ("delay" if self_interest_flip and stakes > 0.6
                                     else "ok")
        if emotions:
            total = sum(emotions.values()) or 1
            probs = [v / total for v in emotions.values() if v > 0]
            entropy = -sum(p * math.log(p) for p in probs)
            dominant = max(probs) if probs else 1
            facets["emotion"] = ("delay/regulate" if dominant > 0.75 and stakes > 0.6
                                 else "ok")
            facets["emodiversity"] = round(entropy, 3)
        if not reversible and stakes > 0.7 and shrink > 0.1:
            verdict = "escalate"
        elif "ask" in facets.values():
            verdict = "ask"
        elif "gather_evidence" in facets.values():
            verdict = "gather_evidence"
        elif "delay" in facets.values() or "delay/regulate" in facets.values():
            verdict = "delay"
        else:
            verdict = "proceed"
        return {"verdict": verdict, "adjusted_confidence": adjusted,
                "facets": facets}

    def compromise(self, candidates):
        """candidates: [{name, gains:{party:val}, harm}] maximin, harm floor."""
        allowed = [c for c in candidates if c.get("harm", 0) < 0.3]
        if not allowed:
            return {"chosen": None, "reason": "all violate harm floor; compromise forbidden"}
        best = max(allowed, key=lambda c: min(c["gains"].values()))
        return {"chosen": best["name"], "worst_party_gain": min(best["gains"].values())}
