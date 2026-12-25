# app.py
from flask import Flask, request, jsonify, render_template_string, session
import requests
import base64
import json
import os
import re
import secrets
import smtplib
from email.message import EmailMessage
import hashlib
import hmac
from datetime import datetime, timezone, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import text
from account_store import db, User, SavedKundli, LoginFailure, PasswordResetToken
from astrology_engine import ChartInputError, calculate_chart
from divisional_engine import (
    build_divisional_chart, analyze_d7, analyze_d10,
    build_special_divisional_chart, analyze_d2, analyze_d3, analyze_d12,
)
from timezone_utils import (
    AmbiguousLocalTimeError, NonexistentLocalTimeError, local_utc_offset,
)
HUGGING_FACE_TOKEN = os.environ.get("HUGGING_FACE_TOKEN")

# ==== SETUP ====
app = Flask(__name__)
database_url = os.environ.get("DATABASE_URL", "sqlite:///kundlimaker.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-only-change-me"),
    SQLALCHEMY_DATABASE_URI=database_url,
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 14,
)
db.init_app(app)
with app.app_context():
    db.create_all()


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if (request.path.startswith("/api/auth/") or request.path.startswith("/api/kundlis")
            or "reset_token" in request.args):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    if request.is_secure or os.environ.get("RENDER"):
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

# Hugging Face API Configuration
API_URL = "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0"

