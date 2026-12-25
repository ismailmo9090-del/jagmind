"""Night3/D: cause-headline family composed from geometry.

The residual cause frame ("Stage 'a' so 'b' follows around
{obj}; {b} moving is what people count, {x}, {y} held in
view") concentrated the bench task surface above the 0.02
purge bar. These cases pin that wall kind, beneficiary,
quantity, relation direction, tier and anchor count/position
each change the clause structure -- and that the ask's own
anchors stay named in every shape.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import bench
import deep_mind


def _step(**over):
    kw = dict(
        op="Stage 'irrigation' so 'farmers' follows",
        watch="farmers", who="people", need="uncertain",
        root={"action": "help", "object": "village",
              "constraints": ["none stated"],
              "constraints_inferred": True},
        domain=["village", "library", "book"],
        uncovered=["village", "library", "book"],
        domp="'village', 'library' and 'book'",
        wall="need=uncertain, wall unstated", stated=False,
        source="relation", task="what helps a village "
        "library lend books", a_end="irrigation",
        b_end="farmers", assoc="irrigation")
    kw.update(over)
    return deep_mind._cause_first_step(**kw)


def test_anchor_position_changes_structure():
    first = _step()
    nested = _step(
        root={"action": "help", "object": "library",
              "constraints": ["none stated"],
              "constraints_inferred": True})
    assert bench.skeleton_of(first) != bench.skeleton_of(nested)
    for text in (first, nested):
        for anchor in ("village", "library", "book"):
            assert anchor in text


def test_beneficiary_is_outcome_end():
    generic = _step()
    own = _step(who="farmers")
    assert "what farmers count" not in own
    assert "coming back" in own
    assert bench.skeleton_of(generic) != bench.skeleton_of(own)


def test_wall_kind_places_the_wall():
    access = _step(
        root={"action": "help", "object": "village",
              "constraints": ["without internet"],
              "constraints_inferred": False},
        wall="inside 'without internet' (access)",
        stated=True,
        task="help a village library without internet")
    resource = _step(
        root={"action": "help", "object": "village",
              "constraints": ["tight budget"],
              "constraints_inferred": False},
        wall="inside 'tight budget' (resource)",
        stated=True, task="help a village library on a "
        "tight budget")
    assert access.startswith("Inside 'without internet'")
    assert resource.endswith("inside 'tight budget' (resource)")
    assert bench.skeleton_of(access) != \
        bench.skeleton_of(resource)


def test_quantity_is_the_check_scale():
    text = _step(task="help a village library lend books "
                      "to twenty children")
    assert "across twenty children" in text


def test_tier_and_direction_order_the_clauses():
    lived = _step()
    stated = _step(source="request-relation")
    # asker-stated arrow: criterion leads, move follows
    assert stated.split(";")[0] in lived.split(";")[1] \
        or "count" in stated.split(";")[0]
    assert bench.skeleton_of(lived) != \
        bench.skeleton_of(stated)
    outcome = _step(
        op="Build the 'irrigation' trigger so 'farmers' "
           "follows", assoc="farmers")
    assert "only once that trigger exists" in outcome


def test_geometry_tuple_spreads_skeletons():
    texts = [
        _step(),
        _step(root={"action": "help", "object": "library",
                    "constraints": ["none stated"],
                    "constraints_inferred": True}),
        _step(who="farmers"),
        _step(need="competence"),
        _step(task="help a village library lend more books"),
        _step(source="request-relation"),
        _step(uncovered=["village", "library"],
              domain=["village", "library"],
              domp="'village' and 'library'"),
    ]
    skels = [bench.skeleton_of(t) for t in texts]
    assert len(set(skels)) == len(skels), list(zip(texts, skels))
