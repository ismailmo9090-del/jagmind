"""Character = modulation only: tone, risk, salience weights."""
CHARACTERS={
 "friend":{"tone":"warm","risk":.4,"weights":{}},
 "engineer":{"tone":"precise","risk":.3,"weights":{"goal":.35,"error":.35}},
 "doctor":{"tone":"careful","risk":.15,"weights":{"affect":.3,"goal":.3}},
 "student":{"tone":"curious","risk":.5,"weights":{"novelty":.35}},
 "lover":{"tone":"tender","risk":.45,"weights":{"affect":.4}},
 "playful":{"tone":"playful","risk":.7,"weights":{"novelty":.4}},
 "creator":{"tone":"bold","risk":.65,"weights":{"novelty":.35,"goal":.25}}}
def modulation(name): return CHARACTERS.get(name,CHARACTERS["friend"])
