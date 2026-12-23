# app.py
from flask import Flask, request, jsonify, render_template_string
import requests
import base64
import json
import os
from astrology_engine import ChartInputError, calculate_chart
HUGGING_FACE_TOKEN = os.environ.get("HUGGING_FACE_TOKEN")

# ==== SETUP ====
app = Flask(__name__)

# Hugging Face API Configuration
API_URL = "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0"
# HUGGING_FACE_TOKEN = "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"

# ==== HTML UI ====
html_template = """
<!DOCTYPE html>
<html>
<head>
    <title>Horoscope & Image Generator</title>
    <style>
        /* Modern font for better aesthetics */
        @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600&display=swap');

        body {
            font-family: 'Poppins', sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f0f2f5; /* Light gray background */
            color: #333;
            display: flex;
            justify-content: center;
            align-items: flex-start;
            min-height: 100vh;
        }
        .container {
            max-width: 800px;
            width: 100%;
            background-color: #ffffff;
            padding: 40px;
            border-radius: 12px; /* Rounded corners */
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1); /* Soft shadow for a modern feel */
        }
        h1, h2 {
            text-align: center;
            color: #4CAF50; /* Green accent color */
            margin-bottom: 20px;
        }
        hr {
            border: 0;
            border-top: 1px solid #eee;
            margin: 40px 0;
        }
        .section-title {
            text-align: center;
            margin-bottom: 20px;
        }
        .controls {
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 10px;
            margin-bottom: 20px;
        }
        select, button {
            padding: 12px 20px;
            font-size: 16px;
            border-radius: 8px; /* Rounded buttons and selects */
            border: 1px solid #ccc;
            transition: all 0.3s ease; /* Smooth transition on hover */
        }
        select {
            background-color: #f9f9f9;
        }
        button {
            background-color: #4CAF50;
            color: white;
            cursor: pointer;
            border: none;
        }
        button:hover {
            background-color: #45a049;
            transform: translateY(-2px); /* Subtle lift on hover */
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
        }
        #result, #imageResult {
            margin-top: 20px;
            padding: 20px;
            border: 1px solid #eee;
            border-radius: 8px;
            background-color: #fafafa;
        }
        #result h3, #imageResult h3 {
            margin-top: 0;
            color: #4CAF50;
        }
        #result p, #imageResult p {
            margin: 5px 0;
            line-height: 1.6;
        }
        img {
            display: block;
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            margin-top: 20px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
        }
        #imageResult {
            text-align: center;
        }
        .loading {
            color: #777;
            font-style: italic;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Horoscope & Image Generator</h1>
        <hr>


        <section style="margin:28px 0;padding:22px;border:1px solid #ddd;border-radius:12px">
          <h2>Vedic Kundli Generator</h2>
          <form id="kundliForm" style="display:grid;gap:12px">\n            <label>Name (optional) <input id="personName" type="text" maxlength="100"></label>
            <label>Birth date <input id="birthDate" type="date" required></label>
            <label>Birth time <input id="birthTime" type="time" required></label>
            <label>Birth city / place <input id="birthPlace" type="search" placeholder="Search city, e.g. Jhansi" autocomplete="off" required></label>
            <div id="placeResults"></div><p id="placeSelected">Choose your birthplace from search results.</p>
            <button type="submit">Generate Vedic Kundli</button>
          </form>
          <p style="font-size:12px;color:#777">Coordinates and historical timezone are looked up from the selected place and birth date.</p>
          <div id="kundliStatus" role="status" aria-live="polite"></div><div id="kundliOutput"></div>
        </section>
\n        <h2 class="section-title">Get Horoscope & Generate an Image</h2>
        <div class="controls">
            <select id="sign">
                <option value="aries">Aries (मेष)</option>
                <option value="taurus">Taurus (वृषभ)</option>
                <option value="gemini">Gemini (मिथुन)</option>
                <option value="cancer">Cancer (कर्क)</option>
                <option value="leo">Leo (सिंह)</option>
                <option value="virgo">Virgo (कन्या)</option>
                <option value="libra">Libra (तुला)</option>
                <option value="scorpio">Scorpio (वृश्चिक)</option>
                <option value="sagittarius">Sagittarius (धनु)</option>
                <option value="capricorn">Capricorn (मकर)</option>
                <option value="aquarius">Aquarius (कुंभ)</option>
                <option value="pisces">Pisces (मीन)</option>
            </select>
            <button onclick="getHoroscopeAndImage()">Get Horoscope & Generate Image</button>
        </div>

        <div id="result"></div>
        <div id="imageResult"></div>
    </div>

    <script>
        let selectedPlace = null;
        let selectedTimezone = null;
        let searchTimer = null;
        const kundliForm = document.getElementById("kundliForm");
        const placeInput = document.getElementById("birthPlace");
        const placeResults = document.getElementById("placeResults");
        const placeSelected = document.getElementById("placeSelected");
        const kundliStatus = document.getElementById("kundliStatus");
        const kundliOutput = document.getElementById("kundliOutput");

        async function resolveBirthTimezone() {
            if (!selectedPlace) throw new Error("Please select your birthplace from the search results.");
            const date = document.getElementById("birthDate").value;
            const time = document.getElementById("birthTime").value;
            if (!date || !time) throw new Error("Enter the birth date and time first.");
            const query = new URLSearchParams({
                lat: selectedPlace.lat, lon: selectedPlace.lon, date: date, time: time
            });
            const response = await fetch("/api/location/timezone?" + query.toString());
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.error || "Could not resolve birthplace timezone.");
            selectedTimezone = payload;
            placeSelected.textContent = selectedPlace.display_name + " · " +
                payload.timezone + " (UTC" + payload.utc_offset + ")";
            return payload;
        }

        placeInput.addEventListener("input", () => {
            selectedPlace = null;
            selectedTimezone = null;
            placeSelected.textContent = "Select the correct birthplace from the results.";
            clearTimeout(searchTimer);
            const query = placeInput.value.trim();
            placeResults.replaceChildren();
            if (query.length < 3) return;
            searchTimer = setTimeout(async () => {
                placeResults.textContent = "Searching places...";
                try {
                    const response = await fetch("/api/location/search?q=" + encodeURIComponent(query));
                    const payload = await response.json();
                    if (!response.ok) throw new Error(payload.error || "Place search failed.");
                    placeResults.replaceChildren();
                    if (!payload.results || payload.results.length === 0) {
                        placeResults.textContent = "No matching places found.";
                        return;
                    }
                    payload.results.forEach((place) => {
                        const button = document.createElement("button");
                        button.type = "button";
                        button.textContent = place.display_name;
                        button.style.display = "block";
                        button.style.width = "100%";
                        button.style.margin = "5px 0";
                        button.addEventListener("click", async () => {
                            selectedPlace = place;
                            placeInput.value = place.name || place.display_name;
                            placeResults.replaceChildren();
                            try {
                                await resolveBirthTimezone();
                            } catch (error) {
                                placeSelected.textContent = error.message;
                            }
                        });
                        placeResults.append(button);
                    });
                } catch (error) {
                    placeResults.textContent = error.message || "Place search failed.";
                }
            }, 350);
        });

        ["birthDate", "birthTime"].forEach((id) => {
            document.getElementById(id).addEventListener("change", async () => {
                if (!selectedPlace) return;
                try {
                    await resolveBirthTimezone();
                } catch (error) {
                    placeSelected.textContent = error.message;
                }
            });
        });

        kundliForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            kundliStatus.textContent = "Calculating your Vedic Kundli...";
            kundliOutput.replaceChildren();
            try {
                const timezone = await resolveBirthTimezone();
                const birthDate = document.getElementById("birthDate").value;
                const birthTime = document.getElementById("birthTime").value;
                const payload = {
                    name: document.getElementById("personName").value.trim(),
                    birth_place: selectedPlace.display_name,
                    birth_datetime: birthDate + "T" + birthTime + timezone.utc_offset,
                    latitude: Number(selectedPlace.lat),
                    longitude: Number(selectedPlace.lon)
                };
                const response = await fetch("/api/kundli/d1", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify(payload)
                });
                const chart = await response.json();
                if (!response.ok) throw new Error(chart.error || "Kundli calculation failed.");
                kundliStatus.textContent = "Kundli calculated successfully.";
                const heading = document.createElement("h3");
                heading.textContent = "D1 / Rashi Chart · Lagna: " + chart.ascendant.sign;
                const details = document.createElement("pre");
                details.style.whiteSpace = "pre-wrap";
                details.style.overflowWrap = "anywhere";
                details.textContent = JSON.stringify({
                    D1: chart.planets,
                    D9_Navamsha: chart.navamsha_d9,
                    Vimshottari_Mahadasha: chart.vimshottari_dasha
                }, null, 2);
                const pdfButton = document.createElement("button");
                pdfButton.type = "button";
                pdfButton.textContent = "Download Kundli PDF";
                pdfButton.addEventListener("click", async () => {
                    pdfButton.disabled = true;
                    pdfButton.textContent = "Preparing PDF...";
                    try {
                        const pdfResponse = await fetch("/api/kundli/report.pdf", {
                            method: "POST",
                            headers: {"Content-Type": "application/json"},
                            body: JSON.stringify(payload)
                        });
                        if (!pdfResponse.ok) {
                            const errorData = await pdfResponse.json();
                            throw new Error(errorData.error || "PDF generation failed.");
                        }
                        const blob = await pdfResponse.blob();
                        const url = URL.createObjectURL(blob);
                        const link = document.createElement("a");
                        link.href = url;
                        link.download = "kundli-report.pdf";
                        document.body.appendChild(link);
                        link.click();
                        link.remove();
                        URL.revokeObjectURL(url);
                        pdfButton.textContent = "Download Kundli PDF";
                    } catch (error) {
                        kundliStatus.textContent = error.message || "PDF generation failed.";
                        pdfButton.textContent = "Retry PDF Download";
                    } finally {
                        pdfButton.disabled = false;
                    }
                });
                kundliOutput.append(heading, details, pdfButton);
            } catch (error) {
                kundliStatus.textContent = error.message || "Kundli calculation failed.";
            }
        });

        async function getHoroscopeAndImage() {
            const sign = document.getElementById("sign").value;
            const resultDiv = document.getElementById("result");
            const imageResultDiv = document.getElementById("imageResult");
            resultDiv.textContent = "Loading horoscope...";
            imageResultDiv.textContent = "Waiting for horoscope...";
            try {
                const horoscopeResponse = await fetch(`/horoscope?sign=${encodeURIComponent(sign)}`);
                const data = await horoscopeResponse.json();
                if (!horoscopeResponse.ok) throw new Error(data.error || "Could not load horoscope.");
                resultDiv.replaceChildren();
                const heading = document.createElement("h3");
                heading.textContent = String(data.sign || sign).toUpperCase();
                const description = document.createElement("p");
                description.textContent = data.horoscope || "A beautiful and peaceful landscape.";
                const date = document.createElement("p");
                const dateLabel = document.createElement("strong");
                dateLabel.textContent = "Date: ";
                date.append(dateLabel, document.createTextNode(data.date || "N/A"));
                resultDiv.append(heading, description, date);
                imageResultDiv.textContent = "Generating image based on your horoscope...";
                const imageResponse = await fetch(`/generate-image?prompt=${encodeURIComponent(data.horoscope || "A beautiful and peaceful landscape.")}`);
                const imageData = await imageResponse.json();
                if (!imageResponse.ok) throw new Error(imageData.error || "Image generation failed.");
                if (!imageData.image_data) throw new Error("Image service did not return an image.");
                const image = document.createElement("img");
                const mime = /^image\/[a-z0-9.+-]+$/i.test(imageData.content_type || "") ? imageData.content_type : "image/jpeg";
                image.src = `data:${mime};base64,${imageData.image_data}`;
                image.alt = "Generated horoscope image";
                imageResultDiv.replaceChildren(image);
            } catch (error) {
                const message = document.createElement("p");
                message.textContent = error.message || "An unexpected error occurred.";
                message.style.color = "red";
                if (resultDiv.textContent === "Loading horoscope...") {
                    resultDiv.replaceChildren(message);
                    imageResultDiv.replaceChildren();
                } else {
                    imageResultDiv.replaceChildren(message);
                }
            }
        }
    </script>
</body>
</html>
"""


