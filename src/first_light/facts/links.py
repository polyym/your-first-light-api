"""Links to pages about a birthday elsewhere."""

from datetime import date

from first_light.facts.age import Lifetime
from first_light.models import FirstLightResponse

APOD_BASE_URL = "https://apod.nasa.gov/apod/"
APOD_FRONT_PAGE = f"{APOD_BASE_URL}astropix.html"
APOD_FIRST_DAY = date(1995, 6, 16)
# The second picture. APOD has none for the three days in between.
APOD_SECOND_DAY = date(1995, 6, 20)
# NASA moved APOD to science.nasa.gov. It redirects a page name on
# apod.nasa.gov to the day's page there for days up to this one, and to
# the front page for later days.
APOD_LAST_NAMED_DAY = date(2026, 7, 21)
# The date lookup of science.nasa.gov, which is undocumented. It
# redirects to the day's page, or shows the front page for a day with
# no picture.
APOD_DATE_LOOKUP_URL = "https://science.nasa.gov/apod/?date="
# The lookup reads two digits of the year, so a later day would open
# the picture from a hundred years before.
APOD_LAST_LOOKUP_DAY = date(2095, 6, 15)


def add_links(result: FirstLightResponse, life: Lifetime) -> None:
    """Fills the links category."""
    result.nasa_apod_url = apod_url(life.birth)


def apod_url(day: date) -> str:
    """Links NASA's Astronomy Picture of the Day for ``day``.

    Returns:
        The day's page on apod.nasa.gov where NASA redirects its name
        to the picture, the date lookup for a later day, or APOD's
        front page for a day with no picture or beyond the lookup's
        reach.
    """
    if day == APOD_FIRST_DAY or APOD_SECOND_DAY <= day <= APOD_LAST_NAMED_DAY:
        return f"{APOD_BASE_URL}ap{day.strftime('%y%m%d')}.html"
    if APOD_LAST_NAMED_DAY < day <= APOD_LAST_LOOKUP_DAY:
        return f"{APOD_DATE_LOOKUP_URL}{day.isoformat()}"
    return APOD_FRONT_PAGE
