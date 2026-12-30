"""Incremental round 2026-12-30: Mahnoor holes A/E/D,
fidelity classes, derived binding/confidence gates.
Fresh variants invented for this file; probe cells are
regression coverage, not the acceptance test."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from meaning import _indirect_question_grammar


def _gram(text):
    return _indirect_question_grammar(
        re.findall(r"[a-z']+", text.lower()))


# --- A: infinitive-passive / modal-passive matrix ---
def test_a_unproved_matrix_mention():
    mention = [
        "how mulch keeps moisture in the bed has still to be explained",
        "how bracken suppresses weeds on the slope is yet to be shown",
        "how compost feeds the orchard ought to be documented",
        "how the hedge shelters lambs will be explained tomorrow",
        "how shade cools the yard must be established",
        "how gravel drains the path is going to be proven",
        "how the pond stores heat remains to be understood",
        "how lime sweetens the field has still to be clarified",
        "how wind prunes the ridge should be known",
        "how ash deters slugs could be shown",
    ]
    for t in mention:
        assert _gram(t) is True, t


def test_a_settled_controls_stand():
    settled = [
        "how mulch keeps moisture in the bed has been established by trials",
        "how bracken suppresses weeds on the slope is established",
        "how compost feeds the orchard is well documented",
        "how the hedge shelters lambs was explained by the keeper",
        "how shade cools the yard is still known to the gardeners",
        "how gravel drains the path is beyond dispute",
        "how the pond stores heat remains known",
        "how lime sweetens the field is clear to everyone",
    ]
    for t in settled:
        assert _gram(t) is False, t


# --- E: framed echo complement parse ---
def test_e_complement_clause_parses():
    import task_engine as te
    cases = [
        ("The idea is that bracken suppresses weeds",
         ("bracken", "suppress", "weeds")),
        ("What happens is that mulch keeps moisture",
         ("mulch", "keep", "moisture")),
        ("That means gravel drains the path",
         ("gravel", "drain", "path")),
        ("The upshot is compost feeds the orchard",
         ("compost", "feed", "orchard")),
        ("This shows shade cools the yard",
         ("shade", "cool", "yard")),
    ]
    for text, want in cases:
        props = te._parse_relation_graph([text])["props"]
        got = [(p["subject"], p["verb"], p["object"])
               for p in props]
        assert want in got, (text, got)
    # to-infinitive complement is novel action: not
    # split into a restated proposition tuple
    props = te._parse_relation_graph(
        ["The idea is to plant willow beside the pond"]
    )["props"]
    assert not any(p["subject"] == "willow"
                   for p in props), props


# --- D: sequencing adjunct + sequence-only chain ---
def test_d_sequence_only_demotes_controls_stand():
    import copy
    import task_engine as te

    def gate(head, task):
        res = {"status": "derived", "confidence": 0.5,
               "new_idea": head, "mind_says": head,
               "candidates": [head],
               "new_idea_provenance": {"tier": "derived"}}
        return te._salad_gate(
            None, task, copy.deepcopy(res))["status"]

    task = "invent a use for bracken, mulch and gravel"
    demote = [
        "first rake bracken, then spread mulch, then lay gravel",
        "step one rake bracken, step two spread mulch",
        "first you rake bracken, then you spread mulch, then you lay gravel",
        "to begin, rake bracken, then spread mulch, then lay gravel",
        "start by raking bracken, then spread mulch, then lay gravel",
    ]
    for h in demote:
        assert gate(h, task) != "derived", h
    stand = [
        ("First spread mulch around the bed; the mulch keeps moisture; so the seedlings survive the night",
         "how should a gardener keep moisture with mulch?"),
        ("First rake bracken, then spread mulch, so the bed stays damp",
         "how can mulch keep a bed damp?"),
    ]
    for h, t in stand:
        assert gate(h, t) == "derived", h


# --- Fidelity classes, fresh domains ---
def test_fidelity_fresh_variants():
    import task_engine as te

    def props(t):
        return te._parse_relation_graph([t])["props"]

    # adjunct PP is adjunct, not arg3
    p = props("The miller ground wheat during the drought")[0]
    assert (p["subject"], p["verb"], p["object"]) == \
        ("miller", "grind", "wheat"), p
    assert not p["arg3"] and p["adjuncts"] == [
        {"prep": "during", "entity": "drought"}], p
    # noun-as-verb object homograph
    p = props("The tailor stitched seams by lamplight")[0]
    assert p["verb"] == "stitch" and p["object"] == "seams", p
    # connective retention + second clause
    ps = props("Rain filled the cistern, so the gardener "
               "watered the beds")
    assert len(ps) == 2 and ps[1]["connective"] == "so", ps
    ps = props("The bell rang, then the pupils sang the hymn")
    assert ps[1]["verb"] == "sing" and \
        ps[1]["connective"] == "then", ps
    # double-object ditransitive
    p = props("The warden gave the visitor a lantern")[0]
    assert p["object"] == "lantern" and \
        p["arg3"] == "visitor" and not p["prep"], p
    # irregular + negated passive
    p = props("The cottage was sold by the widow")[0]
    assert (p["subject"], p["verb"], p["object"],
            p["voice"]) == ("widow", "sell", "cottage",
                            "passive"), p
    p = props("The gate was not opened by the guard")[0]
    assert p["voice"] == "passive" and \
        p["subject"] == "guard", p
    # imperative frame + please
    p = props("Please shut the stable doors")[0]
    assert p["subject"] == "addressee" and \
        p["verb"] == "shut" and p["object"] == "doors" and \
        p["modality"] == "imperative", p
    # VP coordination shared subject
    ps = props("The smith hammered the iron and cooled "
               "the blade")
    assert len(ps) == 2 and ps[1]["subject"] == "smith" \
        and ps[1]["connective"] == "and", ps


# --- P1 binding audit + P6 confidence tier-split ---
def test_binding_audit_and_confidence_split():
    import copy
    import tempfile
    import task_engine as te
    from mind import Mind
    from store import Store

    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for seed in ("the keeper sweeps the yard",
                 "the hedge blocks the wind",
                 "the shade cools the yard"):
        m.observe(seed, source="test")

    def gate(head, projs, mapping, conf=0.5):
        res = {"status": "derived", "confidence": conf,
               "new_idea": head, "mind_says": head,
               "candidates": [head],
               "new_idea_provenance": {
                   "tier": "derived",
                   "status_kind": "seeded_composition",
                   "projections": projs,
                   "mapping": mapping}}
        return te._final_done_gate(
            m, "invent a use for a canopy over a court with a warden and a hedge",
            copy.deepcopy(res))

    # abstract patient demotes
    out = gate(
        "the gardeners could sweep the opportunity; "
        "the hedge could cool the yard",
        [["acts", "gardeners", "sweep", "opportunity"],
         ["decreases", "hedge", "cool", "yard"]],
        {"keeper": "gardeners", "yard": "opportunity",
         "shade": "hedge"})
    assert out["status"] == "low_confidence", out
    # role inversion: person subject bound to thing
    out = gate(
        "the hedge could sweep the yard; "
        "the shade could cool the yard",
        [["acts", "hedge", "sweep", "yard"],
         ["decreases", "shade", "cool", "yard"]],
        {"keeper": "hedge", "yard": "yard"})
    assert out["status"] == "low_confidence", out
    # no mechanism class demotes consistently
    out = gate(
        "the keeper could sweep the yard; "
        "the hedge could block the wind",
        [["acts", "keeper", "sweep", "yard"],
         ["acts", "hedge", "block", "wind"]],
        {"keeper": "keeper", "yard": "yard",
         "hedge": "hedge", "wind": "wind"})
    assert out["status"] == "low_confidence", out
    # valid binding stands, confidence tier-split
    out = gate(
        "the warden could sweep the court; "
        "the canopy could cool the court",
        [["acts", "warden", "sweep", "court"],
         ["decreases", "canopy", "cool", "court"]],
        {"keeper": "warden", "yard": "court",
         "shade": "canopy"})
    assert out["status"] == "derived", out
    assert out["confidence"] <= 0.42, out
    assert out["new_idea_provenance"].get(
        "binding_audit") == "pass", out


# --- P2 routing partial ---
def test_bare_mechanism_not_transfer():
    import task_engine as te
    assert not te._is_transfer_ask(
        "Explain the connected mechanism using both "
        "facts about the hedge")
    assert te._is_transfer_ask(
        "apply the beehive pattern to a school library")


if __name__ == "__main__":
    test_a_unproved_matrix_mention()
    test_a_settled_controls_stand()
    test_e_complement_clause_parses()
    test_d_sequence_only_demotes_controls_stand()
    test_fidelity_fresh_variants()
    test_binding_audit_and_confidence_split()
    test_bare_mechanism_not_transfer()
    print("ok")
