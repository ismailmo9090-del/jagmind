"""Incremental fix round 2 (2026-12-30): Mahnoor
reaudit11 D adjunct-slot + E extraposition, Farhan
gold2 fidelity classes. Fresh invented variants;
audit shapes are regression coverage, not acceptance."""
import copy
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def _salad(head, task):
    import task_engine as te
    res = {"status": "derived", "confidence": 0.5,
           "new_idea": head, "mind_says": head,
           "candidates": [head],
           "new_idea_provenance": {"tier": "derived"}}
    return te._salad_gate(
        None, task, copy.deepcopy(res))["status"]


# --- D: adjunct-slot grammar, fresh adjunct words ---
def test_d_adjunct_slot_sequence_demotes():
    task = "invent a use for mulch clover birch soil"
    demote = [
        # audit regression shapes
        "for starters spread mulch, then sow clover, then plant birch",
        "starting by spreading mulch, then sow clover, then plant birch",
        "phase one spread mulch, phase two sow clover, phase three plant birch",
        "spread mulch, after that sow clover, after that plant birch",
        "let us spread mulch; let us sow clover; let us plant birch",
        "please spread mulch; please sow clover; please plant birch",
        "first spreading mulch, then sowing clover, then planting birch",
        # fresh invented neighbours, unlisted adjuncts
        "for a start rake bracken, then spread mulch, then lay gravel",
        "opening move rake bracken, next spread mulch, then lay gravel",
        "round two spread mulch, round three sow clover, round four plant birch",
        "the first step spread mulch, the second step sow clover",
        "kindly spread mulch; kindly sow clover; kindly plant birch",
        "spreading mulch, sowing clover, planting birch",
        "in spring spread mulch, in summer sow clover, in autumn plant birch",
        "after lunch spread mulch, after tea sow clover",
        "to kick off spread mulch, then sow clover, then plant birch",
        "we should spread mulch; we should sow clover; we should plant birch",
        "meanwhile spread mulch; meanwhile sow clover",
        "at dawn spread mulch, at noon sow clover",
        "following lunch spread mulch, following tea sow clover",
    ]
    for h in demote:
        assert _salad(h, task) != "derived", h


def test_d_causal_outcome_controls_stand():
    stand = [
        ("First spread mulch around the bed; the mulch keeps moisture; so the seedlings survive the night",
         "how should a gardener keep moisture with mulch?"),
        ("please spread mulch so the soil stays damp",
         "how can mulch keep soil damp?"),
        ("let us spread mulch because mulch holds moisture in the soil",
         "how does mulch hold moisture?"),
        ("spreading mulch holds moisture so the soil stays damp",
         "how does spreading mulch hold moisture?"),
        ("in spring mulch blocks weeds and clover holds moisture in the soil",
         "how does mulch block weeds in spring?"),
        ("phase one mulch blocks weeds so clover roots hold moisture",
         "how does mulch block weeds?"),
    ]
    for h, t in stand:
        assert _salad(h, t) == "derived", h


# --- E: extraposition / cleft complement + echo gate ---
def test_e_extraposition_complement_parses():
    import task_engine as te
    cases = [
        ("It turns out that sand filters grit",
         ("sand", "filter", "grit")),
        ("It seems that bracken suppresses weeds",
         ("bracken", "suppress", "weeds")),
        ("It appears mulch holds moisture",
         ("mulch", "hold", "moisture")),
        ("It is clear that gravel drains the path",
         ("gravel", "drain", "path")),
        ("It happens that lime sweetens the field",
         ("lime", "sweeten", "field")),
        ("It is sand that filters grit",
         ("sand", "filter", "grit")),
        ("What mulch does is hold moisture",
         ("mulch", "hold", "moisture")),
    ]
    for text, want in cases:
        props = te._parse_relation_graph([text])["props"]
        got = [(p["subject"], p["verb"], p["object"])
               for p in props]
        assert want in got, (text, got)
    # referential it + transitive verb is not stripped
    props = te._parse_relation_graph(
        ["It blocks wind over the yard"])["props"]
    assert [(p["subject"], p["verb"], p["object"])
            for p in props] == [("it", "block", "wind")], props
    # compound subject reading preserved
    props = te._parse_relation_graph(
        ["mangrove roots trap silt"])["props"]
    assert [(p["subject"], p["verb"], p["object"])
            for p in props] == [("roots", "trap", "silt")], props


