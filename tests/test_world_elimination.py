"""Loop99-37: counterfactual world elimination (DEL/PAL).

Shapes invented here with fresh nouns/numbers; truths are
re-derived from the elimination mechanism in comments, not
copied from any brief. A denial deletes every world where
the speaker would have known; an announcement deletes
every world where it is false.
Research: research/loop99-37-epistemic-underdetermination.md
"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import deep_mind as d
from store import Store
from mind import Mind
from task_engine import think_task_fast


def we(task):
    t0 = time.time()
    r = d.world_elimination(task)
    assert (time.time() - t0) < 0.5, "tier-0 latency bound"
    return r


# A1 simultaneous rounds, determined. k marked first know
# in round k: two silent rounds force k>=3, the spotted
# knowing in round 3 forces k=3 exactly (k=4 would leave a
# spotted potter unsure: own plain would still give k=3).
r = we("Four potters each see the other caps but not their "
       "own. Caps are spotted or plain. It is announced "
       "publicly that at least one cap is spotted. Everyone "
       "hears every round; they are perfectly logical and "
       "truthful. In round 1 nobody knows. In round 2 "
       "nobody knows. In round 3 the spotted potters know. "
       "How many spotted caps are there?")
assert r["status"] == "done" and r["confidence"] == 0.74, r
assert r["epistemic_worlds"]["answer_or_alternatives"] == 3
ev = r["epistemic_worlds"]["events"]
assert (ev[0]["worlds_before"], ev[0]["worlds_after"]) == (15, 11)
assert (ev[1]["worlds_before"], ev[1]["worlds_after"]) == (11, 5)
assert "Exactly 3 of the 4 potters" in r["text"]

# anti-template: different N/values give different trace
r5 = we("Five lighthouse keepers each see the other four "
        "scarves but not their own. Scarves are striped or "
        "plain. It is announced publicly that at least one "
        "scarf is striped. Everyone hears every round; "
        "they are perfectly logical and truthful. In round "
        "1 nobody knows. In round 2 nobody knows. In round "
        "3 the striped keepers know. How many striped "
        "scarves are there?")
assert r5["epistemic_worlds"]["answer_or_alternatives"] == 3
ev5 = r5["epistemic_worlds"]["events"]
assert (ev5[0]["worlds_before"], ev5[0]["worlds_after"]) == (31, 26)
assert r5["text"] != r["text"]

# A2 inconsistency: two weavers, at least one marked; the
# marked one would know in round 1 if alone, both know in
# round 2 if both marked -- two silent rounds impossible.
r = we("Two weavers each see the other sash but not their "
       "own. Sashes are dyed or undyed. It is announced "
       "that at least one sash is dyed. Everyone hears "
       "every round and they are perfectly logical and "
       "truthful. In round 1 nobody knows. In round 2 "
       "nobody knows. How many dyed sashes are there?")
assert r["status"] == "low_confidence", r
assert r["epistemic_worlds"]["surviving_worlds"] == 0
assert "no assignment survives" in r["reason"]
assert "truthful" in r["reason"]

# A3 epistemic underdetermination: one silent round with
# four gardeners kills k=1 only; 2, 3 or 4 survive and a
# further round is the computed settling event... check
# the alternatives are named, never a guessed count.
r = we("Four gardeners each see the other hats but not "
       "their own. Hats are green or brown. It is announced "
       "publicly that at least one hat is green. Everyone "
       "hears and they are perfectly logical and truthful. "
       "In the first round nobody knows. Exactly how many "
       "green hats are there?")
assert r["status"] == "low_confidence", r
assert r["epistemic_worlds"]["answer_or_alternatives"] == [2, 3, 4]
assert "2 or 3 or 4" in r["reason"]

# A4 unstated visibility: shape present, slot absent ->
# abstain naming visibility, never a deduced colour.
r = we("Four singers wear ribbons that are red or white. "
       "It is announced that at least one ribbon is red. "
       "The first singer says she does not know her own "
       "colour. The second singer says she does not know. "
       "How many red ribbons are there?")
assert r["status"] == "low_confidence", r
assert "who can see whose ribbon is not stated" in r["reason"]

# A5 pool constraint, sequential turns. Pool 3 copper +
# 2 iron, three sages. Hand enumeration: first denial
# kills only (iron,iron,copper)? No -- first sees iron+
# copper there and could be either. It kills worlds where
# first sees iron+iron (then first knows copper): exactly
# (copper,iron,iron). Second denial then kills worlds
# where second, seeing first+third, would know. Third
# knowing copper is consistent with four assignments;
# every survivor agrees the third is copper, and the
# headline must claim no more than that agreement.
r = we("Three sages draw tokens from a shown pool of "
       "three copper and two iron tokens, one each, the "
       "rest hidden. Each sees the others tokens but not "
       "their own. They are perfectly logical and truthful "
       "and everyone hears every answer. The first sage "
       "does not know. The second sage does not know. The "
       "third sage knows hers is copper. Which sages have "
       "copper tokens?")
assert r["status"] == "low_confidence", r
alts = r["epistemic_worlds"]["answer_or_alternatives"]
assert ["sage 3"] in alts and \
    ["sage 1", "sage 2", "sage 3"] in alts, alts
assert "sage 3 is copper" in r["reason"]

# line topology: back sees both ahead, middle sees front.
# Pool 3 white + 2 black. Back denial kills black-black
# ahead; middle denial then kills front-black (middle,
# seeing black ahead and knowing back saw not-two-black,
# would know own white). Front is white in all survivors.
r = we("Three logicians stand in a line, each sees only "
       "those in front. Hats are black or white, from a "
       "pool of three white and two black hats. Everyone "
       "hears every answer; they are perfectly logical and "
       "truthful. The first logician does not know. The "
       "second logician does not know. What colour is the "
       "third logician hat?")
assert r["status"] == "done", r
assert r["epistemic_worlds"]["answer_or_alternatives"] == "white"
assert r["epistemic_worlds"]["visibility"] == "line"

# implicit assumptions: capped at 0.62 and named, never
# presented as unconditional.
r = we("Four bakers each see the other hats but not their "
       "own. Hats are red or blue. It is announced that at "
       "least one hat is red. In round 1 nobody knows. In "
       "round 2 the red bakers know. How many red hats "
       "are there?")
assert r["status"] == "done" and r["confidence"] == 0.62, r
assert r["text"].startswith("Assuming truthful")

# ordinary who-knows-what / design tasks fall through
assert we("Ana knows the shop opens at nine. Who knows "
          "the opening time?") is None
assert we("Design a way for four keepers who see each "
          "other to signal without speaking.") is None

# full path: tier-0, added field, fast; paired control
# with the mechanism disabled falls through to pipeline.
task = ("Four potters each see the other caps but not "
        "their own. Caps are spotted or plain. It is "
        "announced publicly that at least one cap is "
        "spotted. Everyone hears every round; they are "
        "perfectly logical and truthful. In round 1 nobody "
        "knows. In round 2 nobody knows. In round 3 the "
        "spotted potters know. How many spotted caps are "
        "there?")
m = Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline = True
t0 = time.time()
res = think_task_fast(m, "agent", task)
assert time.time() - t0 < 1.0
assert res["status"] == "done", res["status"]
assert res["latency"]["tier"] == "tier0-epistemic"
assert res["epistemic_worlds"]["answer_or_alternatives"] == 3
assert "Exactly 3" in res["new_idea"]

print("test_world_elimination ALL OK")
