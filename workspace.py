"""Global workspace (v2): parallel streams compete for one stage.

Every candidate thought bids with salience = drive pressure x
novelty x affect x relevance, minus a repetition penalty. The
winner is broadcast: it becomes the conscious thought, updates
feelings and memory, and is what the dashboard shows. No fixed
probability bands.
"""
import random, time

class Workspace:
    def __init__(self):
        self.conscious = None
        self.history = []
        self.last_winner = None
        self.rng = random.Random()

    def compete(self, bids):
        """bids: list of dicts {name, drive, novelty, affect, relevance}"""
        scored = []
        for b in bids:
            salience = (0.35 * b.get("drive", 0) + 0.30 * b.get("novelty", 0)
                        + 0.20 * b.get("affect", 0)
                        + 0.15 * b.get("relevance", 0))
            # attention as precision weighting: reliable errors amplified
            salience *= 0.6 + 0.8 * b.get("precision", 0.5)
            if b["name"] == self.last_winner:
                salience *= 1.12  # hysteresis: switch cost, stable focus
            salience *= self.rng.uniform(0.75, 1.25)   # neural noise
            if b["name"] == self.last_winner:
                salience *= 0.45                        # repetition penalty
            scored.append({**b, "salience": round(salience, 3)})
        scored.sort(key=lambda x: -x["salience"])
        winner = scored[0] if scored else None
        if winner:
            self.last_winner = winner["name"]
            self.conscious = {"winner": winner["name"],
                              "salience": winner["salience"],
                              "bids": scored, "ts": time.time()}
            self.history.append(self.conscious)
            self.history = self.history[-30:]
        return winner, scored