# ==== HTML UI ====
html_template = r"""
<!DOCTYPE html>
<html>
<head>
    <title>Horoscope & Image Generator</title>
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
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
        .km-dashboard{background:#fff;border:1px solid #e1e8f0;border-radius:16px;padding:clamp(14px,2.2vw,24px);box-shadow:0 8px 28px rgba(31,55,85,.05)}
        .km-dashboard h3{scroll-margin-top:88px}
        .km-dashboard .km-kpi{transition:border-color .18s ease,transform .18s ease}
        .km-dashboard .km-kpi:hover{border-color:#a9bfd9;transform:translateY(-1px)}
        .km-dashboard .km-tabs button:focus-visible,.km-result-nav a:focus-visible{outline:3px solid #7da6d5;outline-offset:2px}
        .km-dashboard .km-chart-grid{gap:10px}
        .km-dashboard .km-house{display:flex;flex-direction:column;justify-content:flex-start;min-width:0;background:linear-gradient(180deg,#fff,#f8fbff)}
        .km-dashboard .km-house:nth-child(4n+1){border-top:3px solid #8aa9ce}
        .km-dashboard .km-house:nth-child(4n+2){border-top:3px solid #b3c4d8}
        .km-dashboard .km-house:nth-child(4n+3){border-top:3px solid #d2b78b}
        .km-dashboard .km-house:nth-child(4n){border-top:3px solid #9dbeb6}
        .km-table-caption{text-align:left;padding:0 0 9px;color:#334b66;font-weight:700}
        .km-table thead th{position:sticky;top:0;z-index:1}
        .km-dashboard .km-dasha{min-width:0;overflow-wrap:anywhere}

        .km-dashboard *{box-sizing:border-box}
        .km-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;margin:16px 0}
        .km-kpi{background:#f8fafc;border:1px solid #dbe4ef;border-radius:12px;padding:14px;text-align:left}
        .km-kpi small{display:block;color:#64748b;font-size:12px;margin-bottom:5px}
        .km-kpi strong{font-size:17px;color:#183b67}
        .km-tabs{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0 12px}
        .km-tabs button{background:#e8eef7;color:#24466f;padding:9px 16px}
        .km-tabs button.active{background:#24518a;color:#fff}
        .km-chart-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
        .km-house{min-height:112px;background:#fff;border:1px solid #d6deea;border-radius:10px;padding:10px;text-align:left}
        .km-house small{display:block;color:#64748b;font-size:11px}
        .km-house b{display:block;color:#24518a;font-size:13px;margin:4px 0}
        .km-grahas{display:flex;flex-wrap:wrap;gap:5px;margin-top:7px}
        .km-graha{background:#edf3fa;color:#243f60;border-radius:6px;padding:4px 6px;font-size:11px}
        .km-table-wrap{max-height:min(58vh,520px);overflow:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;margin-top:18px}
        .km-table{width:100%;border-collapse:collapse;font-size:13px;text-align:left}
        .km-table th,.km-table td{padding:9px;border-bottom:1px solid #e2e8f0;white-space:nowrap}
        .km-table th{background:#f1f5f9;color:#334155}
        .km-dasha-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:8px;margin-top:12px}
        .km-dasha{border:1px solid #dbe4ef;border-radius:9px;padding:10px;background:#fbfdff}
        .km-dasha strong{display:block;color:#24518a}
        .km-dasha small{color:#64748b}
        .km-subtitle{color:#334155;text-align:left;margin:22px 0 10px;font-size:18px}
        .km-method{font-size:12px;color:#64748b;margin-top:14px;line-height:1.5}

        /* UX refresh: responsive workspace shell */
        body{padding:0;background:#f4f7fb;color:#172b45;display:block;min-height:100vh}
        .container{max-width:1240px;width:calc(100% - 40px);margin:28px auto 56px;padding:0 0 32px;background:transparent;box-shadow:none;border-radius:0}
        .km-result-nav{position:sticky;top:8px;z-index:5;display:flex;gap:8px;overflow-x:auto;padding:9px;margin:12px 0 16px;border:1px solid #dce5ef;border-radius:12px;background:rgba(255,255,255,.96);box-shadow:0 4px 16px rgba(31,55,85,.07);scrollbar-width:thin}
        .km-result-nav a{flex:0 0 auto;padding:8px 12px;border-radius:8px;background:#eef4fb;color:#24466f;text-decoration:none;font-size:13px;font-weight:600;white-space:nowrap}
        .km-result-nav a:focus-visible{outline:2px solid #24518a;outline-offset:2px}
        #km-chart-overview,#km-chart-analytics,#km-chart-science,#km-chart-divisional,#km-chart-vargas{scroll-margin-top:78px}
        .km-stepper{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 18px}
        .km-step{display:flex;align-items:center;gap:9px;min-width:0;padding:10px 12px;border:1px solid #e1e8f0;border-radius:10px;background:#f8fafc}
        .km-step>span{display:grid;place-items:center;flex:0 0 28px;height:28px;border-radius:50%;background:#e5edf7;color:#345b87;font-size:12px;font-weight:700}
        .km-step strong,.km-step small{display:block;line-height:1.35}
        .km-step strong{font-size:12px;color:#334b66}
        .km-step small{font-size:11px;color:#7b8ba0;margin-top:2px}
        .km-step.is-current{border-color:#9bb9dc;background:#eff5fc}
        .km-step.is-current>span{background:#24518a;color:#fff}
        .km-topbar{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:16px 22px;background:#fff;border:1px solid #e1e8f0;border-radius:16px;box-shadow:0 5px 22px rgba(28,54,85,.05);margin-bottom:22px}
        .km-brand{display:flex;align-items:center;gap:11px;color:#183b67;font-weight:700;letter-spacing:.02em}
        .km-brand-mark{display:grid;place-items:center;width:38px;height:38px;border-radius:12px;background:#e8f0fb;color:#24518a;font-size:20px}
        .km-topnav{display:flex;gap:8px;flex-wrap:wrap}
        .km-topnav a{padding:9px 12px;border-radius:9px;color:#34516f;text-decoration:none;font-size:13px;font-weight:600}
        .km-topnav a:hover{background:#edf3fa;color:#173f70}
        .container>h1{display:none}
        #accountPanel,.container>section{margin:0 0 22px!important;padding:24px!important;background:#fff!important;border:1px solid #e1e8f0!important;border-radius:16px!important;box-shadow:0 5px 22px rgba(28,54,85,.045)}
        #accountPanel h2,#accountPanel h3,.container>section h2{color:#183b67;text-align:left;margin:0 0 12px}
        #accountPanel>p:first-of-type,.container>section>p{color:#64748b;line-height:1.6}
        #accountControls{max-width:none!important;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px!important}
        #accountControls label,#kundliForm label,#completePasswordReset label{display:flex;flex-direction:column;gap:6px;color:#334b66;font-size:13px;font-weight:600}
        input,select{width:100%;min-height:44px;padding:10px 12px!important;border:1px solid #cbd7e5!important;border-radius:9px!important;background:#fff!important;color:#1e293b;font:inherit;box-sizing:border-box}
        input:focus,select:focus{outline:3px solid rgba(49,111,179,.15);border-color:#3978b9!important}
        button{border-radius:9px!important;box-shadow:none!important;font-weight:600}
        button:hover{transform:translateY(-1px);box-shadow:0 4px 12px rgba(36,81,138,.13)!important}
        #registerAccount,#loginAccount,#kundliForm button[type=submit],#requestPasswordReset{background:#24518a}
        #logoutAccount,#completePasswordResetButton{background:#e8eef7;color:#24466f}
        #savedKundlis{padding:12px;border:1px dashed #cbd7e5;border-radius:10px;background:#f8fafc;color:#64748b}
        .container>hr{display:none}
        #kundliForm{grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:14px!important;align-items:end}
        #kundliForm>label:nth-of-type(1),#kundliForm>label:nth-of-type(4){grid-column:1/-1}
        #searchBirthPlace,#kundliForm>small,#placeResults,#placeSelected{grid-column:1/-1}
        #searchBirthPlace{justify-self:start;background:#e8eef7;color:#24466f}
        #placeSelected{margin:0;padding:10px 12px;background:#f5f8fc;border-radius:8px;color:#52677f;font-size:13px}
        #kundliForm>button[type=submit]{grid-column:1/-1;justify-self:end;min-width:210px}
        #kundliStatus:empty,#kundliOutput:empty{display:none}
        #kundliOutput{margin-top:18px}
        .container>.section-title{text-align:left;color:#183b67;margin:30px 0 12px}
        .controls{justify-content:flex-start;background:#fff;border:1px solid #e1e8f0;border-radius:14px;padding:16px}
        .controls select{max-width:260px}
        #result,#imageResult{background:#fff;border-color:#e1e8f0}
        @media(max-width:760px){
          .container{width:calc(100% - 24px);margin:12px auto 32px}
          .km-topbar{align-items:flex-start;flex-direction:column;padding:14px}
          .km-result-nav{top:4px;margin:8px 0 12px}.km-result-nav a{padding:8px 10px;font-size:12px}
          .km-stepper{gap:6px}.km-step{align-items:flex-start;flex-direction:column;padding:9px 8px;gap:6px}.km-step strong{font-size:11px}.km-step small{font-size:10px}
          .km-topnav{width:100%}.km-topnav a{padding:8px 9px}
          #accountPanel,.container>section{padding:17px!important}
          #accountControls{grid-template-columns:1fr}
          #kundliForm{grid-template-columns:1fr!important}
          #kundliForm>label,#kundliForm>small,#kundliForm>button,#placeResults,#placeSelected{grid-column:1!important}
          #kundliForm>button[type=submit]{width:100%;justify-self:stretch}
          .controls{align-items:stretch;flex-direction:column}
          .controls select{max-width:none}
        }

        @media(max-width:560px){.km-dashboard{padding:12px;border-radius:12px}.km-dashboard .km-chart-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.km-dashboard .km-house{min-height:100px;padding:8px}.km-dashboard .km-kpi strong{font-size:15px}.km-table th,.km-table td{padding:8px;font-size:12px}}
        @media(max-width:380px){.km-dashboard .km-chart-grid{grid-template-columns:1fr}.km-dashboard .km-house{min-height:88px}.km-dashboard .km-kpi{padding:11px}}

        /* Workspace polish: parallax atmosphere, responsive masonry library and motion */
        html{scroll-behavior:smooth;scroll-padding-top:86px}
        body{position:relative;isolation:isolate;background:#f3f7fc}
        body::before{content:"";position:fixed;inset:0;z-index:-2;pointer-events:none;background:radial-gradient(ellipse at 12% 8%,rgba(104,153,210,.17),transparent 34%),radial-gradient(ellipse at 88% 24%,rgba(184,203,226,.22),transparent 32%),linear-gradient(180deg,#f7faff 0%,#edf3fa 55%,#f8fbff 100%);background-attachment:fixed}
        .km-topbar{position:sticky;top:0;z-index:30;backdrop-filter:blur(14px);background:rgba(255,255,255,.9);transition:box-shadow .25s ease,transform .25s ease}
        .km-topbar.is-scrolled{box-shadow:0 10px 28px rgba(28,54,85,.12)}
        .km-topnav a,.km-library-link,.km-top-button{transition:background .2s ease,color .2s ease,transform .2s ease,box-shadow .2s ease}
        .km-library{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:0 0 20px;padding:14px;border:1px solid #dce6f1;border-radius:15px;background:rgba(255,255,255,.78);box-shadow:0 6px 20px rgba(28,54,85,.04)}
        .km-library-heading{grid-column:1/-1;display:flex;justify-content:space-between;align-items:center;gap:10px;color:#24466f;font-weight:700;font-size:13px}
        .km-library-link{display:flex;align-items:center;gap:9px;min-height:56px;padding:10px 12px;border:1px solid #e2eaf3;border-radius:11px;background:linear-gradient(145deg,#fff,#f7faff);color:#28496d;text-decoration:none;font-size:12px;font-weight:650}
        .km-library-link:hover{transform:translateY(-3px);border-color:#a9c2df;box-shadow:0 8px 18px rgba(36,81,138,.1)}
        .km-library-link span{display:grid;place-items:center;flex:0 0 30px;height:30px;border-radius:9px;background:#e8f0fb;color:#24518a;font-size:15px}
        .km-top-button{position:fixed;right:20px;bottom:22px;z-index:50;width:48px;height:48px;border:1px solid #c7d8eb;border-radius:50%!important;background:#24518a;color:#fff;box-shadow:0 8px 22px rgba(24,59,103,.25)!important;opacity:0;visibility:hidden;transform:translateY(12px);cursor:pointer}
        .km-top-button.is-visible{opacity:1;visibility:visible;transform:translateY(0)}
        .km-footer{display:flex;justify-content:space-between;align-items:center;gap:16px;margin:28px 0 0;padding:20px 6px;border-top:1px solid #d9e3ef;color:#64748b;font-size:12px}
        .km-footer a{color:#315b89;text-decoration:none;font-weight:650}
        .km-reveal{opacity:0;transform:translateY(16px);transition:opacity .55s ease,transform .55s cubic-bezier(.2,.7,.2,1)}
        /* Dynamic chart panels must never remain hidden while the reveal observer waits. */
        #kundliOutput .km-dashboard.km-reveal{opacity:1!important;transform:none!important;visibility:visible!important}
        .km-reveal.is-in{opacity:1;transform:translateY(0)}
        .km-dashboard,.km-dashboard .km-kpi,.km-dashboard .km-house,.km-dashboard .km-dasha,.km-dashboard [style*="border:1px solid"]{transition:transform .22s ease,box-shadow .22s ease,border-color .22s ease}
        .km-dashboard .km-kpi:hover,.km-dashboard .km-house:hover,.km-dashboard .km-dasha:hover{transform:translateY(-2px);box-shadow:0 8px 18px rgba(36,81,138,.08)}
        .km-cycle-card{margin:12px 0;padding:14px;border:1px solid #dbe5f0;border-radius:14px;background:linear-gradient(145deg,#fff,#f7faff)}
        .km-cycle-layout{display:grid;grid-template-columns:minmax(190px,260px) minmax(0,1fr);gap:16px;align-items:center}
        .km-cycle-ring{width:100%;max-width:250px;height:auto;display:block;margin:auto}
        .km-cycle-legend{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}
        .km-cycle-item{display:flex;align-items:center;gap:7px;padding:7px 8px;border:1px solid #e5edf5;border-radius:8px;background:#fff;font-size:12px;color:#334b66}
        .km-cycle-dot{width:9px;height:9px;border-radius:50%;flex:0 0 9px}
        .km-cycle-item strong{margin-left:auto;color:#183b67;font-variant-numeric:tabular-nums}
        .km-cycle-note{font-size:12px;color:#64748b;line-height:1.55}
        @media(max-width:760px){.km-library{grid-template-columns:repeat(2,minmax(0,1fr));padding:10px}.km-library-link{min-height:50px;padding:8px}.km-footer{align-items:flex-start;flex-direction:column}.km-cycle-layout{grid-template-columns:1fr}.km-cycle-ring{max-width:220px}.km-top-button{right:13px;bottom:14px}}
        @media(max-width:380px){.km-library{gap:7px}.km-library-link{font-size:11px;gap:6px}.km-library-link span{flex-basis:26px;height:26px}.km-cycle-legend{grid-template-columns:1fr}}
        @media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}.km-reveal,.km-library-link,.km-top-button,.km-dashboard *{transition:none!important;animation:none!important}.km-reveal{opacity:1;transform:none}}

        /* Mobile-first safeguards: viewport scaling, intrinsic sizing and overflow control */
        *,*::before,*::after{box-sizing:border-box}
        html,body{width:100%;max-width:100%;overflow-x:hidden}
        .container{width:min(1240px,calc(100% - 40px));min-width:0}
        .container>*,.km-dashboard,.km-dashboard>*{min-width:0;max-width:100%}
        .km-topbar,.km-topnav{min-width:0;max-width:100%;flex-wrap:wrap}
        .km-library{grid-template-columns:repeat(4,minmax(0,1fr));min-width:0}
        .km-library-link{min-width:0;overflow-wrap:anywhere}
        #accountPanel,#accountControls,#kundliForm,.container>section{min-width:0;max-width:100%}
        #kundliForm label,#accountControls label{min-width:0;overflow-wrap:anywhere}
        .km-dashboard{overflow:hidden}
        .km-dashboard table{max-width:100%;display:block;overflow-x:auto;-webkit-overflow-scrolling:touch}
        .km-dashboard pre{max-width:100%;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
        .km-dashboard svg{max-width:100%;height:auto}
        @media(max-width:900px){.container{width:calc(100% - 32px)}.km-library{grid-template-columns:repeat(3,minmax(0,1fr))}.km-dashboard .km-chart-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
        @media(max-width:760px){.container{width:calc(100% - 24px);margin:12px auto 28px}.km-topbar{position:relative;gap:10px}.km-topnav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));width:100%}.km-topnav a{text-align:center;padding:9px 6px}.km-library{grid-template-columns:repeat(2,minmax(0,1fr))}.km-library-heading{align-items:flex-start;flex-direction:column}.km-dashboard{padding:12px!important}.km-dashboard .km-chart-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.km-cycle-layout{grid-template-columns:minmax(0,1fr)}.km-cycle-legend{grid-template-columns:repeat(2,minmax(0,1fr))}.km-result-nav{max-width:100%;overflow-x:auto}}
        @media(max-width:420px){.container{width:calc(100% - 20px)}.km-topnav{grid-template-columns:1fr}.km-library{grid-template-columns:1fr}.km-dashboard .km-chart-grid{grid-template-columns:1fr}.km-cycle-legend{grid-template-columns:1fr}.km-stepper{grid-template-columns:1fr}.km-step{flex-direction:row;align-items:center}.km-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.km-footer{overflow-wrap:anywhere}}
        @media(prefers-reduced-motion:reduce){.km-reveal{opacity:1!important;transform:none!important}}
    </style>
</head>
<body>
    <div class="container">
        <header class="km-topbar"><div class="km-brand"><span class="km-brand-mark">✦</span><span>KUNDALI MAKER<small style="display:block;font-size:11px;font-weight:400;color:#71839a;letter-spacing:0">Vedic astrology workspace</small></span></div><nav class="km-topnav" aria-label="Main navigation"><a href="#kundliForm">New Kundli</a><a href="#accountPanel">My Kundlis</a><a href="#result">Horoscope</a></nav></header>
        <nav class="km-library" aria-label="Workspace quick library">
          <div class="km-library-heading"><span>✦ Workspace Library</span><span style="font-weight:400;color:#71839a">Quick access · responsive shortcuts</span></div>
          <a class="km-library-link" href="#accountPanel"><span>▤</span>Saved Kundlis</a>
          <a class="km-library-link" href="#kundliForm"><span>✧</span>Birth Details</a>
          <a class="km-library-link" href="#result"><span>☼</span>Horoscope</a>
          <a class="km-library-link" href="#imageResult"><span>▧</span>Image Studio</a>
          <a class="km-library-link" href="#kundliOutput"><span>◈</span>Chart Dashboard</a>
          <a class="km-library-link" href="#kundliOutput"><span>◎</span>Cycles & Dasha</a>
          <a class="km-library-link" href="#kundliOutput"><span>▦</span>Analytics Library</a>
          <a class="km-library-link" href="#kundliOutput"><span>⌂</span>Back to Workspace</a>
        </nav>
        <h1>Horoscope & Image Generator</h1>
        <section id="accountPanel" style="margin:28px 0;padding:22px;border:1px solid #cbd5e1;border-radius:12px;background:#f8fafc">
          <h2>My Kundli Account</h2>
          <p id="accountState">Sign in or create an account to save your Kundlis.</p>
          <div id="accountControls" style="display:grid;gap:10px;max-width:460px">
            <label>Name (for new account) <input id="accountName" type="text" maxlength="100" autocomplete="name"></label>
            <label>Email <input id="accountEmail" type="email" maxlength="254" autocomplete="email" required></label>
            <label>Password (minimum 10 characters) <input id="accountPassword" type="password" minlength="10" maxlength="128" autocomplete="current-password" required></label>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button id="registerAccount" type="button">Create Account</button>
              <button id="loginAccount" type="button">Login</button>
              <button id="logoutAccount" type="button" style="display:none">Logout</button>
            </div>
          </div>
          <div id="passwordRecovery" style="margin-top:12px;padding-top:12px;border-top:1px solid #dbe3ec">
            <h3 style="text-align:left">Forgot password?</h3>
            <p>Enter your account email. If it exists, a reset link will be sent when email delivery is configured.</p>
            <button id="requestPasswordReset" type="button">Send Password Reset Link</button>
            <div id="completePasswordReset" style="display:none;margin-top:12px">
              <label>New password (10–128 characters) <input id="resetNewPassword" type="password" minlength="10" maxlength="128" autocomplete="new-password"></label>
              <button id="completePasswordResetButton" type="button">Set New Password</button>
            </div>
          </div>
          <p id="accountStatus" role="status" aria-live="polite"></p>
          <h3>My Saved Kundlis</h3><div id="savedKundlis">Login to see your saved charts.</div>
        </section>

        <hr>


        <section style="margin:28px 0;padding:22px;border:1px solid #ddd;border-radius:12px">
          <h2>Vedic Kundli Generator</h2>
          <nav class="km-stepper" aria-label="Kundli creation steps">
            <div class="km-step is-current"><span>1</span><div><strong>Birth details</strong><small>Date and time</small></div></div>
            <div class="km-step"><span>2</span><div><strong>Birthplace</strong><small>Search and confirm</small></div></div>
            <div class="km-step"><span>3</span><div><strong>Generate</strong><small>Review your chart</small></div></div>
          </nav>
          <form id="kundliForm" style="display:grid;gap:12px">\n            <label>Name (optional) <input id="personName" type="text" maxlength="100"></label>
            <label>Birth date <input id="birthDate" type="date" required></label>
            <label>Birth time (seconds supported) <input id="birthTime" type="time" step="1" required></label>
            <label>Birth city / place <input id="birthPlace" type="search" placeholder="Enter city, e.g. Jhansi" autocomplete="off" required></label>
            <button id="searchBirthPlace" type="button">Search birthplace</button>
            <small>Place search powered by <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a>.</small>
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
        <footer class="km-footer"><span>© Kundali Maker · Vedic calculation workspace</span><span><a href="#kundliForm">New chart</a> · <a href="#accountPanel">Saved Kundlis</a> · <a href="#top">Back to top</a></span></footer>
    </div>
    <button class="km-top-button" id="kmBackToTop" type="button" aria-label="Back to top" title="Back to top">↑</button>

    <script>
        let selectedPlace = null;
        let selectedTimezone = null;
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
            placeSelected.textContent = "Enter the full place name, then select Search birthplace.";
            placeResults.replaceChildren();
        });

        async function searchBirthPlaces() {
            const query = placeInput.value.trim();
            if (query.length < 3) {
                placeResults.textContent = "Enter at least 3 characters.";
                return;
            }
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
        }

        document.getElementById("searchBirthPlace").addEventListener("click", searchBirthPlaces);
        placeInput.addEventListener("keydown", (event) => {
            if (event.key === "Enter") {
                event.preventDefault();
                searchBirthPlaces();
            }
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

        const VEDIC_SIGNS = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"];
        function renderChartDashboard(chart) {
            const root = document.createElement("section");
            root.className = "km-dashboard";
            const kpis = document.createElement("div");
            kpis.className = "km-kpis";
            const cards = [
                ["D1 Lagna", chart.ascendant.sign],
                ["Lagna degree", chart.ascendant.degree_text],
                ["Moon sign", chart.planets.Moon.sign],
                ["Moon nakshatra", chart.planets.Moon.nakshatra.name + " · Pada " + chart.planets.Moon.nakshatra.pada],
                ["D9 Lagna", chart.navamsha_d9.ascendant.sign],
                ["Dasha at birth", chart.vimshottari_dasha.balance_at_birth.mahadasha_lord]
            ];
            cards.forEach(([label,value]) => {
                const card=document.createElement("div"); card.className="km-kpi";
                const small=document.createElement("small"); small.textContent=label;
                const strong=document.createElement("strong"); strong.textContent=value;
                card.append(small,strong); kpis.append(card);
            });
            root.append(kpis);

            const tabs=document.createElement("div"); tabs.className="km-tabs";
            const d1Button=document.createElement("button"); d1Button.type="button"; d1Button.textContent="D1 · Rashi";
            const d9Button=document.createElement("button"); d9Button.type="button"; d9Button.textContent="D9 · Navamsha";
            const chartGrid=document.createElement("div"); chartGrid.className="km-chart-grid"; chartGrid.setAttribute("role","group"); chartGrid.setAttribute("aria-label","12-house Vedic chart");
            const tableWrap=document.createElement("div"); tableWrap.className="km-table-wrap";
            function renderDivision(division) {
                const isD1=division==="D1";
                const asc=isD1?chart.ascendant:chart.navamsha_d9.ascendant;
                const planets=isD1?chart.planets:chart.navamsha_d9.planets;
                d1Button.classList.toggle("active",isD1); d9Button.classList.toggle("active",!isD1);
                chartGrid.replaceChildren(); tableWrap.replaceChildren();
                for(let house=1;house<=12;house++){
                    const sign=VEDIC_SIGNS[(asc.sign_index+house-1)%12];
                    const cell=document.createElement("div"); cell.className="km-house";
                    const number=document.createElement("small"); number.textContent="HOUSE "+house;
                    const signName=document.createElement("b"); signName.textContent=sign;
                    const occupants=document.createElement("div"); occupants.className="km-grahas";
                    Object.entries(planets).filter(([,p])=>p.house===house).forEach(([name])=>{
                        const tag=document.createElement("span"); tag.className="km-graha"; tag.textContent=name; occupants.append(tag);
                    });
                    if(!occupants.childElementCount){const empty=document.createElement("span");empty.className="km-graha";empty.textContent="—";occupants.append(empty);}
                    cell.append(number,signName,occupants); chartGrid.append(cell);
                }
                const table=document.createElement("table"); table.className="km-table"; table.setAttribute("aria-label",isD1?"D1 planetary positions":"D9 Navamsha planetary positions");
                const caption=document.createElement("caption"); caption.className="km-table-caption"; caption.textContent=isD1?"D1 · Planetary positions":"D9 · Navamsha positions"; table.append(caption);
                const head=document.createElement("thead"); const hr=document.createElement("tr");
                (isD1?["Graha","Rashi","Degree","Nakshatra / Pada","House","Status"]:["Graha","Navamsha Rashi","Degree","House"]).forEach(label=>{const th=document.createElement("th");th.textContent=label;th.scope="col";hr.append(th);});
                head.append(hr); table.append(head);
                const body=document.createElement("tbody");
                Object.entries(planets).forEach(([name,p])=>{
                    const row=document.createElement("tr");
                    const values=isD1?[name,p.sign,String(p.degree).padStart(2,"0")+"° "+String(p.minute).padStart(2,"0")+"'",
                        p.nakshatra.name+" / "+p.nakshatra.pada,String(p.house),p.retrograde?"Vakri":"Direct"]:
                        [name,p.sign,(Number(p.degree)||0).toFixed(2)+"°",String(p.house)];
                    values.forEach(value=>{const td=document.createElement("td");td.textContent=value;row.append(td);});
                    body.append(row);
                });
                table.append(body); tableWrap.append(table);
            }
            d1Button.addEventListener("click",()=>renderDivision("D1"));
            d9Button.addEventListener("click",()=>renderDivision("D9"));
            tabs.append(d1Button,d9Button);
            root.append(tabs,chartGrid,tableWrap);
            renderDivision("D1");

            const dashaTitle=document.createElement("h3"); dashaTitle.className="km-subtitle"; dashaTitle.textContent="Vimshottari Mahadasha";
            const balance=document.createElement("p");
            balance.textContent="Birth nakshatra: "+chart.vimshottari_dasha.birth_nakshatra+
                " · Starting lord: "+chart.vimshottari_dasha.birth_nakshatra_lord+
                " · Balance at birth: "+chart.vimshottari_dasha.balance_at_birth.remaining_days.toFixed(1)+" days";
            const dashaGrid=document.createElement("div"); dashaGrid.className="km-dasha-grid";
            chart.vimshottari_dasha.mahadasha_periods.forEach(period=>{
                const item=document.createElement("div");item.className="km-dasha";
                const lord=document.createElement("strong");lord.textContent=period.lord+" · "+period.duration_years+" years";
                const dates=document.createElement("small");dates.textContent=period.start_date.slice(0,10)+" → "+period.end_date.slice(0,10);
                const antar=document.createElement("small");
                antar.textContent="अंतर्दशाएँ: "+(period.antardasha_periods||[]).map(p=>p.lord).join(" → ");
                item.append(lord,dates,antar);dashaGrid.append(item);
            });
            const currentDasha=document.createElement("p");currentDasha.className="km-method";
            currentDasha.textContent="वर्तमान महादशा / अंतर्दशा: "+(chart.vimshottari_dasha.active_mahadasha||"चक्र से बाहर")+" / "+(chart.vimshottari_dasha.active_antardasha||"—");
            const yogaTitle=document.createElement("h3"); yogaTitle.className="km-subtitle"; yogaTitle.textContent="Detected D1 Yogas";
            const yogaGrid=document.createElement("div"); yogaGrid.className="km-dasha-grid";
            const yogas=Array.isArray(chart.yogas_d1)?chart.yogas_d1:[];
            if(yogas.length){
                yogas.forEach(yoga=>{
                    const item=document.createElement("div");item.className="km-dasha";
                    const name=document.createElement("strong");name.textContent=yoga.name;
                    const basis=document.createElement("small");basis.textContent=yoga.basis;
                    const rule=document.createElement("small");rule.textContent=yoga.rule;
                    item.append(name,basis,rule);yogaGrid.append(item);
                });
            } else {
                const none=document.createElement("p");none.textContent="No yoga matched the current basic detection rules. This does not mean the chart has no yogas.";yogaGrid.append(none);
            }
            const interp=chart.interpretation_d1||{};
            const interpTitle=document.createElement("h3");interpTitle.className="km-subtitle";interpTitle.textContent="हिंदी फलित संकेत";
            const interpTabs=document.createElement("div");interpTabs.className="km-tabs";
            const houseBtn=document.createElement("button");houseBtn.type="button";houseBtn.textContent="भाववार फल";
            const planetBtn=document.createElement("button");planetBtn.type="button";planetBtn.textContent="ग्रहवार फल";
            const interpGrid=document.createElement("div");interpGrid.className="km-dasha-grid";
            function renderInterpretations(mode){
                const items=mode==="house"?(interp.house_notes||[]):(interp.planetary_notes||[]);
                houseBtn.classList.toggle("active",mode==="house");planetBtn.classList.toggle("active",mode==="planet");
                interpGrid.replaceChildren();
                items.forEach(note=>{
                    const item=document.createElement("div");item.className="km-dasha";
                    const heading=document.createElement("strong");
                    heading.textContent=mode==="house"?("भाव "+note.house+" · "+note.title):note.title;
                    const summary=document.createElement("small");summary.textContent=note.summary;
                    const detail=document.createElement("small");detail.textContent=mode==="house"?note.interpretation:(note.context+" नक्षत्र: "+note.nakshatra+" · पाद "+note.pada);
                    item.append(heading,summary,detail);interpGrid.append(item);
                });
            }
            houseBtn.addEventListener("click",()=>renderInterpretations("house"));
            planetBtn.addEventListener("click",()=>renderInterpretations("planet"));
            interpTabs.append(houseBtn,planetBtn);renderInterpretations("house");
            const strengthTitle=document.createElement("h3");strengthTitle.className="km-subtitle";strengthTitle.textContent="ग्रहबल संकेत और दृष्टि";
            const strengthTabs=document.createElement("div");strengthTabs.className="km-tabs";
            const dignityBtn=document.createElement("button");dignityBtn.type="button";dignityBtn.textContent="उच्च-नीच / अस्त";
            const aspectBtn=document.createElement("button");aspectBtn.type="button";aspectBtn.textContent="ग्रह दृष्टि";
            const friendshipBtn=document.createElement("button");friendshipBtn.type="button";friendshipBtn.textContent="ग्रह मैत्री";
            const strengthGrid=document.createElement("div");strengthGrid.className="km-dasha-grid";
            function renderStrength(mode){
                strengthGrid.replaceChildren();
                dignityBtn.classList.toggle("active",mode==="dignity");aspectBtn.classList.toggle("active",mode==="aspect");friendshipBtn.classList.toggle("active",mode==="friendship");
                if(mode==="dignity"){
                    const details=chart.planetary_strength_d1||{};
                    Object.entries(details).forEach(([planet,detail])=>{
                        const item=document.createElement("div");item.className="km-dasha";
                        const heading=document.createElement("strong");heading.textContent=planet+" · "+detail.dignity;
                        const state=document.createElement("small");state.textContent=(detail.combust?"अस्त/Combust":"अस्त नहीं")+" · "+(detail.retrograde?"वक्री":"मार्गी")+" · सूर्य से दूरी "+detail.sun_angular_distance+"°";
                        const note=document.createElement("small");note.textContent=detail.notes;
                        item.append(heading,state,note);strengthGrid.append(item);
                    });
                } else if(mode==="aspect") {
                    const details=chart.graha_aspects_d1||{};
                    Object.entries(details).forEach(([planet,items])=>{
                        const item=document.createElement("div");item.className="km-dasha";
                        const heading=document.createElement("strong");heading.textContent=planet+" की दृष्टि";
                        const detail=document.createElement("small");detail.textContent=items.map(x=>x.count_from_planet+"वीं दृष्टि → भाव "+x.target_house).join(" · ");
                        const occupied=document.createElement("small");occupied.textContent=items.filter(x=>x.occupied_by.length).map(x=>"भाव "+x.target_house+": "+x.occupied_by.join(", ")).join(" | ")||"लक्षित भावों में अन्य ग्रह नहीं";
                        item.append(heading,detail,occupied);strengthGrid.append(item);
                    });
                } else {
                    const matrix=chart.graha_friendships_d1||{};
                    const labels={intimate_friend:"अति मित्र",friend:"मित्र",neutral:"सम",enemy:"शत्रु",bitter_enemy:"अति शत्रु"};
                    Object.entries(matrix.relationships||{}).forEach(([planet,relations])=>{
                        const item=document.createElement("div");item.className="km-dasha";
                        const heading=document.createElement("strong");heading.textContent=planet+" की मैत्री";
                        const detail=document.createElement("small");
                        detail.textContent=Object.entries(relations).map(([other,value])=>other+": "+labels[value.five_fold]+" (नैसर्गिक "+labels[value.natural]+", तात्कालिक "+(value.temporary==="friend"?"मित्र":"शत्रु")+")").join(" · ");
                        item.append(heading,detail);strengthGrid.append(item);
                    });
                }
            }
            dignityBtn.addEventListener("click",()=>renderStrength("dignity"));
            aspectBtn.addEventListener("click",()=>renderStrength("aspect"));
            friendshipBtn.addEventListener("click",()=>renderStrength("friendship"));
            strengthTabs.append(dignityBtn,aspectBtn,friendshipBtn);renderStrength("dignity");
            const method=document.createElement("p");method.className="km-method";
            method.textContent=(interp.disclaimer||"पारंपरिक ज्योतिषीय संकेत; निश्चित भविष्यवाणी नहीं।")+" उच्च-नीच/स्वराशि, औसत अस्त-सीमा, पराशरी ग्रह-दृष्टि और सात ग्रहों की नैसर्गिक/तात्कालिक/पंचधा मैत्री; पूर्ण षड्बल नहीं। राहु-केतु मैत्री तालिका में शामिल नहीं।";

            const shadbalaTitle=document.createElement("h3");shadbalaTitle.className="km-subtitle";shadbalaTitle.textContent="षड्बल संकेतक (प्रारंभिक घटक)";
            root.append(shadbalaTitle);
            const shadbalaData=chart.shadbala_indicators_d1||{};
            const shadbalaGrid=document.createElement("div");shadbalaGrid.className="km-dasha-grid";
            Object.entries(shadbalaData.by_planet||{}).forEach(([planet,item])=>{
                const card=document.createElement("div");card.className="km-dasha";
                const heading=document.createElement("strong");heading.textContent=planet+" · आंशिक योग "+item.partial_total+" "+(shadbalaData.units||"विरूप");
                const parts=document.createElement("small");parts.textContent=Object.entries(item.components||{}).map(([k,v])=>k.replaceAll("_"," ")+": "+v).join(" · ");
                const note=document.createElement("small");note.textContent=item.notes||"";
                card.append(heading,parts,note);shadbalaGrid.append(card);
            });
            root.append(shadbalaGrid);
            const shadbalaNote=document.createElement("p");shadbalaNote.className="km-method";
            shadbalaNote.textContent=(shadbalaData.disclaimer||"यह पूर्ण शास्त्रीय षड्बल नहीं है.")+" यह केवल चार घटकों का आंशिक योग है, पूर्ण षड्बल या ग्रहों की अंतिम रैंकिंग नहीं। शामिल: उच्चबल, ज्यामितीय अनुमानित दिग्बल, पक्षबल का phase अनुमान और नैसर्गिक बल।";
            root.append(shadbalaNote);
            const omitted=shadbalaData.omitted_components||[];
            if(omitted.length){
                const omittedNote=document.createElement("small");omittedNote.className="km-method";
                omittedNote.textContent="अभी शामिल नहीं: "+omitted.join(" · ");
                root.append(omittedNote);
            }

            const bhavaTitle=document.createElement("h3");bhavaTitle.className="km-subtitle";bhavaTitle.textContent="भावबल संकेतक · 12 भाव";
            root.append(bhavaTitle);
            const bhavaData=chart.bhava_bala_indicators_d1||{};
            const bhavaGrid=document.createElement("div");bhavaGrid.className="km-dasha-grid";
            (bhavaData.houses||[]).forEach(row=>{
                const card=document.createElement("div");card.className="km-dasha";
                const heading=document.createElement("strong");heading.textContent="भाव "+row.house+" · "+row.sign;
                const detail=document.createElement("small");detail.textContent="भावेश "+row.lord+" · प्रारंभिक ग्रह-बल "+row.lord_partial_strength+" · SAV "+row.sav_bindus;
                const occupants=document.createElement("small");occupants.textContent="स्थित ग्रह: "+(row.occupants||[]).join(", ")+" · दृष्टि: "+(row.aspected_by||[]).join(", ");
                card.append(heading,detail,occupants);bhavaGrid.append(card);
            });
            root.append(bhavaGrid);
            const bhavaNote=document.createElement("p");bhavaNote.className="km-method";bhavaNote.textContent=bhavaData.disclaimer||"भावबल के संकेत अलग-अलग दिखाए गए हैं; पूर्ण शास्त्रीय भावबल नहीं।";root.append(bhavaNote);

            const auditTitle=document.createElement("h3");auditTitle.className="km-subtitle";auditTitle.textContent="अष्टकवर्ग गणना ऑडिट";
            root.append(auditTitle);
            const auditData=chart.ashtakavarga_audit_d1||{};
            const auditGrid=document.createElement("div");auditGrid.className="km-dasha-grid";
            (auditData.checks||[]).forEach(check=>{
                const card=document.createElement("div");card.className="km-dasha";
                const heading=document.createElement("strong");heading.textContent=(check.passed?"✓ ":"⚠ ")+check.check;
                const detail=document.createElement("small");detail.textContent="अपेक्षित: "+check.expected+" · प्राप्त: "+check.actual;
                card.append(heading,detail);auditGrid.append(card);
            });
            root.append(auditGrid);
            const auditNote=document.createElement("p");auditNote.className="km-method";auditNote.textContent="ऑडिट स्थिति: "+(auditData.status||"review")+" · "+(auditData.caveats||[]).join(" ");root.append(auditNote);
            const lifeTitle=document.createElement("h3");lifeTitle.className="km-subtitle";lifeTitle.textContent="भावेश विश्लेषण और जीवन क्षेत्र";
            const lifeTabs=document.createElement("div");lifeTabs.className="km-tabs";
            const lifeGrid=document.createElement("div");lifeGrid.className="km-dasha-grid";
            const bhaveshData=chart.bhavesh_analysis_d1||{};
            const lifeAreas=bhaveshData.life_areas||{};
            const lifeModes=[["wealth","धन"],["career","करियर"],["marriage","विवाह"],["bhavesh","12 भावेश"]];
            function renderLife(mode){
                lifeGrid.replaceChildren();
                lifeTabs.querySelectorAll("button").forEach(b=>b.classList.toggle("active",b.dataset.mode===mode));
                const factors=mode==="bhavesh"?(bhaveshData.bhavesh||[]):((lifeAreas[mode]||{}).factors||[]);
                factors.forEach(factor=>{
                    const item=document.createElement("div");item.className="km-dasha";
                    const heading=document.createElement("strong");
                    heading.textContent=mode==="bhavesh"?("भाव "+factor.house+" · "+factor.house_name+" — "+factor.lord_hi):("भाव "+factor.house+" · "+factor.house_name+" — "+factor.lord);
                    const detail=document.createElement("small");
                    detail.textContent=mode==="bhavesh"?factor.interpretation:factor.summary+" राशि: "+factor.lord_sign+" · स्थिति: "+factor.dignity;
                    const extra=document.createElement("small");
                    extra.textContent=mode==="bhavesh"?("स्वामित्व वाले भाव: "+factor.owns_houses.join(", ")):("अस्त: "+(factor.combust?"हाँ":"नहीं")+" · वक्री: "+(factor.retrograde?"हाँ":"नहीं")+" · दृष्टि: "+(factor.aspected_by.join(", ")||"कोई दर्ज नहीं"));
                    item.append(heading,detail,extra);lifeGrid.append(item);
                });
                const note=document.createElement("p");note.className="km-method";
                note.textContent=mode==="bhavesh"?(bhaveshData.disclaimer||"भावेश स्थिति संकेत।"):((lifeAreas[mode]||{}).meaning+" "+(lifeAreas[mode]||{}).caveat);
                lifeGrid.append(note);
            }
            lifeModes.forEach(([mode,label])=>{const b=document.createElement("button");b.type="button";b.textContent=label;b.dataset.mode=mode;b.addEventListener("click",()=>renderLife(mode));lifeTabs.append(b);});
            renderLife("wealth");
            const ashtaTitle=document.createElement("h3");ashtaTitle.className="km-subtitle";ashtaTitle.textContent="अष्टकवर्ग — भिन्नाष्टकवर्ग और सर्वाष्टकवर्ग";
            const ashtaTabs=document.createElement("div");ashtaTabs.className="km-tabs";
            const ashtaGrid=document.createElement("div");ashtaGrid.className="km-dasha-grid";
            const ashtaData=chart.ashtakavarga_d1||{};
            const bav=ashtaData.bhinna_ashtakavarga||{};
            const sav=ashtaData.sarvashtakavarga||{};
            const shodhana=chart.ashtakavarga_shodhana_d1||{};
            const tri=shodhana.trikona_shodhana||{};
            const eka=shodhana.ekadhipatya_shodhana||{};
            const grahaLabels={Sun:"सूर्य",Moon:"चंद्र",Mars:"मंगल",Mercury:"बुध",Jupiter:"गुरु",Venus:"शुक्र",Saturn:"शनि"};
            const ashtaModes=[["SAV","मूल SAV"],["TRI","त्रिकोण SAV"],["EKA","एकाधिपत्य SAV"],
                ...Object.entries(grahaLabels).map(([p,n])=>[p,n+" मूल BAV"]),
                ...Object.entries(grahaLabels).map(([p,n])=>["TRI_"+p,n+" त्रिकोण BAV"]),
                ...Object.entries(grahaLabels).map(([p,n])=>["EKA_"+p,n+" एकाधिपत्य BAV"])];
            function renderAshta(mode){
                ashtaGrid.replaceChildren();
                ashtaTabs.querySelectorAll("button").forEach(b=>b.classList.toggle("active",b.dataset.mode===mode));
                const isTri=mode==="TRI"||mode.startsWith("TRI_");
                const isEka=mode==="EKA"||mode.startsWith("EKA_");
                const planetKey=mode.startsWith("TRI_")?mode.slice(4):mode.startsWith("EKA_")?mode.slice(4):mode;
                const table=mode==="SAV"?sav:mode==="TRI"?tri.sarvashtakavarga:mode==="EKA"?eka.sarvashtakavarga:
                    isTri?tri.bhinna_ashtakavarga[planetKey]:isEka?eka.bhinna_ashtakavarga[planetKey]:bav[mode];
                if(!table)return;
                const total=document.createElement("p");total.className="km-method";
                const selected=ashtaModes.find(x=>x[0]===mode);
                total.textContent=selected[1]+" · कुल बिंदु: "+table.total_bindus;
                ashtaGrid.append(total);
                (table.by_house||[]).forEach(row=>{
                    const item=document.createElement("div");item.className="km-dasha";
                    const heading=document.createElement("strong");heading.textContent="भाव "+row.house+" · "+row.sign;
                    const points=document.createElement("div");points.textContent=row.bindus+" बिंदु";
                    item.append(heading,points);ashtaGrid.append(item);
                });
                const note=document.createElement("p");note.className="km-method";
                note.textContent=(isTri||isEka)?(shodhana.note||"शोधित बिंदु; मूल BAV/SAV अलग सुरक्षित हैं।"):(ashtaData.interpretation_note||"अष्टकवर्ग पारंपरिक तुलनात्मक संकेत है।");
                ashtaGrid.append(note);
            }
            ashtaModes.forEach(([mode,label])=>{const b=document.createElement("button");b.type="button";b.textContent=label;b.dataset.mode=mode;b.addEventListener("click",()=>renderAshta(mode));ashtaTabs.append(b);});
            renderAshta("SAV");
            const pindaTitle=document.createElement("h3");pindaTitle.className="km-subtitle";pindaTitle.textContent="अष्टकवर्ग पिण्ड साधना — राशि, ग्रह और शोध्य पिण्ड";
            const pindaTabs=document.createElement("div");pindaTabs.className="km-tabs";
            const pindaGrid=document.createElement("div");pindaGrid.className="km-dasha-grid";
            const pindaData=chart.ashtakavarga_pinda_d1||{};
            const pindaVariants=pindaData.variants||{};
            const pindaLabels={Sun:"सूर्य",Moon:"चंद्र",Mars:"मंगल",Mercury:"बुध",Jupiter:"गुरु",Venus:"शुक्र",Saturn:"शनि"};
            function renderPinda(variant){
                pindaGrid.replaceChildren();
                pindaTabs.querySelectorAll("button").forEach(b=>b.classList.toggle("active",b.dataset.variant===variant));
                const data=pindaVariants[variant]||{};
                const rows=data.by_planet||{};
                Object.entries(pindaLabels).forEach(([key,label])=>{
                    const row=rows[key];if(!row)return;
                    const item=document.createElement("div");item.className="km-dasha";
                    const strong=document.createElement("strong");strong.textContent=label+" · शोध्य पिण्ड: "+row.shodhya_pinda;
                    const detail=document.createElement("small");detail.textContent="राशि पिण्ड: "+row.rashi_pinda+" · ग्रह पिण्ड: "+row.graha_pinda;
                    item.append(strong,detail);pindaGrid.append(item);
                });
                const note=document.createElement("p");note.className="km-method";note.textContent=pindaData.note||"पिण्ड गणना एक पारंपरिक गणितीय संकेत है।";pindaGrid.append(note);
            }
            [["prose_reading","BPHS गद्य-पाठ"],["parenthetical_table_reading","कोष्ठक गुणक-सारणी"]].forEach(([variant,label])=>{
                const b=document.createElement("button");b.type="button";b.textContent=label;b.dataset.variant=variant;
                b.addEventListener("click",()=>renderPinda(variant));pindaTabs.append(b);
            });
            renderPinda(pindaData.default_variant||"prose_reading");
            const timingTitle=document.createElement("h3");timingTitle.className="km-subtitle";timingTitle.textContent="विंशोत्तरी दशा — धन, करियर और विवाह समय-संकेत";
            const timingTabs=document.createElement("div");timingTabs.className="km-tabs";
            const timingGrid=document.createElement("div");timingGrid.className="km-dasha-grid";
            const timingData=chart.dasha_life_area_timing||{};
            const timingAreas=timingData.life_area_timing||{};
            const timingModes=[["wealth","धन"],["career","करियर"],["marriage","विवाह"]];
            function renderTiming(mode){
                timingGrid.replaceChildren();
                timingTabs.querySelectorAll("button").forEach(b=>b.classList.toggle("active",b.dataset.mode===mode));
                const area=timingAreas[mode]||{};
                const current=area.current_periods||[];
                const heading=document.createElement("p");heading.className="km-method";
                heading.textContent=area.title+" · संबंधित भाव: "+(area.houses_considered||[]).join(", ");
                timingGrid.append(heading);
                if(current.length){
                    current.forEach(p=>{
                        const item=document.createElement("div");item.className="km-dasha";
                        const strong=document.createElement("strong");strong.textContent="वर्तमान: "+p.mahadasha_lord+" महादशा / "+p.antardasha_lord+" अंतर्दशा";
                        const detail=document.createElement("small");detail.textContent="ग्रह-संबंध: "+(p.related_grahas||[]).map(g=>g.planet+" ("+g.reasons.join("; ")+")").join(" · ");
                        item.append(strong,detail);timingGrid.append(item);
                    });
                }else{
                    const none=document.createElement("p");none.className="km-method";none.textContent="दिए गए 120-वर्षीय महादशा चक्र में वर्तमान तारीख का सक्रिय काल नहीं मिला।";timingGrid.append(none);
                }
                const future=(area.periods||[]).filter(p=>new Date(p.end_date)>new Date()&&p.has_house_connection).slice(0,12);
                future.forEach(p=>{
                    const item=document.createElement("div");item.className="km-dasha";
                    const strong=document.createElement("strong");strong.textContent=p.mahadasha_lord+" / "+p.antardasha_lord;
                    const detail=document.createElement("small");detail.textContent=new Date(p.start_date).toLocaleDateString()+" – "+new Date(p.end_date).toLocaleDateString()+" · "+p.related_grahas.map(g=>g.planet).join(", ");
                    item.append(strong,detail);timingGrid.append(item);
                });
                const note=document.createElement("p");note.className="km-method";note.textContent=area.note||timingData.disclaimer||"दशा संकेत पारंपरिक और गैर-निश्चित हैं।";timingGrid.append(note);
            }
            timingModes.forEach(([mode,label])=>{const b=document.createElement("button");b.type="button";b.textContent=label;b.dataset.mode=mode;b.addEventListener("click",()=>renderTiming(mode));timingTabs.append(b);});
            renderTiming("wealth");
            const marriageTitle=document.createElement("h3");marriageTitle.className="km-subtitle";marriageTitle.textContent="D1 + D9 विवाह / साझेदारी विश्लेषण";
            const marriageGrid=document.createElement("div");marriageGrid.className="km-dasha-grid";
            const marriage=chart.marriage_analysis_d1_d9||{};
            [marriage.d1_seventh_house,marriage.d9_seventh_house].forEach((item,index)=>{
                if(!item)return;
                const card=document.createElement("div");card.className="km-dasha";
                const strong=document.createElement("strong");strong.textContent=(index===0?"D1":"D9")+" सप्तम भाव · "+item.sign;
                const detail=document.createElement("small");detail.textContent="स्वामी: "+item.lord+" · स्वामी का भाव: "+item.lord_house+" · स्थित ग्रह: "+(item.occupants||[]).join(", ")+" · दृष्टि: "+(item.aspected_by||[]).join(", ");
                card.append(strong,detail);marriageGrid.append(card);
            });
            (marriage.cross_chart_planets||[]).forEach(row=>{
                const card=document.createElement("div");card.className="km-dasha";
                const strong=document.createElement("strong");strong.textContent=(row.planet||"ग्रह")+" · D1/D9 तुलना";
                const detail=document.createElement("small");detail.textContent="D1: "+row.d1_sign+" (भाव "+row.d1_house+", "+row.d1_dignity+") · D9: "+row.d9_sign+" (भाव "+row.d9_house+", "+row.d9_dignity+")"+(row.vargottama?" · वर्गोत्तम":"")+(row.retrograde_d1?" · D1 वक्री":"");
                card.append(strong,detail);marriageGrid.append(card);
            });
            [["D1",marriage.d1_relationship_houses||[]],["D9",marriage.d9_relationship_houses||[]]].forEach(([label,rows])=>{
                rows.forEach(row=>{
                    const card=document.createElement("div");card.className="km-dasha";
                    const strong=document.createElement("strong");strong.textContent=label+" भाव "+row.house+" · "+row.label+" · "+row.sign;
                    const detail=document.createElement("small");detail.textContent="भावेश "+row.lord+" → "+row.lord_sign+" / भाव "+row.lord_house+" ("+row.lord_dignity+") · स्थित ग्रह: "+row.occupants.join(", ");
                    card.append(strong,detail);marriageGrid.append(card);
                });
            });
            const marriageNote=document.createElement("p");marriageNote.className="km-method";marriageNote.textContent=marriage.interpretation_note||"यह पारंपरिक संरचनात्मक विश्लेषण है, निश्चित भविष्यवाणी नहीं।";marriageGrid.append(marriageNote);

            function renderDivisionalSection(titleText, chartKey, analysisKey, housesKey, noteKey, focusTitle) {
                const title=document.createElement("h3");title.className="km-subtitle";title.textContent=titleText;root.append(title);
                const grid=document.createElement("div");grid.className="km-dasha-grid";
                const division=chart[chartKey]||{};const analysis=chart[analysisKey]||{};
                const asc=division.ascendant||{};
                const ascCard=document.createElement("div");ascCard.className="km-dasha";
                const ascStrong=document.createElement("strong");ascStrong.textContent=division.division+" लग्न · "+(asc.sign||"");
                const ascDetail=document.createElement("small");ascDetail.textContent="गणना पद्धति: "+(division.method||"");
                ascCard.append(ascStrong,ascDetail);grid.append(ascCard);
                (analysis[housesKey]||[]).forEach(row=>{
                    const card=document.createElement("div");card.className="km-dasha";
                    const strong=document.createElement("strong");strong.textContent="भाव "+row.house+" · "+row.label+" · "+row.sign;
                    const detail=document.createElement("small");detail.textContent="भावेश "+row.lord+" → "+row.lord_sign+" / भाव "+row.lord_house+" · ग्रह: "+(row.occupants||[]).join(", ");
                    card.append(strong,detail);grid.append(card);
                });
                const note=document.createElement("p");note.className="km-method";note.textContent=analysis[noteKey]||"";grid.append(note);root.append(grid);
            }
            renderDivisionalSection("D10 · दशमांश — करियर / कर्म विश्लेषण","dashamsha_d10","dashamsha_analysis_d10","focus_houses","note","कर्म भाव");
            renderDivisionalSection("D7 · सप्तमांश — संतान / सृजन संकेत","saptamsha_d7","saptamsha_analysis_d7","focus_houses","note","संतान भाव");
            renderDivisionalSection("D2 · होरा — धन एवं संसाधन","hora_d2","hora_analysis_d2","focus_houses","note","धन भाव");
            renderDivisionalSection("D3 · द्रेष्काण — पराक्रम एवं सहोदर","drekkana_d3","drekkana_analysis_d3","focus_houses","note","पराक्रम भाव");
            renderDivisionalSection("D12 · द्वादशांश — माता-पिता एवं वंश","dwadashamsha_d12","dwadashamsha_analysis_d12","focus_houses","note","वंश भाव");
            renderDivisionalSection("D16 · षोडशांश — सुख-सुविधाएँ","shodashamsha_d16","shodashamsha_analysis_d16","focus_houses","note","सुख भाव");
            renderDivisionalSection("D20 · विंशांश — साधना एवं आध्यात्मिकता","vimshamsha_d20","vimshamsha_analysis_d20","focus_houses","note","साधना भाव");
            renderDivisionalSection("D24 · चतुर्विंशांश — शिक्षा एवं विद्या","siddhamsha_d24","siddhamsha_analysis_d24","focus_houses","note","विद्या भाव");
            renderDivisionalSection("D30 · त्रिंशांश — चुनौतियाँ एवं सावधानी","trimsamsha_d30","trimsamsha_analysis_d30","focus_houses","note","त्रिंशांश भाव");
            renderDivisionalSection("D40 · खवेदांश — वंशगत प्रभाव","khavedamsha_d40","khavedamsha_analysis_d40","focus_houses","note","खवेदांश भाव");
            renderDivisionalSection("D45 · अक्षवेदांश — चरित्र एवं संस्कार","akshavedamsha_d45","akshavedamsha_analysis_d45","focus_houses","note","अक्षवेदांश भाव");

            renderDivisionalSection("D60 · षष्ट्यंश — सूक्ष्म पारंपरिक संकेत","shashtiamsha_d60","shashtiamsha_analysis_d60","focus_houses","note","षष्ट्यंश भाव");
            const d60Data=chart.shashtiamsha_d60||{};
            const d60Title=document.createElement("h3");d60Title.className="km-subtitle";d60Title.textContent="D60 ग्रह स्थिति · षष्ट्यंश नाम";
            const d60Grid=document.createElement("div");d60Grid.className="km-dasha-grid";
            Object.entries(d60Data.planets||{}).forEach(([name,pos])=>{
                const card=document.createElement("div");card.className="km-dasha";
                const heading=document.createElement("strong");heading.textContent=name+" · "+pos.sign+" · भाव "+pos.house;
                const detail=document.createElement("small");detail.textContent="अंश "+pos.shashtiamsha_name+" (#"+pos.shashtiamsha_number+") · "+pos.nature;
                const span=document.createElement("small");span.textContent="जन्म राशि में भाग "+pos.division_part+" · सीमा "+pos.segment_start_degree+"°–"+pos.segment_end_degree+"°";
                card.append(heading,detail,span);d60Grid.append(card);
            });
            const d60Warning=document.createElement("p");d60Warning.className="km-method";d60Warning.textContent=(d60Data.birth_time_sensitivity||"D60 अत्यधिक जन्म-समय संवेदनशील है.")+" · अंशों की शुभ/अशुभ प्रकृति पारंपरिक वर्गीकरण है, निश्चित परिणाम नहीं।";
            d60Grid.append(d60Warning);root.append(d60Title,d60Grid);

            const sensitivity=chart.d60_time_sensitivity||{};
            const sensitivityTitle=document.createElement("h3");sensitivityTitle.className="km-subtitle";sensitivityTitle.textContent="D60 जन्म-समय संवेदनशीलता परीक्षण";
            const sensitivityGrid=document.createElement("div");sensitivityGrid.className="km-dasha-grid";
            (sensitivity.samples||[]).forEach(sample=>{
                const item=document.createElement("div");item.className="km-dasha";
                const heading=document.createElement("strong");heading.textContent=(sample.offset_minutes>0?"+":"")+sample.offset_minutes+" मिनट";
                const detail=document.createElement("small");detail.textContent=sample.changed_count+" स्थिति बदली";
                const names=document.createElement("small");names.textContent=(sample.changed_positions||[]).join(", ")||"कोई D60 सीमा पार नहीं हुई";
                item.append(heading,detail,names);sensitivityGrid.append(item);
            });
            const sensitivityNote=document.createElement("p");sensitivityNote.className="km-method";sensitivityNote.textContent=sensitivity.note||"यह केवल गणितीय संवेदनशीलता परीक्षण है, जन्म-समय सुधार नहीं।";
            sensitivityGrid.append(sensitivityNote);root.append(sensitivityTitle,sensitivityGrid);

            const d1d9Sensitivity=chart.d1_d9_time_sensitivity||{};
            const d1d9Title=document.createElement("h3");d1d9Title.className="km-subtitle";d1d9Title.textContent="D1 / D9 जन्म-समय स्थिरता";
            const d1d9Grid=document.createElement("div");d1d9Grid.className="km-dasha-grid";
            (d1d9Sensitivity.samples||[]).forEach(sample=>{
                const item=document.createElement("div");item.className="km-dasha";
                const heading=document.createElement("strong");heading.textContent=(sample.offset_minutes>0?"+":"")+sample.offset_minutes+" मिनट";
                const d1=document.createElement("small");d1.textContent="D1: "+sample.d1_changed_count+" बदलाव · "+((sample.d1_changed_positions||[]).join(", ")||"स्थिर");
                const d9=document.createElement("small");d9.textContent="D9: "+sample.d9_changed_count+" बदलाव · "+((sample.d9_changed_positions||[]).join(", ")||"स्थिर");
                item.append(heading,d1,d9);d1d9Grid.append(item);
            });
            const d1d9Note=document.createElement("p");d1d9Note.className="km-method";d1d9Note.textContent=d1d9Sensitivity.note||"यह केवल गणितीय संवेदनशीलता परीक्षण है।";
            d1d9Grid.append(d1d9Note);root.append(d1d9Title,d1d9Grid);

            const vargaSensitivity=chart.divisional_time_sensitivity||{};
            const vargaTitle=document.createElement("h3");vargaTitle.className="km-subtitle";vargaTitle.textContent="अन्य 11 वर्ग कुंडलियों की समय-संवेदनशीलता";
            const vargaWrap=document.createElement("div");vargaWrap.className="km-table-wrap";
            const vargaTable=document.createElement("table");vargaTable.className="km-table";
            const vargaHead=document.createElement("thead");const vargaHeadRow=document.createElement("tr");
            ["समय बदलाव","कुल बदलाव",...(vargaSensitivity.divisions||[])].forEach(label=>{const th=document.createElement("th");th.textContent=label;vargaHeadRow.append(th);});
            vargaHead.append(vargaHeadRow);vargaTable.append(vargaHead);
            const vargaBody=document.createElement("tbody");
            (vargaSensitivity.samples||[]).forEach(sample=>{
                const row=document.createElement("tr");
                const vals=[(sample.offset_minutes>0?"+":"")+sample.offset_minutes+" मिनट",String(sample.total_changed_positions),...(vargaSensitivity.divisions||[]).map(key=>String(sample.divisions[key]?.changed_count??0))];
                vals.forEach(value=>{const td=document.createElement("td");td.textContent=value;row.append(td);});
                vargaBody.append(row);
            });
            vargaTable.append(vargaBody);vargaWrap.append(vargaTable);
            const vargaNote=document.createElement("p");vargaNote.className="km-method";vargaNote.textContent=vargaSensitivity.note||"यह केवल गणितीय संवेदनशीलता परीक्षण है।";
            root.append(vargaTitle,vargaWrap,vargaNote);

            const transitTitle=document.createElement("h3");transitTitle.className="km-subtitle";transitTitle.textContent="वर्तमान गोचर — लाहिड़ी / निरयन";
            const transitGrid=document.createElement("div");transitGrid.className="km-dasha-grid";
            const transit=chart.transit_snapshot||{};
            const transitRows=Object.entries(transit.transiting_planets||{});
            transitRows.forEach(([name,pos])=>{
                const item=document.createElement("div");item.className="km-dasha";
                const strong=document.createElement("strong");strong.textContent=name+" · "+pos.sign+" "+pos.degree+"°";
                const detail=document.createElement("small");detail.textContent="लग्न से भाव "+pos.house_from_lagna+(pos.retrograde?" · वक्री":"");
                item.append(strong,detail);transitGrid.append(item);
            });
            const transitNote=document.createElement("p");transitNote.className="km-method";transitNote.textContent=transit.note||"गोचर स्थिति समय के साथ बदलती है।";transitGrid.append(transitNote);

            const synthesisTitle=document.createElement("h3");synthesisTitle.className="km-subtitle";synthesisTitle.textContent="दशा + गोचर संयुक्त संकेत";
            const synthesisGrid=document.createElement("div");synthesisGrid.className="km-dasha-grid";
            const synthesis=chart.dasha_transit_synthesis||{};
            const synthesisHead=document.createElement("p");synthesisHead.className="km-method";
            synthesisHead.textContent="सक्रिय काल: "+(synthesis.active_mahadasha||"उपलब्ध नहीं")+" महादशा / "+(synthesis.active_antardasha||"उपलब्ध नहीं")+" अंतर्दशा";
            synthesisGrid.append(synthesisHead);
            const synthesisAreas=synthesis.life_areas||{};
            Object.entries(synthesisAreas).forEach(([key,area])=>{
                const item=document.createElement("div");item.className="km-dasha";
                const strong=document.createElement("strong");strong.textContent=({wealth:"धन",career:"करियर",marriage:"विवाह"}[key]||key);
                const detail=document.createElement("small");detail.textContent="दशा स्वामी: "+(area.dasha_lords||[]).map(x=>x.dasha_lord+" (संबंधित भाव "+x.owns_relevant_houses.join(", ")+")").join(" · ")+" · गोचर ग्रह: "+(area.transit_occupants_in_relevant_houses||[]).map(x=>x.graha+" (भाव "+x.house+")").join(", ");
                item.append(strong,detail);synthesisGrid.append(item);
            });
            const synthesisNote=document.createElement("p");synthesisNote.className="km-method";synthesisNote.textContent=synthesis.note||"यह दशा-गोचर overlap है, घटना की गारंटी नहीं।";synthesisGrid.append(synthesisNote);
            root.append(dashaTitle,balance,currentDasha,dashaGrid,yogaTitle,yogaGrid,interpTitle,interpTabs,interpGrid,strengthTitle,strengthTabs,strengthGrid,lifeTitle,lifeTabs,lifeGrid,ashtaTitle,ashtaTabs,ashtaGrid,pindaTitle,pindaTabs,pindaGrid,timingTitle,timingTabs,timingGrid,marriageTitle,marriageGrid,transitTitle,transitGrid,synthesisTitle,synthesisGrid,method);
            return root;
        }

        function renderAstrologyAnalytics(chart) {
            const panel = document.createElement("section");
            panel.style.cssText = "margin:18px 0;padding:18px;border:1px solid #cbd5e1;border-radius:12px;background:#fff";
            const title = document.createElement("h3");
            title.textContent = "Astrology Data Analytics Lab";
            const intro = document.createElement("p");
            intro.className = "km-method";
            intro.textContent = "D1 के ग्रह-स्थान से निकले descriptive statistics और visual distributions; ये ज्योतिषीय घटनाओं की probability या guarantee नहीं हैं।";
            panel.append(title, intro);

            const planets = Object.entries(chart.planets || {});
            const values = planets.map(([name, p]) => ({name, degree: Number(p.degree || 0) + Number(p.minute || 0) / 60, longitude: Number(p.longitude), house: Number(p.house), sign: p.sign}));
            const valid = values.filter(p => Number.isFinite(p.longitude) && Number.isFinite(p.house));
            const sorted = values.map(p => p.degree).filter(Number.isFinite).sort((a,b) => a-b);
            const mean = sorted.length ? sorted.reduce((a,b)=>a+b,0)/sorted.length : 0;
            const median = sorted.length ? (sorted.length%2 ? sorted[(sorted.length-1)/2] : (sorted[sorted.length/2-1]+sorted[sorted.length/2])/2) : 0;
            const freq = new Map();
            sorted.forEach(v => { const k=v.toFixed(1); freq.set(k,(freq.get(k)||0)+1); });
            const maxFreq = Math.max(0,...freq.values());
            const modes = [...freq.entries()].filter(([,n])=>n===maxFreq && n>1).map(([v])=>v+"°");
            const stats = document.createElement("div"); stats.className="km-kpis";
            [["Mean · औसत",mean.toFixed(2)+"°"],["Median · मध्यिका",median.toFixed(2)+"°"],["Mode · बहुलक",modes.length?modes.join(", "):"कोई दोहराव नहीं"],["Planets analysed",String(sorted.length)]].forEach(([label,value])=>{
                const card=document.createElement("div");card.className="km-kpi";
                const small=document.createElement("small");small.textContent=label;
                const strong=document.createElement("strong");strong.textContent=value;card.append(small,strong);stats.append(card);
            });
            panel.append(stats);
            const exportRow = document.createElement("div");
            exportRow.style.cssText = "display:flex;justify-content:flex-end;margin:10px 0";
            const exportButton = document.createElement("button");
            exportButton.type = "button";
            exportButton.className = "km-button";
            exportButton.textContent = "Download Analytics CSV";
            exportButton.addEventListener("click", () => {
                const csvRows = [
                    ["Planet", "Sign", "Degree within sign", "Longitude", "House"],
                    ...values.map(p => [p.name, p.sign || "", p.degree.toFixed(4),
                        Number.isFinite(p.longitude) ? p.longitude.toFixed(6) : "", p.house || ""])
                ];
                const csv = csvRows.map(row => row.map(value =>
                    '"' + String(value ?? "").replace(/"/g, '""') + '"'
                ).join(",")).join("\\r\\n");
                const blob = new Blob(["\\uFEFF", csv], {type: "text/csv;charset=utf-8"});
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = "kundli-planet-analytics.csv";
                document.body.append(link);
                link.click();
                link.remove();
                URL.revokeObjectURL(url);
            });
            exportRow.append(exportButton);
            panel.append(exportRow);

            const section = (textValue) => { const h=document.createElement("h4");h.className="km-subtitle";h.textContent=textValue;panel.append(h); };
            section("Planetary Degree · Bar Chart");
            const barWrap=document.createElement("div");barWrap.style.cssText="display:grid;gap:9px";
            values.forEach(p=>{
                const row=document.createElement("div");row.style.cssText="display:grid;grid-template-columns:82px 1fr 52px;gap:8px;align-items:center";
                const label=document.createElement("small");label.textContent=p.name;
                const track=document.createElement("div");track.style.cssText="height:13px;background:#e8eef7;border-radius:8px;overflow:hidden";
                const bar=document.createElement("div");bar.style.cssText="height:100%;background:#3975b9;border-radius:8px;width:"+Math.max(0,Math.min(100,p.degree/30*100))+"%";
                track.append(bar);
                const value=document.createElement("small");value.textContent=p.degree.toFixed(1)+"°";
                row.append(label,track,value);barWrap.append(row);
            });
            panel.append(barWrap);

            section("House Occupancy · Pie / Probability Distribution");
            const houseCounts=Array.from({length:12},(_,i)=>valid.filter(p=>p.house===i+1).length);
            const total=houseCounts.reduce((a,b)=>a+b,0);
            const palette=["#24518a","#3d78b5","#5b9bd5","#7db7dc","#93a4c4","#7b8d42","#b08b45","#a46b65","#6d8b88","#8b75a5","#bf875d","#65758b"];
            let cursor=0;
            const stops=houseCounts.map((n,i)=>{const start=cursor;cursor+=total?n/total*100:0;return palette[i]+" "+start+"% "+cursor+"%";});
            const pieRow=document.createElement("div");pieRow.style.cssText="display:flex;gap:18px;align-items:center;flex-wrap:wrap";
            const pie=document.createElement("div");pie.setAttribute("role","img");pie.setAttribute("aria-label","Observed planet share by house");
            pie.style.cssText="width:170px;height:170px;border-radius:50%;background:conic-gradient("+(stops.join(",")||"#e2e8f0 0% 100%")+" );flex:none";
            const legend=document.createElement("div");legend.style.cssText="display:grid;grid-template-columns:repeat(2,minmax(105px,1fr));gap:6px";
            houseCounts.forEach((n,i)=>{
                const item=document.createElement("small");item.textContent="भाव "+(i+1)+": "+n+" · "+(total?(n/total*100).toFixed(1):"0.0")+"%";
                item.style.color=palette[i];legend.append(item);
            });
            pieRow.append(pie,legend);panel.append(pieRow);

            section("Ashtakavarga Graphical Analysis · अष्टकवर्ग");
            const ashtaka=chart.ashtakavarga_d1||{};
            const savRows=(ashtaka.sarvashtakavarga&&ashtaka.sarvashtakavarga.by_house)||[];
            const bavTables=ashtaka.bhinna_ashtakavarga||{};
            if(savRows.length===12){
                const savTitle=document.createElement("strong");savTitle.textContent="Sarvashtakavarga · 12-house Bindu Bar Chart";
                panel.append(savTitle);
                const savChart=document.createElementNS("http://www.w3.org/2000/svg","svg");
                savChart.setAttribute("viewBox","0 0 620 300");savChart.setAttribute("role","img");
                savChart.setAttribute("aria-label","Sarvashtakavarga bindu scores across twelve houses");
                savChart.style.cssText="width:100%;height:auto;max-width:700px;display:block;margin:8px auto";
                const maxSav=Math.max(1,...savRows.map(row=>Number(row.bindus)||0));
                savRows.forEach((entry,index)=>{
                    const y=12+index*23,score=Math.max(0,Number(entry.bindus)||0),width=score/maxSav*430;
                    const label=document.createElementNS("http://www.w3.org/2000/svg","text");
                    label.setAttribute("x","4");label.setAttribute("y",String(y+13));label.setAttribute("font-size","12");
                    label.textContent="H"+entry.house+" · "+entry.sign;savChart.append(label);
                    const track=document.createElementNS("http://www.w3.org/2000/svg","rect");
                    track.setAttribute("x","150");track.setAttribute("y",String(y));track.setAttribute("width","430");track.setAttribute("height","16");track.setAttribute("rx","4");track.setAttribute("fill","#e8eef7");savChart.append(track);
                    const bar=document.createElementNS("http://www.w3.org/2000/svg","rect");
                    bar.setAttribute("x","150");bar.setAttribute("y",String(y));bar.setAttribute("width",String(width));bar.setAttribute("height","16");bar.setAttribute("rx","4");bar.setAttribute("fill","#3975b9");savChart.append(bar);
                    const value=document.createElementNS("http://www.w3.org/2000/svg","text");
                    value.setAttribute("x",String(Math.min(600,158+width)));value.setAttribute("y",String(y+13));value.setAttribute("font-size","12");value.setAttribute("font-weight","700");value.textContent=String(score);savChart.append(value);
                });
                panel.append(savChart);
                const heatTitle=document.createElement("strong");heatTitle.textContent="Bhinna Ashtakavarga · Graha × House Heatmap";
                heatTitle.style.cssText="display:block;margin-top:14px";panel.append(heatTitle);
                const heatWrap=document.createElement("div");heatWrap.className="km-table-wrap";
                const heat=document.createElement("table");heat.className="km-table";
                const heatHead=document.createElement("thead"),heatHr=document.createElement("tr");
                ["Graha",...savRows.map(entry=>"H"+entry.house)].forEach(label=>{const th=document.createElement("th");th.textContent=label;heatHr.append(th);});
                heatHead.append(heatHr);heat.append(heatHead);
                const heatBody=document.createElement("tbody");
                ["Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn"].forEach(planet=>{
                    const table=bavTables[planet],houses=table&&table.by_house;
                    if(!Array.isArray(houses)||houses.length!==12)return;
                    const tr=document.createElement("tr"),name=document.createElement("th");name.textContent=planet;tr.append(name);
                    houses.forEach(entry=>{
                        const score=Math.max(0,Number(entry.bindus)||0),td=document.createElement("td");
                        const intensity=Math.min(1,score/8);
                        const red=Math.round(255-35*intensity),green=Math.round(255-75*intensity),blue=Math.round(255-130*intensity);
                        td.textContent=String(score);td.title=planet+" · House "+entry.house+": "+score+" bindus";
                        td.style.cssText="text-align:center;font-weight:700;background:rgb("+red+","+green+","+blue+");color:#17324d;min-width:34px";
                        tr.append(td);
                    });
                    heatBody.append(tr);
                });
                heat.append(heatBody);heatWrap.append(heat);panel.append(heatWrap);
                const heatLegend=document.createElement("p");heatLegend.className="km-method";
                heatLegend.textContent="Heatmap रंग केवल तुलनात्मक bindu intensity दिखाते हैं; गहरे रंग अधिक bindus दर्शाते हैं। मूल BAV/SAV (शोधन से पहले) प्रदर्शित हैं।";
                panel.append(heatLegend);
                const shodhana=chart.ashtakavarga_shodhana_d1||{};
                const tri=shodhana.trikona_shodhana&&shodhana.trikona_shodhana.sarvashtakavarga;
                const eka=shodhana.ekadhipatya_shodhana&&shodhana.ekadhipatya_shodhana.sarvashtakavarga;
                if(tri&&eka){
                    const compare=document.createElement("p");compare.className="km-method";
                    compare.textContent="Shodhana audit · Trikona SAV total: "+(tri.total_bindus??"—")+" · Ekadhipatya SAV total: "+(eka.total_bindus??"—")+" · Raw SAV: "+(ashtaka.sarvashtakavarga.total_bindus??"—");
                    panel.append(compare);
                }
            }else{
                const unavailable=document.createElement("p");unavailable.className="km-method";
                unavailable.textContent="Ashtakavarga bindu data इस chart में उपलब्ध नहीं है।";
                panel.append(unavailable);
            }

            section("House × Graha · Matrix Table");
            const matrixWrap=document.createElement("div");matrixWrap.className="km-table-wrap";
            const matrix=document.createElement("table");matrix.className="km-table";
            const head=document.createElement("thead"),headRow=document.createElement("tr");
            ["House",...values.map(p=>p.name)].forEach(v=>{const th=document.createElement("th");th.textContent=v;headRow.append(th);});
            head.append(headRow);matrix.append(head);
            const body=document.createElement("tbody");
            for(let house=1;house<=12;house++){
                const row=document.createElement("tr");const th=document.createElement("th");th.textContent="भाव "+house;row.append(th);
                values.forEach(p=>{const td=document.createElement("td");td.textContent=p.house===house?"●":"—";row.append(td);});
                body.append(row);
            }
            matrix.append(body);matrixWrap.append(matrix);panel.append(matrixWrap);

            section("Geometric Yantra · Graha Chakra");
            const yantraWrap=document.createElement("div");
            yantraWrap.style.cssText="display:flex;justify-content:center;padding:14px;background:#f8fafc;border-radius:12px";
            const ns="http://www.w3.org/2000/svg";
            const yantra=document.createElementNS(ns,"svg");
            yantra.setAttribute("viewBox","0 0 320 320");yantra.setAttribute("role","img");
            yantra.setAttribute("aria-label","Decorative geometric yantra with concentric circles, lotus petals and interlocking triangles");
            yantra.style.cssText="width:min(100%,320px);height:auto";
            const addShape=(tag,attrs)=>{const el=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,v));yantra.append(el);return el;};
            const center=160;
            [142,122,92,62,22].forEach((r,i)=>addShape("circle",{cx:center,cy:center,r,fill:"none",stroke:i===0?"#b7791f":"#315b83","stroke-width":i===0?2:1.5}));
            for(let n=0;n<12;n++){
                const angle=(n*30-90)*Math.PI/180;
                const x1=center+62*Math.cos(angle),y1=center+62*Math.sin(angle);
                const x2=center+142*Math.cos(angle),y2=center+142*Math.sin(angle);
                addShape("line",{x1,y1,x2,y2,stroke:"#b7791f","stroke-width":1});
                const a1=angle-Math.PI/12,a2=angle+Math.PI/12;
                const p1=[center+92*Math.cos(a1),center+92*Math.sin(a1)];
                const p2=[center+142*Math.cos(angle),center+142*Math.sin(angle)];
                const p3=[center+92*Math.cos(a2),center+92*Math.sin(a2)];
                addShape("polygon",{points:[p1,p2,p3].map(p=>p.join(",")).join(" "),fill:"none",stroke:"#b7791f","stroke-width":1.2});
            }
            const triangle=(rotation)=>{const pts=[[160,75],[86,205],[234,205]].map(([x,y])=>{const a=rotation*Math.PI/180,dx=x-160,dy=y-160;return [160+dx*Math.cos(a)-dy*Math.sin(a),160+dx*Math.sin(a)+dy*Math.cos(a)];});addShape("polygon",{points:pts.map(p=>p.join(",")).join(" "),fill:"none",stroke:"#315b83","stroke-width":2});};
            triangle(0);triangle(180);
            addShape("circle",{cx:center,cy:center,r:8,fill:"#b7791f"});
            yantraWrap.append(yantra);panel.append(yantraWrap);
            const yantraNote=document.createElement("p");yantraNote.className="km-method";
            yantraNote.textContent="यह शैक्षिक / सजावटी ज्यामितीय रूपांकन है; पारंपरिक साधना-यंत्र का प्रमाणित अनुष्ठानिक विकल्प नहीं।";
            panel.append(yantraNote);

            section("Planetary Cycle · Dasha Wheel");
            const dasha=chart.vimshottari_dasha||{};
            const periods=Array.isArray(dasha.mahadasha_periods)?dasha.mahadasha_periods:[];
            const cycleNames=periods.map(p=>p.lord+" · "+p.duration_years+"y");
            const cycle=document.createElement("div");
            let cycleCursor=0;
            const cycleColors=["#315b83","#b7791f","#557c55","#936b9b","#a45c4a","#527f91","#8d8a4b","#6f79a8","#a26f82"];
            const cycleStops=periods.map((p,i)=>{const duration=Math.max(0,Number(p.duration_years)||0);const start=cycleCursor;cycleCursor+=duration;return cycleColors[i%cycleColors.length]+" "+(start/120*100)+"% "+(cycleCursor/120*100)+"%";});
            cycle.style.cssText="width:190px;height:190px;margin:10px auto;border-radius:50%;background:conic-gradient("+(cycleStops.join(",")||"#e2e8f0 0% 100%")+");position:relative";
            const hole=document.createElement("div");hole.style.cssText="position:absolute;inset:28%;border-radius:50%;background:white;display:grid;place-items:center;text-align:center;font-size:12px;font-weight:700;color:#315b83";hole.textContent="Vimshottari 120y";cycle.append(hole);
            panel.append(cycle);
            const cycleLegend=document.createElement("p");cycleLegend.className="km-method";cycleLegend.textContent=cycleNames.join("  •  ");panel.append(cycleLegend);

            section("Mahadasha Gantt Timeline · कालरेखा");
            const gantt=document.createElement("div");gantt.style.cssText="display:grid;gap:9px";
            const periodsWithDates=periods.map(p=>({...p,start:new Date(p.start_date),end:new Date(p.end_date)}))
                .filter(p=>Number.isFinite(p.start.getTime())&&Number.isFinite(p.end.getTime())&&p.end>p.start);
            const minTime=periodsWithDates.length?Math.min(...periodsWithDates.map(p=>p.start.getTime())):0;
            const maxTime=periodsWithDates.length?Math.max(...periodsWithDates.map(p=>p.end.getTime())):0;
            periodsWithDates.forEach((p,index)=>{
                const row=document.createElement("div");row.style.cssText="display:grid;grid-template-columns:75px 1fr;gap:8px;align-items:center";
                const label=document.createElement("small");label.textContent=p.lord;
                const track=document.createElement("div");track.style.cssText="height:18px;background:#edf2f7;border-radius:6px;position:relative;overflow:hidden";
                const bar=document.createElement("div");const left=(p.start.getTime()-minTime)/(maxTime-minTime||1)*100;
                const width=(p.end.getTime()-p.start.getTime())/(maxTime-minTime||1)*100;
                bar.style.cssText="position:absolute;left:"+left+"%;width:"+Math.max(.5,width)+"%;height:100%;background:"+cycleColors[index%cycleColors.length]+";border-radius:5px";
                track.append(bar);row.append(label,track);gantt.append(row);
            });
            panel.append(gantt);

            section("Dasha Calendar · अवधि कैलेंडर");
            const calendar=document.createElement("div");calendar.className="km-table-wrap";
            const calendarTable=document.createElement("table");calendarTable.className="km-table";
            const calendarHead=document.createElement("thead");const calendarHr=document.createElement("tr");
            ["Mahadasha","Start date","End date","Duration"].forEach(v=>{const th=document.createElement("th");th.textContent=v;calendarHr.append(th);});
            calendarHead.append(calendarHr);calendarTable.append(calendarHead);
            const calendarBody=document.createElement("tbody");
            periodsWithDates.forEach(p=>{const row=document.createElement("tr");[
                p.lord,p.start.toISOString().slice(0,10),p.end.toISOString().slice(0,10),
                (Number(p.duration_years)||0).toFixed(2)+" years"
            ].forEach(v=>{const td=document.createElement("td");td.textContent=v;row.append(td);});calendarBody.append(row);});
            calendarTable.append(calendarBody);calendar.append(calendarTable);panel.append(calendar);

            section("Calculation Flowchart");
            const flow=document.createElement("div");flow.style.cssText="display:flex;gap:7px;align-items:center;flex-wrap:wrap";
            ["Birth details","Timezone & coordinates","Sidereal D1 calculation","House / sign mapping","Statistics & charts","Varga reports / PDF"].forEach((label,i)=>{
                const node=document.createElement("div");node.textContent=label;node.style.cssText="padding:10px;border:1px solid #9bb4d0;border-radius:9px;background:#f1f6fc;color:#24466f;font-size:12px;font-weight:600";
                flow.append(node);
                if(i<5){const arrow=document.createElement("span");arrow.textContent="→";arrow.style.color="#64748b";flow.append(arrow);}
            });
            panel.append(flow);

            section("API Connector Matrix");
            const apiTable=document.createElement("table");apiTable.className="km-table";
            const apiHead=document.createElement("thead"),apiHr=document.createElement("tr");
            ["Connector / API","Purpose","Availability"].forEach(v=>{const th=document.createElement("th");th.textContent=v;apiHr.append(th);});
            apiHead.append(apiHr);apiTable.append(apiHead);
            const apiBody=document.createElement("tbody");
            [["POST /api/kundli/d1","D1 / Rashi calculation","Connected"],["POST /api/kundli/divisional","D7 / D10 varga reports","Connected"],["POST /api/kundli/vargas","D2 / D3 / D12 reports","Connected"],["GET /api/location/timezone","Birthplace timezone lookup","Connected"],["GET /api/location/search","Birthplace search","Connected"],["Account / Saved Kundlis","Login, save and retrieve","Login required"]].forEach(item=>{
                const row=document.createElement("tr");item.forEach((v,i)=>{const td=document.createElement("td");td.textContent=v;if(i===2)td.style.color=v==="Connected"?"#16734b":"#8a641d";row.append(td);});apiBody.append(row);
            });
            apiTable.append(apiBody);panel.append(apiTable);
            section("Shadbala Component Dashboard · ग्रह बल");
            const bala=chart.shadbala_indicators_d1||{};
            const balaRows=bala.by_planet||{};
            const grahas=["Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn"];
            const balaNames={Sun:"सूर्य",Moon:"चंद्र",Mars:"मंगल",Mercury:"बुध",Jupiter:"गुरु",Venus:"शुक्र",Saturn:"शनि"};
            const componentNames=[
                ["uchcha_bala","Uchcha Bala"],
                ["dig_bala_geometric","Dig Bala · geometric"],
                ["paksha_bala_phase_estimate","Paksha Bala · phase estimate"],
                ["naisargika_bala","Naisargika Bala"]
            ];
            const balaWrap=document.createElement("div");balaWrap.style.cssText="display:grid;gap:12px;margin:12px 0";
            grahas.forEach(name=>{
                const item=balaRows[name];if(!item||!item.components)return;
                const row=document.createElement("div");row.style.cssText="padding:12px;border:1px solid #dbe4ef;border-radius:10px;background:#fbfdff";
                const head=document.createElement("div");head.style.cssText="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;font-weight:700;color:#23466d";
                const label=document.createElement("span");label.textContent=balaNames[name]+" · "+name;
                const total=document.createElement("span");total.textContent="Partial total: "+Number(item.partial_total||0).toFixed(2)+" virupas";
                head.append(label,total);row.append(head);
                componentNames.forEach(([key,title],index)=>{
                    const value=Number(item.components[key]||0);if(!Number.isFinite(value))return;
                    const line=document.createElement("div");line.style.cssText="display:grid;grid-template-columns:minmax(120px,1fr) 3fr 54px;gap:8px;align-items:center;margin-top:7px;font-size:12px";
                    const caption=document.createElement("span");caption.textContent=title;
                    const track=document.createElement("div");track.style.cssText="height:10px;background:#e8eef5;border-radius:8px;overflow:hidden";
                    const bar=document.createElement("div");bar.style.cssText="height:100%;width:"+Math.max(0,Math.min(100,value/60*100))+"%;background:"+["#4778b8","#3e9b91","#b68a42","#8067ad"][index]+";border-radius:8px";
                    track.append(bar);const amount=document.createElement("strong");amount.textContent=value.toFixed(2);
                    line.append(caption,track,amount);row.append(line);
                });
                balaWrap.append(row);
            });
            panel.append(balaWrap);
            const balaNote=document.createElement("p");balaNote.className="km-method";
            balaNote.textContent="महत्वपूर्ण: यह पूर्ण शास्त्रीय षड्बल नहीं है। केवल Uchcha, geometric Dig, phase-estimate Paksha और Naisargika घटक दिखाए गए हैं; Sthana, पूर्ण Kala, Chesta और Drik Bala शामिल नहीं। Partial total को ग्रह की अंतिम शक्ति या भविष्यफल न मानें।";
            panel.append(balaNote);

            section("Bhava Bala Indicators · भाव विश्लेषण");
            const bhava=chart.bhava_bala_indicators_d1||{};
            const houses=Array.isArray(bhava.houses)?bhava.houses:[];
            const bhavaWrap=document.createElement("div");bhavaWrap.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:9px;margin:12px 0";
            houses.forEach(h=>{
                const card=document.createElement("div");card.style.cssText="border:1px solid #dbe4ef;border-radius:9px;padding:10px;background:#fbfdff";
                const title=document.createElement("strong");title.textContent="House "+h.house+" · "+(h.sign||"");
                const lord=document.createElement("div");lord.style.cssText="font-size:12px;color:#475569;margin-top:5px";lord.textContent="Lord: "+(h.lord||"—")+" · Partial indicator: "+Number(h.lord_partial_strength||0).toFixed(2);
                const sav=document.createElement("div");sav.style.cssText="font-size:12px;color:#475569;margin-top:4px";sav.textContent="SAV bindus: "+(h.sav_bindus??"—");
                const occupants=document.createElement("div");occupants.style.cssText="font-size:12px;color:#475569;margin-top:4px";occupants.textContent="Occupants: "+((h.occupants||[]).join(", ")||"None");
                const aspects=document.createElement("div");aspects.style.cssText="font-size:12px;color:#475569;margin-top:4px";aspects.textContent="Aspected by: "+((h.aspected_by||[]).join(", ")||"None");
                card.append(title,lord,sav,occupants,aspects);bhavaWrap.append(card);
            });
            panel.append(bhavaWrap);
            const bhavaNote=document.createElement("p");bhavaNote.className="km-method";
            bhavaNote.textContent=bhava.disclaimer||"भावेश संकेत, SAV bindus, स्थित ग्रह और दृष्टि अलग-अलग indicators हैं; इन्हें जोड़कर पूर्ण शास्त्रीय Bhava Bala नहीं बनाया गया है।";
            panel.append(bhavaNote);

            const note=document.createElement("p");note.className="km-method";
            note.textContent="Statistics are calculated from the displayed D1 planetary degrees. House percentages are observed chart occupancy (count ÷ planets analysed), not empirical life-outcome probabilities. Mean/median/mode are descriptive summaries, not strength scores.";
            panel.append(note);
            return panel;
        }


        function renderAstroScienceStudio(chart) {
            const panel=document.createElement("section");
            panel.style.cssText="margin:18px 0;padding:18px;border:1px solid #b8c8dc;border-radius:14px;background:linear-gradient(145deg,#f8fbff,#fff)";
            const heading=document.createElement("h3");heading.textContent="Astro + Science + Space Design Studio";
            const intro=document.createElement("p");intro.className="km-method";intro.textContent="एक ही जगह गणितीय tools, पारंपरिक reflection systems और creative image tools। Vastu/Feng Shui सुझाव सामान्य हैं; भवन-सुरक्षा या विशेषज्ञ वास्तु/डिजाइन सलाह का विकल्प नहीं।";
            panel.append(heading,intro);
            const section=(name)=>{const h=document.createElement("h4");h.className="km-subtitle";h.textContent=name;panel.append(h);};
            const field=(label,type,value)=>{const wrap=document.createElement("label");wrap.style.cssText="display:grid;gap:5px;min-width:130px;flex:1";wrap.textContent=label;const input=document.createElement("input");input.type=type;input.value=value;input.step="any";input.style.cssText="padding:9px;border:1px solid #cbd5e1;border-radius:8px;min-width:0";wrap.append(input);return {wrap,input};};
            const row=()=>{const el=document.createElement("div");el.style.cssText="display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin:8px 0";panel.append(el);return el;};
            const button=(label,fn)=>{const b=document.createElement("button");b.type="button";b.className="km-button";b.textContent=label;b.addEventListener("click",fn);return b;};
            const output=()=>{const p=document.createElement("p");p.className="km-method";p.setAttribute("aria-live","polite");panel.append(p);return p;};

            section("Live Kundli → Scientific Ephemeris Analysis");
            const science=chart.astrological_science_d1||{};
            const scienceIntro=output();
            scienceIntro.textContent="यह panel इसी जन्म-कुंडली के Swiss Ephemeris D1 ग्रह-स्थान, वास्तविक angular speed और geocentric distance से निकला है। AP/HP/GP केवल pattern diagnostics हैं; इन्हें ज्योतिषीय नियम या prediction नहीं माना गया है।";
            const motionTitle=document.createElement("h5");motionTitle.textContent="Planetary Motion · कोणीय वेग";panel.append(motionTitle);
            const motionTable=document.createElement("div");motionTable.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:7px";
            (science.planetary_motion||[]).forEach(item=>{const card=document.createElement("div");card.style.cssText="padding:9px;border:1px solid #dbe3ee;border-radius:8px;background:#fff";const strong=document.createElement("strong");strong.textContent=item.name;const small=document.createElement("p");small.className="km-method";small.textContent=Number(item.longitude).toFixed(3)+"° · "+Number(item.speed_deg_day).toFixed(5)+"°/day"+(item.retrograde?" · वक्री":"");card.append(strong,small);motionTable.append(card);});
            panel.append(motionTable);
            const svgNS="http://www.w3.org/2000/svg";
            const makeBarChart=(chartTitle,items,valueKey,signed=false)=>{
                const chartWrap=document.createElement("div");chartWrap.style.cssText="margin:10px 0;padding:10px;border:1px solid #dbe3ee;border-radius:10px;background:#fff;overflow-x:auto";
                const chartHeading=document.createElement("strong");chartHeading.textContent=chartTitle;chartWrap.append(chartHeading);
                const width=680,rowHeight=27,height=Math.max(64,items.length*rowHeight+28),svg=document.createElementNS(svgNS,"svg");
                svg.setAttribute("viewBox","0 0 "+width+" "+height);svg.setAttribute("role","img");svg.setAttribute("aria-label",chartTitle);svg.style.cssText="width:100%;min-width:320px;height:auto;display:block";
                const max=Math.max(0.000001,...items.map(item=>Math.abs(Number(item[valueKey])||0)));
                const zeroX=signed?390:180,scale=signed?190/max:460/max;
                const axis=document.createElementNS(svgNS,"line");axis.setAttribute("x1",zeroX);axis.setAttribute("x2",zeroX);axis.setAttribute("y1","4");axis.setAttribute("y2",String(height-8));axis.setAttribute("stroke","#64748b");axis.setAttribute("stroke-width","1");svg.append(axis);
                items.forEach((item,index)=>{
                    const y=12+index*rowHeight,label=document.createElementNS(svgNS,"text");label.setAttribute("x","4");label.setAttribute("y",String(y+12));label.setAttribute("font-size","11");label.textContent=String(item.name||item.lord);svg.append(label);
                    const value=Number(item[valueKey])||0,bar=document.createElementNS(svgNS,"rect"),barWidth=Math.max(1,Math.abs(value)*scale);
                    bar.setAttribute("x",String(signed&&value<0?zeroX-barWidth:zeroX));bar.setAttribute("y",String(y));bar.setAttribute("width",String(barWidth));bar.setAttribute("height","15");bar.setAttribute("rx","3");bar.setAttribute("fill",signed&&value<0?"#d97706":"#2563eb");svg.append(bar);
                    const text=document.createElementNS(svgNS,"text");text.setAttribute("x",String(signed&&value<0?zeroX-barWidth-5:zeroX+barWidth+5));text.setAttribute("y",String(y+12));text.setAttribute("font-size","10");text.setAttribute("text-anchor",signed&&value<0?"end":"start");text.textContent=value.toFixed(4);svg.append(text);
                });
                chartWrap.append(svg);panel.append(chartWrap);
            };
            makeBarChart("D1 Planetary Angular Velocity (°/day)",science.planetary_motion||[],"speed_deg_day",true);
            const progressionTitle=document.createElement("h5");progressionTitle.textContent="AP · HP · GP Pattern Analysis · ग्रहों के angular gaps";panel.append(progressionTitle);
            const gapProgression=science.angular_gap_progressions||{};
            const gapSummary=output();gapSummary.textContent="Sorted D1 longitudes के cyclic gaps: "+(gapProgression.terms||[]).map(value=>Number(value).toFixed(2)+"°").join(" · ")+" | AP difference spread: "+(gapProgression.ap?.spread??"N/A")+" | GP ratio spread: "+(gapProgression.gp?.spread??"N/A")+" | HP reciprocal-difference spread: "+(gapProgression.hp?.spread??"N/A");
            const dashaTitle=document.createElement("h5");dashaTitle.textContent="Vimshottari Mahadasha · AP/HP/GP Duration Pattern";panel.append(dashaTitle);
            const dashaProgression=science.vimshottari_duration_progressions||{};
            const dashaSummary=output();dashaSummary.textContent="Actual Mahadasha durations (years): "+(dashaProgression.terms||[]).join(" · ")+" | AP spread: "+(dashaProgression.ap?.spread??"N/A")+" | GP ratio spread: "+(dashaProgression.gp?.spread??"N/A")+" | HP reciprocal spread: "+(dashaProgression.hp?.spread??"N/A");
            const dashaRows=(chart.vimshottari_dasha?.mahadasha_periods||[]).map(period=>({name:period.lord,value:Number(period.duration_years)}));
            makeBarChart("Vimshottari Mahadasha Duration (years)",dashaRows,"value",false);
            const dashaCycleTitle=document.createElement("h5");dashaCycleTitle.textContent="Vimshottari 120-Year Cycle · Circular Loop";panel.append(dashaCycleTitle);
            const dashaCyclePeriods=chart.vimshottari_dasha?.mahadasha_periods||[];
            const dashaCycleTotal=dashaCyclePeriods.reduce((sum,period)=>sum+Math.max(0,Number(period.duration_years)||0),0);
            const dashaCycleColors=["#24518a","#4f79aa","#7398bf","#9bb5cf","#c49a62","#b77c58","#8c9ab0","#5f8f88","#9b86b6"];
            const dashaCycleCard=document.createElement("div");dashaCycleCard.className="km-cycle-card";
            const dashaCycleLayout=document.createElement("div");dashaCycleLayout.className="km-cycle-layout";
            const dashaCycleSvg=document.createElementNS(svgNS,"svg");dashaCycleSvg.setAttribute("viewBox","0 0 240 240");dashaCycleSvg.setAttribute("role","img");dashaCycleSvg.setAttribute("aria-label","Vimshottari Mahadasha duration cycle ring");dashaCycleSvg.classList.add("km-cycle-ring");
            const dashaCycleRadius=82,dashaCycleCircumference=2*Math.PI*dashaCycleRadius;
            const dashaCycleTrack=document.createElementNS(svgNS,"circle");dashaCycleTrack.setAttribute("cx","120");dashaCycleTrack.setAttribute("cy","120");dashaCycleTrack.setAttribute("r",String(dashaCycleRadius));dashaCycleTrack.setAttribute("fill","none");dashaCycleTrack.setAttribute("stroke","#e8eef6");dashaCycleTrack.setAttribute("stroke-width","24");dashaCycleSvg.append(dashaCycleTrack);
            let dashaCycleOffset=0;
            dashaCyclePeriods.forEach((period,index)=>{
                const years=Math.max(0,Number(period.duration_years)||0),fraction=dashaCycleTotal>0?years/dashaCycleTotal:0;
                const arc=document.createElementNS(svgNS,"circle");arc.setAttribute("cx","120");arc.setAttribute("cy","120");arc.setAttribute("r",String(dashaCycleRadius));arc.setAttribute("fill","none");arc.setAttribute("stroke",dashaCycleColors[index%dashaCycleColors.length]);arc.setAttribute("stroke-width","24");arc.setAttribute("stroke-dasharray",String(fraction*dashaCycleCircumference)+" "+String(dashaCycleCircumference));arc.setAttribute("stroke-dashoffset",String(-dashaCycleOffset));arc.setAttribute("transform","rotate(-90 120 120)");arc.setAttribute("stroke-linecap","butt");arc.setAttribute("aria-label",(period.lord||"—")+" "+years.toFixed(2)+" years");const arcTitle=document.createElementNS(svgNS,"title");arcTitle.textContent=(period.lord||"—")+" · "+years.toFixed(2)+" years";arc.append(arcTitle);dashaCycleSvg.append(arc);dashaCycleOffset+=fraction*dashaCycleCircumference;
            });
            const cycleCenter=document.createElementNS(svgNS,"text");cycleCenter.setAttribute("x","120");cycleCenter.setAttribute("y","114");cycleCenter.setAttribute("text-anchor","middle");cycleCenter.setAttribute("font-size","24");cycleCenter.setAttribute("font-weight","700");cycleCenter.setAttribute("fill","#183b67");cycleCenter.textContent=dashaCycleTotal.toFixed(0);dashaCycleSvg.append(cycleCenter);
            const cycleCenterLabel=document.createElementNS(svgNS,"text");cycleCenterLabel.setAttribute("x","120");cycleCenterLabel.setAttribute("y","134");cycleCenterLabel.setAttribute("text-anchor","middle");cycleCenterLabel.setAttribute("font-size","10");cycleCenterLabel.setAttribute("fill","#64748b");cycleCenterLabel.textContent="years · listed";dashaCycleSvg.append(cycleCenterLabel);
            const dashaCycleLegend=document.createElement("div");dashaCycleLegend.className="km-cycle-legend";
            dashaCyclePeriods.forEach((period,index)=>{
                const item=document.createElement("div");item.className="km-cycle-item";
                const dot=document.createElement("span");dot.className="km-cycle-dot";dot.style.background=dashaCycleColors[index%dashaCycleColors.length];
                const name=document.createElement("span");name.textContent=period.lord||"—";
                const years=document.createElement("strong");years.textContent=(Number(period.duration_years)||0).toFixed(1)+"y";
                item.append(dot,name,years);dashaCycleLegend.append(item);
            });
            dashaCycleLayout.append(dashaCycleSvg,dashaCycleLegend);dashaCycleCard.append(dashaCycleLayout);
            const dashaCycleNote=document.createElement("p");dashaCycleNote.className="km-cycle-note";dashaCycleNote.textContent="यह circular loop chart में उपलब्ध Mahadasha durations को अनुपात में दिखाता है। कुल "+dashaCycleTotal.toFixed(2)+" वर्ष उपलब्ध अवधि का योग है; पूर्ण Vimshottari cycle के लिए सामान्य मान 120 वर्ष है। यह चक्र केवल कालक्रम का visualization है, शुभ-अशुभ या घटना की संभावना नहीं।";
            dashaCycleCard.append(dashaCycleNote);panel.append(dashaCycleCard);
            const gravityTitle=document.createElement("h5");gravityTitle.textContent="Newtonian Gravitation · वास्तविक ephemeris distance";panel.append(gravityTitle);
            const gravityTable=document.createElement("div");gravityTable.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:7px";
            (science.newtonian_gravity?.earth_body_interactions||[]).forEach(item=>{const card=document.createElement("div");card.style.cssText="padding:10px;border:1px solid #dbe3ee;border-radius:8px;background:#fff";const strong=document.createElement("strong");strong.textContent=item.body;const small=document.createElement("p");small.className="km-method";small.textContent="Distance "+item.distance_au+" AU · g = "+Number(item.acceleration_at_earth_m_s2).toExponential(3)+" m/s² · F(Earth–body) = "+Number(item.earth_body_force_newton).toExponential(3)+" N";card.append(strong,small);gravityTable.append(card);});
            panel.append(gravityTable);
            const laws=science.laws_mapping||{};
            const lawNote=output();lawNote.textContent="Newton I: "+(laws.first_law||"—")+" Newton II: "+(laws.second_law||"—")+" Newton III: "+(laws.third_law||"—");
            const scienceScope=output();scienceScope.textContent=science.newtonian_gravity?.note||science.scope_note||"ग्रह-नोड राहु/केतु गणितीय बिंदु हैं, भौतिक पिंड नहीं। Newtonian values ज्योतिषीय प्रभाव का प्रमाण नहीं हैं।";

            section("Trigonometry · Logarithm · Logistic — Live Kundli Metrics");
            const trigNote=output();trigNote.textContent="ये transformations इसी D1 chart के वास्तविक planetary longitudes, angular separations, angular speeds और calculated gravitational force पर लागू हैं। Logistic index केवल normalized mathematical scale है—यह probability या फलादेश नहीं।";
            const trigRows=science.trigonometric_projection||[];
            const trigGrid=document.createElement("div");trigGrid.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:7px";
            trigRows.forEach(item=>{const card=document.createElement("div");card.style.cssText="padding:9px;border:1px solid #dbe3ee;border-radius:8px;background:#fff";const name=document.createElement("strong");name.textContent=item.name;const values=document.createElement("p");values.className="km-method";values.textContent="cos λ = "+item.cos_longitude+" · sin λ = "+item.sin_longitude;card.append(name,values);trigGrid.append(card);});
            panel.append(trigGrid);
            const separationTitle=document.createElement("h5");separationTitle.textContent="Trigonometric Angular Separation · निकटतम 12 ग्रह-युग्म";panel.append(separationTitle);
            const separationGrid=document.createElement("div");separationGrid.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:7px";
            (science.angular_separations||[]).slice().sort((x,y)=>x.separation_deg-y.separation_deg).slice(0,12).forEach(item=>{const card=document.createElement("div");card.style.cssText="padding:8px;border:1px solid #dbe3ee;border-radius:8px;background:#fff";card.textContent=item.first+" – "+item.second+": "+Number(item.separation_deg).toFixed(3)+"°";separationGrid.append(card);});
            panel.append(separationGrid);
            const matrixTitle=document.createElement("h5");matrixTitle.textContent="Planetary Angular Separation Matrix · कोणीय दूरी मैट्रिक्स";panel.append(matrixTitle);
            const matrixNote=output();matrixNote.textContent="हर cell में दो ग्रहों के बीच shortest geocentric ecliptic longitude separation (0°–180°) है। यह trigonometric geometry है, Parashari drishti या फलादेश नहीं।";
            const names=(science.planetary_motion||[]).map(item=>item.name);
            const pairMap=new Map((science.angular_separations||[]).map(item=>[item.first+"|"+item.second,Number(item.separation_deg)]));
            const matrixTable=document.createElement("div");matrixTable.style.cssText="overflow-x:auto;margin:8px 0";
            const table=document.createElement("table");table.style.cssText="border-collapse:collapse;min-width:650px;width:100%;font-size:11px";
            const header=document.createElement("tr");const corner=document.createElement("th");corner.textContent="Graha";header.append(corner);
            names.forEach(name=>{const th=document.createElement("th");th.textContent=name;th.style.cssText="padding:6px;border:1px solid #dbe3ee";header.append(th);});table.append(header);
            names.forEach(first=>{const tr=document.createElement("tr"),th=document.createElement("th");th.textContent=first;th.style.cssText="padding:6px;border:1px solid #dbe3ee;text-align:left";tr.append(th);
                names.forEach(second=>{const td=document.createElement("td");td.style.cssText="padding:6px;text-align:center;border:1px solid #dbe3ee;font-variant-numeric:tabular-nums";
                    if(first===second){td.textContent="—";td.style.background="#e2e8f0";}
                    else {const key1=first+"|"+second,key2=second+"|"+first,value=pairMap.has(key1)?pairMap.get(key1):pairMap.get(key2);td.textContent=Number(value).toFixed(1)+"°";const intensity=Math.max(0,Math.min(1,Number(value)/180));td.style.background="hsl(210 70% "+(96-intensity*28)+"%)";td.title=first+" – "+second+": "+value+" degrees";}
                    tr.append(td);
                });table.append(tr);
            });
            matrixTable.append(table);panel.append(matrixTable);
            const logisticTitle=document.createElement("h5");logisticTitle.textContent="Logistic Transform · Planetary Motion Index";panel.append(logisticTitle);
            const logisticGrid=document.createElement("div");logisticGrid.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:7px";
            (science.planetary_motion||[]).forEach(item=>{const wrap=document.createElement("div");wrap.style.cssText="padding:8px;border:1px solid #dbe3ee;border-radius:8px;background:#fff";const label=document.createElement("strong");label.textContent=item.name+" · "+item.logistic_speed_index;const track=document.createElement("div");track.style.cssText="height:8px;border-radius:8px;background:#e2e8f0;overflow:hidden;margin-top:6px";const fill=document.createElement("div");fill.style.cssText="height:100%;width:"+Math.max(0,Math.min(1,Number(item.logistic_speed_index)))*100+"%;background:#2563eb";track.append(fill);wrap.append(label,track);logisticGrid.append(wrap);});
            panel.append(logisticGrid);
            const logTitle=document.createElement("h5");logTitle.textContent="Logarithmic Scale · Gravitational Force (log₁₀ N)";panel.append(logTitle);
            const logGrid=document.createElement("div");logGrid.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:7px";
            (science.newtonian_gravity?.earth_body_interactions||[]).forEach(item=>{const card=document.createElement("div");card.style.cssText="padding:8px;border:1px solid #dbe3ee;border-radius:8px;background:#fff";card.textContent=item.body+": log₁₀(F/N) = "+Number(item.log10_force_newton).toFixed(3);logGrid.append(card);});
            panel.append(logGrid);

            section("Tarot · Daily Reflection Card");
            const tarotCards=[
                ["The Fool","नई शुरुआत, जिज्ञासा और सोच-समझकर जोखिम।"],["The Magician","कौशल, संसाधन और इरादे को काम में बदलें।"],["The High Priestess","धैर्य रखें; जानकारी और intuition दोनों पर विचार करें।"],["The Empress","देखभाल, विकास और रचनात्मकता को जगह दें।"],["The Emperor","सीमाएँ, योजना और जिम्मेदारी स्पष्ट करें।"],["The Hierophant","परंपरा, सीख और विश्वसनीय मार्गदर्शन पर विचार करें।"],["The Lovers","मूल्यों के अनुरूप चुनाव और ईमानदार संवाद।"],["The Chariot","अनुशासन के साथ दिशा बनाए रखें।"],["Strength","धैर्य और कोमल दृढ़ता अपनाएँ।"],["The Hermit","थोड़ा विराम लेकर आत्मचिंतन करें।"],["Wheel of Fortune","परिवर्तनशील परिस्थितियों के लिए लचीले रहें।"],["Justice","तथ्यों, निष्पक्षता और परिणामों को तौलें।"],["The Hanged Man","दृष्टिकोण बदलकर देखें; जल्दबाजी न करें।"],["Death","किसी पुराने चरण को छोड़कर बदलाव स्वीकारें।"],["Temperance","संतुलन, संयम और क्रमिक सुधार।"],["The Devil","ऐसी आदत पहचानें जो आपकी स्वतंत्रता सीमित करती है।"],["The Tower","कमजोर आधार की समीक्षा और सुरक्षित पुनर्निर्माण।"],["The Star","आशा के साथ छोटे व्यावहारिक कदम।"],["The Moon","अस्पष्टता में अनुमान को तथ्य न मानें।"],["The Sun","स्पष्टता, ऊर्जा और उपलब्धियों को साझा करें।"],["Judgement","सीखों की समीक्षा कर नया निर्णय लें।"],["The World","समापन, एकीकरण और अगले लक्ष्य की तैयारी।"]
            ];
            const tarotRow=row(), tarotResult=output();
            tarotRow.append(button("Draw 1 Card",()=>{const card=tarotCards[Math.floor(Math.random()*tarotCards.length)];tarotResult.textContent=card[0]+" — "+card[1]+" यह आत्मचिंतन का संकेत है, भविष्य की गारंटी नहीं।";}));
            const spreadResult=output();
            tarotRow.append(button("Past · Present · Future",()=>{
                const deck=tarotCards.slice();
                for(let i=deck.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[deck[i],deck[j]]=[deck[j],deck[i]];}
                const positions=["Past · अतीत","Present · वर्तमान","Future · आगे की दिशा"];
                spreadResult.replaceChildren();
                positions.forEach((position,index)=>{
                    const card=deck[index],item=document.createElement("div");
                    item.style.cssText="padding:12px;margin:8px 0;border:1px solid #cbd5e1;border-radius:10px;background:#fff";
                    const title=document.createElement("strong");title.textContent=position+" — "+card[0];
                    const meaning=document.createElement("p");meaning.className="km-method";meaning.textContent=card[1];
                    item.append(title,meaning);spreadResult.append(item);
                });
                const note=document.createElement("p");note.className="km-method";note.textContent="तीनों कार्ड अलग-अलग चुने गए हैं। यह प्रतीकात्मक आत्मचिंतन है, निश्चित भविष्यवाणी नहीं।";spreadResult.append(note);
            }));

            section("Horoscope · Birth-chart Reflection");
            const birthResult=output();
            const moonSign=(chart.planets&&chart.planets.Moon&&chart.planets.Moon.sign)||"उपलब्ध नहीं";
            const maha=(chart.dasha&&chart.dasha.active_mahadasha)||chart.active_mahadasha||"दशा डेटा उपलब्ध नहीं";
            const antar=(chart.dasha&&chart.dasha.active_antardasha)||chart.active_antardasha||"उपलब्ध नहीं";
            birthResult.textContent="लग्न: "+(chart.ascendant&&chart.ascendant.sign||"—")+" · चंद्र राशि: "+moonSign+" · सक्रिय महादशा: "+maha+" · अंतरदशा: "+antar+". यह chart-based पारंपरिक reflection है; महत्वपूर्ण निर्णय केवल इससे न लें।";
            const snapshot=document.createElement("div");
            snapshot.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px;margin:10px 0";
            ["Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn","Rahu","Ketu"].forEach(name=>{
                const position=chart.planets&&chart.planets[name];if(!position)return;
                const tile=document.createElement("div");tile.style.cssText="padding:9px;border:1px solid #dbe3ee;border-radius:9px;background:#fff";
                const title=document.createElement("strong");title.textContent=name;
                const detail=document.createElement("div");detail.className="km-method";
                detail.textContent=(position.sign||"Sign —")+" · House "+(position.house||"—")+(position.retrograde?" · Retrograde":"");
                tile.append(title,detail);snapshot.append(tile);
            });
            if(snapshot.childElementCount){const snapshotTitle=document.createElement("strong");snapshotTitle.textContent="Planetary placement snapshot · ग्रह स्थिति";birthResult.append(snapshotTitle,snapshot);}
            const aspectData=chart.graha_aspects_d1||{};
            const aspectEntries=Object.entries(aspectData).filter(([name,items])=>Array.isArray(items)&&items.length);
            if(aspectEntries.length){
                const aspectTitle=document.createElement("strong");aspectTitle.textContent="Graha Drishti Matrix · ग्रह दृष्टि";
                const aspectTable=document.createElement("table");
                aspectTable.style.cssText="width:100%;border-collapse:collapse;margin:8px 0;background:#fff";
                const header=document.createElement("tr");
                ["Graha","Aspect count","Target house","Occupied by"].forEach(label=>{
                    const th=document.createElement("th");th.textContent=label;th.style.cssText="padding:8px;border:1px solid #dbe3ee;text-align:left";header.append(th);
                });
                aspectTable.append(header);
                aspectEntries.forEach(([name,items])=>items.forEach(item=>{
                    const tr=document.createElement("tr");
                    [name,String(item.count_from_planet||"—"),String(item.target_house||"—"),(item.occupied_by||[]).join(", ")||"—"].forEach(value=>{
                        const td=document.createElement("td");td.textContent=value;td.style.cssText="padding:8px;border:1px solid #dbe3ee";tr.append(td);
                    });
                    aspectTable.append(tr);
                }));
                const aspectNote=document.createElement("p");aspectNote.className="km-method";aspectNote.textContent="पराशरी ग्रह-दृष्टि: सात पारंपरिक ग्रहों की दृष्टि-गणना; यह whole-sign house आधारित पारंपरिक ज्योतिषीय तालिका है, निश्चित फलादेश नहीं।";
                birthResult.append(aspectTitle,aspectTable,aspectNote);
            }
            const interpretation=document.createElement("p");interpretation.className="km-method";
            interpretation.textContent="यहाँ ग्रहों की राशि, भाव और retrograde स्थिति दिखाई गई है। इसे पारंपरिक ज्योतिषीय संदर्भ समझें—यह वैज्ञानिक रूप से प्रमाणित भविष्यवाणी या निश्चित परिणाम नहीं है।";
            birthResult.append(interpretation);
            const signRow=row(), zodiac=document.createElement("select");
            zodiac.style.cssText="padding:9px;border:1px solid #cbd5e1;border-radius:8px;flex:1;min-width:160px";
            ["aries","taurus","gemini","cancer","leo","virgo","libra","scorpio","sagittarius","capricorn","aquarius","pisces"].forEach(sign=>{const o=document.createElement("option");o.value=sign;o.textContent=sign[0].toUpperCase()+sign.slice(1);zodiac.append(o);});
            const daily=output();signRow.append(zodiac,button("Get Daily Horoscope",async()=>{daily.textContent="Loading…";try{const response=await fetch("/horoscope?sign="+encodeURIComponent(zodiac.value));const data=await response.json();if(!response.ok)throw new Error(data.error||"Horoscope unavailable");daily.textContent=data.horoscope+" · सामान्य sun-sign reading; व्यक्तिगत जन्म-कुंडली prediction नहीं।";}catch(e){daily.textContent=e.message||"Horoscope unavailable";}}));

            section("Kundalini Chakra · Alignment · Panchamahabhuta");
            const chakraIntro=output();
            chakraIntro.textContent="सात चक्रों का पारंपरिक आत्मचिंतन मानचित्र। पहले पाँच चक्र पंचमहाभूत से जोड़े जाते हैं; आज्ञा और सहस्रार को सूक्ष्म/चेतना-आधारित अवधारणाएँ माना जाता है। यह चिकित्सा-जाँच या ऊर्जा-मापन नहीं है।";
            const chakraData=[
                ["मूलाधार · Muladhara","पृथ्वी · Earth","स्थिरता, सुरक्षा, grounding","गेरुआ / लाल"],
                ["स्वाधिष्ठान · Svadhisthana","जल · Water","भावनाएँ, अनुकूलन, सृजनशीलता","नारंगी"],
                ["मणिपूर · Manipura","अग्नि · Fire","संकल्प, आत्मविश्वास, परिवर्तन","पीला"],
                ["अनाहत · Anahata","वायु · Air","करुणा, संबंध, संतुलन","हरा"],
                ["विशुद्ध · Vishuddha","आकाश · Ether","अभिव्यक्ति, सत्य, संवाद","नीला"],
                ["आज्ञा · Ajna","मन / प्रकाश · Mind","अवलोकन, विवेक, अंतर्दृष्टि","नील / इंडिगो"],
                ["सहस्रार · Sahasrara","चेतना · Consciousness","अर्थ, एकत्व, आध्यात्मिक चिंतन","बैंगनी / श्वेत"]
            ];
            const chakraGrid=document.createElement("div");
            chakraGrid.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;margin:10px 0";
            chakraData.forEach((item,index)=>{
                const card=document.createElement("article");
                card.style.cssText="padding:11px;border:1px solid #dbe3ee;border-radius:10px;background:#fff";
                const title=document.createElement("strong");title.textContent=(index+1)+". "+item[0];
                const element=document.createElement("p");element.className="km-method";element.textContent="तत्त्व: "+item[1];
                const focus=document.createElement("p");focus.className="km-method";focus.textContent="आत्मचिंतन: "+item[2];
                const tone=document.createElement("small");tone.textContent="परंपरागत रंग: "+item[3];
                card.append(title,element,focus,tone);chakraGrid.append(card);
            });
            panel.append(chakraGrid);
            const tattvaTitle=document.createElement("h5");tattvaTitle.textContent="D1 Rashi Tattva Profile · कुंडली के राशि-तत्त्व";panel.append(tattvaTitle);
            const tattvaNote=output();
            const tattvaNames=["अग्नि · Fire","पृथ्वी · Earth","वायु · Air","जल · Water"];
            const tattvaCounts=[0,0,0,0];
            Object.values(chart.planets||{}).forEach(planet=>{
                const index=Number(planet.sign_index);
                if(Number.isInteger(index)&&index>=0&&index<12)tattvaCounts[index%4]+=1;
            });
            const tattvaTotal=tattvaCounts.reduce((sum,value)=>sum+value,0);
            tattvaNote.textContent=tattvaTotal
                ? tattvaNames.map((name,index)=>name+": "+tattvaCounts[index]+" ग्रह ("+(100*tattvaCounts[index]/tattvaTotal).toFixed(1)+"%)").join(" · ")+"। यह केवल D1 में ग्रहों की राशि-तत्त्व गिनती है; चक्र-संतुलन या व्यक्तित्व का वैज्ञानिक माप नहीं।"
                : "इस chart में राशि-तत्त्व की गणना के लिए sign_index उपलब्ध नहीं है।";
            const chakraMapTitle=document.createElement("h5");chakraMapTitle.textContent="Chakra-wise Comparative Kundli · D1 / D9 / D7 / D10";panel.append(chakraMapTitle);
            const chakraMapNote=output();
            chakraMapNote.textContent="एक ही प्रतीकात्मक ग्रह-समूह को चार divisional charts में साथ देखें। D1 आधार-कुंडली, D9 नवांश, D7 सप्तांश और D10 दशांश है। ग्रह-संबंध चिंतन के लिए हैं; यह शास्त्रीय रूप से प्रमाणित chakra mapping, ऊर्जा-मापन या स्वास्थ्य-निदान नहीं।";
            const chakraGrahaMap=[
                ["मूलाधार · Muladhara",["Saturn","Mars"],"स्थिरता, अनुशासन, साहस"],
                ["स्वाधिष्ठान · Svadhisthana",["Moon","Venus"],"भावना, अनुकूलन, सृजन"],
                ["मणिपूर · Manipura",["Sun","Mars"],"संकल्प, ऊर्जा, पहल"],
                ["अनाहत · Anahata",["Venus","Jupiter"],"करुणा, संबंध, उदारता"],
                ["विशुद्ध · Vishuddha",["Mercury"],"वाणी, सीखना, संवाद"],
                ["आज्ञा · Ajna",["Jupiter","Moon"],"विवेक, मनन, अंतर्दृष्टि"],
                ["सहस्रार · Sahasrara",["Jupiter","Ketu"],"अर्थ, वैराग्य, आध्यात्मिक चिंतन"]
            ];
            const comparisonCharts=[
                ["D1 · Rashi",chart],
                ["D9 · Navamsha",chart.navamsha_d9],
                ["D7 · Saptamsha",chart.saptamsha_d7],
                ["D10 · Dashamsha",chart.dashamsha_d10]
            ];
            const chakraMapWrap=document.createElement("div");
            chakraMapWrap.style.cssText="overflow-x:auto;margin:8px 0;border:1px solid #dbe3ee;border-radius:10px;background:#fff";
            const chakraMapTable=document.createElement("table");
            chakraMapTable.style.cssText="width:100%;min-width:850px;border-collapse:collapse;font-size:12px";
            const chakraMapHead=document.createElement("tr");
            ["चक्र","प्रतीकात्मक ग्रह",...comparisonCharts.map(([label])=>label),"चिंतन-विषय"].forEach(label=>{const th=document.createElement("th");th.textContent=label;th.style.cssText="padding:8px;border:1px solid #dbe3ee;text-align:left;background:#f1f5f9";chakraMapHead.append(th);});
            chakraMapTable.append(chakraMapHead);
            const placementText=(division,grahas)=>{
                if(!division||!division.planets)return "Chart उपलब्ध नहीं";
                return grahas.map(name=>{
                    const p=division.planets[name];
                    if(!p)return name+": —";
                    const sign=p.sign||"राशि अज्ञात";
                    const house=p.house!==undefined&&p.house!==null?"भाव "+p.house:"भाव —";
                    return name+": "+sign+" · "+house;
                }).join("; ");
            };
            chakraGrahaMap.forEach(([chakra,grahas,theme])=>{
                const tr=document.createElement("tr");
                [chakra,grahas.join(" / "),...comparisonCharts.map(([,division])=>placementText(division,grahas)),theme].forEach(value=>{
                    const td=document.createElement("td");td.textContent=value;td.style.cssText="padding:8px;border:1px solid #dbe3ee;vertical-align:top;line-height:1.5";tr.append(td);
                });
                chakraMapTable.append(tr);
            });
            chakraMapWrap.append(chakraMapTable);panel.append(chakraMapWrap);
            const chakraCompareCaution=output();
            chakraCompareCaution.textContent="तुलना-पद्धति: प्रत्येक chart में केवल संबंधित ग्रहों की राशि और whole-sign भाव दिखाए गए हैं; कोई score, ranking या chakra-balance निष्कर्ष नहीं निकाला गया। D7/D10 की व्याख्या उनके पारंपरिक जीवन-क्षेत्रों के संदर्भ में करें और जन्म-समय की शुद्धता का ध्यान रखें।";
            const nakshatraTitle=document.createElement("h5");nakshatraTitle.textContent="Chakra–Graha–Nakshatra–Pada Correlation Matrix · D1";panel.append(nakshatraTitle);
            const nakshatraNote=output();
            nakshatraNote.textContent="प्रत्येक चक्र के लिए पहले से परिभाषित प्रतीकात्मक ग्रह-समूह के वास्तविक D1 नक्षत्र, पाद, नक्षत्र-स्वामी और भाव दिखते हैं। पाद 1–4 नक्षत्र के भीतर चंद्र-देशांतर की स्थिति है; इसे चक्र-ऊर्जा, स्वास्थ्य या भविष्यफल का स्कोर न मानें।";
            const nakshatraWrap=document.createElement("div");
            nakshatraWrap.style.cssText="overflow-x:auto;margin:8px 0;border:1px solid #dbe3ee;border-radius:10px;background:#fff";
            const nakshatraTable=document.createElement("table");
            nakshatraTable.style.cssText="width:100%;min-width:760px;border-collapse:collapse;font-size:12px";
            const nakshatraHead=document.createElement("tr");
            ["चक्र","ग्रह","D1 राशि","नक्षत्र","पाद","नक्षत्र स्वामी","भाव"].forEach(label=>{const th=document.createElement("th");th.textContent=label;th.style.cssText="position:sticky;top:0;padding:8px;border:1px solid #dbe3ee;text-align:left;background:#f1f5f9";nakshatraHead.append(th);});
            nakshatraTable.append(nakshatraHead);
            let nakshatraRows=0;
            chakraGrahaMap.forEach(([chakra,grahas])=>{
                grahas.forEach(name=>{
                    const p=(chart.planets||{})[name]||{};
                    const nak=p.nakshatra||{};
                    const values=[chakra,name,p.sign||"—",nak.name||"—",nak.pada!==undefined?"Pada "+nak.pada:"—",nak.lord||"—",p.house!==undefined&&p.house!==null?String(p.house):"—"];
                    const tr=document.createElement("tr");
                    values.forEach(value=>{const td=document.createElement("td");td.textContent=String(value);td.style.cssText="padding:8px;border:1px solid #dbe3ee;vertical-align:top";tr.append(td);});
                    nakshatraTable.append(tr);nakshatraRows+=1;
                });
            });
            nakshatraWrap.append(nakshatraTable);panel.append(nakshatraWrap);
            const nakshatraCaution=output();
            nakshatraCaution.textContent="गणना स्रोत: D1 ग्रहों का sidereal longitude → 27 समान नक्षत्र (प्रत्येक 13°20′) → 4 पाद (प्रत्येक 3°20′)। ग्रह-समूहों का chakra से संबंध एक वैकल्पिक चिंतन-फ्रेम है, सार्वभौमिक शास्त्रीय मानक या वैज्ञानिक रूप से सत्यापित संबंध नहीं। अनुपलब्ध ग्रह-डेटा को — दिखाया जाता है।";
            const chakraDashaTitle=document.createElement("h5");chakraDashaTitle.textContent="Chakra–Graha–Nakshatra–Pada × Vimshottari Dasha Timeline";panel.append(chakraDashaTitle);
            const chakraDashaNote=output();
            chakraDashaNote.textContent="जन्म-कुंडली के वास्तविक Vimshottari Mahadasha और Antardasha dates को ऊपर की प्रतीकात्मक chakra–graha सूची से जोड़ा गया है। किसी ग्रह का चक्र-समूह में होना केवल cross-reference है; इससे शुभ-अशुभ, सक्रिय चक्र या घटना की भविष्यवाणी नहीं निकलती।";
            const chakraByDashaLord={};
            chakraGrahaMap.forEach(([chakra,grahas])=>grahas.forEach(name=>{
                if(!chakraByDashaLord[name])chakraByDashaLord[name]=[];
                chakraByDashaLord[name].push(chakra.split(" · ")[0]);
            }));
            const dashaPeriods=chart.vimshottari_dasha?.mahadasha_periods||[];
            const dashaWrap=document.createElement("div");
            dashaWrap.style.cssText="overflow-x:auto;margin:8px 0;border:1px solid #dbe3ee;border-radius:10px;background:#fff";
            const dashaTable=document.createElement("table");
            dashaTable.style.cssText="width:100%;min-width:780px;border-collapse:collapse;font-size:12px";
            const dashaHead=document.createElement("tr");
            ["Mahadasha","अवधि","Antardasha · अनुपातिक timeline","प्रतीकात्मक chakra समूह"].forEach(label=>{const th=document.createElement("th");th.textContent=label;th.style.cssText="padding:8px;border:1px solid #dbe3ee;text-align:left;background:#f1f5f9";dashaHead.append(th);});
            dashaTable.append(dashaHead);
            const nowForDasha=Date.now();
            const dashaDateLabel=value=>{if(!value)return "—";const date=new Date(value);return Number.isNaN(date.getTime())?"—":date.toLocaleDateString("en-IN",{day:"2-digit",month:"short",year:"numeric"});};
            dashaPeriods.forEach(period=>{
                const antar=Array.isArray(period.antardasha_periods)?period.antardasha_periods:[];
                const row=document.createElement("tr");
                const mahaCell=document.createElement("td");mahaCell.textContent=period.lord||"—";mahaCell.style.cssText="padding:8px;border:1px solid #dbe3ee;font-weight:700;vertical-align:top";
                const dateCell=document.createElement("td");dateCell.textContent=dashaDateLabel(period.start_date)+" – "+dashaDateLabel(period.end_date);dateCell.style.cssText="padding:8px;border:1px solid #dbe3ee;vertical-align:top";
                const timelineCell=document.createElement("td");timelineCell.style.cssText="padding:8px;border:1px solid #dbe3ee;vertical-align:top;min-width:280px";
                const bar=document.createElement("div");bar.style.cssText="display:flex;min-height:25px;border-radius:6px;overflow:hidden;background:#e2e8f0";
                antar.forEach(sub=>{
                    const duration=Math.max(0,Number(sub.duration_years)||0);
                    const segment=document.createElement("div");
                    segment.style.cssText="flex:"+duration+" 1 0;min-width:3px;background:"+(sub.lord===period.lord?"#c7d2fe":"#dbeafe")+";border-right:1px solid #fff;display:grid;place-items:center;font-size:10px;color:#1e3a8a;overflow:hidden";
                    segment.textContent=duration>=0.45?(sub.lord||""):"";
                    segment.title=(sub.lord||"—")+" · "+dashaDateLabel(sub.start_date)+" – "+dashaDateLabel(sub.end_date);
                    const start=sub.start_date?Date.parse(sub.start_date):NaN,end=sub.end_date?Date.parse(sub.end_date):NaN;
                    if(Number.isFinite(start)&&Number.isFinite(end)&&nowForDasha>=start&&nowForDasha<end){segment.style.outline="2px solid #1d4ed8";segment.style.outlineOffset="-2px";}
                    bar.append(segment);
                });
                timelineCell.append(bar);
                const labels=document.createElement("small");labels.textContent=antar.map(sub=>sub.lord||"—").join(" → ")||"Antardasha data unavailable";labels.style.cssText="display:block;margin-top:5px;line-height:1.5;color:#475569";timelineCell.append(labels);
                const chakraCell=document.createElement("td");chakraCell.style.cssText="padding:8px;border:1px solid #dbe3ee;vertical-align:top;line-height:1.6";
                chakraCell.textContent=[period.lord,...antar.map(sub=>sub.lord)].map(lord=>lord+": "+((chakraByDashaLord[lord]||[]).join(", ")||"कोई mapped समूह नहीं")).join(" | ");
                row.append(mahaCell,dateCell,timelineCell,chakraCell);dashaTable.append(row);
            });
            dashaWrap.append(dashaTable);panel.append(dashaWrap);
            const dashaCorrelationCaution=output();
            dashaCorrelationCaution.textContent="Timeline में segment की चौड़ाई Antardasha duration_years के अनुपात में है। गहरे outline वाला segment केवल वर्तमान तारीख के भीतर आने वाली अवधि को चिह्नित करता है। यह पारंपरिक दशा-गणना का calendar view है; chakra mapping प्रतीकात्मक है और परिणाम/स्वास्थ्य/व्यक्तित्व की वैज्ञानिक भविष्यवाणी नहीं करती।";
            const heatmapTitle=document.createElement("h5");heatmapTitle.textContent="Interactive Dasha–Nakshatra–Graha Heatmap";panel.append(heatmapTitle);
            const heatmapIntro=output();
            heatmapIntro.textContent="Rows = सात प्रतीकात्मक chakra-graha groups; columns = नौ Vimshottari lords। प्रत्येक cell बताता है कि उस Dasha lord का ग्रह उस chakra group में शामिल है या नहीं। Cell चुनने पर D1 राशि, नक्षत्र, पाद, नक्षत्र-स्वामी और Mahadasha अवधि दिखेगी। यह केवल mapping lookup है, प्रभाव/शुभता/संतुलन का माप नहीं।";
            const dashaGrahas=["Ketu","Venus","Sun","Moon","Mars","Rahu","Jupiter","Saturn","Mercury"];
            const heatmapWrap=document.createElement("div");
            heatmapWrap.style.cssText="overflow-x:auto;margin:8px 0;border:1px solid #dbe3ee;border-radius:10px;background:#fff";
            const heatmapTable=document.createElement("table");
            heatmapTable.style.cssText="width:100%;min-width:740px;border-collapse:collapse;font-size:12px";
            const heatmapHead=document.createElement("tr");
            ["Chakra group",...dashaGrahas].forEach(label=>{const th=document.createElement("th");th.textContent=label;th.style.cssText="padding:8px;border:1px solid #dbe3ee;background:#f1f5f9;text-align:center";heatmapHead.append(th);});
            heatmapTable.append(heatmapHead);
            const heatmapDetail=output();
            heatmapDetail.textContent="ऊपर किसी cell को चुनें—उस ग्रह का D1 नक्षत्र-पाद और दशा-संदर्भ यहाँ दिखेगा।";
            let heatmapMapped=0,heatmapPossible=chakraGrahaMap.length*dashaGrahas.length,heatmapSelected=null;
            const heatmapButtons=[];
            chakraGrahaMap.forEach(([chakra,grahas])=>{
                const tr=document.createElement("tr");
                const label=document.createElement("th");label.textContent=chakra;label.style.cssText="padding:8px;border:1px solid #dbe3ee;text-align:left;background:#f8fafc";tr.append(label);
                dashaGrahas.forEach(lord=>{
                    const td=document.createElement("td");td.style.cssText="padding:4px;border:1px solid #dbe3ee;text-align:center";
                    const mapped=grahas.includes(lord);
                    if(mapped)heatmapMapped+=1;
                    const cell=document.createElement("button");cell.type="button";cell.textContent=mapped?"●":"—";
                    cell.setAttribute("aria-label",chakra+" × "+lord+(mapped?" mapped":" not mapped"));
                    cell.title=mapped?chakra+" × "+lord+" · symbolic mapping":"इस framework में mapping assign नहीं है";
                    cell.style.cssText="width:34px;height:30px;border:1px solid "+(mapped?"#93c5fd":"#e2e8f0")+";border-radius:6px;background:"+(mapped?"#dbeafe":"#f8fafc")+";color:"+(mapped?"#1d4ed8":"#94a3b8")+";font-weight:700;cursor:pointer";
                    cell.addEventListener("click",()=>{
                        heatmapSelected={chakra,lord};
                        heatmapButtons.forEach(entry=>{entry.button.style.outline=entry.chakra===chakra&&entry.lord===lord?"2px solid #1d4ed8":"none";});
                        const planet=(chart.planets||{})[lord]||{};
                        const nak=planet.nakshatra||{};
                        const periodsForLord=dashaPeriods.filter(period=>period.lord===lord);
                        const duration=periodsForLord.reduce((sum,period)=>sum+(Number(period.duration_years)||0),0);
                        const antarHits=dashaPeriods.flatMap(period=>(period.antardasha_periods||[]).filter(sub=>sub.lord===lord));
                        const antarYears=antarHits.reduce((sum,sub)=>sum+(Number(sub.duration_years)||0),0);
                        heatmapDetail.textContent=chakra+" × "+lord+" · "+(mapped?"इस symbolic framework में mapped":"इस framework में mapping assigned नहीं")+
                            " | D1: "+(planet.sign||"राशि —")+
                            " | Nakshatra: "+(nak.name||"—")+
                            " | Pada: "+(nak.pada??"—")+
                            " | Nakshatra lord: "+(nak.lord||"—")+
                            " | Mahadasha total in listed cycles: "+duration.toFixed(2)+" years"+
                            " | Antardasha total in listed cycles: "+antarYears.toFixed(2)+" years"+
                            " | Mahadasha periods found: "+periodsForLord.length;
                    });
                    heatmapButtons.push({chakra,lord,button:cell});td.append(cell);tr.append(td);
                });
                heatmapTable.append(tr);
            });
            heatmapWrap.append(heatmapTable);panel.append(heatmapWrap);
            const heatmapStats=document.createElement("div");
            heatmapStats.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:8px 0";
            const statCard=(label,value)=>{const card=document.createElement("div");card.style.cssText="padding:10px;border:1px solid #dbe3ee;border-radius:9px;background:#fff";const strong=document.createElement("strong");strong.textContent=value;const small=document.createElement("div");small.className="km-method";small.textContent=label;card.append(strong,small);heatmapStats.append(card);};
            const uniqueMappedGrahas=dashaGrahas.filter(lord=>chakraGrahaMap.some(([,grahas])=>grahas.includes(lord)));
            const grahaPlacementCount=dashaGrahas.filter(lord=>(chart.planets||{})[lord]?.nakshatra?.name).length;
            statCard("Mapped chakra–graha links",String(heatmapMapped)+" / "+heatmapPossible);
            statCard("Grahas with a symbolic assignment",String(uniqueMappedGrahas.length)+" / 9");
            statCard("D1 grahas with nakshatra data",String(grahaPlacementCount)+" / 9");
            statCard("Mapping coverage",((heatmapMapped/heatmapPossible)*100).toFixed(1)+"%");
            panel.append(heatmapStats);
            const distributionTitle=document.createElement("h5");distributionTitle.textContent="Statistical Distribution · Mapping counts";panel.append(distributionTitle);
            const rowStats=chakraGrahaMap.map(([chakra,grahas])=>({name:chakra.split(" · ")[0],value:grahas.length}));
            makeBarChart("Mapped grahas per chakra group (symbolic count)",rowStats,"value",false);
            const grahaStats=dashaGrahas.map(lord=>({name:lord,value:chakraGrahaMap.filter(([,grahas])=>grahas.includes(lord)).length}));
            makeBarChart("Chakra groups per Vimshottari lord (symbolic count)",grahaStats,"value",false);
            const heatmapCaution=output();
            heatmapCaution.textContent="Statistical summary केवल इस hand-authored mapping table की गिनती है; यह observed astrological correlation, causal effect, probability या outcome prediction नहीं। Rahu के लिए इस framework में कोई chakra assignment तय नहीं किया गया है। Dasha duration totals केवल chart में उपलब्ध periods को जोड़ते हैं; यदि एक 120-year cycle से अधिक/कम periods हों तो total उसी उपलब्ध सूची का होगा।";
            const chemistryTitle=document.createElement("h5");chemistryTitle.textContent="Material Chemistry · शरीर और जैव-रसायन के वास्तविक तत्व";panel.append(chemistryTitle);
            const chemistryIntro=output();
            chemistryIntro.textContent="नीचे दिए गए तत्व मानव शरीर और जैव-रसायन में वास्तविक भूमिकाएँ निभाते हैं। इन्हें चक्रों का रासायनिक घटक या किसी चक्र के असंतुलन का परीक्षण न समझें।";
            const chemistryData=[
                ["H₂O","जल","पानी","शरीर का प्रमुख विलायक; परिवहन और ताप-नियमन"],
                ["Ca · 20","कैल्शियम","हड्डियाँ / दाँत","हड्डियों का खनिज ढाँचा और कोशिकीय संकेत"],
                ["Fe · 26","लोहा","हीमोग्लोबिन","ऑक्सीजन परिवहन में हीम समूह का घटक"],
                ["Mg · 12","मैग्नीशियम","एंजाइम / ATP","कई एंजाइमों का सह-कारक; ATP-आधारित प्रक्रियाओं में भूमिका"],
                ["Na · 11 / K · 19","सोडियम / पोटैशियम","इलेक्ट्रोलाइट","द्रव संतुलन और तंत्रिका-कोशिका विद्युत संकेत"],
                ["I · 53","आयोडीन","थायरॉइड हार्मोन","थायरॉइड हार्मोन के निर्माण के लिए आवश्यक"],
                ["Zn · 30","जस्ता","एंजाइम","कई एंजाइमों और सामान्य प्रतिरक्षा कार्यों में भूमिका"],
                ["P · 15 / C · 6","फॉस्फोरस / कार्बन","ATP / DNA / जैव-अणु","ऊर्जा-अणु, आनुवंशिक पदार्थ और कार्बनिक संरचनाओं के घटक"]
            ];
            const chemistryGrid=document.createElement("div");
            chemistryGrid.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:8px";
            chemistryData.forEach(item=>{
                const card=document.createElement("article");card.style.cssText="padding:10px;border:1px solid #dbe3ee;border-radius:9px;background:#f8fbff";
                const formula=document.createElement("strong");formula.textContent=item[0];
                const name=document.createElement("div");name.textContent=item[1]+" · "+item[2];
                const role=document.createElement("p");role.className="km-method";role.textContent=item[3];
                card.append(formula,name,role);chemistryGrid.append(card);
            });
            panel.append(chemistryGrid);
            const chemistryCaution=output();
            chemistryCaution.textContent="रासायनिक तत्वों की कमी/अधिकता केवल उचित clinical testing और चिकित्सकीय मूल्यांकन से जाँची जाती है। चक्र-ध्यान, मंत्र या राशि-तत्त्व से calcium, iron, iodine आदि का स्तर निर्धारित नहीं होता। सप्लीमेंट स्वयं शुरू न करें।";
            const practiceTitle=document.createElement("h5");practiceTitle.textContent="Gentle Alignment Reflection · सरल अभ्यास";panel.append(practiceTitle);
            const practice=output();
            practice.textContent="1 मिनट सहज श्वास पर ध्यान दें, पैरों का जमीन से संपर्क महसूस करें, फिर सातों चक्रों को क्रम से केवल ध्यान-बिंदु की तरह देखें। श्वास रोकना, तेज प्राणायाम या ज़ोर लगाना आवश्यक नहीं; असुविधा हो तो अभ्यास रोक दें।";

            section("Vastu + Feng Shui · Room & Direction Guide");
            const spaceRow=row(), room=document.createElement("select"), direction=document.createElement("select"), tradition=document.createElement("select");
            [ ["Room",room,[["living","Living room"],["bedroom","Bedroom"],["study","Study / office"],["kitchen","Kitchen"],["entrance","Main entrance"]]], ["Facing / direction",direction,[["north","North"],["north-east","North-East"],["east","East"],["south-east","South-East"],["south","South"],["south-west","South-West"],["west","West"],["north-west","North-West"]]], ["Tradition",tradition,[["vastu","Vastu"],["fengshui","Feng Shui"],["both","Compare both"]] ] ].forEach(([label,select,items])=>{const wrap=document.createElement("label");wrap.style.cssText="display:grid;gap:5px;flex:1;min-width:140px";wrap.textContent=label;select.style.cssText="padding:9px;border:1px solid #cbd5e1;border-radius:8px";items.forEach(([v,t])=>{const o=document.createElement("option");o.value=v;o.textContent=t;select.append(o);});wrap.append(select);spaceRow.append(wrap);});
            const spaceResult=output();
            spaceRow.append(button("Show Space Guidance",()=>{const roomName=room.options[room.selectedIndex].text,d=direction.value,t=tradition.value;const vastu={north:"उत्तर दिशा को साफ, खुला और व्यवस्थित रखें; प्राकृतिक रोशनी व clutter पर ध्यान दें।", "north-east":"ईशान क्षेत्र हल्का, शांत और अव्यवस्था-मुक्त रखें।",east:"पूर्व दिशा में सुबह की रोशनी और खुलापन उपयोगी हो सकता है।","south-east":"अग्नि/किचन क्षेत्र में ventilation, fire safety और साफ-सफाई प्राथमिकता दें।",south:"दक्षिण दिशा में सुरक्षित, स्थिर storage और पर्याप्त रोशनी रखें。","south-west":"भारी furniture को स्थिर रखें; bedroom में आराम और privacy को प्राथमिकता दें。",west:"पश्चिम दिशा में glare और गर्मी नियंत्रित करें。","north-west":"हवा का प्रवाह और पर्याप्त ventilation बनाए रखें。"};const feng={north:"पानी के तत्व के प्रतीक और शांत रंगों को सीमित, संतुलित रूप में उपयोग करें。","north-east":"शांत कोना, प्राकृतिक प्रकाश और कम clutter रखें。",east:"प्राकृतिक रोशनी, पौधे और fresh-air flow पर ध्यान दें。","south-east":"ऊर्जा/गतिविधि क्षेत्र में सुरक्षित lighting और electrical व्यवस्था रखें。",south:"गर्म प्रकाश और संतुलित रंगों से आरामदायक माहौल बनाएं。","south-west":"स्थिरता, जोड़ी में सजावट और शांत रंगों पर विचार करें。",west:"रचनात्मकता के लिए साफ surfaces और धातु के छोटे accents रखें。","north-west":"हवादार, लचीला और व्यवस्थित स्थान बनाएँ。"};let textValue=roomName+" · "+direction.options[direction.selectedIndex].text+"\n";if(t!=="fengshui")textValue+="Vastu-inspired: "+vastu[d]+"\n";if(t!=="vastu")textValue+="Feng Shui-inspired: "+feng[d]+"\n";textValue+="पहले ventilation, daylight, accessibility, electrical/fire safety और वास्तविक उपयोगिता को प्राथमिकता दें। ये सांस्कृतिक design traditions हैं, वैज्ञानिक रूप से सिद्ध परिणामों का दावा नहीं।";spaceResult.textContent=textValue;}));

            section("Image Generation Studio");
            const imageRow=row(), promptWrap=document.createElement("label");promptWrap.style.cssText="display:grid;gap:5px;flex:1;min-width:220px";promptWrap.textContent="Image prompt";
            const prompt=document.createElement("textarea");prompt.rows=3;prompt.maxLength=1000;prompt.placeholder="e.g. elegant Vedic zodiac mandala, blue and gold, intricate geometric line art";prompt.style.cssText="width:100%;padding:10px;border:1px solid #cbd5e1;border-radius:8px";promptWrap.append(prompt);imageRow.append(promptWrap);
            const imageStatus=output(), imageBox=document.createElement("div");imageBox.style.cssText="margin-top:10px";panel.append(imageBox);
            imageRow.append(button("Generate Image",async()=>{const textValue=prompt.value.trim();if(!textValue){imageStatus.textContent="पहले image prompt लिखें।";return;}imageStatus.textContent="Generating image…";imageBox.replaceChildren();try{const response=await fetch("/generate-image",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({prompt:textValue})});const data=await response.json();if(!response.ok)throw new Error(data.error||"Image generation failed");const img=document.createElement("img");img.src="data:"+(data.content_type||"image/jpeg")+";base64,"+data.image_data;img.alt="Generated astrology artwork";img.style.cssText="max-width:100%;height:auto;border-radius:12px";imageBox.append(img);imageStatus.textContent="Image generated."; }catch(e){imageStatus.textContent=e.message||"Image generation unavailable. Configure the image provider on the server.";}}));
            imageRow.append(button("Copy Prompt",async()=>{try{await navigator.clipboard.writeText(prompt.value);imageStatus.textContent="Prompt copied.";}catch(e){imageStatus.textContent="Clipboard permission unavailable; select and copy the prompt manually.";}}));
            const disclaimer=document.createElement("p");disclaimer.className="km-method";disclaimer.textContent="Tarot, horoscope, Vastu और Feng Shui सामग्री सांस्कृतिक/आत्मचिंतनात्मक है। यह चिकित्सा, कानूनी, वित्तीय या सुरक्षा सलाह नहीं है। Image generation तभी चलेगा जब server पर image provider token configured हो।";
            panel.append(disclaimer);
            return panel;
        }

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
                const details = renderChartDashboard(chart);
                const divisionalPanel = document.createElement("section");
                divisionalPanel.style.cssText = "margin:18px 0;padding:18px;border:1px solid #cbd5e1;border-radius:12px;background:#f8fafc";
                const divisionalHeading = document.createElement("h3");
                divisionalHeading.textContent = "Advanced Varga Charts · D7 सप्तांश और D10 दशांश";
                const divisionalIntro = document.createElement("p");
                divisionalIntro.textContent = "D7 परिवार/वंश और सृजन के पारंपरिक संकेत दिखाता है; D10 कर्म, पेशा और लाभ के संकेत।";
                const divisionalStatus = document.createElement("p");
                divisionalStatus.setAttribute("role", "status");
                divisionalStatus.textContent = "D7 और D10 की गणना हो रही है...";
                const divisionalTabs = document.createElement("div");
                divisionalTabs.className = "km-tabs";
                const divisionalContent = document.createElement("div");
                divisionalContent.className = "km-dasha-grid";
                const d7Button = document.createElement("button");
                d7Button.type = "button";
                d7Button.textContent = "D7 · Saptamsha";
                const d10Button = document.createElement("button");
                d10Button.type = "button";
                d10Button.textContent = "D10 · Dashamsha";
                divisionalTabs.append(d7Button, d10Button);
                function renderDivisionalReport(report, division) {
                    const selected = division === "D7" ? report.d7_saptamsha : report.d10_dashamsha;
                    const divisionChart = selected.chart;
                    const analysis = selected.analysis;
                    d7Button.classList.toggle("active", division === "D7");
                    d10Button.classList.toggle("active", division === "D10");
                    divisionalContent.replaceChildren();
                    const lagna = document.createElement("p");
                    lagna.className = "km-method";
                    lagna.textContent = division + " लग्न: " + divisionChart.ascendant.sign +
                        " · " + (division === "D7" ? "परिवार, वंश एवं सृजन" : "कर्म, पेशा एवं लाभ");
                    divisionalContent.append(lagna);
                    const grahaTable = document.createElement("table");
                    grahaTable.className = "km-table";
                    const head = document.createElement("thead");
                    const headRow = document.createElement("tr");
                    ["ग्रह", "राशि", "अंश", "भाव"].forEach(label => {
                        const th = document.createElement("th"); th.textContent = label; headRow.append(th);
                    });
                    head.append(headRow); grahaTable.append(head);
                    const body = document.createElement("tbody");
                    Object.entries(divisionChart.planets).forEach(([name, position]) => {
                        const row = document.createElement("tr");
                        [name, position.sign, Number(position.degree).toFixed(2) + "°", String(position.house)].forEach(value => {
                            const td = document.createElement("td"); td.textContent = value; row.append(td);
                        });
                        body.append(row);
                    });
                    grahaTable.append(body);
                    divisionalContent.append(grahaTable);
                    const focusTitle = document.createElement("h4");
                    focusTitle.textContent = division === "D7" ? "D7 के मुख्य भाव" : "D10 के मुख्य कर्म भाव";
                    divisionalContent.append(focusTitle);
                    analysis.focus_houses.forEach(row => {
                        const card = document.createElement("article");
                        card.className = "km-dasha";
                        const title = document.createElement("strong");
                        title.textContent = "भाव " + row.house + " · " + row.label + " · " + row.sign;
                        const detail = document.createElement("small");
                        detail.textContent = "भावेश " + row.lord + " — " + row.lord_sign +
                            " (भाव " + row.lord_house + ") · स्थित ग्रह: " + (row.occupants.join(", ") || "कोई नहीं");
                        card.append(title, detail); divisionalContent.append(card);
                    });
                    const note = document.createElement("p");
                    note.className = "km-method";
                    note.textContent = analysis.note + " " + report.interpretation_note;
                    divisionalContent.append(note);
                }
                d7Button.addEventListener("click", () => {
                    if (divisionalPanel.dataset.report) renderDivisionalReport(JSON.parse(divisionalPanel.dataset.report), "D7");
                });
                d10Button.addEventListener("click", () => {
                    if (divisionalPanel.dataset.report) renderDivisionalReport(JSON.parse(divisionalPanel.dataset.report), "D10");
                });
                divisionalPanel.append(divisionalHeading, divisionalIntro, divisionalStatus, divisionalTabs, divisionalContent);
                try {
                    const divisionalResponse = await fetch("/api/kundli/divisional", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify(payload)
                    });
                    const divisionalReport = await divisionalResponse.json();
                    if (!divisionalResponse.ok) throw new Error(divisionalReport.error || "D7/D10 calculation failed.");
                    divisionalPanel.dataset.report = JSON.stringify(divisionalReport);
                    divisionalStatus.textContent = "D7 और D10 गणना सफल · Parashari divisional method";
                    renderDivisionalReport(divisionalReport, "D7");
                } catch (divisionalError) {
                    divisionalStatus.textContent = "D7/D10 रिपोर्ट उपलब्ध नहीं: " + (divisionalError.message || "Calculation failed.");
                    divisionalTabs.hidden = true;
                }

                const additionalVargaPanel = document.createElement("section");
                additionalVargaPanel.className = "km-dashboard";
                const additionalHeading = document.createElement("h3");
                additionalHeading.className = "km-subtitle";
                additionalHeading.textContent = "More Varga Charts · D2, D3 और D12";
                const additionalIntro = document.createElement("p");
                additionalIntro.className = "km-method";
                additionalIntro.textContent = "D2 धन-संसाधन, D3 प्रयास-सहोदर और D12 माता-पिता/वंश परंपरा के पारंपरिक संकेत दिखाते हैं।";
                const additionalStatus = document.createElement("p");
                additionalStatus.className = "km-method";
                additionalStatus.setAttribute("role", "status");
                const additionalTabs = document.createElement("div");
                additionalTabs.className = "km-tabs";
                const additionalContent = document.createElement("div");
                const additionalDefinitions = [
                    ["D2", "d2_hora", "Hora · धन-संसाधन"],
                    ["D3", "d3_drekkana", "Drekkana · प्रयास-सहोदर"],
                    ["D12", "d12_dwadashamsha", "Dwadashamsha · माता-पिता/वंश"]
                ];
                const additionalButtons = {};
                additionalDefinitions.forEach(([key, reportKey, label]) => {
                    const button = document.createElement("button");
                    button.type = "button";
                    button.textContent = label;
                    button.addEventListener("click", () => {
                        if (additionalVargaPanel.dataset.report) {
                            renderAdditionalVarga(JSON.parse(additionalVargaPanel.dataset.report), key);
                        }
                    });
                    additionalButtons[key] = button;
                    additionalTabs.append(button);
                });
                function renderAdditionalVarga(report, key) {
                    const selected = report.vargas[additionalDefinitions.find(item => item[0] === key)[1]];
                    const divisionChart = selected.chart;
                    const analysis = selected.analysis;
                    Object.entries(additionalButtons).forEach(([name, button]) => button.classList.toggle("active", name === key));
                    additionalContent.replaceChildren();
                    const lagna = document.createElement("p");
                    lagna.className = "km-method";
                    lagna.textContent = key + " लग्न: " + divisionChart.ascendant.sign;
                    additionalContent.append(lagna);
                    const table = document.createElement("table");
                    table.className = "km-table";
                    const head = document.createElement("thead");
                    const headRow = document.createElement("tr");
                    ["ग्रह", "राशि", "अंश", "भाव"].forEach(label => {
                        const th = document.createElement("th"); th.textContent = label; headRow.append(th);
                    });
                    head.append(headRow); table.append(head);
                    const body = document.createElement("tbody");
                    Object.entries(divisionChart.planets).forEach(([name, position]) => {
                        const row = document.createElement("tr");
                        [name, position.sign, Number(position.degree).toFixed(2) + "°", String(position.house)].forEach(value => {
                            const td = document.createElement("td"); td.textContent = value; row.append(td);
                        });
                        body.append(row);
                    });
                    table.append(body); additionalContent.append(table);
                    const focusTitle = document.createElement("h4");
                    focusTitle.textContent = "मुख्य भाव एवं भावेश";
                    additionalContent.append(focusTitle);
                    analysis.focus_houses.forEach(row => {
                        const card = document.createElement("article");
                        card.className = "km-dasha";
                        const title = document.createElement("strong");
                        title.textContent = "भाव " + row.house + " · " + row.label + " · " + row.sign;
                        const detail = document.createElement("small");
                        detail.textContent = "भावेश " + row.lord + " — " + row.lord_sign +
                            " (भाव " + row.lord_house + ") · स्थित ग्रह: " + (row.occupants.join(", ") || "कोई नहीं");
                        card.append(title, detail); additionalContent.append(card);
                    });
                    const note = document.createElement("p");
                    note.className = "km-method";
                    note.textContent = analysis.note + " " + report.interpretation_note;
                    additionalContent.append(note);
                }
                additionalVargaPanel.append(additionalHeading, additionalIntro, additionalStatus, additionalTabs, additionalContent);
                try {
                    const additionalResponse = await fetch("/api/kundli/vargas", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify(payload)
                    });
                    const additionalReport = await additionalResponse.json();
                    if (!additionalResponse.ok) throw new Error(additionalReport.error || "D2/D3/D12 calculation failed.");
                    additionalVargaPanel.dataset.report = JSON.stringify(additionalReport);
                    additionalStatus.textContent = "D2, D3 और D12 गणना सफल · Parashari divisional method";
                    renderAdditionalVarga(additionalReport, "D2");
                } catch (additionalError) {
                    additionalStatus.textContent = "D2/D3/D12 रिपोर्ट उपलब्ध नहीं: " + (additionalError.message || "Calculation failed.");
                    additionalTabs.hidden = true;
                }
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
                const saveButton = document.createElement("button");
                saveButton.type = "button";
                saveButton.textContent = "Save to My Kundlis";
                saveButton.addEventListener("click", async () => {
                    saveButton.disabled = true;
                    try {
                        await accountReady;
                        const saved = await apiPost("/api/kundlis", {
                            title: payload.name || payload.birth_place || "My Kundli",
                            birth_datetime: payload.birth_datetime,
                            birth_place: payload.birth_place,
                            latitude: payload.latitude,
                            longitude: payload.longitude,
                            chart: chart
                        });
                        kundliStatus.textContent = "Kundli saved to your account.";
                        await loadSavedKundlis();
                    } catch (error) {
                        kundliStatus.textContent = error.message || "Could not save Kundli. Please login first.";
                    } finally { saveButton.disabled = false; }
                });
                const analyticsPanel = renderAstrologyAnalytics(chart);
                const studioPanel = renderAstroScienceStudio(chart);
                details.id = "km-chart-overview";
                analyticsPanel.id = "km-chart-analytics";
                studioPanel.id = "km-chart-science";
                divisionalPanel.id = "km-chart-divisional";
                additionalVargaPanel.id = "km-chart-vargas";
                const resultNav = document.createElement("nav");
                resultNav.className = "km-result-nav";
                resultNav.setAttribute("aria-label", "Kundli report sections");
                [["Overview","km-chart-overview"],["Analytics","km-chart-analytics"],["Science","km-chart-science"],["D7 / D10","km-chart-divisional"],["Other Vargas","km-chart-vargas"]].forEach(([label,target])=>{
                    const link=document.createElement("a");
                    link.href="#"+target;
                    link.textContent=label;
                    resultNav.append(link);
                });
                kundliOutput.append(heading, resultNav, details, analyticsPanel, studioPanel, divisionalPanel, additionalVargaPanel, pdfButton, saveButton);
            } catch (error) {
                kundliStatus.textContent = error.message || "Kundli calculation failed.";
            }
        });

        let csrfToken = "";
        let signedInUser = null;
        async function refreshCsrf() {
            const response = await fetch("/api/auth/csrf");
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.error || "Could not start secure session.");
            csrfToken = payload.csrf_token;
        }
        async function apiPost(path, body) {
            if (!csrfToken) await refreshCsrf();
            const response = await fetch(path, {
                method: "POST",
                headers: {"Content-Type": "application/json", "X-CSRF-Token": csrfToken},
                body: JSON.stringify(body || {})
            });
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.error || "Request failed.");
            if (payload.csrf_token) csrfToken = payload.csrf_token;
            return payload;
        }
        async function loadSavedKundlis() {
            const target = document.getElementById("savedKundlis");
            if (!signedInUser) { target.textContent = "Login to see your saved charts."; return; }
            const response = await fetch("/api/kundlis");
            const payload = await response.json();
            if (!response.ok) { target.textContent = payload.error || "Could not load saved charts."; return; }
            target.replaceChildren();
            if (!payload.kundlis.length) { target.textContent = "No saved Kundlis yet."; return; }
            payload.kundlis.forEach((item) => {
                const row = document.createElement("div");
                row.style.cssText = "display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:8px 0;border-bottom:1px solid #ddd";
                const open = document.createElement("button");
                open.type = "button";
                open.textContent = item.title + " · " + item.birth_place;
                open.addEventListener("click", async () => {
                    const detailResponse = await fetch("/api/kundlis/" + item.id);
                    const detail = await detailResponse.json();
                    if (!detailResponse.ok) { document.getElementById("accountStatus").textContent = detail.error; return; }
                    const heading = document.createElement("h3");
                    heading.textContent = detail.title + " · Saved Kundli";
                    const pre = document.createElement("pre");
                    pre.style.cssText = "white-space:pre-wrap;overflow-wrap:anywhere";
                    pre.textContent = JSON.stringify(detail.chart, null, 2);
                    const targetOutput = document.getElementById("kundliOutput");
                    targetOutput.replaceChildren(heading, pre);
                    document.getElementById("kundliStatus").textContent = "Opened saved Kundli.";
                });
                const remove = document.createElement("button");
                remove.type = "button";
                remove.textContent = "Delete";
                remove.addEventListener("click", async () => {
                    if (!confirm("Delete this saved Kundli?")) return;
                    try {
                        await apiPost("/api/kundlis/" + item.id + "/delete", {});
                        await loadSavedKundlis();
                    } catch (error) { document.getElementById("accountStatus").textContent = error.message; }
                });
                row.append(open, remove);
                target.append(row);
            });
        }
        async function refreshAccount() {
            await refreshCsrf();
            const response = await fetch("/api/auth/me");
            const payload = await response.json();
            signedInUser = payload.user || null;
            const state = document.getElementById("accountState");
            state.textContent = signedInUser ? "Signed in as " + signedInUser.email : "Sign in or create an account to save your Kundlis.";
            document.getElementById("logoutAccount").style.display = signedInUser ? "inline-block" : "none";
            document.getElementById("registerAccount").style.display = signedInUser ? "none" : "inline-block";
            document.getElementById("loginAccount").style.display = signedInUser ? "none" : "inline-block";
            document.getElementById("accountName").style.display = signedInUser ? "none" : "block";
            document.getElementById("accountEmail").style.display = signedInUser ? "none" : "block";
            document.getElementById("accountPassword").style.display = signedInUser ? "none" : "block";
            await loadSavedKundlis();
        }
        async function runAccountAction(action) {
            const status = document.getElementById("accountStatus");
            status.textContent = "Please wait...";
            try {
                const payload = {
                    display_name: document.getElementById("accountName").value.trim(),
                    email: document.getElementById("accountEmail").value.trim(),
                    password: document.getElementById("accountPassword").value
                };
                const result = await apiPost("/api/auth/" + action, payload);
                document.getElementById("accountPassword").value = "";
                status.textContent = action === "login" ? "Login successful." : "Account created successfully.";
                await refreshAccount();
            } catch (error) { status.textContent = error.message || "Account request failed."; }
        }
        document.getElementById("registerAccount").addEventListener("click", () => runAccountAction("register"));
        document.getElementById("loginAccount").addEventListener("click", () => runAccountAction("login"));
        document.getElementById("logoutAccount").addEventListener("click", async () => {
            try { await apiPost("/api/auth/logout", {}); signedInUser = null; await refreshAccount(); }
            catch (error) { document.getElementById("accountStatus").textContent = error.message; }
        });
        document.getElementById("requestPasswordReset").addEventListener("click", async () => {
            const status = document.getElementById("accountStatus");
            status.textContent = "Requesting password reset...";
            try {
                await apiPost("/api/auth/password-reset/request", {
                    email: document.getElementById("accountEmail").value.trim()
                });
                status.textContent = "If an account exists and email delivery is configured, a reset link will arrive shortly.";
            } catch (error) { status.textContent = error.message || "Could not request password reset."; }
        });
        const resetTokenFromUrl = new URLSearchParams(window.location.search).get("reset_token");
        if (resetTokenFromUrl) {
            document.getElementById("completePasswordReset").style.display = "grid";
            document.getElementById("accountStatus").textContent = "Choose a new password to complete the reset.";
        }
        document.getElementById("completePasswordResetButton").addEventListener("click", async () => {
            const status = document.getElementById("accountStatus");
            status.textContent = "Updating password...";
            try {
                await apiPost("/api/auth/password-reset/complete", {
                    token: resetTokenFromUrl,
                    new_password: document.getElementById("resetNewPassword").value
                });
                document.getElementById("resetNewPassword").value = "";
                window.history.replaceState({}, document.title, window.location.pathname);
                document.getElementById("completePasswordReset").style.display = "none";
                status.textContent = "Password updated. Please login with your new password.";
            } catch (error) { status.textContent = error.message || "Password reset failed."; }
        });
        const accountReady = refreshAccount().catch((error) => {
            document.getElementById("accountStatus").textContent = error.message || "Account service unavailable.";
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

        (() => {
            const topButton=document.getElementById("kmBackToTop");
            const topbar=document.querySelector(".km-topbar");
            const updateScrollChrome=()=>{
                const y=window.scrollY||document.documentElement.scrollTop||0;
                if(topButton)topButton.classList.toggle("is-visible",y>360);
                if(topbar)topbar.classList.toggle("is-scrolled",y>8);
            };
            if(topButton)topButton.addEventListener("click",()=>window.scrollTo({top:0,behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"}));
            window.addEventListener("scroll",updateScrollChrome,{passive:true});updateScrollChrome();
            const revealTargets=()=>document.querySelectorAll("#accountPanel,.container>section,.km-dashboard,.km-library,.km-footer").forEach(el=>{if(!el.classList.contains("km-reveal"))el.classList.add("km-reveal");});
            revealTargets();
            if("IntersectionObserver" in window){
                const revealObserver=new IntersectionObserver(entries=>entries.forEach(entry=>{if(entry.isIntersecting){entry.target.classList.add("is-in");revealObserver.unobserve(entry.target);}}),{threshold:.08,rootMargin:"0px 0px -24px 0px"});
                document.querySelectorAll(".km-reveal").forEach(el=>revealObserver.observe(el));
                const dashboardObserver=new MutationObserver(()=>{revealTargets();document.querySelectorAll(".km-reveal:not(.is-in)").forEach(el=>revealObserver.observe(el));});
                const output=document.getElementById("kundliOutput");if(output)dashboardObserver.observe(output,{childList:true,subtree:true});
            }else document.querySelectorAll(".km-reveal").forEach(el=>el.classList.add("is-in"));
            document.querySelectorAll(".km-library-link").forEach(link=>link.addEventListener("click",()=>{const target=document.querySelector(link.getAttribute("href"));if(target){target.setAttribute("tabindex","-1");target.focus({preventScroll:true});}}));
        })();
    </script>
</body>
</html>
"""


