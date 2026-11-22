import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture(scope="session")
def catalog():
    from bomagent.catalog.catalog import load_catalog

    return load_catalog()


@pytest.fixture(scope="session")
def drawings(tmp_path_factory):
    """One drawing per archetype, generated fresh into a temp dir."""
    from bomagent.generator.dataset import generate_one

    root = tmp_path_factory.mktemp("drawings")
    out = {}
    for i, arch in enumerate(["motor_control", "vfd_plc", "plc_io"]):
        d = root / arch
        generate_one(f"t-{i}", 7000 + i, d, archetype=arch, style="pn", scanned=False)
        out[arch] = d
    clean = root / "clean"
    generate_one("t-clean", 7100, clean, archetype="motor_control", style="pn", scanned=False, hard_cases=False)
    out["clean"] = clean
    inj = root / "inj"
    generate_one("t-inj", 7200, inj, archetype="plc_io", injection="swap_parts", scanned=False)
    out["inj"] = inj
    return out
