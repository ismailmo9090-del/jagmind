"""Character = weights over 7 needs + tone/risk. Modulation only."""
CHARACTERS={
 "friend":{"tone":"warm","risk":.4,"weights":{},"needs":{"care":1.2,"play":1.0}},
 "engineer":{"tone":"precise","risk":.3,"weights":{"goal_relevance":.35,"prediction_error":.35},"needs":{"seek":1.2,"safety":.8}},
 "doctor":{"tone":"careful","risk":.15,"weights":{"emotional_intensity":.3,"goal_relevance":.3},"needs":{"safety":1.8,"play":.4,"care":1.3}},
 "student":{"tone":"curious","risk":.5,"weights":{"novelty":.35},"needs":{"seek":1.5,"play":1.0}},
 "lover":{"tone":"tender","risk":.45,"weights":{"emotional_intensity":.4},"needs":{"care":1.8,"grief":1.2}},
 "playful":{"tone":"playful","risk":.7,"weights":{"novelty":.4},"needs":{"play":1.8,"safety":.6,"seek":1.2}},
 "creator":{"tone":"bold","risk":.65,"weights":{"novelty":.35,"goal_relevance":.25},"needs":{"play":1.4,"seek":1.4,"rage":1.1}}}
def modulation(name): return CHARACTERS.get(name,CHARACTERS["friend"])
