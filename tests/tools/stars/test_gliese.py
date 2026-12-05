"""The Gliese fetch: designations, systems and left-out rows."""

import numpy as np
import pytest
from astropy.table import MaskedColumn, Table

from tools.updaters.stars import gliese
from tools.updaters.stars.gliese import gliese_name
from tools.updaters.stars.validate import MAX_RADIUS_LY

# Barnard's Star, Alpha Centauri A and B, Capella's second giant and
# Mirach, as the catalogue gives them.
_ROWS = {
    "Name": ["Gl 699", "Gl 559", "Gl 559", "Gl 194", "Gl 53.3"],
    "Comp": MaskedColumn(
        ["", "A", "B", "B", ""], mask=[True, False, False, False, True]
    ),
    "RAB1950": ["17 55 23", "14 36 11", "14 36 11", "05 12 59", "01 06 55"],
    "DEB1950": ["+04 33.3", "-60 37.8", "-60 37.8", "+45 57.0", "+35 21.4"],
    "pm": [10.31, 3.689, 3.689, 0.431, 0.208],
    "pmPA": [355.8, 281.1, 281.1, 169.2, 121.6],
    "plx": [545.3, 749.0, 749.0, 79.0, 48.7],
    "e_plx": [1.0, 4.7, 4.7, 4.2, 7.5],
    "Vmag": [9.55, 0.01, 1.34, 0.96, 2.05],
    "Sp": ["M5 V", "G2 V", "K0 V", "G0 III", "M0 IIIe"],
}


def _fetch(monkeypatch, **columns) -> dict[str, dict]:
    table = Table(_ROWS | columns)
    monkeypatch.setattr(gliese, "query_catalogue", lambda *a, **k: table)
    return {s["_catalogue_id"]: s for s in gliese.fetch_gliese(MAX_RADIUS_LY)}


def test_component_is_part_of_designation():
    assert gliese_name("Gl 451", "A") == "Gl 451 A"
    assert gliese_name("Gl 699", "") == "Gl 699"
    assert gliese_name("Gl  866", "AB") == "Gl 866 AB"


def test_component_carries_its_system(monkeypatch):
    stars = _fetch(monkeypatch)
    assert stars["Gl 559 A"]["_gliese_system"] == "Gl 559"
    assert stars["Gl 559 B"]["_gliese_system"] == "Gl 559"
    assert "_gliese_system" not in stars["Gl 699"]


def test_row_another_entry_already_holds_is_left_out(monkeypatch):
    """Capella's Gl 194 B, whose light HIP 24608 already holds."""
    assert "Gl 194 B" not in _fetch(monkeypatch)


def test_weak_parallax_is_marked(monkeypatch):
    """Mirach's is 6.5 standard errors and puts it at 67 ly, not 197."""
    stars = _fetch(monkeypatch)
    assert stars["Gl 53.3"]["_weak_parallax"] is True
    assert not any(
        "_weak_parallax" in stars[cid]
        for cid in ("Gl 699", "Gl 559 A", "Gl 559 B")
    )


@pytest.mark.parametrize(("parallax", "weak"), [(67.2, False), (67.1, True)])
def test_parallax_of_exactly_the_limit_is_not_weak(monkeypatch, parallax, weak):
    """GJ 1228's 67.2 +- 5.6 mas, as the 32-bit floats VizieR sends."""
    rows = len(_ROWS["Name"])
    stars = _fetch(
        monkeypatch,
        plx=np.full(rows, parallax, dtype=np.float32),
        e_plx=np.full(rows, 5.6, dtype=np.float32),
    )
    assert ("_weak_parallax" in stars["Gl 699"]) is weak
