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
chapters 67–68. Pinda Sadhana (chapter 69) is now calculated after both reductions,
including Rashi Pinda, Graha Pinda and Shodhya Pinda for all seven BAVs. The source
edition's prose multiplier sentence conflicts with its parenthetical multiplier
tables, so both readings are returned explicitly. The prose reading is the default;
the alternate table reading remains available for comparison. Rahu/Ketu are not
assigned Graha Pinda multipliers because chapter 69 does not specify them.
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


## Ashtakavarga Pinda Sadhana

The chart API, dashboard and PDF now expose Chapter 69 Pinda calculations for
each of the seven classical Bhinnashtakavarga tables:
- Rashi Pinda: reduced sign bindus multiplied by the Rashi multipliers.
- Graha Pinda: reduced sign bindus multiplied by the multiplier of each of the seven classical planets occupying that sign.
- Shodhya Pinda: Rashi Pinda + Graha Pinda.

The selected BPHS English edition has an internal textual discrepancy: the prose
sentence and the parenthetical Rāśimān/Grahamān charts do not agree for some
multipliers. KundliMaker does not silently choose or blend them; it returns both
prose_reading (default) and parenthetical_table_reading variants. The UI lets
the user compare them. This is a traditional calculation, not a deterministic
prediction.

Source: BPHS Chapters 67–69, especially Chapter 68's Ekadhipatya rules and
Chapter 69's Pinda multipliers:
https://www.iswaryajyotisha.com/pages/library.php?book=Brihat+parspara+hora+sastra#page=143


## D7 Saptamsha and D10 Dashamsha

The chart response now includes Parashari-style D7 and D10 divisional charts,
their ascendants, graha signs and whole-sign houses. D7 includes structural
notes for houses 2, 5, 9 and 11; D10 includes houses 1, 2, 6, 10 and 11 and
career significators. Odd signs begin from themselves; D7 even signs begin
from the 7th sign and D10 even signs begin from the 9th sign. These are
traditional interpretive indicators, not deterministic predictions or
medical/fertility assessments. Read D7/D10 alongside D1, dasha, skills,
circumstances and appropriate professional advice.


## D2 Hora, D3 Drekkana and D12 Dwadashamsha

The response includes three additional Parashari divisional charts:
- D2 Hora: odd signs use Leo then Cancer; even signs use Cancer then Leo.
  Dashboard focus: houses 2, 11 and 5.
- D3 Drekkana: each sign is divided into three 10-degree parts counted from
  the sign itself, its 5th sign and its 9th sign. Dashboard focus: houses
  3, 11 and 1.
- D12 Dwadashamsha: twelve 2°30' parts counted sequentially from the natal
  sign. Dashboard focus: houses 1, 4, 9 and 10.

These are traditional interpretive frameworks, not standalone predictions.
Wealth, sibling and parent-related conclusions should be read with D1, other
relevant vargas, dashas and real-world circumstances.


## D16 Shodashamsha, D20 Vimshamsha and D24 Siddhamsha

The chart response includes three additional divisional charts:
- D16: movable signs begin from Aries, fixed signs from Leo, and dual signs
  from Sagittarius. Dashboard focus: houses 1, 4, 7 and 12 for comfort,
  conveyances and amenities.
- D20: movable signs begin from Aries, fixed signs from Sagittarius, and
  dual signs from Leo. Dashboard focus: houses 1, 5, 9 and 12 for spiritual
  practice and inclination.
- D24: odd signs begin from Leo and even signs from Cancer. Dashboard focus:
  houses 2, 4, 5 and 9 for learning and education.

These are traditional interpretive methods. They are not guarantees of
material comfort, spiritual attainment or academic outcomes.


## D30 Trimsamsha, D40 Khavedamsha and D45 Akshavedamsha

- D30 uses the traditional five unequal portions. Odd signs map to Aries,
  Aquarius, Sagittarius, Gemini and Libra over 5°, 5°, 8°, 7° and 5°.
  Even signs reverse the widths and map to Taurus, Virgo, Pisces, Capricorn
  and Scorpio over 5°, 7°, 8°, 5° and 5°.
- D40 divides each sign into forty equal 45-minute portions; odd signs count
  from Aries and even signs from Libra.
- D45 divides each sign into forty-five equal 40-minute portions; movable
  signs count from Aries, fixed signs from Leo and dual signs from Sagittarius.

Dashboard focus is interpretive only: D30 challenges and caution, D40
lineage/traditional influences, and D45 character and inner tendencies.
These charts do not diagnose illness or predict misfortune. Interpret them
alongside D1 and other relevant vargas.

Calculation references:
- BPHS Trimsamsha (D30) and Khavedamsha (D40) rules:
  https://argala.ru/pdf-files/vedic_astro_textbook.pdf
- BPHS divisional chart mapping overview:
  https://github.com/zodiacs-org/engine/blob/main/docs/vedic.md


## Planetary and Bhava Bala indicators; Ashtakavarga audit

The D1 dashboard now exposes three additional analysis sections:

- **Preliminary Shadbala indicators:** Uchcha Bala, whole-sign Dig Bala estimate,
  simplified Paksha Bala estimate and Naisargika Bala. The sum is explicitly
  not presented as complete classical Shadbala. Saptavargaja/Ojayugma/Kendradi,
  full Kala Bala, validated Chesta Bala and quantified Drik Bala are not yet
  included.
- **Bhava Bala indicators:** twelve house rows show the house lord's preliminary
  planetary-strength indicator, SAV bindus, occupants and recorded graha aspects.
  Factors remain separate; no unsupported composite Bhava Bala score is invented.
- **Ashtakavarga audit:** checks classical fixed BAV totals, SAV total 337,
  non-negative reduced bindus and Pinda arithmetic. This is an internal
  consistency audit, not proof that every tradition-specific rule is settled.

Important outstanding source-review item: Ekadhipatya Shodhana occupancy
conventions (including nodes and Lagna) need verse-by-verse validation against
a primary edition before describing the implementation as universally
classical. Pinda's two multiplier interpretations remain separately visible
because the cited text edition contains conflicting values.


### Shadbala indicator refinement

The preliminary strength panel now calculates geometric Dig Bala from the
Swiss Ephemeris Ascendant/Descendant and MC/IC angles, rather than assigning
strength by whole-sign house distance. Paksha Bala uses the Moon-Sun phase arc
with separate waxing/waning benefic and malefic weighting. Uchcha Bala and
Naisargika Bala remain separate components. This is still a partial indicator
set: it must not be interpreted as a complete classical six-fold Shadbala.


## D60 Shashtiamsha

The D60 engine calculates sixty half-degree parts per natal sign, maps each
part to a D60 sign by counting forward from the occupied natal sign, and
attaches the traditional Shashtiamsha name and benefic/malefic classification.
For even natal signs, the names are read in reverse order. The BPHS Chapter 6
commentary's Capricorn 13°25' example is used as a regression test (third
sign counted from Capricorn = Pisces). The name Kalinasa (#27) is marked
contested because the cited translation notes that some authorities treat it
as malefic while its table marks it benefic.

D60 is highly sensitive to birth-time accuracy because every segment is only
0°30'. It is shown as a traditional interpretive varga, not as a reliable
standalone prediction. Confirm the recorded birth time before relying on D60.
Reference: Brihat Parashara Hora Shastra, Chapter 6, verses 33–41 and
R. Santhanam commentary, pp. 83–87.
