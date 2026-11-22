from bomagent.catalog.catalog import norm_pn, parse_specs


def test_part_numbers_are_unique_and_normalised(catalog):
    assert len(catalog.parts) > 600
    assert catalog.get("ov-c25-a120").part_number == "OV-C25-A120"
    assert norm_pn("TW 22-PB G10") == "TW22PBG10"


def test_spec_parsing():
    assert parse_specs("CONTACTOR 25A 120VAC COIL") == {"amps": 25.0, "coil": "120VAC"}
    assert parse_specs("OL RELAY 5.5-8A", "overload_relay") == {"range": "5.5-8"}
    assert parse_specs("MCB 3P D20", "circuit_breaker")["curve"] == "D"
    assert parse_specs("PB RED N.C.")["contact"] == "1NC"


def test_search_finds_equivalents_across_manufacturers(catalog):
    hits = catalog.search("CONTACTOR 25A 120VAC COIL", k=3)
    assert {h.part.part_number for h in hits} == {"OV-C25-A120", "TWK25-120A", "QC025Q1"}
    pref = catalog.search("CONTACTOR 25A 120VAC COIL TELWICK", k=1)[0]
    assert pref.part.part_number == "TWK25-120A"


def test_substitutes_and_fuzzy(catalog):
    assert {p.part_number for p in catalog.substitutes("OV-C25-A120")} == {"TWK25-120A", "QC025Q1"}
    top, score = catalog.fuzzy_pn("OV-C25-A12O")[0]  # letter O misread for zero
    assert top.part_number == "OV-C25-A120" and score > 85
