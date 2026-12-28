"""Loop99-46: places capacity (seats/berths count places,
demand counts people) + paired controls."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d


def batch(q, words):
    return [o for o in d.operator_candidates(
        q, d.problem_root(q, words, []), words, [])
        if o["operator"] == "batch-by-capacity"]


q = ("A minibus has 14 seats. 95 pupils must reach the "
     "museum. How many trips are needed, and how many "
     "seats are empty on the last trip?")
c = batch(q, ["minibus", "seat", "pupil", "trip"])
assert c and c[0]["derived"]["trips"] == 7, c
assert c[0]["derived"]["final_load"] == 11
assert c[0]["derived"]["spare_capacity"] == 3
assert "3 seats empty" in c[0]["text"]
print("places capacity OK", c[0]["text"][:80])

# noun swap: berths/passengers parse as nouns, not units
q2 = ("A ferry has 40 berths. 130 passengers must cross. "
      "How many trips are needed, and how many berths are "
      "empty on the last trip?")
c2 = batch(q2, ["ferry", "berth", "passenger", "trip"])
assert c2 and c2[0]["derived"]["trips"] == 4, c2
assert c2[0]["derived"]["spare_capacity"] == 30
print("berth swap OK")

# control: seats beside a headcount, no trips asked -> none
q3 = ("A hall has 36 seats and 214 students attend the "
      "school. What is a school used for?")
assert batch(q3, ["hall", "seat", "student", "school"]) == []
print("hall control OK")
print("ALL OK")