# ==== ROUTES ====
@app.route("/healthz")
def healthz():
    """Lightweight readiness endpoint for Render and monitoring."""
    return jsonify({"status": "ok"}), 200


@app.route("/")
def home():
    return render_template_string(html_template)


@app.route("/horoscope")
def horoscope():
    sign = request.args.get("sign", "").strip().lower()
    allowed_signs = {"aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"}
    if sign not in allowed_signs:
        return jsonify({"error": "Please provide a valid zodiac sign."}), 400
    try:
        response = requests.get(f"https://ohmanda.com/api/horoscope/{sign}", timeout=(3.05, 10))
        response.raise_for_status()
        try:
            payload = response.json()
        except ValueError:
            app.logger.warning("Horoscope provider returned non-JSON content for sign=%s", sign)
            return jsonify({"error": "Horoscope service returned an invalid response. Please try again later."}), 502
        if not isinstance(payload, dict) or not isinstance(payload.get("horoscope"), str):
            app.logger.warning("Horoscope provider returned an unexpected payload for sign=%s", sign)
            return jsonify({"error": "Horoscope service returned an unexpected response. Please try again later."}), 502
        return jsonify(payload), 200
    except requests.exceptions.Timeout:
        app.logger.warning("Horoscope provider timed out for sign=%s", sign)
        return jsonify({"error": "Horoscope service timed out. Please try again shortly."}), 504
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else 502
        app.logger.warning("Horoscope provider HTTP error for sign=%s status=%s", sign, status)
        return jsonify({"error": "Horoscope service is temporarily unavailable. Please try again later."}), 502
    except requests.exceptions.RequestException:
        app.logger.exception("Horoscope provider request failed for sign=%s", sign)
        return jsonify({"error": "Could not reach horoscope service. Please try again later."}), 502


