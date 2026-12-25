"""Score blind ratings: eval/ratings-<label>.json + eval/key-<label>.json.

Ratings file: [{"id":..,"X":{specificity,usefulness,originality},
"Y":{...},"winner":"X"|"Y"|"tie"}] produced by a rater who does not
know which side is which. Key file maps id -> {"X":"alone"|"mind"}.
Prints means per side, per dimension, and win rate.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIMS = ("correctness", "usefulness", "originality", "specificity")


def score(label):
    ratings = json.load(open(os.path.join(
        ROOT, f"eval/ratings-{label}.json")))
    key = json.load(open(os.path.join(ROOT, f"eval/key-{label}.json")))
    sides = {"alone": [], "mind": []}
    wins = {"alone": 0, "mind": 0, "tie": 0}
    for r in ratings:
        k = key[str(r["id"])]
        for side_letter in ("X", "Y"):
            sides[k[side_letter]].append(r[side_letter])
        w = r.get("winner", "tie")
        wins["tie" if w == "tie" else k[w]] += 1
    out = {"label": label, "n": len(ratings), "wins": wins}
    for side, rows in sides.items():
        out[side] = {d: round(sum(x[d] for x in rows) / len(rows), 3)
                     for d in DIMS}
        out[side]["mean"] = round(
            sum(out[side][d] for d in DIMS) / len(DIMS), 3)
    out["mind_win_rate"] = round(
        wins["mind"] / max(1, wins["mind"] + wins["alone"]), 3)
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    score(sys.argv[1])
