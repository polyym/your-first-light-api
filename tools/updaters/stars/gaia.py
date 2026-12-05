"""Gaia DR3: most of the catalogue, with the best parallaxes.

The rows come from the ESA Gaia archive by ADQL rather than from
VizieR, whose mirrors refuse an all-sky cut on parallax alone and ask
for a target position, so only its primary host could ever serve it.
"""

from typing import Any

import numpy as np

from tools.updaters.retry import with_retries
from tools.updaters.stars.astrometry import (
    GAIA_DR3_EPOCH_JD,
    min_parallax_mas,
    propagate_to_j2000,
)
from tools.updaters.stars.entry import Star, catalogue_entry
from tools.updaters.stars.photometry import (
    MISSING_MAGNITUDE,
    estimate_spectral_class,
    gaia_g_to_v,
)
from tools.updaters.stars.vizier import (
    float_column,
    magnitude_cell,
    row_distance_ly,
)

ARCHIVE_TABLE = "gaiadr3.gaia_source"
# The Gaia Catalogue of Nearby Stars (Gaia Collaboration, Smart et al.
# 2021) lists the Gaia EDR3 sources within 100 pc whose astrometry it
# found reliable, and DR3 keeps EDR3's source IDs and astrometry. A
# faint source in a crowded field can have a parallax that is wrong by
# many standard errors: such rows gather towards the Galactic centre,
# where real neighbours do not, and the catalogue leaves nearly all
# of them out. It is asked for on its own, since a join of the two
# tables can outlast the 60 s the archive gives an anonymous job.
NEARBY_STARS_TABLE = "external.gaiaedr3_gcns_main_1"
_COLUMNS = (
    "source_id",
    "ra",
    "dec",
    "pmra",
    "pmdec",
    "parallax",
    "parallax_error",
    "phot_g_mean_mag",
    "bp_rp",
    "ruwe",
)
# Above this renormalised unit weight error the single-star astrometric
# solution does not fit the observations (Lindegren et al. 2018,
# GAIA-C3-TN-LU-LL-124). Most such rows are unresolved binaries whose
# parallaxes are sound, so only a row whose parallax is also weak is
# left out: those with a parallax under 20 standard errors move across
# the sky at a median 2.6 km/s, as distant stars with spurious
# parallaxes would, against 27 km/s for the rest. The nearby-stars
# list leaves nearly all of those out of the Gaia rows; the rule
# also judges the Gaia match of a HIPPARCOS star.
MAX_RUWE = 1.4
MIN_PARALLAX_SNR_AT_HIGH_RUWE = 20


def reliable_parallax(ruwe: float, parallax_snr: float) -> bool:
    """Whether a Gaia parallax passes the RUWE rule.

    It does when the solution fits (RUWE at most ``MAX_RUWE``) or the
    parallax is at least ``MIN_PARALLAX_SNR_AT_HIGH_RUWE`` standard
    errors. A value missing as NaN counts against the row.
    """
    # NaN fails every comparison, so each test passes only a value
    # that is there.
    return ruwe <= MAX_RUWE or parallax_snr >= MIN_PARALLAX_SNR_AT_HIGH_RUWE


def archive_query(min_parallax: float) -> str:
    """The ADQL for every Gaia DR3 source with a larger parallax in mas.

    The rows are ordered by source ID, so every run reads them in the
    same order.
    """
    return (
        f"SELECT {', '.join(_COLUMNS)} FROM {ARCHIVE_TABLE} "
        f"WHERE parallax > {min_parallax} ORDER BY source_id"
    )


def archive_count_query(min_parallax: float) -> str:
    """The ADQL counting the rows that ``archive_query`` should return."""
    return (
        f"SELECT COUNT(*) FROM {ARCHIVE_TABLE} WHERE parallax > {min_parallax}"
    )


def nearby_stars_query(min_parallax: float) -> str:
    """The ADQL for the listed sources with a larger parallax in mas.

    The table's parallaxes are those of ``ARCHIVE_TABLE``, so the cut
    takes the same sources from both.
    """
    return (
        f"SELECT source_id FROM {NEARBY_STARS_TABLE} "
        f"WHERE parallax > {min_parallax}"
    )


def nearby_stars_count_query(min_parallax: float) -> str:
    """The ADQL counting the rows ``nearby_stars_query`` should return."""
    return (
        f"SELECT COUNT(*) FROM {NEARBY_STARS_TABLE} "
        f"WHERE parallax > {min_parallax}"
    )


class IncompleteAnswerError(Exception):
    """The archive did not send every matching row exactly once."""


