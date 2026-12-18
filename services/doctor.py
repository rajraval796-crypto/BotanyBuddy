"""
doctor.py - the "Plant Doctor": symptoms in, likely causes + fixes out.

It is a small RULE-BASED expert system (no AI needed, easy to explain):
every symptom "votes" for causes with a weight 1-3; causes with the most
votes are shown first.
"""

SYMPTOMS = {
    "yellow_leaves": "Yellowing leaves",
    "brown_tips":    "Brown leaf tips or edges",
    "drooping":      "Drooping or wilting",
    "leaf_drop":     "Leaves dropping off",
    "brown_spots":   "Brown or black spots on leaves",
    "white_powder":  "White powdery coating on leaves",
    "webs_specks":   "Fine webs or tiny specks under leaves",
    "sticky_cotton": "Sticky residue or white cotton-like clusters",
    "leggy":         "Long, stretched, leggy growth",
    "pale_small":    "Pale or unusually small new leaves",
    "no_flowers":    "Not flowering",
    "curling":       "Curling leaves",
    "mushy_stem":    "Mushy stem, soggy soil or bad smell",
    "scorched":      "Bleached or scorched patches",
    "slow_growth":   "Very slow growth",
}

CAUSES = {
    "overwatering": {
        "name": "Overwatering",
        "summary": "Roots sit in wet soil and cannot breathe. The most common houseplant killer.",
        "fixes": ["Let the top 3-4 cm of soil dry out before watering again.",
                  "Make sure the pot has drainage holes and never leave water in the saucer.",
                  "If the soil stays soggy for days, repot into fresh, well-draining mix."],
    },
    "underwatering": {
        "name": "Underwatering",
        "summary": "The plant is not getting enough water to keep its leaves firm.",
        "fixes": ["Water slowly until it drains from the bottom, then empty the saucer.",
                  "Shorten the watering interval in Botany Buddy for this plant.",
                  "Bone-dry soil that repels water: soak the pot in a bucket for 15 minutes."],
    },
    "low_light": {
        "name": "Not enough light",
        "summary": "Without enough light the plant stretches, pales and stops flowering.",
        "fixes": ["Move it closer to a bright window (not into harsh midday sun).",
                  "Rotate the pot weekly so all sides get light.",
                  "Consider a cheap LED grow light in dark rooms."],
    },
    "too_much_sun": {
        "name": "Too much direct sun",
        "summary": "Strong sun burns leaf tissue, leaving bleached or brown patches.",
        "fixes": ["Move it back from the window or hang a sheer curtain.",
                  "Introduce outdoor plants to full sun gradually over a week.",
                  "Trim badly burned leaves - they will not recover."],
    },
    "low_humidity": {
        "name": "Dry air (low humidity)",
        "summary": "Many tropical plants lose moisture faster than roots can supply it in dry rooms.",
        "fixes": ["Group plants together or put the pot on a pebble tray with water.",
                  "Keep away from heaters, AC vents and fans.",
                  "Use a small humidifier for fussy plants."],
    },
    "nutrient_deficiency": {
        "name": "Nutrient deficiency",
        "summary": "Old potting soil runs out of nutrients, causing pale leaves and slow growth.",
        "fixes": ["Feed with a balanced liquid fertiliser every 2-4 weeks in the growing season.",
                  "Botany Buddy now tracks a fertilising schedule for every plant.",
                  "Refresh the top layer of soil with compost."],
    },
    "fertilizer_burn": {
        "name": "Fertiliser burn",
        "summary": "Too much fertiliser salt builds up and scorches the roots and leaf edges.",
        "fixes": ["Flush the soil: water thoroughly 3-4 times and let it drain fully.",
                  "Stop feeding for a month, then use half-strength fertiliser.",
                  "Trim brown leaf edges with clean scissors."],
    },
    "spider_mites": {
        "name": "Spider mites",
        "summary": "Tiny pests that suck sap and spin fine webs, especially in hot, dry rooms.",
        "fixes": ["Rinse the whole plant in the shower, including leaf undersides.",
                  "Wipe leaves with soapy water or spray neem oil weekly for 3 weeks.",
                  "Raise humidity - mites dislike moist air."],
    },
    "sap_insects": {
        "name": "Mealybugs, aphids or scale insects",
        "summary": "Sap-sucking insects leave sticky honeydew and white cottony clusters.",
        "fixes": ["Dab visible bugs with a cotton bud dipped in rubbing alcohol.",
                  "Spray with neem oil or insecticidal soap every 5-7 days.",
                  "Isolate the plant so the pests do not spread."],
    },
    "fungal_disease": {
        "name": "Fungal disease (leaf spot / powdery mildew)",
        "summary": "Fungus thrives on wet leaves and poor air circulation.",
        "fixes": ["Remove affected leaves and throw them away (not in compost).",
                  "Water the soil, not the leaves, and water in the morning.",
                  "Improve airflow; spray a fungicide or a baking-soda solution if it spreads."],
    },
    "root_rot": {
        "name": "Root rot",
        "summary": "Roots have started to rot after long periods of wet soil. Needs quick action.",
        "fixes": ["Slide the plant out and cut away black, mushy roots.",
                  "Repot in fresh dry mix in a clean pot with drainage.",
                  "Water very lightly for the next few weeks."],
    },
    "root_bound": {
        "name": "Root-bound (pot too small)",
        "summary": "Roots fill the pot, leaving little room for soil, water and nutrients.",
        "fixes": ["Check for roots circling the inside or poking out of the drainage holes.",
                  "Repot into a pot 2-5 cm wider - Botany Buddy tracks repotting dates.",
                  "Loosen the root ball gently before replanting."],
    },
    "temperature_stress": {
        "name": "Temperature stress or draughts",
        "summary": "Sudden cold, heat or draughts make plants drop leaves and droop.",
        "fixes": ["Keep plants away from AC vents, heaters and open windows in winter.",
                  "Avoid moving the plant between very different spots too often.",
                  "Most houseplants like a steady 18-27 C."],
    },
}

