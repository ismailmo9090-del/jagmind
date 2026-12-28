"""Epistemic access + cheap abstention (loop99 core round).

Propositional access sets from stated events only: private
telling creates no second-order knowledge, public announcement
creates common ground (Clark & Brennan 1991; Plaza 1989), a
stated correction makes holders of the old version false
believers distinct from the never-told, unstated access
abstains cheaply naming the missing fact (Chow 1970), and
belief/rehearsal answers are Tier-0, not full-pipeline.
"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from mind import Mind
from task_engine import _epistemic_access, think_task_fast

def run(task):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    t0 = time.time()
    r = think_task_fast(m, "agent", task)
    return r, time.time() - t0

# correction sweep: absent holder of old version named, knower
# not re-told
r = _epistemic_access(
    "The fare changed from 30 to 45 on Monday. I told Dev the "
    "fare is 45. Asha was away that day. Who will quote the "
    "old fare, and what should I tell whom?")
assert r and r["complete"] and r["false_believers"] == ["Asha"], r
assert r["knowers"] == ["Dev"] and "45" in r["text"], r
print("OK correction sweep names false believer only")

# secrecy design: private channel, leak check, no public route
r = _epistemic_access(
    "Make sure the helpers know the discount code is RAIN10, "
    "without the customers finding out. How do I tell them?")
assert r and r["complete"] and "privately" in r["text"], r
assert "announce once" not in r["text"].lower(), r
print("OK private-channel split for secrecy goal")

# public announcement = common ground, ack round required
r = _epistemic_access(
    "I announced to everyone in the meeting that the shop "
    "opens at 7. Everyone must know the new opening time. "
    "How should I make sure coordination works?")
assert r and r["common_ground"] and "common ground" in r["text"], r
print("OK public grounding creates common ground")

# told but no acknowledgement: confidence capped, ack is fix
r = _epistemic_access(
    "Ravi was told the well water is unsafe but gave no "
    "reply. Does Ravi know the water is unsafe?")
assert r and r["confidence"] <= 0.58, r
assert "acknowledgement" in r["text"], r
print("OK ungrounded telling caps confidence")

# unstated access: cheap abstention naming exact missing fact
r, dt = run("The meeting moved from Tuesday to Friday. "
            "Does Sana know about the change?")
assert r["status"] == "low_confidence", r
assert r["latency"]["tier"] == "tier0-abstain", r["latency"]
assert "Sana" in r["curiosity_question"], r
assert dt < 2.0, dt
print("OK unstated access abstains at Tier-0")

# belief-file question answered at Tier-0, not full pipeline
r, dt = run("The keeper put the ledger on the front desk "
            "while the assistant watched. Then the keeper "
            "moved the ledger from the front desk to the "
            "locked cabinet while the assistant was out. "
            "Where will the assistant look first?")
assert r["status"] == "done" and "front desk" in r["new_idea"], r
assert r["latency"]["tier"] == "tier0-epistemic", r["latency"]
assert r["theory_of_mind"]["false_belief"], r
print("OK belief file Tier-0")

# ordinary task: no epistemic file invented
assert _epistemic_access(
    "Jonas needs a plan to sell more bread at his bakery "
    "without discounts.") is None
print("OK ordinary task -> no epistemic access")
print("ALL OK")

# deception: evidence outranks asserted claim (round 28b)
from task_engine import _epistemic_access as _ea
_r=_ea("Ravi read the lab report showing the water has high "
       "bacteria, but he told Sana that the water is safe. "
       "Sana told the sarpanch that the water is safe. Who "
       "knows the truth and who holds a false belief?")
assert _r["knowers"]==["Ravi"], _r
assert "Sana" in _r["false_believers"], _r
assert "sarpanch" in _r["false_believers"], _r
assert "bacteria" in _r["fact"], _r
_r=_ea("Meena saw the meter reading showing the tank is "
       "nearly empty, but she lied to Arun that the tank "
       "is full. Who knows the truth?")
assert _r["knowers"]==["Meena"] and _r["false_believers"]==["Arun"], _r
_r=_ea("Kiran hid something and told Dev that the bridge "
       "is open. Who knows the truth?")
assert not _r["complete"] and _r["confidence"]<=0.35, _r
print("OK deception evidence outranks asserted claim")

# proposition ledger + source ranking (loop99-32): asserted
# claim never becomes fact by repetition; completeness and
# confidence computed from classification coverage
_r=_ea("Tara read the notice saying the ferry leaves at six, "
       "but told Mohan it leaves at nine. Mohan told the "
       "clerk it leaves at nine. Who knows the truth?")
assert _r["knowers"]==["Tara"], _r
assert set(_r["false_believers"])=={"Mohan","clerk"}, _r
assert "six" in _r["fact"] and _r["complete"], _r
assert _r["agent_flags"]["Tara"].get("deceiver"), _r
assert _r["fact_source"] in ("perception",
                             "evidence_artifact"), _r
assert any(p["kind"]=="assertion"
           for p in _r["propositions"]), _r
print("OK no-lie-verb contradiction: evidence outranks claim")

_r=_ea("The exam was shifted to Monday. Rohit knows the exam "
       "was shifted but did not tell Sana. Sana told her "
       "teacher the exam is on Friday. Who holds a false "
       "belief?")
assert _r["knowers"]==["Rohit"], _r
assert set(_r["false_believers"])=={"Sana","teacher"}, _r
assert _r["agent_flags"]["Rohit"].get("withheld"), _r
print("OK omission: knower withheld, downstream false belief")

_r=_ea("A rumour said the tank is full. Workers told "
       "neighbours the tank is full, but the tank actually "
       "is empty. Who knows the truth?")
assert _r["knowers"]==[], _r
assert "neighbours" in _r["false_believers"], _r
assert "empty" in _r["fact"], _r
print("OK rumour corrected by narrator, no knower invented")

_r=_ea("Kabir told Anita the bridge is open. Later Anita saw "
       "the barrier and the flooded bridge herself. Who "
       "knows the truth now, and did Kabir lie?")
assert _r["knowers"]==["Anita"], _r
assert not _r["agent_flags"].get("Kabir",{}).get(
    "deceiver"), _r
assert _r["agent_flags"]["Anita"].get("revised_from"), _r
print("OK later evidence revises, teller not retro-deceiver")

_r=_ea("Leena overheard the doctor say the ward will shut "
       "early, but pretended to Omar that it will stay open "
       "late. Who knows the truth?")
assert _r["knowers"]==["Leena"], _r
assert _r["false_believers"]==["Omar"], _r
print("OK overheard + pretended classified")

_r=_ea("Dev told Mira the bridge is safe. Who knows the "
       "truth?")
assert not _r["complete"] and _r["confidence"]<=0.35, _r
assert _r["fact_source"]=="assertion_only", _r
print("OK assertion-only truth question abstains")

_r=_ea("One board said the fee is 150 rupees and another "
       "board said the fee is 250 rupees. Ravi read the "
       "first and told Sana the fee is 150. Who knows the "
       "truth?")
assert not _r["complete"] and _r["confidence"]<=0.35, _r
assert _r["fact_source"]=="conflicting_evidence", _r
print("OK same-rank conflicting evidence abstains")

_r=_ea("Asha saw the gauge showing the tank is empty and "
       "told her mother the tank is full. Her mother told "
       "the watchman the tank is full. Who holds a false "
       "belief?")
assert _r["knowers"]==["Asha"], _r
assert set(_r["false_believers"])=={"mother","watchman"}, _r
assert "mother" not in _r["fact"].split(), _r
assert _r["complete"], _r
print("OK kinship recipients, no agent token inside fact")