# ==== ROUTES ====
@app.route("/healthz")
def healthz():
    """Readiness endpoint that verifies both the web process and database."""
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db.session.rollback()
        app.logger.exception("Readiness check failed")
        return jsonify({"status": "unavailable"}), 503
    return jsonify({"status": "ok", "database": "ok"}), 200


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


@app.route("/generate-image", methods=["POST"])
def generate_image():
    payload = request.get_json(silent=True)
    prompt = payload.get("prompt", "").strip() if isinstance(payload, dict) and isinstance(payload.get("prompt"), str) else ""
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
        lat = float(request.args.get("lat", ""))
        lon = float(request.args.get("lon", ""))
        birth_date = date_type.fromisoformat(request.args.get("date", ""))
        birth_time = time_type.fromisoformat(request.args.get("time", "12:00"))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Coordinates out of range")
        zone_name = TimezoneFinder().timezone_at(lat=lat, lng=lon)
        if not zone_name:
            return jsonify({"error": "Could not determine timezone for this location."}), 422
        local_naive = datetime.combine(birth_date, birth_time)
        utc_offset = local_utc_offset(local_naive, zone_name)
        return jsonify({"timezone": zone_name, "utc_offset": utc_offset})
    except (AmbiguousLocalTimeError, NonexistentLocalTimeError) as exc:
        return jsonify({"error": str(exc)}), 422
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
    from reportlab.platypus import Flowable
    from reportlab.platypus.tableofcontents import TableOfContents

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

    d7_chart = build_divisional_chart(chart["ascendant"], chart["planets"], 7, 6)
    d10_chart = build_divisional_chart(chart["ascendant"], chart["planets"], 10, 8)
    d7_analysis = analyze_d7(d7_chart)
    d10_analysis = analyze_d10(d10_chart)
    additional_vargas = []
    for division_title, division, analyzer in (
        ("D2 / Hora — wealth and resources", 2, analyze_d2),
        ("D3 / Drekkana — courage and siblings", 3, analyze_d3),
        ("D12 / Dwadashamsha — parents and lineage", 12, analyze_d12),
    ):
        division_chart = build_special_divisional_chart(
            chart["ascendant"], chart["planets"], division
        )
        additional_vargas.append((division_title, division_chart, analyzer(division_chart)))

    # Descriptive statistics of the D1 within-sign degrees; not predictive probabilities.
    degree_values = sorted(
        float(position["degree"]) + float(position.get("minute", 0)) / 60
        for position in chart["planets"].values()
    )
    if degree_values:
        degree_mean = sum(degree_values) / len(degree_values)
        middle = len(degree_values) // 2
        degree_median = (
            degree_values[middle] if len(degree_values) % 2
            else (degree_values[middle - 1] + degree_values[middle]) / 2
        )
        rounded_frequency = {}
        for value in degree_values:
            key = round(value, 1)
            rounded_frequency[key] = rounded_frequency.get(key, 0) + 1
        highest_frequency = max(rounded_frequency.values())
        degree_modes = [value for value, count in rounded_frequency.items()
                        if count == highest_frequency and highest_frequency > 1]
    else:
        degree_mean = degree_median = 0.0
        degree_modes = []
    house_counts = {
        house: sum(1 for position in chart["planets"].values()
                   if int(position.get("house", 0)) == house)
        for house in range(1, 13)
    }
    total_planets = sum(house_counts.values())

    buffer = BytesIO()

    def draw_page_chrome(canvas, document):
        canvas.saveState()
        page_width, page_height = A4
        canvas.setStrokeColor(colors.HexColor("#d7e1ed"))
        canvas.setLineWidth(0.6)
        canvas.line(16*mm, page_height - 12*mm, page_width - 16*mm, page_height - 12*mm)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(colors.HexColor("#24518a"))
        canvas.drawString(16*mm, page_height - 9*mm, "KUNDALI MAKER")
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#24518a"))
        canvas.drawString(16*mm, 9*mm, "Contents")
        canvas.linkRect("", "report-contents", (16*mm, 6*mm, 42*mm, 12*mm), relative=0, thickness=0)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawRightString(page_width - 16*mm, 9*mm, f"Page {document.page}")
        canvas.line(16*mm, 13*mm, page_width - 16*mm, 13*mm)
        canvas.restoreState()

    styles = getSampleStyleSheet()
    styles["Normal"].fontSize = 9
    styles["Normal"].leading = 13
    styles["Normal"].spaceAfter = 4
    styles["BodyText"].fontSize = 9
    styles["BodyText"].leading = 13
    styles["Heading2"].keepWithNext = 1
    styles["Heading2"].spaceBefore = 14
    styles["Heading2"].spaceAfter = 7
    styles["Heading2"].textColor = colors.HexColor("#24518a")
    styles["Heading2"].borderColor = colors.HexColor("#d7e4f2")
    styles["Heading2"].borderWidth = 0.6
    styles["Heading2"].borderPadding = (0, 0, 5, 7)
    styles["Heading3"].textColor = colors.HexColor("#355b83")
    styles["Heading3"].keepWithNext = 1
    class BookmarkedParagraph(Paragraph):
        def __init__(self, text, style, bookmark, level=0):
            super().__init__(text, style)
            self.bookmark = bookmark
            self.level = level

        def draw(self):
            self.canv.bookmarkPage(self.bookmark)
            self.canv.addOutlineEntry(
                self.getPlainText(), self.bookmark, level=self.level, closed=False
            )
            super().draw()

    def section_heading(title, bookmark, level=0):
        style = styles["Heading2"] if level == 0 else styles["ReportSubsection"]
        return BookmarkedParagraph(escape(str(title)), style, bookmark, level)
    class KundliReportDocTemplate(SimpleDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, BookmarkedParagraph) and flowable.bookmark != "report-contents":
                self.notify("TOCEntry", (
                    flowable.level, flowable.getPlainText(), self.page, flowable.bookmark
                ))

    doc = KundliReportDocTemplate(
        buffer, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm,
        topMargin=20*mm, bottomMargin=19*mm, title="Vedic Kundli Report",
        author="Kundali Maker", pageCompression=1,
    )

    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], alignment=TA_CENTER,
                               textColor=colors.HexColor("#24518a"), spaceAfter=12, fontSize=20, leading=25))
    story = [Paragraph("Vedic Kundli Report", styles["ReportTitle"])]
    person = escape(str(data.get("name") or "Birth Chart")[:100])
    place = escape(str(data.get("birth_place") or "Not supplied")[:180])
    story.append(Paragraph(f"<b>Name:</b> {person} &nbsp;&nbsp; <b>Birthplace:</b> {place}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Birth date/time:</b> {escape(str(data.get('birth_datetime', '')))}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Coordinates:</b> {chart['birth']['latitude']}, {chart['birth']['longitude']}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Calculation:</b> Sidereal zodiac · Lahiri ayanamsha · Whole Sign houses", styles["BodyText"]))
    story.append(Spacer(1, 8))
    story.append(section_heading("Contents", "report-contents"))
    toc_style = ParagraphStyle(
        name="ReportTOCEntry", parent=styles["BodyText"], fontSize=9, leading=15,
        textColor=colors.HexColor("#24518a"), spaceBefore=1, spaceAfter=2,
    )
    toc_sub_style = ParagraphStyle(
        name="ReportTOCSubEntry", parent=styles["BodyText"], fontSize=8,
        leading=12, leftIndent=14, firstLineIndent=0,
        textColor=colors.HexColor("#52677f"), spaceBefore=0, spaceAfter=1,
    )
    styles.add(ParagraphStyle(
        name="ReportSubsection", parent=styles["Heading3"], fontSize=10,
        leading=13, leftIndent=7, borderColor=colors.HexColor("#d7e4f2"),
        borderWidth=0, spaceBefore=8, spaceAfter=5,
        textColor=colors.HexColor("#355b83"), keepWithNext=1,
    ))
    toc = TableOfContents()
    toc.levelStyles = [toc_style, toc_sub_style]
    toc.dotsMinLevel = 0
    story.append(toc)
    story.append(Spacer(1, 10))
    story.append(section_heading("D1 / Rashi Chart", "section-d1"))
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
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("PADDING", (0,0), (-1,-1), 5),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.extend([table, Spacer(1, 10)])
    story.append(section_heading("Astrology Data Analytics Summary", "section-analytics"))
    story.append(Paragraph(
        "D1 planetary degree statistics (within-sign degrees; descriptive only): "
        f"Mean {degree_mean:.2f}° · Median {degree_median:.2f}° · "
        f"Mode {', '.join(f'{value:.1f}°' for value in degree_modes) if degree_modes else 'No repeated value'}",
        styles["BodyText"]))
    house_rows = [["House", "Planet count", "Observed share"]]
    house_rows.extend([
        [str(house), str(count), f"{(count / total_planets * 100):.1f}%" if total_planets else "0.0%"]
        for house, count in house_counts.items()
    ])
    house_table = Table(house_rows, repeatRows=1, colWidths=[35*mm, 55*mm, 55*mm])
    house_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8), ("PADDING", (0,0), (-1,-1), 4),
    ]))
    story.extend([house_table, Spacer(1, 10), section_heading("D9 / Navamsha", "section-d9")])
    d9 = chart["navamsha_d9"]
    story.append(Paragraph(f"<b>Navamsha Lagna:</b> {d9['ascendant']['sign']}", styles["BodyText"]))
    d9_rows = [["Graha", "Navamsha Rashi", "House"]]
    d9_rows.extend([[name, p["sign"], str(p["house"])] for name, p in d9["planets"].items()])
    d9_table = Table(d9_rows, repeatRows=1, colWidths=[45*mm, 70*mm, 25*mm])
    d9_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8),
        ("PADDING", (0,0), (-1,-1), 5),
    ]))
    story.extend([d9_table, Spacer(1, 10)])
    for division_title, division_chart, analysis in (
        ("D7 / Saptamsha — family and creative lineage", d7_chart, d7_analysis),
        ("D10 / Dashamsha — career and karma", d10_chart, d10_analysis),
    ):
        story.append(section_heading(division_title, "section-" + ("d7" if division_title.startswith("D7") else "d10")))
        story.append(Paragraph(
            f"<b>Divisional Lagna:</b> {escape(division_chart['ascendant']['sign'])}",
            styles["BodyText"]))
        division_rows = [["Graha", "Rashi", "Degree", "House"]]
        division_rows.extend([
            [escape(name), escape(position["sign"]),
             f"{position['degree']:.2f}°", str(position["house"])]
            for name, position in division_chart["planets"].items()
        ])
        division_table = Table(division_rows, repeatRows=1,
                               colWidths=[32*mm, 45*mm, 35*mm, 25*mm])
        division_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 8), ("PADDING", (0,0), (-1,-1), 4),
        ]))
        story.extend([division_table, Spacer(1, 5)])
        focus_rows = [["House", "Theme", "Sign", "Lord", "Lord position", "Occupants"]]
        focus_rows.extend([
            [str(row["house"]), escape(row["label"]), escape(row["sign"]),
             escape(row["lord"]), f"{escape(row['lord_sign'])} · H{row['lord_house']}",
             escape(", ".join(row["occupants"]) or "—")]
            for row in analysis["focus_houses"]
        ])
        focus_table = Table(focus_rows, repeatRows=1,
                            colWidths=[13*mm, 35*mm, 25*mm, 20*mm, 38*mm, 35*mm])
        focus_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 7), ("PADDING", (0,0), (-1,-1), 3),
        ]))
        story.extend([focus_table, Spacer(1, 4),
                      Paragraph(escape(analysis["note"]), styles["Italic"]),
                      Spacer(1, 8)])
    for division_title, division_chart, analysis in additional_vargas:
        story.append(section_heading(division_title, "section-" + ("d2" if division_title.startswith("D2") else "d3" if division_title.startswith("D3") else "d12")))
        story.append(Paragraph(
            f"<b>Divisional Lagna:</b> {escape(division_chart['ascendant']['sign'])}",
            styles["BodyText"]))
        varga_rows = [["Graha", "Rashi", "Degree", "House"]]
        varga_rows.extend([
            [escape(name), escape(position["sign"]), f"{position['degree']:.2f}°",
             str(position["house"])]
            for name, position in division_chart["planets"].items()
        ])
        varga_table = Table(varga_rows, repeatRows=1,
                            colWidths=[32*mm, 45*mm, 35*mm, 25*mm])
        varga_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 8), ("PADDING", (0,0), (-1,-1), 4),
        ]))
        story.extend([varga_table, Spacer(1, 4),
                      Paragraph(escape(analysis["note"]), styles["Italic"]),
                      Spacer(1, 8)])
    story.append(Paragraph(
        "House percentages show the observed share of planets in this chart only; "
        "they are not empirical life-outcome probabilities. Mean, median and mode "
        "describe within-sign planetary degrees, not strength or certainty.",
        styles["Italic"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "D7 and D10 are traditional supporting divisional charts, not certain predictions.",
        styles["Italic"]))
    story.append(Spacer(1, 8))
    story.append(section_heading("Vimshottari Mahadasha", "section-dasha"))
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
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8),
        ("PADDING", (0,0), (-1,-1), 5),
    ]))
    story.extend([dasha_table, Spacer(1, 10), section_heading("Ashtakavarga (D1)", "section-ashtakavarga")])
    ashta = chart["ashtakavarga_d1"]
    story.append(Paragraph(
        f"<b>Sarvashtakavarga total:</b> {ashta['sarvashtakavarga']['total_bindus']} bindus",
        styles["BodyText"]))
    ashta_rows = [["House", "Sign", "Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "SAV"]]
    for house_index in range(12):
        sav_row = ashta["sarvashtakavarga"]["by_house"][house_index]
        row = [str(sav_row["house"]), sav_row["sign"]]
        for planet in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"):
            row.append(str(ashta["bhinna_ashtakavarga"][planet]["by_house"][house_index]["bindus"]))
        row.append(str(sav_row["bindus"]))
        ashta_rows.append(row)
    ashta_table = Table(ashta_rows, repeatRows=1,
                        colWidths=[12*mm, 27*mm, 15*mm, 15*mm, 15*mm, 17*mm, 17*mm, 15*mm, 15*mm, 13*mm])
    ashta_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 6.5),
        ("PADDING", (0,0), (-1,-1), 3),
        ("ALIGN", (2,1), (-1,-1), "CENTER"),
    ]))
    story.extend([ashta_table, Spacer(1, 10)])
    shodhana = chart.get("ashtakavarga_shodhana_d1", {})
    if shodhana:
        story.append(section_heading("Ashtakavarga Shodhana (SAV)", "section-shodhana", level=1))
        shodhana_rows = [["House", "Sign", "Trikona SAV", "Ekadhipatya SAV"]]
        tri_rows = shodhana.get("trikona_shodhana", {}).get("sarvashtakavarga", {}).get("by_house", [])
        eka_rows = shodhana.get("ekadhipatya_shodhana", {}).get("sarvashtakavarga", {}).get("by_house", [])
        for index, row in enumerate(tri_rows):
            eka_value = eka_rows[index]["bindus"] if index < len(eka_rows) else ""
            shodhana_rows.append([str(row["house"]), row["sign"], str(row["bindus"]), str(eka_value)])
        shodhana_table = Table(shodhana_rows, repeatRows=1, colWidths=[18*mm, 42*mm, 45*mm, 50*mm])
        shodhana_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("PADDING", (0,0), (-1,-1), 4),
            ("ALIGN", (2,1), (-1,-1), "CENTER"),
        ]))
        story.extend([shodhana_table, Spacer(1, 8),
                      Paragraph(escape(shodhana.get("note", "")), styles["Italic"])])
    pinda = chart.get("ashtakavarga_pinda_d1", {})
    if pinda:
        story.append(section_heading("Ashtakavarga Pinda Sadhana", "section-pinda", level=1))
        for variant_key, variant_title in (
            ("prose_reading", "BPHS prose multiplier reading"),
            ("parenthetical_table_reading", "BPHS parenthetical multiplier-table reading"),
        ):
            variant = pinda.get("variants", {}).get(variant_key, {})
            by_planet = variant.get("by_planet", {})
            if not by_planet:
                continue
            pinda_rows = [["Graha", "Rashi Pinda", "Graha Pinda", "Shodhya Pinda"]]
            for graha in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"):
                item = by_planet.get(graha, {})
                pinda_rows.append([graha, str(item.get("rashi_pinda", "")),
                                   str(item.get("graha_pinda", "")),
                                   str(item.get("shodhya_pinda", ""))])
            pinda_table = Table(pinda_rows, repeatRows=1, colWidths=[35*mm, 38*mm, 38*mm, 42*mm])
            pinda_table.setStyle(TableStyle([
                ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
                ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
                ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
                ("FONTSIZE", (0,0), (-1,-1), 8),
                ("PADDING", (0,0), (-1,-1), 4),
                ("ALIGN", (1,1), (-1,-1), "CENTER"),
            ]))
            story.extend([Paragraph(escape(variant_title), styles["Heading3"]),
                          pinda_table, Spacer(1, 6)])
        story.append(Paragraph(escape(pinda.get("note", "")), styles["Italic"]))
        story.append(Spacer(1, 8))
    story.append(section_heading("Kundalini Chakra & Elemental Chemistry", "section-chakra"))
    chakra_rows = [
        ["Chakra", "Traditional focus", "Element / concept"],
        ["Muladhara", "Grounding and stability", "Earth"],
        ["Svadhisthana", "Emotion and adaptability", "Water"],
        ["Manipura", "Will and transformation", "Fire"],
        ["Anahata", "Compassion and relationships", "Air"],
        ["Vishuddha", "Expression and communication", "Ether (Akasha)"],
        ["Ajna", "Observation and discernment", "Mind / light (subtle concept)"],
        ["Sahasrara", "Meaning and spiritual reflection", "Consciousness (subtle concept)"],
    ]
    chakra_table = Table(chakra_rows, repeatRows=1, colWidths=[38*mm, 65*mm, 55*mm])
    chakra_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8), ("PADDING", (0,0), (-1,-1), 5),
    ]))
    chemistry_rows = [
        ["Element / material", "Atomic no.", "Biochemical role (brief)"],
        ["Calcium (Ca)", "20", "Bone mineral and cellular signalling"],
        ["Iron (Fe)", "26", "Haemoglobin oxygen transport"],
        ["Magnesium (Mg)", "12", "Enzyme cofactor; ATP-related processes"],
        ["Sodium (Na) / Potassium (K)", "11 / 19", "Fluid balance and nerve signalling"],
        ["Iodine (I)", "53", "Thyroid hormone synthesis"],
        ["Zinc (Zn)", "30", "Enzyme activity and normal immune function"],
        ["Phosphorus (P) / Carbon (C)", "15 / 6", "ATP, DNA and organic molecules"],
        ["Water (H2O)", "—", "Solvent, transport and temperature regulation"],
    ]
    chemistry_table = Table(chemistry_rows, repeatRows=1, colWidths=[57*mm, 25*mm, 76*mm])
    chemistry_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef8")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")]),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 7.5), ("PADDING", (0,0), (-1,-1), 4),
    ]))
    story.extend([
        chakra_table, Spacer(1, 8),
        Paragraph("Traditional chakra symbolism is a contemplative framework, not a measured anatomical or chemical system. The first five chakras are commonly associated with the five elements; Ajna and Sahasrara are subtle concepts.", styles["Italic"]),
        Spacer(1, 8), Paragraph("Human-body elements and materials", styles["Heading3"]),
        chemistry_table, Spacer(1, 6),
        Paragraph("These biochemical roles are established chemistry and physiology; they are not chemical constituents of chakras. Chakra practices cannot diagnose mineral or iodine deficiency. Clinical testing and qualified medical evaluation are needed for deficiency assessment.", styles["Italic"]),
        Spacer(1, 10),
    ])
    story.extend([Paragraph(escape(ashta["interpretation_note"]), styles["Italic"]),
                  Spacer(1, 8),
                  Paragraph("Note: This report presents traditional Vedic astrology calculations. Interpretations are indicative, not guaranteed predictions.", styles["Italic"])])
    doc.multiBuild(story, onFirstPage=draw_page_chrome, onLaterPages=draw_page_chrome)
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



