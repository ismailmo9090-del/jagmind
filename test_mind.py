"""First test: does the mind think, imagine, feel and switch character?"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
if os.path.exists("test.db"):
    os.remove("test.db")

from store import Store
from mind import Mind
from senses import run_sense

mind = Mind(Store("test.db"))
print("== graph seeded:", mind.store.counts())

print("\n== 1. INDEPENDENT THOUGHT (no seed, no example given)")
r = mind.own_thought()
print("  ", " → ".join(r.get("chain") or r.get("sentence_chain") or [r.get("thought","")]))
print("   judge score:", r["score"], "| wake body:", r["wake_body"])
assert len(r.get("chain") or r.get("sentence_chain") or [r.get("thought","")]) >= 8

print("\n== 2. IMAGINE something that does not exist")
for _ in range(3):
    r = mind.imagine()
    print("  ", r["idea"], f"[{r['fields']}, score {r['score']}]")
assert len(set(r["fields"])) >= 2

print("\n== 3. FEELINGS: someone says thank you")
before = mind.mood["affection"]
r = mind.observe("Thank you so much bhai, that was mast, I am very happy",
                 person="Piyush")
print("   feeling detected:", r["feeling_detected"],
      "| affection", before, "->", mind.mood["affection"],
      "| person:", r["person"]["name"], r["person"]["affection"])
assert r["feeling_detected"] == "grateful"
assert mind.mood["affection"] > before

print("\n== 4. ANGRY friend")
r = mind.observe("I am very angry and naraz with you", person="Rahul")
print("   feeling detected:", r["feeling_detected"], "| mood:", mind.mood_words())
assert r["feeling_detected"] == "upset"

print("\n== 5. CHARACTER switch: engineer -> lover -> playful")
nodes_before = mind.store.counts()["nodes"]
for ch in ["engineer", "lover", "playful"]:
    print("  ", mind.set_character(ch))
    r = mind.wander(seed="mind", steps=8)
    print("   ", ch, "chain:", " → ".join(r.get("chain") or r.get("sentence_chain") or [r.get("thought","")]))
assert mind.store.counts()["nodes"] >= nodes_before  # memory survives

print("\n== 6. SENSES: look at the real world")
for i in range(7):
    r = run_sense(mind, i)
    print("  ", r["sense"], "ok" if r["ok"] else f"FAILED {r.get('error','')}",
          "|", (r.get("items") or [""])[0][:90])

print("\n== 7. DREAM")
print("  ", mind.dream()["summary"])

print("\n== STATUS")
s = mind.status()
print("  ", s["name"], "| character:", s["character"], "| mood:", s["mood_words"])
print("   graph:", s["graph"])
print("\nALL TESTS PASSED")
