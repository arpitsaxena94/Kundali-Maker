# KundliMaker — Development

The `development` branch is the active implementation branch. The current deployed
application remains on `master`; changes here do not deploy to Render.

## Vedic D1 calculation API

`POST /api/kundli/d1`

JSON request:

```json
{
  "birth_datetime": "1994-06-01T05:30:00+05:30",
  "latitude": 25.4484,
  "longitude": 78.5685
}
```

The birth datetime must include its UTC offset. The server converts it to UTC
before calculating the chart. Coordinates are decimal degrees.

Current calculation conventions:
- Sidereal zodiac
- Lahiri ayanamsha
- Swiss Ephemeris
- Mean lunar node (Rahu); Ketu is calculated opposite Rahu
- Whole-sign houses
- D1/Rashi chart only

The response includes the Ascendant and positions for Sun, Moon, Mars, Mercury,
Jupiter, Venus, Saturn, Rahu and Ketu. It is a first calculation-engine milestone,
not yet a complete kundli report. Nakshatra, divisional charts, dashas, yogas,
doshas, transits, place-name lookup and a user interface are not implemented yet.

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