@app.route("/api/kundli/divisional", methods=["POST"])
def create_divisional_charts():
    """Return Parashari D7 and D10 charts with focused, non-deterministic readings."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Send birth details as a JSON object."}), 400

    required = ("birth_datetime", "latitude", "longitude")
    missing = [field for field in required if data.get(field) is None]
    if missing:
        return jsonify({
            "error": "Missing required birth details.",
            "missing_fields": missing,
        }), 400

    try:
        natal = calculate_chart(
            birth_datetime=data["birth_datetime"],
            latitude=data["latitude"],
            longitude=data["longitude"],
        )
        d7 = build_divisional_chart(natal["ascendant"], natal["planets"], 7, 6)
        d10 = build_divisional_chart(natal["ascendant"], natal["planets"], 10, 8)
        return jsonify({
            "calculation": "Sidereal Lahiri; Parashari D7/D10; whole-sign houses",
            "d7_saptamsha": {
                "chart": d7,
                "analysis": analyze_d7(d7),
            },
            "d10_dashamsha": {
                "chart": d10,
                "analysis": analyze_d10(d10),
            },
            "interpretation_note": (
                "D7 and D10 are traditional supporting charts, not certain predictions. "
                "Read them alongside D1, dashas, skills, choices and real-world circumstances."
            ),
        }), 200
    except ChartInputError as exc:
        return jsonify({"error": str(exc)}), 400
    except (KeyError, TypeError, ValueError):
        app.logger.exception("Divisional chart input or calculation data was invalid")
        return jsonify({"error": "Could not build divisional charts from the supplied birth details."}), 400
    except Exception:
        app.logger.exception("Divisional chart calculation failed")
        return jsonify({"error": "Divisional chart calculation failed. Check server logs."}), 500


@app.route("/api/kundli/vargas", methods=["POST"])
def create_additional_vargas():
    """Return D2, D3 and D12 supporting charts with traditional focus houses."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Send birth details as a JSON object."}), 400

    required = ("birth_datetime", "latitude", "longitude")
    missing = [field for field in required if data.get(field) is None]
    if missing:
        return jsonify({
            "error": "Missing required birth details.",
            "missing_fields": missing,
        }), 400

    try:
        natal = calculate_chart(
            birth_datetime=data["birth_datetime"],
            latitude=data["latitude"],
            longitude=data["longitude"],
        )
        definitions = (
            ("d2_hora", 2, analyze_d2),
            ("d3_drekkana", 3, analyze_d3),
            ("d12_dwadashamsha", 12, analyze_d12),
        )
        reports = {}
        for key, division, analyzer in definitions:
            chart = build_special_divisional_chart(
                natal["ascendant"], natal["planets"], division
            )
            reports[key] = {"chart": chart, "analysis": analyzer(chart)}
        return jsonify({
            "calculation": "Sidereal Lahiri; Parashari D2/D3/D12; whole-sign houses",
            "vargas": reports,
            "interpretation_note": (
                "D2, D3 and D12 are traditional supporting charts, not certain predictions. "
                "Read them alongside D1, dashas and real-world circumstances."
            ),
        }), 200
    except ChartInputError as exc:
        return jsonify({"error": str(exc)}), 400
    except (KeyError, TypeError, ValueError):
        app.logger.exception("Additional varga input or calculation data was invalid")
        return jsonify({"error": "Could not build additional varga charts from the supplied birth details."}), 400
    except Exception:
        app.logger.exception("Additional varga chart calculation failed")
        return jsonify({"error": "Additional varga calculation failed. Check server logs."}), 500


