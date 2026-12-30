"""Incremental round 2: P4 seeded composition,
fidelity classes, Mahnoor A/D/E principled fixes,
derived provenance features."""
import copy
import tempfile


def _mind():
    from mind import Mind
    from store import Store
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for seed in ("juniper blocks gusts",
                 "vetch covers soil",
                 "peat holds dampness",
                 "hazel blocks spray",
                 "the keeper sweeps the yard",
                 "the hedge blocks the wind",
                 "the shade cools the yard"):
        m.observe(seed, source="test")
    return m


def test_a_adjunct_frame_mention():
    from meaning import _is_question
    # adverb adjunct frame before pronoun subject:
    # assertion unproved, mention default
    assert _is_question(
        "immediately she establishes how juniper "
        "blocks gusts across the terrace, note it")
    assert _is_question(
        "directly he explains how peat holds dampness")
    # subject-first order proves assertion
    assert not _is_question(
        "she immediately establishes how juniper "
        "blocks gusts")
    assert not _is_question(
        "she establishes how juniper blocks gusts")


def test_e_extraposition_grammar():
    import task_engine as te
    for frame in ("evident", "plain", "obvious",
                  "certain", "true", "a fact"):
        props = te._parse_relation_graph(
            ["It is %s that peat holds dampness"
             % frame])["props"]
        assert props and props[0]["subject"] == "peat" \
            and props[0]["verb"] == "hold", (frame, props)
    # cleft focus is not extraposition
    props = te._parse_relation_graph(
        ["It is juniper that blocks gusts"])["props"]
    assert props and props[0]["subject"] == "juniper", props


def test_d_sequence_shapes():
    import task_engine as te
    m = _mind()

    def gate(head):
        res = {"status": "derived", "confidence": 0.5,
               "new_idea": head, "mind_says": head,
               "candidates": [head],
               "new_idea_provenance": {"tier": "derived"}}
        out = te._final_done_gate(
            m, "keep the terrace dry with juniper "
               "vetch peat", copy.deepcopy(res))
        return out["status"]

    for head in (
            "prune juniper, once that is done sow "
            "vetch, once that is done spread peat",
            "prune juniper, when that finishes sow "
            "vetch, when that finishes spread peat",
            "juniper is pruned, vetch is sown, peat "
            "is spread",
            "(1) prune juniper (2) sow vetch "
            "(3) spread peat",
            "prune juniper and sow vetch and spread "
            "peat"):
        assert gate(head) != "derived", head
    # causal outcome control stands
    assert gate(
        "prune juniper and sow vetch, so peat "
        "holds dampness") == "derived"


def test_fidelity_classes():
    import task_engine as te

    def top(text):
        props = te.typed_propositions(text)
        assert props, text
        return props[0]

    p = top("Sailors can borrow charts from the "
            "harbour office.")
    assert p["predicate"] == "borrow", p
    assert [a["entity"] for a in p["args"]][:2] == \
        ["sailors", "charts"], p
    p = top("The chandler would pour candles with "
            "a ladle.")
    assert p["predicate"] == "pour", p
    assert [a["entity"] for a in p["args"]][:2] == \
        ["chandler", "candles"], p
    p = top("Hawks hunt rabbits.")
    assert p["predicate"] == "hunt", p
    # invariant participle passive
    p = top("The well rope was not cut by the "
            "gardener.")
    assert p["predicate"] == "cut" and \
        p["voice"] == "passive" and \
        p["polarity"] == -1, p
    p = top("The box was shut by the keeper.")
    assert p["predicate"] == "shut" and \
        p["voice"] == "passive", p
    # verb-ambiguous recipient
    p = top("The cartographer gave the guides maps.")
    assert p["arg3"] == "guides", p
    # compound object stays one NP
    p = top("The merchant sold the sports shoes.")
    assert not p["arg3"], p
    # wh-connective uniform None in questions
    for q in ("Where did the surveyor place the "
              "marker?",
              "When did the surveyor place the "
              "marker?",
              "Why did the surveyor move the marker?"):
        assert top(q)["connective"] is None, q


