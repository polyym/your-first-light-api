"""The HIPPARCOS fetch: archive rows to entries."""

from typing import Any

import pytest
from astropy.table import MaskedColumn, Table

from tools.updaters.retry import FETCH_ATTEMPTS
from tools.updaters.stars.astrometry import min_parallax_mas
from tools.updaters.stars.hipparcos import (
    archive_queries,
    fetch_hipparcos,
    only_by_gaia_query,
)
from tools.updaters.stars.validate import (
    MAX_RADIUS_LY,
    check_reference_matches,
    check_reference_positions,
)

_COLUMNS = (
    "hip",
    "ra",
    "dec",
    "pm_ra",
    "pm_de",
    "plx",
    "e_plx",
    "vmag",
    "sptype",
    "source_id",
    "parallax",
    "parallax_error",
    "ruwe",
    "phot_g_mean_mag",
    "bp_rp",
)

_STAR_COLUMNS = _COLUMNS[:7]
_MATCH_COLUMNS = _COLUMNS[9:]
_MAIN_CATALOGUE_COLUMNS = ("hip", "vmag", "sptype")
_HIP_RANGES = ((0, 40000), (40000, 80000), (80000, 120416))
# What the queries select of a star and of its Gaia DR3 match, and the
# join that gives a star with its match.
_STAR = "n.hip, n.ra, n.dec, n.pm_ra, n.pm_de, n.plx, n.e_plx"
_MATCH = (
    "b.source_id, g.parallax, g.parallax_error, g.ruwe, "
    "g.phot_g_mean_mag, g.bp_rp"
)
_MATCHED_STARS = (
    "FROM public.hipparcos_newreduction AS n "
    "JOIN gaiadr3.hipparcos2_best_neighbour AS b "
    "ON b.original_ext_source_id = n.hip "
    "JOIN gaiadr3.gaia_source AS g ON g.source_id = b.source_id"
)

# Stars as the ESA Gaia archive holds them: the 2007 reduction's
# astrometry, the 1997 catalogue's V and type, and Gaia DR3's match.
# The first three are the updater's reference stars, one in each range
# of HIP numbers.
KAPTEYNS_STAR = (
    24186,
    77.89672072169093,
    -45.004486918583545,
    6505.08,
    -5730.84,
    255.66,
    0.91,
    8.86,
    "M0V",
    4810594479418041856,
    254.19859326384577,
    0.016842743381857872,
    1.170168399810791,
    8.063551902770996,
    2.0266456604003906,
)
GROOMBRIDGE_1830 = (
    57939,
    178.2325680467141,
    37.732808525811585,
    4003.98,
    -5813.62,
    109.99,
    0.41,
    6.42,
    "G8Vp",
    4034171629042489088,
    109.02963997046682,
    0.019686268642544746,
    0.8800590634346008,
    6.1985015869140625,
    1.0016493797302246,
)
BARNARDS_STAR = (
    87937,
    269.45402262789094,
    4.668287809128218,
    -798.58,
    10328.12,
    548.31,
    1.51,
    9.54,
    "sdM4",
    4472832130942575872,
    546.975939730948,
    0.04011635482311249,
    1.084850549697876,
    8.193974494934082,
    2.8336968421936035,
)
# Gaia's match is a source of G 20.95 with no parallax.
ALPHA_CENTAURI_B = (
    71681,
    219.91412459936643,
    -60.83948046402479,
    -3614.39,
    802.98,
    796.92,
    25.9,
    1.35,
    "K1V",
    5877748442128924544,
    None,
    None,
    None,
    20.9486141204834,
    0.6318454742431641,
)
# 160.4 ly by HIPPARCOS. Gaia's match is a G 7.82 neighbour with no
# parallax; the star's own Gaia row, 156.3 ly away, is another source.
BETA_LEPORIS = (
    25606,
    82.06135954367498,
    -20.75923200083838,
    -5.02,
    -86.01,
    20.34,
    0.18,
    2.81,
    "G5II",
    2968097043227107840,
    None,
    None,
    None,
    7.821054458618164,
    0.5291957855224609,
)
# A V 4.5 giant: 20.47 +- 0.21 mas by HIPPARCOS, inside the cut, and
# 20.08 +- 0.11 by Gaia, outside it.
HIP_104459 = (
    104459,
    317.39830365932573,
    -11.371654773631494,
    94.12,
    -14.62,
    20.47,
    0.21,
    4.5,
    "G8III",
    6895103083539482496,
    20.084233986479735,
    0.11367826163768768,
    0.9254082441329956,
    4.251079559326172,
    1.1062934398651123,
)


