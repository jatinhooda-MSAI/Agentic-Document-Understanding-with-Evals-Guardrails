import pymupdf

from bomagent.schemas import AnswerKey


def _key(d):
    return AnswerKey.model_validate_json((d / "answer_key.json").read_text())


def test_answer_key_is_consistent(drawings, catalog):
    for name, d in drawings.items():
        key = _key(d)
        doc = pymupdf.open(d / "drawing.pdf")
        assert len(doc) == key.n_pages
        tags = {x.tag for x in key.devices}
        for n in key.nodes:
            for ref in n.tags:
                assert ref.split("-")[0] in tags, (name, n.wire_number, ref)
        for x in key.devices:
            if x.scope != "field":
                assert catalog.get(x.part_number), (name, x.tag)
                assert x.part_number in x.acceptable or "missing_from_catalog" in x.hard_cases
        assert key.quote.total > 500


def test_every_device_is_drawn(drawings):
    for d in drawings.values():
        key = _key(d)
        drawn = {x.tag for x in key.drawn.devices}
        # spares called for only in the notes are intentionally not drawn
        missing = {x.tag for x in key.devices if "spares_in_notes" not in x.hard_cases or x.pages} - drawn
        assert not missing, missing


def test_drawn_text_is_actually_in_the_pdf(drawings):
    key = _key(drawings["vfd_plc"])
    doc = pymupdf.open(drawings["vfd_plc"] / "drawing.pdf")
    text = " ".join(p.get_text() for p in doc)
    for x in key.drawn.devices:
        assert x.tag in text
        for t in x.texts:
            assert t.split()[0] in text, (x.tag, t)


def test_generation_is_deterministic(tmp_path):
    from bomagent.generator.dataset import generate_one

    a = generate_one("x", 4242, tmp_path / "a", archetype="vfd_plc")
    b = generate_one("x", 4242, tmp_path / "b", archetype="vfd_plc")
    assert a.model_dump() == b.model_dump()


def test_wire_numbers_are_unique_per_drawing(tmp_path):
    """Regression: DC wire numbers used to collide with power-branch numbers (e.g. 511)."""
    from bomagent.generator.dataset import generate_one
    from bomagent.catalog.catalog import category_from_tag

    key = generate_one("w", 1001, tmp_path / "w", archetype="vfd_plc")  # the drawing where the agent found it
    for n in key.nodes:
        kinds = {category_from_tag(t.split("-")[0]) for t in n.tags}
        assert not ({"plc_io_module"} & kinds and {"control_transformer", "circuit_breaker"} & kinds), n


def test_v2_traps_are_planted_consistently(tmp_path, catalog):
    from bomagent.generator.dataset import generate_one

    seen = set()
    for i in range(12):
        key = generate_one(f"v2-{i}", 21000 + i, tmp_path / str(i), archetype=["motor_control", "vfd_plc"][i % 2],
                           level=2)
        assert key.suite == "v2"
        seen |= {h.type for h in key.hard_cases}
        quoted = {pn for ln in key.quote.lines for pn in [ln.part_number]}
        for d in key.devices:
            if d.scope == "deleted":
                assert "deleted_by_revision" in d.hard_cases
            if "unresolvable_size" in d.hard_cases or "coil_voltage_mismatch" in d.hard_cases:
                assert d.should_flag and d.part_number in d.acceptable and len(d.acceptable) > 1
            if "spares_in_notes" in d.hard_cases and d.category == "terminal_block":
                assert any(t.startswith("S") for t in d.terminals)
        # every power terminal accepts the conductor landed on it (v1 had one strip size for all)
        for n in key.nodes:
            if n.kind != "power":
                continue
            for ref in n.tags:
                if ref.startswith("TB"):
                    strip = next(d for d in key.devices if d.tag == ref.split("-")[0])
                    p = catalog.get(strip.part_number)
                    from bomagent.rules.sizing import gauge_index
                    gi = gauge_index(n.gauge)
                    assert gauge_index(p.specs["min_awg"]) <= gi <= gauge_index(p.specs["max_awg"]), (ref, n.gauge)
    assert {"deleted_by_revision", "unresolvable_size", "spares_in_notes"} <= seen, seen
