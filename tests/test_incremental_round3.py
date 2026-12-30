"""Incremental round 3: stop over-refusal.

Correction application returns, seed-echo decision
asks do not false-done, D sequence segmentation is
structural, E cleft/frame echo is proposition-level
with uniform outcome exemption, fidelity residual
frames parse, derived provenance features separate
mechanism from salad.
"""
import copy
import tempfile


def _mind(seeds=()):
    from mind import Mind
    from store import Store
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s)
    return m


def test_correction_applied_fresh():
    from task_engine import think_task_fast
    cases = [
        ("Bats are blind and navigate only by "
         "echolocation because their eyes do not work.",
         "Correction: that earlier claim was wrong. "
         "Bats can see, and many use vision to find "
         "landmarks, because experiments show bats "
         "avoid obstacles in dim light even when "
         "echoes are masked, while echolocation "
         "guides close hunting.",
         "A bat flies through a dim barn and avoids "
         "a hanging beam before any insect is near. "
         "Explain why vision can explain this, and "
         "why the claim that bats are blind cannot."),
        ("Bulls charge because the colour red "
         "enrages them.",
         "Correction: bulls are colour-blind to red "
         "and charge at movement, because they react "
         "the same to a waved cloth of any colour "
         "and ignore a still red cloth.",
         "A bull charges a waved white cloth but "
         "ignores a still red one. Explain what "
         "actually triggers the charge."),
    ]
    for wrong, corr, task in cases:
        m = _mind([wrong, corr])
        r = think_task_fast(m, "t", task)
        assert r["status"] == "done", r


def test_seed_echo_decision_no_false_done():
    from task_engine import think_task_fast
    m = _mind([
        "Two well tests disagree: one says the water "
        "is safe to drink, the other says bacteria "
        "levels are too high.",
        "A third careful test takes two weeks, but "
        "the village must decide within days whether "
        "to close the well."])
    r = think_task_fast(
        m, "t",
        "What should the village conclude and "
        "decide, given the disagreeing well tests? "
        "Express uncertainty honestly and say what "
        "extra information would change the "
        "decision.")
    assert r["status"] != "done", r


def _gate(head, task, seeds=(), final=False):
    import task_engine as te
    m = _mind(seeds)
    res = {"status": "derived", "confidence": 0.5,
           "new_idea": head, "mind_says": head,
           "candidates": [head],
           "new_idea_provenance": {"tier": "derived"}}
    fn = te._final_done_gate if final else \
        te._salad_gate
    return fn(m, task, copy.deepcopy(res))


def test_d_structural_segmentation():
    task = ("invent a use for birch, vetch and "
            "peat at a nursery plot")
    demote = [
        "prune birch, as soon as that is done sow "
        "vetch, as soon as that is done lay peat",
        "prune birch, having done that sow vetch, "
        "having done that lay peat",
        "prune birch, once finished sow vetch, "
        "once finished lay peat",
        "the birch is pruned by keepers, the vetch "
        "is sown by keepers, the peat is laid by "
        "keepers",
        "birch is being pruned, vetch is being "
        "sown, peat is being laid",
        "pruning of birch, sowing of vetch, "
        "laying of peat",
        "birch pruned, vetch sown, peat laid",
        "[1] prune birch [2] sow vetch [3] lay peat",
        "i) prune birch ii) sow vetch iii) lay peat",
        "step 1: prune birch step 2: sow vetch "
        "step 3: lay peat",
        "a) prune birch b) sow vetch c) lay peat",
        "prune birch then sow vetch then lay peat",
        "prune birch and then sow vetch and then "
        "lay peat",
        "prune birch + sow vetch + lay peat",
    ]
    for head in demote:
        out = _gate(head, task)
        assert out["status"] == "low_confidence", \
            (head, out["status"])
    stand = [
        "1. prune birch 2. sow vetch, so runoff "
        "on the plot falls",
        "prune birch and sow vetch and lay peat, "
        "so the plot stays damp",
        "birch shades seedlings because its canopy "
        "blocks harsh sun, so the nursery stays "
        "cool",
    ]
    for head in stand:
        out = _gate(head, task)
        assert out["status"] == "derived", \
            (head, out.get("low_confidence_reason"))