def _unmatched(*astrometry: float) -> tuple[Any, ...]:
    """A row of V 11.0 and no type, which Gaia DR3 has not matched."""
    return (*astrometry, 11.0, "", None, None, None, None, None, None)


# Gienah, which Gaia DR3 has not matched.
GIENAH = (
    59803,
    183.95194934889173,
    -17.54198358562747,
    -158.61,
    21.86,
    21.23,
    0.2,
    2.58,
    "B8III",
    None,
    None,
    None,
    None,
    None,
    None,
)
# The eight entries SPURIOUS_HIP_IDS leaves out. HIP 21000 has a Gaia
# match, at 662 ly.
SPURIOUS = [
    (
        21000,
        67.552166,
        5.298527,
        97.46,
        119.01,
        93.67,
        7.62,
        9.83,
        "F8+...",
        3285409673726608768,
        4.926266717890942,
        0.0155634,
        0.92993,
        10.312016487121582,
        0.8202075958251953,
    ),
    _unmatched(82724, 253.632249, -62.400219, 322.48, 221.6, 270.53, 43.44),
    _unmatched(82725, 253.633962, -62.403732, 280.74, 189.74, 241.17, 33.78),
    _unmatched(85605, 262.40079, 24.653227, 86.61, 286.28, 146.84, 29.81),
    _unmatched(98681, 300.649406, -50.04938, 415.22, -293.0, 64.26, 22.65),
    _unmatched(114110, 346.662031, -14.872404, 97.84, 56.37, 208.16, 34.01),
    _unmatched(114176, 346.831371, -32.268191, -257.87, -5.0, 110.72, 45.94),
    _unmatched(10529, 33.91874, 67.677813, 518.48, -311.93, 47.8, 5.03),
]


# The stars the archive stand-in always holds, so that every query, in
# every range, has rows to return.
_HELD = (
    KAPTEYNS_STAR,
    GROOMBRIDGE_1830,
    BARNARDS_STAR,
    ALPHA_CENTAURI_B,
    BETA_LEPORIS,
    HIP_104459,
    GIENAH,
)


def _table(columns: tuple[str, ...], stars: list[dict[str, Any]]) -> Table:
    """Some columns of stars, a missing value masked as the archive's NULL."""
    return Table(
        {
            name: MaskedColumn(
                [0 if star[name] is None else star[name] for star in stars],
                mask=[star[name] is None for star in stars],
            )
            for name in columns
        }
    )


def _row(base: tuple[Any, ...], **changes: Any) -> tuple[Any, ...]:
    values = dict(zip(_COLUMNS, base, strict=True)) | changes
    return tuple(values[name] for name in _COLUMNS)


def _answers(*rows: tuple[Any, ...]) -> list[Table]:
    """The archive's answer to each query, in the order the fetch asks.

    The archive holds the stars of ``_HELD`` and the rows given, a row
    taking the place of a star of the same HIP number.
    """
    held = {row[0]: row for row in (*_HELD, *rows)}
    stars = [dict(zip(_COLUMNS, row, strict=True)) for row in held.values()]
    near_cut = [s for s in stars if s["plx"] + 3 * s["e_plx"] > 20.38475]
    matches = [s for s in near_cut if s["source_id"] is not None]
    by_gaia = [s for s in stars if (s["parallax"] or 0.0) > 20.38475]
    only_by_gaia = [s for s in by_gaia if s not in near_cut]

    def in_ranges(
        some: list[dict[str, Any]], columns: tuple[str, ...]
    ) -> list[Table]:
        return [
            _table(columns, [s for s in some if low < s["hip"] <= high])
            for low, high in _HIP_RANGES
        ]

    answers = [
        _table(_STAR_COLUMNS, near_cut),
        *in_ranges(matches, ("hip", *_MATCH_COLUMNS)),
        _table(("hip",), by_gaia),
        *in_ranges(stars, _MAIN_CATALOGUE_COLUMNS),
    ]
    if only_by_gaia:
        answers.append(_table((*_STAR_COLUMNS, *_MATCH_COLUMNS), only_by_gaia))
    return answers


