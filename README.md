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
