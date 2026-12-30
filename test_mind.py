"""Acceptance: loop, relational thought, homeostasis steering, bench."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import Store
from mind import Mind
mind = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(mind, "offline", True)  # tests never sense over network
mind.observe("rain helps crops grow in fields", source="test")
mind.observe("people talk and trust grows with care", source="test")
r = mind.own_thought()
print(r)
assert r["chain"] and r["evidence"] and r["coherence"] >= 0
# no fixed sentence template: form varies, old wording is gone
assert r["thought"] and "That path is the evidence" not in r["thought"]
acts = {}
for _ in range(100):
    mind.homeo.adjust(connection=-.45)
    a = mind.tick()["activity"]; acts[a] = acts.get(a, 0) + 1
print("connection-deficit activities:", acts)
assert acts.get("social", 0) >= 20
from bench import run
b = run(200)
print(b)
assert all(b[k] > 0 for k in ["mean_coherence","mean_groundedness",
    "novelty_rate","pct_thoughts_with_causal_content","need_diversity",
    "learning_rate"])
from task_engine import think_task_fast
import json as _json
r = think_task_fast(mind, "test", "student is scared of exams, how to help")
inner = r["inner_state"]
assert inner["problem_root"]["real_need_underneath"]
assert 8 <= len(inner["associations"]) <= 12
# done tasks carry 3-5 skeletons; an abstention emits only
# grounded skeletons or none, never generic padding
assert (3 <= len(inner["idea_skeletons"]) <= 5
        if r["status"] == "done"
        else len(inner["idea_skeletons"]) <= 5)
assert all(s["mechanism"] and s["why_it_works"] and s["first_step"]
           for s in inner["idea_skeletons"])
assert inner["feelings_deep"]["needs"] and inner["warnings"]
# payload guard: cap raised from 9000 when perspectives /
# counter_evidence / bias_flags joined inner_state (measured
# ~10050 on this task); the guard still catches bloat, and the
# perspective payload itself is bounded in its own test below.
# 2026-12-29 diagnosis: measured 11843 after the 100
# connection-deficit ticks above (11102 without them); growth
# is feelings_deep clause count (bounded: <=4 picked clauses,
# word-clipped at emit), associations 8-12, perspectives 3,
# skeletons <=5 -- state-dependent, no unbounded list. Cap
# 12400 kept ~5% headroom and still caught real bloat.
# 2026-12-29 Phase D+E: measured 16901 before compact
# trimming with additive blueprint sections (controller
# plan, structured curiosity, candidates/evaluation/critic,
# agent dispatches, observability, structured feelings);
# every added list is bounded (gaps<=2, candidates<=2,
# dispatches<=2). Cap 15500 keeps headroom over the trimmed
# measured payload and still catches unbounded growth.
assert len(_json.dumps(r)) < 15500, len(_json.dumps(r))  # +blueprint controller/dispatch sections
assert b["perspective_coverage"] == 1.0, b["perspective_coverage"]
assert b["objection_grounded_rate"] == 1.0, \
    b["objection_grounded_rate"]
# bound raised for additive counterfactuals + curiosity_question
assert len(_json.dumps(r)) < 15500, len(_json.dumps(r))  # additive perspectives+counterfactuals+calibration+ledger+blueprint
# meaning regression: direct associates recalled, meta words never
# neighbours, different tasks draw different associates (no fixed fill)
assert b["semantic_recall_at_5"] >= 0.75, b["semantic_recall_at_5"]
assert b["junk_associate_rate"] == 0.0
_sets=[set(v) for v in b["example_associates"].values()]
_over=[len(_sets[i]&_sets[j]) for i in range(len(_sets))
       for j in range(i+1,len(_sets))]
assert sum(_over)/len(_over) <= 4.0, _over
from meaning import extract_relations
assert any(r[1]=="cause" for r in extract_relations(
    "trust grows when people keep promises so friends feel safe"))
# relation direction: because/when/if orient B-->A, preference-like
# is not similarity, prevent/block is opposition, part head noun
def _rels(t): return {(a, r, b) for a, r, b, _ in extract_relations(t)}
assert ("water", "cause", "crops") in _rels(
    "rain helps crops grow because water reaches fields")
assert ("rain", "cause", "water") not in _rels(
    "rain helps crops grow because water reaches fields")
assert ("people", "cause", "trust") in _rels(
    "trust grows when people keep promises so friends feel safe")
assert not _rels("customers like warm tea in a small shop near home")
assert ("music", "similar", "language") in _rels(
    "music is similar to language in rhythm")
assert ("sessions", "opposite", "boredom") in _rels(
    "studying in short sessions prevents boredom")
assert ("sleep", "cause", "memory") in _rels(
    "without sleep, memory suffers")
assert ("practice", "cause", "confidence") in _rels(
    "thanks to regular practice, confidence grew")
assert ("tea", "part", "routine") in _rels(
    "tea is part of the morning routine for many families")
assert ("prices", "cause", "customers") in _rels(
    "prices rose, therefore fewer customers came")
# object is the head noun, not its modifier; save preserves, it
# does not cause (live: farmers --opposite--> water, farmer
# --cause--> water taught skeletons false structure)
assert ("farmers", "opposite", "waste") in _rels(
    "help farmers reduce water waste in farming with low budget")
assert ("farmers", "opposite", "water") not in _rels(
    "help farmers reduce water waste in farming with low budget")
assert ("practice", "opposite", "fear") in _rels(
    "practice reduces stage fear so curiosity follows")
assert not _rels("help a farmer save water on a small farm")
# agreement: base-form "calm" after a singular subject is an
# adjective in keyword soup, not a causal verb (live stored
# confidence --cause--> practice); real verb uses still extract
assert not _rels("student scared of exams low confidence calm practice")
assert ("music", "cause", "calm") in _rels("music calms fear") or \
    ("music", "cause", "fear") in _rels("music calms fear")
assert ("people", "cause", "trust") in _rels("people build trust")
assert ("practice", "cause", "confidence") in _rels(
    "practice builds confidence")
# interrogative mood asserts nothing: a question's when-clause is
# framing, not causation (live stored rain --cause--> farmer and
# exams --cause--> confidence from exactly these shapes, then
# quoted them as lived arrows). Declarative clauses in the same
# text and plain when-conditionals still assert.
assert not _rels(
    "How can a farmer protect crops when rain is uncertain?")
assert not _rels(
    "how can a student build confidence when exams are near")
assert not _rels("what business can I start when rent is high")
assert ("prices", "cause", "customers") in _rels(
    "Customers stopped coming because prices rose. "
    "How do I win them back?")
assert ("rain", "cause", "crops") in _rels(
    "When rain falls, crops grow in wet fields")
# inside a request, when/if is framing around a desired outcome,
# not an asserted mechanism; because still asserts there
def _req_rels(t):
    return {(a, r, b) for a, r, b, _ in
            extract_relations(t, from_request=True)}
assert not _req_rels("build confidence when exams are near")
assert ("prices", "cause", "customers") in _req_rels(
    "customers stopped coming because prices rose")
from meaning import is_concept as _is_concept
assert not _is_concept("almost") and _is_concept("waste")
# a declared non-concept stays one even when the field lexicon
# lists it: "earn" bridged shop -> earn -> student live, putting
# student atop a tea-shop task and earn among exam associates
from meaning import NON_CONCEPT as _NON_CONCEPT
assert not any(_is_concept(w) for w in _NON_CONCEPT)
assert not _is_concept("earn") and _is_concept("care") \
    and _is_concept("talk") and _is_concept("learn")
# goal-verb bridge: earn keeps company with both domains, but
# activation must not travel through it between them
_mb = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("students earn money from part time jobs",
           "a student wants to earn with online work",
           "customers return to a tea shop they trust",
           "tea shop customers like warm welcome"):
    _mb.observe(_t, source="agent")
_rb = think_task_fast(_mb, "test",
                      "help a small tea shop earn more customers")
_aw = [a["word"] for a in _rb["inner_state"]["associations"]]
assert "earn" not in _aw and "student" not in _aw, _aw
assert len(_aw) == 8, _aw
print("goal-verb bridge OK", _aw)
# old-DB repair: backwards + false rows deleted, correct inserted
_mr = Mind(Store(tempfile.mktemp(suffix=".db")))
_mr.store.add_relations([
    ("rain", "cause", "water",
     "rain helps crops grow because water reaches fields"),
    ("customers", "similar", "tea",
     "customers like warm tea in a small shop near home")])
_rep = _mr.store.repair_relations()
_got = {(r["a"], r["rel"], r["b"])
        for r in _mr.store.relations_for(["rain", "water", "crops",
                                          "customers", "tea"], 20)}
assert ("rain", "cause", "water") not in _got, _got
assert ("customers", "similar", "tea") not in _got, _got
assert ("water", "cause", "crops") in _got, _got
assert _mr.store.repair_relations() == \
    {"removed": 0, "added": 0, "retagged": 0}
print("relation direction/repair OK", _rep)
# request-asserted arrows are tagged, never lived: a declarative
# clause inside an agent task is the asker's claim; question
# tasks store no arrows; old untagged request rows are retagged
# (or deleted when their evidence was a question) on repair,
# and a later lived sighting upgrades the evidence tier.
_mq = Mind(Store(tempfile.mktemp(suffix=".db")))
_mq.observe("How can a farmer protect crops when rain is "
            "uncertain?", source="agent-task")
assert _mq.store.relation_count() == 0
_mq.observe("customers stopped coming because prices rose, "
            "how do I win them back", source="agent-task")
_qr = _mq.store.relations_for(["prices", "customers"], 5)
assert _qr and _qr[0]["evidence"].startswith("request:"), _qr
from deep_mind import rel_source as _rel_source
assert _rel_source(_qr[0]) == "request-relation"
_mq.observe("customers stopped coming because prices rose",
            source="agent-report")
_qr = _mq.store.relations_for(["prices", "customers"], 5)
assert _rel_source(_qr[0]) == "relation", _qr
_mq.store.add_relations([
    ("rain", "cause", "farmer",
     "How can a farmer protect crops when rain is uncertain?"),
    ("trust", "cause", "customers",
     "customers return because trust was kept")])
_mq.store.save_episode(
    "agent-task", "customers return because trust was kept",
    ["customers", "return", "trust", "kept"], "test")
_rep2 = _mq.store.repair_relations()
_got2 = {(r["a"], r["rel"], r["b"]): r["evidence"]
         for r in _mq.store.relations_for(
             ["rain", "farmer", "trust", "customers"], 20)}
assert ("rain", "cause", "farmer") not in _got2, _got2
assert _got2[("trust", "cause", "customers")].startswith(
    "request:"), _got2
assert _mq.store.repair_relations() == \
    {"removed": 0, "added": 0, "retagged": 0}
print("request-relation honesty OK", _rep2)
# over-abstention regression: legacy request arrows from an
# older phrasing (same domain, both ends task words) used to
# headline, fail the honesty gate, and abstain a well-grounded
# task. Unstated request arrows are evidence, never structure:
# the task composes from its real associates instead, the wall
# holds, and non-English/nonsense still abstain.
_mc = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_mc, "offline", True)
for _t in ("patients book appointments at the clinic and "
           "reminders help patients arrive on time",
           "a clinic nurse schedules appointments so patients "
           "wait less in the waiting room",
           "staggered appointments spread patients through "
           "the day so the clinic queue stays short"):
    _mc.observe(_t, source="test")
_ev_c = ("request:the clinic opposite patients problem where "
         "patients cause clinic crowding, how to fix")
_mc.store.add_relations([
    ("clinic", "opposite", "patients", _ev_c),
    ("patients", "cause", "clinic", _ev_c),
    ("appointments", "cause", "clinic", _ev_c)])
_rc = think_task_fast(
    _mc, "test",
    "How can a small clinic reduce patient waiting time "
    "without hiring more staff?")
assert _rc["status"] == "done" and _rc["new_idea"], _rc
assert "hir" not in _rc["new_idea"].lower(), _rc["new_idea"]
assert not any(r["rel"] == "opposite"
               for r in _rc["relations"]), _rc["relations"]
assert think_task_fast(
    _mc, "test",
    "मरीज़ों का इंतज़ार कैसे कम करें?")["status"] \
    == "low_confidence"
assert think_task_fast(
    _mc, "test",
    "zxqv blorp fnord wibble quux")["status"] \
    == "low_confidence"
_rb = think_task_fast(
    _mc, "test",
    "How can a bakery reduce waste without markdowns on "
    "unsold bread?")
import re as _re_b
assert not _re_b.search(
    r"(?<!without )markdown", (_rb["new_idea"] or "").lower()), \
    _rb["new_idea"]
print("unstated request arrow over-abstention OK",
      _rc["status"], round(_rc["confidence"], 2))
print("meaning OK recall",b["semantic_recall_at_5"],
      "assoc overlap",round(sum(_over)/len(_over),2))
# polluted-memory regression: one-off sensed words + chunk artefacts
# must never become associates or idea material; recurring words may
mind.observe("Crete debut album ending studio musician released songs",
             source="knowledge")
mind.store.add_node("finally+letting", field="chunk", novelty=0.95)
mind.store.link("finally+letting", "curiosity", 2.0)
for _ in range(3):
    mind.observe("customers return when tea tastes warm and welcome",
                 source="agent")
r2 = think_task_fast(mind, "test",
                     "improve a small tea shop with low budget")
_words2 = [a["word"] for a in r2["inner_state"]["associations"]]
assert not ({"crete", "debut", "ending", "finally+letting"} & set(_words2)), _words2
assert all("crete" not in c and "finally" not in c
           for c in r2["candidates"]), r2["candidates"]
print("groundedness OK", _words2)
print("deep inner_state OK", len(_json.dumps(r)), "bytes")
# task->memory learning loop: distinct related tasks ground domain
# words; an exact retry teaches nothing new; an unrelated cold task
# is not filled with the last domain learned; seed fields apply.
_m2 = Mind(Store(tempfile.mktemp(suffix=".db")))
assert _m2.store.node("world")["field"] == "world"
_a = think_task_fast(_m2, "test",
                     "how can a small tea shop get more customers")
assert _a["learned"]["from_task"] and "tea" in _a["learned"]["new_words"]
think_task_fast(_m2, "test",
                "tea shop customers return when welcome feels warm")
_b = think_task_fast(_m2, "test",
                     "warm welcome brings regular customers to a tea shop")
_bw = [a["word"] for a in _b["inner_state"]["associations"]]
assert not ({"tea", "shop", "customers", "customer", "warm",
             "welcome", "regular"} & set(_bw)), _bw  # no task echo
assert _b["inner_state"]["activated_memories"], _b["inner_state"]
_eps = _m2.store.episode_count()
_retry = think_task_fast(_m2, "test",
                         "how can a small tea shop get more customers")
assert not _retry["learned"]["from_task"]
assert _m2.store.episode_count() == _eps
assert _m2.store.node("tea")["support"] == 3
_c = think_task_fast(_m2, "test", "student is scared of exams, how to help")
_cw = [a["word"] for a in _c["inner_state"]["associations"]]
assert not ({"shop", "welcome", "warm"} & set(_cw)), _cw
# modifier bridge: "low confidence" must not light the low-budget
# tea-shop domain (live: customers/budget/shop + tea-shop memory
# recalled for an exam task purely through "low"). Concepts seed
# activation; modifiers/verbs only describe. Tea task still works.
_mx = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("grow a small tea shop with low budget and regular customers",
           "tea shop customers return when welcome feels warm",
           "warm welcome brings regular customers to a tea shop"):
    think_task_fast(_mx, "test", _t)
_mx.store.link("confidence", "low", 2.0)  # traversal bridge
_mx.store.link("low", "budget", 2.0); _mx.store.link("low", "shop", 2.0)
_ex = think_task_fast(_mx, "test",
                      "help a student prepare for an exam with low confidence")
_exw = [a["word"] for a in _ex["inner_state"]["associations"]]
assert not ({"customers", "budget", "shop", "tea"} & set(_exw)), _exw
assert not any("tea shop" in m["gist"]
               for m in _ex["inner_state"]["activated_memories"]), \
    _ex["inner_state"]["activated_memories"]
_tea = think_task_fast(_mx, "test",
                       "how can a small tea shop get more customers")
assert "welcome" in {a["word"] for a in
                     _tea["inner_state"]["associations"]}  # grounded
# domain memory, not task echo (tea/shop/customers are the task)
print("modifier bridge OK exam:", _exw)
# source monitoring: an ingredient-list request (rain+farmer+
# musician+wedding, fields deliberately juxtaposed for novelty) is
# an instruction, not an observation -- it must not make musician a
# rain associate or a nature word, while coherent domain tasks
# above still ground welcome at full weight. Pre-fix live DBs get
# request-only cross-field edges decayed on restart.
_ms = Mind(Store(tempfile.mktemp(suffix=".db")))
for _s in ("rain helps farmer crop grow in farm fields",
           "farmer harvest crop after rain season",
           "irrigation water helps crop when rain fails farmer"):
    _ms.observe(_s, source="agent-report")
for _t in ("invent a life insurance idea combining rain farmer "
           "musician wedding umbrella",
           "third attempt fresh direction invent insurance idea "
           "rain plant umbrella goalkeeper musician",
           "fourth attempt one more new insurance idea farmer "
           "musician wedding rain harvest"):
    think_task_fast(_ms, "test", _t)
_farm = think_task_fast(
    _ms, "test",
    "protect my crop from rain uncertainty irrigation is costly")
_fw = [a["word"] for a in _farm["inner_state"]["associations"]]
assert "musician" not in _fw and "musician" not in _farm["activated"], _fw
assert _ms.store.node("musician")["field"] == "art"
assert "musician" not in {n["name"] for n in
                          _ms.store.semantic_neighbours("rain", 8)}
# old-DB repair: weld a request-only cross-field edge at lived
# strength, restart, it decays; the lived rain--farmer edge stays
_ms.store.link("farmer", "musician", 2.0)
_ms2 = Mind(_ms.store)
_fm = [n["weight"] for n in _ms2.store.neighbours("farmer", 30)
       if n["name"] == "musician"][0]
_rf = [n["weight"] for n in _ms2.store.neighbours("farmer", 30)
       if n["name"] == "crop"][0]  # lived adjacency, must stay
assert _fm <= 0.2 and _rf > 0.2, (_fm, _rf)
print("source monitoring OK farm:", _fw)
# framing bridge: "budget" inside a stated constraint describes
# HOW to solve, not WHAT the task is about. Live: a low-budget
# farming task lit customers/shop/earn, recalled tea-shop
# episodes, and reported constraints "none stated". Constraint
# words seed weakly and anchor memories weakly; the same word
# in its own domain task still works.
from deep_mind import constraint_phrases
assert constraint_phrases(
    "help farmers reduce water waste with low budget") == ["low budget"]
assert constraint_phrases(
    "empty shop earn with almost no budget")[0] == "almost no budget"
# an amount needs a digit and one wall is stated once: live,
# "small budget, what business..." yielded a second constraint
# literally "budget," beside "small budget"
assert constraint_phrases(
    "empty shop, small budget, little daily effort") == \
    ["small budget", "little daily effort", "empty"]
assert constraint_phrases("small budget 500 empty shop")[0] == \
    "budget 500"
# deadline/cost/uncertainty/difficulty are stated walls too: live,
# "difficult exam tomorrow" and "rain uncertain, irrigation costly"
# reported "none stated", the inferred text was quoted inside
# skeletons ("Relax 'none stated...' by borrowing idle capacity"),
# and the farm object was the verb "protect".
from deep_mind import constraint_kind, problem_root
assert constraint_phrases(
    "student prepare for a difficult exam tomorrow") == \
    ["tomorrow", "difficult"]
assert constraint_phrases(
    "rain is uncertain and irrigation is costly") == \
    ["costly", "uncertain"]
assert [constraint_kind(c) for c in
        ("tomorrow", "uncertain", "low budget", "difficult")] == \
    ["time", "uncertainty", "resource", "difficulty"]
_root = problem_root(
    "farmer protect crops rain uncertain irrigation costly",
    ["farmer", "protect", "crops", "rain", "uncertain",
     "irrigation", "costly"], [])
assert _root["action"] == "protect" and _root["object"] == "crops", _root
assert _root["constraints"][0] == "uncertain", _root  # hedge before borrow
_mr = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t, _want in (
        ("How should a student prepare calmly for a difficult "
         "exam tomorrow?", "cutting scope"),
        ("How can a farmer protect crops when rain is uncertain "
         "and irrigation is costly?", "branches that pay either way"),
        ("How can a small tea shop get more customers on a low "
         "budget?", "borrowing idle capacity")):
    _r = think_task_fast(_mr, "test", _t)
    _sk = _r["inner_state"]["idea_skeletons"]
    assert "none stated" not in str(_sk), _sk
    # constraint-relax direction is emitted when the task is
    # answered; an abstention carries no generic skeleton
    if _r["status"] == "done":
        assert any(_want in x["core_concept"] for x in _sk), \
            (_t, [x["core_concept"] for x in _sk])
print("constraint kinds OK")
# constraint-relax names material memory actually holds, or stays
# an honest prior: cold seed fill must never be named as capacity
# ("borrow idle 'love'"), while a task-lit associate is named and
# two different warmed tasks relax around different material.
_relax = lambda r: next(x for x in r["inner_state"]["idea_skeletons"]
                        if x["method"] == "constraint-relax")
_cold = _relax(think_task_fast(
    Mind(Store(tempfile.mktemp(suffix=".db"))), "test",
    "How can a small tea shop get more customers on a low budget?"))
assert _cold["structure_source"] == "structural-prior", _cold
assert "love" not in _cold["core_concept"], _cold
_mw = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("tea shop customers return when welcome feels warm",
           "warm welcome brings regular customers to a tea shop",
           "rain water helps crops grow in farm soil",
           "farmers save rain water for crops in dry season"):
    think_task_fast(_mw, "test", _t)
_tea_r = _relax(think_task_fast(
    _mw, "test",
    "How can a small tea shop get more customers on a low budget?"))
_farm_r = _relax(think_task_fast(
    _mw, "test",
    "help farmers reduce water waste in farming with low budget"))
assert _tea_r["structure_source"] != "structural-prior", _tea_r
assert _tea_r["core_concept"] != _farm_r["core_concept"], \
    (_tea_r, _farm_r)
assert _tea_r["grounding_evidence"] and \
    _farm_r["grounding_evidence"], (_tea_r, _farm_r)
print("relax grounding OK", _tea_r["core_concept"], "|",
      _farm_r["core_concept"])
_mf = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("grow a small tea shop with low budget and regular customers",
           "tea shop customers return when welcome feels warm",
           "warm welcome brings regular customers to a tea shop",
           "rain water helps crops grow in farm soil",
           "farmers save rain water for crops in dry season"):
    think_task_fast(_mf, "test", _t)
_farm = think_task_fast(
    _mf, "test",
    "help farmers reduce water waste in farming with low budget")
_fw = [a["word"] for a in _farm["inner_state"]["associations"]]
assert _farm["inner_state"]["problem_root"]["constraints"] == \
    ["low budget"], _farm["inner_state"]["problem_root"]
assert not _farm["inner_state"]["problem_root"]["constraints_inferred"]
assert not ({"customers", "shop", "earn"} & set(_fw[:4])), _fw
assert "budget" not in _fw, _fw
assert not any("tea shop" in m["gist"] for m in
               _farm["inner_state"]["activated_memories"]), \
    _farm["inner_state"]["activated_memories"]
_tea2 = think_task_fast(
    _mf, "test", "grow a tea shop with low budget and more customers")
assert "welcome" in {a["word"] for a in
                      _tea2["inner_state"]["associations"]}
print("framing bridge OK farm:", _fw)
# support backfill migration: drop the column, reopen, counts return
_path = _m2.store.db_path
_m2.store.db.execute("ALTER TABLE nodes DROP COLUMN support")
_m2.store.db.commit()
assert Store(_path).node("tea")["support"] == 3
print("task learning OK", _bw, "| unrelated:", _cw)
# field inference: domain words leave "general" via lexicon +
# context propagation, so frames/diversity/bisociation can differ;
# inference alone never grounds a one-off word; news stays world.
from meaning import infer_fields, is_grounded
assert infer_fields(["tea", "shop", "customers"])["tea"] == "business"
assert infer_fields(["quokka", "rain"])["quokka"] == "general"  # 1 vote
assert infer_fields(["market", "students"], base_field="world") == \
    {"market": "world", "students": "world"}
_m3 = Mind(Store(tempfile.mktemp(suffix=".db")))
_m3.store.add_node("tea", field="general")  # pre-existing general node
_r = think_task_fast(_m3, "test",
                     "how can a small tea shop get more customers")
assert _m3.store.node("tea")["field"] == "business"  # upgraded
assert _m3.store.node("shop")["field"] == "business"
assert _r["learned"]["fields"].get("shop") == "business"
assert not is_grounded("shop", "business", support=1, visits=0,
                       connections=0)
think_task_fast(_m3, "test", "tea shop customers return when welcome warm")
think_task_fast(_m3, "test",
                "warm welcome brings regular customers to a tea shop")
# business associate must be grounded domain memory (welcome),
# not the task's own tea/shop/customers echoed back
_r3 = think_task_fast(_m3, "test",
                      "how can a small tea shop get more customers")
_fields3 = {a["field"] for a in _r3["inner_state"]["associations"]}
assert "business" in _fields3 and len(_fields3) >= 3, _fields3
assert all("(general)" not in c for c in _r3["candidates"]), \
    _r3["candidates"]
print("field inference OK", sorted(_fields3), _r3["candidates"][:2])
# field repair sweep: pre-inference memory stuck at "general" is
# repaired on Mind start (seed > lexicon > dominant neighbours);
# strong fields and glue verbs are never relabelled; idempotent.
_old = Store(tempfile.mktemp(suffix=".db"))
for _w in ("trust", "care", "life", "tea", "bakery", "quokka",
           "small", "after"):
    _old.add_node(_w, field="general")
_old.add_node("shop", field="business"); _old.add_node("customers", field="business")
_old.add_node("rain", field="nature"); _old.add_node("kremlin", field="world")
_old.add_node("life", field="education")  # weak sensed default
_old.add_node("students", field="education")
_old.link("bakery", "shop", 1.0); _old.link("bakery", "customers", 1.0)
_old.link("tea", "shop", 1.0); _old.link("tea", "customers", 1.0)
_old.link("quokka", "rain", 1.0)          # one neighbour: no label
_old.link("small", "shop", 1.0); _old.link("small", "customers", 1.0)
_m4 = Mind(_old)
assert _old.node("trust")["field"] == "feelings"
assert _old.node("care")["field"] == "feelings"
assert _old.node("life")["field"] == "life"
assert _old.node("tea")["field"] == "business"       # propagation
assert _old.node("bakery")["field"] == "business"    # propagation
assert _old.node("quokka")["field"] == "general"     # 1 vote only
assert _old.node("small")["field"] == "general"      # glue adjective
assert _old.node("kremlin")["field"] == "world"      # strong kept
assert _old.node("students")["field"] == "education"  # known = same
assert _old.repair_fields() == {"known": 0, "propagated": 0,
                                "names": 0}
# glue verbs/function words never become associates
for _ in range(3):
    _m4.observe("trust grows after people feel care and hope stays",
                source="agent")
_r4 = think_task_fast(_m4, "test", "how can people build trust")
_aw = [a["word"] for a in _r4["inner_state"]["associations"]]
assert not ({"after", "feel", "grows", "stays", "small"} & set(_aw)), _aw
print("field repair OK", _m4.field_repair, _aw)
# grounding evidence: visits (self-use) and links alone never ground;
# adjective/verb/adverb traces never become associates; everyday
# finance words carry their real field, not the sensed default.
assert not is_grounded("quokka", "general", support=0, visits=9,
                       connections=9)
assert not is_grounded("quokka", "general", support=1, visits=9,
                       connections=2)
assert is_grounded("quokka", "general", support=2)
assert is_grounded("quokka", "general", support=1, connections=5)
# book support is not living: corpus ingest raises support to 2 for
# every book word, which grounded obscure leaves ("commissary"
# degree 5 beside a tea shop) as if lived twice. Never-lived book
# words ground only as common integrated concepts (degree >=10);
# lived words ground by episodes. "card" is business vocabulary,
# not the corpus "feelings" tag that filled exam slates.
assert not is_grounded("commissary", "business", support=2,
                       connections=5, lived_support=0,
                       source="conceptnet")
assert is_grounded("market", "business", support=2, connections=22,
                   lived_support=0, source="conceptnet")
assert is_grounded("welcome", "business", support=3, connections=2,
                   lived_support=2, source="conceptnet")
assert not is_grounded("welcome", "business", support=2,
                       connections=2, lived_support=0,
                       source="conceptnet")
from meaning import is_concept, FIELD_LEXICON
assert not any(is_concept(w) for w in
               ("young", "invent", "completely", "distant", "fresh"))
assert FIELD_LEXICON["insurance"] == "business"
assert FIELD_LEXICON["card"] == "business"
_m5 = Mind(Store(tempfile.mktemp(suffix=".db")))
_m5.store.add_node("insurance", field="education")  # sensed default
_m5.store.add_node("young", field="education")
for _ in range(3):
    _m5.observe("young people invent completely fresh insurance ideas",
                source="knowledge")
_r5 = think_task_fast(_m5, "test", "how can young people trust insurance")
_aw5 = [a["word"] for a in _r5["inner_state"]["associations"]]
assert not ({"young", "invent", "completely", "fresh"} & set(_aw5)), _aw5
assert _m5.store.node("insurance")["field"] == "business"
print("grounding evidence OK", _aw5)
# book field is a prior, not a fact: corpus lexicographer vote
# tagged welcome="mind" / defeat="business" live, and the strong
# stored field froze forever against lived context. Until lived
# twice, lexicon or a >=2-vote lived context overrides the guess;
# a sensed channel default does not; the guess never votes.
assert infer_fields(["welcome", "shop", "customers"],
                    {"welcome": "mind", "shop": "business",
                     "customers": "business"},
                    book_fields={"welcome": "mind"})["welcome"] \
    == "business"
assert infer_fields(["welcome", "kremlin"], {"welcome": "mind"},
                    base_field="world",
                    book_fields={"welcome": "mind"})["welcome"] \
    == "mind"  # news default cannot relabel a book word
assert infer_fields(["card", "students"], {"card": "feelings"},
                    book_fields={"card": "feelings"})["card"] \
    == "business"  # lexicon beats the guess
_m5b = Mind(Store(tempfile.mktemp(suffix=".db")))
_m5b.store.db.execute(
    "INSERT INTO nodes(name,field,support,source) VALUES"
    "('welcome','mind',2,'conceptnet'),"
    "('defeat','business',2,'conceptnet')")
_m5b.store.db.commit()
_r5b = _m5b.observe("customers feel welcome in the tea shop",
                    source="agent-task")
assert _m5b.store.node("welcome")["field"] == "business", \
    _m5b.store.node("welcome")
assert _r5b["fields"].get("welcome") == "business", _r5b["fields"]
_m5b.observe("students fear defeat before the exam",
             source="agent-task")
assert _m5b.store.node("defeat")["field"] == "education", \
    _m5b.store.node("defeat")
# lived twice in one field: the field settles, later context in
# another field no longer relabels it
_m5b.observe("warm welcome brings customers to the shop",
             source="agent-task")
_m5b.observe("welcome home family children morning",
             source="agent")
assert _m5b.store.node("welcome")["field"] == "business", \
    _m5b.store.node("welcome")
print("book-field prior OK")
# proper/coined names: not concepts from any source, however often
# lived; sentence-initial and Title-Case capitals prove nothing;
# a common noun written lowercase repeatedly is rehabilitated.
from meaning import proper_nouns
assert proper_nouns("the team Zorblax gives parents dignity") == \
    {"zorblax"}
assert proper_nouns("Customers love warm tea. Customers return") \
    == set()
assert proper_nouns("Weekly Sports Quiz Final Round Tonight") == set()
assert proper_nouns("build Trust with customers") == set()  # lexicon
_m6 = Mind(Store(tempfile.mktemp(suffix=".db")))
_m6.store.add_node("zorblax", field="education")  # pre-existing junk
for _t in ("the team Zorblax gives parents monthly dignity",
           "a Zorblax card protects nominee rights for families",
           "zorblax was mentioned once in lowercase here"):
    _m6.observe(_t, source="agent-report")
assert _m6.store.node("zorblax")["field"] == "name", \
    _m6.store.node("zorblax")
_r6 = think_task_fast(_m6, "test",
                      "how can young people trust insurance for parents")
_aw6 = [a["word"] for a in _r6["inner_state"]["associations"]]
assert "zorblax" not in _aw6, _aw6
assert all("zorblax" not in c for c in _r6["candidates"])
# rehabilitation: emphatic capital once, then lived lowercase
_m6.observe("sell Brindle near the station every morning", source="agent")
assert _m6.store.node("brindle")["field"] == "name"
for _t in ("brindle tastes warm with milk", "people drink brindle daily",
           "hot brindle brings regular customers"):
    _m6.observe(_t, source="agent")
assert _m6.store.node("brindle")["field"] != "name", _m6.store.node("brindle")
# English-only: chai is a refused token, never ingested as a node
_obs6 = _m6.observe("hot chai brings regular customers", source="agent")
assert _obs6["status"] == "low_confidence", _obs6
assert _m6.store.node("chai") is None
print("proper names OK", _aw6)
# skeleton structure is lived, not the hand-written field sentence:
# relation/memory content transfers; no structure = labelled prior.
# Adjective lexicon words (daily/honest) are not concepts; relation
# endpoints must be concepts too.
assert not is_concept("daily") and not is_concept("honest")
assert extract_relations("people keep promises so friends feel safe") == [] or all(
    is_concept(a) and is_concept(b) for a, _, b, _ in
    extract_relations("people keep promises so friends feel safe"))
from deep_mind import idea_skeletons, FIELD_FRAME
_root = {"object": "shop", "action": "get",
         "constraints": ["little effort"],
         "real_need_underneath": "belonging"}
_assoc = [{"word": "trust", "field": "feelings", "strength": 0.9,
           "why": "lit"},
          {"word": "rain", "field": "nature", "strength": 0.8,
           "why": "lit"},
          {"word": "music", "field": "art", "strength": 0.7,
           "why": "lit"}]
_rels = {"trust": [{"a": "promises", "rel": "cause", "b": "trust"}],
         "rain": [{"a": "rain", "rel": "cause", "b": "crops"}]}
_sk = idea_skeletons("get customers", ["customers"], _root, _assoc,
                     [], _rels)
_bi = [x for x in _sk if x["method"] == "bisociation"]
assert _bi and all(x["structure_source"] == "relation" for x in _bi), _bi
assert any("promises" in x["mechanism"] for x in _bi), _bi
assert not any(FIELD_FRAME["feelings"] in x["mechanism"] or
               FIELD_FRAME["nature"] in x["mechanism"] for x in _bi), _bi
_sk2 = idea_skeletons("get customers", ["customers"], _root, _assoc,
                      [], {})
_bi2 = [x for x in _sk2 if x["method"] == "bisociation"]
assert _bi2 and all(x["structure_source"] == "field-prior"
                    and "weak" in x["mechanism"]
                    and "prior" in x["mechanism"] for x in _bi2), _bi2
assert max(x["score"] for x in _bi) > max(x["score"] for x in _bi2)
print("lived skeleton structure OK", [x["mechanism"][:70] for x in _bi])
# inversion causes are earned, not the same five hand-written
# causes + identical core on every task, scored grounded by fiat.
_inv_prior = [x for x in _sk2 if x["method"] == "inversion"][0]
assert _inv_prior["structure_source"] == "structural-prior", _inv_prior
assert "little effort" in _inv_prior["mechanism"], _inv_prior
assert "Guarantee failure" not in _inv_prior["core_concept"]
_root_time = dict(_root, object="exam", action="help",
                  constraints=["tomorrow"],
                  real_need_underneath="safety")
_inv_time = [x for x in idea_skeletons(
    "help student", ["student"], _root_time, _assoc, [], {})
    if x["method"] == "inversion"][0]
assert _inv_time["core_concept"] != _inv_prior["core_concept"], \
    (_inv_time, _inv_prior)
assert "tomorrow" in _inv_time["core_concept"] or \
    "tomorrow" in _inv_time["mechanism"], _inv_time
# lived protective arrow (practice prevents fear) outranks priors
# and is cited; bisociation core names its structure, not a frame.
_rels_inv = {"practice": [{"a": "practice", "rel": "opposite",
                           "b": "fear"}],
             "trust": [{"a": "promises", "rel": "cause",
                        "b": "trust"}]}
_assoc_inv = [{"word": "practice", "field": "education",
               "strength": 0.9, "why": "lit"}] + _assoc
_sk_inv = idea_skeletons("help student", ["student"], _root_time,
                         _assoc_inv, [], _rels_inv)
_inv_live = [x for x in _sk_inv if x["method"] == "inversion"][0]
assert _inv_live["structure_source"] == "relation", _inv_live
assert "losing practice" in _inv_live["core_concept"], _inv_live
assert _inv_live["failure_causes"][0]["evidence"] == \
    "practice --opposite--> fear", _inv_live
assert _inv_live["score"] > _inv_time["score"], \
    (_inv_live, _inv_time)
assert any(("against" in x["core_concept"]
            or "trigger" in x["core_concept"])
           and "the engine" not in x["core_concept"]
           for x in _sk_inv if x["method"] == "bisociation"), _sk_inv
# lived failure marker beats relation/prior causes
_inv_fail = [x for x in idea_skeletons(
    "get customers", ["customers"], _root, _assoc, [], _rels,
    failures=[{"thought": "coupons brought crowds who never "
               "returned", "outcome": -1.0}])
    if x["method"] == "inversion"][0]
assert _inv_fail["structure_source"] == "failure-memory", _inv_fail
assert "coupons brought crowds" in _inv_fail["mechanism"], _inv_fail
# method diversity survives honest prior scoring
assert {x["method"] for x in _sk2} >= \
    {"bisociation", "inversion", "constraint-relax"}, _sk2
print("inversion evidence OK", _inv_live["core_concept"], "|",
      _inv_prior["core_concept"])
# inversion tails name memory material instead of the same three
# sentences on every task; no evidence -> honest priors (above).
_inv_warm = [x for x in _sk if x["method"] == "inversion"][0]
_labels = [c["label"] for c in _inv_warm["failure_causes"]]
assert any("ignoring belonging ('trust')" == l for l in _labels), \
    _labels
assert any("rain' -> 'crops'" in l for l in _labels), _labels
assert "ignoring belonging" not in _labels, _labels
assert _inv_warm["structure_source"] == "relation", _inv_warm
assert "grounds" in _inv_warm["why_it_works"], _inv_warm
# a different warmed task inverts different named material
_assoc_farm = [{"word": "water", "field": "nature",
                "strength": 0.9, "why": "lit"},
               {"word": "food", "field": "life",
                "strength": 0.8, "why": "lit"}]
_root_farm = dict(_root, object="crops", action="protect",
                  constraints=["uncertain"],
                  real_need_underneath="security")
_inv_farm = [x for x in idea_skeletons(
    "protect crops", ["crops"], _root_farm, _assoc_farm, [],
    {"water": [{"a": "water", "rel": "cause", "b": "food"}],
     "food": [{"a": "food", "rel": "cause", "b": "energy"}]})
    if x["method"] == "inversion"][0]
assert [c["label"] for c in _inv_farm["failure_causes"]] != \
    _labels, (_inv_farm, _labels)
assert any("food" in c["label"]
           for c in _inv_farm["failure_causes"]), _inv_farm
print("inversion tails OK", _labels, "|",
      [c["label"] for c in _inv_farm["failure_causes"]])
# the wall cause names the material it would waste, and the
# need-carrier can be a task word memory holds evidence for --
# not only an associate. Bare associates name parts but never
# become idle capacity/poles, and never lift the source label.
_assoc_wall = [{"word": "road", "field": "world", "strength": 0.9,
                "why": "lit"},
               {"word": "music", "field": "art", "strength": 0.7,
                "why": "lit"}]
_root_wall = dict(_root, constraints=["low budget"])
_inv_wall = [x for x in idea_skeletons(
    "get customers", ["customers"], _root_wall, _assoc_wall, [],
    {"road": [{"a": "road", "rel": "used-for", "b": "travelers",
               "evidence": "conceptnet:used-for"}],
     "customers": [{"a": "welcome", "rel": "cause",
                    "b": "customers"}]})
    if x["method"] == "inversion"][0]
_wlabels = [c["label"] for c in _inv_wall["failure_causes"]]
assert any("ignoring idle 'travelers'" in l for l in _wlabels), \
    _wlabels
assert any(l == "ignoring belonging ('customers')"
           for l in _wlabels), _wlabels
_wall_cause = [c for c in _inv_wall["failure_causes"]
               if "idle" in c["label"]][0]
assert _wall_cause["source"] == "book-relation" and \
    _wall_cause["evidence"] == "road --used-for--> travelers", \
    _wall_cause
# cold: same wall kind, no arrows -> generic prior, no invented
# idle capacity from bare associates, carrier stays a prior
_inv_cold_wall = [x for x in idea_skeletons(
    "get customers", ["customers"], _root_wall, _assoc_wall,
    [], {}) if x["method"] == "inversion"][0]
_clabels = [c["label"] for c in _inv_cold_wall["failure_causes"]]
assert "owning past low budget" in _clabels, _clabels
assert "ignoring belonging" in _clabels, _clabels
assert _inv_cold_wall["structure_source"] == "structural-prior"
# a deadline wall names its parts from associates, still prior
_inv_time_wall = [x for x in idea_skeletons(
    "help student", ["student"], _root_time, _assoc, [], {})
    if x["method"] == "inversion"][0]
assert any("spending tomorrow evenly across 'trust'" in c["label"]
           and c["source"] == "structural-prior"
           for c in _inv_time_wall["failure_causes"]), _inv_time_wall
print("inversion wall+carrier OK", _wlabels, "|", _clabels)
# pushing tail needs a mechanism arrow: a book part/similar link
# is placement, not structure to change -- it stays an honest
# prior. A book requires arrow qualifies, cause is reserved
# for the repeat-loop tail, lived composition still qualifies.
_inv_place = [x for x in idea_skeletons(
    "get customers", ["customers"], _root_wall, _assoc_wall, [],
    {"road": [{"a": "bend", "rel": "part", "b": "road",
               "evidence": "conceptnet:part"},
              {"a": "road", "rel": "similar", "b": "street",
               "evidence": "wordnet:similar"}]})
    if x["method"] == "inversion"][0]
_plabels = [c["label"] for c in _inv_place["failure_causes"]]
assert any(l.startswith("pushing") and "bend" not in l
           and "street" not in l for l in _plabels), _plabels
_push_place = [c for c in _inv_place["failure_causes"]
               if c["label"].startswith("pushing")][0]
assert _push_place["source"] == "structural-prior", _push_place
_inv_mech = [x for x in idea_skeletons(
    "get customers", ["customers"], _root_wall, _assoc_wall, [],
    {"road": [{"a": "bend", "rel": "part", "b": "road",
               "evidence": "conceptnet:part"},
              {"a": "road", "rel": "cause", "b": "travelers",
               "evidence": "conceptnet:cause"},
              {"a": "road", "rel": "requires", "b": "surface",
               "evidence": "conceptnet:requires"}]})
    if x["method"] == "inversion"][0]
_mlabels = [c["label"] for c in _inv_mech["failure_causes"]]
assert any("'road' -> 'surface'" in l for l in _mlabels), _mlabels
assert any("no 'travelers' loop" in l for l in _mlabels), _mlabels
_inv_lived_part = [x for x in idea_skeletons(
    "get customers", ["customers"], _root_wall, _assoc_wall, [],
    {"road": [{"a": "bend", "rel": "part", "b": "road"}]})
    if x["method"] == "inversion"][0]
assert any("'bend' -> 'road'" in c["label"]
           for c in _inv_lived_part["failure_causes"]), \
    _inv_lived_part
print("inversion pushing mechanism OK", _plabels, "|", _mlabels)
# failure memory must be domain-anchored: one stray chain word
# (associate, hub, or diluted in a long chain) is not relevance.
_ms = Store(tempfile.mktemp(suffix=".db"))
_ms.add_marker("unrelated attempt failed", ["confidence", "attempt",
               "words", "template", "fourth", "build"], "seek", -1.0)
_ms.add_marker("coupons crowds never returned",
               ["coupons", "customers", "crowds"], "care", -1.0)
_ms.add_marker("hub only", ["trust", "care"], "care", -1.0)
_q = ["exam", "confidence", "trust", "care", "customers"]
assert _ms.negative_markers(_q, anchor_words=["exam", "confidence"]) \
    == [], _ms.negative_markers(_q, anchor_words=["exam", "confidence"])
_hit = _ms.negative_markers(_q, anchor_words=["customers", "shop"])
assert [m["thought"] for m in _hit] == \
    ["coupons crowds never returned"], _hit
assert _hit[0]["matched_words"] == ["customers"] \
    and _hit[0]["relevance"] >= 2.0, _hit
# two specific associates qualify without any task-word match
_ms.add_marker("market rain spoiled stock", ["market", "rain", "stock"],
               "safety", -0.8)
assert any(m["thought"].startswith("market rain") for m in
           _ms.negative_markers(["shop"] + ["market", "rain"],
                                anchor_words=["shop"]))
# somatic bias: relevance-weighted and need-aware. A specific
# same-need failure steers hard; a hub-only or cross-need marker
# is weak evidence, and a stray word in a long chain near none.
assert _ms.marker_bias(["customers"], need="care") <= -0.15, \
    _ms.marker_bias(["customers"], need="care")
assert abs(_ms.marker_bias(["customers"], need="seek")) < \
    abs(_ms.marker_bias(["customers"], need="care")) * 0.6
assert abs(_ms.marker_bias(["trust"], need="care")) <= 0.06, \
    _ms.marker_bias(["trust"], need="care")
assert abs(_ms.marker_bias(["confidence"], need="seek")) <= 0.05, \
    _ms.marker_bias(["confidence"], need="seek")
assert _ms.marker_bias(["unseenword"], need="care") == 0.0
print("somatic bias anchoring OK",
      _ms.marker_bias(["customers"], need="care"),
      _ms.marker_bias(["customers"], need="seek"),
      _ms.marker_bias(["trust"], need="care"))
# recombination core names the joined structures, not a frame
_rec = [x for x in _sk_inv if x["method"] == "recombination"]
assert _rec and "two loops, one offer" not in _rec[0]["core_concept"], _rec
assert _rec[0]["core_concept"].startswith("Join "), _rec
print("marker anchoring + recombination core OK",
      _rec[0]["core_concept"])
# book relations: typed beyond the lived five, labelled book --
# never "lived arrow", and the core names the actual link.
_book = {"classroom": [{"a": "classroom", "rel": "location",
                        "b": "school",
                        "evidence": "conceptnet:classroom"}]}
_assoc_book = [{"word": "classroom", "field": "education",
                "strength": 0.9, "why": "lit"}] + _assoc
_sk_book = idea_skeletons("help student", ["student"], _root_time,
                          _assoc_book, [], _book)
_bi_book = [x for x in _sk_book if x["method"] == "bisociation"
            and "classroom" in x["core_concept"]]
assert _bi_book and _bi_book[0]["structure_source"] == \
    "book-relation", _sk_book
assert "where 'school' already is" in _bi_book[0]["core_concept"]
assert "lived arrow" not in _bi_book[0]["mechanism"], _bi_book
assert "book link" in _bi_book[0]["mechanism"], _bi_book
print("book relation honesty OK", _bi_book[0]["core_concept"])
# vague book links are not structure: related/context/derived/
# manner assert company, not mechanism. market --related--> shop
# was a live bisociation core repeating itself; a specific arrow
# in the same list must win, and vague-only means honest prior.
from deep_mind import _usable_rels, is_structure_rel
_vague = [{"a": "market", "rel": "related", "b": "shop",
           "evidence": "conceptnet:market", "weight": 9},
          {"a": "antique", "rel": "manner", "b": "shop",
           "evidence": "conceptnet:antique", "weight": 9}]
assert _usable_rels("shop", _vague) == []
assert not any(is_structure_rel(r) for r in _vague)
_mixed = _vague + [{"a": "cashier", "rel": "location", "b": "shop",
                    "evidence": "conceptnet:cashier", "weight": 1},
                   {"a": "bakery", "rel": "isa", "b": "shop",
                    "evidence": "conceptnet:bakery", "weight": 9}]
# the specific arrow wins for its own subject (cashier); for
# shop it is a reverse book placement (see below), not structure
assert [r["rel"] for r in _usable_rels("cashier", _mixed)] == \
    ["location"], _usable_rels("cashier", _mixed)
assert _usable_rels("shop", _mixed) == []
# category links are classification, not mechanism: customer
# --isa--> consumer was the top live tea-shop idea. isa-only
# means honest field prior, never a "kind of" core.
_isa_only = [{"a": "customer", "rel": "isa", "b": "consumer",
              "evidence": "conceptnet:customer", "weight": 9}]
assert _usable_rels("consumer", _isa_only) == []
assert not is_structure_rel(_isa_only[0])
_sk_isa = idea_skeletons(
    "get customers", ["customers"], _root,
    [{"word": "consumer", "field": "business", "strength": 0.9,
      "why": "lit"}] + _assoc, [], {"consumer": _isa_only})
assert not any("kind of" in x["core_concept"] for x in _sk_isa), \
    _sk_isa
assert all(x["structure_source"] == "field-prior"
           for x in _sk_isa if x["method"] == "bisociation"
           and "consumer" in x["core_concept"]), _sk_isa
print("category relation honesty OK")
# containment into the task itself is tautology, not mechanism:
# cashier --location--> shop headed a live tea-shop answer
# ("Stage 'cashier' where 'shop' already is"). The same link to
# a place outside the task is a real staging move and stays.
from deep_mind import is_tautological_containment
_cashier = [{"a": "cashier", "rel": "location", "b": "shop",
             "evidence": "conceptnet:cashier", "weight": 9}]
assert _usable_rels("cashier", _cashier, ["tea", "shop"]) == []
assert [r["rel"] for r in _usable_rels(
    "cashier", _cashier, ["student"])] == ["location"]
assert is_tautological_containment(_cashier[0], ["shops"])
assert not is_tautological_containment(
    {"a": "trust", "rel": "cause", "b": "shop"}, ["shop"])
_sk_cash = idea_skeletons(
    "attract customers to tea shop", ["tea", "shop", "customers"],
    _root,
    [{"word": "cashier", "field": "business", "strength": 0.9,
      "why": "lit"}] + _assoc, [], {"cashier": _cashier})
assert not any("where 'shop' already is" in x["core_concept"]
               for x in _sk_cash), _sk_cash
assert all(x["structure_source"] == "field-prior"
           for x in _sk_cash if x["method"] == "bisociation"
           and "cashier" in x["core_concept"]), _sk_cash
print("containment tautology honesty OK")
# definitional echo beyond containment: land --used-for-->
# farming and cashier --location--> market headed live answers
# while farming/market were already on the slate. A definitional
# link transfers only to a NEW endpoint; a causal arrow inside
# the slate still names a mechanism and stays.
from deep_mind import is_definitional_echo
_land = [{"a": "land", "rel": "used-for", "b": "farming",
          "evidence": "conceptnet:land", "weight": 9}]
assert _usable_rels("land", _land, ["farmers", "farming"]) == []
assert [r["rel"] for r in _usable_rels(
    "land", _land, ["students"])] == ["used-for"]
assert is_definitional_echo(_land[0], ["farming"])
assert not is_definitional_echo(
    {"a": "trust", "rel": "cause", "b": "loyalty"}, ["loyalty"])
assert [r["rel"] for r in _usable_rels(
    "trust", [{"a": "trust", "rel": "cause", "b": "loyalty",
               "evidence": "lived", "weight": 1}],
    ["loyalty"])] == ["cause"]
_sk_land = idea_skeletons(
    "farmers harvest waste", ["farmers", "harvest", "waste"],
    _root,
    [{"word": "land", "field": "nature", "strength": 0.9,
      "why": "lit"},
     {"word": "farming", "field": "nature", "strength": 0.8,
      "why": "lit"}] + _assoc, [], {"land": _land})
assert not any("to work for 'farming'" in x["core_concept"]
               for x in _sk_land), _sk_land
print("definitional echo honesty OK")
# reverse definitional book arrows name an unactivated subject:
# toilet --used-for--> waste headed a live farm answer, watch
# --used-for--> time was idle capacity borrowed on an exam task,
# banks --has--> customers an empty-shop core. The associate's
# own outgoing arrow, a component part, and lived arrows stay.
_rev_book = [
    {"a": "toilet", "rel": "used-for", "b": "waste",
     "evidence": "conceptnet:toilet", "weight": 9},
    {"a": "watch", "rel": "used-for", "b": "time",
     "evidence": "conceptnet:watch", "weight": 9},
    {"a": "banks", "rel": "has", "b": "customers",
     "evidence": "conceptnet:banks", "weight": 9}]
assert _usable_rels("waste", _rev_book, ["farmer"]) == []
assert _usable_rels("time", _rev_book, ["student"]) == []
assert _usable_rels("customers", _rev_book, ["shop"]) == []
assert [r["rel"] for r in _usable_rels(
    "road", [{"a": "road", "rel": "used-for", "b": "travelers",
              "evidence": "conceptnet:road"}],
    ["customers"])] == ["used-for"]
assert [r["rel"] for r in _usable_rels(
    "farming", [{"a": "harvest", "rel": "part", "b": "farming",
                 "evidence": "conceptnet:harvest"}],
    ["farmer"])] == ["part"]
assert [r["rel"] for r in _usable_rels(
    "waste", [{"a": "toilet", "rel": "used-for", "b": "waste",
               "evidence": "lived"}],
    ["farmer"])] == ["used-for"]
_sk_rev = idea_skeletons(
    "help farmer save water", ["farmer", "water"], _root_farm,
    [{"word": "waste", "field": "nature", "strength": 0.9,
      "why": "lit"}] + _assoc_farm, [],
    {"waste": _rev_book[:1]})
assert not any("toilet" in x["core_concept"]
               or "toilet" in x["mechanism"] for x in _sk_rev), \
    _sk_rev
_root_exam = dict(_root_time, constraints=["without fear"])
_sk_watch = idea_skeletons(
    "help student pass exam", ["student", "exam"], _root_exam,
    [{"word": "time", "field": "life", "strength": 0.9,
      "why": "lit"}] + _assoc, [], {"time": _rev_book[1:2]})
assert not any("watch" in x["core_concept"]
               or "watch" in x["mechanism"]
               for x in _sk_watch), _sk_watch
print("reverse definitional subject honesty OK")
# object-side book arrows beyond the definitional set are the
# same flaw: fiddle --requires--> practice was cited on a live
# exam task. The associate as prerequisite/goal/block/step of
# an unactivated subject is about that subject; the associate's
# own outgoing arrow, a subject the task holds, and lived
# arrows stay.
for _rel in ("requires", "capable", "goal", "desires",
             "causes-desire", "blocked-by", "symbol",
             "created-by", "entails", "receives", "subevent"):
    assert _usable_rels(
        "practice",
        [{"a": "fiddle", "rel": _rel, "b": "practice",
          "evidence": "conceptnet:fiddle"}],
        ["student", "exam"]) == [], _rel
assert [r["rel"] for r in _usable_rels(
    "practice",
    [{"a": "exam", "rel": "requires", "b": "practice",
      "evidence": "conceptnet:exam"}],
    ["student", "exam"])] == ["requires"]
assert [r["rel"] for r in _usable_rels(
    "practice",
    [{"a": "practice", "rel": "requires", "b": "patience",
      "evidence": "conceptnet:practice"}],
    ["student", "exam"])] == ["requires"]
assert [r["rel"] for r in _usable_rels(
    "practice",
    [{"a": "fiddle", "rel": "requires", "b": "practice",
      "evidence": "lived"}],
    ["student", "exam"])] == ["requires"]
_sk_fiddle = idea_skeletons(
    "help student pass exam", ["student", "exam"], _root_exam,
    [{"word": "practice", "field": "education", "strength": 0.9,
      "why": "lit"}] + _assoc, [],
    {"practice": [{"a": "fiddle", "rel": "requires",
                   "b": "practice",
                   "evidence": "conceptnet:fiddle"}]})
assert not any("fiddle" in x["core_concept"]
               or "fiddle" in x["mechanism"]
               for x in _sk_fiddle), _sk_fiddle
# book similar is near-synonymy, not analogy: bubble ~ burp
# headed a live tea-shop slate at composition rank. Lived
# similarity keeps analogy rank; book similar is not
# structure at all (like isa, it explains why a word lit).
from deep_mind import _structure_rank as _sr_sim
assert _sr_sim("bubble", {"bubble": [
    {"a": "bubble", "rel": "similar", "b": "burp",
     "evidence": "wordnet:similar"}]}, [], ["tea"]) == 0.0
assert not is_structure_rel(
    {"a": "occupation", "rel": "similar", "b": "business",
     "evidence": "conceptnet:similar"})
assert _sr_sim("music", {"music": [
    {"a": "music", "rel": "similar", "b": "language",
     "evidence": "lived"}]}, [], ["tea"]) == 1.5
_sk_bubble = idea_skeletons(
    "get customers for tea shop", ["customers", "tea", "shop"],
    _root,
    [{"word": "bubble", "field": "nature", "strength": 0.95,
      "why": "lit"},
     {"word": "road", "field": "world", "strength": 0.5,
      "why": "lit"}] + _assoc, [],
    {"bubble": [{"a": "bubble", "rel": "similar", "b": "burp",
                 "evidence": "wordnet:similar"}],
     "road": [{"a": "road", "rel": "used-for", "b": "travelers",
               "evidence": "conceptnet:road"}]})
_bi_bubble = [x for x in _sk_bubble
              if x["method"] == "bisociation"]
assert _bi_bubble and "burp" not in _bi_bubble[0]["core_concept"], \
    _bi_bubble
print("object-side book arrow + book-similar honesty OK")
# a capability/desire whose object is harm is risk knowledge,
# not a mechanism to stage: animals --capable--> bite headed a
# live farm answer ("let animals do what it can do: bite",
# 0.793). Useful capabilities stay structure; lived harm
# arrows are warnings too, never patterns to repeat.
for _ev in ("conceptnet:animals", "lived"):
    assert not is_structure_rel(
        {"a": "animals", "rel": "capable", "b": "bite",
         "evidence": _ev}), _ev
    assert _usable_rels(
        "animals",
        [{"a": "animals", "rel": "capable", "b": "bite",
          "evidence": _ev}], ["farm"]) == [], _ev
assert not is_structure_rel(
    {"a": "dog", "rel": "desires", "b": "attack",
     "evidence": "conceptnet:dog"})
assert [r["rel"] for r in _usable_rels(
    "dog", [{"a": "dog", "rel": "capable", "b": "guard",
             "evidence": "conceptnet:dog"}], ["farm"])] == ["capable"]
_sk_bite = idea_skeletons(
    "help farmer earn more", ["farmer", "farm"], _root_farm,
    [{"word": "animals", "field": "nature", "strength": 0.95,
      "why": "lit"}] + _assoc_farm, [],
    {"animals": [{"a": "animals", "rel": "capable", "b": "bite",
                  "evidence": "conceptnet:animals"}]})
assert not any("bite" in x["core_concept"]
               or "bite" in x["mechanism"] for x in _sk_bite), \
    _sk_bite
print("harmful capability honesty OK")
# placement-only structure is weak structure: water --location-->
# rain headed a live farm answer at full grounded bonus. A causal
# arrow at lower strength must outrank it for the bisociation
# slate, and its score must show the weaker grounding.
from deep_mind import _structure_rank
_place = {"water": [{"a": "water", "rel": "location", "b": "rain",
                     "evidence": "conceptnet:water", "weight": 9}],
          "trust": [{"a": "trust", "rel": "cause", "b": "loyalty",
                     "evidence": "lived", "weight": 1}]}
assert _structure_rank("water", _place, [], ["farmers"]) == 0.5
assert _structure_rank("trust", _place, [], ["farmers"]) == 3.0
assert _structure_rank("ghost", _place, [], ["farmers"]) == 0.0
_sk_place = idea_skeletons(
    "farmers harvest", ["farmers", "harvest"], _root,
    [{"word": "water", "field": "nature", "strength": 0.95,
      "why": "lit"},
     {"word": "trust", "field": "feelings", "strength": 0.5,
      "why": "lit"}] + _assoc, [], _place)
_bi_place = [x for x in _sk_place if x["method"] == "bisociation"]
assert _bi_place and "trust" in _bi_place[0]["core_concept"], \
    _bi_place
assert _bi_place[0]["structure_rank"] == 3.0, _bi_place
_water_bi = [x for x in _bi_place if "water" in x["core_concept"]]
if _water_bi:
    assert _water_bi[0]["structure_rank"] == 0.5
    assert _water_bi[0]["score"] < _bi_place[0]["score"]
print("placement rank honesty OK",
      [(x["core_concept"][:40], x["structure_rank"], x["score"])
       for x in _bi_place])
_assoc_vague = [{"word": "market", "field": "business",
                 "strength": 0.9, "why": "lit"}] + _assoc
_sk_vague = idea_skeletons("get customers", ["customers"], _root,
                           _assoc_vague, [],
                           {"market": [_vague[0]]})
assert not any("--related-->" in x["core_concept"]
               or "--related-->" in x["mechanism"]
               for x in _sk_vague), _sk_vague
assert all(x["structure_source"] == "field-prior"
           for x in _sk_vague if x["method"] == "bisociation"
           and "market" in x["core_concept"]), _sk_vague
print("vague relation honesty OK")
# closed-class function words are grammar, not concepts: "does" was a
# live associate. They must not be concepts, nodes, or learned words.
from predict import words_of as _words_of
for _fw in ("does", "did", "will", "would", "should", "they",
            "which", "through", "without", "although"):
    assert not is_concept(_fw), _fw
assert _words_of("what does trust do when people will return") == \
    ["trust", "people", "return"], _words_of(
        "what does trust do when people will return")
_m7 = Mind(Store(tempfile.mktemp(suffix=".db")))
_obs7 = _m7.observe("what does a shop do when customers will not "
                    "return through the week", source="agent-task")
assert "does" not in _obs7["learned_words"], _obs7
assert _m7.store.node("does") is None
_r7 = think_task_fast(_m7, "test",
                      "what does a tea shop do so customers return")
assert "does" not in [a["word"] for a in
                      _r7["inner_state"]["associations"]]
# a prior request is not a lived pattern; a report is. Substring
# mentions ("care" in "scared") lend no structure either.
_req = [{"gist": "how does trust help a tea shop", "source": "agent-task"}]
_sk3 = idea_skeletons("get customers", ["customers"], _root, _assoc,
                      _req, {})
assert all(x["structure_source"] == "field-prior" for x in _sk3
           if x["method"] == "bisociation"), _sk3
assert not any("how does trust" in x["mechanism"] for x in _sk3)
_rep = [{"gist": "regulars returned because trust was kept daily",
         "source": "agent-report"}]
_sk4 = idea_skeletons("get customers", ["customers"], _root, _assoc,
                      _rep, {})
assert any(x["structure_source"] == "memory" for x in _sk4
           if x["method"] == "bisociation"), _sk4
_sub = [{"gist": "the student felt scared before exams",
         "source": "agent-report"}]
_care = [{"word": "care", "field": "feelings", "strength": 0.9,
          "why": "lit"}] + _assoc[1:]
_sk5 = idea_skeletons("help student", ["student"], _root, _care,
                      _sub, {})
assert all(x["structure_source"] != "memory" for x in _sk5
           if x["method"] == "bisociation"), _sk5
print("function words + request echo OK")
# feelings do work: input is appraised (threat lowers safety, it
# used to raise it), mood persists across restart, and deficits
# steer associates + skeleton ranking (same task, two moods ->
# different top idea). Removing feelings must change thinking.
_m8 = Mind(Store(tempfile.mktemp(suffix=".db")))
_s0 = _m8.homeo.v["safety"]
_o8 = _m8.observe("the student is scared and afraid of pain and danger",
                  source="agent")
assert _o8["appraisal"]["threat"] > 0.5 and _o8["appraisal"]["valence"] < 0
assert _m8.homeo.v["safety"] < _s0, (_s0, _m8.homeo.v["safety"])
_m8b = Mind(Store(_m8.store.db_path))  # restart: mood survives
assert abs(_m8b.homeo.v["safety"] - _m8.homeo.v["safety"]) < 0.01
def _mood(mood):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    for t in ("customers return when tea tastes warm and welcome",
              "trust grows when people keep promises so friends feel safe",
              "rain helps crops grow because water reaches fields"):
        m.observe(t, source="agent")
    m.homeo.v.update(mood)
    return think_task_fast(
        m, "test", "how can a small tea shop get more customers "
                   "with low budget")
_safe = _mood({"safety": 0.05, "calm": 0.2})
_play = _mood({"play": 0.02, "seek": 0.05, "safety": 0.75})
assert _safe["inner_state"]["idea_skeletons"][0]["method"] == "inversion"
assert _play["inner_state"]["idea_skeletons"][0]["method"] in \
    ("bisociation", "recombination")
assert (_safe["inner_state"]["idea_skeletons"][0]["core_concept"]
        != _play["inner_state"]["idea_skeletons"][0]["core_concept"])
assert [a["word"] for a in _safe["inner_state"]["associations"]] != \
    [a["word"] for a in _play["inner_state"]["associations"]]
_fd = _safe["inner_state"]["feelings_deep"]
assert _fd["appraisal"] and _fd["steering"]["risk_appetite"] == 0.0
assert _play["inner_state"]["feelings_deep"]["steering"][
    "risk_appetite"] > 0.5
assert all("feeling_fit" in sk
           for sk in _safe["inner_state"]["idea_skeletons"])
print("feelings steer + persist OK",
      _safe["inner_state"]["idea_skeletons"][0]["core_concept"][:40], "|",
      _play["inner_state"]["idea_skeletons"][0]["core_concept"][:40])
# satiation: live needs all pinned at 1.0 (deficits 0, steering
# dead). Rotation serving + friendly input must NOT saturate;
# a saturated restore must decay back to real deficits.
from homeostasis import Homeostasis as _Homeo, NEEDS as _NEEDS
_h9 = _Homeo()
for _i in range(500):
    _h9.tick(); _h9.serve(_NEEDS[_i % 7], .09)
    _h9.feel(["customers", "welcome", "return"])
assert max(_h9.v.values()) < 0.85, _h9.v
assert sum(_h9.deficits().values()) > 0.03, _h9.deficits()
assert _h9.steering()["method_bias"], _h9.steering()
_h9.v = {k: 1.0 for k in _NEEDS}
for _i in range(60):
    _h9.tick()
assert sum(_h9.deficits().values()) > 0.5, _h9.deficits()
print("satiation OK", {k: round(v, 2) for k, v in _h9.v.items()})
# fill relevance: frequent sensed domain words the task never
# activated must not top its associates (forbidden/card/account
# headed a tea-shop task); participle adjectives are not concepts.
from meaning import is_concept as _is_concept
assert not _is_concept("forbidden") and not _is_concept("tired")
assert _is_concept("garden") and _is_concept("listen")
# POS gate: no noun sense in WordNet = action/state, not concept
# material ("protect" farm slate, "scared" exam slate live);
# noun forms and seed mind-verbs stay concepts, deictic time
# words point at speaking time and never slate.
assert not _is_concept("scared") and not _is_concept("protect") \
    and not _is_concept("protects") and not _is_concept("afraid") \
    and not _is_concept("tomorrow") and not _is_concept("yesterday")
assert _is_concept("fear") and _is_concept("protection") \
    and _is_concept("learn") and _is_concept("learning") \
    and _is_concept("practice") and _is_concept("classroom")
_m9 = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("The insurance claim card was forbidden after the "
           "policy claim review",
           "A claim card payment and forbidden claim charge "
           "appeared on the account",
           "Forbidden card claims and claim policy charges hurt "
           "the bank account"):
    _m9.observe(_t, source="sensed-news")
_r9 = think_task_fast(
    _m9, "test", "Grow a small tea shop with low budget and "
                 "regular customers")
_w9 = [a["word"] for a in _r9["inner_state"]["associations"]]
assert "forbidden" not in _w9, _w9
assert not ({"card", "claim", "account"} & set(_w9[:4])), _w9
assert len(_w9) == 8, _w9
print("fill relevance OK", _w9)
# security: api keys hashed at rest + verified, legacy plaintext
# upgraded on first use; dashboard/log escape agent markup.
_s10 = Store(tempfile.mktemp(suffix=".db"))
_aid = _s10.add_agent("body", "assistant", "general", "friend",
                      "secret-key-123")
_row = _s10.agent(_aid)
assert _row["api_key"].startswith("sha256:")
assert "secret-key-123" not in _row["api_key"]
assert _s10.verify_agent_key("secret-key-123")
assert not _s10.verify_agent_key("wrong") and not _s10.verify_agent_key("")
_s10.db.execute("UPDATE agents SET api_key='legacy-plain' WHERE id=?",
                (_aid,)); _s10.db.commit()
assert _s10.verify_agent_key("legacy-plain")  # old key still works
assert _s10.agent(_aid)["api_key"].startswith("sha256:")  # upgraded
from dashboard import dashboard_html as _dash
from agent_gateway import log_page as _logp
_dh, _lh = _dash("JagMind", "t"), _logp("JagMind")  # log page used to 500
assert "esc(e.question)" in _lh and "${e.question}" not in _lh
assert "esc(m.text)" in _dh and "${m.text}" not in _dh
assert "onclick=\"inspect('" not in _dh
print("security keys + escaping OK")
# evidence-weighted association: a pair lived once must not score
# like a pair lived repeatedly (farmer->musician 0.51 live), task
# words are never their own remote associates, and 2-hop residue
# below the lit floor is not idea material.
_m11 = Mind(Store(tempfile.mktemp(suffix=".db")))
_m11.observe("a farmer met a musician near the street festival",
             source="sensed-news")
for _i in range(6):
    _m11.observe("rain helps crops because water reaches fields",
                  source="bench")
_m11.store.rebuild_embeddings()
_nb = {n["name"]: n["similarity"]
       for n in _m11.store.semantic_neighbours("farmer", 8)}
_nb2 = {n["name"]: n["similarity"]
        for n in _m11.store.semantic_neighbours("rain", 8)}
assert _nb.get("musician", 0) < 0.25, _nb
assert _nb2.get("water", 0) > _nb.get("musician", 0), (_nb, _nb2)
_r11 = think_task_fast(
    _m11, "test", "Help a farmer reduce water waste with "
                  "almost no budget")
_w11 = [a["word"] for a in _r11["inner_state"]["associations"]]
assert all("Make 'water'" not in c or "not 'water'" not in c
           for c in _r11["candidates"]), _r11["candidates"]
assert all(a["strength"] >= 0.12 or a["why"].startswith("grounded")
           for a in _r11["inner_state"]["associations"]), _w11
assert "musician" not in _w11, _w11  # faint + grounded is not
# relevance outside the task's own fields (lit_fields circularity)
print("evidence-weighted association OK", _nb, _w11)

# scenario context must not outrank domain core: live tea-shop
# slate was main/road/effort (empty-shop episodes via shop) +
# state, with tea/customers/shop absent. "main" is a modifier,
# effort/budget are framing vocabulary in ANY task, seed grounding
# belongs to seed words not seed fields, and faint fill relevance
# (< lit floor) does not qualify a non-seed word.
from meaning import is_grounded as _is_grounded
assert not _is_concept("main")
assert _is_grounded("trust", "feelings", 0, 0, 0)
assert not _is_grounded("state", "life", 0, 9, 9)
assert _is_grounded("state", "life", 2, 0, 0)
_m12 = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("find a low effort earning idea for an empty shop on "
           "a main road",
           "an empty shop on the main road needs low effort income",
           "main road shop owners want customers with little effort",
           "grow a small tea shop with regular customers and warm "
           "welcome",
           "tea shop customers return for warm welcome and trust"):
    _m12.observe(_t, source="agent-task")
_m12.store.rebuild_embeddings()
_r12 = think_task_fast(
    _m12, "test", "Help a small tea shop earn more from regular "
                  "customers on a low budget")
_w12 = [a["word"] for a in _r12["inner_state"]["associations"]]
assert not ({"main", "effort", "budget", "state"} & set(_w12)), _w12
assert not ({"tea", "shop", "customers", "customer", "regular"}
            & set(_w12)), _w12  # domain core is welcome/trust,
# not the task's own words echoed back
assert len(_w12) == 8, _w12
print("scenario-context associates OK", _w12)
# task echo + fill fatigue: live slates echoed the task's own
# words (shop/tea/farmers/water/exams, labelled "distant, no
# path") and ended in the identical people/trust/food/see/calm
# seed tail for every task, because the visits penalty capped
# at -0.15 against a ~+0.8 seed/support bonus. Now task words
# never associate, grounded domain memory outranks seed fill,
# and log-fatigue rotates the tail across repeated tasks.
_m13 = Mind(Store(tempfile.mktemp(suffix=".db")))
_slates = []
for _t in ("how can a small tea shop get more customers",
           "tea shop customers return when welcome feels warm",
           "warm welcome brings regular customers to a tea shop",
           "regular customers return to the tea shop for welcome",
           "how can a small tea shop get more customers daily",
           "grow a tea shop with low budget and more customers"):
    _r13 = think_task_fast(_m13, "test", _t)
    _w13 = [a["word"] for a in _r13["inner_state"]["associations"]]
    assert not ({"tea", "shop", "customers", "customer"}
                & set(_w13)), _w13
    assert len(_w13) == 8, _w13
    _slates.append(set(_w13))
assert "welcome" in _slates[-1], _slates[-1]  # domain, not echo
assert len(set().union(*_slates)) >= 14, _slates  # tail rotates
print("task echo + fill fatigue OK", sorted(_slates[-1]),
      "union", len(set().union(*_slates)))
# book-clique context coherence: corpus knowledge arrives as dense
# saturated cliques (water-fish-ocean, waste-garbage, shop-town-
# barbershop) plus alphabetical ingest nodes with support=2.
# Plain spreading answered "stop water waste in farming" with
# ocean/lake/garbage, a tea shop with barbershop, and fill put
# abridge/abolish on slates as "grounded memory". Lived/semantic
# associates and in-field book concepts must win; book-only
# single-seed words are leaves and never fill.
_m14 = Mind(Store(tempfile.mktemp(suffix=".db")))
for _s in ("rain helps crops grow because water reaches fields",
           "farmers save water because careful irrigation helps crops",
           "customers like warm tea in a small shop near home",
           "welcome return regular customers trust shop tea"):
    _m14.observe(_s, source="test")
_db14 = _m14.store.db
for _w, _f in (("fish", "life"), ("ocean", "life"), ("lake", "life"),
               ("boat", "life"), ("trash", "life"),
               ("garbage", "tech"), ("rubbish", "cyber"),
               ("town", "life"), ("barbershop", "health"),
               ("abridge", "business"), ("crop", "nature"),
               ("market", "business"), ("caffein", "life"),
               ("caffeine", "life")):
    _db14.execute(
        "INSERT INTO nodes(name,field,novelty,created,support,source) "
        "VALUES(?,?,0.25,0,2,'conceptnet') "
        "ON CONFLICT(name) DO UPDATE SET support=MAX(support,2)",
        (_w, _f))
# Real corpus clique nodes carry ~14 links each; without that
# degree the synthetic clique is unrealistically specific.
for _hub, _dummies in (
        ("fish", "harbor sailor anchor wave tide shore shell coral "
                 "pearl squid kelp reef"),
        ("ocean", "harbor sailor anchor wave tide shore shell coral "
                  "pearl squid kelp reef"),
        ("trash", "dump bin scrap junk refuse litter debris sewage "
                  "landfill recycling compost plastic"),
        ("garbage", "dump bin scrap junk refuse litter debris sewage "
                    "landfill recycling compost plastic"),
        ("rubbish", "dump bin scrap junk refuse litter debris sewage "
                    "landfill recycling compost plastic"),
        ("town", "village city street plaza mayor council suburb "
                 "district avenue boulevard hamlet borough")):
    for _d in _dummies.split():
        _db14.execute(
            "INSERT OR IGNORE INTO nodes(name,field,novelty,created,"
            "support,source) VALUES(?,'life',0.25,0,2,'conceptnet')",
            (_d,))
        for _x, _y in ((_hub, _d), (_d, _hub)):
            _db14.execute(
                "INSERT OR IGNORE INTO edges(a,b,weight,lived) "
                "VALUES(?,?,1.05,0)", (_x, _y))
for _a, _b, _w in (("water", "fish", 1.57), ("fish", "ocean", 1.57),
                   ("fish", "lake", 1.57), ("boat", "lake", 1.57),
                   ("waste", "trash", 1.57), ("waste", "garbage", 1.57),
                   ("waste", "rubbish", 1.57), ("shop", "town", 1.57),
                   ("town", "barbershop", 1.57),
                   ("farming", "crop", 1.11), ("shop", "market", 1.32),
                   ("tea", "caffein", 1.56), ("tea", "caffeine", 1.57)):
    for _x, _y in ((_a, _b), (_b, _a)):
        _db14.execute(
            "INSERT INTO edges(a,b,weight,lived) VALUES(?,?,?,0) "
            "ON CONFLICT(a,b) DO UPDATE SET weight=MAX(weight,?)",
            (_x, _y, _w, _w))
_db14.commit()
_m14.store._graph_cache = None
_farm14 = think_task_fast(_m14, "test",
                          "how to stop water waste in farming")
_fw14 = [a["word"] for a in _farm14["inner_state"]["associations"]]
assert {"crops", "crop"} & set(_fw14), _fw14
assert not ({"ocean", "lake", "garbage", "abridge"} & set(_fw14)), _fw14
_tea14 = think_task_fast(
    _m14, "test", "how can a small tea shop get more customers")
_tw14 = [a["word"] for a in _tea14["inner_state"]["associations"]]
assert "barbershop" not in _tw14 and "abridge" not in _tw14, _tw14
assert not ({"caffein", "caffeine"} <= set(_tw14)), _tw14  # one variant
for _a14 in (_farm14["inner_state"]["associations"]
             + _tea14["inner_state"]["associations"]):
    if _a14["why"].startswith("activation path "):
        _path14 = _a14["why"].split("activation path ", 1)[1] \
            .replace("…", "").split(" -> ")
        assert len(_path14) == len(set(_path14)), _a14  # no cycles
print("book-clique coherence OK farm:", _fw14, "| tea:", _tw14)
# Morphology: one concept, one slate slot, across lit AND fill;
# inflected glue verbs are not concepts; adverb "well" never seeds.
from meaning import same_variant, is_concept as _is_concept
for _a, _b in (("farmer", "farmers"), ("crop", "crops"),
               ("class", "classes"), ("study", "studies"),
               ("farm", "farming"), ("learn", "learning"),
               ("caffein", "caffeine")):
    assert same_variant(_a, _b), (_a, _b)
for _a, _b in (("home", "hope"), ("love", "live"),
               ("care", "career"), ("farmer", "farming")):
    assert not same_variant(_a, _b), (_a, _b)
assert not _is_concept("earning") and not _is_concept("waiting")
assert not _is_concept("helping") and not _is_concept("growing")
assert _is_concept("learning") and _is_concept("farming")
assert _is_concept("savings")  # plural nominalisation is a noun
import deep_mind as _dm
_slate = _dm.build_associations(
    [(0.9, "farmer")],
    [{"name": "farmers", "field": "nature", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5},
     {"name": "crop", "field": "nature", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5},
     {"name": "crops", "field": "nature", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5}],
    {"farmer": "nature"}, {}, {}, {}, target=8,
    grounded_of={"farmer": True}, task_fields={"nature"},
    act={"farmer": 0.9, "farmers": 0.5, "crop": 0.5, "crops": 0.5},
    exclude={"farming"})
_slate_words = [a["word"] for a in _slate]
assert "farmers" not in _slate_words, _slate_words  # fill variant
assert not ({"crop", "crops"} <= set(_slate_words)), _slate_words
for _words14 in (_fw14, _tw14, _slate_words):
    assert all(not same_variant(_words14[i], _words14[j])
               for i in range(len(_words14))
               for j in range(i + 1, len(_words14))), _words14
_exam14 = think_task_fast(
    _m14, "test", "student is scared of exams how to prepare well")
_ew14 = [a["word"] for a in _exam14["inner_state"]["associations"]]
assert "well" not in _ew14 and "earning" not in _ew14, _ew14
print("morphology OK slate:", _slate_words, "| exam:", _ew14)
# Single-source stray: a faint off-field associate hanging off one
# task seed is noise in every channel -- lived adjacency in a
# sensed headline (students -> attacks) slated cyber "attacks" on
# a live exam task, and grounded fill re-admitted it after the
# lit pass demoted it. Transaction verbs are glue too: "buying"
# headed live tea-shop slates.
assert not _is_concept("buying") and not _is_concept("selling")
assert _is_concept("market") and _is_concept("customers")
_m15 = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t15 in ("student scared of exams low confidence calm practice "
             "builds trust",
             "students practice questions in classroom and teacher "
             "gives feedback",
             "student confidence grows with calm practice and small "
             "questions",
             "students report attacks on school networks and passwords",
             "cyber attacks target students accounts and passwords "
             "online"):
    _m15.observe(_t15, source="test")
_m15.store.db.execute(
    "UPDATE nodes SET field='cyber' WHERE name='attacks'")
_m15.store.db.commit(); _m15.store._graph_cache = None
_exam15 = think_task_fast(
    _m15, "test",
    "help a student prepare for exams with low confidence and "
    "calm practice")
_ew15 = [a["word"] for a in _exam15["inner_state"]["associations"]]
assert "attacks" not in _ew15, _ew15
assert len(_ew15) == 8, _ew15
# Book leaf end-to-end: a corpus-only in-field word linked to a
# task seed (shop -> commissary, support=2 from ingest, never
# lived, degree 5) must not slate; a common book concept linked
# the same way (market, degree >=10) still may.
_m16 = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t16 in ("tea shop customers welcome warm talk and trust",
             "shop customers return for tea and friendly talk"):
    _m16.observe(_t16, source="test")
for _w16, _deg16 in (("commissary", 5), ("market", 12)):
    _m16.store.add_node(_w16, field="business")
    _m16.store.db.execute(
        "UPDATE nodes SET source='conceptnet', support=2, "
        "lived_support=0 WHERE name=?", (_w16,))
    _m16.store.link("shop", _w16, 1.5)
    for _i16 in range(_deg16 - 1):
        _peer16 = f"{_w16}peer{_i16}"
        _m16.store.add_node(_peer16, field="business")
        _m16.store.link(_w16, _peer16, 0.5)
_m16.store.db.commit(); _m16.store._graph_cache = None
_tea16 = think_task_fast(_m16, "test",
                         "grow a small tea shop with more customers")
_tw16 = [a["word"] for a in _tea16["inner_state"]["associations"]]
assert "commissary" not in _tw16, _tw16
assert len(_tw16) == 8, _tw16
print("book-leaf grounding OK tea:", _tw16)
print("single-source stray OK exam:", _ew15)
# Faint in-field domain associates beat generic seed fill; book
# fill eligibility is lived, not visited; request verbs are glue.
assert not _is_concept("prepare") and not _is_concept("attract")
assert _is_concept("preparation") and _is_concept("attraction")
_slate2 = _dm.build_associations(
    [(0.9, "crop"), (0.14, "irrigation"), (0.11, "soil"),
     (0.13, "groom")],
    [{"name": "sleep", "field": "life", "support": 6, "visits": 3,
      "connections": 8, "novelty": 0.2, "lived_support": 6,
      "source": "lived"},
     {"name": "groom", "field": "life", "support": 2, "visits": 1,
      "connections": 14, "novelty": 0.5, "lived_support": 0,
      "source": "conceptnet"},
     {"name": "hunger", "field": "life", "support": 6, "visits": 3,
      "connections": 8, "novelty": 0.2, "lived_support": 6,
      "source": "lived"}],
    {"crop": "nature", "irrigation": "nature", "soil": "nature",
     "groom": "life", "sleep": "life", "hunger": "life"},
    {}, {"irrigation": ["farming", "irrigation"],
         "soil": ["farming", "soil"]}, {}, target=4,
    grounded_of={"crop": True, "irrigation": True, "soil": True,
                 "groom": True},
    task_fields={"nature"},
    act={"crop": 0.9, "irrigation": 0.14, "soil": 0.11,
         "groom": 0.13}, weak={"groom"})
_w2 = [a["word"] for a in _slate2]
assert _w2[:3] == ["crop", "irrigation", "soil"], _w2
assert "groom" not in _w2, _w2  # visited book word never fills
print("faint in-field + lived fill OK", _w2)
_slate3 = _dm.build_associations(
    [(0.9, "crop"), (0.6, "agriculture"), (0.3, "harvest"),
     (0.12, "land")],
    [{"name": "sleep", "field": "life", "support": 6, "visits": 3,
      "connections": 8, "novelty": 0.2, "lived_support": 6,
      "source": "lived"}],
    {w: "nature" for w in ("crop", "agriculture", "harvest", "land")},
    {}, {"land": ["crop", "land"]}, {}, target=5,
    grounded_of={w: True for w in
                 ("crop", "agriculture", "harvest", "land")},
    task_fields={"nature"}, act={"land": 0.12})
assert [a["word"] for a in _slate3][:4] == [
    "crop", "agriculture", "harvest", "land"], _slate3
# Memory routes are owner-gated as a set, and the dashboard/log
# pages can actually present the key (sessionStorage, header).
from dashboard import dashboard_html as _dh
from agent_gateway import log_page as _lp
assert "jagmind_owner_key" in _dh("JagMind", "t")
assert "ofetch('/episodes" in _dh("JagMind", "t")
assert "jagmind_owner_key" in _lp("JagMind")
_api_src = open("api.py").read()
for _route in ('"/recall"', '"/tasks"', '"/agent/log"', '"/agent/result"'):
    _seg = _api_src.split(_route, 1)[1][:600]
    assert "_owner_ok" in _seg or "_owner_presented" in _seg, _route
# keyless GET agent can poll its own job via the unguessable
# per-job token in the poll URL; sequential ids alone stay gated
assert "token={_job_tokens[job_id]}" in _api_src
assert "_job_token_ok(job, token)" in _api_src
assert "secrets.token_urlsafe(24)" in _api_src
print("owner-gate OK recall/tasks/log/result + dashboard key")
# Book cap: a corpus clique lighting six in-field words must not
# fill the slate before lived fill (welcome/regular/trust) slots;
# with no lived fill at all, book words still complete the slate
# from the last-resort tail (cold mind stays full, not short).
_book_lit = [(0.95, "market"), (0.9, "road"), (0.85, "cashier"),
             (0.8, "cooperative"), (0.75, "storefront"),
             (0.7, "boutique")]  # storefront: advertising is verb-only
_book_fields = {"market": "business", "road": "life",
                "cashier": "business", "cooperative": "business",
                "storefront": "business", "boutique": "business",
                "welcome": "business", "morning": "life",
                "trust": "feelings", "talk": "life",
                "friends": "life", "neighbourhood": "life"}
_lived_fill = [{"name": w, "field": _book_fields[w], "support": 4,
                "visits": 0, "connections": 4, "novelty": 0.3,
                "lived_support": 4, "source": "lived"}
               for w in ("welcome", "morning", "trust", "talk",
                         "friends", "neighbourhood")]
_slate4 = _dm.build_associations(
    _book_lit, _lived_fill, _book_fields, {}, {}, {}, target=8,
    grounded_of={w: True for _, w in _book_lit},
    task_fields={"business"},
    act={**{w: a for a, w in _book_lit},
         **{n["name"]: 0.3 for n in _lived_fill}},
    book_only={w for _, w in _book_lit})
_w4 = [a["word"] for a in _slate4]
assert len(_w4) == 8, _w4
assert len({w for _, w in _book_lit} & set(_w4)) <= 3, _w4
assert {"welcome", "trust"} <= set(_w4), _w4
_slate5 = _dm.build_associations(
    _book_lit, [], _book_fields, {}, {}, {}, target=6,
    grounded_of={w: True for _, w in _book_lit},
    task_fields={"business"},
    act={w: a for a, w in _book_lit},
    book_only={w for _, w in _book_lit})
assert len(_slate5) == 6, _slate5  # cold: book tail completes it
print("book-cap OK slate:", _w4)
# Field ceiling: passes must not stack (lit 3 + faint + fill)
# into a mono-field slate while other fields can fill it.
_mono_lit = [(0.95, "market"), (0.9, "cashier"), (0.85, "bakery"),
             (0.15, "price"), (0.12, "amount"), (0.1, "value")]
_mono_fields = {w: "business" for _, w in _mono_lit}
_mono_fields.update({"trust": "feelings", "talk": "life",
                     "friends": "life", "morning": "life",
                     "welcome": "business"})
_mono_fill = [{"name": w, "field": _mono_fields[w], "support": 4,
               "visits": 0, "connections": 4, "novelty": 0.3,
               "lived_support": 4, "source": "lived"}
              for w in ("welcome", "trust", "talk", "friends",
                        "morning")]
_slate6 = _dm.build_associations(
    _mono_lit, _mono_fill, _mono_fields, {}, {}, {}, target=8,
    grounded_of={w: True for _, w in _mono_lit},
    task_fields={"business"},
    act={**{w: a for a, w in _mono_lit},
         **{n["name"]: 0.3 for n in _mono_fill}})
from collections import Counter as _Counter
_fc = _Counter(a["field"] for a in _slate6)
assert len(_slate6) == 8 and _fc["business"] <= 4, _slate6
assert len(_fc) >= 3, _slate6
print("field-ceiling OK slate:", [a["word"] for a in _slate6], dict(_fc))
# One mention is not lived memory: a corpus leaf lived once
# (drugstore/cooperative live) stays book-capped and ungrounded
# unless common (degree>=10); lived twice it is memory. The
# agent-facing activated/remote lists carry the full slate.
assert not is_grounded("drugstore", "business", support=3,
                       connections=6, lived_support=1,
                       source="conceptnet")
assert is_grounded("drugstore", "business", support=4,
                   connections=6, lived_support=2,
                   source="conceptnet")
assert is_grounded("drugstore", "business", support=3,
                   connections=6, lived_support=1,
                   source="lived")
assert len(_tea16["activated"]) == len(
    _tea16["inner_state"]["associations"]) == 8, _tea16["activated"]
assert len(_tea16["remote_associates"]) == 8
print("one-mention book + full slate OK", _tea16["activated"])
# Faint single-seed book leaf (cooperative at 0.16 via customer,
# live tea-shop slate) is not domain memory: it must not stack a
# fourth same-field slot ahead of grounded lived fill. A
# multi-seed book word keeps faint priority (sense coherent),
# and with no lived fill the leaf may still complete a cold
# slate from the tail.
_faint_lit = [(0.95, "market"), (0.9, "road"), (0.85, "cashier"),
              (0.16, "cooperative")]
_faint_fields = {"market": "business", "road": "business",
                 "cashier": "business", "cooperative": "business",
                 "welcome": "business", "trust": "feelings",
                 "talk": "life", "friends": "life",
                 "morning": "life", "care": "feelings"}
_faint_fill = [{"name": w, "field": _faint_fields[w], "support": 4,
                "visits": 0, "connections": 4, "novelty": 0.3,
                "lived_support": 4, "source": "lived"}
               for w in ("welcome", "trust", "talk", "friends",
                         "morning", "care")]
_slate7 = _dm.build_associations(
    _faint_lit, _faint_fill, _faint_fields, {}, {}, {}, target=8,
    grounded_of={w: True for _, w in _faint_lit},
    task_fields={"business"},
    act={**{w: a for a, w in _faint_lit},
         **{n["name"]: 0.3 for n in _faint_fill}},
    book_only={"cooperative"})
_w7 = [a["word"] for a in _slate7]
assert len(_w7) == 8 and "cooperative" not in _w7, _w7
assert {"trust", "talk"} <= set(_w7), _w7
_slate8 = _dm.build_associations(
    _faint_lit, [], _faint_fields, {}, {}, {}, target=4,
    grounded_of={w: True for _, w in _faint_lit},
    task_fields={"business"},
    act={w: a for a, w in _faint_lit},
    book_only={"cooperative"})
assert "cooperative" in [a["word"] for a in _slate8], _slate8
_slate9 = _dm.build_associations(
    _faint_lit, _faint_fill, _faint_fields, {}, {}, {}, target=8,
    grounded_of={w: True for _, w in _faint_lit},
    task_fields={"business"},
    act={**{w: a for a, w in _faint_lit},
         **{n["name"]: 0.3 for n in _faint_fill}},
    book_only={"cooperative"}, multi_seed={"cooperative"})
assert "cooperative" in [a["word"] for a in _slate9], _slate9
print("faint book-leaf OK slate:", _w7)
# Inflected process / period adverb are not concepts (live farm
# slate: wasting, monthly; tea slate learned "coming" as business),
# while lexicalised activity nouns stay concepts.
assert not _is_concept("wasting") and not _is_concept("coming")
assert not _is_concept("monthly") and not _is_concept("weekly")
assert _is_concept("meeting") and _is_concept("training")
assert _is_concept("month") and _is_concept("waste")
# Beneficiary is a true plural for skeleton templates.
assert _dm._beneficiary(["family", "income"]) == "families"
assert _dm._beneficiary(["people"]) == "people"
assert _dm._beneficiary(["children"]) == "children"
assert _dm._beneficiary(["exam"]) == "people"
assert _dm._beneficiary(["customers"]) == "customers"
print("process-form + beneficiary OK")
# Proper-only book names + period adjectives (live farm slate:
# utah, annual). A name may seed/traverse (is_concept stays True,
# so a task about India lights neighbours) but never slates or
# quotes as structure; everyday nouns that are also surnames
# (banks, fields) and words with lowercase senses (turkey, china,
# march) stay slateable. Period modifiers name nothing; the
# period nouns do.
from meaning import is_name_only as _is_name
assert _is_name("utah") and _is_name("texas") \
    and _is_name("london") and _is_name("india")
assert not _is_name("banks") and not _is_name("fields")
assert not _is_name("turkey") and not _is_name("china") \
    and not _is_name("march") and not _is_name("farm")
assert _is_concept("india") and _is_concept("utah")
assert not _is_concept("annual") and not _is_concept("seasonal") \
    and not _is_concept("quarterly") and not _is_concept("annually")
assert _is_concept("year") and _is_concept("season") \
    and _is_concept("month")
assert not _dm.is_structure_rel(
    {"a": "farm", "rel": "location", "b": "utah"})
assert _dm.is_structure_rel(
    {"a": "farm", "rel": "location", "b": "countryside"})
_name_lit = [(0.95, "utah"), (0.9, "annual"), (0.85, "countryside"),
             (0.8, "weather"), (0.75, "farmer")]
_name_fields = {"utah": "life", "annual": "life",
                "countryside": "nature", "weather": "nature",
                "farmer": "nature", "trust": "feelings",
                "talk": "life", "friends": "life",
                "morning": "life", "care": "feelings"}
_name_fill = [{"name": w, "field": _name_fields[w], "support": 4,
               "visits": 0, "connections": 4, "novelty": 0.3,
               "lived_support": 4, "source": "lived"}
              for w in ("trust", "talk", "friends", "morning",
                        "care")]
_slate10 = _dm.build_associations(
    _name_lit, _name_fill, _name_fields, {}, {}, {}, target=8,
    grounded_of={w: True for _, w in _name_lit},
    task_fields={"nature"},
    act={**{w: a for a, w in _name_lit},
         **{n["name"]: 0.3 for n in _name_fill}})
_w10 = [a["word"] for a in _slate10]
assert len(_w10) == 8 and "utah" not in _w10 \
    and "annual" not in _w10, _w10
assert {"countryside", "weather", "farmer"} <= set(_w10), _w10
print("proper-name + period-adjective slate OK:", _w10)
# relation fetch: vague core rows must not starve associates of
# structure (live skeletons were all field-prior, relations []
# while hunger --causes-desire--> eat sat unfetched in the DB)
_mf = Mind(Store(tempfile.mktemp(suffix=".db")))
_mf.store.add_relations(
    [("shop", "related", w, "conceptnet:test") for w in
     ("town", "street", "window", "door", "sign", "shelf",
      "counter", "roof", "floor", "wall")]
    + [("tea", "isa", w, "conceptnet:test") for w in
       ("drink", "beverage", "herb", "meal")]
    + [("hunger", "causes-desire", "eat", "conceptnet:test"),
       ("market", "location", "bread", "conceptnet:test"),
       ("dream", "requires", "sleep", "conceptnet:test")])
_fetched = {(r["a"], r["rel"], r["b"]) for r in
            _mf.store.relations_for(
                ["shop", "tea", "hunger", "market", "dream"], 8,
                core=["shop", "tea"])}
assert ("hunger", "causes-desire", "eat") in _fetched, _fetched
assert ("dream", "requires", "sleep") in _fetched, _fetched
assert sum(1 for a, _, b in _fetched
           if "shop" in (a, b)) <= 4, _fetched
assert not _dm.is_structure_rel(
    {"a": "market", "rel": "similar", "b": "marketplace"})
assert not _dm.is_structure_rel(
    {"a": "exam", "rel": "similar", "b": "examination"})
assert _dm.is_structure_rel(
    {"a": "music", "rel": "similar", "b": "language"})
print("relation fetch spread/specificity OK:", sorted(_fetched))
# seed acts are glue as unactivated fill ("see" beside a live
# tea-shop task on seed bonus + low visits); an activated act
# (talk lit by the task) keeps its slot, noun seeds still fill.
_act_fields = {"market": "business", "road": "business",
               "cashier": "business", "see": "mind", "hear": "mind",
               "talk": "life", "trust": "feelings",
               "people": "life", "care": "feelings",
               "curiosity": "mind", "welcome": "business"}
_act_fill = [{"name": w, "field": _act_fields[w], "support": 4,
              "visits": 0, "connections": 4, "novelty": 0.3,
              "lived_support": 4, "source": "lived"}
             for w in ("see", "hear", "talk", "trust", "people",
                       "care", "curiosity", "welcome")]
_act_lit = [(0.9, "market"), (0.8, "road"), (0.5, "cashier")]
_slate11 = _dm.build_associations(
    _act_lit, _act_fill, _act_fields, {}, {}, {}, target=8,
    grounded_of={w: True for _, w in _act_lit},
    task_fields={"business"},
    act={**{w: a for a, w in _act_lit}, "talk": 0.3,
         "welcome": 0.3})
_w11 = [a["word"] for a in _slate11]
assert "see" not in _w11 and "hear" not in _w11, _w11
assert "talk" in _w11, _w11  # activated act keeps its slot
assert len(_w11) == 8, _w11
print("seed-act fill gate OK:", _w11)
# Unactivated noun seeds must not take every tail slot ahead of
# grounded lived memory from other fields (rest/dream/sleep tail
# on live tea-shop slates): at most two generic seeds fill before
# distant lived words get their bisociation slots.
_tail_fields = {"market": "business", "road": "business",
                "cashier": "business", "rest": "life",
                "dream": "mind", "sleep": "life", "food": "life",
                "curiosity": "mind", "garden": "nature",
                "melody": "music", "river": "nature",
                "festival": "culture", "invoice": "business"}
_tail_fill = [{"name": w, "field": _tail_fields[w], "support": 4,
               "visits": 0, "connections": 4, "novelty": 0.3,
               "lived_support": 4, "source": "lived"}
              for w in ("rest", "dream", "sleep", "food",
                        "curiosity", "garden", "melody", "river",
                        "festival", "invoice")]
_slate12 = _dm.build_associations(
    [(0.9, "market"), (0.8, "road"), (0.5, "cashier")],
    _tail_fill, _tail_fields, {}, {}, {}, target=8,
    grounded_of={"market": True, "road": True, "cashier": True},
    task_fields={"business"},
    act={"market": 0.9, "road": 0.8, "cashier": 0.5,
         "garden": 0.09, "melody": 0.07, "river": 0.05,
         "festival": 0.04})
_w12 = [a["word"] for a in _slate12]
assert len(_w12) == 8, _w12
assert sum(w in ("rest", "dream", "sleep", "food", "curiosity")
           for w in _w12) <= 2, _w12
assert sum(w in ("garden", "melody", "river", "festival")
           for w in _w12) >= 3, _w12
assert "invoice" not in _w12, _w12  # zero-activation frequency
print("seed-tail deferral OK:", _w12)
# Synonym echo may not complete a slate through the tail
# (consumer beside customers, live): with seven real associates
# available it stays out; the slate is honestly seven.
_echo_fields = {"market": "business", "road": "business",
                "cashier": "business", "consumer": "business",
                "trust": "feelings", "people": "life",
                "care": "feelings", "curiosity": "mind"}
_echo_fill = [{"name": w, "field": _echo_fields[w], "support": 4,
               "visits": 0, "connections": 4, "novelty": 0.3,
               "lived_support": 4, "source": "lived"}
              for w in ("trust", "people", "care", "curiosity")]
_slate13 = _dm.build_associations(
    [(0.9, "market"), (0.85, "consumer"), (0.8, "road"),
     (0.5, "cashier")],
    _echo_fill, _echo_fields, {}, {}, {}, target=8,
    grounded_of={w: True for w in _echo_fields},
    task_fields={"business"}, weak={"consumer"},
    echo={"consumer"},
    act={"market": 0.9, "consumer": 0.85, "road": 0.8,
         "cashier": 0.5})
_w13 = [a["word"] for a in _slate13]
assert "consumer" not in _w13, _w13
assert len(_w13) >= 6, _w13
print("synonym-echo tail gate OK:", _w13)
# Episode-companion recall: domain words that repeatedly lived
# beside task anchors (welcome beside shop/customers) must reach
# the slate even with no adjacency edge to a seed, while a
# one-off co-occurrence (invoice/card beside customers once)
# earns nothing and other domains stay uncontaminated.
_comp_mind = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("customers queue morning welcome greeting memory known",
           "shop opens morning welcome greeting regulars return",
           "customers evening welcome trust greeting shopkeeper",
           "customers invoice card claim account payment"):
    _comp_mind.observe(_t, source="agent-report")
_comps = {c["name"]: c for c in
          _comp_mind.store.episode_companions(
              ["tea", "shop", "customers"])}
assert _comps["welcome"]["score"] >= 1.5, _comps.get("welcome")
assert _comps["invoice"]["score"] < 1.5, _comps.get("invoice")
# Sensing volume must not expire domain memory: bury the welcome
# episodes under 1600 newer sensed episodes and recall still
# finds them (a recent-window scan lost them live).
for _i in range(1600):
    _comp_mind.store.save_episode(
        "sensed", f"headline {_i} market report",
        ["headline", "market", "report"])
_comps2 = {c["name"]: c for c in
           _comp_mind.store.episode_companions(
               ["tea", "shop", "customer"])}
assert _comps2["welcome"]["score"] >= 1.5, _comps2.get("welcome")
_r_comp = think_task_fast(
    _comp_mind, "test",
    "help me grow a small tea shop with low budget and more "
    "regular customers")
assert "welcome" in _r_comp["activated"], _r_comp["activated"]
assert "invoice" not in _r_comp["activated"], _r_comp["activated"]
assert "card" not in _r_comp["activated"], _r_comp["activated"]
_r_farm = think_task_fast(
    _comp_mind, "test",
    "help a farmer earn more from a small field in dry season")
assert "welcome" not in _r_farm["activated"], _r_farm["activated"]
print("episode-companion recall OK:", _r_comp["activated"])
# Category-twin echo must not depend on the ranked relation
# fetch: drugstore --isa--> shop was capped out of
# relations_for (isa ranks last, touches capped), so a kind
# of the task anchor slated as a remote associate and headed
# a live answer via pharmacy --similar--> drugstore. The
# direct lookup finds it, and echo words drive no skeleton.
_twin_mind = Mind(Store(tempfile.mktemp(suffix=".db")))
_twin_mind.store.add_relations([
    ("drugstore", "isa", "shop", "conceptnet:isa"),
    ("pharmacy", "similar", "drugstore", "conceptnet:similar"),
    ("market", "related", "shop", "conceptnet:related")])
assert _twin_mind.store.category_twins(
    ["drugstore", "market", "pharmacy"],
    ["shop", "shops", "customer", "customers"]) == {"drugstore"}
_twin_root = {"object": "shop", "action": "grow",
              "constraints": ["low budget"],
              "constraints_inferred": False,
              "real_need_underneath": "belonging"}
_twin_assoc = [
    {"word": "drugstore", "field": "business", "strength": 0.9,
     "why": "activation path shop -> drugstore"},
    {"word": "market", "field": "business", "strength": 0.8,
     "why": "activation path customers -> market"},
    {"word": "wonder", "field": "mind", "strength": 0.2,
     "why": "grounded mind memory; distant on purpose"}]
_twin_rels = {"drugstore": [{"a": "pharmacy", "rel": "similar",
                             "b": "drugstore", "weight": 0.9,
                             "evidence": "conceptnet:similar"}]}
_twin_skels = _dm.idea_skeletons(
    "grow a small tea shop", ["tea", "shop", "customers"],
    _twin_root, _twin_assoc, [], _twin_rels, echo={"drugstore"})
assert not any("drugstore" in s["core_concept"]
               for s in _twin_skels), _twin_skels
# Slate quality is reported honestly when seed fill pads it.
assert "slate_quality" in _r_comp["inner_state"]
assert _r_comp["inner_state"]["slate_quality"]["associates"] == \
    len(_r_comp["inner_state"]["associations"])
print("category-twin echo + slate quality OK:",
      [s["core_concept"] for s in _twin_skels])
# Seed vocabulary keeps its seed field on slates: the lexicon
# relabelled question/learn education, undoing repair_fields'
# seed-wins rule, so never-lived question padded a live tea-shop
# slate as an education associate.
_seedf = Mind(Store(tempfile.mktemp(suffix=".db")))
for _i in range(4):
    _seedf.observe("student exam question learn practice teacher "
                   "school", source="agent-report")
_r_seedf = think_task_fast(
    _seedf, "test", "student is scared of exams, how to help")
for _a in _r_seedf["inner_state"]["associations"]:
    if _a["word"] in ("question", "learn"):
        assert _a["field"] == "mind", _a
print("seed field wins OK:",
      [(a["word"], a["field"])
       for a in _r_seedf["inner_state"]["associations"]])
# Single-anchor sense capture must not head a slate: bubble
# lived repeatedly beside tea alone, corpus-tagged "people".
# The glue-field companion exemption stripped its weak status
# and undamped semantic activation put it above welcome/trust
# on a live tea-shop task. Companion glue exemption is for seed
# vocabulary only, semantic activation is sense-damped like
# graph spread, and weak words never enter the main lit pass
# however strongly one seed lit them.
_bub = Mind(Store(tempfile.mktemp(suffix=".db")))
for _i in range(6):
    _bub.observe("bubble tea foam pearl milk sugar drink",
                 source="sensed-news")
_bub.store.add_node("bubble", field="people")
for _i in range(4):
    _bub.observe("shop customers welcome trust regulars morning",
                 source="agent-report")
    _bub.observe("tea shop customers warm welcome daily",
                 source="agent-report")
_bub.store.rebuild_embeddings()
_r_bub = think_task_fast(
    _bub, "test", "help my small tea shop get more customers "
                  "on a low budget")
_w_bub = [a["word"] for a in _r_bub["inner_state"]["associations"]]
assert _w_bub[0] == "welcome", _w_bub
assert "bubble" not in _w_bub, _w_bub
assert "trust" in _w_bub, _w_bub
print("single-anchor sense capture OK:", _w_bub)
# Corpus degree is not commonness + build identity is visible:
# bubble/origin (degree 16, never lived) must not ground as
# "common concepts"; market (everyday lexicon) still does.
assert not is_grounded("bubble", "people", support=2,
                       connections=16, lived_support=0,
                       source="conceptnet")
assert not is_grounded("origin", "life", support=2,
                       connections=16, lived_support=0,
                       source="conceptnet")
assert is_grounded("market", "business", support=2,
                   connections=16, lived_support=0,
                   source="conceptnet")
from config import BUILD as _BUILD
assert isinstance(_BUILD, str) and _BUILD
print("corpus-degree grounding + build marker OK:", _BUILD)
# Bridge-scored distant fill: a grounded lived word tied by a
# structure relation to the task, with zero activation, is
# distant WITH a path and must slate ahead of generic seed
# padding, labelled with the bridge -- not flat 0.18 "no path
# yet" indistinguishable from seed fill (live slates 5-6/8 seed).
_slate_b = _dm.build_associations(
    [(0.9, "road")],
    [{"name": "harvest", "field": "nature", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5,
      "lived_support": 3, "source": "lived"},
     {"name": "sleep", "field": "life", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5},
     {"name": "dream", "field": "mind", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5},
     {"name": "people", "field": "life", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5}],
    {"road": "business", "harvest": "nature"},
    {"road": [{"a": "road", "rel": "cause", "b": "harvest",
               "weight": 1.0, "source": "lived"}],
     "harvest": [{"a": "road", "rel": "cause", "b": "harvest",
                  "weight": 1.0, "source": "lived"}]},
    {}, {}, target=8,
    grounded_of={"road": True}, task_fields={"business"},
    act={"road": 0.9}, exclude={"shop"})
_b_words = [a["word"] for a in _slate_b]
assert "harvest" in _b_words, _slate_b
_harv = _slate_b[_b_words.index("harvest")]
assert "road" in _harv["why"] and "harvest" in _harv["why"] \
    and "bridged to" not in _harv["why"], _harv
assert _harv["strength"] > 0.12, _harv
_seed_fill = [a for a in _slate_b
              if "no path yet" in a["why"]]
assert all(a["strength"] == 0.12 for a in _seed_fill), _slate_b
assert _b_words.index("harvest") < min(
    (_b_words.index(a["word"]) for a in _seed_fill),
    default=99), _slate_b
print("bridge distant fill OK:", _b_words)
# Bridge direction: candidate as subject of a book requires
# arrow into a lit word is an unactivated subject, not a
# bridge (fiddle --requires--> practice headed a live exam
# idea); the partner's outgoing arrow still bridges.
_slate_f = _dm.build_associations(
    [(0.9, "practice")],
    [{"name": "fiddle", "field": "life", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5,
      "lived_support": 3, "source": "lived"},
     {"name": "patience", "field": "feelings", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5,
      "lived_support": 3, "source": "lived"}],
    {"practice": "education"},
    {"practice": [
        {"a": "fiddle", "rel": "requires", "b": "practice",
         "weight": 1.0, "evidence": "conceptnet:requires"},
        {"a": "practice", "rel": "requires", "b": "patience",
         "weight": 1.0, "evidence": "conceptnet:requires"}]},
    {}, {}, target=8,
    grounded_of={"practice": True},
    task_fields={"education"},
    act={"practice": 0.9}, exclude={"exam"})
_f_words = [a["word"] for a in _slate_f]
assert "patience" in _f_words, _slate_f
assert not any("bridged" in a["why"] for a in _slate_f
               if a["word"] == "fiddle"), _slate_f
assert _f_words.index("patience") < (
    _f_words.index("fiddle") if "fiddle" in _f_words else 99), \
    _slate_f
print("bridge direction OK:", _f_words)
# Number/request-frame seeding: "exam in one week" seeded PPMI
# from "one" and species headed a live exam slate; "what idea"
# seeded thinking/innovation on an empty-shop task. Number
# words are closed class (never nodes/seeds), request nouns
# and durations do not seed or set task fields.
from predict import words_of as _words_of
assert "one" not in _words_of(
    "prepare for an exam in one week"), _words_of(
    "prepare for an exam in one week")
_seed_mind = Mind(Store(tempfile.mktemp(suffix=".db")))
for _t in ("one species survives one habitat one season",
           "species one population one species diversity",
           "idea thinking innovation idea thinking innovation",
           "students exam practice questions revision confidence",
           "student exam classroom practice confidence plan"):
    _seed_mind.observe(_t, source="agent-report")
_r_exam = think_task_fast(
    _seed_mind, "test",
    "How should a student prepare for an exam in one week?")
assert "species" not in _r_exam["activated"], _r_exam["activated"]
assert "period" not in _r_exam["activated"], _r_exam["activated"]
_r_idea = think_task_fast(
    _seed_mind, "test",
    "I have an empty shop, what earning idea needs little effort?")
assert "thinking" not in _r_idea["activated"], _r_idea["activated"]
assert "innovation" not in _r_idea["activated"], \
    _r_idea["activated"]
print("number/request seeding OK:", _r_exam["activated"],
      _r_idea["activated"])
# Companion fill ranking: a repeated episode companion with
# capped faint activation must outrank generic unactivated
# seed fill, not pad behind it.
_slate_c = _dm.build_associations(
    [(0.9, "market")],
    [{"name": "welcome", "field": "general", "support": 4,
      "visits": 0, "connections": 2, "novelty": 0.5,
      "lived_support": 4, "source": "lived"},
     {"name": "sleep", "field": "life", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5},
     {"name": "dream", "field": "mind", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5},
     {"name": "people", "field": "life", "support": 4,
      "visits": 0, "connections": 3, "novelty": 0.5}],
    {"market": "business"}, {}, {}, {}, target=8,
    grounded_of={"market": True}, task_fields={"business"},
    act={"market": 0.9, "welcome": 0.15}, exclude={"shop"},
    companion_from={"welcome": ("shop", 3)})
_c_words = [a["word"] for a in _slate_c]
assert "welcome" in _c_words, _slate_c
assert _c_words.index("welcome") < min(
    (_c_words.index(w) for w in ("sleep", "dream", "people")
     if w in _c_words), default=99), _slate_c
print("companion fill ranking OK:", _c_words)
# Lived memory outranks seed padding: trust (lived 6, visits 74)
# was buried under never-lived seeds (question/sleep support 2
# lived 0) by uncapped fill fatigue on a live tea-shop slate.
# Request-frame "idea" must never slate, companion or not.
_slate_l = _dm.build_associations(
    [(0.9, "market")],
    [{"name": "trust", "field": "feelings", "support": 6,
      "visits": 74, "connections": 3, "novelty": 0.05,
      "lived_support": 6, "source": "lived"},
     {"name": "question", "field": "mind", "support": 2,
      "visits": 22, "connections": 3, "novelty": 0.5,
      "lived_support": 0, "source": "lived"},
     {"name": "sleep", "field": "life", "support": 2,
      "visits": 24, "connections": 3, "novelty": 0.5,
      "lived_support": 0, "source": "lived"},
     {"name": "idea", "field": "world", "support": 10,
      "visits": 23, "connections": 3, "novelty": 0.35,
      "lived_support": 10, "source": "lived"}],
    {"market": "business"}, {}, {}, {}, target=8,
    grounded_of={"market": True}, task_fields={"business"},
    act={"market": 0.9, "idea": 0.19}, exclude={"shop"},
    companion_from={"idea": ("road", 2)})
_l_words = [a["word"] for a in _slate_l]
assert "idea" not in _l_words, _slate_l
assert "trust" in _l_words, _slate_l
assert _l_words.index("trust") < min(
    (_l_words.index(w) for w in ("question", "sleep")
     if w in _l_words), default=99), _slate_l
print("lived-over-seed fill OK:", _l_words)
# Lived seed vocabulary is memory, not padding: on the live
# tea-shop slate trust (lived 6, visits 74, unactivated) was
# absent while never-lived dream/question/safety/rest padded
# 4/8, because the unactivated-seed cap/deferral treated trust
# as generic fill and fatigue buried it in the last pass.
_pad = [{"name": w, "field": f, "support": 2, "visits": 5,
         "connections": 3, "novelty": 0.5, "lived_support": 0,
         "source": "lived"}
        for w, f in (("dream", "mind"), ("question", "education"),
                     ("safety", "life"), ("rest", "life"),
                     ("sleep", "life"), ("curiosity", "mind"))]
_slate_t = _dm.build_associations(
    [(0.9, "road"), (0.74, "market")],
    [{"name": "trust", "field": "feelings", "support": 6,
      "visits": 74, "connections": 3, "novelty": 0.05,
      "lived_support": 6, "source": "lived"},
     {"name": "people", "field": "life", "support": 11,
      "visits": 60, "connections": 3, "novelty": 0.05,
      "lived_support": 11, "source": "lived"}] + _pad,
    {"road": "business", "market": "business"}, {}, {}, {},
    target=8, grounded_of={"road": True, "market": True},
    task_fields={"business"},
    act={"road": 0.9, "market": 0.74}, exclude={"shop", "tea"})
_t_words = [a["word"] for a in _slate_t]
assert "trust" in _t_words, _slate_t
assert "people" in _t_words, _slate_t
# Padding still capped early: lived memory enters before the
# third never-lived seed, not after all of them.
_pad_in = [w for w in _t_words
           if w in ("dream", "question", "safety", "rest",
                    "sleep", "curiosity")]
assert _t_words.index("trust") < _t_words.index(_pad_in[2]), \
    _slate_t
print("lived seed not padding OK:", _t_words)
# A faint stray must not anoint its whole field: "exam" at
# activation 0.03 on a live tea-shop task made education a
# "lit field", boosting question/learn/exam onto the slate
# (3/8 education) ahead of lived distant memory. Only strongly
# lit words (>=0.2) bless a field, and distant fill takes one
# representative per foreign field.
def _fnode(w, f, lived=4, visits=10, support=None):
    return {"name": w, "field": f,
            "support": support or max(lived, 2),
            "visits": visits, "connections": 3, "novelty": 0.3,
            "lived_support": lived, "source": "lived"}
_slate_faint = _dm.build_associations(
    [(0.9, "road"), (0.74, "market"), (0.03, "exam")],
    [_fnode("trust", "feelings", 6, 74),
     _fnode("people", "life", 11, 60),
     _fnode("food", "life", 5, 40),
     _fnode("garden", "nature", 3, 5),
     _fnode("melody", "art", 3, 5),
     _fnode("question", "education", 0, 22, 2),
     _fnode("learn", "education", 6, 30),
     _fnode("exam", "education", 8, 30),
     _fnode("classroom", "education", 5, 5),
     _fnode("dream", "mind", 0, 20, 2),
     _fnode("safety", "life", 0, 20, 2),
     _fnode("calm", "feelings", 2, 20)],
    {"road": "business", "market": "business",
     "exam": "education"}, {}, {}, {}, target=8,
    grounded_of={"road": True, "market": True, "exam": True},
    task_fields={"business"},
    act={"road": 0.9, "market": 0.74, "exam": 0.03,
         "garden": 0.05, "melody": 0.04, "classroom": 0.05},
    exclude={"shop", "tea", "customers"})
_faint_words = [a["word"] for a in _slate_faint]
assert "trust" in _faint_words, _slate_faint
assert sum(a["field"] == "education"
           for a in _slate_faint) <= 1, _slate_faint
assert "question" not in _faint_words, _slate_faint
assert "learn" not in _faint_words, _slate_faint
print("faint stray field gate OK:", _faint_words)
# Modifier tags must not make a task about their field: live
# "regular"/"small" carry the weak sensed tag "education", so
# a tea-shop task counted as education and question/exam/learn
# stacked on its slate. An exam task is still education.
_mod = Mind(Store(tempfile.mktemp(suffix=".db")))
_mod.store.add_node("regular", field="education")
_mod.store.add_node("small", field="education")
for _s in (
        "customers like warm tea in a small shop near home",
        "regular customers trust the shop and people return "
        "for tea",
        "welcome and care make customers feel at home in "
        "the shop",
        "students prepare for an exam by asking questions "
        "and learn",
        "exam questions help students learn in the classroom",
        "garden flowers and melody calm people after work",
        "food and rest help family people feel safe",
        "trust grows when people keep promises so friends "
        "feel safe") * 3:
    _mod.observe(_s, source="test")
_mod_tea = think_task_fast(
    _mod, "test",
    "Grow a small tea shop with low budget and regular "
    "customers")
assert not any(a["field"] == "education" for a in
               _mod_tea["inner_state"]["associations"]), \
    _mod_tea["remote_associates"]
_mod_exam = think_task_fast(
    _mod, "test", "Prepare students for an exam with questions")
assert any(a["field"] == "education" for a in
           _mod_exam["inner_state"]["associations"]), \
    _mod_exam["remote_associates"]
print("modifier field gate OK:", _mod_tea["activated"],
      "|", _mod_exam["activated"])

# Dashboard overhaul: full graph carries every word/link in
# compact arrays, activation records task lighting, dashboard
# draws real instanced spheres (not flat points).
_gf_store = Store(tempfile.mktemp(suffix=".db"))
for _w, _f in (("alpha", "mind"), ("beta", "life"), ("gamma", "tech")):
    _gf_store.add_node(_w, field=_f)
_gf_store.link("alpha", "beta", 1.5)
_gf_store.link("beta", "gamma", 0.5)
_gf = _gf_store.graph_full()
assert _gf["total_nodes"] == 3 and _gf["total_edges"] == 2, _gf
assert len(_gf["names"]) == len(_gf["field_idx"]) == 3
assert len(_gf["edges"]) == 6  # flat [i, j, weight*10] triples
assert all(0 <= _gf["edges"][k] < 3 for k in (0, 1, 3, 4))
from dashboard import dashboard_html as _dh2
_html = _dh2("JagMind", "tag")
for _marker in ("InstancedMesh", "SphereGeometry", "/graph/full",
                "/activation", "startWave", "giveTask",
                "backdrop-filter", "clampDist"):
    assert _marker in _html, _marker
assert "THREE.Points" not in _html
print("dashboard full-graph + spheres OK")

# ================= GAP-FIX: forms/methods/causation/recall ==========# Interfaces under test: tick phase order SALIENCE->ENRICH->GENERATE
# ->EVALUATE; thought form/method/evidence/consequence + metrics
# form/method/text; method_stats + feedback(method=, deliberate=,
# prior=) directed intervention edges; store.recall context/emotion
# scoring; meaning.phrase_concepts; held-out observe->recall.
import re as _re_gap
_FORMS = {"analogy", "cause", "warning", "question", "plan",
          "competition"}
_OLD_TPL = _re_gap.compile(
    r"connects to .* through .* That path is the evidence")


_gap_seed_counter = [20261229]


def _gap_mind():
    # deterministic seeds (Farhan audit §6): unseeded rng +
    # wall-clock tick budget made the competition-form
    # assert intermittent under shared CPU. The budget is
    # a production latency guard, not asserted behaviour,
    # so the harness raises it; asserts are not weakened.
    import random as _random
    _gap_seed_counter[0] += 1
    _seed = _gap_seed_counter[0]
    _m = Mind(Store(tempfile.mktemp(suffix=".db")))
    _m.rng = _random.Random(_seed)
    _m.generator.rng = _random.Random(_seed + 1)
    _m.tick_budget_s = 60.0
    _m._test_seed = _seed
    setattr(_m, "offline", True)  # curiosity verify: no network
    return _m


# bench gap-fix keys (b = run(200) above): forms diverse, old
# template zero, method stats present, held-out facts recalled
assert b["template_instances"] == 0, b["template_instances"]
assert len(b["thought_forms"]) >= 3, b["thought_forms"]
assert b["method_stats"] and any(
    v["tried"] >= 3 for v in b["method_stats"].values()), \
    b["method_stats"]
assert b["method_success_diversity"] >= 0
assert b["held_out_detail"]["recall_fraction"] == 1.0, \
    b["held_out_detail"]
assert 0.5 <= b["held_out_learning"] <= 1.0, b["held_out_learning"]
print("gap bench OK forms", b["thought_forms"],
      "diversity", b["method_success_diversity"],
      "held_out", b["held_out_learning"], b["held_out_detail"])

# phase order enrich-before-generate; >=3 forms; zero old template;
# recall/social/imagine modes actually win ticks (metrics methods)
_g = _gap_mind()
for _s in ("rain helps crops grow because water reaches fields",
           "students learn by asking questions like curious children",
           "trust grows when people keep promises so friends feel safe",
           "sleep helps memory consolidate because rest repairs the mind",
           "music calms people after work like rest for the body",
           "curiosity makes questions grow therefore learning deepens",
           "customers like warm tea in a small shop near home"):
    _g.observe(_s, source="test")
for _s in ("friends talk and care for people instead of staying alone",
           "Asha keeps promises and friends feel safe with her care",
           "people talk with Asha and trust grows through warm care"):
    _g.observe(_s, source="test", person="Asha")
_r = _g.tick()
_ph = _r["phases"]
assert _ph.index("SALIENCE") < _ph.index("ENRICH") \
    < _ph.index("GENERATE") < _ph.index("EVALUATE"), _ph
_t = _r["thought"] or {}
assert _t.get("form") in _FORMS and _t.get("method"), _t
assert _t.get("evidence") and _t.get("consequence"), _t
for _ in range(159):
    _g.tick()
_gm = [x for x in _g.metrics if x["activity"] != "feedback"]
assert all(x.get("form") in _FORMS and x.get("method")
           and x.get("text") for x in _gm), _gm[:3]
_gforms = {x["form"] for x in _gm}
_gmethods = {x["method"] for x in _gm}
assert len(_gforms) >= 3, _gforms
assert not any(_OLD_TPL.search(x["text"]) for x in _gm)
assert {"recall", "imagine"} <= _gmethods, _gmethods
# social simulation needs a known person and a care deficit to
# steer it; a dedicated social mind must win social ticks
_gs = _gap_mind()
for _s in ("friends talk and care for people instead of staying alone",
           "Asha keeps promises and friends feel safe with her care",
           "people talk with Asha and trust grows through warm care",
           "trust grows when people keep promises so friends feel safe"):
    _gs.observe(_s, source="test", person="Asha")
for _ in range(60):
    _gs.homeo.adjust(connection=-.45)
    _gs.tick(seed_words=["people", "care", "talk"])
_smethods = {x["method"] for x in _gs.metrics
             if x["activity"] != "feedback"}
assert "social" in _smethods, _smethods
assert {"recall", "social", "imagine"} <= (_gmethods | _smethods)
print("gap phases/forms/methods OK", sorted(_gforms),
      sorted(_gmethods | _smethods))

# feelings steering is monotonic: each deficit bids for the
# mode that serves it, harder as the deficit deepens (care
# -> social simulation first of all, not only skeletons)
from homeostasis import Homeostasis as _HomeoSteer
for _need, _mode in (("care", "social"), ("play", "imagine"),
                     ("safety", "recall"), ("grief", "recall"),
                     ("seek", "blend"), ("rage", "walk")):
    _biases = []
    for _v in (0.5, 0.35, 0.2, 0.05):
        _h = _HomeoSteer()
        _h.v[_need] = min(_v, _h.BASE[_need])
        _biases.append(
            _h.steering()["method_bias"].get(_mode, 0.0))
    assert _biases == sorted(_biases) \
        and _biases[-1] > _biases[0], (_need, _mode, _biases)
_hcare = _HomeoSteer()
_hcare.v["care"] = 0.0
_care_bias = _hcare.steering()["method_bias"]
assert _care_bias["social"] == max(_care_bias.values()), _care_bias
print("feelings steering monotonic OK", _care_bias)

# deliberate + prior feedback earns a directed intervention edge;
# non-deliberate feedback, and deliberate-but-not-prior, earn none
_g2 = _gap_mind()
_g2.observe("watering seedlings brings steady growth in the garden",
            source="test")
_g2.observe("pruning roses brings spring blooms in the garden",
            source="test")
assert not _g2.store.directed_edges(["seedlings", "growth"])
_g2.feedback("watering seedlings", True, result="garden growth",
             deliberate=False, action="watering seedlings",
             outcome="garden growth", prior=True)
assert not _g2.store.directed_edges(["seedlings", "growth"]), \
    _g2.store.directed_edges(["seedlings", "growth"])
_g2.feedback("watering seedlings", True, result="garden growth",
             deliberate=True, action="watering seedlings",
             outcome="garden growth", prior=True)
_edges = _g2.store.directed_edges(["seedlings", "growth"])
assert _edges and "seedlings" in str(_edges).lower() \
    and "growth" in str(_edges).lower(), _edges
_g2.feedback("pruning roses", True, result="spring blooms",
             deliberate=True, action="pruning roses",
             outcome="spring blooms", prior=False)
assert not _g2.store.directed_edges(["roses", "blooms"]), \
    _g2.store.directed_edges(["roses", "blooms"])
print("gap intervention edge OK", _edges)

# method_stats rates move with feedback(method=): success lifts a
# method above the prior, repeated failure pulls it back down
_g3 = _gap_mind()
_g3.feedback("recall a promise kept", True, method="recall")
_st = _g3.method_stats()["recall"]
assert _st["tried"] >= 1 and _st["success"] >= 1 \
    and _st["rate"] > 0.5, _st
for _ in range(4):
    _g3.feedback("recall a promise kept", False, method="recall")
_st2 = _g3.method_stats()["recall"]
assert _st2["tried"] > _st["tried"] \
    and _st2["rate"] < _st["rate"], (_st, _st2)
_g3.feedback("imagine a scene", False, method="imagine")
assert _g3.method_stats()["imagine"]["rate"] < 0.5, \
    _g3.method_stats()
print("gap method_stats OK", _g3.method_stats())

# belief revision: a seeded contradiction competes with the new
# thought and surfaces as a competition-form thought
_g4 = _gap_mind()
for _ in range(3):
    _g4.observe("practice builds confidence for students in class",
                source="test")
for _ in range(10):
    _g4.tick(seed_words=["practice", "confidence"])
_g4.observe("practice does not build confidence for students",
            source="test")
_g4.observe("practice prevents confidence and students fear class",
            source="test")
# the older, stronger rival belief already in memory
_g4.store.save_thought(
    "reflect",
    "practice does not build confidence; practice prevents "
    "confidence in students", 0.99, ["practice", "confidence"])
_comp = None
for _ in range(40):
    _r4 = _g4.tick(seed_words=["practice", "confidence"])
    if (_r4.get("thought") or {}).get("form") == "competition":
        _comp = _r4["thought"]
        break
assert _comp is not None, {
    "seed": _g4._test_seed,
    "forms": [x.get("form") for x in _g4.metrics[-40:]],
    "texts": [(x.get("thought") or {}).get("text")
              for x in _g4.metrics[-10:]]}
assert _comp.get("evidence") and _comp.get("consequence"), _comp
print("gap competition OK", _comp["text"][:110])
# the first competition saying is judged on its own wording:
# gate-clean and emitted even though its chain was thought
# before, and the same rival does not bid it again tick after
# tick once the conflict has been surfaced
assert (_comp.get("gate") or {}).get("ok"), _comp.get("gate")
assert _g4._repeat_of_recent(_comp, own_form=True), _comp
for _ in range(10):
    _r4b = _g4.tick(seed_words=["practice", "confidence"])
    assert (_r4b.get("thought") or {}).get("form") \
        != "competition", _r4b.get("thought")
from generation import emit_gate as _eg_comp
_comp_gate = {"text": "A stored claim stands against the new "
                      "one over alpha and beta.",
              "form": "competition", "chain": ["alpha", "beta"],
              "connection": ["alpha", "beta"],
              "evidence": "[lived contradiction] alpha and "
                          "beta contested",
              "coherence": 0.9}
assert _eg_comp(_comp_gate,
                recent_chains=[["alpha", "beta"]])["ok"], \
    _eg_comp(_comp_gate, recent_chains=[["alpha", "beta"]])
assert not _eg_comp(
    _comp_gate, recent_texts=[_comp_gate["text"]],
    recent_chains=[["alpha", "beta"]])["ok"]
# same mechanism, unrelated domain: no word of the segment
# above is special-cased
_g4b = _gap_mind()
for _ in range(3):
    _g4b.observe("rain fills wells for farmers in villages",
                 source="test")
for _ in range(10):
    _g4b.tick(seed_words=["rain", "wells"])
_g4b.observe("rain does not fill wells for farmers",
             source="test")
_g4b.observe("rain empties wells and farmers fear drought",
             source="test")
_g4b.store.save_thought(
    "reflect",
    "rain does not fill wells; rain empties wells for farmers",
    0.99, ["rain", "wells"])
_comp_b = None
for _ in range(40):
    _r4c = _g4b.tick(seed_words=["rain", "wells"])
    if (_r4c.get("thought") or {}).get("form") == "competition":
        _comp_b = _r4c["thought"]
        break
assert _comp_b is not None, {
    "seed": _g4b._test_seed,
    "forms": [x.get("form") for x in _g4b.metrics[-40:]],
    "texts": [(x.get("thought") or {}).get("text")
              for x in _g4b.metrics[-10:]]}
assert (_comp_b.get("gate") or {}).get("ok"), _comp_b.get("gate")
print("gap competition bid/gate/repeat OK",
      _comp_b["text"][:110])

# phrase concepts: adj+noun and verb+object units, negation pairs
from meaning import phrase_concepts as _phrase_concepts
_pc = _phrase_concepts(
    "warm tea in a small shop helps people build trust")
_phrases = [p["phrase"] if isinstance(p, dict) else str(p)
            for p in _pc["phrases"]]
assert "warm tea" in _phrases, _pc
assert "build trust" in _phrases, _pc
_kinds = {p.get("kind") for p in _pc["phrases"]
          if isinstance(p, dict)}
assert {"adj_noun", "verb_object"} <= _kinds, _pc
_pc2 = _phrase_concepts("not fear but trust guides students")
assert _pc2["negations"] and "fear" in str(_pc2["negations"]) \
    and "trust" in str(_pc2["negations"]), _pc2
# bare absence states no opposition: pairing the negated
# concept with its nearest neighbour invented water
# --opposite--> rain (and money --opposite--> appointments
# live); only an explicit "not X but Y" contrast is a pair
_pc3 = _phrase_concepts("rain does not save water for farmers")
assert not _pc3["negations"], _pc3
assert not _phrase_concepts(
    "reduce missed appointments without spending much "
    "money")["negations"]
print("gap phrase_concepts OK", _phrases, _pc2["negations"])

# recall context/emotion scoring: same query term in both
# episodes; workspace context and emotion each pick their match,
# even against recency, with recall_score/score_parts exposed
_g6 = _gap_mind()
_g6.store.save_episode(
    "test", "lantern glows beside quiet harbor water and boats",
    ["lantern", "glows", "quiet", "harbor", "water", "boats"],
    None, emotion="calm")
_g6.store.save_episode(
    "test", "lantern hangs above busy market stalls and crowds",
    ["lantern", "hangs", "busy", "market", "stalls", "crowds"],
    None, emotion="sadness")
_hits = _g6.store.recall("lantern", 5,
                         context_words=["harbor", "water", "boats"])
assert _hits and "harbor" in _hits[0]["text"], _hits
assert _hits[0]["recall_score"] >= _hits[-1]["recall_score"], _hits
assert any("workspace" in k or "context" in k
           for k in _hits[0]["score_parts"]), _hits[0]
_hits = _g6.store.recall("lantern", 5,
                         context_words=["market", "stalls", "crowds"])
assert _hits and "market" in _hits[0]["text"], _hits
_hits = _g6.store.recall("lantern", 5, emotion="calm")
assert _hits and "harbor" in _hits[0]["text"], _hits
assert any("emotion" in k for k in _hits[0]["score_parts"]), _hits[0]
_hits = _g6.store.recall("lantern", 5, emotion="sadness")
assert _hits and "market" in _hits[0]["text"], _hits
print("gap recall context/emotion OK",
      _hits[0]["recall_score"], _hits[0]["score_parts"])

# held-out mini: fresh-domain fact unknown before, observed once,
# still recalled after intervening ticks (anchor-only query)
_g7 = _gap_mind()
_g7.observe("rain helps crops grow because water reaches fields",
            source="test")
_g7.observe("students learn by asking questions like children",
            source="test")
assert not _g7.store.recall("brine", 5)
for _ in range(10):
    _g7.tick()
_g7.observe("kelp thrives in cold brine pools beside harbor stones",
            source="test")
for _ in range(30):
    _g7.tick()
_hits7 = _g7.store.recall("brine", 5)
assert _hits7 and any("kelp" in (h.get("text") or "")
                      for h in _hits7), _hits7
assert _g7.recall("brine")["found"]
print("gap held-out mini OK", _hits7[0]["text"])

# eval-driven loop: facts, structural evidence, low_confidence,
# no template headline, need not defaulting to security
_e1 = _gap_mind()
_e1.observe("ants reinforce short trails because pheromone "
            "evaporates on long paths", source="test")
_facts = _e1.store.facts_all(50)
assert _facts and any("ants" in f["text"] for f in _facts), _facts
from task_engine import think_task_fast as _ttf, detect_language
_r = _ttf(_e1, "test",
          "how can delivery vans choose routes that improve "
          "as more vans travel them")
_ev = _r["inner_state"]["evidence"]
assert _ev["abstract_structure"] and "signature" in _ev
assert all("the engine, not" not in c for c in _r["candidates"])
assert _r["status"] in ("done", "low_confidence")
_rh = _ttf(_e1, "test", "मुझे सुबह जल्दी उठना है क्या करूँ")
assert _rh["status"] == "low_confidence" and _rh["candidates"] == []
assert detect_language("meri dukaan hai grahak paise late dete "
                       "hain kaise control karu") == "hinglish"
_rn = _ttf(_e1, "test", "asdf qwer zxcv blorp glorp snizzle")
assert _rn["status"] == "low_confidence", _rn["status"]
_fb = _e1.feedback("used ant trails", True, "worked",
                   fact_ids=[_facts[0]["id"]])
assert _fb["facts_adjusted"] == 1, _fb
print("eval loop facts/evidence/low_confidence OK",
      _r["status"], _ev["abstract_structure"])
# English-only gate BEFORE ingestion + one emit gate on all
# surfaces: non-English observe/ask refuse low_confidence with
# the exact message, learn/chain/focus nothing; English ask
# still focuses; own/imagine payloads pass the shared gate.
from predict import STOP as _STOPQ
from generation import emit_gate as _emit_gate, NON_ENGLISH_TOKENS as _NET
_q1 = _gap_mind()
_q1.observe("rain helps crops grow because water reaches fields",
            source="test")
_q1.observe("students learn by asking questions like curious children",
            source="test")
_before_nodes = {n["name"] for n in _q1.store.graph()["nodes"]}
_obs = _q1.observe("aaj mausam bahut thanda hai aur baarish ho "
                   "rahi hai chai acchi lagegi", source="test")
assert _obs["status"] == "low_confidence", _obs
assert _obs["message"].startswith(
    "unsupported language (hinglish): mind thinks "
    "in English only"), _obs
assert not _obs["words"] and not _obs["learned_words"], _obs
_names = {n["name"] for n in _q1.store.graph()["nodes"]}
assert not (_names - _before_nodes) & {
    "mausam", "thanda", "baarish", "chai", "acchi", "lag"}, _names
_ask = _q1.ask_question("aaj mausam kaisa hai chai peene ka mann "
                        "kar raha hai")
assert _ask["status"] == "low_confidence", _ask
assert _ask["mind_says"] == _obs["message"], _ask
assert not _ask["chain"] and not _ask["focus"], _ask
assert not _ask["sentence_chain"], _ask
_ask_h = _q1.ask_question("batao thanda paani peeyun kya")
assert _ask_h["status"] == "low_confidence" and not _ask_h["chain"]
_ask2 = _q1.ask_question("why do planets move in ellipses around "
                         "the sun")
assert _ask2["chain"] and _ask2["chain"][0] in {
    "planets", "move", "ellipses", "sun"}, _ask2
assert "than" not in _ask2["chain"]
assert not (set(_ask2["chain"]) & _NET), _ask2
# emit gate: 30 own/imagine, no STOP/non-English chain, evidence
# cites both connection tokens from one tagged source, coherence
# floor + gate ok on non-silent, no boilerplate headline
_texts30 = []
for _i in range(30):
    _t = (_q1.own_thought() if _i % 2 else _q1.imagine())
    assert _t.get("form") and _t.get("method"), _t
    assert not (set(_t.get("chain") or []) & _STOPQ), _t
    assert not (set(_t.get("chain") or []) & _NET), _t
    _conn = [str(c).lower() for c in _t.get("connection") or []]
    if len(_conn) >= 2 and not _t.get("silent"):
        assert all(c in str(_t.get("evidence", "")).lower()
                   for c in _conn[:2]), _t
        assert _t.get("coherence", 0) >= 0.5, _t
        assert (_t.get("gate") or {}).get("ok"), _t
        assert "[" in str(_t.get("evidence", "")), _t
    _low = str(_t.get("thought", "")).lower()
    assert "committing before testing" not in _low, _t
    assert "structural prior" not in _low, _t
    _texts30.append(_t.get("thought", ""))
import difflib as _dl
_pairs30 = sum(
    1 for _i in range(len(_texts30)) for _j in range(_i + 1, len(_texts30))
    if _dl.SequenceMatcher(
        None, " ".join(_texts30[_i].lower().split()),
        " ".join(_texts30[_j].lower().split())).ratio() >= 0.85)
assert _pairs30 == 0, (_pairs30, _texts30)
# surface gate contract: a non-silent gate-failed thought
# (the duplicate wonder/curiosity/learn/question imagine
# failure) never leaves own/imagine/wander or their sibling
# surfaces. The surface regenerates on different seed
# material a bounded number of times, then stays honestly
# silent with the measured reason instead of emitting it.
def _gate_stub_mind(_script):
    _m = _gap_mind()
    _calls = []
    def _tick(seed_words=(), goal_words=()):
        _calls.append(list(seed_words))
        _t = dict(_script[min(len(_calls) - 1,
                               len(_script) - 1)])
        _m._remember_thought(_t)
        _m.recent_chains = (_m.recent_chains
                            + [list(_t.get("chain") or [])])[-40:]
        return {"activity": "wander", "need": "seek",
                "thought": _t, "emitted": False,
                "feelings": "calm and curious"}
    _m.tick = _tick
    return _m, _calls
_gate_base = {
    "chain": ["wonder", "curiosity", "learn", "question"],
    "connection": ["wonder", "question"],
    "evidence": "[lived graph path] wonder -> curiosity "
                "-> learn -> question",
    "coherence": 0.8, "groundedness": 0.7, "score": 0.7,
    "form": "question", "method": "imagine",
    "consequence": "the question stays open"}
_gate_fail = {**_gate_base,
    "text": "What does wonder teach curiosity when a "
            "question learns to ask itself again?",
    "silent": False,
    "gate": {"ok": False,
             "reasons": ["duplicate of recent thought"]}}
_gate_ok = {**_gate_base,
    "chain": ["rain", "crops", "water", "fields"],
    "connection": ["rain", "fields"],
    "text": "Rain reaches fields through water, and crops "
            "answer with growth.",
    "silent": False, "gate": {"ok": True, "reasons": []}}
for _surf_name in ("own_thought", "imagine", "wander",
                   "build_new_link", "sentence_dive_step"):
    _gm2, _calls = _gate_stub_mind([_gate_fail, _gate_ok])
    _surf = getattr(_gm2, _surf_name)(
        **({"seed": "rain"} if _surf_name == "wander"
           else {"drive_words": ["rain"]}
           if _surf_name == "sentence_dive_step" else {}))
    assert len(_calls) == 2, (_surf_name, _calls)
    assert _calls[0] != _calls[1], (_surf_name, _calls)
    if _surf_name in ("wander", "sentence_dive_step"):
        assert _calls[1][0] == "rain", (_surf_name, _calls)
    assert not _surf["silent"] and _surf["gate"]["ok"], _surf
    assert (_surf.get("thought") or _surf.get("sentence")) \
        == _gate_ok["text"], _surf
_gm2, _calls = _gate_stub_mind([_gate_fail, _gate_ok])
_live = _gm2.live_tick()
assert len(_calls) == 2 and _calls[0] != _calls[1], _calls
assert not _live["thought"]["silent"] \
    and _live["thought"]["gate"]["ok"], _live
# a silent thought duplicating a recent saying regenerates
# too, so returned texts cannot pair-duplicate either
_gm2, _calls = _gate_stub_mind([
    {**_gate_ok, "silent": True,
     "gate": {"ok": False, "reasons": ["ungrounded evidence"]}},
    {**_gate_ok,
     "chain": ["sleep", "memory", "rest", "mind"],
     "connection": ["sleep", "mind"],
     "text": "Sleep lets rest repair memory while the "
             "mind consolidates."}])
_gm2._remember_thought(_gate_ok)
_gm2.recent_chains = [_gate_ok["chain"]]
_surf = _gm2.own_thought()
assert len(_calls) == 2 and not _surf["silent"], (_calls, _surf)
assert _surf["thought"].startswith("Sleep lets rest"), _surf
# regeneration exhausted: bounded tries, then honest silent
# with the gate reason, never the failed duplicate text
_gm2, _calls = _gate_stub_mind([_gate_fail])
_surf = _gm2.imagine()
assert len(_calls) == 4, _calls
assert len({tuple(c) for c in _calls}) == 4, _calls
assert _surf["silent"] and _surf["form"] and _surf["method"], _surf
assert "duplicate of recent thought" in _surf["silent_reason"], _surf
assert _surf["thought"] != _gate_fail["text"], _surf
assert not (set(_surf["chain"]) & _STOPQ), _surf
assert not (set(_surf["chain"]) & _NET), _surf
# sibling surfaces on the real mind obey the same contract
for _i in range(5):
    for _surf in (_q1.wander(seed="rain"),
                  _q1.build_new_link(),
                  _q1.sentence_dive_step()):
        assert _surf.get("form") and _surf.get("method"), _surf
        assert _surf.get("silent") or \
            (_surf.get("gate") or {}).get("ok"), _surf
print("surface gate contract OK", _surf["silent"],
      _surf.get("silent_reason"))
# boilerplate: 160-tick gap mind headlines are clean, template 0
assert not any(
    phrase in x["text"].lower()
    for x in _gm for phrase in (
        "committing before testing", "structural prior",
        "worst cause is still")), [x["text"] for x in _gm
                                   if "structural" in x["text"].lower()]
assert b["boilerplate_instances"] == 0, b["boilerplate_instances"]
assert b["language_gate_ok"], b["quality_detail"]
assert b["duplicate_emit_rate"] < 0.02, b["duplicate_emit_rate"]
assert b["ask_relevance_rate"] == 1.0, b["ask_relevance_rate"]
assert b["stopword_leak_rate"] == 0.0, b["stopword_leak_rate"]
print("english gate + emit gate OK", _ask["status"],
      _ask2["chain"], "dup pairs30", _pairs30,
      "bench dup", b["duplicate_emit_rate"])
# thought quality: proper-name headline chains and question-echo
# thoughts are demoted at generation, not merely gate-rejected.
# A sensed name episode + asks ingested through the task path
# must never surface as own thoughts; a socially lived person
# name stays legal; own question form stays legal.
from generation import (statement_gist as _sgist,
                        question_echo as _qecho, emit_gate as _egate)
assert _sgist("how do magnets attract iron?",
              "agent-ask") == ""
assert _sgist("students fear exams, how to help them",
              "agent-task") == "students fear exams"
assert _sgist("Customers stopped coming because prices rose. "
              "How do I win them back?",
              "agent-task").startswith("Customers stopped")
assert _qecho("In that memory, how do magnets attract iron, "
              "because iron still arrives beside it.")
assert not _qecho("If mid vanished, would rain find another "
                  "road to crops, perhaps through water?")
assert not _egate({"text": "Memory holds ledesma -> village.",
                   "chain": ["ledesma", "village"],
                   "name_chain": ["ledesma"],
                   "connection": ["ledesma", "village"],
                   "evidence": "[lived graph path] ledesma -> "
                               "village",
                   "coherence": 0.9})["ok"]
_nq = _gap_mind()
_nq.observe("Asha helped farmers repair the village pump and "
            "neighbours trusted her care",
            source="test", person="Asha")
_nq.observe("rain helps crops grow because water reaches fields",
            source="test")
_nq.observe("sleep helps memory consolidate because rest "
            "repairs the mind", source="test")
for _q in ("how do magnets attract iron?",
           "why does sleep help memory?",
           "how can a student build confidence when exams "
           "are near?"):
    think_task_fast(_nq, "test", _q)
assert any(e["source"] == "agent-ask"
           for e in _nq.store.recent_episodes(10)), \
    _nq.store.recent_episodes(10)
_name_fields = {"name", "junk", "chunk", "coined"}
for _i in range(60):
    if _i % 10 == 5:
        _nq.observe("Ledesma visited Cogolla village community "
                    "in Rioja and met local farmers",
                    source="news")
        think_task_fast(_nq, "test",
                        "how do magnets attract iron?")
    _th = _nq.tick()["thought"] or {}
    _bad = [w for w in _th.get("chain") or []
            if w != "asha" and (_nq.store.node(w) or {}).get(
                "field") in _name_fields]
    assert not _bad, (_bad, _th)
    assert not _qecho(_th.get("text")), _th
    assert "how do magnets" not in _th.get("text", "").lower(), _th
    assert not ({"ledesma", "cogolla", "rioja"}
                & set(_th.get("chain") or [])), _th
print("name-junk + question-echo demotion OK")
# Deeper name/rare demotion + field-coherence gate (live junk:
# Levant/company/chartered, allan->shaw->copse, haywood,
# turkey/company/education; then watthana/amphoe/sai,
# pallette/costello/helene, harlan/kenneth -- non-lexicon,
# barely lived, low degree, in life/health/art/people fields
# with visits/support inflated by circular own thoughts).
# Corpus mind + seeded headline/polluted names, 200 ticks:
# zero audit-list words in any chain or text, coherence>=0.5
# on >=95%, duplicate rate <0.01, forms present. Migration
# and dream demote/decay the polluted nodes; a socially lived
# person (Asha) and seed words stay exempt.
from meaning import capitalised_evidence as _capev
from meaning import name_morphology as _namemorph
_cap, _low = _capev("Allan visited Shaw village. farmers save water")
assert _cap.get("allan") and _cap.get("shaw") and not _low.get("allan")
assert _namemorph("haywood") and not _namemorph("farmers")
assert not _egate({"text": "Turkey then company then education.",
                   "chain": ["turkey", "company", "education"],
                   "connection": ["turkey", "education"],
                   "evidence": "[lived episode] turkey education",
                   "coherence": 0.9,
                   "field_coherence": 0.0})["ok"]
import corpus as _corpus
_cm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_cm, "offline", True)
_corpus.ingest(_cm.store)
for _s in ("rain helps crops grow because water reaches fields",
           "students learn by asking questions like curious children",
           "trust grows when people keep promises so friends feel safe",
           "sleep helps memory consolidate because rest repairs the mind",
           "markets move when supply changes but demand stays steady",
           "music calms people after work like rest for the body",
           "friends talk and care for people instead of staying alone",
           "curiosity makes questions grow therefore learning deepens",
           "customers like warm tea in a small shop near home",
           "farmers save water because careful irrigation helps crops"):
    _cm.observe(_s, source="bench",
                person="Asha" if _s.startswith("friends") else None)
for _s in ("Allan visited Shaw village near the copse and met "
           "local farmers",
           "Haywood opened a chartered company office for Levant trade",
           "Turkey company education talks opened in the city school",
           "Ledesma visited Cogolla village community in Rioja and "
           "met local farmers"):
    _cm.observe(_s, source="news")
# polluted live nodes: sensed labels in ordinary fields,
# barely lived, low degree, visits/support inflated
_polluted = {"watthana": "life", "amphoe": "general",
             "sai": "health", "pallette": "art",
             "costello": "art", "helene": "people",
             "harlan": "general", "kenneth": "education"}
for _w, _f in _polluted.items():
    _cm.store.add_node(_w, _f)
    _cm.store.link(_w, "people", 2.0)
    _cm.store.link(_w, "trust", 1.5)
    _cm.store.db.execute(
        "UPDATE nodes SET visits=40, support=10,"
        " lived_support=1 WHERE name=?", (_w,))
_cm.store.db.commit()
for _s in ("watthana amphoe sai district people water home",
           "pallette costello helene music people care",
           "harlan kenneth school people trust home"):
    _cm.observe(_s, source="news")
_gen_i = _cm.generator
_audit = {"levant", "allan", "shaw", "copse", "haywood",
          "chartered", "ledesma", "cogolla", "rioja"} \
    | set(_polluted)
assert all(_gen_i._is_name_word(_w) for _w in _audit), \
    [_w for _w in _audit if not _gen_i._is_name_word(_w)]
assert all(_gen_i._is_name_word(_w, tier="gist")
           and _gen_i._is_name_word(_w, tier="text")
           for _w in _polluted)
assert not _gen_i._is_name_word("asha")  # socially lived exempt
# thought material prefers lexicon/lived/common over rare labels
assert _gen_i._lived_common("trust") \
    > _gen_i._lived_common("watthana")
assert _gen_i._lived_common("people") \
    > _gen_i._lived_common("kenneth")
# migration demotes/decays polluted nodes, never seed/social
_cur_before = _cm.store.node("curiosity")
_cm.store.add_node("asha", "people")
for _w in ("asha", "curiosity"):
    _cm.store.db.execute(
        "UPDATE nodes SET visits=40, support=10 WHERE name=?",
        (_w,))
_cm.store.db.commit()
assert _cm.store.demote_rare_name_nodes() >= len(_polluted)
for _w in _polluted:
    _n = _cm.store.node(_w)
    assert _n["field"] == "junk", _n
    assert _n["visits"] <= _n["lived_support"], _n
    assert _n["support"] <= _n["lived_support"] + 2, _n
assert _cm.store.node("asha")["field"] != "junk"
assert _cm.store.node("curiosity")["field"] \
    == _cur_before["field"]
assert _cm.store.demote_rare_name_nodes() == 0  # idempotent
# dream repeats the demotion for nodes polluted since startup
_cm.store.db.execute(
    "UPDATE nodes SET field='life', visits=40, support=10"
    " WHERE name='watthana'")
_cm.store.db.commit()
_dream = _cm.dream()
assert _dream["rare_demoted"] >= 1, _dream
_n = _cm.store.node("watthana")
assert _n["field"] == "junk" and _n["visits"] <= 2, _n
assert _gen_i.field_coherence(
    ["turkey", "company", "education", "talks", "city"]) < 0.5
assert _gen_i.field_coherence(["farmers", "water", "irrigation"]) >= 0.5
assert _gen_i.field_coherence(["trust", "people", "care"]) >= 0.5
import difflib as _difflib
_chains, _texts, _forms, _cohs = [], [], {}, []
for _i in range(200):
    _th = _cm.tick()["thought"] or {}
    _chains.append(_th.get("chain") or [])
    _texts.append(_th.get("text") or "")
    _forms[_th.get("form")] = _forms.get(_th.get("form"), 0) + 1
    _cohs.append(_th.get("coherence") or 0)
    assert not (_audit & set(_th.get("chain") or [])), _th
    assert not (_audit & set(_re_gap.findall(
        r"[a-z]+", (_th.get("text") or "").lower()))), _th
    assert not {"turkey", "company", "education"} <= set(
        _th.get("chain") or []), _th
assert sum(_c >= 0.5 for _c in _cohs) / len(_cohs) >= 0.95, _cohs
_dups = sum(1 for _i, _t in enumerate(_texts) if any(
    _difflib.SequenceMatcher(None, _t.lower(), _u.lower()).ratio()
    >= 0.85 for _u in _texts[max(0, _i - 40):_i]))
assert _dups / len(_texts) < 0.01, (_dups, _forms)
assert len([_f for _f in _forms if _f]) >= 4, _forms
print("corpus name-junk 200 ticks OK", _forms, "dups", _dups)
# NO TEMPLATES (owner hard rule): wording is composed from the
# evidence/state of the moment. Function-word skeleton (content
# blanked) must spread: different evidence -> different
# structure; no skeleton dominates bench headlines; frame
# strings are gone from every surface touched here.
import re as _re_skel
_FUNC = set("the a an and or but if then so because before after "
            "through into from with without beside near at in on "
            "of to for is are was were be been it its this that i "
            "my me we you they he she what who how why does do did "
            "would could should can will not no only still yet "
            "already once more most least very".split())
def _skeleton(_t):
    return " ".join(_w if _w in _FUNC else "_"
                    for _w in _re_skel.findall(r"[a-z]+",
                                               _t.lower()))
_sk30 = [_skeleton(_t) for _t in _texts30]
assert len(set(_sk30)) / len(_sk30) >= 0.55, (
    len(set(_sk30)), _sk30)
# smoke bound here; the strict purge bar (< 0.02 tick, <= 0.02
# every surface, zero canned frames) is the collected
# acceptance gate at the end of this file, so one run lists
# every failing surface instead of stopping at the first
assert b["thought_skeleton_max_share"] < 0.15, (
    b["thought_skeleton_max_share"],
    b["thought_skeletons_distinct"])
assert b["template_instances"] == 0
for _frame in ("two beliefs compete", "warning first:",
               "plan worth testing:", "like a borrowed engine:",
               "i feel safe enough to think clearly"):
    assert not any(_frame in _t.lower() for _t in _texts30), _frame
# same chain, different evidence -> differently structured text
from generation import Generator as _Gen
_gen = _Gen(_q1.store)
_base_cand = {"chain": ["rain", "water", "crops"],
              "coherence": 0.72, "groundedness": 0.8,
              "novelty": 0.5, "score": 0.6}
_t_walk = _gen.thought({**_base_cand, "method": "walk"},
                       need="seek")
_t_recall = _gen.thought(
    {**_base_cand, "method": "recall",
     "episode": {"id": 99, "source": "test",
                 "text": "rain helps crops grow because water "
                         "reaches fields",
                 "words": ["rain", "water", "crops", "fields"]},
     "feeling_tag": "curiosity"}, need="calm")
_t_inv = _gen.thought(
    {**_base_cand, "method": "inversion",
     "skeleton": {"core_concept": "x", "mechanism": "y",
                  "structure_source": "structural-prior",
                  "who_it_serves": "farmers",
                  "why_it_works": "z", "first_step": "s",
                  "risk": "r", "failure_causes": []}},
    need="safety")
_sk_ev = {_skeleton(_t["text"])
          for _t in (_t_walk, _t_recall, _t_inv)}
assert len(_sk_ev) == 3, (_t_walk["text"], _t_recall["text"],
                           _t_inv["text"])
print("no-template skeleton OK", len(set(_sk30)), "/30",
      "bench max share", b["thought_skeleton_max_share"],
      "distinct", b["thought_skeletons_distinct"])
# feelings expression: state-derived diversity, stability, steering
from bench import _feelings_metrics as _fm
_f = _fm()
assert _f["feelings_expression_diversity"] >= 0.7, _f
assert _f["feelings_detail"]["stable_same_state"], _f
assert _f["feelings_detail"]["changes_with_state"], _f
assert b["feelings_expression_diversity"] >= 0.7, b.get(
    "feelings_expression_diversity")
from homeostasis import Homeostasis as _H2
_hx = _H2(); _e1 = _hx.express()
assert _hx.express() == _e1  # same state, same sentence
_hx.v["care"] = 0.05
assert _hx.express() != _e1  # changed state, changed sentence
assert "safe enough to think clearly" not in _hx.express()
assert _hx.steering()["top_deficit"] == "care"
assert _hx.steering()["field_bias"]  # feelings still steer
print("feelings diversity OK", _f["feelings_expression_diversity"],
      _f["feelings_detail"]["distinct"], "/",
      _f["feelings_detail"]["samples"])

# --- quality5 integration: gate contract, superset, sense, village,
# dashboard markers, corpus v2 (slices B/C/D asserts) ---
import gzip as _gz, json as _j5
from dashboard import dashboard_html as _dh5
_html5 = _dh5("JagMind", "tag")
for _m in ("hideTip", "wait=50", "LOCKED", "glass-grad"):
    assert _m in _html5, _m
assert "still thinking" not in _html5
_art5 = _j5.loads(_gz.open("corpus.json.gz", "rt").read())
assert _art5.get("version") == 2, _art5.get("version")
assert len(_art5["nodes"]) >= 70000, len(_art5["nodes"])
_f5 = {}
for _n in _art5["nodes"]:
    _f5[_n[1]] = _f5.get(_n[1], 0) + 1
assert _f5.get("cyber", 0) >= 700, _f5
assert _f5.get("business", 0) >= 3900, _f5
assert _f5.get("tech", 0) >= 10500, _f5
print("dashboard+corpus v2 OK", _f5.get("cyber"),
      _f5.get("business"), _f5.get("tech"))
# sense + village + new_idea on a lived-memory mind
_vm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_vm, "offline", True)
_vm.observe("farmers sell vegetables at the village mandi "
            "every morning", source="test")
_vm.observe("a phone app can show mandi prices to farmers "
            "in the village", source="test")
_vm.observe("students learn python on a phone with practice",
            source="test")
_vr = think_task_fast(
    _vm, "test",
    "how can a phone app help village farmers sell crops "
    "at the mandi for a fair price")
assert _vr["status"] == "done" and _vr["new_idea"], _vr["status"]
_dom = {"village", "farmer", "farmers", "mandi", "app",
        "crop", "crops", "phone", "price", "prices"}
_hits = lambda t: len(_dom & set(
    __import__("re").findall(r"[a-z]+", str(t).lower())))
assert _hits(_vr["new_idea"]) >= 2, _vr["new_idea"]
for _s in _vr["inner_state"]["idea_skeletons"]:
    assert _hits(_s["mechanism"]) >= 2, _s["mechanism"]
    assert _hits(_s["first_step"]) >= 1, _s["first_step"]
    assert "town" not in _s["mechanism"].lower().split()
print("village new_idea OK", _vr["new_idea"][:110])
# language gate exact + no ingestion
from task_engine import detect_language as _dl5
assert _dl5("aaj mausam kaisa hai chai peeyun") == "hinglish"
assert _dl5("How do bees find flowers?") == "english"
# Weak markers are ordinary English (main/me/do/log): a long
# English task must not be refused as Hinglish for them, while
# a dense weak-only Roman-Hindi cluster still refuses.
assert _dl5(
    "I have an empty shop on a main road in a village market "
    "and only 500 rupees. How can it earn money online with "
    "almost no daily work from me and no deliveries by me?"
) == "english"
assert _dl5("do not log me in on the main page, do it for "
            "me") == "english"
assert _dl5("kal din me kaam par") == "hinglish"
assert _dl5("main kal kaam par jaunga") == "hinglish"
_hr = think_task_fast(_vm, "test",
                      "mujhe batao aaj mausam kaisa hai")
assert _hr["status"] == "low_confidence"
assert _hr["low_confidence_reason"].startswith(
    "unsupported language (hinglish): mind thinks in "
    "English only"), _hr["low_confidence_reason"]
assert not _hr.get("activated") and not _hr.get("candidates")
print("language gate exact OK")
# --- slice A1: no dangling fact fragments in headlines ---
from generation import whole_clause as _wc_a
assert _wc_a("farmers sell crops to a;") == "farmers sell crops"
assert _wc_a("prices fall because there is no.") == "prices fall"
assert "..." not in _wc_a(
    "bread dough rises because yeast releases gas bubbles "
    "that stretch the gluten network until heat sets the crumb",
    70)
_fm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_fm, "offline", True)
for _fact in (
        "farmers in the village sell vegetables at the mandi "
        "every morning because there is no cold storage near "
        "their homes and prices fall by noon",
        "a phone app can show mandi prices to village farmers "
        "so they sell crops to a buyer who pays a fair price "
        "instead of the first middleman",
        "regular customers return to the tea shop every "
        "morning because the owner remembers how each person "
        "likes their tea and greets them by name",
        "students learn python faster when they run small "
        "programs daily and read error messages carefully "
        "instead of copying long tutorials"):
    _fm.observe(_fact, source="test")
_DANGLE_A = {"a", "an", "the", "to", "of", "for", "with",
             "and", "or", "but", "because", "so", "when",
             "while", "that", "than", "into", "from", "by",
             "at", "on", "in", "is", "are", "no", "instead"}
for _task_a, _dom_a in (
        ("how can village farmers get a fair price at the "
         "mandi", {"village", "farmers", "mandi", "price"}),
        ("how can a tea shop keep regular customers coming "
         "back", {"tea", "shop", "customers"}),
        ("how can students learn python programming on a "
         "phone", {"students", "python", "programming"})):
    _ra = think_task_fast(_fm, "test", _task_a)
    assert _ra["status"] == "done" and _ra["new_idea"], _ra
    for _txt_a in [_ra["new_idea"]] + _ra["candidates"]:
        assert "..." not in _txt_a, _txt_a
        for _seg_a in __import__("re").split(r"[.;]", _txt_a):
            _toks_a = __import__("re").findall(
                r"[a-z']+", _seg_a.lower())
            assert not _toks_a or _toks_a[-1] not in _DANGLE_A, \
                _txt_a
    assert len(_dom_a & set(__import__("re").findall(
        r"[a-z]+", _ra["new_idea"].lower()))) >= 2, \
        _ra["new_idea"]
    assert _ra["new_idea_provenance"]["words"], _ra
print("whole-clause headlines OK")
# --- slice A2: cross-task lived-leakage matrix ---
_xm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_xm, "offline", True)
for _fact in (
        "regular customers return to the tea shop every "
        "morning because the owner remembers how each person "
        "likes their tea and greets them by name",
        "the tea shop sells more cups on rainy days because "
        "travellers stop for warmth near the market road",
        "students learn python faster when they run small "
        "programs daily and read error messages carefully "
        "instead of copying long tutorials",
        "python practice with small programs helps students "
        "remember syntax because errors teach faster than "
        "reading notes",
        "farmers in the village sell vegetables at the mandi "
        "every morning because there is no cold storage near "
        "their homes and prices fall by noon",
        "a phone app can show mandi prices to village farmers "
        "so they sell crops to a buyer who pays a fair price",
        "viewers leave a video channel when lectures skip "
        "steps because beginners cannot follow explanations "
        "that jump ahead",
        "a video channel grows when each lecture solves one "
        "clear problem and viewers return for the next part",
        "careful irrigation helps crops survive dry weeks "
        "because roots receive water slowly instead of losing "
        "it to runoff",
        "farmers rotate crops each season because different "
        "plants return nutrients to the soil and break pest "
        "cycles"):
    _xm.observe(_fact, source="test")
_ANCHOR_A = {
    "tea": {"tea", "cups"},
    "python": {"python", "programs", "syntax"},
    "village": {"village", "mandi", "middleman"},
    "channel": {"channel", "lecture", "lectures", "viewers"},
    "farming": {"irrigation", "soil", "runoff", "nutrients"}}
for _name_a, _q_a in (
        ("tea", "how can a tea shop keep regular customers "
                "coming back every morning"),
        ("python", "how can students learn python programming "
                   "with daily practice"),
        ("village", "how can village farmers get a fair price "
                    "at the mandi"),
        ("channel", "how can a video channel grow lectures "
                    "for beginners"),
        ("farming", "how can farmers protect crops during dry "
                    "weeks with little water")):
    _rx = think_task_fast(_xm, "test", _q_a)
    assert _rx["status"] == "done" and _rx["new_idea"], \
        (_name_a, _rx["status"], _rx.get("low_confidence_reason"))
    _head_a = set(__import__("re").findall(
        r"[a-z]+", (_rx["new_idea"] + " " + " ".join(
            _rx["candidates"])).lower()))
    for _other_a, _anchors_a in _ANCHOR_A.items():
        if _other_a != _name_a:
            assert not (_anchors_a & _head_a), \
                (_name_a, _other_a, _anchors_a & _head_a,
                 _rx["new_idea"], _rx["candidates"])
    # foreign lived facts may light up only as activated
    # memories carrying their why_lit
    for _mem_a in _rx["inner_state"]["activated_memories"]:
        assert _mem_a.get("why_lit"), _mem_a
print("cross-task leakage matrix OK")
# --- slice A3: ask explains multi-hop, unknown stays honest ---
from task_engine import ask_question as _ask_a
for _q_a in (
        "why do tea shop customers return every morning",
        "how can students learn python with daily practice",
        "how do village farmers sell crops at the mandi",
        "why do viewers leave a video channel early",
        "how does irrigation help crops in dry weeks",
        "what makes regular customers loyal to a tea shop",
        "why does crop rotation help the soil",
        "how does a phone app help village farmers"):
    _ans_a = _ask_a(_xm, _q_a)
    assert _ans_a["status"] == "done", (_q_a, _ans_a)
    assert _ans_a["question_word"] in \
        _ans_a["mind_says"].lower(), _ans_a["mind_says"]
    assert _ans_a["relationship"], _ans_a
    assert _ans_a["relationship"] in _ans_a["mind_says"] \
        or _ans_a["mechanism"], _ans_a
    assert _ans_a["hops"] and len(_ans_a["chain"]) >= 3, _ans_a
    assert _ans_a["chain"][0] in _ans_a["content_words"], _ans_a
    assert _ans_a["evidence_ranked"] and all(
        _row_a["question_overlap"]
        for _row_a in _ans_a["evidence_ranked"]), _ans_a
    assert "..." not in _ans_a["mind_says"], _ans_a["mind_says"]
_unk_a = _ask_a(_xm, "how do submarines navigate deep oceans")
assert _unk_a["status"] == "low_confidence", _unk_a
assert "how" in _unk_a["mind_says"].lower() \
    and "unknown" in _unk_a["mind_says"].lower(), _unk_a
assert _unk_a["evidence_ranked"] == [] \
    and _unk_a["analogies"] == [], _unk_a
assert not ({"tea", "python", "mandi", "channel"} & set(
    __import__("re").findall(
        r"[a-z]+", _unk_a["mind_says"].lower()))), _unk_a
# mind.ask_question is the same scoped implementation
assert _xm.ask_question(
    "why do tea shop customers return every morning"
)["mind_says"] == _ask_a(
    _xm, "why do tea shop customers return every morning"
)["mind_says"]
print("ask multi-hop + honest unknown OK")

# --- slice D: actionable ideas, no trivial/template headlines ---
from task_engine import _arrow_actionability as _aa_d
# trivial definitional arrows never headline, however grounded
for _a_d, _rel_d, _b_d, _dom_d in (
        ("channel", "used-for", "swim", ["channel", "video"]),
        ("toilet", "used-for", "waste", ["hostel", "waste"]),
        ("mineral", "used-for", "health", ["food", "health"]),
        ("wheat", "used-for", "flour", ["bread", "flour"]),
        ("people", "used-for", "talk", ["people", "talk"]),
        ("person", "desires", "fair", ["village", "fair"]),
        ("food", "used-for", "nourishment", ["hostel", "food"])):
    assert _aa_d(_a_d, _rel_d, _b_d, _dom_d, [_b_d],
                 {"action": "grow", "object": _dom_d[0]},
                 source="book-relation") <= 0, (_a_d, _rel_d, _b_d)
# uncorroborated book cause with one unanchored end is noise;
# a lived lever->outcome arrow is actionable
assert _aa_d("cooks", "cause", "hostel",
             ["hostel", "food", "waste"], ["hunger"],
             {"action": "reduce", "object": "waste"},
             source="book-relation") <= 0
assert _aa_d("owner", "cause", "customers",
             ["tea", "shop", "customer"], ["owner"],
             {"action": "keep", "object": "customer"},
             source="relation") > 0
_dm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_dm, "offline", True)
for _fact_d in (
        "regular customers return to the tea shop every morning because the owner remembers how each person likes their tea and greets them by name",
        "the tea shop sells more cups on rainy days because travellers stop for warmth near the market road",
        "students learn python faster when they run small programs daily and read error messages carefully instead of copying long tutorials",
        "python practice on a phone helps students remember syntax because short exercises fit into travel time",
        "farmers in the village sell vegetables at the mandi every morning because there is no cold storage near their homes and prices fall by noon",
        "a phone app can show mandi prices to village farmers so they sell crops to a buyer who pays a fair price instead of the first middleman",
        "viewers leave a video channel when lectures skip steps because beginners cannot follow explanations that jump ahead",
        "a video channel grows when each lecture solves one clear problem and viewers return for the next part",
        "careful irrigation helps crops survive dry weeks because roots receive water slowly instead of losing it to runoff",
        "farmers rotate crops each season because different plants return nutrients to the soil and break pest cycles",
        "a family electricity bill rises in summer because fans and coolers run all night and old bulbs waste power",
        "switching off idle appliances and using efficient lights cuts the monthly electricity bill for a home",
        "the village clinic ran out of essential medicines because the supply truck came late and nobody tracked stock levels",
        "a clinic nurse who counts medicine stock every week orders refills before shelves go empty",
        "students borrow library books when the school library displays new stories near the entrance and teachers recommend titles in class",
        "a school library stays quiet when borrowing rules are strict and students fear fines for late books",
        "hostel mess food waste grows when cooks prepare one large batch without knowing how many students will eat",
        "students in the hostel throw away food when the mess menu repeats the same dish every day",
        "children understand fractions when a teacher cuts fruit into equal parts and lets them share pieces",
        "fractions confuse children when lessons use only symbols and no daily examples from sharing food",
        "city bus passengers wait long at stops because buses bunch together after traffic delays on the main road",
        "a bus service that spaces departures evenly keeps waiting time low at crowded stops",
        "a small bakery loses money when bread baked in the morning stays unsold and goes stale by evening",
        "bakery customers buy fresh bread early when the smell reaches the street and prices drop near closing",
        "a housing society water tank leaks through cracked joints and wastes water every night",
        "plumbers find tank leaks faster when the society checks water levels after midnight usage stops",
        "students forget earlier chapters before exams because revision happens only in the final week",
        "short revision sessions spread over weeks help students remember chapters for exams",
        "a tailor misses wedding order deadlines in busy season because measurements and stitching queue up together",
        "tailors finish wedding clothes on time when they stitch in batches and confirm trial dates early",
        "people swim in the channel during summer because the water stays cool",
        "wheat flour makes soft bread when dough rests before baking"):
    _dm.observe(_fact_d, source="test")
_TASKS_D = (
    ("tea", "how can a small tea shop keep regular customers coming back every morning", {"tea", "shop", "customers", "regular"}),
    ("python", "how can students learn python programming on a phone with daily practice", {"students", "python", "phone", "practice"}),
    ("village", "how can village farmers get a fair price at the mandi", {"village", "farmers", "mandi", "price"}),
    ("channel", "how can a video channel grow lectures for beginners", {"video", "channel", "lectures", "beginners"}),
    ("farming", "how can farmers protect crops during dry weeks with little water", {"farmers", "crops", "dry", "water"}),
    ("electricity", "how can a family reduce the monthly electricity bill at home", {"family", "electricity", "bill", "monthly"}),
    ("medicines", "how can a village clinic keep essential medicines in stock", {"clinic", "medicines", "stock", "essential"}),
    ("library", "how can a school library get students to borrow books every week", {"school", "library", "students", "borrow", "books"}),
    ("hostel", "how can a hostel reduce food waste in the mess", {"hostel", "food", "waste", "mess"}),
    ("fractions", "how can a teacher help children understand fractions with daily examples", {"teacher", "children", "fractions", "examples"}),
    ("bus", "how can a city bus service reduce waiting time at stops", {"city", "bus", "waiting", "stops"}),
    ("bakery", "how can a small bakery sell bread before it goes stale", {"bakery", "bread", "sell", "stale"}),
    ("tank", "how can a housing society stop water tank leaks wasting water", {"housing", "society", "water", "tank", "leaks"}),
    ("revision", "how can students revise for exams without forgetting earlier chapters", {"students", "revise", "exams", "chapters"}),
    ("tailor", "how can a tailor finish wedding orders on time during busy season", {"tailor", "wedding", "orders", "busy", "season"}))
_ANCHOR_D = {"tea": {"tea", "cups"}, "python": {"python", "syntax"},
             "village": {"mandi", "middleman"},
             "channel": {"channel", "lectures", "viewers"},
             "farming": {"irrigation", "soil", "runoff"},
             "electricity": {"electricity", "bulbs"},
             "medicines": {"clinic", "medicines"},
             "library": {"library", "borrow"},
             "hostel": {"hostel", "mess"},
             "fractions": {"fractions"}, "bus": {"bus", "passengers"},
             "bakery": {"bakery", "bread"},
             "tank": {"tank", "leaks"},
             "revision": {"revision", "chapters"},
             "tailor": {"tailor", "stitching"}}
import re as _re_d
from collections import Counter as _Counter_d
_grams_d = _Counter_d(); _done_d = 0
for _name_d, _task_d, _dom_d in _TASKS_D:
    _r_d = think_task_fast(_dm, "test", _task_d)
    _idea_d = _r_d["new_idea"] or ""
    _toks_d = set(_re_d.findall(r"[a-z]+", _idea_d.lower()))
    if _r_d["status"] == "done" and len(_dom_d & _toks_d) >= 2:
        _done_d += 1
    # no raw arrows, no trivial definitional headline, no
    # repeated frame, no foreign headline
    for _txt_d in [_idea_d] + _r_d["candidates"]:
        assert "-->" not in _txt_d, (_name_d, _txt_d)
        assert not _re_d.match(r"\s*\w+ is for \w+",
                               _txt_d.lower()), (_name_d, _txt_d)
    for _frame_d in ("chained on", "low cost, reversible",
                     "opening sits where", "inside 'low cost"):
        assert _frame_d not in _idea_d.lower(), (_name_d, _idea_d)
    for _other_d, _anchors_d in _ANCHOR_D.items():
        if _other_d != _name_d:
            assert not (_anchors_d & _toks_d
                        - set(_task_d.split())), \
                (_name_d, _other_d, _idea_d)
    _seq_d = _re_d.findall(r"[a-z']+", _idea_d.lower())
    for _g_d in {" ".join(_seq_d[i:i + 4])
                 for i in range(len(_seq_d) - 3)}:
        _grams_d[_g_d] += 1
assert _done_d >= 13, _done_d
# idea skeleton (most repeated word 4-gram) share < 0.2
assert _grams_d.most_common(1)[0][1] / len(_TASKS_D) < 0.2, \
    _grams_d.most_common(3)
# tea/electricity style grounded tasks are done; truly
# unknown/nonsense stays low_confidence with no idea
for _q_d in ("how do submarines navigate deep oceans",
             "flibberty gibbet snorple wuzzle"):
    _u_d = think_task_fast(_dm, "test", _q_d)
    assert _u_d["status"] == "low_confidence" \
        and not _u_d["new_idea"], (_q_d, _u_d["status"])
print("slice D actionable ideas OK", _done_d, "/15 frame",
      _grams_d.most_common(1)[0])
# --- slice E: book-knowledge ask calibration on the corpus ---
# General-knowledge asks used to ALL return low_confidence
# (book-only relation = not lived = refuse) even though typed
# corpus chains join the concepts. A multi-hop typed chain
# between question concepts, or concept -> mechanism ->
# concept, is now a grounded book explanation: done, source
# labelled book, mechanism named, never dressed as lived.
# Focus is the central noun, not the verb frame (see/visit)
# or a generic hub (body/food). Truly no path stays honest.
from corpus import ingest as _ingest_e
_bm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_bm, "offline", True)
_ingest_e(_bm.store)
_GENERAL_E = (
    "why do planets move in ellipses around the sun",
    "why do bees visit flowers",
    "how does sleep help memory",
    "why do plants need sunlight",
    "how does exercise improve mood",
    "how do vaccines protect the body",
    "why does bread rise when baked",
    "why do magnets attract iron",
    "why is the sky blue",
    "how do birds fly",
    "why does ice melt in warm water",
    "how does rain form in clouds",
    "why do we see lightning before thunder",
    "how do fish breathe underwater",
    "why does exercise make muscles stronger",
    "how does a refrigerator keep food cold",
    "why do leaves change colour in autumn",
    "how does the moon cause tides",
    "why do antibiotics not work on viruses",
    "how do seeds grow into plants")
_done_e = 0
for _q_e in _GENERAL_E:
    _r_e = _bm.ask_question(_q_e)
    if _r_e["status"] != "done":
        # honest abstention: no evidence rows dressed up
        assert _r_e["status"] == "low_confidence", _r_e
        assert _r_e["evidence_ranked"] == [], _r_e
        continue
    _done_e += 1
    assert _r_e["question_word"] in _r_e["mind_says"].lower(), \
        _r_e["mind_says"]
    assert _r_e["relationship"] and \
        _r_e["relationship"] in _r_e["mind_says"], _r_e
    assert _r_e["mechanism"], _r_e
    assert _r_e["hops"] and len(_r_e["chain"]) >= 2, _r_e
    assert _r_e["evidence_ranked"] and all(
        _row_e["question_overlap"]
        for _row_e in _r_e["evidence_ranked"]), _r_e
    # book knowledge labelled book, never lived experience
    assert _r_e["source"] == "book", _r_e
    assert "book knowledge" in _r_e["mind_says"], _r_e
    assert "not lived experience" in _r_e["mind_says"], _r_e
    assert all(_row_e["source"] == "book"
               for _row_e in _r_e["evidence_ranked"]), _r_e
    assert (_r_e.get("gate") or {}).get("ok"), _r_e
assert _done_e >= 12, _done_e
# focus is the central noun concept, not verb frame / hub
for _q_e, _focus_e in (
        ("why do planets move in ellipses around the sun",
         "planets"),
        ("why do bees visit flowers", "bees"),
        ("how do vaccines protect the body", "vaccines"),
        ("why do we see lightning before thunder", "lightning"),
        ("how does a refrigerator keep food cold",
         "refrigerator")):
    assert _bm.ask_question(_q_e)["focus"] == _focus_e, _q_e
# unknown nonsense still honest low, no invented chain
for _q_e in ("why do zorblax quibbles frobnicate the wuzzle",
             "how does the flibberty gibbet snizzle"):
    _r_e = _bm.ask_question(_q_e)
    assert _r_e["status"] == "low_confidence", _r_e
    assert _r_e["evidence_ranked"] == [], _r_e
# Hinglish refusal exact, unchanged
_r_e = _bm.ask_question(
    "aaj mausam kaisa hai chai peene ka mann kar raha hai")
assert _r_e["status"] == "low_confidence", _r_e
assert _r_e["mind_says"] == (
    "unsupported language (hinglish): mind thinks in "
    "English only; calling agent must translate the task to "
    "English and retry, then translate the answer back"), _r_e
# lived memory still outranks book knowledge
_bm.observe("regular customers return to the tea shop every "
            "morning because the owner remembers how each "
            "person likes their tea", source="test")
_r_e = _bm.ask_question(
    "why do tea shop customers return every morning")
assert _r_e["status"] == "done" \
    and _r_e["source"] == "lived", _r_e
print("book-knowledge ask calibration OK", _done_e, "/20 done")

# --- slice G: hypothesis from associates, fresh corpus ---
# No seeded/lived facts at all: only book corpus + the tasks
# themselves (echoes). Strong grounded associates must compose
# a labelled hypothesis idea instead of low_confidence, while
# weak slates (channel/bus seed fill) and nonsense stay low.
from task_engine import _verbalise_arrow as _va_g
assert _va_g("villages", "cause", "income") == \
    "villages lead to an income"
assert _va_g("people", "desires", "fair") == "people want a fair"
assert _va_g("business", "cause", "jobs") == \
    "business leads to jobs"
assert _va_g("buying", "requires", "villages") == \
    "buying needs villages first"
_gm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_gm, "offline", True)
_ingest_e(_gm.store)  # corpus only; NO seeded facts
_TASKS_G = (
    ("tea", "how can a small tea shop keep regular customers "
     "coming back every morning",
     {"tea", "shop", "customers", "regular"}),
    ("python", "how can students learn python programming on "
     "a phone with daily practice",
     {"students", "python", "phone", "practice"}),
    ("village", "how can village farmers get a fair price "
     "at the mandi", {"village", "farmers", "mandi", "price"}),
    ("channel", "how can a video channel grow lectures for "
     "beginners", {"video", "channel", "lectures", "beginners"}),
    ("electricity", "how can a family reduce the monthly "
     "electricity bill at home",
     {"family", "electricity", "bill", "monthly"}),
    ("hostel", "how can a hostel reduce food waste in the mess",
     {"hostel", "food", "waste", "mess"}),
    ("medicines", "how can a village clinic keep essential "
     "medicines in stock",
     {"clinic", "medicines", "stock", "essential"}),
    ("library", "how can a school library get students to "
     "borrow books every week",
     {"school", "library", "students", "borrow", "books"}),
    ("fractions", "how can a teacher help children understand "
     "fractions with daily examples",
     {"teacher", "children", "fractions", "examples"}),
    ("farming", "how can farmers protect crops during dry "
     "weeks with little water",
     {"farmers", "crops", "dry", "water"}),
    ("bakery", "how can a small bakery sell bread before it "
     "goes stale", {"bakery", "bread", "sell", "stale"}),
    ("bus", "how can a city bus service reduce waiting time "
     "at stops", {"city", "bus", "waiting", "stops"}))
_grams_g = _Counter_d(); _done_g = 0; _hyp_g = 0
for _name_g, _task_g, _dom_g in _TASKS_G:
    _r_g = think_task_fast(_gm, "test", _task_g)
    _idea_g = _r_g["new_idea"] or ""
    _toks_g = set(_re_d.findall(r"[a-z]+", _idea_g.lower()))
    if _r_g["status"] == "done" \
            and len(_dom_g & _toks_g) >= 2:
        _done_g += 1
    for _txt_g in [_idea_g] + _r_g["candidates"]:
        assert "-->" not in _txt_g, (_name_g, _txt_g)
        assert not _re_d.match(r"\s*\w+ is for \w+",
                               _txt_g.lower()), (_name_g, _txt_g)
    # grammar tells from live slot-filled ideas
    for _bad_g in ("villages grows", "people wants",
                   "feed mandi", "bakeing", "customers grows"):
        assert _bad_g not in _idea_g.lower(), (_name_g, _idea_g)
    if _r_g["new_idea_provenance"]["sources"] == \
            ["hypothesis:associates"]:
        _hyp_g += 1
        # labelled hypothesis, medium confidence, done, and
        # never dressed as a lived fact
        assert _r_g["status"] == "done", (_name_g, _r_g)
        assert 0.4 <= _r_g["confidence"] <= 0.6, _r_g
        assert _r_g["candidate_ranking"][0]["kind"] == \
            "hypothesis:associates", _r_g["candidate_ranking"]
        assert any("not a lived fact" in _w_g for _w_g in
                   _r_g["inner_state"]["warnings"]), _name_g
    _seq_g = _re_d.findall(r"[a-z']+", _idea_g.lower())
    for _g_g in {" ".join(_seq_g[i:i + 4])
                 for i in range(len(_seq_g) - 3)}:
        _grams_g[_g_g] += 1
assert _done_g >= 9, _done_g
assert _hyp_g >= 9, _hyp_g
assert _grams_g.most_common(1)[0][1] / len(_TASKS_G) < 0.2, \
    _grams_g.most_common(3)
for _q_g in ("how do submarines navigate deep oceans",
             "flibberty gibbet snorple wuzzle",
             "how can zorblax quibbles frobnicate the wuzzle"):
    _u_g = think_task_fast(_gm, "test", _q_g)
    assert _u_g["status"] == "low_confidence" \
        and not _u_g["new_idea"], (_q_g, _u_g["status"])
print("slice G hypothesis-from-associates OK", _done_g,
      "/12 done,", _hyp_g, "hypotheses, frame",
      _grams_g.most_common(1)[0])

# --- slice J: hypothesis slot-role validation + frame diversity ---
# Live defects: "make the customers the named checker of
# lucknow" (beneficiary plural as checker, place name as
# checked object), "give farming smaller timed rounds of
# waste" on a hostel task (abstract activity recipient, waste
# as resource, nature move off-domain), "television as the
# signal" on a channel task (device as start cue), and the
# checker frame on 3/8 tasks. Every move slot must now fit
# the associate role/field and the task domain, or a different
# move is chosen, or the answer stays low_confidence.
from task_engine import (_hypothesis_idea as _hyp_j,
                         _HYP_CHECKABLE as _CHK_J,
                         _HYP_RESOURCE as _RES_J,
                         _HYP_SIGNAL as _SIG_J)
def _assoc_j(w, f, s, why):
    return {"word": w, "field": f, "strength": s, "why": why,
            "relation": "co-activation"}
def _words_j(t):
    return [w[:-1] if w.endswith("s") and len(w) > 4 else w
            for w in t.split() if len(w) > 2]
def _audit_j(task, root, assoc):
    text, prov = _hyp_j(_words_j(task), root, assoc,
                        {a["word"] for a in assoc}, set())
    low = text.lower()
    # audit patterns absent in every composed hypothesis
    for _bad_j in ("checker of lucknow",
                   "customers the named checker",
                   "rounds of waste", "give farming",
                   "television as the signal",
                   "classroom as the signal",
                   "church as the signal"):
        assert _bad_j not in low, (task, text)
    _m_j = _re_d.search(r"named checker of ([a-z]+)", low)
    assert not _m_j or _m_j.group(1) in _CHK_J, text
    _m_j = _re_d.search(r"rounds of ([a-z]+)", low)
    assert not _m_j or _m_j.group(1) in _RES_J, text
    _m_j = _re_d.search(r"using ([a-z]+) as the signal", low)
    assert not _m_j or _m_j.group(1) in _SIG_J, text
    return text, prov
# customers + street on a Lucknow tea task: stage, not checker
_t_j, _p_j = _audit_j(
    "how can a small tea shop in lucknow keep regular "
    "customers coming back",
    {"action": "keep", "constraints": ["small"]},
    [_assoc_j("customers", "business", .9,
              "activation path shop -> customers"),
     _assoc_j("street", "life", .5,
              "activation path shop -> street")])
assert _p_j.get("move") == "stage-at-place", _t_j
# farming + hunger on a hostel task: need rounds, never
# resource rounds of waste; farming alone: honest low
_t_j, _p_j = _audit_j(
    "how can a hostel reduce food waste in the mess",
    {"action": "reduce", "constraints": []},
    [_assoc_j("farming", "nature", .9,
              "activation path food -> farming"),
     _assoc_j("hunger", "life", .8,
              "activation path food -> hunger"),
     _assoc_j("taste", "life", .4,
              "activation path food -> taste")])
assert _p_j.get("move") == "need-rounds", _t_j
_t_j, _p_j = _audit_j(
    "how can a hostel reduce food waste in the mess",
    {"action": "reduce", "constraints": []},
    [_assoc_j("farming", "nature", .9,
              "activation path food -> farming"),
     _assoc_j("agriculture", "nature", .6,
              "activation path food -> agriculture")])
assert not _t_j, _t_j
# television on a channel task: series format, not signal;
# television on a tea task: never slotted, honest low
_t_j, _p_j = _audit_j(
    "how can a video channel grow lectures for beginners",
    {"action": "grow", "constraints": []},
    [_assoc_j("television", "tech", .9,
              "activation path video -> television"),
     _assoc_j("audio", "tech", .6,
              "activation path video -> audio")])
assert _p_j.get("move") == "media-series", _t_j
_t_j, _p_j = _audit_j(
    "how can a small tea shop keep regular customers "
    "coming back",
    {"action": "keep", "constraints": ["small"]},
    [_assoc_j("television", "tech", .9,
              "activation path shop -> television"),
     _assoc_j("audio", "tech", .6,
              "activation path shop -> audio")])
assert not _t_j, _t_j
# checker done right (nurse/stock/clinic) and blocked when
# the person field and act do not fit (doctor/bakery/grow)
_t_j, _p_j = _audit_j(
    "how can a village clinic keep essential medicines "
    "in stock",
    {"action": "keep", "constraints": []},
    [_assoc_j("nurse", "health", .8,
              "activation path clinic -> nurse"),
     _assoc_j("hospital", "health", .6,
              "activation path clinic -> hospital")])
assert _p_j.get("move") == "named-checker", _t_j
assert "checker of stock at the clinic" in _t_j, _t_j
_t_j, _p_j = _audit_j(
    "how can a small bakery sell bread before it goes stale",
    {"action": "sell", "constraints": ["small"]},
    [_assoc_j("doctor", "health", .8,
              "activation path bread -> doctor"),
     _assoc_j("hospital", "health", .6,
              "activation path bread -> hospital")])
assert not _t_j, _t_j
# resource rounds done right: crop recipient, task-named
# water, nature domain
_t_j, _p_j = _audit_j(
    "how can farmers protect crops during dry weeks with "
    "little water",
    {"action": "protect", "constraints": []},
    [_assoc_j("plants", "nature", .8,
              "activation path crops -> plants"),
     _assoc_j("farm", "nature", .6,
              "activation path crops -> farm")])
assert _p_j.get("move") == "resource-rounds", _t_j
assert "rounds of water" in _t_j, _t_j
# live-like fresh corpus: 12 tasks, corpus only, no lived
# facts; >=9 done with sensible slots, no move repeated >2,
# frame 4-gram max share <0.2, checker frame <=2
_jm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_jm, "offline", True)
_ingest_e(_jm.store)
_TASKS_J = (
    ("tea-lucknow", "how can a small tea shop in Lucknow keep "
     "regular customers coming back every morning",
     {"tea", "shop", "customers"}),
    ("python", "how can students learn python programming on "
     "a phone with daily practice",
     {"students", "python", "practice"}),
    ("village", "how can village farmers get a fair price "
     "at the mandi", {"farmers", "mandi", "price"}),
    ("channel", "how can a new youtube channel in Lucknow get "
     "students to watch coding lectures daily",
     {"channel", "students", "lectures"}),
    ("electricity", "how can a family reduce the monthly "
     "electricity bill at home",
     {"family", "electricity", "bill", "home"}),
    ("hostel", "how can a boys hostel in Lucknow cut mess "
     "food waste when students skip dinner",
     {"hostel", "mess", "food", "waste"}),
    ("medicines", "how can a village clinic keep essential "
     "medicines in stock", {"clinic", "medicines", "stock"}),
    ("library", "how can a school library get students to "
     "borrow books every week",
     {"library", "students", "books"}),
    ("fractions", "how can a teacher help children understand "
     "fractions with daily examples",
     {"teacher", "children", "fractions", "examples"}),
    ("farming", "how can farmers protect crops during dry "
     "weeks with little water", {"farmers", "crops", "water"}),
    ("bakery", "how can a small bakery sell bread before it "
     "goes stale", {"bakery", "bread", "stale"}),
    ("tailor", "how can a tailor finish wedding orders on "
     "time during busy season",
     {"tailor", "wedding", "orders"}))
_MOVE_SIG_J = (
    ("stage-at-place", "named bundle"),
    ("recall-prompt", "answer from memory"),
    ("pool-material", "pool the"),
    ("cohort-schedule", "fixed hour"),
    ("household-check", "checking job each"),
    ("need-rounds", "smaller rounds sized to expected"),
    ("reorder-point", "reorder point"),
    ("move-portable", "rotating set"),
    ("share-objects", "equal parts"),
    ("resource-rounds", "timed rounds of"),
    ("batch-timing", "batches timed"),
    ("calendar-queue", "visible calendar"),
    ("media-series", "series for"),
    ("recall-rounds", "recall rounds"),
    ("named-checker", "named checker"))
_grams_j = _Counter_d(); _moves_j = _Counter_d()
_done_j = 0
for _name_j, _task_j, _dom_j in _TASKS_J:
    _r_j = think_task_fast(_jm, "test", _task_j)
    _idea_j = _r_j["new_idea"] or ""
    _low_j = _idea_j.lower()
    _toks_j = set(_re_d.findall(r"[a-z]+", _low_j))
    if _r_j["status"] == "done" \
            and len(_dom_j & _toks_j) >= 2:
        _done_j += 1
    else:
        print("slice J not done/sensible:", _name_j,
              _r_j["status"], _idea_j)
    for _bad_j in ("checker of lucknow",
                   "customers the named checker",
                   "rounds of waste", "give farming",
                   "television as the signal",
                   "classroom as the signal",
                   "church as the signal", "count season",
                   "meet youtube", "-->"):
        assert _bad_j not in _low_j, (_name_j, _idea_j)
    _m_j = _re_d.search(r"named checker of ([a-z]+)", _low_j)
    assert not _m_j or _m_j.group(1) in _CHK_J, _idea_j
    _m_j = _re_d.search(r"rounds of ([a-z]+)", _low_j)
    assert not _m_j or _m_j.group(1) in _RES_J, _idea_j
    _m_j = _re_d.search(r"using ([a-z]+) as the signal",
                        _low_j)
    assert not _m_j or _m_j.group(1) in _SIG_J, _idea_j
    _move_j = next((n for n, sig in _MOVE_SIG_J
                    if sig in _low_j), "other:" + _low_j[:24])
    if _r_j["status"] == "done":
        _moves_j[_move_j] += 1
    _seq_j = _re_d.findall(r"[a-z']+", _low_j)
    for _g_j in {" ".join(_seq_j[i:i + 4])
                 for i in range(len(_seq_j) - 3)}:
        _grams_j[_g_j] += 1
assert _done_j >= 9, _done_j
assert _moves_j.most_common(1)[0][1] <= 2, _moves_j
assert _moves_j.get("named-checker", 0) <= 2, _moves_j
assert _grams_j.most_common(1)[0][1] / len(_TASKS_J) < 0.2, \
    _grams_j.most_common(3)
for _q_j in ("how can zorblax quibbles frobnicate the wuzzle",
             "flibberty gibbet snorple wuzzle"):
    _u_j = think_task_fast(_jm, "test", _q_j)
    assert _u_j["status"] == "low_confidence" \
        and not _u_j["new_idea"], (_q_j, _u_j["status"])
print("slice J slot validation OK", _done_j, "/12 done, moves",
      dict(_moves_j), "frame", _grams_j.most_common(1)[0])

# --- slice H: mechanism chain quality gate + ask latency ---
# Live defects: done answers whose mechanism was nonsense
# (vaccines -> body has leg, sleep aims at rest for memory,
# food is for energy / sunlight is a energy grammar) and
# 5-13s asks. A done mechanism must plausibly join both
# question concepts (relation type + semantic overlap with
# the target, or composition of the focus); otherwise the
# answer is honest low_confidence. Zero nonsense mechanism
# in the sample list below, on the same 20 general asks.
from task_engine import _verbalise_arrow as _verb_h
assert _verb_h("sunlight", "isa", "energy") == \
    "sunlight is a kind of energy"
assert _verb_h("embryo", "isa", "plant") == \
    "embryo is a plant"
assert _verb_h("body", "has", "leg") == "body has a leg"
assert _verb_h("bread", "has", "yeast") == "bread has yeast"
assert _verb_h("food", "used-for", "energy") == \
    "food is used for energy"
assert _verb_h("muscle", "used-for", "walk") == \
    "muscle is used for walking"
assert _verb_h("cake", "used-for", "cooking") == \
    "cake is used for cooking"
assert _verb_h("bee", "desires", "flower") == \
    "bee wants a flower"
assert _verb_h("trees", "has", "leaves") == \
    "trees have leaves"
assert _verb_h("exercise", "requires", "run") == \
    "exercise needs run first"
_NONSENSE_H = (
    "has leg", "has a leg", "aims at rest", "is a energy",
    "is for energy", "found in the universe",
    "sky is blue", "food is found in a refrigerator",
    "trees have leaves", "sun is used for heat",
    "earth has an atmosphere", "leads to an injury",
    "walk aims at exercise", "sky is used for rain",
    "needs exercise first", "used for shading",
    "cookinging", "a thunder")
_EXPECT_H = {
    "why do planets move in ellipses around the sun":
        "gravity",
    "why do bees visit flowers": "flower",
    "how does sleep help memory": "dream",
    "why do plants need sunlight": "photosynthesis",
    "how does exercise improve mood": "fitness",
    "why does bread rise when baked": "yeast",
    "how do birds fly": "flying",
    "why does ice melt in warm water": "melting",
    "how does rain form in clouds": "cloud",
    "why do we see lightning before thunder": "thunder",
    "how do fish breathe underwater": "gills",
    "how does the moon cause tides": "gravity",
    "how do seeds grow into plants": "embryo"}
import statistics as _stats_h
import time as _time_h
_times_h, _done_h = [], 0
for _q_h in _GENERAL_E:
    _t_h = _time_h.perf_counter()
    _r_h = _bm.ask_question(_q_h)
    _times_h.append(_time_h.perf_counter() - _t_h)
    _mech_h = (_r_h.get("mechanism") or "").lower()
    _says_h = (_r_h.get("mind_says") or "").lower()
    for _bad_h in _NONSENSE_H:
        assert _bad_h not in _mech_h, (_q_h, _mech_h)
        if _r_h["status"] == "done":
            assert _bad_h not in _says_h, (_q_h, _says_h)
    if _q_h in _EXPECT_H:
        assert _r_h["status"] == "done", (_q_h, _r_h)
        assert _EXPECT_H[_q_h] in _mech_h, (_q_h, _mech_h)
    if _r_h["status"] == "done":
        _done_h += 1
        assert _mech_h, (_q_h, _r_h)
    else:
        # honest low: no mechanism dressed up as an answer
        assert _r_h["status"] == "low_confidence", _r_h
        assert not _mech_h, (_q_h, _mech_h)
        assert _r_h["evidence_ranked"] == [], _r_h
assert _done_h >= 12, _done_h
_times_h.sort()
_median_h = _stats_h.median(_times_h)
_p95_h = _times_h[int(0.95 * len(_times_h)) - 1]
assert _median_h < 0.5, _median_h
assert _p95_h < 1.5, _p95_h
# synthetic detour: vaccine related body, body has-part leg
# must never headline as the vaccine mechanism
_bm.store.add_relations([
    ("vaccine", "related", "body", "lived:test"),
    ("body", "has-part", "leg", "lived:test")])
_r_h = _bm.ask_question("how do vaccines protect the body")
assert "leg" not in (_r_h.get("mechanism") or ""), _r_h
assert _r_h["status"] == "low_confidence", _r_h
# goal-rest is not the sleep-memory mechanism
_r_h = _bm.ask_question("how does sleep help memory")
assert "rest" not in (_r_h.get("mechanism") or ""), _r_h
print("mechanism gate + ask latency OK", _done_h, "/20 done",
      "median", round(_median_h, 3), "p95", round(_p95_h, 3))

# --- slice L-ask: mechanism beside the target's company ---
# A specific mechanism step whose end shares specific company
# with the other concept asked about (leaf used for
# photosynthesis beside sunlight, earth has gravity beside
# tides) is a grounded book answer capped below reaching
# the target; averaging the vague connector step into
# specificity abstained it. Becoming arrival (embryo isa
# plant) likewise specifies. Vague related-only chains and
# V-detours (shared function) stay honest low.
from deep_mind import ask_confidence as _askc_l
for _q_l, _mech_l in (
        ("why do plants need sunlight", "photosynthesis"),
        ("how does the moon cause tides", "gravity"),
        ("why do planets move in ellipses around the sun",
         "gravity")):
    _r_l = _bm.ask_question(_q_l)
    assert _r_l["status"] == "done", (_q_l, _r_l)
    assert _mech_l in _r_l["mechanism"], (_q_l, _r_l)
    assert _r_l["source"] == "book", _r_l
    assert 0.45 <= _r_l["confidence"] <= 0.68, _r_l
    assert _r_l["evidence_ranked"] and all(
        _row_l["source"] == "book"
        for _row_l in _r_l["evidence_ranked"]), _r_l
_r_l = _bm.ask_question("how do seeds grow into plants")
assert _r_l["status"] == "done" \
    and "embryo" in _r_l["mechanism"], _r_l
assert _r_l["source"] == "book" \
    and _r_l["confidence"] <= 0.74, _r_l
# assessor shape: connector + specific step needs the
# target-company evidence; vague-only never earns it
_rows_l = [{"a": "leaf", "rel": "related", "b": "plant",
            "weight": 0.9, "evidence": "conceptnet:related"},
           {"a": "leaf", "rel": "used-for",
            "b": "photosynthesis", "weight": 0.86,
            "evidence": "conceptnet:used-for"}]
assert _askc_l(_rows_l, ["plant", "leaf", "photosynthesis"],
               subject=["plant"], target=["sunlight"],
               mechanism=True,
               mechanism_company=0)["abstain"]
_g_l = _askc_l(_rows_l, ["plant", "leaf", "photosynthesis"],
               subject=["plant"], target=["sunlight"],
               mechanism=True, mechanism_company=2)
assert not _g_l["abstain"] \
    and _g_l["confidence"] <= 0.68, _g_l
_vague_l = [{"a": "moon", "rel": "related", "b": "sky",
             "weight": 0.9, "evidence": "conceptnet:related"},
            {"a": "sky", "rel": "similar", "b": "blue",
             "weight": 0.9, "evidence": "conceptnet:similar"}]
assert _askc_l(_vague_l, ["moon", "sky", "blue"],
               subject=["moon"], target=["tide"],
               mechanism=True,
               mechanism_company=3)["abstain"]
# V-detour through a shared function is not a mechanism
_r_l = _bm.ask_question(
    "how do submarines navigate deep oceans")
assert _r_l["status"] == "low_confidence", _r_l
assert _r_l["evidence_ranked"] == [] \
    and not _r_l["mechanism"], _r_l
print("mechanism-company + becoming + V-detour OK")


# --- slice K: ingestion gate + has-part relevance + focus ---
# Live defects: nonsense probe words (fnord/blorp/qqq/zxqw)
# learned as lived nodes from asks/tasks and headlined own
# thoughts; vaccines mechanism detoured to body has torso;
# planets ask focused orbit and went low_confidence.
_KM = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_KM, "offline", True)
_NON_K = {"fnord", "blorp", "qqq", "zxqw"}
_eps_k = _KM.store.episode_count()
for _probe_k in ("what is fnord blorp qqq zxqw",
                 "fnord blorp qqq zxqw",
                 "how can fnord blorp qqq zxqw help students "
                 "learn python"):
    assert _KM.ask_question(_probe_k)["status"] == \
        "low_confidence", _probe_k
    _r_k = think_task_fast(_KM, "test", _probe_k)
    assert _r_k["status"] == "low_confidence" \
        and not _r_k["new_idea"] and not _r_k["candidates"], \
        (_probe_k, _r_k["status"], _r_k["new_idea"])
    for _src_k in ("agent-task", "agent-ask", "agent"):
        _o_k = _KM.observe(_probe_k, source=_src_k)
        assert _o_k["status"] == "low_confidence" \
            and not _o_k["learned_words"] \
            and not _o_k["words"], (_src_k, _o_k)
assert _KM.store.episode_count() == _eps_k
for _w_k in _NON_K:
    assert _KM.store.node(_w_k) is None, _w_k
assert not any(_NON_K & set(e["words"])
               or _NON_K & set(e["text"].lower().split())
               for e in _KM.store.recent_episodes(20))
# a single unknown word in a coherent task is blocked from
# learning/headlining, the known task still answers
_r_k = think_task_fast(
    _KM, "test",
    "how can fnord help students learn python with daily "
    "practice")
assert _KM.store.node("fnord") is None
assert "fnord" not in (_r_k["new_idea"] or "")
assert all("fnord" not in c for c in _r_k["candidates"])
# declarative taught fact with known context DOES teach the
# new word, and later questions may use it
_o_k = _KM.observe(
    "zorblax is a small robot that helps students learn "
    "python", source="agent")
assert "zorblax" in _o_k["learned_words"], _o_k
assert _KM.store.node("zorblax") is not None
_o_k = _KM.observe("how can zorblax help students learn "
                   "python", source="agent-task")
assert "zorblax" not in _o_k["blocked_words"], _o_k
# 100 ticks after the probes: zero nonsense in any chain
for _i_k in range(100):
    _t_k = _KM.tick()["thought"] or {}
    assert not (_NON_K & set(_t_k.get("chain") or [])), _t_k
    assert not (_NON_K & set(_t_k.get("connection") or [])), \
        _t_k
    assert not (_NON_K & set(
        _re_d.findall(r"[a-z]+",
                      (_t_k.get("text") or "").lower()))), _t_k
print("slice K ingestion gate + 100 clean ticks OK")
# ask sample on the corpus mind: torso/leg detour rejected,
# yeast/gills composition kept, planets outranks orbit even
# with inflated lived support for the predicate
_bm.store.add_relations([
    ("vaccine", "related", "torso", "lived:test"),
    ("body", "has-part", "torso", "lived:test"),
    ("vaccine", "related", "leg", "lived:test")])
_r_k = _bm.ask_question("how do vaccines protect the body")
assert _r_k["focus"] == "vaccines", _r_k
assert _r_k["status"] == "low_confidence" or (
    "torso" not in (_r_k.get("mechanism") or "")
    and "leg" not in (_r_k.get("mechanism") or "")), _r_k
for _q_k, _mech_k in (
        ("why does bread rise when baked", "yeast"),
        ("how do fish breathe underwater", "gills")):
    _r_k = _bm.ask_question(_q_k)
    assert _r_k["status"] == "done" \
        and _mech_k in (_r_k.get("mechanism") or ""), _r_k
for _i_k in range(3):
    _bm.store.save_episode(
        "agent-ask", "why do planets orbit the sun",
        ["planets", "orbit", "sun"])
_r_k = _bm.ask_question("why do planets orbit the sun")
assert _r_k["focus"] == "planets", _r_k
assert _r_k["status"] == "done" \
    and "gravity" in (_r_k.get("mechanism") or ""), _r_k
print("slice K ask focus/has-part OK", _r_k["mechanism"])

# --- slice L: task latency + hypothesis calibration ---
# Live defects: task median 6.61s (was 1.78s) after the
# ingestion gate, and python/channel/electricity/medicines
# low_confidence live though the fresh harness answered.
# Cause: is_lexicon_word rebuilt a ~29k-word lexicon union
# per call and seen_episode re-normalised 300 episodes
# through it per task; and the hypothesis gate demanded two
# strong associates when live slates lit one strong coherent
# associate plus seed fill. Lexicon structures now build
# once (invalidate on corpus ingest), and one strong
# coherent associate + slot-valid generic fallback moves
# (cohort/recall/host/calendar) answer, while off-field
# slates and nonsense stay low.
import meaning as _meaning_l
assert _meaning_l.is_lexicon_word("python")
assert not _meaning_l.is_lexicon_word("zorblax")
_lex_l = _meaning_l._lexicon_words()
assert _lex_l is _meaning_l._lexicon_words()  # built once
assert _meaning_l._LEXICON_CACHE.get("python") is True
_meaning_l.invalidate_lexicon_cache()
assert _meaning_l._LEXICON_CACHE == {}
assert _meaning_l.is_lexicon_word("python")  # rebuilds clean
# single strong coherent associate answers; single strong
# off-field associate does not
_t_l, _p_l = _audit_j(
    "how can a video channel grow lectures for beginners",
    {"action": "grow", "constraints": []},
    [_assoc_j("audio", "tech", .31,
              "activation path video -> audio")])
assert _t_l and _p_l.get("move") in (
    "record-replay", "cohort-schedule"), _t_l
_t_l, _p_l = _audit_j(
    "how can farmers protect crops during dry weeks with "
    "little water",
    {"action": "protect", "constraints": []},
    [_assoc_j("farm", "nature", .5,
              "activation path crops -> farm")])
assert _p_l.get("move") == "calendar-queue", _t_l
assert "visible calendar" in _t_l and "water" in _t_l, _t_l
_t_l, _p_l = _audit_j(
    "how can a small bakery sell bread before it goes stale",
    {"action": "sell", "constraints": ["small"]},
    [_assoc_j("doctor", "health", .8,
              "activation path bread -> doctor")])
assert not _t_l, _t_l
# fresh corpus, then rich episodes: 12 tasks, >=10 done,
# median <0.3s and p95 <0.8s in both states, nonsense low
import statistics as _stats_l
import time as _time_l
_lm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_lm, "offline", True)
_ingest_e(_lm.store)
_TASKS_L = [t for _n, t, _d in _TASKS_G]
def _run_l(label):
    _times_l = []; _done_l = 0
    for _task_l in _TASKS_L:
        _t0_l = _time_l.time()
        _r_l = think_task_fast(_lm, "test", _task_l)
        _times_l.append(_time_l.time() - _t0_l)
        _done_l += _r_l["status"] == "done"
    _sorted_l = sorted(_times_l)
    _med_l = _stats_l.median(_times_l)
    _p95_l = _sorted_l[int(0.95 * len(_sorted_l)) - 1]
    print("slice L", label, _done_l, "/12 done median",
          round(_med_l, 3), "p95", round(_p95_l, 3))
    assert _done_l >= 10, (label, _done_l)
    assert _med_l < 0.3 and _p95_l < 0.8, (label, _times_l)
_run_l("fresh")
for _fact_l in (
        "regular customers return to the tea shop every morning because the owner remembers how each person likes their tea",
        "students learn python faster when they run small programs daily and read error messages carefully",
        "viewers leave a video channel when lectures skip steps because beginners cannot follow explanations that jump ahead",
        "a family electricity bill rises in summer because fans and coolers run all night and old bulbs waste power",
        "the village clinic ran out of essential medicines because the supply truck came late and nobody tracked stock levels",
        "hostel mess food waste grows when cooks prepare one large batch without knowing how many students will eat",
        "children understand fractions when a teacher cuts fruit into equal parts and lets them share pieces",
        "city bus passengers wait long at stops because buses bunch together after traffic delays on the main road",
        "a small bakery loses money when bread baked in the morning stays unsold and goes stale by evening",
        "farmers rotate crops each season because different plants return nutrients to the soil",
        "students borrow library books when the school library displays new stories near the entrance",
        "farmers in the village sell vegetables at the mandi every morning and prices fall by noon"):
    _lm.observe(_fact_l, source="test")
_run_l("rich")
for _q_l in ("how can zorblax quibbles frobnicate the wuzzle",
             "flibberty gibbet snorple wuzzle"):
    _u_l = think_task_fast(_lm, "test", _q_l)
    assert _u_l["status"] == "low_confidence" \
        and not _u_l["new_idea"], (_q_l, _u_l["status"])
print("slice L latency + calibration OK")

# ---- dashboard contract tests (folded from test_dashboard.py, <=25 .py)
def _dashboard_tests():
    import re, shutil, subprocess, tempfile
    from dashboard import dashboard_html
    HTML = dashboard_html("JagMind", "tag")
    JS = re.findall(r"<script>(.*?)</script>", HTML, re.S)[-1]


    def fn(name):
        m = re.search(r"\n(?:async )?function %s\(.*?\n\}\n" % name, JS, re.S)
        assert m, name
        return m.group(0)


    # ---- kept promises: real spheres, infinite zoom, wave, task bar
    for marker in ("InstancedMesh", "SphereGeometry", "/graph/full",
                   "startWave", "giveTask", 'id="taskbar"',
                   "backdrop-filter", "clampDist(6000"[:9]):
        assert marker in HTML, marker
    assert "Math.min(6000,Math.max(3,d))" in JS  # zoom range kept
    assert "THREE.Points" not in HTML

    # ---- single source of counts: cards read /status only;
    # graphCounts is labelled drawn spheres/links, not totals
    assert "graphCounts={nodes:totalNodes,edges:totalEdges}" in JS
    assert "syncCountCards" not in JS
    assert 'data-stat="${id}"' in JS
    assert "['nodes','Words known',sc.nodes]" in JS
    assert "['edges','Memory links',sc.edges]" in JS
    assert "spheres drawn" in JS
    # legend never hides entries; task poll is keyless + bounded
    assert "legendbar span:nth-child" not in HTML
    assert "d.poll&&OWNER_KEY" not in JS
    assert "tries<40" in JS
    # status-vs-graph comparison rebuilt the scene every minute
    assert "Math.abs(n-totalNodes)" not in JS
    assert "lastStatusNodes" in JS

    # ---- keyless inspector: local first, /word only behind the key
    inspect_body = fn("inspect")
    assert inspect_body.index("inspectLocal(name)") < \
        inspect_body.index("if(!OWNER_KEY)")
    assert inspect_body.index("if(!OWNER_KEY)") < \
        inspect_body.index("ofetch('/word/'")
    assert "fetch(" not in fn("inspectLocal")
    assert "idxByName=new Map(names.map((n,i)=>" \
           "[String(n).toLowerCase(),i]))" in JS

    # ---- pause offscreen / hidden, degrade steps
    for marker in ("IntersectionObserver", "visibilitychange",
                   "if(!document.hidden)refresh()",
                   "if(!document.hidden)pollActivation()",
                   "box.dataset.quality", "box.dataset.fps",
                   "applyQuality()", "goodWindows>=3"):
        assert marker in JS, marker

    # ---- layout: viewport fit, compact locked, balance, mobile
    for marker in ("fitScene()", "100dvh", "locked-note",
                   "panel.compact", 'id="episodes-panel"',
                   "scroll-padding-top", "overflow-x:auto"):
        assert marker in HTML, marker
    assert HTML.count('id="recent"') == 1
    # Recent thoughts sits in the left column (before the right column
    # opens with Thinking right now)
    assert HTML.index('id="recent"') < HTML.index("Thinking right now")

    node = shutil.which("node")
    if node:
        with tempfile.NamedTemporaryFile(
                "w", suffix=".js", delete=False) as f:
            f.write(JS)
            path = f.name
        subprocess.run([node, "--check", path], check=True)

        harness = r"""
    const assert=require('assert');
    // --- fitScene stubs ---
    let box={clientHeight:650,dataset:{},
      getBoundingClientRect:()=>({top:box._top})};
    box.style={};  // style.height drives clientHeight, as in a browser
    Object.defineProperty(box.style,'height',{
      get(){return box._h;},set(v){box._h=v;box.clientHeight=parseInt(v);}});
    let window={scrollY:0,innerHeight:800};
    let resize=()=>{};
    """ + fn("fitScene") + r"""
    box._top=237;window.innerHeight=800;fitScene();
    assert.strictEqual(box.style.height,'549px');   // task bar on screen
    box._top=237;window.innerHeight=1400;fitScene();
    assert.strictEqual(box.style.height,'650px');   // tall screen cap
    box._top=430;window.innerHeight=500;fitScene();
    assert.strictEqual(box.style.height,'320px');   // short screen floor
    box._top=215;window.innerHeight=667;fitScene();
    assert.strictEqual(box.style.height,'438px');   // phone portrait
    window.scrollY=900;box._top=215-900;fitScene(); // scrolled: same size
    assert.strictEqual(box.style.height,'438px');

    // --- applyQuality stubs ---
    let degradeStep=0,basePixelCap=1.5,pixelCap=1.5,sizedW=9,labelCap=26;
    let renderer={pr:0,setPixelRatio(v){this.pr=v;}};
    let refreshLabels=()=>{};
    class SphereGeometry{constructor(r,w,h){this.parameters=
      {radius:r,widthSegments:w,heightSegments:h};}
      dispose(){this.disposed=true;}}
    let THREE={SphereGeometry};
    let spheres={geometry:new SphereGeometry(1,9,7)};
    """ + fn("applyQuality") + r"""
    degradeStep=1;applyQuality();
    assert.strictEqual(pixelCap,1.25);assert.strictEqual(box.dataset.quality,'1');
    degradeStep=2;applyQuality();assert.strictEqual(pixelCap,1);
    degradeStep=3;applyQuality();
    assert.strictEqual(labelCap,12);
    assert.strictEqual(spheres.geometry.parameters.widthSegments,7);
    degradeStep=0;applyQuality();                    // recovery restores
    assert.strictEqual(pixelCap,1.5);assert.strictEqual(labelCap,26);
    assert.strictEqual(spheres.geometry.parameters.widthSegments,9);

    // --- inspectLocal stubs: populates with no fetch at all ---
    const esc=s=>String(s??'');
    const num=(v,d=2)=>Number(v).toFixed(d);
    let el={innerHTML:''};
    let document={getElementById:()=>el};
    let N=3,names=['alpha','beta','gamma'],fields=['mind','life'],
        fieldIdx=[0,1,0],degree=[2,1,1],lived=[3,0,1],visits=[9,2,4],
        adj=[[1,15,2,5],[0,15],[0,5]],
        idxByName=new Map(names.map((n,i)=>[n.toLowerCase(),i]));
    """ + fn("inspectLocal") + r"""
    assert.strictEqual(inspectLocal('ALPHA'),0);
    assert.ok(el.innerHTML.includes('alpha'));
    assert.ok(el.innerHTML.includes('beta'));
    assert.ok(el.innerHTML.includes('2</b> connections'));
    assert.strictEqual(inspectLocal('nope'),-1);
    assert.ok(el.innerHTML.includes('Not in the sphere graph'));
    N=0;assert.strictEqual(inspectLocal('alpha'),-1);
    assert.ok(el.innerHTML.includes('still loading'));
    console.log('node harness OK');
    """
        with tempfile.NamedTemporaryFile(
                "w", suffix=".js", delete=False) as f:
            f.write(harness)
            hpath = f.name
        out = subprocess.run([node, hpath],
                             capture_output=True, text=True)
        assert out.returncode == 0, out.stdout + out.stderr
        assert "node harness OK" in out.stdout, out.stdout
        print("dashboard JS + harness OK")
    else:
        print("dashboard markers OK (node absent, JS checks skipped)")
    print("dashboard tests OK")
_dashboard_tests()
print("dashboard contract OK")

# --- subject anchor: lived memory about the object must not
# steal the focus from the grammatical subject. Live defect:
# "how do vaccines protect people from disease" focused
# people (lived episodes) and answered done with the chain
# people->sex->herpes->disease. Subject anchors focus,
# episode hits are capped, honest low names the subject.
for _s_n in (
        "people talk about disease and health in the town",
        "people fear disease when illness spreads among people",
        "sick people rest at home until the disease passes",
        "people visit the hospital when disease makes them weak",
        "healthy people eat well and disease stays away"):
    _bm.observe(_s_n, source="test-subject-anchor")
_r_n = _bm.ask_question(
    "How do vaccines protect people from disease?")
assert _r_n["focus"] == "vaccines", _r_n
assert "herpes" not in (_r_n.get("chain") or []), _r_n
assert _r_n["status"] == "low_confidence" or (
    "vaccine" in (_r_n.get("mechanism") or "")), _r_n
# subject anchor does not break known-good asks
_r_n = _bm.ask_question("why do planets orbit the sun")
assert _r_n["focus"] == "planets" \
    and _r_n["status"] == "done", _r_n
print("subject-anchor ask OK", _r_n["chain"])

# --- multi-perspective simulation + counter-evidence/bias guards ---
# Seats must argue from material this task lit: beneficiary and
# operator/payer named by the task/memory, sceptic from the
# failure marker, known person only when their episodes lit.
# An unaddressed sceptic objection surfaces in warnings.
_pm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_pm, "offline", True)
_seeded_p = [
    "customers return to tea shop when welcome and trust grow",
    "tea shop lost customers when prices rose and waiting grew",
    "shopkeeper pays rent and fears empty shop with low budget"]
for _s_p in _seeded_p:
    _pm.observe(_s_p, source="test-perspectives")
_pm.observe("Asha pays for tea and wants warm welcome near home",
            source="test-perspectives", person="Asha")
_pm.store.add_marker(
    "discount tea failed customers did not return",
    ["tea", "shop", "customer", "discount"], "care", -0.8)
_r_p = think_task_fast(
    _pm, "test",
    "how can a small tea shop get more customers with low budget")
_in_p = _r_p["inner_state"]
_persp_p = _in_p["perspectives"]
_roles_p = [p["role"] for p in _persp_p]
assert _roles_p == ["beneficiary: customers",
                    "operator/payer: shopkeeper", "sceptic",
                    "known person: Asha"], _roles_p
_pool_p = set()
for _t_p in _seeded_p + [
        "Asha pays for tea and wants warm welcome near home",
        "discount tea failed customers did not return",
        "how can a small tea shop get more customers with "
        "low budget"]:
    _pool_p |= set(_t_p.lower().split())
_pool_p |= {a["word"] for a in _in_p["associations"]}
_pool_p |= {w + "s" for w in list(_pool_p)}
for _p_p in _persp_p:
    assert set(_p_p) == {"role", "wants", "fears",
                         "evidence_words", "objection"}, _p_p
    assert _p_p["wants"] and _p_p["fears"] and _p_p["objection"]
    assert _p_p["evidence_words"] and \
        set(_p_p["evidence_words"]) <= _pool_p, _p_p
_sceptic_p = _persp_p[2]
assert "discount" in _sceptic_p["objection"], _sceptic_p
assert "discount" in _sceptic_p["evidence_words"], _sceptic_p
_kinds_p = [c["kind"] for c in _in_p["counter_evidence"]]
assert "failure-memory" in _kinds_p, _kinds_p
assert "contradicting-memory" in _kinds_p, _kinds_p
for _c_p in _in_p["counter_evidence"]:
    assert _c_p["text"] and _c_p["source"] \
        and set(_c_p["evidence_words"]) <= _pool_p, _c_p
# night 2B: the sceptic response candidate addresses the
# discount failure in plan material, so the unaddressed
# warning must be gone exactly when discount is answered
assert (any("discount" in _c_p.lower()
            for _c_p in _r_p["candidates"])
        or any("sceptic objection unaddressed" in _w_p
               and "discount" in _w_p
               for _w_p in _in_p["warnings"])), \
    (_r_p["candidates"], _in_p["warnings"])
assert "sceptic objection" in _r_p["language_sense_task"]
assert len(_json.dumps({
    k: _in_p[k] for k in ("perspectives", "counter_evidence",
                          "bias_flags")})) < 2600
# addressed objection: plan material naming the distinctive
# failure word answers the sceptic; silence does not
import deep_mind as _dm_p
_state_p = _dm_p.perspective_state(
    _pm.store, _r_p["task"],
    ["tea", "shop", "customer", "budget"],
    _in_p["problem_root"], _in_p["associations"],
    _in_p["activated_memories"], _in_p["evidence"],
    _in_p["idea_skeletons"],
    [{"thought": "discount tea failed customers did not return"}],
    [], addressed_text="replace the discount with a welcome "
                       "ritual for returning customers",
    exclude_person="test")
assert _state_p["sceptic_warning"] is None, _state_p
_state_p2 = _dm_p.perspective_state(
    _pm.store, _r_p["task"],
    ["tea", "shop", "customer", "budget"],
    _in_p["problem_root"], _in_p["associations"],
    _in_p["activated_memories"], _in_p["evidence"],
    _in_p["idea_skeletons"],
    [{"thought": "discount tea failed customers did not return"}],
    [], addressed_text="stage welcome for customers",
    exclude_person="test")
assert _state_p2["sceptic_warning"] and \
    "discount" in _state_p2["sceptic_warning"], _state_p2
# opposite arrow is counter-evidence; a protective clause
# ("practice prevents boredom") is not a contradiction
_qm_p = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_qm_p, "offline", True)
_qm_p.observe("practice prevents boredom for students learning "
              "python", source="test-perspectives")
_qm_p.observe("students return to python practice when progress "
              "is visible", source="test-perspectives")
_r_q = think_task_fast(
    _qm_p, "test",
    "how can students keep learning python with daily practice")
_kinds_q = [c["kind"]
            for c in _r_q["inner_state"]["counter_evidence"]]
assert "opposite-relation" in _kinds_q, _kinds_q
assert not any("prevents boredom" in c["text"]
               for c in _r_q["inner_state"]["counter_evidence"]
               if c["kind"] == "contradicting-memory"), _kinds_q
# bias guards fire on real signals only: one-sided support and
# an unstated wall; neither is invented when material argues back
_root_b = _dm_p.problem_root(
    "how can a tea shop get more customers",
    ["tea", "shop", "customer"], [])
_state_b = _dm_p.perspective_state(
    None, "how can a tea shop get more customers",
    ["tea", "shop", "customer"], _root_b, [],
    [{"gist": "customers return to tea shop when welcome grows",
      "source": "test"}],
    {"cases": [{"text": "customers return to tea shop when "
                         "welcome grows"}], "book_facts": []},
    [], [], [])
_flags_b = [f["flag"] for f in _state_b["bias_flags"]]
assert "one_sided_evidence" in _flags_b, _flags_b
assert "unstated_constraint" in _flags_b, _flags_b
assert not _state_b["counter_evidence"], _state_b
# known person whose episodes never lit gets no seat; gated
# input carries the additive fields empty, never invented seats
_gm_p = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_gm_p, "offline", True)
_gm_p.observe("Asha grows tomatoes and herbs in her garden",
              source="test-perspectives", person="Asha")
_r_g2 = think_task_fast(
    _gm_p, "test", "how can a small tea shop get more customers")
assert not any(p["role"].startswith("known person")
               for p in _r_g2["inner_state"]["perspectives"]), \
    _r_g2["inner_state"]["perspectives"]
_r_h = think_task_fast(_gm_p, "test",
                       "chai ki dukaan par graahak kaise badhein")
assert _r_h["status"] == "low_confidence" \
    and _r_h["inner_state"]["perspectives"] == [] \
    and _r_h["inner_state"]["counter_evidence"] == [] \
    and _r_h["inner_state"]["bias_flags"] == [], _r_h
print("perspectives/counter-evidence/bias guards OK", _roles_p,
      _kinds_p, _flags_b)
# --- computed counterfactuals + curiosity question ---
# Unit: removal logic on a tiny graph where the lever is the
# only road to the outcome (SPOF) vs one with a second road.
from task_engine import _counterfactual as _cf_fn
def _fake_spread_factory(with_alt):
    def run(banned_edges=frozenset(), banned_nodes=frozenset(),
            outcome=None, extra_sources=None, extra_edges=None):
        act = {"seed": 1.0, "lever": 0.8}
        paths = {"seed": ["seed"], "lever": ["lever"]}
        edges = [("lever", "outcome", 0.5)]
        if with_alt:
            edges.append(("seed", "outcome", 0.2))
        for src, dst, gain in edges:
            if src in banned_nodes or dst in banned_nodes:
                continue
            if (src, dst) in banned_edges:
                continue
            if not extra_edges and src == "lever":
                continue  # relation edge exists baseline only
            act[dst] = act.get(dst, 0.0) + gain
            if gain >= 0.2:
                paths[dst] = [src, dst]
        return {"act": act, "paths": paths,
                "seed_links": {"outcome": {"seed"}}}
    return run
_cf_spof = _cf_fn(
    _fake_spread_factory(False), lambda n, r: 1.0,
    {"kind": "link", "a": "lever", "rel": "cause",
     "b": "outcome", "source": "relation"},
    "lever", "outcome",
    banned_edges=frozenset({("lever", "outcome")}),
    lever_activation=0.8,
    relation_edge={"weight": 1.0, "lived": 1})
assert _cf_spof["outcome_delta"] > 0, _cf_spof
assert _cf_spof["alternative_path"] is None, _cf_spof
assert _cf_spof["single_point_of_failure"], _cf_spof
assert "single point of failure" in _cf_spof["warning"]
assert "outcome" in _cf_spof["warning"]
_cf_alt = _cf_fn(
    _fake_spread_factory(True), lambda n, r: 1.0,
    {"kind": "link", "a": "lever", "rel": "cause",
     "b": "outcome", "source": "relation"},
    "lever", "outcome",
    banned_edges=frozenset({("lever", "outcome")}),
    lever_activation=0.8,
    relation_edge={"weight": 1.0, "lived": 1})
assert _cf_alt["alternative_path"] == ["seed", "outcome"], _cf_alt
assert not _cf_alt["single_point_of_failure"], _cf_alt
assert 0 < _cf_alt["outcome_delta"] < _cf_spof["outcome_delta"] + 0.2
# Integration: taught tea-shop headline lever is removed and
# the outcome recomputed through the real spreading code.
_cf_mind = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_cf_mind, "offline", True)
for _s_cf in (
        "customers return to the tea shop when welcome is "
        "warm because trust grows",
        "warm welcome brings customers back to the shop so "
        "regulars return daily",
        "trust grows when the shop keeps promises and "
        "welcome stays warm",
        "regulars bring friends to the tea shop because "
        "welcome feels like home"):
    _cf_mind.observe(_s_cf, source="test-counterfactual")
_r_cf = think_task_fast(
    _cf_mind, "test",
    "how can a small tea shop get more customers")
_cfs = _r_cf["inner_state"]["counterfactuals"]
assert _cfs, _r_cf["inner_state"]
_cf0 = _cfs[0]
assert _cf0["removed"]["kind"] == "link", _cf0
assert _cf0["lever"] == _cf0["removed"]["a"], _cf0
assert _cf0["outcome"] == _cf0["removed"]["b"], _cf0
assert abs(_cf0["outcome_delta"] - (
    _cf0["baseline_activation"]
    - _cf0["without_activation"])) < 0.002, _cf0
assert _cf0["outcome_delta"] > 0, _cf0
assert isinstance(_cf0["coherence_delta"], (int, float))
_alt = _cf0["alternative_path"]
assert _alt and _alt[-1] == _cf0["outcome"], _cf0
assert list(zip(_alt, _alt[1:])) and (
    _cf0["removed"]["a"], _cf0["removed"]["b"]) not in list(
        zip(_alt, _alt[1:])), _cf0
assert not _cf0["single_point_of_failure"], _cf0
assert _r_cf["status"] == "done" \
    and _r_cf["curiosity_question"] is None, _r_cf
# Low confidence asks, naming the exact missing relationship.
_low_mind = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_low_mind, "offline", True)
_low_mind.observe("people talk and trust grows with care",
                  source="test-counterfactual")
_r_low = think_task_fast(
    _low_mind, "test",
    "how can quantum entanglement help submarine navigation")
assert _r_low["status"] == "low_confidence", _r_low["status"]
_q_low = _r_low["curiosity_question"] or ""
assert _q_low.endswith("?"), _q_low
assert "'quantum'" in _q_low and "'submarine'" in _q_low, _q_low
assert isinstance(
    _r_low["inner_state"]["counterfactuals"], list)
_r_gate = think_task_fast(
    _low_mind, "test", "मुझे सुबह जल्दी उठना है क्या करूँ")
assert _r_gate["status"] == "low_confidence"
assert (_r_gate["curiosity_question"] or "").endswith("?")
assert _r_gate["inner_state"]["counterfactuals"] == []
_r_nonsense = think_task_fast(
    _low_mind, "test", "asdf qwer zxcv blorp glorp snizzle")
assert _r_nonsense["status"] == "low_confidence"
assert "'asdf'" in (_r_nonsense["curiosity_question"] or ""), \
    _r_nonsense["curiosity_question"]
# Bench reports the new metrics honestly.
assert 0.0 <= b["counterfactual_coverage"] <= 1.0, b
assert b["counterfactual_mean_outcome_delta"] >= 0, b
assert 0.0 <= b["counterfactual_spof_rate"] <= 1.0, b
assert b["curiosity_question_rate"] == 1.0, \
    b["counterfactual_detail"]
print("counterfactual + curiosity OK", _cf0["removed"],
      "delta", _cf0["outcome_delta"], "alt", _alt,
      "bench cf", b["counterfactual_coverage"],
      b["counterfactual_mean_outcome_delta"],
      b["counterfactual_detail"]["low_tasks"])
# --- calibration: relevance-weighted confidence ---
# Irrelevant associates (seed fill / glue / off-domain) must
# not raise confidence; abstention caps it and suppresses the
# headline slate to relevant associates; raw peak preserved.
from task_engine import _calibrated_confidence as _cc_cal
from bench import _calibration_scores as _cs_cal
assert _cc_cal({"evidence": 9.0, "known_ratio": 1.0},
               "low_confidence", False) <= 0.35
assert _cc_cal({"evidence": 0.0, "known_ratio": 0.1},
               "done", False) <= 0.1
_hyp_lo = _cc_cal({"raw_factor": 0.2, "associates": 0.1,
                   "book": 0.0}, "done", True)
_hyp_hi = _cc_cal({"raw_factor": 0.9, "associates": 1.5,
                   "book": 0.5}, "done", True)
assert 0.4 <= _hyp_lo < _hyp_hi <= 0.6, (_hyp_lo, _hyp_hi)
_sc = _cs_cal([(0.9, 1, "done"), (0.1, 0, "low_confidence")])
assert _sc["brier"] < 0.02 and _sc["ece"] < 0.11, _sc
assert _sc["coverage_risk"]["0.5"]["risk"] == 0.0, _sc
_r_cal = think_task_fast(
    _gm, "test",
    "how can a video channel grow lectures for beginners")
_cal = _r_cal["calibration"]
assert _cal["raw_peak"] > 0 and "audio" in (
    _cal["relevant"] + _cal["irrelevant"]), _cal
for _a_cal in _r_cal["inner_state"]["associations"]:
    if _a_cal["word"] in _cal["irrelevant"]:
        assert not _a_cal.get("relevance"), _a_cal
    if _a_cal["word"] in _cal["relevant"]:
        assert _a_cal["relevance"] > 0 \
            and "raw_activation" in _a_cal, _a_cal
assert not ({"food", "rest", "dream", "coding"}
            & set(_cal["relevant"])), _cal
_u_cal = think_task_fast(
    _gm, "test", "how do submarines navigate deep oceans")
assert _u_cal["status"] == "low_confidence", _u_cal
assert _u_cal["confidence"] <= 0.35, _u_cal
assert _u_cal["activated"] == \
    _u_cal["calibration"]["relevant"], _u_cal
assert _u_cal["inner_state"]["slate_quality"]["abstained"] \
    is True, _u_cal
assert not (set(_u_cal["activated"])
            & set(_u_cal["calibration"]["irrelevant"])), _u_cal
print("calibration relevance/confidence OK",
      _r_cal["status"], _r_cal["confidence"], _cal)


# --- isa inheritance in ask book_chain ---
# earth isa planet + earth has gravity => planet has gravity,
# labelled inferred:isa and discounted, never a held row.
_bm.store.add_relations([("earth", "isa", "planet",
                          "lived:test")])
_r_isa = _bm.ask_question("why do planets orbit the sun")
assert _r_isa["status"] == "done", _r_isa
assert "gravity" in (_r_isa.get("mechanism") or ""), _r_isa
assert "inferred:isa" in (_r_isa.get("mechanism") or ""), _r_isa
assert "earth isa planet" in _r_isa["mind_says"], _r_isa
assert _r_isa["source"] == "book", _r_isa
assert any(row.get("inferred") == "isa"
           and row.get("via") == "earth"
           for row in _r_isa["evidence_ranked"]), _r_isa
assert 0.45 <= _r_isa["confidence"] <= 0.86, _r_isa
print("isa inheritance ask OK", _r_isa["chain"],
      _r_isa["mechanism"])


# --- provenance + feedback worked against prediction ---
_prov_cal = _gm.store.get_provenance(_r_cal["provenance_id"])
assert _prov_cal["confidence"] == _r_cal["confidence"], _prov_cal
assert _prov_cal["features"]["raw_peak"] == \
    _cal["raw_peak"], _prov_cal
_fb_cal = _gm.feedback("channel hypothesis", True, "worked",
                       provenance_id=_r_cal["provenance_id"],
                       agent="test")
assert _fb_cal["calibration"][
    "confidence_at_prediction"] == _r_cal["confidence"], _fb_cal
assert _fb_cal["calibration"]["brier_contribution"] == round(
    (_r_cal["confidence"] - 1.0) ** 2, 4), _fb_cal
assert _gm.store.calibration_summary()["n"] >= 1
assert _gm.store.feedback_records(1)[0]["features"][
    "relevant"] == _cal["relevant"]
print("provenance/feedback calibration OK",
      _fb_cal["calibration"]["brier_contribution"])

# --- TEMPLATE PURGE acceptance (slice D, measurement) ---
# Bar: tick skeleton max share < 0.02; no frame > 2% on any
# emitted surface (tick/own/imagine/think/task/ask/feelings,
# bench surface_frame_share, n >= 100 probed per surface);
# zero known canned frames in emitted output over ticks and
# tasks; same chain with different evidence -> different
# structure; different tasks -> no shared skeleton. Failures
# are collected and asserted together so a single run reports
# every surface/phrase still over the bar. Generic checks
# only: skeletons and phrase absence, never expected answers.
# Seeded RNGs where the mind exposes them; bench sample sizes
# carry the margin against unseedable store randomness.
from bench import (skeleton_of as _skel_purge,
                   canned_counts as _canned_purge,
                   CANNED_PHRASES as _CANNED_PURGE)
_purge_failures = []
if not b["thought_skeleton_max_share"] < 0.02:
    _purge_failures.append(
        ("tick_skeleton_max_share",
         b["thought_skeleton_max_share"],
         b["thought_skeletons_distinct"]))
for _surf, _info in sorted(b["surface_frame_share"].items()):
    print("purge surface", _surf, "n", _info["n"],
          "distinct", _info["distinct_skeletons"],
          "max_share", _info["max_share"],
          "top", _info["top_count"], _info["top_skeleton"][:90])
    if _info["max_share"] > 0.02:
        _purge_failures.append(
            ("surface_frame_share", _surf, _info["max_share"],
             _info["n"], _info["distinct_skeletons"],
             _info["top_skeleton"]))
for _phrase in _CANNED_PURGE:
    _count = b["canned_phrase_counts"].get(_phrase, 0)
    if _count:
        _purge_failures.append(
            ("canned_phrase_in_bench_surfaces", _phrase, _count))
# fresh seeded mind: same-chain/different-evidence structure
# and different-task skeletons, plus canned scan over the
# ticks and task headlines this section itself emits
import random as _random_purge
_pm = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_pm, "offline", True)
_pm.rng = _random_purge.Random(20261225)
_pm.generator.rng = _random_purge.Random(20261226)
for _s in ["rain helps crops grow because water reaches fields",
           "students learn by asking questions like curious children",
           "trust grows when people keep promises so friends feel safe",
           "sleep helps memory consolidate because rest repairs the mind",
           "markets move when supply changes but demand stays steady",
           "music calms people after work like rest for the body",
           "friends talk and care for people instead of staying alone",
           "curiosity makes questions grow therefore learning deepens",
           "customers like warm tea in a small shop near home",
           "farmers save water because careful irrigation helps crops"]:
    _pm.observe(_s, source="purge-test",
                person="Asha" if _s.startswith("friends")
                else None)
_tick_texts_purge = [(_pm.tick().get("thought") or {})
                     .get("text") or "" for _ in range(60)]
from generation import Generator as _GenPurge
_base_purge = {"chain": ["rain", "water", "crops"],
               "coherence": 0.72, "groundedness": 0.8,
               "novelty": 0.5, "score": 0.6}
_variants_purge = [
    ("walk-seek", {**_base_purge, "method": "walk"}, "seek"),
    ("walk-safety", {**_base_purge, "method": "walk"},
     "safety"),
    ("walk-play", {**_base_purge, "method": "walk"}, "play"),
    ("blend-seek", {**_base_purge, "method": "blend"}, "seek"),
    ("recall-rain-episode",
     {**_base_purge, "method": "recall",
      "episode": {"id": 1, "source": "purge-test",
                  "text": "rain helps crops grow because "
                          "water reaches fields",
                  "words": ["rain", "water", "crops",
                            "fields"]},
      "feeling_tag": "curiosity"}, "calm"),
    ("recall-irrigation-episode",
     {**_base_purge, "method": "recall",
      "episode": {"id": 2, "source": "purge-test",
                  "text": "farmers save water because careful "
                          "irrigation helps crops during "
                          "dry weeks",
                  "words": ["farmers", "water", "irrigation",
                            "crops", "dry", "weeks"]},
      "feeling_tag": "grief"}, "grief"),
    ("inversion-skeleton",
     {**_base_purge, "method": "inversion",
      "skeleton": {"core_concept": "irrigation",
                   "mechanism": "timed watering",
                   "structure_source": "structural-prior",
                   "who_it_serves": "farmers",
                   "why_it_works": "roots drink deeper",
                   "first_step": "measure soil",
                   "risk": "dry wells",
                   "failure_causes": []}}, "safety"),
    ("social-low-trust",
     {**_base_purge, "method": "social",
      "person": {"name": "Asha", "trust": 0.3,
                 "affection": 0.4, "interactions": 2},
      "episode": {"words": ["friends", "talk", "care"]}},
     "care"),
    ("social-high-trust",
     {**_base_purge, "method": "social",
      "person": {"name": "Asha", "trust": 0.85,
                 "affection": 0.9, "interactions": 40},
      "episode": {"words": ["friends", "talk", "care"]}},
     "care"),
    ("imagine-episode",
     {**_base_purge, "method": "imagine",
      "episode": {"words": ["rain", "fields", "harvest"]}},
     "play"),
]
_variant_texts_purge = {}
for _name, _cand, _need in _variants_purge:
    _gen_purge = _GenPurge(
        _pm.store, rng=_random_purge.Random(7))
    _variant_texts_purge[_name] = _gen_purge.thought(
        _cand, need=_need)["text"]
_seen_skel_purge = {}
for _name, _text in _variant_texts_purge.items():
    _skel = _skel_purge(_text)
    if _skel in _seen_skel_purge:
        _purge_failures.append(
            ("same_chain_different_evidence_same_structure",
             _seen_skel_purge[_skel], _name, _skel))
    _seen_skel_purge.setdefault(_skel, _name)
print("purge same-chain variants distinct",
      len(_seen_skel_purge), "/", len(_variant_texts_purge))
_tasks_purge = [
    "how can a small tea shop get more customers",
    "how to stop water waste in farming",
    "student is scared of exams, how to help",
    "how can friends build trust by keeping promises",
    "how does sleep help memory and learning",
    "how can music calm people after work",
    "why do markets move when supply changes",
    "how can farmers save water so crops grow",
    "how can students learn by asking questions",
    "how do submarines navigate deep oceans",
    "what helps a village library lend more books",
    "design a morning routine for a night-shift nurse",
    "why does bread dough rise in a warm kitchen",
    "plan a low-cost birthday for twenty children",
    "how can a bus driver reduce fuel use in traffic",
    "what makes a good apology after breaking a promise",
    "teach a beginner to juggle three balls safely",
    "how should a gardener protect tomatoes from frost",
    "reduce noise in a shared student hostel room",
    "why do bees return to the same flowers",
    "write a checklist for opening a bakery at dawn",
    "how can grandparents learn video calls confidently",
    "stop a bicycle chain from rusting in monsoon",
    "what questions should a tenant ask before renting",
]
_headlines_purge = []
for _task in _tasks_purge:
    _r = think_task_fast(_pm, "purge-test", _task)
    _headlines_purge.append(
        _r.get("new_idea") or _r.get("curiosity_question")
        or _r.get("low_confidence_reason") or "")
_seen_task_purge = {}
for _task, _headline in zip(_tasks_purge, _headlines_purge):
    if not _headline:
        _purge_failures.append(
            ("different_tasks_empty_headline", _task))
        continue
    _skel = _skel_purge(_headline)
    if _skel in _seen_task_purge:
        _purge_failures.append(
            ("different_tasks_shared_skeleton",
             _seen_task_purge[_skel], _task, _skel))
    _seen_task_purge.setdefault(_skel, _task)
print("purge different-task headlines distinct",
      len(_seen_task_purge), "/", len(_tasks_purge))
# headline geometry: the same evidence under different ask
# shapes composes different clause structure -- a stated
# negative target leads, a purpose clause with a named
# beneficiary closes as the outcome check, a quantity
# interleaves as the scale, a beneficiary phrase seats its
# people, a trailing condition closes as what must hold.
# Same evidence text, five geometries, five skeletons, and
# each headline names its own geometry phrase.
from task_engine import _geometry_headline as _geom_purge
_ev_purge = ("Careful irrigation helps crops: farmers "
             "save water. Water leads to crops, so crops "
             "is the outcome to watch.")
_geom_cases_purge = [
    ("how to stop water waste in farming", "water waste"),
    ("how can farmers save water so crops grow",
     "crops grow"),
    ("how can farmers save water for twenty fields",
     "twenty fields"),
    ("design a rain shelter for street vendors",
     "street vendors"),
    ("how should a cyclist ride safely in heavy rain",
     "heavy rain"),
]
_geom_texts_purge = [
    _geom_purge(_ev_purge, _t, {"action": "change"},
                ["water", "crops", "farming"], "farmers",
                "water", "change", anchors=2, tier=3,
                rel="cause", rel_ends=("water", "crops"))
    for _t, _phrase in _geom_cases_purge]
assert len({_skel_purge(_x)
            for _x in _geom_texts_purge}) == \
    len(_geom_texts_purge), _geom_texts_purge
for (_t, _phrase), _x in zip(_geom_cases_purge,
                             _geom_texts_purge):
    assert _phrase in _x.lower(), (_t, _x)
print("purge headline geometry OK", _geom_texts_purge[0],
      "|", _geom_texts_purge[1])
# object slot validation: beneficiary-singular and compound
# modifier objects must not fill the check clause (live
# 2026-12-26: "returning for more village", "students
# seeing student move" at confidence 0.82/0.78)
_geom_bad_obj = [
    _geom_purge("Stage the contrast for customers.",
                "How can a small village tea shop attract "
                "more customers on a low budget?",
                {"action": "attract"},
                ["village", "tea", "shop", "customers"],
                "customers", "village", "grow",
                anchors=3, tier=3),
    _geom_purge("Point student at learn for students.",
                "How can students remember more before an "
                "exam without studying longer?",
                {"action": "remember"},
                ["student", "exam", "studying"],
                "students", "student", "learn",
                anchors=3, tier=1),
    _geom_purge("Careful irrigation helps crops for "
                "farmers.", "how can farmers save water",
                {"action": "save"}, ["water", "crops"],
                "farmers", "water", "maintain",
                anchors=2, tier=3)]
assert "more village" not in _geom_bad_obj[0], _geom_bad_obj
assert "seeing student move" not in _geom_bad_obj[1], \
    _geom_bad_obj
assert "beside water" not in _geom_bad_obj[2], _geom_bad_obj
# a place object cannot be held/moved/returned-for-more
_geom_place = _geom_purge(
    "A village shop has few customers for customers.",
    "how can a small tea shop keep regular customers "
    "coming back", {"action": "keep"},
    ["tea", "shop", "customers"], "customers", "shop",
    "maintain", anchors=3, tier=3)
assert "holding shop" not in _geom_place, _geom_place
print("geometry object-slot guard OK", _geom_bad_obj)
_emitted_purge = (_tick_texts_purge + _headlines_purge
                  + list(_variant_texts_purge.values()))
for _phrase, _count in _canned_purge(_emitted_purge).items():
    if _count:
        _purge_failures.append(
            ("canned_phrase_in_ticks_tasks", _phrase, _count,
             len(_emitted_purge)))
print("purge acceptance failures:", _purge_failures)
assert not _purge_failures, _purge_failures
print("template purge acceptance OK")

# --- tick/surprise continuity across restart (2026-12-25 audit) ---
# tick_count used to reset to 0 on deploy while open_questions
# kept opened_tick 150+ and thoughts persisted: incoherent.
_tp = tempfile.mktemp(suffix=".db")
_tm = Mind(Store(_tp)); _tm.offline = True
for _ in range(3):
    _tm.tick()
_tm.observe("rain helps crops grow in fields", source="test")
assert _tm.tick_count == 3, _tm.tick_count
_tm2 = Mind(Store(_tp)); _tm2.offline = True
assert _tm2.tick_count == 3, _tm2.tick_count
assert abs(_tm2.surprise_level - _tm.surprise_level) < 1e-6
_tm2.tick()
assert _tm2.tick_count == 4
# pre-persistence floor: stored opened_tick ahead of tick state
_tm2.open_questions = [{"question": "q", "chain": ["rain"],
                        "opened_tick": 156, "verified": False}]
_tm2._save_json_state("open_questions", _tm2.open_questions)
_tm3 = Mind(Store(_tp)); _tm3.offline = True
assert _tm3.tick_count >= 156, _tm3.tick_count
print("tick continuity OK", _tm3.tick_count)

# --- feelings naming: top_need deficit vs emotion noun ---
from homeostasis import Homeostasis as _Homeo
_h = _Homeo(); _h.v["rage"] = 0.1; _h.served["rage"] = 107
_hs = _h.state()
assert _hs["top_need"] == "rage", _hs
assert _hs["top_need_emotion"] == "frustration", _hs
_hexpr = _h.express()
assert "servings" not in _hexpr and "107" not in _hexpr, _hexpr
assert "frustration" in _hexpr.lower(), _hexpr
print("feelings naming OK:", _hexpr)
# feelings expression is plain words, never bookkeeping:
# no points/percentages/move counts, pressing needs a real
# deficit, and unlike states read unlike
import re as _re_feel
_feel_states = []
_h = _Homeo(); _h.v.update(seek=.44, care=.41, rage=.27)
_h.served["seek"] = 9; _feel_states.append(_h)
_h = _Homeo(); _h.v["grief"] = .05; _feel_states.append(_h)
_h = _Homeo(); _h.v.update(seek=.8, play=.75)
_feel_states.append(_h)
_h = _Homeo(); _h.v.update(seek=.40, safety=.55, play=.36,
                           care=.36, calm=.46)
_feel_states.append(_h)
_exprs = [h.express() for h in _feel_states]
for _e in _exprs:
    assert not _re_feel.search(
        r"\d|%|\bpoints?\b|mid-band|\bmoves\b|\bturns\b",
        _e), _e
assert len(set(_exprs)) == len(_exprs), _exprs
_h = _Homeo(); _h.v["care"] = .44   # deficit 0.06: weather
assert _h.state()["pressing"] is False, _h.state()
_h.v["care"] = .30                  # deficit 0.20: pressing
assert _h.state()["pressing"] is True, _h.state()
print("feelings plain-words OK:", _exprs[0])
# feelings expression must match the state it describes:
# trajectory words (deepening/easing/swinging) are deficit
# movements at a felt level, never satisfaction spending a
# surplus or drift of a few hundredths, and no verbatim
# frame headlines unlike states
def _feel_hist(rows):
    _h = _Homeo(); _h._history = []
    for _r in rows[:-1]:
        _row = dict(_Homeo.BASE); _row.update(_r)
        _h._history.append(_row)
    _h.v = dict(_Homeo.BASE); _h.v.update(rows[-1])
    return _h
_old_frames = ("swinging back and forth without settling",
               "several times running now",
               "one steady movement in here")
# all deficits zero, satisfaction sliding above baseline:
# nothing has deepened, nothing presses, nothing swings
_h = _feel_hist([{"care": .72 - .03 * _i,
                  "grief": .60 - .025 * _i,
                  "seek": .75 if _i % 2 == 0 else .63}
                 for _i in range(8)])
assert not any(_h.deficits().values()), _h.deficits()
_e = _h.express().lower()
assert "deepen" not in _e and "press" not in _e, _e
assert "swinging" not in _e, _e
# a trace runner-up deficit does not headline as deepening
# behind a mild leader, however steady its drift
_h = _feel_hist([{"seek": _s, "care": .50 - .007 * _i}
                 for _i, _s in enumerate(
                     [.60, .50, .58, .49, .57, .498])])
assert _h.deficits()["care"] < 0.05 < _h.deficits()["seek"]
_e = _h.express().lower()
assert "loneliness" not in _e and "deepen" not in _e, _e
_h2 = _feel_hist([{"safety": _s, "care": .50 - .007 * _i}
                  for _i, _s in enumerate(
                      [.80, .68, .78, .67, .77, .648])])
assert _h2.express() != _h.express()
# a genuinely deep, rising deficit still says so plainly
_h = _feel_hist([{"care": .38 - .03 * _i, "seek": .50}
                 for _i in range(6)])
_e = _h.express().lower()
assert "loneliness" in _e and "deepening" in _e, _e
assert "press" in _e, _e
# deep swinging states read by their geometry, not one frame
_swing_a = _feel_hist([{"seek": _s} for _s in
                       [.55, .30, .52, .28, .50, .26]])
_swing_b = _feel_hist([{"seek": _s} for _s in
                       [.30, .52, .28, .50, .26, .53]])
assert "swinging" in _swing_a.express().lower()
assert _swing_a.express() != _swing_b.express()
for _h in (_swing_a, _swing_b):
    for _f in _old_frames:
        assert _f not in _h.express().lower(), _h.express()
print("feelings state-faithful OK:", _swing_a.express())

# --- workspace prediction_error is per-slot, not a copied global ---
_bm2 = Mind(Store(tempfile.mktemp(suffix=".db"))); _bm2.offline = True
for _ in range(20):
    _bm2.predictor.learn_sequence(["care", "people"], weight=1.0)
_bm2.metrics.append({"activity": "social", "chain": ["care"]})
_bids = _bm2._bids([])
_pes = {b["need"]: b["prediction_error"] for b in _bids}
assert len(set(_pes.values())) > 1, _pes
assert _pes["care"] < _pes["rage"], _pes  # learned vs unlearned need
assert all("prediction_error_global" in b for b in _bids)
print("per-slot prediction_error OK", _pes)

# --- sense thoughts are digested, not raw headlines at 0.55 ---
import senses as _senses
_sm = Mind(Store(tempfile.mktemp(suffix=".db"))); _sm.offline = True
_sm.observe("rain helps crops grow in fields", source="test")
_saved_senses = _senses.SENSES
try:
    _senses.SENSES = [lambda: ("news", [
        "Zebra quokka xylophone festival astonishes harbour "
        "visitors with ultraviolet lanterns"])]
    _sr1 = _senses.run_sense(_sm, 0)
    _senses.SENSES = [lambda: ("news", [
        "rain helps crops grow in fields"])]
    _sr2 = _senses.run_sense(_sm, 0)
finally:
    _senses.SENSES = _saved_senses
assert _sr1["score"] != 0.55 and _sr2["score"] != 0.55, (_sr1, _sr2)
assert _sr1["score"] > _sr2["score"], (_sr1["score"], _sr2["score"])
assert "Zebra quokka xylophone festival" not in _sr1["thought"]
assert "sensed via news" in _sr1["thought"].lower()
_stored = _sm.store.recent_thoughts(5)
assert any(t["kind"] == "sense" and t["score"] != 0.55
           for t in _stored), _stored
print("sense digestion OK", _sr1["score"], _sr2["score"],
      "|", _sr1["thought"][:160])
# name spans: a capitalised bearer span at a sentence start
# (Sankt Ruprecht an der Raab) is name material whole, foreign
# connector included -- it taught sankt/der as education
# concepts and the sense thought quoted them as new learning.
# Lone sentence-initial capitals and Title-Case still prove
# nothing, and the digest/chain/learned list quote concepts
# only, with no decorative emotion clause when the item
# neither touches current thinking nor appraises onto the
# need in front.
assert proper_nouns(
    "Sankt Ruprecht an der Raab is a market town") == \
    {"sankt", "ruprecht", "der", "raab"}
assert proper_nouns("Dennis, Oklahoma, is a community") >= \
    {"dennis", "oklahoma"}
_nm = Mind(Store(tempfile.mktemp(suffix=".db")))
_nm.offline = True
_nr = _nm.observe(
    "Sankt Ruprecht an der Raab is a market town and "
    "municipality in the district of Weiz in Styria",
    source="knowledge")
_ntxt, _nscore, _nchain, _nsig = _senses._digest(
    _nm, "knowledge", ["x"], [_nr])
for _junk in ("sankt", "ruprecht", "der", "raab", "weiz",
              "styria"):
    assert _junk not in _ntxt.lower(), _ntxt
    assert _junk not in _nchain, _nchain
assert "market" in _ntxt and "town" in _ntxt, _ntxt
assert "in front" not in _ntxt, _ntxt
print("sense name-span OK", _ntxt[:140])

# --- slice A: number grammar, faithfulness, evidence form ---
from generation import (agree as _agree_a, is_plural as _pl_a,
                        possessive as _poss_a,
                        count_noun as _cn_a,
                        unfaithful_words as _unf_a,
                        trace_words as _trace_a,
                        evidence_form as _ef_a,
                        Generator as _GenA)
assert _agree_a("cows", "is") == "are"
assert _agree_a("customers", "causes") == "cause"
assert _agree_a("people", "is used for") == "are used for"
assert _agree_a("business", "is") == "is"
assert _agree_a(["people"], "sits") == "sit"
assert _pl_a("rises") and not _pl_a("news")
assert _poss_a("friends") == "friends'"
assert _cn_a(1, "visit") == "1 visit"
assert _cn_a(2, "visit") == "2 visits"
assert _unf_a("lightning splits the bill",
              _trace_a(["bill", "money"])) == ["lightning"]
assert not _unf_a("crops follow rain on the route",
                  _trace_a(["rain", "crop"]))
assert _ef_a({"relations": [{"rel": "cause"}]},
             ["a", "b"], (), "walk", "seek") == "cause"
assert _ef_a({"relations": [{"rel": "opposite"}]},
             ["a", "b"], (), "walk", "seek") == "warning"
assert _ef_a({"relations": []}, None, (), "walk",
             "seek") == "question"
_gen_a = _GenA(_pm.store, rng=_random_purge.Random(11))
_th_a = _gen_a.thought(
    {"chain": ["bill", "money"], "method": "recombination",
     "coherence": 0.7, "groundedness": 0.6, "novelty": 0.5,
     "score": 0.6,
     "skeleton": {"core_concept": "lightning over thunder",
                  "why_it_works": "storms split the sky",
                  "who_it_serves": "sailors",
                  "structure_source": "structural-prior",
                  "first_step": "watch lightning",
                  "risk": "thunder follows"}},
    need="seek")
assert "lightning" not in _th_a["text"].lower(), _th_a["text"]
assert "thunder" not in _th_a["text"].lower(), _th_a["text"]
assert "lightning" not in _th_a["consequence"].lower()
_gate_a = _emit_gate({**_th_a, "unfaithful": ["lightning"]})
assert not _gate_a["ok"] and any(
    "unfaithful" in r for r in _gate_a["reasons"]), _gate_a
print("slice A grammar/faithfulness/form OK:",
      _th_a["form"], "|", _th_a["text"][:140])
# --- final quality slice B: negation, calibration, need,
# perspectives, counterfactual lever choice ---
from task_engine import _negated_terms as _neg_t
from task_engine import _positive_mention as _pos_m
assert _neg_t("repeat customers without discounts") == ["discount"]
assert _neg_t("grow buyers with no ads") == ["ad"] or \
    _neg_t("grow buyers with no ads") == ["ads"]
assert "sugar" in _neg_t("enjoy taste while we avoid sugar")
assert "plastic" in _neg_t("do not use plastic bags")
assert _neg_t("small shop with no budget") == []
assert _neg_t("revise without forgetting earlier lessons") == []
assert _pos_m("discount offers bring customers back", ["discount"])
assert not _pos_m("grow customers without discounts", ["discount"])

def _slice_b_mind(seeds):
    _m = Mind(Store(tempfile.mktemp(suffix=".db")))
    _m.offline = True
    for _s in seeds:
        _m.observe(_s, source="test-slice-b")
    return _m

_shop_b = _slice_b_mind([
    "discount offers bring customers back to the shop for "
    "repeat buying",
    "customers return when the shopkeeper remembers their "
    "name and usual order",
    "regular customers trust a shop that keeps quality "
    "steady every week"])
_r_b = think_task_fast(
    _shop_b, "test",
    "how can a small shop get repeat customers without "
    "discounts")
assert _r_b["status"] == "done" and _r_b["new_idea"], _r_b
for _txt_b in [_r_b["new_idea"]] + _r_b["candidates"]:
    assert not _pos_m(_txt_b, ["discount"]), _txt_b
for _sk_b in _r_b["inner_state"]["idea_skeletons"]:
    assert not _pos_m(_sk_b["core_concept"] + " "
                      + _sk_b["mechanism"], ["discount"]), _sk_b
for _p_b in _r_b["inner_state"]["perspectives"]:
    assert not _pos_m(_p_b["wants"], ["discount"]), _p_b
assert _r_b["inner_state"]["problem_root"][
    "real_need_underneath"] == "uncertain", _r_b["inner_state"]
# forbidden-means exclusion must not kill the grounded
# non-forbidden memories: both the trust/quality episode
# and the single-anchor remember-name episode surface,
# calibration counts them, and no evidence case is built
# on the forbidden means
_gists_b = [m["gist"] for m in
            _r_b["inner_state"]["activated_memories"]]
assert any("remembers their name" in g for g in _gists_b), \
    _gists_b
assert any("quality steady" in g for g in _gists_b), _gists_b
assert _r_b["calibration"].get("memories", 0) > 0, \
    _r_b["calibration"]
assert not any(_pos_m(c["text"], ["discount"]) for c in
               _r_b["inner_state"]["evidence"]["cases"])
# a quoted forbidden term is still a positive mention
assert _pos_m("build the 'discounts' trigger", ["discount"])
# varied negation phrasings, fresh mind each: the same
# grounded alternatives answer, never the forbidden means
_shop_seeds_b = [
    "discount offers bring customers back to the shop for "
    "repeat buying",
    "customers return when the shopkeeper remembers their "
    "name and usual order",
    "regular customers trust a shop that keeps quality "
    "steady every week"]
for _task_b in (
        "how can a small shop get repeat customers with "
        "no discounts",
        "how can a small shop get repeat customers, "
        "discount-free",
        "how can a small shop get repeat customers while "
        "avoiding discounts",
        "how can a small shop get repeat customers without "
        "offering discounts",
        "how can a small shop get repeat customers and "
        "not offer discounts",
        "how can a small shop get repeat customers free "
        "of discounts",
        "how can a small shop get repeat customers without "
        "discounts or coupons"):
    _r_neg_b = think_task_fast(
        _slice_b_mind(_shop_seeds_b), "test", _task_b)
    assert _r_neg_b["status"] == "done" \
        and _r_neg_b["new_idea"], (_task_b, _r_neg_b)
    assert not _pos_m(_r_neg_b["new_idea"], ["discount"]), \
        (_task_b, _r_neg_b["new_idea"])
    assert _r_neg_b["inner_state"]["problem_root"][
        "real_need_underneath"] == "uncertain", _task_b
    assert any("remembers their name" in m["gist"] for m in
               _r_neg_b["inner_state"]
               ["activated_memories"]), (_task_b, _r_neg_b)
# same shape, other domains: adjective before the means
# noun, and a nominalised mechanism naming the task verb
assert _neg_t("keep regulars without free wifi") == ["wifi"]
assert _neg_t("grow buyers without paid ads") == ["ads"]
_r_cafe_b = think_task_fast(
    _slice_b_mind([
        "free wifi keeps regulars sitting in the cafe "
        "all morning",
        "regulars return when the cafe owner remembers "
        "their usual order",
        "regulars trust a cafe that keeps quality steady "
        "every week"]),
    "test", "how can a cafe keep regulars without free wifi")
assert _r_cafe_b["status"] == "done" \
    and not _pos_m(_r_cafe_b["new_idea"], ["wifi"]), _r_cafe_b
_r_rev_b = think_task_fast(
    _slice_b_mind([
        "flashcards help students revise lessons before "
        "exams",
        "students remember lessons when they teach a "
        "friend the idea",
        "students trust steady daily revision before "
        "exams"]),
    "test", "how can students revise without flashcards")
assert _r_rev_b["status"] == "done" \
    and not _pos_m(_r_rev_b["new_idea"], ["flashcard"]), \
    _r_rev_b
for _sk_rev_b in _r_rev_b["inner_state"]["idea_skeletons"]:
    assert not _pos_m(
        _sk_rev_b["core_concept"] + " "
        + _sk_rev_b["mechanism"], ["flashcard"]), _sk_rev_b

_rate_b = _slice_b_mind([
    "a rate limiter allows a fixed number of requests in a "
    "time window",
    "token bucket rate limiting refills tokens steadily and "
    "rejects requests when empty",
    "api servers use rate limits to stop abuse and protect "
    "shared capacity",
    "when request rate exceeds the limit the server returns "
    "a retry response"])
_r_rate_b = think_task_fast(
    _rate_b, "test",
    "how should a server limit request rate when bursts arrive")
assert _r_rate_b["status"] == "done" and _r_rate_b["new_idea"]
assert _r_rate_b["confidence"] > 0.25, _r_rate_b["calibration"]
assert _r_rate_b["inner_state"]["problem_root"][
    "real_need_underneath"] == "uncertain"
_cf_b = _r_rate_b["inner_state"]["counterfactuals"]
assert _cf_b and _cf_b[0]["outcome_delta"] > 0, _cf_b
_r_non_b = think_task_fast(
    _rate_b, "test", "flibberty zqxwobble snarp the wizzletron")
assert _r_non_b["status"] == "low_confidence" \
    and not _r_non_b["new_idea"]
_r_hi_b = think_task_fast(
    _rate_b, "test", "मुझे दुकान के लिए ग्राहक चाहिए")
assert _r_hi_b["status"] == "low_confidence"

_eng_b = _slice_b_mind([
    "a database index speeds up queries that filter rows "
    "by a column",
    "caching repeated query results reduces database load "
    "and latency",
    "connection pooling reuses open database connections "
    "across requests"])
_r_eng_b = think_task_fast(
    _eng_b, "test",
    "why is our database query slow and how do we speed it up")
assert _r_eng_b["status"] == "done" and _r_eng_b["new_idea"]
# exact memories lit: calibration must see them, not report ~0
assert _r_eng_b["calibration"].get("memories", 0) > 0, \
    _r_eng_b["calibration"]
assert _r_eng_b["confidence"] > 0.25, _r_eng_b["confidence"]
assert _r_eng_b["inner_state"]["problem_root"][
    "real_need_underneath"] == "uncertain"
_cf_eng_b = _r_eng_b["inner_state"]["counterfactuals"]
assert _cf_eng_b and _cf_eng_b[0]["outcome_delta"] > 0, _cf_eng_b

# low confidence: no generic skeletons or perspective frames
_r_low_b = think_task_fast(
    _shop_b, "test",
    "how can a bakery grow repeat buyers with no ads")
if _r_low_b["status"] == "low_confidence":
    for _sk_b in _r_low_b["inner_state"]["idea_skeletons"]:
        assert "distant fill" not in _sk_b["mechanism"]
        assert "structural-prior" != _sk_b.get(
            "structure_source")
    for _p_b in _r_low_b["inner_state"]["perspectives"]:
        assert "payer side unlit" not in _p_b["wants"]
        assert "voted need" not in _p_b["wants"]
        assert "operator unnamed" not in _p_b["wants"]
print("slice B negation/calibration/need/counterfactual OK",
      _r_b["new_idea"][:60], _r_eng_b["confidence"],
      _cf_b[0]["lever"], _cf_b[0]["outcome_delta"])

# --- ask groundedness: relevance, confidence, belief history ---
from deep_mind import (ask_confidence as _ask_conf,
                       chain_groundedness as _chain_g,
                       belief_versions as _belief_v)
# a specific book arrow whose end reaches nothing asked about
# abstains, however true the fact is alone
_irrel = _ask_conf(
    [{"a": "people", "rel": "has", "b": "names", "weight": 0.8,
      "evidence": "conceptnet:has"}], ["people", "names"],
    subject=["people"], target=["booster", "vaccine"])
assert _irrel["abstain"] and _irrel["confidence"] <= 0.4, _irrel
assert _irrel["source_mix"] == {"book-relation": 1}, _irrel
# the same end beside the target's known company reaches it
_reach = _ask_conf(
    [{"a": "leaf", "rel": "used-for", "b": "photosynthesis",
      "weight": 0.8, "evidence": "conceptnet:used-for"}],
    ["leaf", "photosynthesis"], subject=["leaf"],
    target=["sunlight"], target_neighbours=["photosynthesis"])
assert not _reach["abstain"] and _reach["reaches_target"], _reach
# lived above book, book capped, vague/discontinuous abstain,
# confidence present (never None) on empty/unrecognised paths
_lived_g = _ask_conf(
    [{"a": "rain", "rel": "cause", "b": "crops", "weight": 1,
      "evidence": "lived"}], ["rain", "crops"],
    subject=["rain"], target=["crops"])
_book_g = _ask_conf(
    [{"a": "rain", "rel": "cause", "b": "crops", "weight": 1,
      "evidence": "conceptnet:cause"}], ["rain", "crops"],
    subject=["rain"], target=["crops"])
assert _lived_g["confidence"] > _book_g["confidence"], \
    (_lived_g, _book_g)
assert _book_g["confidence"] <= 0.74, _book_g
assert _ask_conf([], ["zorblax", "quindle"], subject=["zorblax"],
                 target=["quindle"])["confidence"] == 0.1
assert _ask_conf(recognised=False)["confidence"] == 0.0
_vague_g = _ask_conf(
    [{"a": "moon", "rel": "related", "b": "sky", "weight": 0.9,
      "evidence": "conceptnet:related"}], ["moon", "sky"],
    subject=["moon"], target=["sky"])
assert _vague_g["abstain"] and _vague_g["confidence"] <= 0.35
# evidence that does not contain both connection tokens cannot
# carry a done answer
_unfaith = _chain_g(
    [{"a": "rain", "rel": "cause", "b": "crops",
      "evidence": "lived"}], ["rain", "crops"],
    subject=["rain"], target=["crops"],
    evidence_text="rain fell over the fields")
assert not _unfaith["evidence_faithful"] \
    and _unfaith["abstain"], _unfaith
# belief versioning: weakened link keeps its losing version
# (old strength, evidence, tick) reachable, confidence drops,
# and no history is invented for a row that carries none
_weak_row = {"a": "trust", "rel": "cause", "b": "return",
             "weight": 0.3, "evidence": "lived",
             "previous_weight": 1.2,
             "previous_evidence": "lived:promises kept",
             "weakened_tick": 41}
_vers = _belief_v(_weak_row)
assert _vers and _vers[0]["strength"] == 1.2 \
    and _vers[0]["tick"] == 41 \
    and "promises" in _vers[0]["evidence"], _vers
assert _belief_v({"a": "rain", "rel": "cause", "b": "crops"}) == []
_weak_g = _ask_conf([_weak_row], ["trust", "return"],
                    subject=["trust"], target=["return"])
_strong_g = _ask_conf(
    [{**_weak_row, "weight": 1.2,
      "previous_weight": None}], ["trust", "return"],
    subject=["trust"], target=["return"])
assert _weak_g["belief_versions"] == _vers, _weak_g
assert _weak_g["confidence"] < _strong_g["confidence"], \
    (_weak_g, _strong_g)
# skeletons/associations carry confidence on every path; a
# field prior abstains and scores below lived structure
_sk_g = idea_skeletons("get customers", ["customers"], _root,
                       _assoc, [], _rels)
assert all(s.get("confidence") is not None
           and s["groundedness"].get("evidence")
           and s["groundedness"].get("connection")
           and all(c in s["groundedness"]["evidence"]
                   or c.rstrip("s")
                   in s["groundedness"]["evidence"]
                   for c in s["groundedness"]["connection"])
           for s in _sk_g), _sk_g
_sk_cold_g = idea_skeletons("get customers", ["customers"],
                            _root, _assoc, [], {})
assert all(s["groundedness"]["abstain"] for s in _sk_cold_g
           if s["structure_source"] in
           ("field-prior", "structural-prior")), _sk_cold_g
assert max(s["score"] for s in _sk_g) > \
    max(s["score"] for s in _sk_cold_g), (_sk_g, _sk_cold_g)
print("ask groundedness OK", _irrel["confidence"],
      _lived_g["confidence"], _book_g["confidence"],
      _weak_g["confidence"], _vers)

# --- slice D: digest counts, feelings coherence, journal ---
# a named new-word count must equal listed words + stated rest
import re as _re_d
for _n in (1, 5, 8, 20):
    _fresh = [f"word{i}" for i in range(_n)]
    _txt = _senses._digest(_sm, "news", ["x"], [{
        "surprise": .5, "words": _fresh + ["rain"],
        "learned_words": _fresh, "appraisal": {}}])[0]
    _m = _re_d.search(
        r"(\d+) of its words w(?:as|ere) new to me: ([^;.]+)",
        _txt)
    _listed = [w for w in _m.group(2).split(", ")
               if not w.startswith("and ")]
    _more = int(_re_d.search(r"and (\d+) more",
                             _m.group(2)).group(1)) \
        if "more" in _m.group(2) else 0
    assert int(_m.group(1)) == len(_listed) + _more, _txt
print("digest count/list OK")
# emotions is one pressure scale: its max is top_need_emotion,
# settled needs show zero pressure, steering grows with deficit
import random as _rnd_d
from homeostasis import Homeostasis as _HD, NEEDS as _ND
_rng_d = _rnd_d.Random(7)
for _i in range(300):
    _h = _HD(); _h.v = {k: _rng_d.random() for k in _ND}
    _st = _h.state()
    assert max(_st["emotions"],
               key=_st["emotions"].get) == \
        _st["top_need_emotion"], _st
    assert _h.express() == _h.express()
assert all(v == 0 for v in _HD().state()["emotions"].values())
_mags = []
for _care in (0.5, 0.3, 0.1):
    _h = _HD(); _h.v["care"] = _care
    _s = _h.steering()
    _mags.append(sum(abs(x) for x in _s["field_bias"].values()))
assert _mags == sorted(_mags) and _mags[-1] > _mags[0], _mags
print("feelings coherence OK", _mags)
# journal: life after the snapshot survives a wipe; a staler
# local DB never overwrites newer remote life (fake remote)
import persistence as _per
import sqlite3 as _sq_d, json as _js_d, os as _os_d
_rows_d = {}; _stamp_d = [0]
def _fake_req(method, path, body=None):
    if method == "POST":
        _stamp_d[0] += 1
        _rows_d[body["id"]] = {"data": body["data"],
                               "updated_at": _stamp_d[0]}
        return None
    _rid = int(path.split("id=eq.")[1].split("&")[0])
    _row = _rows_d.get(_rid)
    if not _row:
        return []
    if "select=updated_at" in path:
        return [{"updated_at": _row["updated_at"]}]
    return [dict(_row)]
_saved_per = (_per.ENABLED, _per._req, _per._base_marker,
              _per._base_remote, _per._known_stamp,
              _per._remote_floor)
try:
    _per.ENABLED = True; _per._req = _fake_req
    _per._base_marker = None; _per._base_remote = False
    _per._known_stamp = {}; _per._remote_floor = None
    _dbp = tempfile.mktemp(suffix=".db")
    _db = _sq_d.connect(_dbp)
    _db.executescript(
        "CREATE TABLE nodes(name TEXT PRIMARY KEY, source TEXT);"
        "CREATE TABLE edges(a TEXT,b TEXT,lived INTEGER);"
        "CREATE TABLE relations(a TEXT,b TEXT,evidence TEXT);"
        "CREATE TABLE thoughts(id INTEGER PRIMARY KEY, ts REAL,"
        " kind TEXT, text TEXT, score REAL, chain TEXT);"
        "CREATE TABLE episodes(id INTEGER PRIMARY KEY, ts REAL,"
        " source TEXT, person TEXT, text TEXT, words TEXT,"
        " emotion TEXT);"
        "CREATE TABLE state(key TEXT PRIMARY KEY, value TEXT);")
    for _i in range(3):
        _db.execute("INSERT INTO thoughts VALUES"
                    "(?,0,'t',?,.5,'[]')", (_i + 1, f"t{_i}"))
    _db.execute("INSERT INTO state VALUES('tick_count','5')")
    _db.commit()
    assert _per._upload_base(_dbp)
    _db.execute("INSERT INTO thoughts VALUES"
                "(4,0,'t','after',.5,'[]')")
    _db.execute("UPDATE state SET value='9' "
                "WHERE key='tick_count'")
    _db.commit(); _db.close()
    assert _per._upload_delta(_dbp) is True
    _os_d.remove(_dbp)
    _per._base_marker = None; _per._base_remote = False
    _per._known_stamp = {}
    assert _per.restore(_dbp) is True
    assert _per._marker(_dbp) == (4, 9, 4, 0), \
        _per._marker(_dbp)
    # stale local (2 lived) must not overwrite the snapshot
    _db = _sq_d.connect(_dbp)
    _db.execute("DELETE FROM thoughts WHERE id>2")
    _db.execute("UPDATE state SET value='3' "
                "WHERE key='tick_count'")
    _db.commit(); _db.close()
    _before = _rows_d[1]["data"]
    _per._base_marker = None; _per._base_remote = False
    _per._known_stamp = {}; _per._remote_floor = None
    assert _per._upload_base(_dbp) is False
    assert _rows_d[1]["data"] == _before
    print("journal continuity OK")
finally:
    (_per.ENABLED, _per._req, _per._base_marker,
     _per._base_remote, _per._known_stamp,
     _per._remote_floor) = _saved_per

# --- slice F: leakage gate, false-done gate, ask assessor ---
import deep_mind as _dm_f
assert not _dm_f.memory_relevance(
    "Insurance agents pitch a term cover product to young "
    "families when trust is low", "lived",
    ["people", "build", "trust", "neighbourhood"])["ok"]
assert _dm_f.memory_relevance(
    "A queue of one hundred people moves faster when "
    "tickets are numbered in batches", "lived",
    ["move", "people", "minute", "narrow", "gate"],
    task_text="move 100 people per minute through a "
              "narrow gate")["ok"]
assert _dm_f.is_internal_episode(
    "The agent attempted a blind library task and its "
    "internal instructions said to report every attempt",
    "lived", ["blind", "library", "readers"])
assert _dm_f.ask_confidence(recognised=False)["confidence"] == 0.0
_mf2 = Mind(Store(tempfile.mktemp(suffix=".db")))
for _s_f in (
        "Insurance agents pitch a term cover product to "
        "young families when trust is low because a monthly "
        "premium feels safer than a lump sum",
        "A hacker news headline about the moon landing drew "
        "comments because nostalgia spreads fast online",
        "The agent attempted a blind library task and its "
        "internal instructions said to report every attempt",
        "Shy students speak more when they can write a "
        "question first instead of raising a hand in class",
        "A queue of one hundred people moves faster when "
        "tickets are numbered in batches",
        "A tap drips because a worn washer lets water pass "
        "under pressure"):
    _mf2.observe(_s_f, source="lived")
_r_f = think_task_fast(
    _mf2, "test", "how can people build trust in a neighbourhood")
assert "insurance" not in (_r_f["new_idea"] + " ".join(
    _r_f["candidates"])).lower(), _r_f["new_idea"]
assert not any("insurance" in _m["gist"].lower() for _m in
               _r_f["inner_state"]["activated_memories"])
_r_f = think_task_fast(
    _mf2, "test",
    "design a library for blind readers who cannot see signs")
assert "attempted" not in (_r_f["new_idea"] + " ".join(
    _r_f["candidates"])).lower()
assert _r_f["status"] == "low_confidence" or \
    "blind" in _r_f["new_idea"].lower(), _r_f["new_idea"]
_r_f = think_task_fast(
    _mf2, "test", "help shy quiet students ask questions in class")
assert _r_f["status"] == "done" and "shy" in \
    _r_f["new_idea"].lower(), _r_f
_r_f = think_task_fast(
    _mf2, "test", "move 100 people per minute through a narrow gate")
assert _r_f["status"] == "done" and (
    "hundred" in _r_f["new_idea"].lower()
    or "100" in _r_f["new_idea"]), _r_f
assert _r_f["confidence"] > 0.35
_r_f = think_task_fast(
    _mf2, "test", "why does a tap drip and how to stop water waste")
assert _r_f["status"] == "done" and _r_f["confidence"] > 0.35
from task_engine import ask_question as _ask_f
_a_f = _ask_f(_mf2, "why does the moon change shape in the sky")
assert _a_f["status"] == "low_confidence"
assert "headline" not in _a_f["mind_says"].lower(), _a_f
assert _a_f["confidence"] <= 0.35 and "groundedness" in _a_f
_a_f = _ask_f(_mf2, "aaj mausam kaisa hai")
assert _a_f["confidence"] == 0.0, _a_f
print("slice F leakage/false-done/ask-assessor OK")
# --- slice G: frames composed from evidence geometry ---
# feelings: a spread, drifted state must not repeat one
# canned structure line across different inputs; the ranked
# deficit geometry and the appraised words are the content
from homeostasis import Homeostasis as _HG
_hg = _HG()
for _ in range(60):
    _hg.tick()
_feel_texts = []
for _t in ["how can a small tea shop get more customers",
           "student is scared of exams how to help",
           "how can friends build trust by promises",
           "why do markets move when supply changes",
           "teach fractions using pieces of roti",
           "plan meals on a tight budget for hostel"]:
    _hg.feel(_t.split())
    _feel_texts.append(_hg.express())
assert len(set(_feel_texts)) >= 5, _feel_texts
assert not any("shortfall is spread" in t for t in _feel_texts)
assert _hg.express() == _hg.express()  # same state, same text
# missing-route question: different route geometry (weakest
# opening vs arrival, lived mix) builds different skeletons,
# and the old which-step frame is gone
from generation import Generator as _GG
_gg = _GG(_pm.store)
def _mq(route):
    return _gg._missing_question(
        {"a": route[0], "b": route[-1], "weak": route[1],
         "facts": {"fields": {}, "degrees": {}},
         "search": {"common": [], "closest_path": route}})
_qs = [_mq(["rain", "water", "crops", "fields"]),
       _mq(["trust", "promises", "friends", "people"]),
       _mq(["sleep", "memory", "mind"]),
       _mq(["customers", "tea", "shop", "home", "people"]),
       _gg._missing_question(
           {"a": "rain", "b": "trust", "weak": "water",
            "facts": {"fields": {}, "degrees": {}},
            "search": {"common": ["water", "people"],
                       "closest_path": None}})]
assert not any("would a lived moment confirm first" in q
               for q in _qs), _qs
assert len({_skel_purge(q) for q in _qs}) >= 3, _qs
print("slice G geometry frames OK", len(set(_feel_texts)),
      len({_skel_purge(q) for q in _qs}))
# --- slice H: belief versioning storage, think feelings,
# evidence citations, language refusal shape, tick budget ---
from store import Store as _StoreH
from mind import Mind as _MindH
from deep_mind import belief_versions as _bv_h
_hs = _StoreH(tempfile.mktemp(suffix=".db"))
_hs.add_node("trust", "feelings"); _hs.add_node("return", "life")
_hs.link("trust", "return", 1.2)
_adj = _hs.adjust_link("trust", "return", -0.5,
                       evidence="rival: promises broken",
                       tick=41, reason="belief revision")
assert abs(_adj["weight"] - 0.7) < 1e-9, _adj  # delta once
_nb = [n for n in _hs.neighbours("trust")
       if n["name"] == "return"][0]
assert _nb["previous_weight"] == 1.2 \
    and _nb["weakened_tick"] == 41 \
    and "promises" in _nb["previous_evidence"], _nb
_vers_h = _bv_h({"a": "trust", "b": "return", **_nb})
assert _vers_h and _vers_h[0]["strength"] == 1.2 \
    and _vers_h[0]["tick"] == 41, _vers_h
_hs.adjust_link("trust", "return", -0.2,
                evidence="feedback failed", tick=42)
_nb2 = [n for n in _hs.neighbours("trust")
        if n["name"] == "return"][0]
assert len(_nb2["history"]) == 2 \
    and _nb2["previous_weight"] == 0.7, _nb2
# unrevised rows keep their old shape, no invented history
_hs.add_node("care", "feelings")
_hs.link("trust", "care", 0.9)
_care = [n for n in _hs.neighbours("trust")
         if n["name"] == "care"][0]
assert "history" not in _care \
    and "previous_weight" not in _care, _care
# relation adjustment + failed intervention keep the loser
_hs.add_relations([("rain", "cause", "crops",
                    "lived: rain helped crops")])
_rel = _hs.adjust_relation("rain", "cause", "crops", -0.4,
                           evidence="feedback failed", tick=43)
assert _rel["previous_weight"] == 1.0 \
    and _rel["previous_evidence"].startswith("lived:") \
    and _rel["weakened_tick"] == 43, _rel
_row_h = _hs.relations_for(["rain", "crops"])[0]
assert _bv_h(_row_h)[0]["strength"] == 1.0, _row_h
_hs.add_intervention("give samples", "customers return",
                     worked=True, tick=44)
_fail = _hs.add_intervention("give samples", "customers return",
                             worked=False, tick=45)[0]
assert _fail["previous_weight"] == 2.5 \
    and _fail["previous_evidence"] == \
    "intervention:deliberate,prior" \
    and _fail["weakened_tick"] == 45 \
    and abs(_fail["weight"] - 1.5) < 1e-9, _fail
assert _bv_h(_hs.directed_edges(["samples"])[0])[0][
    "strength"] == 2.5
# migration: a pre-versioning DB/snapshot gains the columns,
# rows intact, revisions record from then on
import sqlite3 as _sq_h
_oldp = tempfile.mktemp(suffix=".db")
_dbh = _sq_h.connect(_oldp)
_dbh.executescript(
    "CREATE TABLE edges(a TEXT,b TEXT,weight REAL,"
    "lived INTEGER,PRIMARY KEY(a,b));"
    "CREATE TABLE relations(a TEXT,rel TEXT,b TEXT,"
    "weight REAL,evidence TEXT,PRIMARY KEY(a,rel,b));"
    "INSERT INTO edges VALUES('rain','crops',0.9,1);"
    "INSERT INTO relations VALUES"
    "('rain','cause','crops',1.0,'lived');")
_dbh.commit(); _dbh.close()
_old = _StoreH(_oldp)
assert _old.edge_weight("rain", "crops")["weight"] == 0.9
_old.adjust_link("rain", "crops", -0.3,
                 evidence="old db revision", tick=7)
assert _old.edge_weight("rain", "crops")[
    "previous_weight"] == 0.9
# think/wander + sibling surfaces carry composed feelings
_hm = _MindH(_StoreH(tempfile.mktemp(suffix=".db")))
_hm.offline = True
_hm.observe("Rain helped the crops and the harvest grew "
            "after the monsoon.", source="agent")
for _surf in (_hm.wander(seed="rain"), _hm.build_new_link(),
              _hm.sentence_dive_step(), _hm.own_thought()):
    assert isinstance(_surf.get("feelings"), str) \
        and _surf["feelings"], _surf
# evidence cites searched material / episode companions the
# text names; a foreign noun is never laundered into evidence
_hm.store.link("rain", "monsoon", 1.4)
_th_h = {"text": "Rain and crops, with harvest and monsoon "
                 "nearby, zorblax aside.",
         "chain": ["rain", "crops"],
         "connection": ["rain", "crops"],
         "evidence": "[lived] rain --cause--> crops"}
_cited = _hm._cite_searched_material(
    _th_h, {"episode": {"words": ["rain", "crops", "harvest"],
                        "source": "agent",
                        "text": "rain crops harvest"}})
assert "episode companion harvest" in _cited["evidence"] \
    and "searched beside rain: monsoon" in _cited["evidence"] \
    and "zorblax" not in _cited["evidence"], _cited
# Hindi ask via Mind: confidence 0.0 + groundedness verdict,
# every task_engine ask-refusal key present
_ref = _hm.ask_question("मुझे बताओ बारिश क्यों होती है")
assert _ref["status"] == "low_confidence" \
    and _ref["confidence"] == 0.0 \
    and _ref["groundedness"]["abstain"] is True \
    and _ref["groundedness"]["confidence"] == 0.0 \
    and _ref["groundedness"]["belief_versions"] == [] \
    and _ref["low_confidence_reason"] == _ref["mind_says"] \
    and _ref["chain"] == [] and _ref["evidence"] == "", _ref
# tick budget: a near-zero budget still answers from the
# first wave/fallback and reports itself honestly
_hm.tick_budget_s = 0.01
_tick_h = _hm.tick()
assert _tick_h["thought"] and _tick_h["over_budget"] \
    and _tick_h["elapsed_s"] >= 0 \
    and isinstance(_tick_h["feelings"], str), _tick_h
# marker/contradiction caches invalidate on new life
_hs.add_marker("customers trust samples", ["customers", "trust"],
               "care", -1.0)
_b1 = _hs.marker_bias(["customers", "trust"], need="care")
_hs.add_marker("customers trust samples", ["customers", "trust"],
               "care", -1.0)
assert _hs.marker_bias(["customers", "trust"], need="care") \
    != _b1 or _b1 != 0.0
_hs.save_thought("t", "customers do not trust samples", 0.9,
                 ["customers", "trust"])
assert _hs.contradicting_thoughts(["customers", "trust"])
print("slice H versioning/feelings/citation/refusal OK")

# --- final gate: thin-evidence seats + arrow/imagine geometry ---
# A book-arrow-only task and a low-confidence ask with stated
# walls still seat beneficiary/operator/sceptic, composed from
# the task's own words/walls; the sceptic objection names an
# evidence word and no seat uses a generic frame.
_fg = Mind(Store(tempfile.mktemp(suffix=".db")))
_fg.offline = True
_fg.observe("customers like warm tea in a small shop near home",
            source="test-final-gate")
_fg.observe("farmers save water because careful irrigation "
            "helps crops", source="test-final-gate")
for _t_fg in ("how to stop water waste in farming",
              "empty shop earning with little effort "
              "budget 500 no rent"):
    _r_fg = think_task_fast(_fg, "test", _t_fg)
    _p_fg = _r_fg["inner_state"]["perspectives"]
    _roles_fg = [p["role"] for p in _p_fg]
    assert any(r.startswith("beneficiary") for r in _roles_fg), _p_fg
    assert any(r.startswith("operator/payer")
               for r in _roles_fg), _p_fg
    assert "sceptic" in _roles_fg, _p_fg
    for _seat_fg in _p_fg:
        assert _seat_fg["wants"] and _seat_fg["fears"] \
            and _seat_fg["objection"] \
            and _seat_fg["evidence_words"], _seat_fg
        for _frame_fg in ("payer side unlit", "operator unnamed",
                          "voted need", "no cost clause among",
                          "cost side for"):
            assert _frame_fg not in _seat_fg["wants"], _seat_fg
            assert _frame_fg not in _seat_fg["fears"], _seat_fg
    _sceptic_fg = next(p for p in _p_fg
                       if p["role"] == "sceptic")
    assert any(w in _sceptic_fg["objection"].lower()
               for w in _sceptic_fg["evidence_words"]), _sceptic_fg
# arrow headline tail: relation/source/anchor geometry gives
# distinct skeletons, always naming the extra anchor
from task_engine import _arrow_headline_tail as _tail_fg
from bench import skeleton_of as _skel_fg
_tail_cases_fg = [
    ("water", "cause", "crops", "book-relation", ["shop"],
     "shop", "", ["water"], []),
    ("rain", "cause", "crops", "relation", ["farmers"],
     "", "farmers", ["rain", "crops"], []),
    ("sleep", "cause", "memory", "book-relation", ["students"],
     "", "students", ["sleep"], []),
    ("practice", "requires", "feedback", "relation",
     ["students"], "", "students", ["practice"], []),
    ("fear", "blocked-by", "exam", "book-relation",
     ["student"], "student", "", ["exam"], []),
    ("water", "cause", "waste", "book-relation", ["farming"],
     "farming", "", ["water"], ["waste"]),
]
_tails_fg = [_tail_fg(a, rel, b, src, extra, obj=obj, who=who,
                      domain_forms=dom, relevant=relv)
             for a, rel, b, src, extra, obj, who, dom, relv
             in _tail_cases_fg]
assert len({_skel_fg("x leads to y" + t)
            for t in _tails_fg}) == len(_tails_fg), _tails_fg
assert all("step is where" not in t for t in _tails_fg)
assert all(extra[0] in t for t, (_a, _r, _b, _s, extra,
                                 *_rest)
           in zip(_tails_fg, _tail_cases_fg)), _tails_fg
# imagine direct-step atom + crossing question: scene geometry
# (degrees/fields/scan/common/lived mix) gives distinct frames
from generation import Generator as _Gen_fg
class _FakeStore_fg:
    def __init__(self, weight, lived, degrees, fields):
        self._w, self._lived = weight, lived
        self._degrees, self._fields = degrees, fields
    def edge_weight(self, a, b):
        return {"weight": self._w, "lived": self._lived}
    def degrees(self, names):
        return {n: self._degrees.get(n, 0) for n in names}
    def node(self, name):
        return {"field": self._fields.get(name, "general")}
def _direct_atom_fg(weight, lived, degrees, fields, na, nb,
                    common):
    _gen = _Gen_fg(_FakeStore_fg(weight, lived, degrees, fields))
    _ctx = {"a": "rain", "b": "crops",
            "facts": {"fields": fields, "degrees": degrees},
            "search": {"neighbours_a": na, "neighbours_b": nb,
                       "common": common,
                       "closest_path": ["rain", "crops"]}}
    _atoms = [t for _s, _p, t, _k in _gen._search_atoms(_ctx)
              if "rain" in t and "crops" in t]
    return _atoms[-1]
_direct_fg = [
    _direct_atom_fg(1.6, True, {"rain": 20, "crops": 2},
                    {"rain": "nature", "crops": "life"},
                    9, 2, []),
    _direct_atom_fg(0.1, False, {"rain": 2, "crops": 3},
                    {"rain": "nature", "crops": "nature"},
                    1, 1, []),
    _direct_atom_fg(0.6, True, {"rain": 5, "crops": 6},
                    {"rain": "nature", "crops": "nature"},
                    4, 4, ["water", "fields"]),
    _direct_atom_fg(0.6, False, {"rain": 5, "crops": 6},
                    {"rain": "nature", "crops": "life"},
                    3, 3, []),
]
assert len({_skel_fg(t) for t in _direct_fg}) == \
    len(_direct_fg), _direct_fg
assert not all("nothing around it grounds" in t
               for t in _direct_fg), _direct_fg
print("final gate seats/arrow/imagine geometry OK",
      _tails_fg[0], "|", _direct_fg[0])

# --- night cycle 1B: simulation / theory of mind / curiosity ---
# Episodic simulation recombines lived fragments + need +
# counterfactual branch, labelled simulated not lived; the
# person model changes social output when episodes differ;
# curiosity questions rank by information gain and resolve
# on sense with a belief update. Plus live-rubric defects:
# feelings trajectory frames, hub/none atoms, imagine seed
# anchoring, chain nodes named in text.
import random as _rnd_nb, re as _re_nb
def _fresh_nb():
    _m = Mind(Store(tempfile.mktemp(suffix=".db")))
    _m.offline = True
    return _m
_nb = _fresh_nb()
_nb.observe("Asha said she wants quiet mornings and believes "
            "rain helps her garden grow",
            person="Asha", source="test")
_nb.observe("Asha kept her promise to water the garden when "
            "rain stayed away", person="Asha", source="test")
_nb.observe("children play with wooden blocks and discover "
            "towers fall when bases narrow", source="test")
_nb.observe("the river carries water past fields where "
            "farmers watch rain clouds gather", source="test")
_nb.generator.rng = _rnd_nb.Random(3)
_sim_c = _nb.generator._imagine_cand({}, "play", ["play"],
                                     anchor="river")
_sim = _sim_c["simulation"]
assert _sim["label"] == "simulated" and _sim["lived"] is False
assert len(_sim["fragments"]) >= 2, _sim
assert _sim["need"] == "play" and _sim["need_word"]
assert _sim_c["chain"][0] == "river", _sim_c["chain"]
_ep_words_nb = {}
for _e in _nb.store.recent_episodes(10):
    _ep_words_nb[_e["id"]] = set(_e["words"])
for _f in _sim["fragments"]:
    assert set(_f["words"]) <= _ep_words_nb[_f["episode_id"]], _f
_branch = _sim["counterfactual"]
assert _branch and _branch["in_fragment_episodes"] is False
for _f in _sim["fragments"]:
    assert _branch["word"] not in _ep_words_nb[_f["episode_id"]]
_sim_t = _nb.generator.thought(
    _nb.generator.evaluate(_sim_c, need="play"), need="play")
assert "simulated" in _sim_t["text"].lower(), _sim_t["text"]
assert _sim_t["evidence"].startswith(
    "[simulated, not lived]"), _sim_t["evidence"]
assert _sim_t["simulation"]["label"] == "simulated"
assert not _sim_t["unfaithful"], _sim_t
print("episodic simulation OK", _sim_c["chain"],
      _branch, "|", _sim_t["text"][:120])

def _social_nb(sentence):
    _m = _fresh_nb()
    _m.observe(sentence, person="Asha", source="test")
    _m.observe("Asha kept her promise to water the garden "
               "when rain stayed away",
               person="Asha", source="test")
    _m.generator.rng = _rnd_nb.Random(5)
    _c = _m.generator._social_cand({}, "care")
    _t = _m.generator.thought(
        _m.generator.evaluate(_c, need="care"), need="care")
    return _c, _t
_c1, _t1 = _social_nb(
    "Asha wants quiet mornings and believes rain helps "
    "her garden grow")
_c2, _t2 = _social_nb(
    "Asha wants loud markets and believes prices decide "
    "what farmers sell")
_pm1, _pm2 = _c1["person_model"], _c2["person_model"]
assert _pm1["wants"] and _pm1["beliefs"], _pm1
assert _pm1["wants"][0]["episode_id"] is not None
assert _pm1["provenance_episodes"], _pm1
assert _pm1["wants"] != _pm2["wants"], (_pm1, _pm2)
assert _t1["text"] != _t2["text"], (_t1["text"], _t2["text"])
assert "mornings" in _t1["text"] and "markets" in _t2["text"]
assert _t1["evidence"].startswith("[person model:"), _t1
assert _t1["person_model"]["person"] == "Asha"
print("theory of mind OK", _pm1["wants"], "|", _pm2["wants"])

_cur = _fresh_nb()
_cur.observe("rain helps crops grow in wet fields because "
             "water reaches roots", source="test")
_cur.recent_chains = [["trust", "people"]] * 5
_q_low = _cur._open_question(
    {"text": "What joins trust to people?",
     "chain": ["trust", "people"], "coherence": 0.98},
    ["trust", "people"])
_q_high = _cur._open_question(
    {"text": "What joins rain to crops?",
     "chain": ["rain", "crops"], "coherence": 0.3},
    ["rain", "crops"])
_ranked = _cur._rank_open_questions()
assert _ranked[0]["chain"] == ["rain", "crops"], _ranked
assert _q_high["info_gain"] > _q_low["info_gain"], (
    _q_high, _q_low)
_edge_before = (_cur.store.edge_weight("rain", "crops")
                or {}).get("weight") or 0.0
_seek_before = _cur.homeo.v["seek"]
_res = _cur.observe(
    "rain reached the crops and water soaked the fields",
    source="test")
assert _res["curiosity_resolved"], _res
assert _res["curiosity_resolved"]["hit"] >= 0.99
_edge_after = (_cur.store.edge_weight("rain", "crops")
               or {}).get("weight") or 0.0
assert _edge_after > _edge_before, (_edge_before, _edge_after)
assert _cur.homeo.v["seek"] > _seek_before
_q_done = [q for q in _cur.open_questions
           if q["chain"] == ["rain", "crops"]][0]
assert _q_done["verified"] and _q_done["resolution"][
    "link_delta"] > 0, _q_done
print("curiosity OK gain", _q_high["info_gain"], ">",
      _q_low["info_gain"], "edge", _edge_before, "->",
      _edge_after)

# imagine seed anchors every returned chain
for _i in range(5):
    _im = _nb.imagine(seed="river")
    assert "river" in _im["chain"], _im
print("imagine seed anchor OK")

# chain nodes named in text, own/imagine/wander sample
_bad_nb = 0
for _i in range(30):
    _r = (_nb.own_thought() if _i % 3 == 0 else
          _nb.imagine(seed="river") if _i % 3 == 1
          else _nb.wander())
    if not _r["thought"]:
        continue
    _toks = set(_re_nb.findall(r"[a-z]+",
                               _r["thought"].lower()))
    if any(not set(_re_nb.findall(r"[a-z]+", _w)) <= _toks
           for _w in _r["chain"]):
        _bad_nb += 1
        print("chain missing", _r["chain"], _r["thought"][:160])
assert _bad_nb == 0, _bad_nb
print("chain/text faithfulness OK")

# feelings: no canned trajectory frame, skeleton share low
from homeostasis import Homeostasis as _H_nb, NEEDS as _NEEDS_nb
from bench import skeleton_of as _skel_nb
from collections import Counter as _Counter_nb
_rng_nb = _rnd_nb.Random(11)
_feel_nb = []
for _trial in range(240):
    _h = _H_nb(); _mode = _trial % 6
    for _i in range(_rng_nb.randint(3, 22)):
        _h.tick()
        if _mode == 0:
            _h.adjust(**{_rng_nb.choice(_NEEDS_nb):
                         _rng_nb.uniform(-.07, .07)})
        elif _mode == 1:
            _h.adjust(seek=-.03, care=.01)
        elif _mode == 2:
            _h.adjust(play=.05 if _i % 5 < 3 else -.06)
        elif _mode == 3:
            if _i > 8:
                _h.adjust(care=-.04)
        elif _mode == 4:
            _h.adjust(safety=.04 if _i < 6 else -.05,
                      calm=-.01)
        else:
            for _k in _NEEDS_nb:
                _h.adjust(**{_k: _rng_nb.uniform(-.04, .04)})
    _feel_nb.append(_h.express(
        {"activity": _rng_nb.choice(
            ["explore", "social", "imagine", "reflect"]),
         "focus": _rng_nb.choice(
             ["river", "garden", "exam", "shop"])}))
assert not any("points since" in _t.lower()
               or "moments ago" in _t.lower()
               or "unmoved beside" in _t.lower()
               for _t in _feel_nb)
_sk_nb = _Counter_nb(_skel_nb(_t) for _t in _feel_nb)
_top_share_nb = _sk_nb.most_common(1)[0][1] / len(_feel_nb)
assert _top_share_nb <= 0.08, (_top_share_nb, _sk_nb.most_common(3))
print("feelings trajectory geometry OK top skeleton share",
      round(_top_share_nb, 3), "distinct", len(_sk_nb),
      "/", len(_feel_nb))

# hub/none atoms compose from degree/scan geometry
_gap_texts = []
for _chain, _mat in (
        (["rain", "crops"], ["water", "fields"]),
        (["trust", "people"], ["care", "promise"]),
        (["river", "garden"], ["rain", "water"]),
        (["children", "towers"], ["play", "blocks"])):
    _txt, _cons = _nb.generator.compose_gap(
        _chain, form="question", material=_mat, need="seek")
    _gap_texts.append(_txt)
    assert "a hub of" not in _txt.lower(), _txt
    assert "is none of them" not in _txt.lower(), _txt
    _toks = set(_re_nb.findall(r"[a-z]+", _txt.lower()))
    assert all(_w in _toks for _w in _chain), (_chain, _txt)
print("hub/none geometry OK", _gap_texts[0][:120])

# thought fidelity: chain words are the subject, an off-chain
# companion is company only (one clause, never the centre or
# the close), no None field leaks, neighbour counts are not
# thought sentences
_fid = Mind(Store(tempfile.mktemp(suffix=".db")))
_fid.offline = True
_fs = _fid.store
for _w, _f in (("harbour", "tech"), ("market", "sport"),
               ("garden", "education"), ("school", "education"),
               ("painting", "art")):
    _fs.add_node(_w, _f)
for _w in ("canvas", "colour", "brush", "gallery", "sketch",
           "portrait", "landscape", "artist"):
    _fs.add_node(_w, "art"); _fs.link("painting", _w, 0.5)
_fs.link("painting", "harbour", 0.48)
for _w in ("teacher", "student", "classroom", "lesson", "exam",
           "book", "pupil", "desk", "chalk", "bell", "yard",
           "gate"):
    _fs.add_node(_w, "education"); _fs.link("school", _w, 0.6)
for _w in ("boat", "dock", "tide", "anchor", "sail"):
    _fs.add_node(_w, "tech"); _fs.link("harbour", _w, 0.5)
_chain_fid = ["harbour", "market", "garden", "school"]
_ep_fid = {"id": 7, "source": "test",
           "text": "painting hung beside the harbour wall",
           "words": ["painting", "harbour"]}
for _form in ("question", "cause", "plan", "analogy",
              "warning"):
    for _ep in (None, _ep_fid):
        _txt, _cons = _fid.generator.compose_gap(
            _chain_fid, form=_form, material=["painting"],
            silent=True, need="seek", episode=_ep)
        assert "None" not in _txt and "None" not in _cons, \
            (_form, _txt, _cons)
        assert "neighbours scanned" not in _txt, _txt
        assert "support " not in _txt.split("painting")[-1] \
            or "lived support" in _txt, _txt
        _toks = _re_nb.findall(r"[a-z]+", _txt.lower())
        # companion never outnumbers the chain it accompanies
        assert _toks.count("painting") <= sum(
            _toks.count(_w) for _w in _chain_fid), _txt
        # headline sentence is about chain words, not painting
        assert "painting" not in _txt.split(".")[0].lower() \
            .split(";")[0].split(", yet")[0], _txt
# NULL stored field on a route word reads as general ground
_fs.add_node("river", "nature"); _fs.add_node("bridge")
_fs.add_node("village", "life")
_fs.db.execute(
    "UPDATE nodes SET field=NULL WHERE name='bridge'")
_fs.db.commit()
_fs.link("river", "bridge", 0.7); _fs.link("bridge", "village", 0.7)
for _need in ("seek", "play", "care", "safety", "calm"):
    _t = _fid.generator.thought(
        {"chain": ["river", "village"], "method": "walk",
         "coherence": 0.7, "groundedness": 0.6,
         "novelty": 0.5, "score": 0.6}, need=_need)
    assert "None" not in _t["text"], _t["text"]
    assert "None" not in str(_t.get("consequence")), _t
print("thought fidelity OK")

# stats-speak purge: measurements leave a thought sentence
# only as the felt band / company width they fall in; the
# number itself stays in evidence fields. Quoted lived
# wording and small concrete counts are never rewritten.
from generation import verbalize_stats as _verb
_stats_cases = [
    ("mayor carries 26 neighbours and none reaches waste",
     "crowded company"),
    ("chip is a hub here (30 neighbours), and chaos holds "
     "to chip at 1.77, between rain and waste",
     "firm, between rain and waste"),
    ("area--covers, saturated, support 11, firm",
     "deep support"),
    ("pretend (life, support 9) beside closure "
     "(business, support 2)", "(repeated support)"),
    ("shop has 23 visits behind it, market only 5.",
     "market only a few."),
    ("repeated visits against 5", "against some company"),
    ("3 lived supports behind the step",
     "repeated lived support"),
    ("bakery and cake cross business into life (firm at "
     "1.57, read-only)", "(firm, read-only)"),
    ("the step holds (firm at 19.54, saturated)",
     "(very strong)"),
    ("steps 9.78 and 9.79", "steps, both very strong"),
    ("curiosity keeps returning (8 recent thoughts) and "
     "love keeps returning 13 times lately", "often"),
    ("inside life, bakery (12 neighbours) and bread (3) "
     "share no route", "wide company"),
    ("coherence 0.85 runs far ahead of groundedness 0.42",
     "coherence, past even,"),
    ("the scan found 1 neighbours, around rain only 0",
     "a single neighbour"),
    ("pretend (life, crowded company) and closure "
     "(business, 31) face each other",
     "(crowded company)"),
    ("leaf is nearly a leaf in life (2 neighbours) facing "
     "hub in business with 31; what would leaf need",
     "with crowded company;"),
]
for _raw, _want in _stats_cases:
    _out = _verb(_raw)
    assert _want in _out, (_raw, _out)
    assert not _re_nb.search(r"\d+\.\d+", _out), _out
    assert not _re_nb.search(r"\b\d+ neighbours\b", _out), _out
# band direction is preserved, not flattened
assert "barely there" in _verb("the step registers 0.12")
assert "very strong" in _verb("the step registers 9.54")
assert "thin company" in _verb("bread carries 2 neighbours")
assert "crowded company" in _verb(
    "bread carries 26 neighbours")
# quoted lived text and concrete counts survive verbatim
assert _verb("she said '3 children waited 2 hours' beside "
             "the gate (firm at 1.57)") == (
    "she said '3 children waited 2 hours' beside "
    "the gate (firm)")
assert "2 shared neighbours" in _verb(
    "the step stands beside 2 shared neighbours")
assert "three steps" in _verb(
    "none of them reaches waste within three steps")
# emitted thoughts carry no measurement numbers outside
# quotes (sampled over the fidelity mind's own routes)
for _need in ("seek", "play", "care", "safety", "calm"):
    _t = _fid.generator.thought(
        {"chain": ["river", "village"], "method": "walk",
         "coherence": 0.7, "groundedness": 0.6,
         "novelty": 0.5, "score": 0.6}, need=_need)
    _plain = _re_nb.sub(r"'[^']*'", "", _t["text"])
    assert not _re_nb.search(r"\d+\.\d+", _plain), _t["text"]
    assert not _re_nb.search(r"\b\d+ neighbours\b",
                             _plain), _t["text"]
print("stats-speak verbalisation OK")

# jargon purge: internal graph metadata (top weight band,
# degree asymmetry, stored field labels) never leaks into
# emitted thought text, across unlike seeds and needs.
# Quoted lived wording is exempt and stays verbatim.
_jargon_re = _re_nb.compile(
    r"\bsaturated\b|\bhub beside\b|"
    r"\((?:tech|cyber|business|people|mind|life|nature|"
    r"health|feelings|science|general|sport|art|education|"
    r"world|chunk|coined)(?:,|\))", _re_nb.I)
assert not _jargon_re.search(_verb(
    "Shop carries customers (saturated), and bakery is a "
    "kind of shop (shop is a hub beside bakery), and "
    "evening (business), bread (business), waste (nature) "
    "run together between bakery and customers."))
for _w, _f in (("shop", "business"), ("bakery", "business"),
               ("customers", "business"),
               ("evening", "business"), ("bread", "business"),
               ("waste", "nature"), ("rain", "nature"),
               ("crops", "nature"), ("water", "nature"),
               ("code", "tech"), ("bug", "tech"),
               ("test", "tech"), ("mother", "people"),
               ("child", "people"), ("home", "life")):
    _fs.add_node(_w, _f)
for _i in range(14):
    _fs.add_node(f"stall{_i}", "business")
    _fs.link("shop", f"stall{_i}", 0.6)
_fs.link("shop", "customers", 3.1)
_fs.link("bakery", "shop", 2.6)
_fs.link("bakery", "evening", 0.7)
_fs.link("evening", "bread", 0.7)
_fs.link("bread", "waste", 0.7)
_fs.link("waste", "customers", 0.7)
_fs.link("rain", "water", 2.8); _fs.link("water", "crops", 0.6)
_fs.link("code", "bug", 2.9); _fs.link("bug", "test", 0.6)
_fs.link("mother", "child", 2.7); _fs.link("child", "home", 0.6)
_jargon_texts = []
for _chain in (["bakery", "evening", "bread", "waste",
                "customers"],
               ["shop", "customers"], ["rain", "crops"],
               ["code", "test"], ["mother", "home"],
               ["harbour", "school"]):
    for _need in ("seek", "play", "care", "safety", "calm"):
        _t = _fid.generator.thought(
            {"chain": _chain, "method": "walk",
             "coherence": 0.7, "groundedness": 0.6,
             "novelty": 0.5, "score": 0.6}, need=_need)
        _jargon_texts.append(_t["text"])
        _jargon_texts.append(str(_t.get("consequence") or ""))
    for _form in ("question", "cause", "plan", "analogy",
                  "warning"):
        _txt, _cons = _fid.generator.compose_gap(
            _chain, form=_form, material=["painting"],
            silent=True, need="seek")
        _jargon_texts += [_txt, str(_cons or "")]
    # the chain-naming repair clause is emitted text too
    _jargon_texts.append(_fid.generator.ensure_chain_named(
        _chain[0] + " meets " + _chain[-1] + ".", _chain))
for _txt in _jargon_texts:
    _plain = _re_nb.sub(r"'[^']*'", "", _txt)
    assert not _jargon_re.search(_plain), _txt
print("jargon-free emitted thoughts OK", len(_jargon_texts))
print("night cycle 1B OK")
# --- night cycle 1 creativity: bisociation scoring, remote
# search, incubation, constraint completeness, false-done gate
import deep_mind as _dm_nc
from task_engine import (_negated_terms as _neg_nc,
                         _mechanism_named as _mech_nc,
                         _calibrated_confidence as _cal_nc,
                         _idea_anchor_gate as _gate_nc)
# constraint extraction completeness
assert "offline only" in _dm_nc.constraint_phrases(
    "explain physics to blind students, offline only")
assert any("blind" in c for c in _dm_nc.constraint_phrases(
    "explain physics to blind students in a library"))
assert "shy quiet child" in _dm_nc.constraint_phrases(
    "birthday for a shy quiet child without loud music")
assert "without discounts and paid ads" in \
    _dm_nc.constraint_phrases(
        "grow channel without discounts and paid ads")
assert "in thirty minutes a week" in \
    _dm_nc.constraint_phrases(
        "teach chess in thirty minutes a week")
assert _dm_nc.constraint_kind("offline") == "access"
assert _dm_nc.constraint_kind("shy children") == "audience"
# negated means: lack is not a ban, hyphenated noun is not a
# negation, transactional gerund bans its object, coordinated
# modifier bans the noun
assert _neg_nc("plumbers get no repeat customers") == []
assert "show" not in _neg_nc("reduce no-shows without phone calls")
assert _neg_nc("library without buying new books") == ["book"]
assert set(_neg_nc("without discounts and paid ads")) == \
    {"discount", "ads"}
# creativity product: distant mechanism > same-field mechanism
# > distant field prior; forbidden endpoint respects nothing
_root_nc = {"object": "shop", "constraints": ["low budget"],
            "constraints_inferred": False,
            "real_need_underneath": "security"}
_arrow_nc = [{"a": "fence", "rel": "opposite", "b": "goats",
              "evidence": "lived"}]
_c_far = _dm_nc._creativity(
    {"word": "fence", "field": "nature"}, _arrow_nc, [],
    ["shop"], _root_nc, task_fields={"business"})
_c_same = _dm_nc._creativity(
    {"word": "fence", "field": "business"}, _arrow_nc, [],
    ["shop"], _root_nc, task_fields={"business"})
_c_prior = _dm_nc._creativity(
    {"word": "fence", "field": "nature"}, [], [],
    ["shop"], _root_nc, task_fields={"business"})
_c_banned = _dm_nc._creativity(
    {"word": "fence", "field": "nature"}, _arrow_nc, [],
    ["shop"], _root_nc, task_fields={"business"},
    negated=["goats"])
assert _c_far["product"] > _c_same["product"] > 0, _c_far
assert _c_far["product"] > _c_prior["product"], _c_prior
assert _c_banned["constraint_respect"] == 0.0, _c_banned
# incubation: no resurface without intervening work or in the
# same context; resurface recomposed in a changed context
_def_nc = [{"word": "fence", "field": "nature",
            "arrow": ["fence", "opposite", "goats"],
            "source": "relation", "product": 0.7,
            "domain": ["library", "teenager"],
            "born_tick": 1}]
_root2_nc = {"object": "bread", "constraints": ["low budget"],
             "constraints_inferred": False,
             "real_need_underneath": "security"}
assert _dm_nc.incubated_skeleton(
    _def_nc, ["bakery", "bread", "waste"], _root2_nc,
    tick=2, task_fields={"business"}) is None
assert _dm_nc.incubated_skeleton(
    _def_nc, ["library", "teenager", "reading"],
    {**_root2_nc, "object": "library"}, tick=9,
    task_fields={"education"}) is None
_inc_nc = _dm_nc.incubated_skeleton(
    _def_nc, ["bakery", "bread", "waste"], _root2_nc,
    tick=9, task_fields={"business"})
assert _inc_nc and _inc_nc["incubated"]["waited"] == 8
assert "fence --opposite--> goats" in _inc_nc["mechanism"]
assert "low budget" in _inc_nc["mechanism"]
assert "library" not in _inc_nc["core_concept"]
# false-done gate: mechanism + every wall named, or not done
assert not _mech_nc("stage love beside shop for people")
assert _mech_nc("fence --opposite--> goats beside shop")
_ok_nc, _miss_nc = _gate_nc(
    "stage trust beside physics students in library",
    "explain physics to blind students offline",
    ["physics", "blind", "student", "library"],
    {"object": "physics",
     "constraints": ["offline", "blind students"],
     "constraints_inferred": False})
assert not _ok_nc and _miss_nc, _miss_nc
# calibration: done above abstention only when named
assert _cal_nc({"evidence": 2.0, "known_ratio": 1.0},
               "done", False, named=False) < \
    _cal_nc({"evidence": 2.0, "known_ratio": 1.0},
            "low_confidence", False)
assert _cal_nc({"evidence": 0.0, "known_ratio": 1.0},
               "done", True, named=True) >= 0.42
# end to end: seeded distant lived structure answers unseen
# tasks with cross-field mechanism skeletons, no false done
_m_nc = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_m_nc, "offline", True)
for _ep_nc in (
        "rain helps garden soil stay wet because water "
        "reaches roots",
        "a fence prevents goats entering the vegetable "
        "garden",
        "practice improves guitar rhythm because fingers "
        "learn timing",
        "a sponge absorbs water and releases it when "
        "squeezed"):
    _m_nc.observe(_ep_nc, source="lived")
_done_nc = 0
for _t_nc in (
        "a bakery wastes bread every evening, how to cut "
        "waste with low budget",
        "explain physics to blind students in a library "
        "with no internet, offline only",
        "build a rate limiter for our api that works "
        "offline",
        "accept UPI payments in a small shop without "
        "internet"):
    _r_nc = think_task_fast(_m_nc, "test", _t_nc)
    if _r_nc["status"] == "done":
        _done_nc += 1
        assert _mech_nc(_r_nc["new_idea"]), _r_nc["new_idea"]
        assert _r_nc["confidence"] >= 0.42
    _sk_nc = _r_nc["inner_state"]["idea_skeletons"]
    assert any((s.get("creativity") or {}).get(
        "product", 0) >= 0.08 for s in _sk_nc), _sk_nc
assert _done_nc >= 3, _done_nc
print("night cycle 1 creativity OK done", _done_nc)

# night cycle 2B: analogy transfer + many hypotheses +
# stored-task leakage / constraint completeness gates
import deep_mind as _dm2
from task_engine import _negated_terms as _neg2
assert "cannot deliver" in _dm2.constraint_phrases(
    "bakery cannot deliver and cannot offer discounts")
assert any("crowds" in c for c in _dm2.constraint_phrases(
    "birthday for a child who hates crowds and loud noise"))
assert "no cctv" in _dm2.constraint_phrases(
    "shop theft with no CCTV and one staff member")
assert {"deliver", "delivery", "discount", "cctv"} <= set(
    _neg2("cannot deliver, cannot offer discounts, no CCTV"))
assert _dm2.is_internal_episode(
    "Fourth JagMind attempt at the task failed",
    "agent-report")
assert _dm2.is_internal_episode(
    "how can a bakery sell more bread", "agent-task")
assert not _dm2.is_internal_episode(
    "customers return because trust was kept", "agent-task")
assert not _dm2.is_internal_episode(
    "regulars returned because trust was kept",
    "agent-report")
_m2 = Mind(Store(tempfile.mktemp(suffix=".db")))
setattr(_m2, "offline", True)
for _ep2 in ("rain helps crops grow because water "
             "reaches fields",
             "customers like warm tea in a small shop "
             "near home",
             "trust grows when people keep promises so "
             "friends feel safe",
             "irrigation helps farmers because water "
             "reaches crops"):
    _m2.observe(_ep2, source="lived")
_m2.observe("Fourth JagMind attempt at the bakery task "
            "failed because customers stopped coming",
            source="agent-report")
_r2 = think_task_fast(
    _m2, "test",
    "how can a small tea shop keep regular customers "
    "returning through winter")
assert "jagmind attempt" not in str(_r2).lower(), _r2
if _r2["status"] == "done":
    _methods2 = [h["method"] for h in _r2["hypotheses"]]
    assert len(_methods2) == len(set(_methods2)), _methods2
    assert all(h["mechanism"] and h["constraint"]
               and h["score"] == round(
                   h["novelty"] * h["groundedness"], 4)
               for h in _r2["hypotheses"]), _r2["hypotheses"]
    assert [h["score"] for h in _r2["hypotheses"]] == \
        sorted((h["score"] for h in _r2["hypotheses"]),
               reverse=True)
    _ana2 = [s for s in _r2["inner_state"]["idea_skeletons"]
             if s["method"] == "analogy-transfer"]
    if _ana2:
        assert _ana2[0]["analogy"]["correspondences"]
        assert _ana2[0]["analogy"]["broken"]
    assert _r2["inner_state"]["counter_evidence"], _r2
print("night cycle 2B analogy OK", _r2["status"],
      [h["method"] for h in _r2["hypotheses"]])


# --- night cycle 2A: metacognition, habit vs goal, WM slate ---
# Monitoring estimates uncertainty + feeling of knowing per
# candidate; control switches strategy on those readings.
# Habit is context-keyed cached success; a context change
# devalues it and the goal-directed bid overrides. The
# working-memory slate holds chunks, not candidates:
# related associates chunk, strangers each take a slot.
import tempfile as _tf2
_mc = Mind(Store(_tf2.mktemp(suffix=".db"))); _mc.offline = True
_mc.observe("people talk and trust grows with care", source="test")
_mc.observe("rain helps crops grow in fields", source="test")
def _cand2(chain, coh, ground, fcoh=1.0, method="recall",
           score=0.6, ep=None, repeat=0.0, rival=0.0):
    c = {"chain": chain, "coherence": coh,
         "groundedness": ground, "field_coherence": fcoh,
         "method": method, "score": score, "_bid": score,
         "repeat_similarity": repeat, "_rival_score": rival}
    if ep:
        c["episode"] = {"text": ep}
    return c
_sure = _mc._metacognitive_control(
    [_cand2(["people", "trust", "care"], 0.95, 0.95)])
assert _sure["strategy"] == "proceed", _sure
# feeling of knowing over weak grounding: search, don't claim
_fok = _mc._metacognitive_control(
    [_cand2(["people", "trust", "care"], 0.45, 0.2,
            ep="people talk and trust grows with care")])
assert _fok["strategy"] == "search_more", _fok
assert _fok["fok_gap"] >= 0.15, _fok
# same slate under high cognitive load: search is priced
# out, control asks instead -- load moves the strategy
_fok_loaded = _mc._metacognitive_control(
    [_cand2(["people", "trust", "care"], 0.45, 0.2,
            ep="people talk and trust grows with care")],
    load={"load": 0.85, "capacity_chunks": 3})
assert _fok_loaded["strategy"] == "ask_curiosity", _fok_loaded
# high uncertainty, partly familiar cue: ask about weak link
_ask = _mc._metacognitive_control(
    [_cand2(["people", "trust", "care"], 0.15, 0.1, fcoh=0.2,
            method="never-tried", repeat=1.0, rival=1.0)])
assert _ask["strategy"] == "ask_curiosity", _ask
# nothing feels stored: abstain, never confabulate
_abs = _mc._metacognitive_control(
    [_cand2(["zxqw", "fnord", "blorp"], 0.2, 0.05, fcoh=0.2,
            method="walk")])
assert _abs["strategy"] == "abstain", _abs
assert _abs["feeling_of_knowing"] < 0.35, _abs
# a sure candidate anywhere in the slate is proceeded with
_mixed = _mc._metacognitive_control([
    _cand2(["zxqw", "fnord"], 0.2, 0.05, fcoh=0.2,
           method="walk", score=0.9),
    _cand2(["people", "trust", "care"], 0.95, 0.95,
           score=0.8)])
assert _mixed["strategy"] == "proceed" \
    and _mixed["trusted"] == 1, _mixed
# habit: repeated success in one context, devalued outside it
_ctx_home = _mc._context_tokens(
    "care", ["people", "trust", "care", "love"])
for _ in range(10):
    _mc._record_method("recall", 0.9, context=_ctx_home)
_h_home = _mc.habit_strength("recall", _ctx_home)
_h_away = _mc.habit_strength(
    "recall", _mc._context_tokens("seek",
                                  ["rain", "crops", "fields"]))
assert _h_home["strength"] > 0.5 \
    and _h_home["context_match"] == 1.0, _h_home
assert _h_away["strength"] == 0.0 \
    and _h_away["reliability"] == 0.0, _h_away
_mc.homeo.v = dict(_mc.homeo.BASE)  # settled: no goal press
_bias_home, _arb_home = _mc.habit_goal_bias(
    "care", ["people", "trust"])
assert _bias_home.get("recall", 0) > 0.1, _bias_home
assert _arb_home["methods"]["recall"]["controller"] == "habit", \
    _arb_home
_mc.homeo.v["seek"] = 0.05  # goal presses, context changed
_bias_away, _arb_away = _mc.habit_goal_bias(
    "seek", ["rain", "crops", "fields"])
assert _bias_away.get("recall", 0) < _bias_home["recall"], \
    (_bias_home, _bias_away)
assert _bias_away.get("blend", 0) \
    > _bias_away.get("recall", 0), _bias_away
assert _arb_away["methods"]["blend"]["controller"] == "goal", \
    _arb_away
# working memory: capacity is chunks; chunking changes slate
_unrel = [_cand2([a, b], 0.8, 0.8) for a, b in [
    ("zxqa", "zxqb"), ("zxqc", "zxqd"), ("zxqe", "zxqf"),
    ("zxqg", "zxqh"), ("zxqi", "zxqj"), ("zxqk", "zxql"),
    ("zxqm", "zxqn"), ("zxqo", "zxqp")]]
_slate_u, _info_u = _mc.generator.focus_slate(
    [dict(c) for c in _unrel], capacity=4)
assert len(_slate_u) == 4 and _info_u["dropped"] == 4 \
    and _info_u["chunks_used"] == 4, _info_u
_rel = [_cand2(["trust", x], 0.8, 0.8) for x in
        ["care", "love", "talk", "people", "prices", "shop",
         "friend", "listen"]]
_slate_r, _info_r = _mc.generator.focus_slate(
    [dict(c) for c in _rel], capacity=4)
assert len(_slate_r) == 8 and _info_r["chunks_used"] <= 3, \
    _info_r
_slate_3, _info_3 = _mc.generator.focus_slate(
    [dict(c) for c in _unrel], capacity=3)
assert len(_slate_3) == 3, _info_3
# cognitive load sizes capacity inside Cowan's 3-5 range
_mc.homeo.v = dict(_mc.homeo.BASE)
_load_low = _mc.homeo.cognitive_load()
assert _load_low["capacity_chunks"] == 5, _load_low
_mc.homeo.v.update({"safety": 0.05, "calm": 0.05,
                    "seek": 0.05, "care": 0.05, "play": 0.05})
_load_high = _mc.homeo.cognitive_load()
assert _load_high["load"] > _load_low["load"] \
    and _load_high["capacity_chunks"] == 3, _load_high
# integration: every tick logs a control decision, holds a
# bounded slate, and carries the monitor reading on the
# thought; lived material proceeds, seed-only material
# searches or asks instead of claiming at full confidence
_mc2 = Mind(Store(_tf2.mktemp(suffix=".db"))); _mc2.offline = True
for _t in ["rain helps crops grow in fields",
           "people talk and trust grows with care",
           "practice improves memory and confidence"]:
    _mc2.observe(_t, source="test")
_strats = []
for _ in range(6):
    _r = _mc2.tick()
    _d = _r["metacognition"]["decision"]
    _strats.append(_d["strategy"])
    _wm = _r["metacognition"]["waves"][0]["working_memory"]
    assert _wm["held"] <= _wm["capacity_chunks"] * 3, _wm
    assert 3 <= _wm["capacity_chunks"] <= 5, _wm
    assert (_r["thought"] or {}).get("metacognition"), _r
assert "proceed" in _strats, _strats
assert len(_mc2.metacognition_log) == 6, _mc2.metacognition_log
assert _mc2.status()["cognitive_load"]["capacity_chunks"] \
    in (3, 4, 5)
print("night cycle 2A metacognition OK", _strats,
      _h_home, _info_u["held"], _info_r["held"])

# --- echo gate: a past request is never evidence ---
# Live defect: the village-shop task returned its own earlier
# agent-task fact ("shop --property--> customers (from: <the
# whole task>)") as the strongest case, headlined the task
# text as new_idea, and confidence rose on every repeat.
# Cases/synthesis/candidates/calibration/perspectives must all
# skip request sources, and a fact restating the task is
# givens, not a solution. Lived material still headlines and
# repeat confidence stays flat.
_echo_task = ("A village shop has few customers in the "
              "evening. How can the owner bring people in "
              "without spending much money?")
_me = Mind(Store(tempfile.mktemp(suffix=".db")))
_me.offline = True
_re1 = think_task_fast(_me, "test", _echo_task)
_re2 = think_task_fast(_me, "test", _echo_task)
for _re in (_re1, _re2):
    assert not any(str(c.get("source") or "").startswith(
        ("agent-task", "agent-ask"))
        for c in _re["inner_state"]["evidence"]["cases"]), _re
    assert "few customers in the evening" not in \
        (_re["new_idea"] or ""), _re["new_idea"]
    assert all("few customers in the evening" not in c
               for c in _re["candidates"]), _re["candidates"]
    assert "agent-task" not in \
        _re["new_idea_provenance"]["sources"], _re
assert _re2["confidence"] <= _re1["confidence"] + 0.01, \
    (_re1["confidence"], _re2["confidence"])
_me.observe("regular customers return to the village shop "
            "every evening because the owner remembers "
            "their names and keeps a bench outside for "
            "people to sit and talk", source="lived")
_re3 = think_task_fast(_me, "test", _echo_task)
_re4 = think_task_fast(_me, "test", _echo_task)
assert _re3["status"] == "done" and _re3["new_idea"], _re3
assert "bench" in _re3["new_idea"], _re3["new_idea"]
assert abs(_re4["confidence"] - _re3["confidence"]) < 0.01, \
    (_re3["confidence"], _re4["confidence"])
# open questions are whole clauses, never severed mid-word,
# and pre-fix 200-char rows are repaired on rank
_me.open_questions = [{
    "question": ("whether the village shop business "
                 "keeps growing through the evening "
                 "market hours beside the main road "
                 "while customers drift toward the "
                 "brighter stalls where the evening "
                 "crowd gathers after work and school "
                 "hours end near the busine"),
    "chain": ["shop"], "prediction": ["customers"],
    "opened_tick": 1, "verified": False, "info_gain": 0.5}]
assert len(_me.open_questions[0]["question"]) >= 200
_me._rank_open_questions()
assert not _me.open_questions[0]["question"].endswith(
    "busine"), _me.open_questions
print("echo gate + open-question clause OK",
      _re1["confidence"], _re2["confidence"],
      _re3["confidence"])

# task honesty (live clinic defect): instruction words never
# anchor, co-occurrence never mints a stated relation, and a
# garbled idea on weak grounding abstains instead of done --
# while a clean grounded task still answers done
from meaning import INSTRUCTION_WORDS as _INSTR_T
assert not _req_rels(
    "give one concrete idea to reduce missed appointments")
_clinic_t = ("A small clinic loses patients because "
             "appointments are forgotten. Give one concrete "
             "idea to reduce missed appointments without "
             "spending much money.")
assert _req_rels(_clinic_t) == {
    ("appointments", "cause", "clinic")}, _req_rels(_clinic_t)
_mh = Mind(Store(tempfile.mktemp(suffix=".db")))
_mh.offline = True
for _s in ("reminders help students remember homework "
           "before class",
           "teachers trust students who finish homework "
           "on time",
           "a daily reminder note helps memory and trust "
           "grows"):
    _mh.observe(_s, source="test-honesty")
_rh = think_task_fast(_mh, "test", _clinic_t)
assert _rh["status"] == "low_confidence", _rh
assert "honesty" in (_rh["low_confidence_reason"] or ""), _rh
assert not _rh["new_idea"] and not _rh["candidates"], _rh
assert _rh["focus_word"] in ("clinic", "patient",
                             "appointment"), _rh
assert not (set(_rh["sentence_chain"]) & _INSTR_T), _rh
# asker-stated rows are never corroborated
_mh.store.add_relations([("clinic", "opposite", "patients",
                          "request:" + _clinic_t)])
_req_rows = [r for r in _mh.store.relations_for(
    ["clinic", "patients"], 20)
    if r.get("source") == "request"]
assert _req_rows and not any(
    r.get("corroborated") for r in _req_rows), _req_rows
# clean grounded task: still done, no over-abstention
_mc = Mind(Store(tempfile.mktemp(suffix=".db")))
_mc.offline = True
for _s in ("reminders help students remember homework "
           "before class",
           "teachers trust students who finish homework "
           "on time",
           "a daily reminder note helps memory and trust "
           "grows"):
    _mc.observe(_s, source="test-honesty")
_rc = think_task_fast(
    _mc, "test",
    "students forget homework and teachers lose trust "
    "because reminders come too late. How can a school "
    "help students remember homework?")
assert _rc["status"] == "done" and _rc["new_idea"], _rc
print("task honesty clinic/clean OK",
      _rh["low_confidence_reason"][:80], "|",
      _rc["status"], _rc["confidence"])

# agent-as-language-sense contract (2026-12-26, amended
# 2026-12-30): a small internal LLM is language sense only
# behind JagMind gates, degraded honestly when unconfigured;
# calling agent lends verbalize/propose/critic/report power.
# Contract must ride every task response and the protocol.
from task_engine import (agent_power_contract as _apc,
                         language_sense_task_text as _lstt)
_ap = _rc["agent_power"]
# contract text identical everywhere; Phase D+E adds the
# per-task dispatches list inside agent_power (research/
# experiment work for the calling agent to execute)
assert {k: v for k, v in _ap.items()
        if k != "dispatches"} == _apc(), _ap
assert _ap["server_llm"] is False, _ap  # no key in tests
assert _ap["internal_llm"]["degraded"] is True, _ap
assert isinstance(_ap.get("dispatches"), list), _ap
for _k in ("verbalize_first", "propose", "critic",
           "low_confidence", "report", "translate",
           "dispatch"):
    assert _ap[_k], (_k, _ap)
_lst = _rc["language_sense_task"]
for _phrase in ("VERBALIZE FIRST", "mind is author",
                "constraint wall", "fact_ids/memory",
                "CRITIC separate pass", "template/generic",
                "sceptic objection", "LOW_CONFIDENCE",
                "never rescue an abstention", "/agent/report",
                "English in, user language out",
                "internal LLM may also propose behind its"):
    assert _phrase in _lst, (_phrase, _lst)
assert "LOW_CONFIDENCE: weak" in _lstt("weak retrieval")
_api_src = open("api.py").read()
_te_src = open("task_engine.py").read()
for _phrase in ("agent_power", "VERBALIZE FIRST",
                "small LLM lives inside",
                "never rescue an abstention"):
    assert _phrase in _api_src, _phrase
# env names live in the senses adapter only; the key itself
# is never in code, and no ungated LLM loop may exist
_senses_src = open("senses.py").read()
assert "JAGMIND_LLM_API_KEY" in _senses_src
assert "run_llm_loop" not in _te_src
_readme = open("README.md").read()
assert "small LLM" in _readme and "degraded" in _readme
print("agent power contract OK", sorted(_ap))

# cross-task leakage + constraint truncation (live 2026-12-26):
# a tea-stall task's asker-stated queue --cause--> tea headed
# the next hospital task's hypotheses at groundedness 0.98 and
# mapped tea onto the hospital, through the one shared word
# "queue"; the hypothesis constraint was clipped to
# "inside 'without building new". Foreign request arrows are
# not grounded evidence here; same-domain/lived/book arrows
# and the full stated wall survive.
import deep_mind as _dm_leak
_tea_task = ("How can a tea stall grow? Tea sells quickly "
             "because the queue keeps moving at the stall "
             "without hiring extra staff")
_hosp_task = ("Invent a low-cost way for hospital attendants "
              "who sleep on the floor to know their turn in "
              "the queue without building new rooms")
_req_arrow = {"a": "queue", "rel": "cause", "b": "tea",
              "evidence": "request:" + _tea_task}
assert _dm_leak.foreign_request_arrow(
    _req_arrow, _hosp_task,
    ["hospital", "attendant", "sleep", "floor", "turn",
     "queue", "room"])
assert not _dm_leak.foreign_request_arrow(
    _req_arrow, "how can a tea stall keep regular customers",
    ["tea", "stall", "regular", "customers"])
assert not _dm_leak.foreign_request_arrow(
    {**_req_arrow, "evidence": _tea_task}, _hosp_task,
    ["hospital", "queue"])  # lived arrow: analogy may transfer
assert _dm_leak.constraint_phrases(_hosp_task) == [
    "without building new rooms"]
assert _dm_leak.constraint_phrases(
    "without building any new rooms for attendants, how "
    "can they rest") == [
    "without building any new rooms for attendants"]
assert _dm_leak.constraint_phrases(
    "grow without building new rooms and hiring extra "
    "staff") == [
    "without building new rooms and hiring extra staff"]
assert _dm_leak.constraint_phrases(
    "without discounts grow sales online") == [
    "without discounts"]
_ml = Mind(Store(tempfile.mktemp(suffix=".db")))
_ml.offline = True
for _s in ("hospital attendants wait in the queue and sleep "
           "on the floor near patients",
           "attendants in a hospital queue need to know "
           "their turn while they rest",
           "patients and attendants trust a hospital when "
           "the queue turn is clear",
           "a clear turn signal helps attendants rest "
           "without losing their place in the queue",
           "customers at the tea stall join the queue for "
           "warm tea",
           "the tea stall queue moves when customers pay "
           "quickly",
           "regular customers return to the tea stall and "
           "wait in the queue"):
    _ml.observe(_s, source="test-leak")
think_task_fast(_ml, "test", _tea_task)
_rl = think_task_fast(_ml, "test", _hosp_task)
assert _rl["status"] == "done", _rl
assert _rl["hypotheses"], _rl
assert all("tea" not in h["mechanism"]
           for h in _rl["hypotheses"]), _rl["hypotheses"]
assert all("tea" not in c for c in _rl["candidates"]), \
    _rl["candidates"]
assert all("tea" not in (s.get("core_concept") or "")
           and "tea" not in (s.get("mechanism") or "")
           for s in _rl["inner_state"]["idea_skeletons"]), \
    _rl["inner_state"]["idea_skeletons"]
assert all(h["constraint"] ==
           "inside 'without building new rooms' (resource)"
           for h in _rl["hypotheses"]), _rl["hypotheses"]
print("cross-task leakage + full wall OK",
      [(h["method"], h["mechanism"], h["score"])
       for h in _rl["hypotheses"][:2]])
# --- headline goal/constraint faithfulness (live 2026-12-26):
# a queue-turn ask headlined a sleep mechanism under a
# fragment opener ("Hospital attendants who is the seat it
# has to serve"), and a no-electricity library ask
# headlined "school lit beside library" with a garbled
# second candidate splicing the wall into verb slots
# ("owning past no electricity to", idle capacity near
# 'design'). Goal nouns, wall families and splices are
# gated generally; grounded material still answers done.
from task_engine import (_goal_terms as _goal_hl,
                         _wall_contradiction as _wall_hl,
                         _garbled_candidate as _garble_hl,
                         _candidate_clean as _clean_hl,
                         _idea_anchor_gate as _gate_hl)
import deep_mind as _dm_hl
_task_q_hl = ("Invent a low-cost way for hospital "
              "attendants who sleep on the floor to know "
              "their turn in the queue without building "
              "new rooms")
_task_l_hl = ("Design a way for a village library with "
              "no electricity to lend books after dark")
assert _goal_hl(_task_q_hl) == ["turn", "queue"]
assert _goal_hl(_task_l_hl) == ["book", "dark"]
assert _dm_hl.constraint_phrases(_task_l_hl) == \
    ["no electricity"]
assert _wall_hl("school lit beside library",
                _task_l_hl) == ["lit"]
assert _wall_hl("install electric lights at the library",
                _task_l_hl)
assert not _wall_hl(
    "lend books after dark without electricity",
    _task_l_hl)
assert _wall_hl("build a new hall for attendants",
                _task_q_hl)
assert not _wall_hl(
    "know their turn in the queue without building "
    "new rooms", _task_q_hl)
assert _garble_hl(
    "Check 'owning past no electricity to' before "
    "committing: name idle capacity near 'design', "
    "'village', 'library' and 'book' before spending "
    "past no electricity to;", _task_l_hl)
assert _garble_hl(
    "Hospital attendants who is the seat it has to "
    "serve. Secure sleep first.", _task_q_hl)
def _gate_live_hl(task, headline):
    _w = [w[:-1] if w.endswith("s") and len(w) > 4 else w
          for w in _words_of(task) if len(w) > 2]
    return _gate_hl(headline, task, _w,
                    _dm_hl.problem_root(task, _w, []))
_ok_hl, _miss_hl = _gate_live_hl(
    _task_q_hl,
    "Secure sleep first for hospital attendants on the "
    "floor, since rest cannot start without it.")
assert not _ok_hl and any(
    m.startswith("goal:") for m in _miss_hl), _miss_hl
_ok_hl, _miss_hl = _gate_live_hl(
    _task_l_hl,
    "Hypothesis anchored on library via school: school "
    "lit beside library; move a small rotating set of "
    "books into the school.")
assert not _ok_hl and any(
    m.startswith("wall-contradiction")
    for m in _miss_hl), _miss_hl
def _seeded_hl(seeds, task):
    _m = Mind(Store(tempfile.mktemp(suffix=".db")))
    _m.offline = True
    for _s in seeds:
        _m.observe(_s, source="test-headline")
    return think_task_fast(_m, "test", task)
_r_q_hl = _seeded_hl([
    "hospital attendants sleep on the floor beside "
    "patients and rest helps attendants recover",
    "sleep helps memory and rest cannot start without "
    "sleep in a hospital ward",
    "a queue moves when attendants know their turn and "
    "the counter calls the next patient",
    "patients wait in a hospital queue while attendants "
    "watch the counter"], _task_q_hl)
_r_l_hl = _seeded_hl([
    "a village library lends books to children and "
    "readers return books to the library shelf",
    "school children gather at school and learning "
    "grows when books move between library and school",
    "readers borrow books from a village library and "
    "return them after reading",
    "a library card records which reader borrowed a "
    "book and when it returns"], _task_l_hl)
for _r_hl, _task_hl, _goal_words_hl in (
        (_r_q_hl, _task_q_hl, ("turn", "queue")),
        (_r_l_hl, _task_l_hl, ("book", "dark"))):
    # grounded material answers done (no over-abstention),
    # naming a goal word, with no fragment opener, no
    # wall contradiction and no garbled candidate
    assert _r_hl["status"] == "done" \
        and _r_hl["new_idea"], _r_hl
    assert any(g in _r_hl["new_idea"].lower()
               for g in _goal_words_hl), _r_hl["new_idea"]
    assert "who is the seat" not in \
        _r_hl["new_idea"].lower(), _r_hl["new_idea"]
    assert not _wall_hl(_r_hl["new_idea"], _task_hl), \
        _r_hl["new_idea"]
    assert _r_hl["inner_state"]["problem_root"][
        "object"] not in ("design", "invent", "way"), \
        _r_hl["inner_state"]["problem_root"]
    for _c_hl in _r_hl["candidates"]:
        assert _clean_hl(_c_hl, _task_hl), _c_hl
        assert "owning past" not in _c_hl.lower()
        assert "spending past" not in _c_hl.lower()
        assert "idle capacity" not in _c_hl.lower()
        assert "'design'" not in _c_hl.lower()
        assert "'invent'" not in _c_hl.lower()
print("headline goal/wall/garble OK",
      _r_q_hl["new_idea"][:70], "|",
      _r_l_hl["new_idea"][:70])

# --- scaffold salad cannot headline as done (live
# 2026-12-26): tuition/pharmacy/hostel-mess tasks returned
# done at 0.4-0.5 on internal narration and slot-filled
# arrows ("evening lit beside time (glue life holding
# time in place, 1.00)", "work the cooks-to-hostel link
# at full scale", "put 'books' to work for 'reading' --
# ... inside 'daily' (resource)") while grounded tasks
# abstained, and a meta episode ("Fourth JagMind
# attempt") rode in as a candidate because the task's
# ordinary word "system" disabled the internal-episode
# filter. Scaffolding is provenance, not a mechanism;
# the same-subject exemption and failure-cause purge
# keep meta material out of world tasks, and a concrete
# move still passes clean.
_task_tuition_sc = (
    "A tuition teacher with 40 students spends an hour "
    "daily marking attendance and chasing fees on paper "
    "registers. Suggest a simple system that saves time "
    "and reduces fee delays.")
_task_mess_sc = (
    "A hostel mess wastes food because cooks guess how "
    "many students will eat each meal. Suggest a "
    "low-cost way to predict daily headcount accurately.")
_task_pharm_sc = (
    "A small pharmacy loses repeat customers because "
    "chronic patients forget monthly medicine refills "
    "and buy elsewhere. Suggest a low-cost way to bring "
    "them back on time without an app.")
for _task_sc, _salad_sc in (
        (_task_tuition_sc,
         "Against fee delays, on read evidence: put "
         "'books' to work for 'reading' -- tuition, "
         "teacher, student put to work for students: "
         "inside 'daily' (resource). At 40 students, for "
         "students, is the scale it has to hold."),
        (_task_mess_sc,
         "Students judge it by what changes for them: "
         "work the cooks-to-hostel link at full scale "
         "with students, where mess meets waste; cooks "
         "lead to a hostel."),
        (_task_pharm_sc,
         "Hypothesis anchored on time via evening "
         "(life): evening lit beside time (glue life "
         "holding time in place, 1.00); host one fixed "
         "hour at the pharmacy where customers can bring "
         "their medicine questions.")):
    assert _garble_hl(_salad_sc, _task_sc), _salad_sc
    assert not _clean_hl(_salad_sc, _task_sc), _salad_sc
    _ok_sc, _miss_sc = _gate_live_hl(_task_sc, _salad_sc)
    assert not _ok_sc and _miss_sc, (_salad_sc, _miss_sc)
assert not _clean_hl(
    "the failed pattern blocks students: Fourth "
    "JagMind attempt", _task_tuition_sc)
assert _dm_hl.is_internal_episode(
    "Fourth JagMind attempt at the task failed", "",
    ["tuition", "system", "students"])
assert not _dm_hl.is_internal_episode(
    "Fourth JagMind attempt at the task failed", "",
    ["jagmind", "attempt"])
# one ordinary word in both meta sets is not self-report
assert not _dm_hl.is_internal_episode(
    "children handle examples without the prompt", "",
    ["teacher", "children", "fractions"])
_causes_sc = _dm_hl._failure_causes(
    ["tuition", "teacher", "student"],
    {"object": "tuition", "constraints": [],
     "constraints_inferred": True},
    [], {}, [{"thought": "Fourth JagMind attempt"}],
    "students", "", "competence")
assert all("jagmind" not in str(_c_sc).lower()
           for _c_sc in _causes_sc), _causes_sc
# a concrete move naming its channel and check is not
# scaffolding and stays clean
assert _clean_hl(
    "Host one fixed hour at the pharmacy where "
    "customers bring their medicine questions, and "
    "count refill returns week to week.",
    _task_pharm_sc)
print("scaffold salad gate OK")

# --- negated gerund + to-infinitive complement (live
# 2026-12-26): "without training customers to wait for
# markdowns" truncated the wall at "to", read "markdown"
# as the goal noun and banned nothing -- the forbidden
# behaviour inverted into the goal. The complement is
# part of the wall; noun-object walls keep their goal
# infinitive; resumption verbs still end the wall.
from task_engine import _negated_terms as _neg_gc
_task_gc = ("help a small bakery reduce end-of-day waste "
            "without training customers to wait for "
            "markdowns")
assert "without training customers to wait for " \
    "markdowns" in _dm_hl.constraint_phrases(_task_gc), \
    _dm_hl.constraint_phrases(_task_gc)
assert _goal_hl(_task_gc) == [], _goal_hl(_task_gc)
assert _neg_gc(_task_gc) == ["markdown"], _neg_gc(_task_gc)
assert _dm_hl.constraint_phrases(
    "without training customers to wait for markdowns "
    "grow evening sales") == [
    "without training customers to wait for markdowns"]
assert _dm_hl.constraint_phrases(
    "cut waiting times without hiring more doctors to "
    "see patients") == [
    "without hiring more doctors to see patients"]
assert _neg_gc("cut waiting times without hiring more "
               "doctors to see patients") == ["doctor"]
assert _dm_hl.constraint_phrases(
    "without money to buy books for the library") == \
    ["without money"]
assert _neg_gc("without forgetting to water the plants, "
               "grow tomatoes") == []
assert _neg_gc("without teaching children to expect "
               "rewards every day") == ["reward"]
print("negated gerund complement wall/goal/ban OK")

# read-cache generation: a read-only commit (the predictor
# commits after every read) and a state-only write (tick_count
# persisted at tick start) must not cold the graph read cache;
# a committed graph write must.
_cg = Store(tempfile.mktemp(suffix=".db"))
_cg.add_node("shop", "business"); _cg.add_node("tea", "life")
_cg.add_node("market", "business")
_cg.link("shop", "tea", 1.0)
assert _cg.neighbours("shop"), _cg.neighbours("shop")
_gen0 = _cg._commit_gen
_cg.db.execute("SELECT COUNT(*) FROM nodes").fetchone()
_cg.db.commit()
assert _cg._commit_gen == _gen0, "read-only commit bumped gen"
_cg.set_state("tick_count", 7)
assert _cg._commit_gen == _gen0, "state write bumped gen"
assert ("neighbours", "shop", 30) in _cg._read_cache
_cg.link("shop", "market", 1.0)
assert _cg._commit_gen > _gen0, "graph write did not bump gen"
assert "market" in {n["name"] for n in _cg.neighbours("shop")}
print("read-cache generation OK")

# task feelings belong to the task in front: appraise() alone
# never stored the appraisal, so bare express() cited the
# previous input's words verbatim across unrelated tasks
from homeostasis import Homeostasis as _Homeo
_hf = _Homeo(); _hf.feel(["help", "games"])
def _task_feel(focus, text):
    _w = text.lower().split()
    return _hf.express({"focus": focus,
                        "appraisal": _hf.appraise(_w),
                        "words": _w})
_shop_f = _task_feel(
    "shop", "design a low-cost way for small shops to "
            "remember regular customers without an app")
_lib_f = _task_feel(
    "library", "help a village library get books returned "
               "on time without fines or electricity")
_bak_f = _task_feel(
    "bakery", "help a bakery reduce unsold bread waste "
              "without discounting or throwing it away")
assert "shop" in _shop_f and "'help'" not in _shop_f, _shop_f
assert "'help'" in _lib_f and "library" in _lib_f, _lib_f
assert "lockage" in _bak_f and "bakery" in _bak_f, _bak_f
assert len({_shop_f, _lib_f, _bak_f}) == 3
print("task feelings appraisal OK")

# settled feelings read the surplus geometry, and cumulative
# served counts never invent a current feeling (live
# 2026-12-26: one settled sentence + "repeated attention has
# nearly settled the frustration" headlined unlike asks)
_hs1 = _Homeo(); _hs1.v.update(calm=.85, safety=.95, seek=.56)
_hs2 = _Homeo(); _hs2.v.update(play=.9, care=.75, grief=.36)
assert _hs1.express() != _hs2.express(), (
    _hs1.express(), _hs2.express())
assert "calm" in _hs1.express() and "playful" in _hs2.express()
_hs3 = _Homeo()
_hs3.v.update(seek=.66, safety=.71, play=.64, care=.48,
              calm=.65, rage=.32, grief=.50)
_hs3.served.update(seek=537, play=500, rage=50)
assert "repeated attention" not in _hs3.express(), _hs3.express()
assert "things feel settled, even generous" not in _hs3.express()
# all deficits zero: no tie-broken nearest want is invented
assert "nearest want" not in _Homeo().express(), _Homeo().express()
# feeding is claimed only when the recent trajectory shows it
_hs4 = _Homeo()
_hs4._history = [dict(_Homeo.BASE, care=.2),
                 dict(_Homeo.BASE, care=.3)]
_hs4.v = dict(_Homeo.BASE, care=.38)
assert "easing" in _hs4.express(), _hs4.express()
print("settled feelings geometry OK:", _hs3.express())

# a stored appraisal ages out: its words colour feelings
# only while fresh, and a restored snapshot without an age
# never headlines them after restart (live 'game' residue)
_hs5 = _Homeo(); _hs5.feel(["game", "play", "fun"])
assert "'game'" in _hs5.express(), _hs5.express()
for _ in range(3):
    _hs5.tick()
assert "'game'" not in _hs5.express(), _hs5.express()
_hs6 = _Homeo()
assert _hs6.restore({"v": dict(_Homeo.BASE),
                     "last_appraisal": {
                         "play": 0.9, "valence": 0.5,
                         "words": {"play": ["game"]}}})
assert "'game'" not in _hs6.express(), _hs6.express()
print("appraisal freshness OK")


# task-shaped ask gate (live 2026-12-26): /agent/ask returned
# done on tautology/irrelevant/constraint-violating chains
# (student capable of homeworking under "without adding
# homework", money has value for a pharmacy, food->bread->
# baker leaking from a prior bakery ask into a hostel mess
# ask, asker-stated demand->bakery restating the problem).
# A task-shaped ask may headline only a mechanism-bearing
# chain between core anchors; otherwise honest low with a
# plain reason. Factual asks keep their mechanism gate.
_ask_probes = (
    "A small bakery wastes bread every evening because it "
    "cannot predict demand. Suggest a practical way to "
    "reduce waste without turning customers away.",
    "Help students remember lessons better without adding "
    "homework.",
    "A village pharmacy often runs out of common medicines. "
    "Suggest a practical system to avoid stockouts with "
    "little money.",
    "A hostel mess wastes food because it does not know "
    "how many students will eat. Suggest a practical way "
    "to cut waste.")
for _q_ap in _ask_probes:
    _r_ap = _bm.ask_question(_q_ap)
    assert _r_ap["status"] == "low_confidence", (_q_ap, _r_ap)
    assert not _r_ap.get("mechanism"), _r_ap
    _says_ap = (_r_ap.get("mind_says") or "").lower()
    for _bad_ap in ("homeworking", "money has a value",
                    "baker makes bread", "wall-kind-tag",
                    "stated wall", "scaffold",
                    "generic-mechanism"):
        assert _bad_ap not in _says_ap, (_q_ap, _says_ap)
    assert "homework" not in (_r_ap.get("chain") or []), _r_ap
    assert "bread" not in (_r_ap.get("chain") or []) or \
        "bread" in _q_ap, _r_ap
_r_ap = _bm.ask_question(
    "Mujhe padhai me man nahi lagta, kya karu?")
assert _r_ap["status"] == "low_confidence", _r_ap
# calibration both ways: a held lever between core anchors
# still headlines done on a task-shaped ask
_bm.store.add_relations(
    [("mulch", "prevents", "waste", "lived:test")])
_r_ap = _bm.ask_question(
    "Suggest how mulch prevents waste without buying "
    "plastic.")
assert _r_ap["status"] == "done" and \
    "mulch" in (_r_ap.get("mechanism") or ""), _r_ap
# plain reasons: internal gate tags never reach the caller
from task_engine import (_plain_gate_missing as _pgm_ap,
                         _garbled_candidate as _gc_ap)
_plain_ap = " ".join(_pgm_ap(
    ["wall-kind-tag", "generic-mechanism:evening/day",
     "wall-contradiction:homework", "cannot"]))
for _bad_ap in ("wall-kind-tag", "generic-mechanism",
                "wall-contradiction"):
    assert _bad_ap not in _plain_ap, _plain_ap
assert _gc_ap("Cut cannot where it feeds bakery with "
              "customers", "bakery waste"), "modal splice"
assert _gc_ap("Demand leads to a bakery; with demand and "
              "bakery both in the ask, waste carries the "
              "check", "bakery waste"), "meta ask narration"
assert _gc_ap("Cannot leads to a bakery; with cannot and "
              "bakery both in the ask", "bakery waste"), \
    "modal subject splice"
for _q_ap in _ask_probes[:2]:
    _t_ap = think_task_fast(_bm, "test", _q_ap)
    _reason_ap = (_t_ap.get("low_confidence_reason")
                  or "").lower()
    _cur_ap = (_t_ap.get("curiosity_question")
               or "").lower()
    for _bad_ap in ("wall-kind-tag", "generic-mechanism",
                    "stated wall", "scaffold",
                    "weak retrieval"):
        assert _bad_ap not in _reason_ap, _reason_ap
        assert _bad_ap not in _cur_ap, _cur_ap
# definitional chains cannot headline a task (live
# 2026-12-26 evening): pure isa/used-for/requires/has-part
# walks between setting nouns (library used for reading,
# reading requires book; food used for energy, fire used
# for cooking; bicycle used for transportation under a
# "what practical system" ask) and an absurd ask's
# inferred has-part + similar walk (purple -> noblewoman
# -> lady) must abstain plainly, while a factual mechanism
# and the held lever above still headline done
for _q_ap in (
        "How can a small library reduce late book returns "
        "without fines and get students to visit again "
        "regularly?",
        "A hostel mess wastes a lot of food daily because "
        "attendance is unpredictable. Suggest a practical "
        "system to reduce waste without anyone going "
        "hungry and without raising prices.",
        "A bicycle repair shop near a school gets "
        "puncture jobs but few repeat customers. What "
        "practical system would increase repeat visits "
        "and income without discounting?",
        "Suggest a practical way for a small bakery to "
        "reduce evening bread waste without discounting "
        "and without turning customers away.",
        "Why do purple Tuesdays hum backwards under soup?"):
    _r_ap = _bm.ask_question(_q_ap)
    assert _r_ap["status"] == "low_confidence", (_q_ap, _r_ap)
    assert not _r_ap.get("mechanism"), _r_ap
    _says_ap = (_r_ap.get("mind_says") or "").lower()
    for _bad_ap in ("typed arrows", "lit beside",
                    "noblewoman", "used for reading",
                    "used for transportation",
                    "used for energy"):
        assert _bad_ap not in _says_ap, (_q_ap, _says_ap)
_r_ap = _bm.ask_question("why do planets orbit the sun")
assert _r_ap["status"] == "done", _r_ap
# plain reasons on the non-task abstention path and in
# curiosity questions: no internal counts/labels/jargon
for _q_ap in (
        "How can invisible elephants juggle moonlight "
        "inside a teapot on Fridays?",
        "Our neighbourhood gym loses members after "
        "January. What practical system keeps beginners "
        "coming back without discounting membership?"):
    _r_ap = _bm.ask_question(_q_ap)
    assert _r_ap["status"] == "low_confidence", (_q_ap, _r_ap)
    _says_ap = (_r_ap.get("mind_says") or "").lower()
    for _bad_ap in ("typed arrows", "lit beside",
                    "(focus)", "(other end)", "unheld",
                    "barely-there", "seed fill"):
        assert _bad_ap not in _says_ap, (_q_ap, _says_ap)
    _t_ap = think_task_fast(_bm, "test", _q_ap)
    _cur_ap = (_t_ap.get("curiosity_question")
               or "").lower()
    _reason_ap = (_t_ap.get("low_confidence_reason")
                  or "").lower()
    for _bad_ap in ("typed arrows", "lit beside",
                    "barely-there", "seed fill", "unheld",
                    "pathless", "strength"):
        assert _bad_ap not in _cur_ap, _cur_ap
        assert _bad_ap not in _reason_ap, _reason_ap
print("definitional-chain + plain-reason gate OK")
print("task-shaped ask gate + plain reasons OK")
# vague-step + stay-task false-dones (live/local 2026-12-26
# 22:50 IST loop): a used-for step reached through a
# related company step (students -> literature -> book ->
# study) names no lever for remembering, and "how can a
# village library stay open after dark" is a task whose
# inferred village-has-leg walk must abstain plainly
for _q_vg in (
        "How can students remember what they study "
        "for longer?",
        "How can a village library stay open after dark "
        "with no electricity and no staff?"):
    _r_vg = _bm.ask_question(_q_vg)
    assert _r_vg["status"] == "low_confidence", (_q_vg, _r_vg)
    assert not _r_vg.get("mechanism"), _r_vg
    _says_vg = (_r_vg.get("mind_says") or "").lower()
    for _bad_vg in ("used for student", "used for study",
                    "has a leg", "used for standing"):
        assert _bad_vg not in _says_vg, (_q_vg, _says_vg)
print("vague-step + stay-task false-done gate OK")


# latency pipeline Tier 0 (loop99-22): operator incumbent
# first, satisficing skip of associative deliberation,
# paired control with Tier 0 disabled must headline the
# same mechanism; non-operator task stays honest.
import time as _time_lat
import task_engine as _te_lat
def _fresh_lat():
    _m=Mind(Store(tempfile.mktemp(suffix=".db")))
    _m.offline=True
    return _m
_op_task_lat=("A bakery must deliver 240 buns to a school "
    "fair. One trolley holds 40 buns and only one helper "
    "can push it. How should the bakery move all buns "
    "without buying another trolley?")
_m_lat=_fresh_lat()
_t0_lat=_time_lat.time()
_r_lat=think_task_fast(_m_lat,"test",_op_task_lat)
_dt_lat=_time_lat.time()-_t0_lat
assert _r_lat["status"]=="done", _r_lat
assert _r_lat["latency"]["tier"]=="tier0-operator", _r_lat["latency"]
assert _r_lat["thought_ms"]>=0 and _r_lat["skipped_stages"]
assert "spread:satisficed" in _r_lat["skipped_stages"]
assert _r_lat["latency"]["incumbent_at_s"] is not None
assert "6 loads" in _r_lat["new_idea"], _r_lat["new_idea"]
assert _dt_lat < 2.0, _dt_lat
# paired control: Tier 0 off -> same mechanism headline
_orig_tier0=_te_lat._tier0_operator
_te_lat._tier0_operator=lambda *a,**k:(None,None,[])
try:
    _r_ctrl=think_task_fast(_fresh_lat(),"test",_op_task_lat)
finally:
    _te_lat._tier0_operator=_orig_tier0
assert _r_ctrl["status"]=="done", _r_ctrl
assert _r_ctrl["new_idea"]==_r_lat["new_idea"], (
    _r_ctrl["new_idea"], _r_lat["new_idea"])
assert _r_ctrl["latency"]["tier"]=="full"
# non-operator control: no incumbent, honest abstention,
# latency still published
_r_non=think_task_fast(_fresh_lat(),"test",
    "How can a small tea shop make customers return "
    "without discounts?")
assert _r_non["latency"]["tier"]=="full", _r_non["latency"]
assert _r_non["status"]=="low_confidence" or _r_non["new_idea"]
assert "discount" not in (_r_non["new_idea"] or "").lower() \
    or "without discount" in (_r_non["new_idea"] or "").lower()
# deadline VOC gate: tiny budget / low value skips, named
_dl_lat=_te_lat._Deadline(0.001)
assert not _dl_lat.afford("perspectives",0.5,0.01)
assert _dl_lat.stages_skipped
_dl2_lat=_te_lat._Deadline(10.0)
assert not _dl2_lat.afford("perspectives",1.0,0.001)
assert _dl2_lat.afford("wall-check",0.01,0.9)
# batched visits: one call, each word visited once
_m_v=_fresh_lat()
_m_v.observe("rain helps crops grow",source="test")
_before_v={n["name"]:n.get("visits",0)
           for n in _m_v.store.graph(300)["nodes"]}
_m_v.store.visit_many(["rain","crops","rain"])
_after_v={n["name"]:n.get("visits",0)
          for n in _m_v.store.graph(300)["nodes"]}
assert _after_v.get("rain",0)==_before_v.get("rain",0)+1
assert _after_v.get("crops",0)==_before_v.get("crops",0)+1
print("latency tier0 operator incumbent + paired control OK")


# aggregate decomposition ledger (loop99-33): structure only,
# fresh numbers/nouns, sums recompute, coverage gates done
import deep_mind as _dm_dec
_camp=_dm_dec.decompose_task(
    "Plan a health camp: book a hall, arrange 5 nurses and "
    "3 helpers, announce in 4 streets, buy 150 kits within "
    "9000 rupees, and keep a tent ready if it rains.")
assert _camp["status"]=="low_confidence", _camp
_cov=_camp["decomposition"]["coverage"]
assert _cov["total"]==5 and _cov["conditional"]==1, _cov
_people=[s for s in _camp["decomposition"]["shared_resources"]
         if s["kind"]=="people"][0]
assert _people["total"]==8 and _people["roles"]=={
    "nurse":5.0,"helper":3.0}, _people
_bound=[s for s in _camp["decomposition"]["shared_resources"]
        if s["kind"]=="unit_bound"][0]
assert _bound["bound"]==60.0, _bound
assert "did not name" not in _camp["reason"]
assert _camp["decomposition"]["dependencies"], _camp
_gift=_dm_dec.decompose_task(
    "Prepare 40 gift packs: 2 workers pack 10 packs an hour "
    "each, ribbons cost 5 rupees a pack, boxes cost 15 "
    "rupees a pack, budget 1000 rupees.")
assert _gift["status"]=="done", _gift
assert _gift["decomposition"]["coverage"]["solved"]==4
_money=[s for s in _gift["decomposition"]["shared_resources"]
        if s["kind"]=="money"][0]
assert _money["spent"]==800.0 and _money["remainder"]==200.0
_over=_dm_dec.decompose_task(
    "Prepare 40 gift packs: 2 workers pack 10 packs an hour "
    "each, ribbons cost 5 rupees a pack, boxes cost 25 "
    "rupees a pack, budget 1000 rupees.")
assert _over["status"]=="low_confidence"
assert _over["decomposition"]["coverage"]["conflict"]==1
_chain=_dm_dec.decompose_task(
    "96 bottles are packed into crates of 8 bottles each, "
    "3 full crates are reserved for the shop counter, and "
    "the remaining crates are split equally among 3 "
    "delivery vans. How many crates are there in total, "
    "how many crates does each van carry, and how many "
    "bottles does each van carry?")
assert _chain["status"]=="done", _chain
assert len(_chain["decomposition"]["asked_quantities"])==3
assert _chain["decomposition"]["derived"]=={
    "crate":12.0,"crate_per_van":3.0,"bottle_per_van":24.0}
assert _dm_dec.decompose_task(
    "Design a way to reduce missed appointments without "
    "discounts") is None
# end-to-end tier0 route: partial plan cheap, ledger attached
_r_dec=think_task_fast(_fresh_lat(),"test",
    "Plan a health camp: book a hall, arrange 5 nurses and "
    "3 helpers, announce in 4 streets, buy 150 kits within "
    "9000 rupees, and keep a tent ready if it rains.")
assert _r_dec["status"]=="low_confidence", _r_dec
assert _r_dec["inner_state"]["decomposition"][
    "coverage"]["total"]==5
assert _r_dec["thought_ms"]<2500, _r_dec["thought_ms"]
print("aggregate decomposition ledger OK")


# definitional title filler never headlines (loop99-33)
import task_engine as _te_def
assert _te_def._definitional_gazetteer(
    "Keep It Hot: Keep It Hot is a live album released by "
    "the funk group Cameo in 2007. 90 shirts is the scale.",
    "A tailoring unit must finish 90 shirts in 6 hours")
assert not _te_def._definitional_gazetteer(
    "Two machines at 5 shirts an hour make 60 shirts in "
    "6 hours, short of the 90 needed",
    "A tailoring unit must finish 90 shirts in 6 hours")
print("definitional title gate OK")

print("ALL OK")