def _fetch(archive: Any, *rows: tuple[Any, ...]) -> dict[int, dict[str, Any]]:
    """The entries the fetch makes of the rows given, by HIP number."""
    archive.answers = _answers(*rows)
    given = {row[0] for row in rows}
    return {
        s["_hip_id"]: s
        for s in fetch_hipparcos(MAX_RADIUS_LY)
        if s["_hip_id"] in given
    }


def test_queries_take_every_star_that_may_be_inside_160_ly():
    """Three standard errors of a 2007 parallax, or Gaia's parallax.

    The query from the Gaia side joins on an expression and returns
    the HIP number alone: joined on the source ID itself, it outlasts
    the minute the archive gives it.
    """
    near_cut = (
        "FROM public.hipparcos_newreduction AS n "
        "WHERE n.plx + 3 * n.e_plx > 20.38475"
    )
    by_gaia = (
        "FROM gaiadr3.gaia_source AS g "
        "JOIN gaiadr3.hipparcos2_best_neighbour AS b "
        "ON b.source_id = g.source_id + 0 "
        "WHERE g.parallax > 20.38475"
    )
    stars, _, stars_by_gaia, _ = archive_queries(
        min_parallax_mas(MAX_RADIUS_LY)
    )
    assert stars == [
        (f"SELECT {_STAR} {near_cut}", f"SELECT COUNT(*) {near_cut}")
    ]
    assert stars_by_gaia == [
        (
            f"SELECT b.original_ext_source_id AS hip {by_gaia}",
            f"SELECT COUNT(*) {by_gaia}",
        )
    ]


def test_matches_and_the_1997_catalogue_are_asked_for_in_three_ranges():
    """Every HIP number is in one range: the largest is 120416.

    The matches are those of the stars the first query takes, by inner
    joins, which the archive runs faster than outer ones.
    """
    matches = f"{_MATCHED_STARS} WHERE n.plx + 3 * n.e_plx > 20.38475 AND"
    main_catalogue = "FROM public.hipparcos AS h WHERE"
    ranges = [
        "{0} > 0 AND {0} <= 40000",
        "{0} > 40000 AND {0} <= 80000",
        "{0} > 80000 AND {0} <= 120416",
    ]
    _, match_queries, _, main_catalogue_queries = archive_queries(
        min_parallax_mas(MAX_RADIUS_LY)
    )
    assert match_queries == [
        (
            f"SELECT n.hip, {_MATCH} {matches} {hip_range.format('n.hip')}",
            f"SELECT COUNT(*) {matches} {hip_range.format('n.hip')}",
        )
        for hip_range in ranges
    ]
    assert main_catalogue_queries == [
        (
            f"SELECT h.hip, h.vmag, h.sptype {main_catalogue} "
            f"{hip_range.format('h.hip')}",
            f"SELECT COUNT(*) {main_catalogue} {hip_range.format('h.hip')}",
        )
        for hip_range in ranges
    ]


def test_query_for_the_stars_only_gaia_puts_inside_names_them():
    """Two of the seven: HIP 43813 and HIP 81594."""
    rows = f"{_MATCHED_STARS} WHERE n.hip IN (43813, 81594)"
    assert only_by_gaia_query([43813, 81594]) == (
        f"SELECT {_STAR}, {_MATCH} {rows}",
        f"SELECT COUNT(*) {rows}",
    )


def test_every_query_is_sent_with_its_count(archive, retry_waits):
    archive.answers = _answers()
    fetch_hipparcos(MAX_RADIUS_LY)
    queries = [
        query
        for part in archive_queries(min_parallax_mas(MAX_RADIUS_LY))
        for query in part
    ]
    assert archive.queries == [adql for adql, _ in queries]
    assert archive.count_queries == [count_adql for _, count_adql in queries]


def test_answers_are_joined_into_one_row_for_each_star(archive, retry_waits):
    """The reference stars, one in each range of HIP numbers.

    Each needs its 2007 row for its position, its match for its Gaia
    ID and its 1997 row for its type.
    """
    archive.answers = _answers()
    stars = fetch_hipparcos(MAX_RADIUS_LY)
    assert check_reference_positions(stars, "hipparcos") == []
    assert check_reference_matches(stars) == []
    types = {s["_hip_id"]: s["spectral_type"] for s in stars}
    assert [types[hip] for hip in (24186, 57939, 87937)] == [
        "M0V",
        "G8Vp",
        "sdM4",
    ]


