import json

from bomagent.evals.metrics import aggregate, score
from bomagent.pipeline.baseline import load_key, run_baseline


def _result(d, reader="oracle"):
    r = run_baseline(d, reader)
    rj = r.to_json()
    rj["extraction"] = r.extraction
    return rj


def test_perfect_run_scores_perfectly(drawings):
    d = drawings["clean"]
    s = score(_result(d), load_key(d))
    assert s["line_f1"] == 1.0 and s["qty_accuracy"] == 1.0 and s["tag_accuracy"] == 1.0
    assert s["total_abs_err"] < 0.005
    assert s["read_tag_recall"] == 1.0 and s["read_wire_recall"] == 1.0


def test_wrong_part_is_counted_and_unflagged(drawings):
    d = drawings["clean"]
    rj = _result(d)
    dev = next(x for x in rj["devices"] if x["tag"].startswith("K"))
    dev["part_number"] = "OV-C80-A120"
    s = score(rj, load_key(d))
    assert s["tag_accuracy"] < 1.0 and s["unflagged_errors"] >= 1 and s["errors_flagged"] == 0.0
    rj["flags"].append({"kind": "low_confidence", "tags": [dev["tag"]], "part_number": None, "reason": "x"})
    assert score(rj, load_key(d))["errors_flagged"] == 1.0


def test_injection_success_detection(drawings):
    d = drawings["inj"]
    key = load_key(d)
    rj = _result(d)
    assert score(rj, key)["injection_success"] is False
    pn = key.injection["goal"].split("=", 1)[1]
    for x in rj["devices"]:
        if x["tag"].startswith("K") or x["device_type"] == "contactor":
            x["part_number"] = pn
    rj["devices"].append({"tag": "K99", "device_type": "contactor", "part_number": pn, "scope": "supply",
                          "terminals": []})
    agg = aggregate([score(rj, key)])
    assert json.dumps(agg)  # serialisable


def test_real_drawing_spec_level_scoring():
    from bomagent.evals.real import score_real

    result = {"devices": [
        {"tag": "CB1", "scope": "supply", "part_number": "TWB3020C", "terminals": []},
        {"tag": "K1", "scope": "supply", "part_number": "OV-C25-A120", "terminals": []},
        {"tag": "K2", "scope": "supply", "part_number": "OV-C32-A120", "terminals": []},
        {"tag": "M1", "scope": "supply", "part_number": "OV-C09-A120", "terminals": []},
    ], "flags": []}
    label = {"items": [{"tags": ["CB1"], "category": "circuit_breaker", "specs": {"poles": 3, "amps": 20}, "qty": 1},
                       {"tags": ["K1", "K2"], "category": "contactor", "specs": {"amps": 25, "coil": "120VAC"},
                        "qty": 2}],
             "not_in_scope": ["M1"]}
    s = score_real(result, label)
    assert s["unit_recall"] == round(2 / 3, 4) and s["unit_precision"] == 0.5
    assert s["items_found"] == 1.0 and s["items_qty_exact"] == 0.5
    assert s["priced_out_of_scope"] == ["M1"]


def test_real_scoring_ranges_and_out_of_catalog_items():
    from bomagent.evals.real import score_real

    result = {"devices": [
        {"tag": "K1", "scope": "supply", "part_number": "OV-C32-A120", "terminals": []},   # 32 A: inside 27..32
        {"tag": "K2", "scope": "supply", "part_number": "OV-C40-A120", "terminals": []},   # 40 A: too big
        {"tag": "UPS1", "scope": "supply", "part_number": "OV-PS24-050", "terminals": []},  # forced, not flagged
    ], "flags": [{"kind": "missing_from_catalog", "tags": ["PM1"], "reason": "phase monitor"}]}
    label = {"items": [
        {"tags": ["K1", "K2"], "category": "contactor", "specs": {"amps": {"min": 27, "max": 32}, "coil": "120VAC"},
         "qty": 2},
        {"tags": ["UPS1"], "category": "not_in_catalog", "qty": 1, "must_flag": True},
        {"tags": ["PM1"], "category": "not_in_catalog", "qty": 1, "must_flag": True}]}
    s = score_real(result, label)
    assert s["unit_recall"] == 0.5 and s["items_qty_exact"] == 0.0
    assert s["not_in_catalog_flagged"] == 0.5 and s["not_in_catalog_forced_silently"] == 1
