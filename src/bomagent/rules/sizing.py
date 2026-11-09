"""Deterministic sizing rules. The generator uses these to pick the true parts,
and the agent can call them as tools, so both sides apply the same house rules."""

from __future__ import annotations

import math

from . import tables as T


class SizingError(ValueError):
    pass


def _next_at_least(value: float, choices: list[float]) -> float:
    for c in choices:
        if c >= value - 1e-9:
            return c
    raise SizingError(f"no standard size >= {value} in {choices}")


def gauge_index(g: str) -> int:
    return T.GAUGES.index(str(g))


def normalize_gauge(text: str | None) -> str | None:
    """'#12', '12 AWG', '12AWG', 'AWG 12', '1/0' -> '12' / '1/0'. None if unparseable."""
    if text is None:
        return None
    s = str(text).upper().replace("AWG", " ").replace("#", " ").replace("GA", " ").strip()
    for tok in s.split():
        if tok in T.GAUGES:
            return tok
    return None


def motor_fla(hp: float, voltage: int) -> float:
    try:
        return T.MOTOR_FLA[int(voltage)][float(hp) if hp % 1 else int(hp)]
    except KeyError as e:
        raise SizingError(f"no FLA for {hp} HP at {voltage} V") from e


def gauge_for_ocpd(amps: float) -> str:
    """Smallest conductor whose max protective device rating covers ``amps``."""
    for g in T.GAUGES[2:]:  # power wiring minimum 14 AWG
        if T.MAX_OCPD_FOR_GAUGE[g] >= amps:
            return g
    raise SizingError(f"no gauge for {amps} A")


def breaker_for_motor(fla: float) -> int:
    return int(_next_at_least(max(2.0 * fla, 3.0), T.STANDARD_BREAKER_AMPS))


def contactor_for_motor(fla: float) -> int:
    return int(_next_at_least(fla, T.CONTACTOR_AMPS))


def overload_for_motor(fla: float) -> tuple[float, float]:
    containing = [r for r in T.OVERLOAD_RANGES if r[0] <= fla <= r[1]]
    if not containing:
        raise SizingError(f"no overload range contains {fla} A")
    return min(containing, key=lambda r: abs((r[0] + r[1]) / 2 - fla))


def vfd_for_motor(hp: float, voltage: int) -> float:
    return _next_at_least(hp, T.VFD_HP[int(voltage)])


def size_motor_circuit(hp: float, voltage: int, starter: str = "dol") -> dict:
    """Everything a motor branch needs, by house rules."""
    fla = motor_fla(hp, voltage)
    cb = breaker_for_motor(fla)
    out = {
        "hp": hp,
        "voltage": int(voltage),
        "fla": fla,
        "breaker_amps": cb,
        "wire_gauge": gauge_for_ocpd(cb),
        "terminal_min_gauge": gauge_for_ocpd(cb),
    }
    if starter == "dol":
        out["contactor_amps"] = contactor_for_motor(fla)
        lo, hi = overload_for_motor(fla)
        out["overload_range"] = f"{lo}-{hi}"
    else:
        out["vfd_hp"] = vfd_for_motor(hp, voltage)
    return out


TB_MAX_AWG = [("2.5", "14"), ("4", "12"), ("6", "10"), ("10", "8"), ("16", "6"), ("35", "2")]


def terminal_size_for_gauge(gauge: str) -> str:
    """Smallest feed-through terminal (mm2) that accepts the given wire gauge."""
    g = normalize_gauge(gauge) or "14"
    for size, max_awg in TB_MAX_AWG:
        if gauge_index(max_awg) >= gauge_index(g):
            return size
    raise SizingError(f"no terminal for #{gauge}")


def disconnect_for_load(total_fla: float) -> int:
    return int(_next_at_least(1.25 * total_fla, T.DISCONNECT_AMPS))


def pdb_for_disconnect(amps: int) -> int:
    return int(_next_at_least(amps, T.PDB_AMPS))


def transformer_va(n_contactor_coils: int, n_relays_ac: int, n_pilot_ac: int, ps_watts: float) -> int:
    load = (n_contactor_coils * T.VA_PER_CONTACTOR_COIL + n_relays_ac * T.VA_PER_RELAY_COIL
            + n_pilot_ac * T.VA_PER_PILOT_LIGHT + ps_watts / T.PS_EFFICIENCY)
    return int(_next_at_least(1.25 * load, T.TRANSFORMER_VA))


def power_supply_amps(dc_loads: dict[str, int]) -> float:
    amps = sum(T.DC_AMPS.get(k, 0.0) * n for k, n in dc_loads.items())
    return _next_at_least(max(1.25 * amps, 1.0), T.PS_AMPS)


def check_gauge_vs_breaker(gauge: str, breaker_amps: float) -> dict:
    """House rule: a conductor must be protected by its breaker."""
    g = normalize_gauge(gauge)
    if g is None:
        return {"ok": None, "reason": f"unreadable gauge {gauge!r}"}
    limit = T.MAX_OCPD_FOR_GAUGE[g]
    ok = breaker_amps <= limit
    return {
        "ok": ok,
        "gauge": g,
        "breaker_amps": breaker_amps,
        "max_breaker_for_gauge": limit,
        "required_gauge": gauge_for_ocpd(breaker_amps),
        "reason": "ok" if ok else f"#{g} AWG is protected up to {limit} A but breaker is {breaker_amps:g} A",
    }


def mm_to_ft(mm: float) -> float:
    return mm / 304.8


def round_up(x: float, step: float = 1.0) -> float:
    return math.ceil(x / step) * step