def test_derived_provenance_features():
    import task_engine as te
    m = _mind()

    def gate(head, projs, mapping):
        res = {"status": "derived", "confidence": 0.5,
               "new_idea": head, "mind_says": head,
               "candidates": [head],
               "new_idea_provenance": {
                   "tier": "derived",
                   "status_kind": "seeded_composition",
                   "projections": projs,
                   "mapping": mapping}}
        return te._final_done_gate(
            m, "invent a use for a canopy over a "
               "court with a warden and a hedge",
            copy.deepcopy(res))

    # source-traced connected chain stands, features
    # recorded, confidence feature-ranked in tier
    out = gate(
        "the warden could sweep the court; "
        "the canopy could cool the court",
        [["acts", "warden", "sweep", "court"],
         ["decreases", "canopy", "cool", "court"]],
        {"keeper": "warden", "yard": "court",
         "shade": "canopy"})
    assert out["status"] == "derived", out
    feats = out["new_idea_provenance"][
        "provenance_features"]
    assert feats["source_trace_coverage"] == 1.0, feats
    assert feats["chain_connected"], feats
    assert 0.36 <= out["confidence"] <= 0.42, out
    # no source trace: salad cannot fake provenance
    out = gate(
        "the warden could polish the court; "
        "the canopy could warm the court",
        [["acts", "warden", "polish", "court"],
         ["increases", "canopy", "warm", "court"]],
        {"keeper": "warden", "yard": "court",
         "shade": "canopy"})
    assert out["status"] == "low_confidence", out


def test_p4_seeded_composition():
    from predict import (seeded_composition_record,
                         idea_development)
    props = [
        {"subject": "hedge", "verb": "block",
         "object": "wind", "arg3": "",
         "class": "prevents", "voice": "active"},
        {"subject": "wind", "verb": "dry",
         "object": "soil", "arg3": "",
         "class": "decreases", "voice": "active"},
        {"subject": "keeper", "verb": "sweep",
         "object": "yard", "arg3": "",
         "class": "acts", "voice": "active"}]
    rec = seeded_composition_record(
        "how to keep soil damp behind a hedge",
        props, memories=[{"id": 1}])
    assert rec["execution_boundary"] == \
        "thinking_only", rec
    assert rec["criticism"]["auto_approved"] is False
    assert len(rec["means_end_chain"]) == 2, rec
    assert rec["disconnected"], rec
    assert rec["criticism"]["weakest_link"][
        "kind"] == "disconnected_proposition", rec
    assert rec["cost"]["known"] is False, rec
    dev = idea_development(
        "how to keep soil damp", [], [{"id": 1}],
        propositions=props)
    assert dev["seeded_composition"]["route"] == \
        "seeded_composition_p4", dev




def test_correction_framing_and_seed_echo():
    from task_engine import think_task_fast
    m = _mind()
    m.observe(
        "Correction: that earlier claim was wrong. "
        "The hedge blocks wind mostly to shelter "
        "seedlings, because seedlings behind the "
        "hedge survive storms.")
    r = think_task_fast(
        m, "t",
        "Why do seedlings behind the hedge survive "
        "storms, and why is the earlier claim wrong?")
    assert r["status"] == "done", r
    m2 = _mind()
    r = think_task_fast(
        m2, "t",
        "What should the keeper conclude and decide "
        "about the hedge and wind? Express "
        "uncertainty honestly.")
    assert r["status"] != "done" or \
        "blocks gusts" not in (
            r.get("new_idea") or ""), r

if __name__ == "__main__":
    test_a_adjunct_frame_mention()
    test_e_extraposition_grammar()
    test_d_sequence_shapes()
    test_fidelity_classes()
    test_derived_provenance_features()
    test_p4_seeded_composition()
    test_correction_framing_and_seed_echo()
    print("OK incremental round 2")