def test_stars_are_listed_once_each_in_hip_order(archive, retry_waits):
    """The reference stars are inside the cut by both parallaxes."""
    archive.answers = _answers()
    stars = fetch_hipparcos(MAX_RADIUS_LY)
    assert [s["_hip_id"] for s in stars] == [
        24186,
        25606,
        57939,
        59803,
        71681,
        87937,
        104459,
    ]


def test_star_only_gaia_puts_inside_is_asked_for_and_kept(archive, retry_waits):
    """A star whose 2007 parallax is beyond reach: 18.0 +- 0.21 mas."""
    stars = _fetch(archive, _row(BARNARDS_STAR, plx=18.0, e_plx=0.21))
    assert archive.queries[-1] == only_by_gaia_query([87937])[0]
    assert stars[87937]["distance_ly"] == pytest.approx(5.9629, abs=1e-4)
    # Its 1997 row is joined to it as to the others.
    assert stars[87937]["spectral_type"] == "sdM4"


def test_star_with_no_1997_row_is_kept_without_a_type(archive, retry_waits):
    """Gienah, as if the 1997 catalogue lacked it."""
    answers = _answers()
    # The second range of the 1997 catalogue, which holds HIP 59803.
    answers[6] = answers[6][answers[6]["hip"] != GIENAH[0]]
    archive.answers = answers
    stars = {s["_hip_id"]: s for s in fetch_hipparcos(MAX_RADIUS_LY)}
    assert stars[GIENAH[0]]["spectral_type"] == ""


@pytest.mark.filterwarnings("error")
def test_catalogues_join_quietly_on_a_column_they_describe_differently(
    archive, retry_waits
):
    """The archive's descriptions of the HIP number in the two tables."""
    answers = _answers()
    for answer in answers[:4]:
        answer["hip"].description = "Hipparcos identifier"
    for answer in answers[5:]:
        answer["hip"].description = "Identifier (HIP number) (H1)"
    archive.answers = answers
    assert len(fetch_hipparcos(MAX_RADIUS_LY)) == len(_HELD)


@pytest.mark.parametrize(
    ("answered", "part"),
    [(2, "Gaia match"), (4, "Gaia parallax"), (7, "1997 catalogue")],
)
def test_one_failed_answer_gives_no_stars(
    archive, retry_waits, capsys, answered, part
):
    """A range of matches, the stars by Gaia's parallax, a range of types."""
    archive.answers = [*_answers()[:answered], ConnectionError("timed out")]
    assert fetch_hipparcos(MAX_RADIUS_LY) == []
    out = capsys.readouterr().out
    assert f"HIPPARCOS ({part}) archive query failed: timed out" in out


def test_no_answer_for_the_stars_only_gaia_puts_inside_gives_no_stars(
    archive, retry_waits, capsys
):
    answers = _answers(_row(BARNARDS_STAR, plx=18.0, e_plx=0.21))
    archive.answers = [*answers[:-1], ConnectionError("timed out")]
    assert fetch_hipparcos(MAX_RADIUS_LY) == []
    out = capsys.readouterr().out
    assert "(inside by Gaia alone) archive query failed: timed out" in out


def test_failed_first_query_stops_the_fetch(archive, retry_waits, capsys):
    archive.answers = [ConnectionError("timed out")]
    assert fetch_hipparcos(MAX_RADIUS_LY) == []
    assert len(archive.queries) == FETCH_ATTEMPTS
    out = capsys.readouterr().out
    assert "HIPPARCOS (2007 parallax) archive query failed: timed out" in out


def test_row_becomes_an_entry_at_its_gaia_match_s_distance(
    archive, retry_waits
):
    barnard = _fetch(archive, BARNARDS_STAR)[87937]
    assert barnard["name"] == "Barnard's Star"
    assert barnard["_gaia_id"] == "4472832130942575872"
    # Gaia's 546.98 mas, not the 2007 reduction's 548.31.
    assert barnard["distance_ly"] == pytest.approx(5.9629, abs=1e-4)
    assert barnard["spectral_type"] == "sdM4"
    # Its J2000 position, 10 arcsec a year from where HIPPARCOS saw it.
    assert barnard["ra_deg"] == pytest.approx(269.45208, abs=1e-4)
    assert barnard["dec_deg"] == pytest.approx(4.69336, abs=1e-4)