def test_e_framed_echo_demotes_novel_stands():
    import task_engine as te
    from mind import Mind
    from store import Store
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for seed in ("sand filters grit",
                 "well water runs clearer"):
        m.observe(seed, source="test")

    def gate(head):
        res = {"status": "derived", "confidence": 0.42,
               "new_idea": head, "mind_says": head,
               "candidates": [head],
               "new_idea_provenance": {"tier": "derived"}}
        return te._final_done_gate(
            m, "invent a use for sand and water",
            copy.deepcopy(res))["status"]

    for h in ("It turns out that sand filters grit",
              "It seems sand filters grit",
              "It is clear that sand filters grit",
              "It is sand that filters grit",
              "What sand does is filter grit"):
        assert gate(h) != "derived", h
    for h in (
            "charcoal traps odour so the well water runs clearer",
            "spread sand over the grit so well water runs clearer",
            "sand filters grit so well water runs clearer"):
        assert gate(h) == "derived", h


# --- Fidelity gold2 classes, fresh variants ---
def test_fidelity_double_object_and_friends():
    import task_engine as te

    def props(t):
        return te._parse_relation_graph([t])["props"]

    # bare-plural / numeral theme recipient retained
    p = props("The trainer gave trainees manuals")[0]
    assert (p["object"], p["arg3"]) == ("manuals", "trainees"), p
    p = props("The baker sold the bakery sixty rolls")[0]
    assert (p["object"], p["arg3"]) == ("rolls", "bakery"), p
    p = props("Please give the driver keys")[0]
    assert (p["object"], p["arg3"]) == ("keys", "driver"), p
    p = props("She handed them leaflets")[0]
    assert (p["object"], p["arg3"]) == ("leaflets", "them"), p
    p = props("He poured guests tea")[0]
    assert (p["subject"], p["verb"], p["object"],
            p["arg3"]) == ("he", "pour", "tea", "guests"), p
    p = props("The farmer fed hens grain")[0]
    assert (p["object"], p["arg3"]) == ("grain", "hens"), p
    # compound object, no recipient-role noun: one NP
    p = props("The shop sold the sports shoes")[0]
    assert p["object"] == "shoes" and not p["arg3"], p
    p = props("The nursery sold garden plants")[0]
    assert p["object"] == "plants" and not p["arg3"], p
    # possessive her is not a recipient
    p = props("Sofia's sister painted her fence")[0]
    assert p["object"] == "fence" and not p["arg3"], p
    # irregular active past: whole clause retained
    ps = props("The magician shuffled the cards, "
               "then the assistant drew a card")
    assert len(ps) == 2 and ps[1]["verb"] == "draw" \
        and ps[1]["connective"] == "then", ps
    p = props("The kite flew over the field")[0]
    assert p["verb"] == "fly" and p["subject"] == "kite", p
    p = props("She wore a woollen shawl")[0]
    assert p["verb"] == "wear" and p["object"] == "shawl", p
    # e-stem lemma preference
    p = props("The clerk noted the figures")[0]
    assert p["verb"] == "note", p
    p = props("The plumber routed pipes under the sink")[0]
    assert p["verb"] == "route", p
    p = props("The farmer planted rows in the field")[0]
    assert p["verb"] == "plant", p
    # temporal adjunct retained, finite clause kept
    p = props("Lock the stable doors before dark")[0]
    assert p["adjuncts"] == [
        {"prep": "before", "entity": "dark"}], p
    p = props("Ring the bell before first light")[0]
    assert p["adjuncts"] == [
        {"prep": "before", "entity": "light"}], p
    ps = props("Spread mulch before roots spread")
    assert len(ps) == 2 and ps[1]["subject"] == "roots", ps


if __name__ == "__main__":
    test_d_adjunct_slot_sequence_demotes()
    test_d_causal_outcome_controls_stand()
    test_e_extraposition_complement_parses()
    test_e_framed_echo_demotes_novel_stands()
    test_fidelity_double_object_and_friends()
    print("ok")
