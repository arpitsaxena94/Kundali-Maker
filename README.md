# KundliMaker — Development

The `development` branch is the active implementation branch. The current deployed
application remains on `master`; changes here do not deploy to Render.

## Vedic D1 calculation API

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
- Sidereal zodiac with Lahiri ayanamsha
- Swiss Ephemeris planetary positions
- Mean lunar node (Rahu); Ketu is calculated exactly opposite Rahu
- Whole-sign houses
- 27 equal nakshatras and four padas per nakshatra
- Nakshatra lords follow the traditional nine-lord Vimshottari sequence

The Ascendant and all nine grahas (Sun, Moon, Mars, Mercury, Jupiter, Venus,
Saturn, Rahu and Ketu) include sign degree, nakshatra name/number, pada,
nakshatra lord and the lord's Vimshottari mahadasha duration. Planet records
also include retrograde status and whole-sign house.

This is an expanded D1 calculation-engine milestone. D9/Navamsha, calculated
Vimshottari balance and date ranges, yogas, doshas, transits, place-name lookup
and a user interface are still pending.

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