def test_row_with_no_gaia_match_keeps_its_2007_distance(archive, retry_waits):
    """Gienah, which Gaia DR3 does not match: 21.23 +- 0.20 mas."""
    stars = _fetch(archive, GIENAH)
    assert stars[59803]["distance_ly"] == pytest.approx(153.63, abs=0.01)
    assert stars[59803]["spectral_type"] == "B8III"
    assert "_gaia_id" not in stars[59803]


def test_star_gaia_puts_beyond_the_cut_is_kept_for_the_merge_to_drop(
    archive, retry_waits
):
    """HIP 104459: 159.3 ly by HIPPARCOS, 162.4 by Gaia.

    Leaving it out here would keep any Gliese row of it, unjoined, at
    the Gliese distance.
    """
    star = _fetch(archive, HIP_104459)[104459]
    assert star["distance_ly"] == pytest.approx(162.39, abs=0.01)
    assert star["_gaia_id"] == "6895103083539482496"


@pytest.mark.parametrize(
    "changes",
    [
        {"ruwe": 1.5, "parallax_error": 1.5},
        {"parallax_error": 4.5},
        {"parallax": None, "parallax_error": None},
    ],
    ids=["fails-the-ruwe-rule", "under-5-errors", "no-parallax"],
)
def test_match_with_an_unsound_parallax_is_no_match(
    archive, retry_waits, changes
):
    """HIP 104459 stays, at the 2007 distance."""
    stars = _fetch(archive, _row(HIP_104459, **changes))
    assert stars[104459]["distance_ly"] == pytest.approx(159.33, abs=0.01)
    assert "_gaia_id" not in stars[104459]


def test_match_of_another_brightness_is_no_match(archive, retry_waits):
    """Alpha Centauri B, V 1.35, against Gaia's G 20.95 source."""
    sound = {"parallax": 747.0, "parallax_error": 0.1, "ruwe": 1.0}
    stars = _fetch(archive, _row(ALPHA_CENTAURI_B, **sound))
    assert "_gaia_id" not in stars[71681]


@pytest.mark.parametrize(
    ("gmag", "matched"), [(10.14, True), (10.16, False)], ids=["1.99", "2.01"]
)
def test_match_must_be_within_2_magnitudes_of_v(
    archive, retry_waits, gmag, matched
):
    """Barnard's Star at BP-RP 2.83, where Gaia's G is 1.39 under V."""
    stars = _fetch(archive, _row(BARNARDS_STAR, phot_g_mean_mag=gmag))
    assert ("_gaia_id" in stars[87937]) is matched


@pytest.mark.parametrize("missing", ["vmag", "phot_g_mean_mag"])
def test_match_with_a_missing_magnitude_counts(archive, retry_waits, missing):
    stars = _fetch(archive, _row(BARNARDS_STAR, **{missing: None}))
    assert stars[87937]["_gaia_id"] == "4472832130942575872"


def test_star_just_beyond_the_cut_by_hipparcos_is_kept_for_the_merge(
    archive, retry_waits
):
    """Beta Leporis, at 160.4 ly, until its own Gaia row places it."""
    stars = _fetch(archive, BETA_LEPORIS)
    assert stars[25606]["distance_ly"] == pytest.approx(160.35, abs=0.01)
    assert "_gaia_id" not in stars[25606]


def test_spurious_entries_are_left_out(archive, retry_waits):
    """HIP 21000's Gaia match, at 662 ly, would keep it for the merge.

    Three others, with 2007 parallaxes under five standard errors, would
    leave without the list.
    """
    stars = _fetch(archive, *SPURIOUS, BARNARDS_STAR)
    assert list(stars) == [87937]


def test_weak_2007_parallax_with_no_match_is_left_out(archive, retry_waits):
    stars = _fetch(archive, _unmatched(1, 10.0, 10.0, 0.0, 0.0, 30.0, 7.0))
    assert stars == {}


@pytest.mark.filterwarnings("error")
def test_weak_2007_parallax_gives_way_to_the_gaia_match_quietly(
    archive, retry_waits
):
    """HIP 81594, -6.97 +- 6.69 mas, comes in through its Gaia match."""
    stars = _fetch(archive, _row(BARNARDS_STAR, plx=-6.97, e_plx=6.69))
    assert stars[87937]["distance_ly"] == pytest.approx(5.9629, abs=1e-4)