def fetch_gaia(max_dist_ly: float) -> list[Star]:
    """Fetches the Gaia DR3 stars within ``max_dist_ly`` light-years.

    Positions are the catalogue's ICRS values at epoch J2016.0,
    propagated to J2000.0 with its proper motions. Rows whose source
    ``NEARBY_STARS_TABLE`` does not list are left out. So are rows
    whose RUWE is above ``MAX_RUWE`` when their parallax is under
    ``MIN_PARALLAX_SNR_AT_HIGH_RUWE`` standard errors, and a missing
    RUWE or parallax error counts against a row. G magnitudes
    become approximate V magnitudes where the BP-RP colour allows, and
    keep band "G" otherwise. Gaia gives no MK types, so spectral types
    are estimates from colour and absolute magnitude. Each entry also
    carries its source ID in ``_gaia_id``.

    Returns:
        The entries, or an empty list when either query failed. No
        other catalogue stands in for Gaia: the fetch guard then fails
        the run.
    """
    min_parallax = min_parallax_mas(max_dist_ly)
    print(f"[3/4] Querying Gaia DR3 (parallax > {min_parallax} mas)...")
    table = query_archive(
        "Gaia",
        archive_query(min_parallax),
        archive_count_query(min_parallax),
        "source_id",
    )
    if table is None:
        return []
    listed = query_archive(
        "Gaia nearby stars",
        nearby_stars_query(min_parallax),
        nearby_stars_count_query(min_parallax),
        "source_id",
    )
    if listed is None:
        return []
    nearby = {int(source_id) for source_id in listed["source_id"]}

    ra_j2000, dec_j2000 = propagate_to_j2000(
        float_column(table, "ra"),
        float_column(table, "dec"),
        float_column(table, "pmra"),
        float_column(table, "pmdec"),
        float_column(table, "parallax"),
        GAIA_DR3_EPOCH_JD,
    )
    bp_rp_col = float_column(table, "bp_rp")
    # Gaia gives every source with a parallax a RUWE and a parallax
    # error. One that came without reads as NaN, which counts against
    # the row.
    ruwe_col = float_column(table, "ruwe")
    snr_col = float_column(table, "parallax") / float_column(
        table, "parallax_error"
    )
    stars = []
    unlisted = 0
    unreliable = 0
    for i, row in enumerate(table):
        if int(row["source_id"]) not in nearby:
            unlisted += 1
            continue
        if not reliable_parallax(ruwe_col[i], snr_col[i]):
            unreliable += 1
            continue
        distance_ly = row_distance_ly(row, "parallax", "parallax_error")
        if distance_ly is None:
            continue
        gmag = magnitude_cell(row["phot_g_mean_mag"])
        bp_rp = float(bp_rp_col[i]) if np.isfinite(bp_rp_col[i]) else None
        spectral_type = estimate_spectral_class(
            bp_rp,
            gmag,
            distance_ly,
            parallax_snr=float(snr_col[i]),
        )
        source_id = str(row["source_id"])
        v_est = gaia_g_to_v(gmag, bp_rp) if gmag != MISSING_MAGNITUDE else None
        star = catalogue_entry(
            name=f"Gaia DR3 {source_id}",
            distance_ly=distance_ly,
            spectral_type=spectral_type,
            magnitude=gmag if v_est is None else v_est,
            band="G" if v_est is None else "V",
            ra_deg=ra_j2000[i],
            dec_deg=dec_j2000[i],
            source="gaia",
            catalogue_id=source_id,
        )
        star["_gaia_id"] = source_id
        stars.append(star)

    print(
        f"  Dropped {unlisted} rows the Gaia Catalogue of Nearby Stars "
        f"does not list"
    )
    print(
        f"  Dropped {unreliable} listed rows with RUWE above {MAX_RUWE} and a "
        f"parallax under {MIN_PARALLAX_SNR_AT_HIGH_RUWE} standard errors"
    )
    print(f"  Found {len(stars)} stars")
    return stars


def query_archive(
    label: str, adql: str, count_adql: str, key: str
) -> Any | None:
    """Runs an ADQL query on the ESA Gaia archive, with retries.

    The archive can end an answer early without saying so, so each
    answer is checked against the archive's own count of matching rows
    and for repeated values of the ``key`` column, which names one row,
    and one that fails either check is retried like any other failure.
    ``label`` names the catalogue in warnings, such as ``"Gaia"``.

    Returns:
        The astropy table of results, or ``None`` after printing a
        warning when the query failed, came back short or with
        repeated rows, or matched nothing.
    """
    # astroquery is only in the catalogue dependency group; importing it
    # here lets the rest of the updater, and its tests, run without it.
    from astroquery.gaia import Gaia

    def complete_answer() -> Any:
        table = Gaia.launch_job_async(adql).get_results()
        matching = int(Gaia.launch_job_async(count_adql).get_results()[0][0])
        if len(table) != matching:
            raise IncompleteAnswerError(
                f"the archive sent {len(table)} of {matching} matching rows"
            )
        if len(set(table[key])) != len(table):
            raise IncompleteAnswerError("the archive sent repeated rows")
        return table

    try:
        table = with_retries(complete_answer, f"{label} archive query")
    except Exception as e:
        # Any failure, from DNS to a failed job, means the same: the
        # archive returned nothing usable.
        print(f"  WARNING: {label} archive query failed: {e}")
        return None
    if not len(table):
        print(f"  WARNING: No {label} results")
        return None
    return table
