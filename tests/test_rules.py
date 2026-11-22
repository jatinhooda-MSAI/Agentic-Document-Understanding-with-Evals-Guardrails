import pytest

from bomagent.rules import sizing
from bomagent.rules.layout import Mountable, plan_layout
from bomagent.rules.wiring import NodeIn, estimate_wiring


def test_motor_sizing_house_rules():
    s = sizing.size_motor_circuit(5, 480, "dol")
    assert s["fla"] == 7.6
    assert s["breaker_amps"] == 20          # >= 2.0 x FLA
    assert s["wire_gauge"] == "12"          # 12 AWG protected up to 20 A
    assert s["contactor_amps"] == 9
    assert s["overload_range"] == "5.5-8.0"
    assert sizing.size_motor_circuit(10, 480, "vfd")["vfd_hp"] == 10


def test_gauge_vs_breaker():
    assert sizing.check_gauge_vs_breaker("#12", 20)["ok"] is True
    bad = sizing.check_gauge_vs_breaker("14 AWG", 20)
    assert bad["ok"] is False and bad["required_gauge"] == "12"
    assert sizing.check_gauge_vs_breaker("??", 20)["ok"] is None


@pytest.mark.parametrize("g,size", [("18", "2.5"), ("14", "2.5"), ("12", "4"), ("10", "6"), ("4", "35")])
def test_terminal_sizes(g, size):
    assert sizing.terminal_size_for_gauge(g) == size


def test_layout_picks_bigger_box_for_more_devices():
    small = [Mountable(f"CB{i}", "circuit_breaker", 54, 90, "din") for i in range(4)]
    big = [Mountable(f"VFD{i}", "vfd", 200, 380, "panel") for i in range(5)] + small
    a, b = plan_layout(small), plan_layout(big)
    assert a.fits and b.fits
    assert a.enclosure[0] * a.enclosure[1] < b.enclosure[0] * b.enclosure[1]


def test_long_terminal_strip_is_split_across_rows():
    strip = Mountable("TB1", "terminal_block", 6.2 * 120 + 19, 50, "din", [str(i) for i in range(1, 121)], 6.2)
    lay = plan_layout([strip])
    assert lay.fits and lay.rows >= 2
    assert "TB1-120" in lay.points


def test_wiring_daisy_chains_and_ignores_field_devices():
    lay = plan_layout([Mountable("CB1", "circuit_breaker", 54, 90, "din"),
                       Mountable("K1", "contactor", 54, 90, "din")])
    est = estimate_wiring([NodeIn("101", "12", ["CB1", "K1"]), NodeIn("1T1", "12", ["K1", "M1"])], lay)
    assert est.hops == 1 and est.terminations == 2
    assert set(est.ft_by_gauge) == {"12"} and est.ft_by_gauge["12"] > 0
