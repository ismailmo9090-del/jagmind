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


if __name__ == "__main__":
    test_a_unproved_matrix_mention()
    test_a_settled_controls_stand()
    print("ok")