@app.route("/generate-image")
def generate_image():
    prompt = request.args.get("prompt", "").strip()
    if not prompt:
        return jsonify({"error": "No prompt provided."}), 400
    if len(prompt) > 1000:
        return jsonify({"error": "Prompt is too long (maximum 1000 characters)."}), 400
    if not HUGGING_FACE_TOKEN:
        app.logger.error("Image generation requested but HUGGING_FACE_TOKEN is not configured")
        return jsonify({"error": "Image generation is not configured on this server."}), 503
    response = None
    try:
        response = requests.post(API_URL, headers={"Authorization": f"Bearer {HUGGING_FACE_TOKEN}"}, json={"inputs": prompt}, timeout=(5, 120))
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        if content_type.startswith("image/"):
            if not response.content:
                return jsonify({"error": "Image service returned an empty image."}), 502
            if len(response.content) > 10 * 1024 * 1024:
                return jsonify({"error": "Generated image is larger than the 10 MB limit."}), 502
            return jsonify({"image_data": base64.b64encode(response.content).decode("ascii"), "content_type": content_type.split(";")[0]})
        if "json" in content_type:
            app.logger.warning("Image provider returned a JSON error response")
            return jsonify({"error": "Image generation service could not create the image. Please try again later."}), 502
        app.logger.warning("Image provider returned unsupported content type: %s", content_type or "missing")
        return jsonify({"error": "Image service returned an unsupported response."}), 502
    except requests.exceptions.Timeout:
        app.logger.warning("Image provider timed out")
        return jsonify({"error": "Image generation timed out. Please try again."}), 504
    except requests.exceptions.HTTPError:
        status = response.status_code if response is not None else 502
        app.logger.warning("Image provider returned HTTP status %s", status)
        return jsonify({"error": "Image generation service is temporarily unavailable."}), 502
    except requests.exceptions.RequestException:
        app.logger.exception("Image provider request failed")
        return jsonify({"error": "Could not reach image generation service. Please try again later."}), 502
    except Exception:
        app.logger.exception("Unexpected image generation failure")
        return jsonify({"error": "An unexpected image generation error occurred."}), 500