def _csrf_valid():
    supplied = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf_token", "")
    return bool(supplied and expected and secrets.compare_digest(supplied, expected))


def _require_csrf():
    if not _csrf_valid():
        return jsonify({"error": "Your session security token expired. Refresh the page and try again."}), 400
    return None


def _current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    try:
        user = db.session.get(User, int(user_id))
        if not user:
            session.clear()
            return None
        saved_hash = session.get("password_hash")
        if not saved_hash or not hmac.compare_digest(str(saved_hash), str(user.password_hash)):
            session.clear()
            return None
        return user
    except (TypeError, ValueError):
        session.clear()
        return None


@app.route("/api/auth/csrf")
def auth_csrf():
    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_urlsafe(32)
    return jsonify({"csrf_token": session["csrf_token"]})


@app.route("/api/auth/me")
def auth_me():
    user = _current_user()
    if not user:
        return jsonify({"user": None})
    return jsonify({"user": {"id": user.id, "email": user.email,
                             "display_name": user.display_name}})


@app.route("/api/auth/register", methods=["POST"])
def auth_register():
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    display_name = str(data.get("display_name", "")).strip()[:100]
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
        return jsonify({"error": "Enter a valid email address."}), 400
    if len(password) < 10 or len(password) > 128:
        return jsonify({"error": "Password must be between 10 and 128 characters."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists. Please login."}), 409
    user = User(email=email, display_name=display_name,
                password_hash=generate_password_hash(password))
    try:
        db.session.add(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Account registration failed")
        return jsonify({"error": "Could not create account. Please try again."}), 500
    session.clear()
    session["user_id"] = user.id
    session["password_hash"] = user.password_hash
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return jsonify({"user": {"id": user.id, "email": user.email,
                             "display_name": user.display_name},
                    "csrf_token": session["csrf_token"]}), 201


def _login_fingerprint(email):
    # HMAC avoids storing raw email addresses or IPs in the throttle table.
    identity = f"{email}|{request.remote_addr or 'unknown'}".encode("utf-8")
    secret = str(app.config["SECRET_KEY"]).encode("utf-8")
    return hmac.new(secret, identity, hashlib.sha256).hexdigest()


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    fingerprint = _login_fingerprint(email)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    window_start = now - timedelta(minutes=15)

    # Prune expired failures globally so old email/IP pairs do not accumulate forever.
    LoginFailure.query.filter(
        LoginFailure.attempted_at < window_start,
    ).delete(synchronize_session=False)
    recent_failures = LoginFailure.query.filter(
        LoginFailure.fingerprint == fingerprint,
        LoginFailure.attempted_at >= window_start,
    ).count()
    if recent_failures >= 5:
        db.session.commit()
        return jsonify({"error": "Too many failed login attempts. Try again in 15 minutes."}), 429

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        db.session.add(LoginFailure(fingerprint=fingerprint, attempted_at=now))
        db.session.commit()
        return jsonify({"error": "Email or password is incorrect."}), 401

    LoginFailure.query.filter_by(fingerprint=fingerprint).delete(synchronize_session=False)
    db.session.commit()
    session.clear()
    session["user_id"] = user.id
    session["password_hash"] = user.password_hash
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return jsonify({"user": {"id": user.id, "email": user.email,
                             "display_name": user.display_name},
                    "csrf_token": session["csrf_token"]})


def _password_reset_fingerprint(email):
    identity = f"{email}|{request.remote_addr or 'unknown'}".encode("utf-8")
    secret = str(app.config["SECRET_KEY"]).encode("utf-8")
    return hmac.new(secret, identity, hashlib.sha256).hexdigest()


def _send_password_reset_email(user, raw_token):
    host = os.environ.get("SMTP_HOST", "").strip()
    sender = os.environ.get("SMTP_FROM_EMAIL", "").strip()
    base_url = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if not host or not sender or not base_url:
        app.logger.warning("Password reset email is not configured; no email sent.")
        return False
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
        reset_url = f"{base_url}/?reset_token={raw_token}"
        message = EmailMessage()
        message["Subject"] = "Reset your Kundali Maker password"
        message["From"] = sender
        message["To"] = user.email
        message.set_content(
            "A password reset was requested for your Kundali Maker account.\n\n"
            f"Use this one-time link within 30 minutes: {reset_url}\n\n"
            "If you did not request this, you can ignore this email."
        )
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.ehlo()
            if os.environ.get("SMTP_USE_TLS", "true").strip().lower() not in {"0", "false", "no"}:
                smtp.starttls()
                smtp.ehlo()
            username = os.environ.get("SMTP_USERNAME", "")
            password = os.environ.get("SMTP_PASSWORD", "")
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
        return True
    except Exception:
        app.logger.exception("Password reset email delivery failed")
        return False


@app.route("/api/auth/password-reset/request", methods=["POST"])
def request_password_reset():
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    generic = {"message": "If an account exists and email delivery is configured, a reset link will arrive shortly."}
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return jsonify(generic), 200
    user = User.query.filter_by(email=email).first()
    if user:
        fingerprint = _password_reset_fingerprint(email)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        hour_ago = now - timedelta(hours=1)
        PasswordResetToken.query.filter(
            PasswordResetToken.expires_at < now - timedelta(days=1)
        ).delete(synchronize_session=False)
        recent_requests = PasswordResetToken.query.filter(
            PasswordResetToken.request_fingerprint == fingerprint,
            PasswordResetToken.created_at >= hour_ago,
        ).count()
        if recent_requests < 3:
            raw_token = secrets.token_urlsafe(48)
            token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            reset_record = PasswordResetToken(
                user_id=user.id, token_hash=token_hash,
                request_fingerprint=fingerprint,
                created_at=now, expires_at=now + timedelta(minutes=30),
            )
            db.session.add(reset_record)
            db.session.commit()
            # Keep the hashed attempt record even if SMTP is unavailable so
            # failed deliveries are still covered by the hourly rate limit.
            delivered = _send_password_reset_email(user, raw_token)
            if delivered:
                PasswordResetToken.query.filter(
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.id != reset_record.id,
                    PasswordResetToken.used_at.is_(None),
                ).update({"used_at": now}, synchronize_session=False)
                db.session.commit()
    return jsonify(generic), 200


@app.route("/api/auth/password-reset/complete", methods=["POST"])
def complete_password_reset():
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or {}
    raw_token = str(data.get("token", ""))
    new_password = str(data.get("new_password", ""))
    if len(new_password) < 10 or len(new_password) > 128:
        return jsonify({"error": "Password must be between 10 and 128 characters."}), 400
    if not raw_token or len(raw_token) > 256:
        return jsonify({"error": "This password reset link is invalid or expired."}), 400
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    reset_record = PasswordResetToken.query.filter_by(token_hash=token_hash).with_for_update().first()
    if not reset_record or reset_record.used_at is not None or reset_record.expires_at <= now:
        return jsonify({"error": "This password reset link is invalid or expired."}), 400
    user = db.session.get(User, reset_record.user_id)
    if not user:
        return jsonify({"error": "This password reset link is invalid or expired."}), 400
    user.password_hash = generate_password_hash(new_password)
    reset_record.used_at = now
    PasswordResetToken.query.filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.id != reset_record.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now}, synchronize_session=False)
    LoginFailure.query.delete(synchronize_session=False)
    db.session.commit()
    session.clear()
    return jsonify({"ok": True, "message": "Password updated. Please login again."}), 200


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    session.clear()
    return jsonify({"ok": True})


@app.route("/api/kundlis", methods=["GET", "POST"])
def saved_kundlis():
    user = _current_user()
    if not user:
        return jsonify({"error": "Please login to access your saved Kundlis."}), 401
    if request.method == "GET":
        rows = (SavedKundli.query.filter_by(user_id=user.id)
                .order_by(SavedKundli.created_at.desc()).limit(100).all())
        return jsonify({"kundlis": [{
            "id": row.id, "title": row.title, "birth_place": row.birth_place,
            "birth_datetime": row.birth_datetime,
            "created_at": row.created_at.isoformat()
        } for row in rows]})
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or {}
    chart = data.get("chart")
    if not isinstance(chart, dict):
        return jsonify({"error": "A calculated chart is required to save a Kundli."}), 400
    if len(json.dumps(chart, separators=(",", ":"))) > 1_000_000:
        return jsonify({"error": "Chart data is too large to save."}), 413
    try:
        latitude, longitude = float(data.get("latitude")), float(data.get("longitude"))
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError()
    except (TypeError, ValueError):
        return jsonify({"error": "Valid birth coordinates are required."}), 400
    birth_datetime = str(data.get("birth_datetime", "")).strip()
    if not birth_datetime or len(birth_datetime) > 64:
        return jsonify({"error": "Birth date and time are required."}), 400
    try:
        parsed_birth_datetime = datetime.fromisoformat(birth_datetime.replace("Z", "+00:00"))
        if parsed_birth_datetime.tzinfo is None or parsed_birth_datetime.utcoffset() is None:
            raise ValueError("timezone offset is required")
    except ValueError:
        return jsonify({"error": "Birth date and time must be valid ISO-8601 with a timezone offset."}), 400
    title = str(data.get("title") or "My Kundli").strip()[:140] or "My Kundli"
    birth_place = str(data.get("birth_place") or "").strip()[:180]
    record = SavedKundli(
        user_id=user.id, title=title, birth_datetime=birth_datetime,
        birth_place=birth_place, latitude=latitude, longitude=longitude,
        chart_json=chart
    )
    try:
        db.session.add(record)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Saving Kundli failed for user_id=%s", user.id)
        return jsonify({"error": "Could not save Kundli. Please try again."}), 500
    return jsonify({"id": record.id, "title": record.title}), 201


@app.route("/api/kundlis/<int:kundli_id>")
def get_saved_kundli(kundli_id):
    user = _current_user()
    if not user:
        return jsonify({"error": "Please login to access saved Kundlis."}), 401
    record = SavedKundli.query.filter_by(id=kundli_id, user_id=user.id).first()
    if not record:
        return jsonify({"error": "Kundli not found."}), 404
    return jsonify({
        "id": record.id, "title": record.title, "birth_datetime": record.birth_datetime,
        "birth_place": record.birth_place, "latitude": record.latitude,
        "longitude": record.longitude, "chart": record.chart_json
    })


@app.route("/api/kundlis/<int:kundli_id>/delete", methods=["POST"])
def delete_saved_kundli(kundli_id):
    user = _current_user()
    if not user:
        return jsonify({"error": "Please login to manage saved Kundlis."}), 401
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    record = SavedKundli.query.filter_by(id=kundli_id, user_id=user.id).first()
    if not record:
        return jsonify({"error": "Kundli not found."}), 404
    db.session.delete(record)
    db.session.commit()
    return jsonify({"ok": True})


# ==== RUN ====
if __name__ == "__main__":
    app.run(debug=True, port=5002)