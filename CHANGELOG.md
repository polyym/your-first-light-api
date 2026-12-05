# Changelog

Each release, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/), and versions follow [Semantic Versioning](https://semver.org/), counting from 1.0.0 in this repository.

## [1.2.0] - 2026-12-05

A star catalogue without the Gaia sources whose astrometry is unreliable and the Gliese rows whose weak parallax nothing confirms, a limit on how many requests can wait, and a picture link that works for birthdays after 21 July 2026.

### Added

- A `429` from a busy server. A first-light request that arrives while two are being computed and two more wait is answered at once with `{"detail": "Server busy. Please wait 5 seconds before trying again."}` and `Retry-After: 5`, and does not use the caller's rate-limit slot. Before, it waited without limit. The wait is still the first number in `detail`.

### Changed

- The star catalogue holds 38,436 stars, against 42,426, and 959 known exoplanets, against 957. The stars within 30 light-years fall from 292 to 287, those within 40 from 676 to 659 and those within 100 from 10,122 to 9,552. Stars with a type go from 37,199 (87.7%) to 37,369 (97.2%): 3,776 of the Gaia sources that leave had none, and 369 stars gain an estimate.
- 22 curated distances follow current parallaxes, each moving by under 0.6 light-years: Alpha Centauri A and B from 4.365 to 4.3441, Ross 154 from 9.6813 to 9.7063, Ross 248 from 10.2903 to 10.3057, Epsilon Eridani from 10.475 to 10.5016, EZ Aquarii A, B and C from 11.266 to 11.1089, Procyon A from 11.402 to 11.4618, where Procyon B is, Struve 2398 A and B from 11.525 to 11.4908, DX Cancri from 11.826 to 11.6797, Luyten's Star from 12.366 to 12.3485, Kapteyn's Star from 12.777 to 12.8308, Kruger 60 A and B from 13.149 to 13.078, DENIS J1048-3956 from 13.17 to 13.1932, GJ 832 from 16.085 to 16.2005, 70 Ophiuchi A from 16.592 to 16.6774, Pollux from 33.72 to 33.7845, Arcturus from 36.66 to 36.7169 and LP 890-9 from 104.9 to 105.4409.
- A red Gaia star too faint for a red dwarf is estimated a brown dwarf, `L (est)`, whatever the strength of its parallax, where 1.1.0 asked for 50 standard errors to keep out spurious parallaxes. The Gaia Catalogue of Nearby Stars now keeps those out (see Fixed), so the 369 stars gain it, the nearest 40.5 light-years away. SIMBAD gives 163 of them a spectral type, and 155 of those are L or T.
- 19 curated stars carry `magnitude_band` `V`, which they lacked: Sirius B, Luyten 726-8A and B, EZ Aquarii A, B and C, Struve 2398 A and B, Groombridge 34 B, DX Cancri, GJ 1061, Teegarden's Star, SCR 1845-6357 A, DENIS J1048-3956, GJ 876, GJ 832, SCR J1546-5534, TRAPPIST-1 and LP 890-9. The nine curated sub-stellar objects still carry none.
- `galactic_orbit_degrees` carries 10 decimals, not 6. With six it was 0.0 for the first 114 days of a life.
- `/redoc` and `/docs/oauth2-redirect` are not served. `/docs` stays.
- The header named by `CLIENT_IP_HEADER`, `True-Client-IP` on Render, counts only when it holds exactly one IP address. Before, the first item of a list was taken as it came, whatever its text.
- `/health` answers `503` when the lunar eclipse list is empty too. The healthy answer is unchanged.
- A JSON body sent as `text/x+json`, or with another `+json` type outside `application/`, gets the `422` "Content-Type must be application/json." Before, it got "Request body must be a JSON object."
- `/openapi.json` declares `age_minutes`, `age_seconds`, `estimated_heartbeats`, `estimated_breaths` and `estimated_blinks` as `int64`: `estimated_heartbeats` passes 32 bits at 57 years of age and `age_seconds` at 68. It also names both causes of a `429`.
- `render.yaml` asks Render to deploy a commit only once its checks have passed.
- The updater fetches HIPPARCOS from the Gaia archive in parts and joins them itself, since the archive stops an anonymous query after a minute and the joined queries had come to take longer. It asks at least 9,000 names of the NASA Exoplanet Archive, not 1,000. `tools/update_data.py` refuses a second argument, and after a failed run it names the data files it changed.
- FastAPI goes from 0.162.7 to 0.165.0, pydantic from 2.14.3 to 2.14.4 and astropy from 8.0.2 to 8.0.3, and the image builds with uv 0.13.12 rather than 0.13.9. These change no response.

### Fixed

- 3,851 Gaia sources leave: the updater now keeps a Gaia source only when the Gaia Catalogue of Nearby Stars lists it, and that catalogue found their astrometry unreliable. Most are faint sources towards the Galactic centre and plane whose parallaxes are spurious. Two stood within 30 light-years as estimated brown dwarfs: Gaia DR3 6305165514134625024 at 18.7 and Gaia DR3 4479498508613790464 at 26.7.
- 140 stars leave that only the Gliese catalogue placed, on a parallax under 12 standard errors that neither HIPPARCOS nor Gaia confirms. SIMBAD's parallaxes put 91 of them beyond 160 light-years: Mirach (Gl 53.3) is 197 light-years away, not 67, omicron Bootis (Wo 9493) 257, not 75, and theta Antliae (Gl 366.1 A) 339, not 63. They put 26 inside 160 light-years. None has a parallax of its own in HIPPARCOS or Gaia DR3, so they leave as well. Seven of the 140 were visible to the naked eye, and five stood within 30 light-years: NN 3789, NN 3076, NN 3839, NN 3667 and NN 4360.
- Four stars with such a parallax stay as curated entries, since measured parallaxes place them within 30 light-years: Xi Ursae Majoris A and B at 28.5, which were Gl 423 A and Gl 423 B at 34.0; NN 3522 at 22.2, not 14.6; and NN 3454 at 27.7, not 20.1. Their types, magnitudes and positions are SIMBAD's. Neither HIPPARCOS reduction solved Xi Ursae Majoris, HIPPARCOS has neither of the other two, and Gaia DR3 gives all four positions only.
- `nasa_apod_url` for a birthday from 22 July 2026 to 15 June 2095 is `https://science.nasa.gov/apod/?date=YYYY-MM-DD`. NASA moved the pictures there and sends the `apYYMMDD.html` name of such a day to its front page, which shows today's picture; the new address redirects to the day's page once NASA has published it. For 17, 18 and 19 June 1995, which have no picture, the value is APOD's front page. Every other value is as it was. The field's description in `/openapi.json` says where the link leads for each range of dates.
- Gaia DR3 4886256062115710592 (LP 890-8), at 98.8 light-years, joins. It was taken for a second listing of the curated LP 890-9, which lies 478 arcseconds away.
- HIP 14555 has the type `K7 V`, not the `Se` that made it the only star of class `Other (S)`, and HIP 102531 has `F (est)`, not the supergiant type `A2Ia+...` that its brightness rules out.
- Descriptions in `/openapi.json` are corrected, with no change to answers: UTC was stepped forward, not backward, in 1961 and 1968, and its offset from atomic time is taken as zero before 1960; the eclipse counts include penumbral lunar and partial solar eclipses; a Voyager's distance is its gain in distance from the Sun, and its speed a round present-day figure; `potentially_habitable` is a rough 7% of the known planets; a star's `ra_deg` and `dec_deg` are left out when unknown; and `spectral_class` can be `Unknown` or `Other` with a letter.

## [1.1.0] - 2026-11-23

A rebuilt star catalogue, with better distances, fewer stars listed twice and fewer wrong spectral types.

### Changed

- The star catalogue holds 42,426 stars and 957 known exoplanets, against 49,413 and 716. It is rebuilt from current sources by an updater whose rules the 1.0.0 catalogue predated, and each star's planets are counted host by host from the NASA Exoplanet Archive.
- Within 30 light-years, fifteen names leave and three join. HIP 114110, HIP 82725, HIP 85605, HIP 114176, HIP 82724, Gl 644 B and NN 4285 are removed. Gl 570 B becomes HIP 73182, Gaia DR3 5153091836072107136 becomes HIP 14101 and Gl 831 A becomes HIP 106255. Gaia DR3 5273943488410008832 is merged into Gl 293, which moves from 22.5 to 26.6 light-years. GJ 2097, GJ 1123, GJ 2034 and GJ 1103 B keep their names and move beyond 30. Among the stars that stay, SCR J1546-5534 moves from 14.1 to 27.4 light-years, WISE 0350-5658 from 11.5 to 18.5, WISE 1506+7027 from 11.1 to 16.8 and LP 944-20 from 16.3 to 21.0.
- HIPPARCOS distances come from its 2007 reduction, or from Gaia DR3 where Gaia measures the star soundly. 365 HIPPARCOS stars that 1.0.0 listed leave as beyond 160 light-years, 40 of them visible to the naked eye: Gaia DR3 places 312 there, and the 2007 reduction the rest. Gienah (HIP 59803) joins, and Diadem (HIP 64241) moves from 63 to 58 light-years.
- 6,661 Gaia sources that 1.0.0 listed leave, as their astrometric solution fits poorly and their parallax is under 20 standard errors, which makes the parallax likely spurious.
- A component of a Gliese multiple star that only the Gliese catalogue lists takes the distance measured for its system: Gl 853 B is 45.9 light-years away, not 39.6.
- A spectral type that a star's brightness rules out is replaced or cleared; 1.0.0's catalogue held 4,188. Gaia stars are estimated white dwarfs and brown dwarfs, the cool white dwarfs and all brown dwarfs only from a parallax of at least 50 standard errors: 1,903 and 438 estimates, against 1,527 and none, and SIMBAD confirms about two in three of the brown dwarfs. Stars with a type fall from 45,766 (92.6%) to 37,199 (87.7%), mostly with the stars that leave; 3,197 that stay lose a type their brightness or a weaker parallax no longer supports, 3,186 of them an estimate.
- FastAPI goes from 0.162.5 to 0.162.7 and NumPy from 2.5.4 to 2.5.5, and the image builds with uv 0.13.9 rather than 0.13.8. Responses do not change.

### Fixed

- Stars that SIMBAD shows the catalogue lists twice fall from 332 to 13. Capella (HIP 24608), Porrima (HIP 61941), delta Equulei (HIP 104858), 128 Carinae (HIP 45571) and nu Indi (HIP 110618) are each listed once.

## [1.0.0] - 2026-11-20

The first release from this repository.

### Added

- Three POST endpoints, one for each date format, computing 15 categories of facts about a birthday: time alive, the Moon, the light sphere, the stars reached, exoplanets, star classes, planetary ages, body figures, the journey through space, scale comparisons, the universe's age, the Voyager probes, eclipses, the Astronomy Picture of the Day and the Sun's constellation.
- A JSON index at `/` and a health check at `/health`, both answering `HEAD` as well.
- One successful request every 30 seconds per caller, with failed requests giving their slot back. The API's own errors are JSON with a one-line plain-text `detail`, and request bodies are capped at 64 KB.
- Catalogues of 49,413 nearby stars and 913 eclipses, refreshed monthly by a scheduled workflow that opens a pull request for review.