def test_e_cleft_frame_echo():
    seeds = ["birch shades seedlings",
             "the nursery stays cool"]
    task = "invent a use for birch at the nursery"
    for head in [
            "It is birch that shades seedlings",
            "It need hardly be said that birch "
            "shades seedlings",
            "It goes without saying that birch "
            "shades seedlings",
            "It stands to reason that birch shades "
            "seedlings"]:
        out = _gate(head, task, seeds, final=True)
        assert out["status"] == "low_confidence", \
            (head, out["status"])
    for head in [
            "It is birch that shades seedlings; so "
            "the nursery stays cool",
            "Plant birch beside the nursery; the "
            "birch shades seedlings; so the nursery "
            "stays cool"]:
        out = _gate(head, task, seeds, final=True)
        assert out["status"] == "derived", \
            (head, out.get("low_confidence_reason"))


def test_fidelity_residual_frames():
    from task_engine import typed_propositions

    def target(s, verb):
        ps = typed_propositions(s)
        p = next((x for x in ps
                  if x["predicate"] == verb), None)
        assert p is not None, (s, ps)
        return p

    def arg(p, role):
        return next((a["entity"] for a in p["args"]
                     if a["role"] == role), None)

    p = target("The boathouse does not rent boats "
               "to visitors.", "rent")
    assert arg(p, "agent") == "boathouse"
    assert arg(p, "patient") == "boats"
    assert p["polarity"] == -1
    p = target("Stack crates in the hall before "
               "noon.", "stack")
    assert arg(p, "agent") == "addressee"
    assert arg(p, "patient") == "crates"
    assert p["modality"] == "imperative"
    p = target("Pile boxes beside the door.", "pile")
    assert arg(p, "patient") == "boxes"
    p = target("The path flooded because beavers "
               "dam streams.", "dam")
    assert arg(p, "agent") == "beavers"
    assert arg(p, "patient") == "streams"
    assert p["connective"] == "because"
    p = target("Ice sealed the inlet, so fishermen "
               "hauled boats ashore.", "haul")
    assert arg(p, "agent") == "fishermen"
    assert arg(p, "patient") == "boats"
    p = target("The potter never fires pots during "
               "storms.", "fire")
    assert arg(p, "agent") == "potter"
    assert arg(p, "patient") == "pots"
    p = target("The roofer's ladder and scaffold "
               "slipped during the gale.", "slip")
    assert arg(p, "agent") == "ladder and scaffold"
    assert p["connective"] is None


def test_derived_provenance_separation():
    import task_engine as te
    seeds = ["birch canopy blocks harsh sun",
             "shade keeps soil moisture",
             "moisture helps seedlings survive"]
    task = ("invent a use for birch at the "
            "nursery for seedlings")

    def run(head, projs):
        m = _mind(seeds)
        res = {
            "status": "derived", "confidence": 0.5,
            "new_idea": head, "mind_says": head,
            "candidates": [head],
            "new_idea_provenance": {
                "tier": "derived",
                "status_kind": "seeded_composition",
                "projections": projs, "mapping": {}}}
        return te._final_done_gate(
            m, task, copy.deepcopy(res))

    mech = run(
        "birch canopy blocks harsh sun; shade "
        "keeps soil moisture; so seedlings survive "
        "the dry spell",
        [["prevents", "canopy", "block", "sun"],
         ["contains", "shade", "keep", "moisture"]])
    salad = run(
        "birch blocks moisture; shade keeps harsh "
        "sun; seedlings block soil",
        [["prevents", "birch", "block", "moisture"],
         ["contains", "shade", "keep", "sun"],
         ["prevents", "seedlings", "block",
          "soil"]])
    assert mech["status"] == "derived", mech
    assert salad["status"] == "low_confidence", salad
    mf = mech["new_idea_provenance"][
        "provenance_features"]
    sf = salad["new_idea_provenance"][
        "provenance_features"]
    assert mf["source_trace_coverage"] == 1.0
    assert sf["source_trace_coverage"] < 1.0
    assert mech["confidence"] > salad["confidence"]


if __name__ == "__main__":
    test_correction_applied_fresh()
    test_seed_echo_decision_no_false_done()
    test_d_structural_segmentation()
    test_e_cleft_frame_echo()
    test_fidelity_residual_frames()
    test_derived_provenance_separation()
    print("OK incremental round 3")