@app.route("/api/location/search")
def search_birth_places():
    query = request.args.get("q", "").strip()
    if len(query) < 3 or len(query) > 120:
        return jsonify({"error": "Enter at least 3 characters (maximum 120)."}), 400
    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 6},
            headers={"User-Agent": "KundliMaker/1.0 (birthplace lookup)"},
            timeout=(3.05, 12),
        )
        response.raise_for_status()
        rows = response.json()
        results = [{
            "name": (row.get("name") or row.get("display_name", "").split(",")[0]),
            "display_name": row.get("display_name", ""),
            "lat": row.get("lat"), "lon": row.get("lon")
        } for row in rows if row.get("lat") and row.get("lon")]
        return jsonify({"results": results})
    except (requests.exceptions.RequestException, ValueError):
        app.logger.exception("Birthplace geocoding failed")
        return jsonify({"error": "Place search is temporarily unavailable."}), 502


@app.route("/api/location/timezone")
def birth_timezone():
    try:
        from timezonefinder import TimezoneFinder
        from datetime import date as date_type, datetime, time as time_type
        from zoneinfo import ZoneInfo
        lat = float(request.args.get("lat", ""))
        lon = float(request.args.get("lon", ""))
        birth_date = date_type.fromisoformat(request.args.get("date", ""))
        birth_time = time_type.fromisoformat(request.args.get("time", "12:00"))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Coordinates out of range")
        zone_name = TimezoneFinder().timezone_at(lat=lat, lng=lon)
        if not zone_name:
            return jsonify({"error": "Could not determine timezone for this location."}), 422
        local_birth = datetime.combine(birth_date, birth_time, tzinfo=ZoneInfo(zone_name))
        offset = local_birth.utcoffset()
        minutes = int(offset.total_seconds() // 60)
        sign = "+" if minutes >= 0 else "-"
        hours, mins = divmod(abs(minutes), 60)
        return jsonify({"timezone": zone_name, "utc_offset": f"{sign}{hours:02d}:{mins:02d}"})
    except (ValueError, TypeError):
        return jsonify({"error": "Provide valid coordinates and birth date."}), 400
    except Exception:
        app.logger.exception("Birth timezone lookup failed")
        return jsonify({"error": "Timezone lookup is temporarily unavailable."}), 503


@app.route("/api/kundli/report.pdf", methods=["POST"])
def download_kundli_report():
    from io import BytesIO
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Send birth details as a JSON object."}), 400
    try:
        chart = calculate_chart(
            birth_datetime=data.get("birth_datetime"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
        )
    except ChartInputError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("Kundli PDF chart calculation failed")
        return jsonify({"error": "Could not calculate Kundli report."}), 500

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm,
                            topMargin=15*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], alignment=TA_CENTER,
                               textColor=colors.HexColor("#24518a"), spaceAfter=8))
    story = [Paragraph("Vedic Kundli Report", styles["ReportTitle"])]
    person = escape(str(data.get("name") or "Birth Chart")[:100])
    place = escape(str(data.get("birth_place") or "Not supplied")[:180])
    story.append(Paragraph(f"<b>Name:</b> {person} &nbsp;&nbsp; <b>Birthplace:</b> {place}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Birth date/time:</b> {escape(str(data.get('birth_datetime', '')))}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Coordinates:</b> {chart['birth']['latitude']}, {chart['birth']['longitude']}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Calculation:</b> Sidereal zodiac · Lahiri ayanamsha · Whole Sign houses", styles["BodyText"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("D1 / Rashi Chart", styles["Heading2"]))
    asc = chart["ascendant"]
    story.append(Paragraph(f"<b>Lagna:</b> {asc['sign']} {asc['degree_text']}", styles["BodyText"]))
    rows = [["Graha", "Rashi", "Degree", "Nakshatra / Pada", "House"]]
    for name, p in chart["planets"].items():
        nak = p["nakshatra"]
        rows.append([name, p["sign"], f"{p['degree']:02d}° {p['minute']:02d}'",
                     f"{nak['name']} / {nak['pada']}", str(p["house"])])
    table = Table(rows, repeatRows=1, colWidths=[25*mm, 27*mm, 25*mm, 65*mm, 18*mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.HexColor("#183b67")),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("PADDING", (0,0), (-1,-1), 5),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.extend([table, Spacer(1, 10), Paragraph("D9 / Navamsha", styles["Heading2"])])
    d9 = chart["navamsha_d9"]
    story.append(Paragraph(f"<b>Navamsha Lagna:</b> {d9['ascendant']['sign']}", styles["BodyText"]))
    d9_rows = [["Graha", "Navamsha Rashi", "House"]]
    d9_rows.extend([[name, p["sign"], str(p["house"])] for name, p in d9["planets"].items()])
    d9_table = Table(d9_rows, repeatRows=1, colWidths=[45*mm, 70*mm, 25*mm])
    d9_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8),
        ("PADDING", (0,0), (-1,-1), 5),
    ]))
    story.extend([d9_table, Spacer(1, 10), Paragraph("Vimshottari Mahadasha", styles["Heading2"])])
    dashas = chart["vimshottari_dasha"]
    story.append(Paragraph(
        f"<b>Birth Nakshatra:</b> {dashas['birth_nakshatra']} · "
        f"<b>Starting lord:</b> {dashas['birth_nakshatra_lord']}", styles["BodyText"]))
    dasha_rows = [["Mahadasha", "Start (UTC)", "End (UTC)"]]
    dasha_rows.extend([[p["lord"], p["start_date"][:10], p["end_date"][:10]]
                       for p in dashas["mahadasha_periods"]])
    dasha_table = Table(dasha_rows, repeatRows=1, colWidths=[40*mm, 55*mm, 55*mm])
    dasha_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8),
        ("PADDING", (0,0), (-1,-1), 5),
    ]))
    story.extend([dasha_table, Spacer(1, 10),
                  Paragraph("Note: This report presents traditional Vedic astrology calculations. Interpretations are indicative, not guaranteed predictions.", styles["Italic"])])
    doc.build(story)
    buffer.seek(0)
    from flask import send_file
    return send_file(buffer, mimetype="application/pdf", as_attachment=True,
                     download_name="kundli-report.pdf")

@app.route("/api/kundli/d1", methods=["POST"])
def create_d1_chart():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Send a JSON object with birth details."}), 400

    required = ("birth_datetime", "latitude", "longitude")
    missing = [field for field in required if data.get(field) is None]
    if missing:
        return jsonify({
            "error": "Missing required birth details.",
            "missing_fields": missing,
        }), 400

    try:
        chart = calculate_chart(
            birth_datetime=data["birth_datetime"],
            latitude=data["latitude"],
            longitude=data["longitude"],
        )
        return jsonify(chart), 200
    except ChartInputError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("D1 chart calculation failed")
        return jsonify({"error": "Chart calculation failed. Check server logs."}), 500


# ==== RUN ====
if __name__ == "__main__":
    app.run(debug=True, port=5002)