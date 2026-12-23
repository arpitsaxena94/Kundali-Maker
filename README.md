# KundliMaker — Development

The `development` branch is the active implementation branch. The current deployed
application remains on `master`; changes here do not deploy to Render.

## Health check

`GET /healthz` returns a small JSON readiness response and is intended for deployment health checks and monitoring.

## Vedic D1, D9 and Vimshottari API

`POST /api/kundli/d1`

JSON request:

```json
{
  "birth_datetime": "2001-08-14T05:30:00+05:30",
  "latitude": 19.0760,
  "longitude": 72.8777
}
```

The birth datetime must include its UTC offset. The server converts it to UTC
before calculating the chart. Coordinates are decimal degrees.

Current calculation conventions:
- Sidereal zodiac with Lahiri ayanamsha and Swiss Ephemeris
- Mean lunar node (Rahu); Ketu is calculated exactly opposite Rahu
- Whole-sign houses for D1 and D9
- 27 equal nakshatras and four padas per nakshatra
- Nakshatra lords follow the traditional nine-lord Vimshottari sequence
- D9 uses the Parashara movable/fixed/dual sign sequence
- Vimshottari year length is 365.2425 days

The response contains D1 positions for the Ascendant and nine grahas, including
sign lord, degree, nakshatra, pada, nakshatra lord, house and retrograde status.
It also contains a D9/Navamsha Ascendant and planetary sign/house placements.

The Vimshottari section is based on the calculated sidereal Moon longitude. It
returns the birth mahadasha balance and nine sequential mahadasha date ranges.
The first period's start can precede birth because that mahadasha was already
running at birth. Dates are UTC ISO-8601 timestamps.

These are calculation-engine outputs; interpretive reports, antardasha/
pratyantardasha tables, yogas, doshas, transits, place-name lookup and a
dedicated user interface are still pending.

## Local development

Install dependencies with:

```powershell
python -m pip install -r requirements.txt
```

Run tests:

```powershell
python -m pytest
```

Start the Flask app locally:

```powershell
python -m flask --app app run
```

Do not change Render's production branch from `master` until the development
branch has passed tests and is deliberately approved for release.


## Accounts and saved Kundlis

The development build includes email/password registration and login, password
hashing via Werkzeug, session cookies (HTTP-only, SameSite=Lax), CSRF checks on
state-changing account requests, and per-user ownership checks for saved charts.

API routes:
- `GET /api/auth/csrf` — initialize a CSRF token for the browser session
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`
- `GET /api/auth/me` — current account
- `GET /api/kundlis` — list the signed-in user's saved charts
- `POST /api/kundlis` — save a calculated chart
- `GET /api/kundlis/<id>` — open an owned chart
- `POST /api/kundlis/<id>/delete` — delete an owned chart

Set `DATABASE_URL` to a PostgreSQL connection string for durable hosted
storage. The app accepts Render/Neon PostgreSQL URLs and uses SQLite only as a
local-development fallback. Set a strong random `SECRET_KEY` in the hosting
environment; never commit either secret. The staging service still needs a
persistent PostgreSQL connection before saved Kundlis can be considered durable.
Email verification, password reset, and login rate limiting are follow-up
security features and are not yet implemented.


## Ashtakavarga (D1)

The D1 response includes:
- Seven classical Bhinnashtakavarga tables (Sun, Moon, Mars, Mercury, Jupiter, Venus, Saturn)
- Sarvashtakavarga (SAV), calculated by summing the seven BAV tables
- Sign-wise and Ascendant-relative whole-sign-house views
- Fixed classical totals: Sun 48, Moon 49, Mars 39, Mercury 54, Jupiter 56, Venus 52, Saturn 39; SAV 337

The standard Parashari/BPHS benefic-position tables use the seven classical
grahas plus Lagna as contributors. Rahu and Ketu are not contributors in this
implementation. This is unmodified Rashi Ashtakavarga; Trikona/Ekadhipatya
Shodhana and Pinda calculations are not included. The dashboard and PDF report
show the calculated bindu tables. Bindu counts are traditional comparative
indicators, not guaranteed predictions.


## Ashtakavarga Shodhana and Dasha Timing

The D1 chart now includes:
- Trikona Shodhana followed by Ekadhipatya Shodhana for each of the seven BAV tables.
- Separate reduced SAV tables for both stages; the original unmodified BAV/SAV tables remain unchanged.
- Vimshottari Antardasha (nine sub-periods within each Mahadasha) and current MD/AD labels.
- A D1 house-link view that maps MD/AD lords to wealth (2, 5, 9, 11), career (2, 6, 10, 11), and marriage (2, 7, 8, 11, 12) houses.
- Dashboard tabs and a PDF summary of reduced SAV.

The Shodhana sequence follows the rules described in Brihat Parashara Hora Shastra,
chapters 67–68. Pinda calculations (chapter 69), transit-based event timing,
D9-specific marriage synthesis, and full pratyantardasha are not included yet.
The life-area timing view is a structural association of D1 house ownership/
occupancy with Vimshottari MD/AD, not a favourable/unfavourable verdict or a
guaranteed prediction. See the source text:
https://vedpuran.net/wp-content/uploads/2021/04/brihat_parashara_hora_shastra_english_v.pdf


## D9 Marriage Analysis and Transit Synthesis

The chart response and dashboard now include:
- D1 and D9 seventh-house sign, lord, placement, occupants and classical graha-drishti contacts.
- Venus and Jupiter placement in both D1 and D9 as traditional relationship significators.
- A Lahiri sidereal transit snapshot for the seven visible planets plus mean Rahu and opposite Ketu, with whole-sign houses from natal Lagna.
- Close transit conjunction contacts (within 3 degrees) and selected classical Mars/Jupiter/Saturn sign aspects to natal planets.
- A transparent current Mahadasha/Antardasha plus transit-house overlap for wealth, career and marriage houses.

This is an initial structural layer, not a complete transit prediction system: it does not yet include transit aspects to every natal house/lord with strength weighting, Ashtakavarga transit scoring, Saturn/Jupiter transit timing windows, Pratyantardasha, or a full D9 synthesis. Transit calculations are timestamp-dependent and must be refreshed for a new date/time. Relationship interpretations are traditional, uncertain indicators and cannot determine marriage certainty, exact timing, or a partner's identity.
