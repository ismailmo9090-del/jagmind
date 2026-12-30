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


if __name__ == "__main__":
    test_a_unproved_matrix_mention()
    test_a_settled_controls_stand()
    test_e_complement_clause_parses()
    test_d_sequence_only_demotes_controls_stand()
    print("ok")