# symptom -> {cause: weight (1 = possible, 3 = very typical)}
RULES = {
    "yellow_leaves": {"overwatering": 3, "nutrient_deficiency": 2, "underwatering": 1, "low_light": 1, "root_bound": 1},
    "brown_tips":    {"low_humidity": 3, "underwatering": 2, "fertilizer_burn": 2, "temperature_stress": 1},
    "drooping":      {"underwatering": 3, "overwatering": 2, "root_rot": 2, "temperature_stress": 2, "root_bound": 1},
    "leaf_drop":     {"temperature_stress": 3, "overwatering": 2, "underwatering": 2, "low_light": 2},
    "brown_spots":   {"fungal_disease": 3, "too_much_sun": 2, "overwatering": 1, "sap_insects": 1},
    "white_powder":  {"fungal_disease": 3, "sap_insects": 1},
    "webs_specks":   {"spider_mites": 3, "low_humidity": 1},
    "sticky_cotton": {"sap_insects": 3},
    "leggy":         {"low_light": 3},
    "pale_small":    {"nutrient_deficiency": 3, "low_light": 2, "root_bound": 1},
    "no_flowers":    {"low_light": 2, "nutrient_deficiency": 2, "root_bound": 1},
    "curling":       {"underwatering": 2, "too_much_sun": 2, "temperature_stress": 1, "sap_insects": 1, "low_humidity": 1},
    "mushy_stem":    {"root_rot": 3, "overwatering": 3, "fungal_disease": 1},
    "scorched":      {"too_much_sun": 3, "fertilizer_burn": 1},
    "slow_growth":   {"nutrient_deficiency": 2, "root_bound": 2, "low_light": 2, "temperature_stress": 1},
}


def diagnose(selected, limit: int = 4) -> list:
    """
    selected = list of symptom ids. Returns the most likely causes, best first:
    [{"id", "name", "summary", "fixes", "matched": [symptom labels], "strength": 0-100}]
    """
    chosen = [s for s in dict.fromkeys(selected or []) if s in RULES]
    scores, matched = {}, {}
    for s in chosen:
        for cause, weight in RULES[s].items():
            scores[cause] = scores.get(cause, 0) + weight
            matched.setdefault(cause, []).append(SYMPTOMS[s])

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    out = []
    for cause, score in ranked:
        info = CAUSES[cause]
        out.append({
            "id": cause,
            "name": info["name"],
            "summary": info["summary"],
            "fixes": info["fixes"],
            "matched": matched[cause],
            "strength": min(100, round(100 * score / (3 * len(chosen)))),
        })
    return out
