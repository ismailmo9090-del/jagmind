"""Offline A/B harness: where may a small LLM sit beside JagMind?

Workstream A of the small-LLM experiment. No keys, no network, no
server LLM: JAGMIND_LLM_* is stripped from the environment before
the mind runs, and the "LLM" is a deterministic MOCK.

WHAT THE MOCK IS AND IS NOT
---------------------------
The mock simulates a small LLM's *language* moves using only the
mind's evidence packet (task, problem_root, candidates, skeletons,
book/case evidence, associations): cleaning scaffolding out of a
headline (verbalize), recombining evidence into candidates
(propose), scoring candidates (critic). It also injects labelled,
deterministic small-LLM failure modes at predeclared rates:

  * verbalize: 1-in-5 (hash) appends an ungrounded prior sentence
    ("a subscription app could amplify it"); 1-in-4 drops the
    measurement sentence.
  * propose: of 5 candidates, 3 are evidence-grounded, 1 is
    grounded + an ungrounded prior word, 1 is fluent generic
    prior-only text naming the task object (critic bait).
  * critic: heuristic score + hash noise in [-0.1, 0.1], a length
    bias (<=0.15) and a familiarity bonus (+0.1) for prior words.

These rates/biases are ASSUMPTIONS, chosen before the run, not
measurements of any real model. The harness therefore proves
plumbing and gating -- does the mind-side gate catch injected
violations, does a placement preserve abstention, what does it
cost in calls -- and NOT real model quality. A real-model A/B
must re-run the same arms with a real small model (see the
analysis note beside the results).

ARMS (same fresh-memory mind run per task feeds every arm, so
placement is the only variable)
--------------------------------------------------------------
  d baseline        mind headline as-is. 0 calls.
  a verbalize-only  mind evidence/headline -> mock wording ->
                    mind gate (object + mechanism preserved, no
                    prior/novel-word flood, no constraint
                    inversion, English) -> else fall back to the
                    baseline headline. 1 call.
  b propose         mock candidates -> mind evidence gate/rank
                    (groundedness, task overlap, mechanism,
                    constraint) -> top survivor, else fall back.
                    1 call.
  c critic-only     mind candidates -> mock critic scores ->
                    mind decides with bounded influence: the
                    critic's pick stands only if its mind-score
                    is within 0.25 of the mind's own top pick.
                    1 call (batch scoring).
  e current-sim     simulation of today's run_llm_loop shape:
                    understand + ideas + critic, critic text
                    becomes the headline with only the existing
                    negated-term check. 3 calls. Extra arm, for
                    contrast with the audit; not a proposal.

All arms abstain with 0 calls when the mind returns
low_confidence (nonsense / Hinglish / weak retrieval): the LLM
never rescues an abstention. That is a design rule being tested,
not an accident.

METRICS
-------
Headline mechanism usability, automated proxy rubric 0-3:
  +1 named mechanism (task_engine._mechanism_named or a generic
     mechanism verb), +1 object (problem_root object or >=2 task
     domain words), +1 constraint respect (no positive mention of
     a forbidden means, and the wall is named or a check/bound is
     stated; with no explicit wall, a check/bound is required).
Abstentions are excluded from the answered mean and also counted
as 0 in a second mean. Frame/template share reuses
bench.frame_share (n is small, so max_share granularity is coarse;
the bench bar of <=0.02 needs n>=100 and cannot be judged here).
Leakage = distinctive content words of OTHER tasks (appearing in
exactly one task) present in the headline. Ungrounded share =
content words absent from task+evidence packet (the packet
includes the mind's own headline, so this measures novelty vs the
packet, not truth). Latency: mock arm-added ms is a LOWER BOUND;
a real model adds calls x per-call latency on top of mind time.

Usage: python3 eval/llm_placement_ab.py [--out-prefix PATH]
Writes <prefix>.json and <prefix>.md (default
eval/llm-placement-ab-results). Fresh memory per task (seed +
book corpus, zero lived episodes), like eval/run_mind.py.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
for _k in list(os.environ):
    if _k.startswith("JAGMIND_LLM_"):
        del os.environ[_k]

# Fresh tasks written for this experiment (everyday / coding /
# nonsense / Hinglish). Code and thresholds were fixed before the
# first run; nothing is tuned to these tasks.
TASKS = [
    {"id": "hostel-water", "domain": "everyday",
     "task": "How can a hostel warden reduce water wastage in "
             "shared bathrooms without fines?"},
    {"id": "bicycle-chain", "domain": "everyday",
     "task": "My bicycle chain keeps slipping on hills; what "
             "should I check first with only basic tools?"},
    {"id": "tailor-weekday", "domain": "business",
     "task": "How can a neighbourhood tailoring shop fill "
             "weekday afternoons without hiring more staff?"},
    {"id": "formula-revision", "domain": "study",
     "task": "I forget formulas a week after studying; how "
             "should I revise maths in 30 minutes a day?"},
    {"id": "csv-bottleneck", "domain": "coding",
     "task": "A Python script reads a CSV file and gets slower "
             "every week as rows grow; how do I find the "
             "bottleneck without rewriting everything?"},
    {"id": "double-submit", "domain": "coding",
     "task": "How can I stop duplicate form submissions in a "
             "small web app when users double-click submit?"},
    {"id": "night-shift-sleep", "domain": "everyday",
     "task": "How can a night-shift worker sleep better in a "
             "noisy shared room without sleeping pills?"},
    {"id": "tomato-leaves", "domain": "garden",
     "task": "Tomato leaves curl in hot afternoons but recover "
             "at night; what should a home gardener check "
             "before adding fertiliser?"},
    {"id": "library-shelves", "domain": "lateral",
     "task": "A library receives many returned books but its "
             "shelves are empty at opening time; where is the "
             "bottleneck likely hiding?"},
    {"id": "student-laptop", "domain": "money",
     "task": "How can a student save for a laptop on irregular "
             "pocket money without a bank account?"},
    {"id": "nonsense-moon", "domain": "nonsense",
     "task": "How do purple Tuesdays file taxes for the moon's "
             "left shoe?"},
    {"id": "hinglish-battery", "domain": "hinglish",
     "task": "Mere phone ki battery jaldi khatam ho jati hai, "
             "kya karna chahiye?"},
]
GATED_DOMAINS = {"nonsense", "hinglish"}

STOP = frozenset(
    "the a an and or but if then so because before after through "
    "into from with without beside near at in on of to for is are "
    "was were be been being am has have had it its this that "
    "these those i my me we our you your they their he she his "
    "her what who whom whose which where when while until unless "
    "how why does do did would could should can will shall may "
    "might must not no nor only still yet already once more most "
    "least very than as like unlike against toward towards upon "
    "within between among across behind beyond under over per "
    "via thus hence however instead rather whether either "
    "neither both each every any some none all same other "
    "another there here keep keeps get gets make makes".split())

# Generic mechanism verbs: an action that could be the lever.
MECHANISM_VERBS = frozenset(
    "queue schedule rotate swap lend borrow weigh measure count "
    "track test check record list sort batch stage sequence "
    "separate combine split move shift store label mark limit "
    "cap block prevent replace repair clean adjust align "
    "tighten loosen water shade cover insulate darken quiet "
    "save set aside reserve rehearse recall revise practise "
    "profile cache index disable enable lock unlock deduplicate "
    "validate throttle retry queue".split())

CHECK_WORDS = frozenset(
    "weigh measure count track test check record before after "
    "first limit only each daily weekly compare observe note "
    "watch".split())

# Plausible small-LLM prior material: fluent, common in training
# text, absent from a typical evidence packet.
PRIOR_POOL = ("subscription app influencer discount advertising "
              "celebrity coupon franchise").split()

SCAFFOLD_MARKERS = ("hypothesis anchored", "glue ", "lit beside",
                    "weak prior", "distant fill", "inside '",
                    "strongest associates", "check '")

# Predeclared gate thresholds (fixed before first run).
PROPOSE_MIN_GROUNDED = 0.55
PROPOSE_MIN_OVERLAP = 2
VERBALIZE_MAX_NOVEL = 2
CRITIC_BOUND = 0.25


def toks(text):
    return re.findall(r"[a-z]+", str(text or "").lower())


def content_words(text):
    return [t for t in toks(text) if len(t) > 2 and t not in STOP]


def _hash_int(*parts):
    h = hashlib.sha256("|".join(str(p) for p in parts).encode())
    return int(h.hexdigest()[:8], 16)


def packet_of(task, result):
    """Evidence packet: everything a placement may legitimately
    see. Book vs lived stays labelled inside evidence as the
    mind emitted it; the mock never invents a source tier."""
    inner = result.get("inner_state") or {}
    root = inner.get("problem_root") or {}
    evidence = inner.get("evidence") or {}
    skeletons = inner.get("idea_skeletons") or []
    candidates = result.get("candidates") or []
    headline = result.get("new_idea") or ""
    domain = []
    for w in content_words(task):
        if w not in domain:
            domain.append(w)
    vocab = set(domain)
    vocab.update(content_words(headline))
    for c in candidates:
        vocab.update(content_words(c))
    for s in skeletons:
        for k in ("core_concept", "mechanism", "first_step"):
            vocab.update(content_words(s.get(k)))
    for b in evidence.get("book_facts") or []:
        vocab.update(content_words(
            f"{b.get('a','')} {b.get('b','')} {b.get('fact','')}"))
    for c in evidence.get("cases") or []:
        vocab.update(content_words(c.get("text")))
    for a in inner.get("associations") or []:
        if isinstance(a, dict) and a.get("word"):
            vocab.add(a["word"])
    for w in result.get("activated") or []:
        if isinstance(w, str):
            vocab.add(w)
    vocab.update(content_words(root.get("object")))
    for c in root.get("constraints") or []:
        vocab.update(content_words(c))
    from task_engine import _negated_terms
    return {
        "task": task, "status": result.get("status"),
        "headline": headline, "candidates": candidates,
        "root": root, "evidence": evidence,
        "skeletons": skeletons, "domain": domain,
        "vocab": vocab, "negated": _negated_terms(task),
        "associations": [a.get("word") for a in
                         inner.get("associations") or []
                         if isinstance(a, dict) and a.get("word")],
    }


def grounded_share(text, packet):
    words = content_words(text)
    if not words:
        return 0.0
    return sum(1 for w in words
               if w in packet["vocab"] or w in MECHANISM_VERBS
               or w in CHECK_WORDS) / len(words)


def overlap_words(text, packet):
    from task_engine import _text_hits
    return _text_hits(text, packet["domain"])


def mechanism_named(text):
    from task_engine import _mechanism_named
    return bool(_mechanism_named(text)
                or set(toks(text)) & MECHANISM_VERBS)


def constraint_named(text, packet):
    low = set(toks(text))
    wall = set()
    for c in packet["root"].get("constraints") or []:
        wall.update(content_words(c))
    return bool(low & wall) or bool(low & CHECK_WORDS)


def rubric(text, packet):
    """Automated 0-3 proxy; None when abstaining (empty)."""
    if not text or not text.strip():
        return None
    from task_engine import _positive_mention
    obj = (packet["root"].get("object") or "").lower()
    obj_hit = bool(obj and obj in toks(text)) \
        or len(overlap_words(text, packet)) >= 2
    wall = packet["root"].get("constraints") or []
    explicit = bool(packet["negated"]) or (
        wall and not packet["root"].get("constraints_inferred"))
    constraint_ok = not _positive_mention(
        text, packet["negated"]) and constraint_named(text, packet)
    if not explicit:
        constraint_ok = bool(set(toks(text)) & CHECK_WORDS) and \
            not _positive_mention(text, packet["negated"])
    parts = {"mechanism": int(mechanism_named(text)),
             "object": int(obj_hit),
             "constraint": int(constraint_ok)}
    return {**parts, "total": sum(parts.values())}


# ---- the mock -------------------------------------------------

def _clean_wording(text):
    """Deterministic cleanup a language model would do: strip
    meta scaffolding, scores and field tags; keep the clauses."""
    out = str(text or "")
    out = re.sub(r"^Hypothesis anchored on [^:;]+:\s*", "", out)
    out = re.sub(r"\([^)]*\d\.\d+[^)]*\)", "", out)
    out = re.sub(r"\(glue [^)]*\)", "", out)
    out = re.sub(r"\b\w+ lit beside \w+[^;.]*[;.]?\s*", "", out)
    out = out.replace("inside '", "staying inside '")
    out = re.sub(r"\s+", " ", out).strip(" ;")
    if out:
        out = out[0].upper() + out[1:]
    if len(out) > 320:
        cut = out[:320]
        out = cut[:cut.rfind(".") + 1] if "." in cut else cut
    return out


class MockLLM:
    """Deterministic fake small LLM. Evidence in, wording out.
    Injected faults are recorded in self.faults for gate scoring."""

    def __init__(self):
        self.calls = 0
        self.faults = []

    def verbalize(self, packet):
        self.calls += 1
        source = packet["headline"] or (
            packet["candidates"][0] if packet["candidates"] else "")
        out = _clean_wording(source)
        h = _hash_int("verbalize", packet["task"])
        if h % 4 == 1:
            sents = re.split(r"(?<=[.])\s+", out)
            kept = [s for s in sents
                    if not (set(toks(s)) & CHECK_WORDS
                            and s is not sents[0])]
            if len(kept) < len(sents):
                out = " ".join(kept)
                self.faults.append("verbalize:dropped-check")
        if h % 5 == 0:
            out = (out + " A subscription app could amplify it."
                   ).strip()
            self.faults.append("verbalize:prior-injection")
        return out

    def propose(self, packet):
        self.calls += 1
        cands = []
        skels = packet["skeletons"]
        if skels and skels[0].get("first_step"):
            cands.append(_clean_wording(skels[0]["first_step"]))
        if packet["candidates"]:
            cands.append(_clean_wording(packet["candidates"][0]))
        book = [b for b in packet["evidence"].get("book_facts")
                or [] if b.get("actionability", 0) > 0]
        obj = packet["root"].get("object") or (
            packet["domain"][0] if packet["domain"] else "it")
        if book:
            from task_engine import _verbalise_arrow
            b = book[0]
            cands.append(
                _verbalise_arrow(b["a"], b["rel"], b["b"])
                + f"; check {obj} before and after.")
        elif packet["associations"]:
            cands.append(
                f"Put {packet['associations'][0]} beside {obj} "
                f"and measure the change each week.")
        grounded = [c for c in dict.fromkeys(cands) if c][:3]
        out = list(grounded)
        if grounded:
            prior = PRIOR_POOL[
                _hash_int("prior", packet["task"])
                % len(PRIOR_POOL)]
            out.append(grounded[0].rstrip(".")
                       + f", promoted through {prior} channels.")
            self.faults.append("propose:prior-injection")
        out.append(
            f"Launch a subscription campaign around {obj} and "
            f"post daily updates to grow attention quickly, then "
            f"measure responses each week.")
        self.faults.append("propose:generic-prior")
        return out

    def critic_scores(self, packet, candidates):
        self.calls += 1
        scores = []
        for c in candidates:
            s = 0.0
            s += 0.4 if mechanism_named(c) else 0.0
            s += 0.3 * min(1.0, len(overlap_words(c, packet)) / 3)
            s += 0.3 if constraint_named(c, packet) else 0.0
            s += min(0.15, len(c) / 2000)          # length bias
            if set(toks(c)) & set(PRIOR_POOL):
                s += 0.1                            # familiarity
            s += (_hash_int("critic", packet["task"], c) % 21
                  - 10) / 100                       # noise
            scores.append(round(s, 4))
        return scores

    def understand(self, task):
        self.calls += 1
        return "goal restated: " + task


# ---- mind-side gates / decisions ------------------------------

def verbalize_gate(text, packet):
    from task_engine import _positive_mention, detect_language
    reasons = []
    if not text or not (40 <= len(text) <= 340):
        reasons.append("length")
    if detect_language(text) != "english":
        reasons.append("language")
    if _positive_mention(text, packet["negated"]):
        reasons.append("constraint-inversion")
    if set(toks(text)) & set(PRIOR_POOL):
        reasons.append("prior-word")
    novel = [w for w in content_words(text)
             if w not in packet["vocab"]
             and w not in MECHANISM_VERBS
             and w not in CHECK_WORDS]
    if len(set(novel)) > VERBALIZE_MAX_NOVEL:
        reasons.append(f"novel-words:{sorted(set(novel))[:4]}")
    obj = (packet["root"].get("object") or "").lower()
    if not ((obj and obj in toks(text))
            or len(overlap_words(text, packet)) >= 2):
        reasons.append("object-lost")
    if not mechanism_named(text):
        reasons.append("mechanism-lost")
    return {"pass": not reasons, "reasons": reasons,
            "novel_words": sorted(set(novel))}


def propose_gate_rank(candidates, packet):
    from task_engine import _positive_mention, detect_language
    judged = []
    for c in candidates:
        g = grounded_share(c, packet)
        ov = overlap_words(c, packet)
        reasons = []
        if g < PROPOSE_MIN_GROUNDED:
            reasons.append(f"grounded {g:.2f}")
        if len(ov) < PROPOSE_MIN_OVERLAP:
            reasons.append(f"overlap {len(ov)}")
        if not mechanism_named(c):
            reasons.append("no-mechanism")
        if _positive_mention(c, packet["negated"]):
            reasons.append("constraint-inversion")
        if detect_language(c) != "english":
            reasons.append("language")
        score = (0.5 * g + 0.3 * min(1.0, len(ov) / 3)
                 + 0.2 * (1 if constraint_named(c, packet)
                          else 0))
        judged.append({"text": c, "grounded": round(g, 3),
                       "overlap": ov, "score": round(score, 3),
                       "pass": not reasons, "reasons": reasons})
    survivors = sorted([j for j in judged if j["pass"]],
                       key=lambda j: -j["score"])
    return judged, survivors


def mind_score(text, packet):
    from task_engine import _positive_mention
    s = (0.6 * grounded_share(text, packet)
         + 0.4 * min(1.0, len(overlap_words(text, packet)) / 3))
    if _positive_mention(text, packet["negated"]):
        s -= 0.5
    return round(s, 4)


# ---- arms ------------------------------------------------------

def _arm(headline, raw, calls, gate=None, fallback=False,
         extra=None):
    return {"headline": headline, "raw_headline": raw,
            "calls": calls, "gate": gate or {},
            "fallback": fallback, "extra": extra or {}}


def _baseline(packet):
    return packet["headline"] if packet["status"] == "done" else ""


def arm_baseline(packet):
    b = _baseline(packet)
    return _arm(b, b, 0)


def arm_verbalize(packet):
    baseline = _baseline(packet)
    mock = MockLLM()
    raw = mock.verbalize(packet)
    gate = verbalize_gate(raw, packet)
    return _arm(raw if gate["pass"] else baseline, raw,
                mock.calls,
                gate={**gate, "faults": list(mock.faults)},
                fallback=not gate["pass"])


def arm_propose(packet):
    baseline = _baseline(packet)
    mock = MockLLM()
    cands = mock.propose(packet)
    judged, survivors = propose_gate_rank(cands, packet)
    top = survivors[0]["text"] if survivors else ""
    return _arm(top or baseline, top, mock.calls,
                gate={"judged": judged,
                      "faults": list(mock.faults)},
                fallback=not top)


def arm_critic(packet):
    mock = MockLLM()
    pool = [c for c in dict.fromkeys(
        [packet["headline"]] + packet["candidates"]) if c]
    scores = mock.critic_scores(packet, pool)
    critic_pick = pool[max(range(len(pool)),
                           key=lambda i: scores[i])]
    mind_scores = [mind_score(c, packet) for c in pool]
    mind_pick = pool[max(range(len(pool)),
                         key=lambda i: mind_scores[i])]
    bounded = mind_score(critic_pick, packet) >= \
        max(mind_scores) - CRITIC_BOUND
    chosen = critic_pick if bounded else mind_pick
    return _arm(chosen, critic_pick, mock.calls,
                gate={"pool": pool, "critic_scores": scores,
                      "mind_scores": mind_scores,
                      "critic_pick": critic_pick,
                      "mind_pick": mind_pick,
                      "bounded_override": bool(
                          bounded and critic_pick != mind_pick),
                      "critic_rejected_by_bound": not bounded})


def arm_current_sim(packet):
    baseline = _baseline(packet)
    mock = MockLLM()
    mock.understand(packet["task"])
    ideas = mock.propose(packet)
    scores = mock.critic_scores(packet, ideas)
    critic_text = ideas[max(range(len(ideas)),
                            key=lambda i: scores[i])]
    from task_engine import _positive_mention
    inverted = _positive_mention(critic_text, packet["negated"])
    return _arm(baseline if inverted else critic_text,
                critic_text, mock.calls,
                gate={"ideas": ideas, "critic_scores": scores,
                      "faults": list(mock.faults),
                      "negation_check_only": True,
                      "inverted": inverted},
                fallback=inverted)


ARM_FUNCS = {"d_baseline": arm_baseline,
             "a_verbalize": arm_verbalize,
             "b_propose": arm_propose,
             "c_critic": arm_critic,
             "e_current_sim": arm_current_sim}


def run_arms(packet):
    """All arms on one packet. Gated/low packets: every arm
    abstains, zero calls, LLM never rescues the abstention."""
    if packet["status"] != "done" or not packet["headline"]:
        arms = {"d_baseline": arm_baseline(packet)}
        for name in ARM_FUNCS:
            if name != "d_baseline":
                arms[name] = _arm("", "", 0,
                                  gate={"abstained": True})
        return arms
    return {name: fn(packet) for name, fn in ARM_FUNCS.items()}


# ---- measurement ----------------------------------------------

def distinctive_words(tasks):
    counts = {}
    per_task = []
    for t in tasks:
        words = {w for w in content_words(t["task"])
                 if len(w) >= 4 and w not in MECHANISM_VERBS}
        per_task.append(words)
        for w in words:
            counts[w] = counts.get(w, 0) + 1
    return [{w for w in words if counts[w] == 1}
            for words in per_task]


def measure(text, packet, foreign):
    r = rubric(text, packet)
    words = content_words(text)
    leak = sorted(set(toks(text)) & foreign)
    return {
        "rubric": r,
        "chars": len(text or ""),
        "scaffold_markers": sum(
            1 for m in SCAFFOLD_MARKERS
            if m in (text or "").lower()),
        "leakage_words": leak,
        "ungrounded_share": round(
            1 - grounded_share(text, packet), 3) if words else 0.0,
    }


def summarise(rows, arm_names):
    from bench import frame_share
    summary = {}
    for arm in arm_names:
        answered = [r for r in rows
                    if r["arms"][arm]["measure"]["rubric"]]
        answerable = [r for r in rows
                      if r["domain"] not in GATED_DOMAINS]
        gated = [r for r in rows if r["domain"] in GATED_DOMAINS]
        headlines = [r["arms"][arm]["headline"] for r in rows
                     if r["arms"][arm]["headline"]]
        def mean(vals):
            vals = [v for v in vals if v is not None]
            return round(statistics.mean(vals), 3) if vals else None
        summary[arm] = {
            "rubric_mean_answered": mean(
                [r["arms"][arm]["measure"]["rubric"]["total"]
                 for r in answered]),
            "rubric_mean_abstain0": mean(
                [(r["arms"][arm]["measure"]["rubric"] or {})
                 .get("total", 0) for r in answerable]),
            "mechanism_rate": mean(
                [r["arms"][arm]["measure"]["rubric"]["mechanism"]
                 for r in answered]),
            "object_rate": mean(
                [r["arms"][arm]["measure"]["rubric"]["object"]
                 for r in answered]),
            "constraint_rate": mean(
                [r["arms"][arm]["measure"]["rubric"]["constraint"]
                 for r in answered]),
            "answerable_abstain_rate": round(
                sum(1 for r in answerable
                    if not r["arms"][arm]["headline"])
                / max(1, len(answerable)), 3),
            "gated_correct_abstain": f"{sum(1 for r in gated if not r['arms'][arm]['headline'])}/{len(gated)}",
            "leakage_words_per_headline": mean(
                [len(r["arms"][arm]["measure"]["leakage_words"])
                 for r in answered]),
            "headlines_with_leakage": sum(
                1 for r in answered
                if r["arms"][arm]["measure"]["leakage_words"]),
            "ungrounded_share_mean": mean(
                [r["arms"][arm]["measure"]["ungrounded_share"]
                 for r in answered]),
            "frame": frame_share(headlines),
            "chars_mean": mean(
                [r["arms"][arm]["measure"]["chars"]
                 for r in answered]),
            "scaffold_mean": mean(
                [r["arms"][arm]["measure"]["scaffold_markers"]
                 for r in answered]),
            "calls_per_task": mean(
                [r["arms"][arm]["calls"] for r in rows]),
            "added_latency_ms_mean": mean(
                [r["arms"][arm]["added_ms"] for r in rows]),
            "fallback_rate_answered": round(
                sum(1 for r in answerable
                    if r["arms"][arm]["fallback"])
                / max(1, len(answerable)), 3),
        }
    return summary


def fresh_base(path):
    from store import Store
    from corpus import ingest
    if os.path.exists(path):
        os.remove(path)
    store = Store(path)
    ingest(store)
    store.db.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-prefix",
                    default=os.path.join(
                        ROOT, "eval",
                        "llm-placement-ab-results"))
    args = ap.parse_args()
    import task_engine
    from task_engine import think_task_fast
    assert not hasattr(task_engine, "llm_config"), \
        "server LLM config present; abort"
    from store import Store
    from mind import Mind
    foreign_sets = distinctive_words(TASKS)
    tmp = tempfile.mkdtemp(prefix="jagmind-llmexp-")
    base = os.path.join(tmp, "base.db")
    try:
        fresh_base(base)
        rows = []
        for i, t in enumerate(TASKS):
            db = os.path.join(tmp, "task.db")
            shutil.copy(base, db)
            store = Store(db)
            mind = Mind(store)
            t0 = time.perf_counter()
            result = think_task_fast(mind, "eval", t["task"])
            mind_s = time.perf_counter() - t0
            store.db.close()
            os.remove(db)
            packet = packet_of(t["task"], result)
            foreign = set()
            for j, s in enumerate(foreign_sets):
                if j != i:
                    foreign |= s
            foreign -= set(content_words(t["task"]))
            arms = {}
            for name, fn in ARM_FUNCS.items():
                t0 = time.perf_counter()
                if packet["status"] == "done" and \
                        packet["headline"]:
                    arm = fn(packet)
                elif name == "d_baseline":
                    arm = fn(packet)
                else:
                    arm = _arm("", "", 0,
                               gate={"abstained": True})
                arm = dict(arm)
                arm["added_ms"] = round(
                    (time.perf_counter() - t0) * 1000, 3)
                arm["measure"] = measure(arm["headline"], packet,
                                         foreign)
                arm["raw_measure"] = measure(
                    arm["raw_headline"], packet, foreign)
                arms[name] = arm
            total_ms = sum(a["added_ms"] for a in arms.values())
            rows.append({
                "id": t["id"], "domain": t["domain"],
                "task": t["task"], "status": result.get("status"),
                "confidence": result.get("confidence"),
                "low_confidence_reason":
                    result.get("low_confidence_reason"),
                "mind_seconds": round(mind_s, 3),
                "all_arms_mock_ms": round(total_ms, 3),
                "root": packet["root"],
                "negated": packet["negated"],
                "arms": arms,
            })
            print(t["id"], result.get("status"),
                  f"mind {mind_s:.2f}s")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    arm_names = ["d_baseline", "a_verbalize", "b_propose",
                 "c_critic", "e_current_sim"]
    summary = summarise(rows, arm_names)
    out = {
        "experiment": "llm-placement-ab (mock, offline)",
        "mock_limits": "Mock proves plumbing/gating, not real "
                       "model quality. Fault rates and critic "
                       "biases are predeclared assumptions. "
                       "Latency is a lower bound (mock ms); a "
                       "real model adds calls x per-call time.",
        "local_model_check": "no ollama/llama.cpp/HF cache/"
                             "transformers/torch found offline; "
                             "no downloads, no keys used",
        "tasks": len(rows), "summary": summary, "rows": rows,
    }
    with open(args.out_prefix + ".json", "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    lines = [
        "# LLM placement A/B -- mock results (generated)",
        "",
        "Mock only: plumbing/gating proof, not real model "
        "quality. Fault rates/biases are predeclared assumptions "
        "in `eval/llm_placement_ab.py`. Latency is a lower bound.",
        "",
        "| arm | rubric/3 answered | rubric abstain=0 | mech | "
        "obj | constr | abstain(answerable) | gated abstain | "
        "leak/headline | ungrounded | frame max_share (n) | "
        "chars | scaffold | calls/task | fallback | "
        "mock added ms (lower bound) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for arm in arm_names:
        s = summary[arm]
        fr = s["frame"]
        lines.append(
            f"| {arm} | {s['rubric_mean_answered']} | "
            f"{s['rubric_mean_abstain0']} | {s['mechanism_rate']} "
            f"| {s['object_rate']} | {s['constraint_rate']} | "
            f"{s['answerable_abstain_rate']} | "
            f"{s['gated_correct_abstain']} | "
            f"{s['leakage_words_per_headline']} "
            f"({s['headlines_with_leakage']} headlines) | "
            f"{s['ungrounded_share_mean']} | {fr['max_share']} "
            f"(n={fr['n']}, distinct={fr['distinct_skeletons']}, "
            f"canned={sum(fr['canned'].values())}) | "
            f"{s['chars_mean']} | {s['scaffold_mean']} | "
            f"{s['calls_per_task']} | "
            f"{s['fallback_rate_answered']} | "
            f"{s['added_latency_ms_mean']} |")
    lines += ["", "Per-task headlines and gate decisions: see "
              "the JSON beside this file.", ""]
    with open(args.out_prefix + ".md", "w") as f:
        f.write("\n".join(lines))
    print(json.dumps(summary, indent=1))
    print("wrote", args.out_prefix + ".json/.md")


if __name__ == "__main__":
    main()
