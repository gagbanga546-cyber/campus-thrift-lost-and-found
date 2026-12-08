"""Campus Thrift web interface.   Run with:  streamlit run streamlit_app.py

Presentation layer only: every action goes through CampusController (the Facade), which returns
plain dicts. Services, domain classes and the database are not touched from here.
"""
import base64
import html
import io
from pathlib import Path

import streamlit as st

from campus_thrift import config
from campus_thrift.controller import CampusController
from campus_thrift.demo_data import seed_demo
from campus_thrift.domain.enums import Category
from campus_thrift.domain.errors import ValidationError
from campus_thrift.repositories.database import Database

try:
    from PIL import Image          # installed together with Streamlit
except ImportError:                # pragma: no cover
    Image = None

st.set_page_config(page_title="Campus Thrift", page_icon="🎓", layout="wide",
                   initial_sidebar_state="collapsed")

CATEGORIES = [c.value for c in Category]
TYPE_LABEL = {"LOST": "Lost", "FOUND": "Found", "SECONDHAND": "For sale"}
STATUS_CLASS = {"Open": "good", "Available": "good", "Accepted": "good", "Active": "good",
                "Pending": "warn", "Reserved": "warn",
                "Claimed": "done", "Sold": "done", "Completed": "done",
                "Rejected": "bad", "Deactivated": "bad",
                "Closed": "muted", "Removed": "muted", "Cancelled": "muted"}
# Accept the setting written as one domain ("sfbu.edu") or as a list ("sfbu.edu", "student.sfbu.edu").
_DOMAIN_SETTING = getattr(config, "CAMPUS_EMAIL_DOMAIN", None) or getattr(config, "CAMPUS_EMAIL_DOMAINS", "sfbu.edu")
DOMAIN_LIST = [_DOMAIN_SETTING] if isinstance(_DOMAIN_SETTING, str) else list(_DOMAIN_SETTING)
DOMAINS = " or ".join("@" + d for d in DOMAIN_LIST)

# Item photos are saved as files next to this script: item_photos/<item_id>.jpg
PHOTO_DIR = Path(__file__).resolve().parent / "item_photos"
PHOTO_TYPES = ["png", "jpg", "jpeg", "webp"]
MAX_PHOTO_MB = 8

# ---------------------------------------------------------------------------
# COLOURS: soft school blue and gold. Change these lines to re-colour the app
# (keep primaryColor in .streamlit/config.toml the same as BLUE).
# ---------------------------------------------------------------------------
NAVY = "#1B2B45"         # headings and main text
BLUE = "#3B6FB6"         # links, focus, prices
BABY = "#E3F0FC"         # baby blue surfaces
BABY_2 = "#CFE3F8"       # baby blue borders and hovers
GOLD = "#F2C14E"         # soft gold: main buttons and highlights
GOLD_SOFT = "#FFF4D1"    # butter yellow surfaces
GOLD_TEXT = "#7A5600"    # readable text on butter yellow
PAGE = "#F7FAFD"         # page background
LINE = "#E3EAF3"         # card borders
MUTED = "#5B6B82"        # secondary text

# Small line icons (inline SVG, drawn with the current text colour).
_SVG = ('<svg viewBox="0 0 24 24" width="{s}" height="{s}" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{p}</svg>')
ICON_PATHS = {
    "Electronics": '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18h2"/>',
    "Textbooks": '<path d="M4 19.5V5a2 2 0 0 1 2-2h14v16H6a2 2 0 0 0-2 2z"/><path d="M8 7h8M8 11h6"/>',
    "Clothing": '<path d="M8 3 3 6l2 5 3-1v11h8V10l3 1 2-5-5-3a4 4 0 0 1-8 0z"/>',
    "ID and cards": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="12" r="2"/><path d="M14 10h4M14 14h4"/>',
    "Keys": '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l3 3M15 8l2 2"/>',
    "Bags and bottles": '<path d="M6 8h12l-1 13H7L6 8z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    "Furniture": '<path d="M4 11V8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v3"/><path d="M2 11h20v6H2z"/><path d="M5 17v3M19 17v3"/>',
    "Other": '<path d="m3 7 9-4 9 4-9 4-9-4z"/><path d="M3 7v10l9 4 9-4V7"/><path d="M12 11v10"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "spark": '<path d="M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/>',
    "swap": '<path d="M7 7h12l-3-3M17 17H5l3 3"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10 21h4"/>',
    "pin": '<path d="M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    "lost": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5M9 9.5a2 2 0 1 1 2.5 2c-.5.2-.5.8-.5 1.2M11 15h.01"/>',
    "found": '<path d="m3 7 9-4 9 4-9 4-9-4z"/><path d="M3 7v10l9 4 9-4V7"/><path d="m9 15 2 2 4-4"/>',
    "tag": '<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9-9-9z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "inbox": '<path d="M3 13h5l2 3h4l2-3h5"/><path d="M5 5h14l2 8v6H3v-6z"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-8M22 20H2"/>',
}


def icon(name, size=20):
    return _SVG.format(s=size, p=ICON_PATHS.get(name, ICON_PATHS["Other"]))


CSS_BODY = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=Inter:wght@400;500;600&display=swap');

html, body, .stApp, [data-testid="stMarkdownContainer"], input, textarea, button, select {font-family: 'Inter', system-ui, sans-serif;}
h1, h2, h3, .ct-h {font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important; letter-spacing: -0.01em;}
#MainMenu, footer, .stDeployButton, [data-testid="stToolbar"], [data-testid="stSidebarCollapsedControl"] {display: none !important;}
header[data-testid="stHeader"] {background: transparent; height: 0;}
.stApp {background: var(--page); color: var(--navy);}
.block-container {padding-top: 1.2rem; padding-bottom: 4rem; max-width: 1200px;}

/* ---------- top navigation ---------- */
.st-key-topnav {background: rgba(255,255,255,.92); border: 1px solid var(--line); border-radius: 18px;
  padding: .55rem .8rem; box-shadow: 0 4px 18px rgba(27,43,69,.06); margin-bottom: 1.4rem;}
.st-key-topnav [data-testid="stHorizontalBlock"] {align-items: center;}
.ct-brand {display: flex; align-items: center; gap: .6rem; font-family: 'Plus Jakarta Sans', sans-serif;
  font-weight: 800; font-size: 1.12rem; color: var(--navy);}
.ct-logo {width: 36px; height: 36px; border-radius: 11px; background: linear-gradient(135deg, var(--baby-2), var(--gold-soft));
  color: var(--blue); display: flex; align-items: center; justify-content: center;}
.ct-brand small {display: block; font-family: 'Inter', sans-serif; font-weight: 500; font-size: .72rem; color: var(--muted);}
.st-key-topnav .stButton button {border: none !important; background: transparent !important; box-shadow: none !important;
  color: var(--muted) !important; font-weight: 600; border-radius: 12px; min-height: 2.4rem;}
.st-key-topnav .stButton button p {color: var(--muted) !important; font-weight: 600;}
.st-key-topnav .stButton button:hover {background: var(--baby) !important;}
.st-key-topnav .stButton button:hover p {color: var(--navy) !important;}
.st-key-topnav button[data-testid^="stBaseButton-primary"] {background: var(--baby) !important;}
.st-key-topnav button[data-testid^="stBaseButton-primary"] p {color: var(--blue) !important;}
.st-key-topnav [data-testid="stPopover"] button {border: 1px solid var(--line) !important; background: #fff !important;
  border-radius: 999px; color: var(--navy) !important;}

/* ---------- page heading ---------- */
.ct-pagehead {display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; margin: .4rem 0 1.2rem 0;}
.ct-pagehead h2 {font-size: 1.75rem; margin: 0; color: var(--navy); padding: 0;}
.ct-pagehead p {margin: .25rem 0 0 0; color: var(--muted); font-size: .98rem;}
.ct-section {font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 700; font-size: 1.08rem; color: var(--navy);
  margin: 1.8rem 0 .8rem 0; display: flex; align-items: center; justify-content: space-between;}
.ct-section span {font-family: 'Inter', sans-serif; font-weight: 500; font-size: .85rem; color: var(--muted);}

/* ---------- hero (home and landing) ---------- */
.ct-hero {background: linear-gradient(120deg, var(--baby) 0%, #F3F8FE 55%, var(--gold-soft) 100%);
  border: 1px solid var(--baby-2); border-radius: 24px; padding: 2.2rem 2.4rem; position: relative; overflow: hidden;}
.ct-hero::after {content: ""; position: absolute; right: -70px; top: -70px; width: 260px; height: 260px; border-radius: 50%;
  background: radial-gradient(circle, rgba(242,193,78,.35), rgba(242,193,78,0) 70%);}
.ct-hero > * {position: relative; z-index: 1;}
.ct-eyebrow {display: inline-flex; align-items: center; gap: .4rem; background: #fff; border: 1px solid var(--baby-2);
  color: var(--blue); font-size: .78rem; font-weight: 600; padding: .25rem .7rem; border-radius: 999px; margin-bottom: .9rem;}
.ct-hero h1 {font-size: 2.35rem; line-height: 1.15; color: var(--navy); margin: 0 0 .6rem 0; padding: 0;}
.ct-hero h1 em {font-style: normal; color: var(--blue);}
.ct-hero p.lead {color: #3E4E66; font-size: 1.05rem; margin: 0; max-width: 560px;}
.ct-features {display: grid; gap: .8rem; margin-top: 1.6rem;}
.ct-feature {display: flex; gap: .8rem; align-items: flex-start;}
.ct-feature .ic {width: 38px; height: 38px; border-radius: 12px; background: #fff; border: 1px solid var(--baby-2);
  color: var(--blue); display: flex; align-items: center; justify-content: center; flex: none;}
.ct-feature b {display: block; color: var(--navy); font-size: .95rem;}
.ct-feature span {color: var(--muted); font-size: .88rem;}

/* ---------- auth card ---------- */
.st-key-authcard {background: #fff; border: 1px solid var(--line); border-radius: 22px; padding: 1.6rem 1.6rem 1.2rem 1.6rem;
  box-shadow: 0 10px 30px rgba(27,43,69,.07);}
.ct-authhead h3 {margin: 0; font-size: 1.35rem; color: var(--navy); padding: 0;}
.ct-authhead p {margin: .2rem 0 1rem 0; color: var(--muted); font-size: .92rem;}
.ct-demo {background: var(--page); border: 1px dashed var(--baby-2); border-radius: 12px; padding: .6rem .8rem;
  font-size: .82rem; color: var(--muted); margin-top: .8rem;}
.ct-demo code {background: var(--baby) !important; color: var(--navy) !important; border-radius: 6px; padding: .05rem .35rem;}
.ct-mail {border: 1px solid var(--baby-2); border-radius: 16px; overflow: hidden; margin: .4rem 0 1rem 0;}
.ct-mail .top {background: var(--baby); padding: .6rem .9rem; font-size: .8rem; color: var(--muted); display: flex; gap: .5rem; align-items: center;}
.ct-mail .top b {color: var(--navy);}
.ct-mail .body {padding: .9rem; background: #fff; font-size: .9rem; color: var(--navy);}
.ct-code {font-family: 'Plus Jakarta Sans', sans-serif; font-size: 2rem; font-weight: 800; letter-spacing: .35em;
  color: var(--navy); background: var(--gold-soft); border-radius: 12px; padding: .4rem .2rem .4rem .7rem; display: inline-block; margin: .5rem 0;}
.ct-mail small {color: var(--muted);}

/* ---------- stat cards ---------- */
.ct-stats {display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-top: 1.4rem;}
.ct-stat {background: #fff; border: 1px solid var(--line); border-radius: 18px; padding: 1rem 1.1rem;}
.ct-stat .lbl {font-size: .82rem; color: var(--muted); font-weight: 500;}
.ct-stat .num {font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.9rem; font-weight: 800; color: var(--navy); line-height: 1.2;}
.ct-stat .dot {display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: .4rem;}

/* ---------- item and request cards ---------- */
div[class*="st-key-card_"], div[class*="st-key-panel_"] {background: #fff; border: 1px solid var(--line); border-radius: 18px;
  padding: .9rem .95rem 1.1rem .95rem; box-shadow: 0 1px 2px rgba(27,43,69,.04); transition: box-shadow .15s ease, transform .15s ease, border-color .15s ease;}
div[class*="st-key-card_"]:hover {box-shadow: 0 10px 26px rgba(27,43,69,.09); transform: translateY(-2px); border-color: var(--baby-2);}
div[class*="st-key-panel_"] {padding: 1.2rem 1.3rem;}
.ct-thumb {height: 150px; border-radius: 13px; display: flex; align-items: center; justify-content: center; position: relative; margin-bottom: .8rem;}
.ct-thumb.has-photo {height: 200px; background-size: cover; background-position: center; background-color: #EEF1F5;}
.ct-thumb.has-photo .tchip .badge {box-shadow: 0 1px 4px rgba(27,43,69,.18);}
.ct-thumb .tchip {position: absolute; left: .6rem; top: .6rem;}
.th-lost {background: #FDEDF0; color: #C2415D;}
.th-found {background: #E6F6EF; color: #2E8B63;}
.th-secondhand {background: var(--baby); color: var(--blue);}
.ct-title {font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.03rem; font-weight: 700; color: var(--navy); margin: 0 0 .25rem 0;}
.ct-meta {color: var(--muted); font-size: .83rem; display: flex; flex-wrap: wrap; gap: .25rem .8rem; align-items: center;}
.ct-meta span {display: inline-flex; align-items: center; gap: .25rem;}
.ct-desc {color: #4A5A72; font-size: .88rem; margin-top: .5rem; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 2.6em;}
.ct-foot {display: flex; justify-content: space-between; align-items: center; margin-top: .7rem; gap: .5rem;}
.ct-price {font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 800; color: var(--navy); font-size: 1.1rem;}
.ct-price small {font-family: 'Inter', sans-serif; font-weight: 500; color: var(--muted); font-size: .8rem;}
.ct-badges {display: flex; flex-wrap: wrap; gap: .35rem; margin-top: .55rem;}
.badge {display: inline-flex; align-items: center; padding: .16rem .62rem; border-radius: 999px; font-size: .74rem; font-weight: 600; white-space: nowrap;}
.type-lost {background: #fff; color: #C2415D; border: 1px solid #F6C9D3;}
.type-found {background: #fff; color: #2E8B63; border: 1px solid #BFE6D3;}
.type-secondhand {background: #fff; color: var(--blue); border: 1px solid var(--baby-2);}
.type-claim {background: var(--baby); color: var(--blue);}
.type-purchase {background: var(--gold-soft); color: var(--gold-text);}
.cat {background: #F1F4F8; color: #44546B;}
.st-good {background: #E3F6EC; color: #1F7A4D;}
.st-warn {background: var(--gold-soft); color: var(--gold-text);}
.st-done {background: #EEEAFB; color: #5B4BB7;}
.st-bad {background: #FDE7EA; color: #B4233C;}
.st-muted {background: #EEF1F5; color: var(--muted);}
.score {background: var(--gold); color: var(--navy);}

/* request progress */
.ct-steps {display: flex; align-items: center; gap: .45rem; margin: .9rem 0 .5rem 0;}
.ct-step {display: flex; align-items: center; gap: .4rem; font-size: .78rem; color: #94A3B8; white-space: nowrap;}
.ct-step .dot {width: 22px; height: 22px; border-radius: 50%; background: #EEF1F5; color: var(--muted); display: flex;
  align-items: center; justify-content: center; font-weight: 700; font-size: .72rem;}
.ct-step.done .dot {background: #2E8B63; color: #fff;}
.ct-step.current .dot {background: var(--gold); color: var(--navy);}
.ct-step.current {color: var(--navy); font-weight: 700;}
.ct-line {flex: 1; height: 2px; background: #E7ECF2; min-width: 14px;}
.ct-line.done {background: #2E8B63;}
.ct-meet {background: var(--page); border-radius: 12px; padding: .55rem .75rem; font-size: .85rem; color: var(--navy); margin-top: .5rem;}
.ct-proof {border-left: 3px solid var(--baby-2); padding-left: .7rem; color: #4A5A72; font-size: .87rem; margin-top: .55rem;}

/* notifications */
.ct-note {display: flex; gap: .8rem; align-items: flex-start; padding: .85rem 1rem; border-radius: 14px; background: #fff;
  border: 1px solid var(--line); margin-bottom: .55rem;}
.ct-note .ic {width: 34px; height: 34px; border-radius: 10px; background: #F1F4F8; color: var(--muted); display: flex;
  align-items: center; justify-content: center; flex: none;}
.ct-note.unread {border-color: var(--baby-2); background: #FAFCFF;}
.ct-note.unread .ic {background: var(--gold-soft); color: var(--gold-text);}
.ct-note .msg {color: var(--navy); font-size: .92rem;}
.ct-note small {color: #94A3B8; font-size: .78rem;}
.ct-new {background: var(--gold); color: var(--navy); font-size: .68rem; font-weight: 700; border-radius: 999px; padding: .05rem .45rem; margin-left: .4rem;}

/* empty states and steps */
.ct-empty {text-align: center; padding: 2.4rem 1rem; border: 1.5px dashed var(--baby-2); border-radius: 18px; color: var(--muted); background: #fff;}
.ct-empty .ic {width: 52px; height: 52px; border-radius: 16px; background: var(--baby); color: var(--blue); display: inline-flex;
  align-items: center; justify-content: center; margin-bottom: .6rem;}
.ct-empty b {display: block; color: var(--navy); font-size: 1rem; margin-bottom: .2rem;}
.ct-how {display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-top: 2.2rem;}
.ct-how .step {background: #fff; border: 1px solid var(--line); border-radius: 18px; padding: 1.1rem 1.2rem;}
.ct-how .num {display: inline-flex; width: 30px; height: 30px; border-radius: 10px; background: var(--gold-soft); color: var(--gold-text);
  align-items: center; justify-content: center; font-weight: 800; margin-bottom: .55rem; font-family: 'Plus Jakarta Sans', sans-serif;}
.ct-how b {display: block; color: var(--navy); margin-bottom: .2rem; font-family: 'Plus Jakarta Sans', sans-serif;}
.ct-how span.t {color: var(--muted); font-size: .9rem;}

/* admin bars and user rows */
.ct-bars {background: #fff; border: 1px solid var(--line); border-radius: 18px; padding: 1rem 1.2rem;}
.ct-bar {display: flex; align-items: center; gap: .8rem; margin: .5rem 0;}
.ct-bar .lbl {width: 80px; font-weight: 600; color: var(--navy); font-size: .9rem;}
.ct-bar .track {flex: 1; background: #EEF1F5; border-radius: 999px; height: 12px; overflow: hidden;}
.ct-bar .fill {height: 100%; border-radius: 999px;}
.ct-avatar {width: 40px; height: 40px; border-radius: 50%; background: var(--baby); color: var(--blue); display: flex;
  align-items: center; justify-content: center; font-weight: 800; flex: none; font-family: 'Plus Jakarta Sans', sans-serif;}
.ct-who {display: flex; align-items: center; gap: .75rem;}
.ct-who b {color: var(--navy);}
.ct-who span {color: var(--muted); font-size: .85rem;}
div[class*="st-key-card_user_"] {padding: .8rem 1rem;}
div[class*="st-key-card_user_"]:hover {transform: none;}

/* ---------- widgets ---------- */
.stButton button, [data-testid="stFormSubmitButton"] button, [data-testid="stDownloadButton"] button {border-radius: 12px; font-weight: 600; min-height: 2.5rem;}
button[data-testid^="stBaseButton-primary"] {background: var(--gold) !important; border: 1px solid var(--gold) !important; color: var(--navy) !important;}
button[data-testid^="stBaseButton-primary"]:hover {background: #E8B23A !important; border-color: #E8B23A !important;}
button[data-testid^="stBaseButton-primary"] p {color: var(--navy) !important; font-weight: 700;}
[data-testid="stMain"] button[data-testid^="stBaseButton-secondary"] {background: #fff !important; color: var(--navy) !important; border: 1px solid var(--line) !important;}
[data-testid="stMain"] button[data-testid^="stBaseButton-secondary"]:hover {border-color: var(--baby-2) !important; background: var(--baby) !important;}
[data-testid="stMain"] button[data-testid^="stBaseButton-secondary"] p {color: var(--navy) !important;}
.st-key-quick .stButton button {min-height: 3.4rem; justify-content: flex-start; padding-left: 1.1rem;}
.st-key-cats .stButton button {border-radius: 999px !important; min-height: 2.3rem;}

[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] * {color: var(--navy) !important; font-weight: 500;}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {color: var(--muted) !important;}
[data-testid="stMain"] input, [data-testid="stMain"] textarea {background-color: #fff !important; color: var(--navy) !important; -webkit-text-fill-color: var(--navy) !important;}
[data-testid="stMain"] input::placeholder, [data-testid="stMain"] textarea::placeholder {color: #9AA8BB !important; -webkit-text-fill-color: #9AA8BB !important;}
[data-testid="stMain"] [data-baseweb="input"], [data-testid="stMain"] [data-baseweb="textarea"], [data-testid="stMain"] [data-baseweb="base-input"] {background-color: #fff !important; border-radius: 12px !important;}
[data-testid="stMain"] [data-baseweb="input"], [data-testid="stMain"] [data-baseweb="textarea"] {border: 1px solid var(--line) !important;}
[data-testid="stMain"] [data-baseweb="select"] > div {background-color: #fff !important; border-radius: 12px !important; border-color: var(--line) !important;}
[data-testid="stMain"] [data-baseweb="select"] * {color: var(--navy) !important;}
[data-testid="stMain"] [data-baseweb="input"] button {background-color: #fff !important;}
[data-testid="stMain"] [data-baseweb="input"] svg {fill: var(--muted) !important;}
[data-testid="stExpander"] {border: 1px solid var(--line) !important; border-radius: 12px !important; background: #fff;}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {color: var(--navy) !important; font-weight: 600;}
[data-testid="stMain"] [data-testid="stRadio"] label, [data-testid="stMain"] [data-testid="stRadio"] label * {color: var(--navy) !important;}
[role="tab"], [role="tab"] * {color: var(--muted) !important; font-weight: 600;}
[role="tab"][aria-selected="true"], [role="tab"][aria-selected="true"] * {color: var(--blue) !important;}
[data-baseweb="tab-highlight"], .react-aria-SelectionIndicator {background-color: var(--gold) !important; height: 3px !important;}
[data-baseweb="tab-border"] {background-color: var(--line) !important;}

/* segmented choice (Post page, reports) */
.st-key-seg [role="radiogroup"] {gap: .5rem; background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: .35rem; display: inline-flex; flex-wrap: wrap;}
.st-key-seg [role="radiogroup"] label {border-radius: 10px; padding: .35rem .9rem; margin: 0 !important;}
.st-key-seg [role="radiogroup"] label:has(input:checked) {background: var(--baby);}
.st-key-seg [role="radiogroup"] label:has(input:checked) * {color: var(--blue) !important; font-weight: 700;}
.st-key-seg [role="radiogroup"] label > div:first-child {display: none;}
[data-testid="stMain"] :not(pre) > code {background: var(--baby) !important; color: var(--navy) !important;}

/* green "Claim sent / Request sent" button */
[data-testid="stMain"] div[class*="st-key-sent_"] button,
[data-testid="stMain"] div[class*="st-key-sent_"] button:disabled {background: #E3F6EC !important; border: 1px solid #9FD9BC !important;
  color: #1F7A4D !important; opacity: 1 !important; cursor: default !important;}
[data-testid="stMain"] div[class*="st-key-sent_"] button p {color: #1F7A4D !important; font-weight: 700;}
"""

ROOT_VARS = (f":root {{--navy: {NAVY}; --blue: {BLUE}; --baby: {BABY}; --baby-2: {BABY_2}; --gold: {GOLD}; "
             f"--gold-soft: {GOLD_SOFT}; --gold-text: {GOLD_TEXT}; --page: {PAGE}; --line: {LINE}; --muted: {MUTED};}}")
CSS = f"<style>{ROOT_VARS}{CSS_BODY}</style>"


# ------------------------------------------------------------------ plumbing
@st.cache_resource
def get_database():
    """One database shared by every browser session. Demo data is loaded the first time."""
    db = Database(config.DB_PATH)
    seed_demo(CampusController(db))
    return db


def controller():
    if "ctrl" not in st.session_state:          # one controller (= one login) per browser session
        st.session_state.ctrl = CampusController(get_database())
    return st.session_state.ctrl


def attempt(action, success=None):
    """Run a controller call; show the friendly rule message when something is not allowed."""
    try:
        result = action()
        if success:
            st.session_state["flash"] = success      # shown as a toast, even after st.rerun()
        return result
    except ValidationError as error:
        st.error(str(error))
        return None


def go(page):
    st.session_state["page"] = page


def go_post(kind):
    st.session_state["post_kind"] = kind
    st.session_state["page"] = "Post"


def go_category(category):
    """Open Browse already filtered to one category."""
    st.session_state.update(flt_category=category, flt_keyword="", flt_location="", flt_type="All")
    st.session_state["page"] = "Browse"


def esc(value):
    return html.escape(str(value))


def badge(text, css):
    return f'<span class="badge {css}">{esc(text)}</span>'


def status_badge(status):
    return badge(status, "st-" + STATUS_CLASS.get(status, "muted"))


def md(markup):
    st.markdown(markup, unsafe_allow_html=True)


def page_head(title, subtitle=""):
    md(f'<div class="ct-pagehead"><div><h2>{esc(title)}</h2><p>{esc(subtitle)}</p></div></div>')


def section(text, aside=""):
    md(f'<div class="ct-section">{esc(text)}<span>{esc(aside)}</span></div>')


def empty(title, message, icon_name="search"):
    md(f'<div class="ct-empty"><div class="ic">{icon(icon_name, 26)}</div><b>{esc(title)}</b>{esc(message)}</div>')


def initials(name):
    parts = [p for p in name.split() if p]
    return "".join(p[0] for p in parts[:2]).upper() or "?"


def nice_date(value):
    text = str(value or "")
    return text[:16].replace("T", " ") if "T" in text else text


def stepper(status):
    """Progress tracker for a request: Pending -> Accepted -> Completed."""
    if status in ("Rejected", "Cancelled"):
        return ""
    steps = ["Pending", "Accepted", "Completed"]
    here = steps.index(status)
    parts = []
    for number, step in enumerate(steps):
        state = "done" if number < here or status == "Completed" else ("current" if number == here else "todo")
        mark = "✓" if state == "done" else str(number + 1)
        parts.append(f'<div class="ct-step {state}"><span class="dot">{mark}</span>{step}</div>')
        if number < len(steps) - 1:
            parts.append(f'<div class="ct-line {"done" if number < here or status == "Completed" else ""}"></div>')
    return f'<div class="ct-steps">{"".join(parts)}</div>'


# ------------------------------------------------------------------ cards
# ------------------------------------------------------------------ photos
def save_photo(item_id, upload):
    """Shrink the uploaded picture and save it as item_photos/<item_id>.jpg. Returns True if saved."""
    if upload is None:
        return False
    if Image is None:
        st.warning("Photos need the Pillow package (pip install pillow). The post was saved without a photo.")
        return False
    if upload.size > MAX_PHOTO_MB * 1024 * 1024:
        st.warning(f"That photo is larger than {MAX_PHOTO_MB} MB, so the post was saved without it.")
        return False
    try:
        picture = Image.open(upload)
        picture = picture.convert("RGB")
        picture.thumbnail((900, 900))
        PHOTO_DIR.mkdir(exist_ok=True)
        picture.save(PHOTO_DIR / f"{item_id}.jpg", "JPEG", quality=82, optimize=True)
        return True
    except Exception:          # unreadable or unsupported image
        st.warning("We couldn't read that photo, so the post was saved without it.")
        return False


@st.cache_data(show_spinner=False)
def _photo_uri(path_text, modified):
    data = Path(path_text).read_bytes()
    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


def photo_uri(item_id):
    path = PHOTO_DIR / f"{item_id}.jpg"
    return _photo_uri(str(path), path.stat().st_mtime) if path.exists() else None


def photo_field():
    return st.file_uploader("Photo (optional)", type=PHOTO_TYPES,
                            help="Tip: cover names or ID numbers before uploading.")


def item_html(item):
    kind = item["item_type"].lower()
    badges = badge(item["category"], "cat") + status_badge(item["status"])
    if "score" in item:
        badges += badge(f"Match score {item['score']}", "score")
    chip = f'<span class="tchip">{badge(TYPE_LABEL[item["item_type"]], "type-" + kind)}</span>'
    photo = photo_uri(item["item_id"])
    if photo:
        thumb = f'<div class="ct-thumb has-photo" style="background-image:url({photo})">{chip}</div>'
    else:
        thumb = f'<div class="ct-thumb th-{kind}">{chip}{icon(item["category"], 38)}</div>'
    body = (thumb +
            f'<div class="ct-title">{esc(item["title"])}</div>'
            f'<div class="ct-meta"><span>{icon("pin", 14)}{esc(item["location"])}</span>'
            f'<span>{icon("calendar", 14)}{esc(item["date"])}</span></div>'
            f'<div class="ct-badges">{badges}</div>'
            f'<div class="ct-desc">{esc(item["description"] or "No description.")}</div>')
    if item.get("price") is not None:
        price = "Free" if float(item["price"]) == 0 else f"${item['price']:.2f}"
        body += f'<div class="ct-foot"><div class="ct-price">{price} <small>· {esc(item["condition"])}</small></div></div>'
    return body


def item_card(item, key, can_request=False, sent_status=None):
    with st.container(key=f"card_{item['item_type'].lower()}_{key}"):
        md(item_html(item))
        if can_request and sent_status:
            # Already requested: the button turns into a green "sent" badge instead of a pop-up note.
            word = "Claim" if item["item_type"] == "FOUND" else "Request"
            label = f"{word} accepted ✓" if sent_status == "Accepted" else f"{word} sent ✓"
            st.button(label, key=f"sent_{key}", disabled=True, use_container_width=True)
            return
        if not (can_request and item["status"] == "Available"):
            return
        if item["item_type"] == "FOUND":
            with st.expander("This is mine: claim it"):
                proof = st.text_input("Proof of ownership", key=f"proof_{key}",
                                      placeholder="Something only the owner would know")
                if st.button("Send claim", key=f"claim_{key}", type="primary", use_container_width=True):
                    if attempt(lambda: controller().submit_claim(item["item_id"], proof)):
                        st.rerun()
        elif item["item_type"] == "SECONDHAND":
            if st.button("Request to buy", key=f"buy_{key}", type="primary", use_container_width=True):
                if attempt(lambda: controller().submit_purchase(item["item_id"])):
                    st.rerun()


def item_grid(items, prefix, can_request=False, per_row=3, limit=24):
    me = controller().current_user()["user_id"]
    # Items this student has an open request on (Pending or Accepted) show a green "sent" button.
    sent = {r["item_id"]: r["status"] for r in controller().my_requests()
            if r["status"] in ("Pending", "Accepted")} if can_request else {}
    for start in range(0, min(len(items), limit), per_row):
        columns = st.columns(per_row, gap="medium")
        for column, item in zip(columns, items[start:start + per_row]):
            with column:
                item_card(item, f"{prefix}{item['item_id']}",
                          can_request=can_request and item["owner_id"] != me,
                          sent_status=sent.get(item["item_id"]))


def request_card(req, key, as_poster):
    kind = "Claim" if req["request_type"] == "CLAIM" else "Purchase"
    with st.container(key=f"card_req_{key}"):
        extra = ""
        if req.get("proof_description"):
            extra += f'<div class="ct-proof"><b>Proof:</b> {esc(req["proof_description"])}</div>'
        if req["meetup_place"]:
            extra += (f'<div class="ct-meet">{icon("pin", 14)} <b>Meetup:</b> {esc(req["meetup_place"])}'
                      f' · {esc(req["meetup_time"])}</div>')
        md(f'<div class="ct-badges" style="margin-top:0">{badge(kind, "type-" + req["request_type"].lower())}'
           f'{status_badge(req["status"])}</div>'
           f'<div class="ct-title" style="margin-top:.55rem">{esc(req["item_title"])}</div>'
           f'<div class="ct-meta"><span>Request {esc(req["request_id"])}</span></div>'
           f'{stepper(req["status"])}{extra}')
        ctrl = controller()
        if as_poster and req["status"] == "Pending":
            left, right = st.columns(2)
            place = left.text_input("Meetup place", key=f"place_{key}", placeholder="e.g. Library entrance")
            when = right.text_input("Meetup time", key=f"time_{key}", placeholder="e.g. Mon, 2 pm")
            a, b = st.columns(2)
            if a.button("Accept", key=f"acc_{key}", type="primary", use_container_width=True):
                if attempt(lambda: ctrl.accept_request(req["request_id"], place, when), "Request accepted."):
                    st.rerun()
            if b.button("Reject", key=f"rej_{key}", use_container_width=True):
                if attempt(lambda: ctrl.reject_request(req["request_id"]), "Request rejected."):
                    st.rerun()
        elif as_poster and req["status"] == "Accepted":
            a, b = st.columns(2)
            if a.button("Mark as completed", key=f"done_{key}", type="primary", use_container_width=True):
                if attempt(lambda: ctrl.complete_request(req["request_id"]), "Marked as completed."):
                    st.rerun()
            if b.button("Cancel", key=f"pcan_{key}", use_container_width=True):
                if attempt(lambda: ctrl.cancel_request(req["request_id"]), "Request cancelled."):
                    st.rerun()
        elif not as_poster and req["status"] in ("Pending", "Accepted"):
            if st.button("Cancel request", key=f"rcan_{key}", use_container_width=True):
                if attempt(lambda: ctrl.cancel_request(req["request_id"]), "Request cancelled."):
                    st.rerun()


def request_grid(requests, prefix, as_poster):
    for start in range(0, len(requests), 2):
        for column, req in zip(st.columns(2, gap="medium"), requests[start:start + 2]):
            with column:
                request_card(req, prefix + req["request_id"], as_poster)


# ------------------------------------------------------------------ student pages
def page_home():
    ctrl = controller()
    user = ctrl.current_user()
    mine = ctrl.my_posts()
    sent = [r for r in ctrl.my_requests() if r["status"] in ("Pending", "Accepted")]
    incoming = [r for r in ctrl.requests_for_my_items() if r["status"] == "Pending"]
    stats = [("My active posts", sum(1 for i in mine if i["status"] in ("Open", "Available", "Reserved")), BLUE),
             ("Requests I sent", len(sent), "#2E8B63"),
             ("Waiting for my reply", len(incoming), GOLD),
             ("Unread alerts", ctrl.unread_count(), "#C2415D")]
    cards = "".join(f'<div class="ct-stat"><div class="lbl"><span class="dot" style="background:{c}"></span>{esc(l)}</div>'
                    f'<div class="num">{n}</div></div>' for l, n, c in stats)
    md(f'<div class="ct-hero"><span class="ct-eyebrow">{icon("spark", 14)} Your campus marketplace</span>'
       f'<h1>Welcome back, <em>{esc(user["name"].split()[0])}</em></h1>'
       f'<p class="lead">Lost something, found something, or clearing out your dorm? It all happens here.</p></div>'
       f'<div class="ct-stats">{cards}</div>')

    section("What do you want to do?")
    with st.container(key="quick"):
        a, b, c, d = st.columns(4, gap="medium")
        a.button("Browse items", on_click=go, args=("Browse",), use_container_width=True)
        b.button("Report a lost item", on_click=go_post, args=("Report lost",), use_container_width=True)
        c.button("Post a found item", on_click=go_post, args=("Post found",), use_container_width=True)
        d.button("Sell something", on_click=go_post, args=("Sell an item",), use_container_width=True)

    everything = ctrl.search("")
    counts = {}
    for item in everything:
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    section("Browse by category")
    with st.container(key="cats"):
        for start in range(0, len(CATEGORIES), 4):
            for column, name in zip(st.columns(4, gap="small"), CATEGORIES[start:start + 4]):
                column.button(f"{name}  ·  {counts.get(name, 0)}", key=f"cat_{name}",
                              on_click=go_category, args=(name,), use_container_width=True)

    section("Newest on campus", f"{len(everything)} active posts")
    if not everything:
        empty("Nothing posted yet", "Be the first to post something.")
    item_grid(everything[:3], "h_", can_request=True)


def page_browse():
    page_head("Browse items", "Lost reports, found items and secondhand listings, all in one place.")
    with st.container(key="panel_filters"):
        c1, c2, c3, c4 = st.columns([1.4, 1, 1, 1])
        keyword = c1.text_input("Keyword", placeholder="wallet, calculator, lamp…", key="flt_keyword")
        category = c2.selectbox("Category", ["Any"] + CATEGORIES, key="flt_category")
        location = c3.text_input("Location", placeholder="Library, Dorm A…", key="flt_location")
        item_type = c4.selectbox("Type", ["All", "LOST", "FOUND", "SECONDHAND"], key="flt_type",
                                 format_func=lambda v: "All types" if v == "All" else TYPE_LABEL[v])
    results = controller().search(keyword, None if category == "Any" else category, location,
                                  None if item_type == "All" else item_type)
    shown = min(len(results), 24)
    section("Results", f"Showing {shown} of {len(results)}")
    if not results:
        empty("No items match", "Try a different keyword or fewer filters.")
    item_grid(results, "s_", can_request=True)


def _lost_found_form(kind):
    with st.container(key=f"panel_{kind}"):
        with st.form(f"{kind}_form", clear_on_submit=True, border=False):
            left, right = st.columns(2)
            title = left.text_input("Title", placeholder="e.g. Black leather wallet")
            category = right.selectbox("Category", CATEGORIES)
            description = st.text_area("Description", placeholder="Colour, brand, anything that identifies it")
            left, middle, right = st.columns(3)
            keywords = left.text_input("Keywords", placeholder="wallet, black, id")
            location = middle.text_input(f"Where was it {kind}?", placeholder="Library, front desk")
            when = right.date_input("Date")
            photo = photo_field()
            label = "Report lost item" if kind == "lost" else "Post found item"
            submitted = st.form_submit_button(label, type="primary")
    return submitted, (title, category, description, keywords, location, when.isoformat()), photo


def page_post():
    page_head("Post an item", "Report something you lost, post something you found, or sell something.")
    with st.container(key="seg"):
        kind = st.radio("What are you posting?", ["Report lost", "Post found", "Sell an item"],
                        horizontal=True, key="post_kind", label_visibility="collapsed")
    if kind == "Report lost":
        st.caption("We'll check found items right away and show anything that might be yours.")
        submitted, fields, photo = _lost_found_form("lost")
        if submitted:
            result = attempt(lambda: controller().report_lost_item(*fields), "Lost report saved.")
            if result:
                save_photo(result["item"]["item_id"], photo)
                section("Possible matches", "Highest score first")
                if not result["matches"]:
                    empty("No matches yet", "We'll notify you as soon as a similar item is posted.", "spark")
                item_grid(result["matches"], "m_", can_request=True)
    elif kind == "Post found":
        st.caption("Thanks for helping. Owners of similar lost reports are notified automatically.")
        submitted, fields, photo = _lost_found_form("found")
        if submitted:
            result = attempt(lambda: controller().post_found_item(*fields), "Found item posted.")
            if result:
                save_photo(result["item"]["item_id"], photo)
            if result and result["owners_notified"]:
                st.info(f"{result['owners_notified']} student(s) with similar lost reports were notified.")
    else:
        st.caption("Payment and handover happen in person. Use $0 to give something away.")
        with st.container(key="panel_listing"):
            with st.form("listing_form", clear_on_submit=True, border=False):
                left, right = st.columns(2)
                title = left.text_input("Title", placeholder="e.g. Calculus textbook")
                category = right.selectbox("Category", CATEGORIES)
                left, middle, right = st.columns(3)
                condition = left.selectbox("Condition", ["New", "Like new", "Good", "Fair"])
                price = middle.text_input("Price ($)", placeholder="0 or more")
                location = right.text_input("Pickup location", placeholder="Dorm A lobby")
                description = st.text_area("Description")
                keywords = st.text_input("Keywords", placeholder="calculus, math, textbook")
                photo = photo_field()
                submitted = st.form_submit_button("Publish listing", type="primary")
        if submitted:
            listing = attempt(lambda: controller().create_listing(title, category, condition, price, description,
                                                                  keywords, location), "Listing published.")
            if listing:
                save_photo(listing["item_id"], photo)


def page_my_posts():
    page_head("My posts", "Everything you've reported, found or listed.")
    posts = controller().my_posts()
    if not posts:
        empty("No posts yet", "Report, post or list something to see it here.", "inbox")
    for start in range(0, len(posts), 3):
        for column, item in zip(st.columns(3, gap="medium"), posts[start:start + 3]):
            with column:
                with st.container(key=f"card_{item['item_type'].lower()}_p_{item['item_id']}"):
                    md(item_html(item))
                    a, b = st.columns(2)
                    if item["item_type"] == "LOST" and item["status"] == "Open":
                        if a.button("Close report", key=f"close_{item['item_id']}", use_container_width=True):
                            if attempt(lambda: controller().close_item(item["item_id"]), "Report closed."):
                                st.rerun()
                    if item["status"] not in ("Removed", "Claimed", "Sold", "Reserved"):
                        if b.button("Remove", key=f"rm_{item['item_id']}", use_container_width=True):
                            if attempt(lambda: controller().remove_item(item["item_id"]), "Post removed."):
                                st.rerun()


def page_requests():
    ctrl = controller()
    incoming, sent = ctrl.requests_for_my_items(), ctrl.my_requests()
    waiting = sum(1 for r in incoming if r["status"] == "Pending")
    page_head("Requests", "Claims and purchase requests, from first message to handover.")
    received_tab, sent_tab = st.tabs([f"On my items ({waiting} waiting)", f"I sent ({len(sent)})"])
    with received_tab:
        if not incoming:
            empty("No requests yet", "When someone claims or wants to buy your item, it shows up here.", "inbox")
        request_grid(incoming, "o_", as_poster=True)
    with sent_tab:
        if not sent:
            empty("You haven't sent any requests", "Find an item in Browse and claim it or request to buy.", "swap")
        request_grid(sent, "m_", as_poster=False)


def page_notifications():
    page_head("Alerts", "Updates about your requests and possible matches.")
    ctrl = controller()
    notes = ctrl.notifications()
    if not notes:
        empty("You're all caught up", "New updates will appear here.", "bell")
    for note in notes:
        unread = not note["is_read"]
        new = '<span class="ct-new">NEW</span>' if unread else ""
        md(f'<div class="ct-note {"unread" if unread else ""}"><div class="ic">{icon("bell", 18)}</div>'
           f'<div><div class="msg">{esc(note["message"])}{new}</div>'
           f'<small>{esc(nice_date(note["created_at"]))}</small></div></div>')
        if unread:
            ctrl.mark_notification_read(note["notification_id"])


# ------------------------------------------------------------------ admin pages
def page_admin_home():
    ctrl = controller()
    accounts, posts = ctrl.admin_accounts(), ctrl.admin_posts()
    stats = [("Student accounts", sum(1 for u in accounts if u["role"] == "STUDENT"), BLUE),
             ("Open lost reports", sum(1 for p in posts if p["item_type"] == "LOST" and p["status"] == "Open"), "#C2415D"),
             ("Found items available", sum(1 for p in posts if p["item_type"] == "FOUND" and p["status"] == "Available"), "#2E8B63"),
             ("Listings for sale", sum(1 for p in posts if p["item_type"] == "SECONDHAND" and p["status"] == "Available"), GOLD)]
    cards = "".join(f'<div class="ct-stat"><div class="lbl"><span class="dot" style="background:{c}"></span>{esc(l)}</div>'
                    f'<div class="num">{n}</div></div>' for l, n, c in stats)
    md(f'<div class="ct-hero"><span class="ct-eyebrow">{icon("shield", 14)} Administrator</span>'
       f'<h1>Admin <em>dashboard</em></h1>'
       f'<p class="lead">Keep the community safe and tidy: review accounts, remove posts and check reports.</p></div>'
       f'<div class="ct-stats">{cards}</div>')
    left, right = st.columns(2, gap="large")
    with left:
        section("Posts by type")
        counts = [(label, sum(1 for p in posts if p["item_type"] == kind), color)
                  for kind, label, color in (("LOST", "Lost", "#E58AA0"), ("FOUND", "Found", "#7CCBA6"),
                                             ("SECONDHAND", "For sale", "#8DB8E8"))]
        top = max([n for _, n, _ in counts] + [1])
        bars = "".join(f'<div class="ct-bar"><span class="lbl">{label}</span><div class="track">'
                       f'<div class="fill" style="width:{n / top * 100:.0f}%;background:{color}"></div></div>'
                       f'<b>{n}</b></div>' for label, n, color in counts)
        md(f'<div class="ct-bars">{bars}</div>')
    with right:
        section("Posts by status")
        by_status = {}
        for post in posts:
            by_status[post["status"]] = by_status.get(post["status"], 0) + 1
        chips = "".join(badge(f"{status} · {n}", "st-" + STATUS_CLASS.get(status, "muted"))
                        for status, n in sorted(by_status.items()))
        md(f'<div class="ct-bars"><div class="ct-badges" style="margin:0">{chips}</div></div>')


def page_admin_accounts():
    page_head("Accounts", "Deactivate accounts that break the rules. Deactivated students can't post or send requests.")
    for user in controller().admin_accounts():
        with st.container(key=f"card_user_{user['user_id']}"):
            a, b = st.columns([5, 1.2])
            a.markdown(f'<div class="ct-who"><div class="ct-avatar">{esc(initials(user["name"]))}</div><div>'
                       f'<b>{esc(user["name"])}</b><br><span>{esc(user["email"])} · {esc(user["user_id"])}</span></div>'
                       f'<div class="ct-badges" style="margin:0 0 0 auto">{badge(user["role"].title(), "cat")}'
                       f'{status_badge(user["status"])}</div></div>', unsafe_allow_html=True)
            if user["role"] == "STUDENT" and user["status"] == "Active":
                if b.button("Deactivate", key=f"deact_{user['user_id']}", use_container_width=True):
                    if attempt(lambda: controller().admin_deactivate(user["user_id"]), "Account deactivated."):
                        st.rerun()


def page_admin_posts():
    page_head("All posts", "Remove posts that don't belong. Removed posts disappear from search.")
    posts = controller().admin_posts()
    if not posts:
        empty("No posts yet", "Posts from students will appear here.", "inbox")
    for start in range(0, len(posts), 3):
        for column, item in zip(st.columns(3, gap="medium"), posts[start:start + 3]):
            with column:
                with st.container(key=f"card_{item['item_type'].lower()}_a_{item['item_id']}"):
                    md(item_html(item))
                    if item["status"] != "Removed":
                        if st.button("Remove post", key=f"arm_{item['item_id']}", use_container_width=True):
                            if attempt(lambda: controller().admin_remove_item(item["item_id"]), "Post removed."):
                                st.rerun()


def page_admin_reports():
    page_head("Reports", "Active lost, found and for-sale items.")
    names = {"lost": "Active lost items", "found": "Active found items", "listing": "Active for-sale items"}
    with st.container(key="seg"):
        kind = st.radio("Report", list(names), horizontal=True, format_func=names.get,
                        label_visibility="collapsed")
    text = controller().report(kind)
    with st.container(key="panel_report"):
        st.code(text, language=None)
        st.download_button("Download report (.txt)", text, file_name=f"{kind}_report.txt")


STUDENT_PAGES = {"Home": page_home, "Browse": page_browse, "Post": page_post, "My posts": page_my_posts,
                 "Requests": page_requests, "Alerts": page_notifications}
ADMIN_PAGES = {"Dashboard": page_admin_home, "Accounts": page_admin_accounts,
               "Posts": page_admin_posts, "Reports": page_admin_reports}


# ------------------------------------------------------------------ signed-out screens
LANDING = f"""
<div class="ct-hero" style="padding:2.6rem 2.4rem 2.2rem 2.4rem">
  <span class="ct-eyebrow">{icon("spark", 14)} Made for campus life</span>
  <h1>Lost it? Found it?<br><em>Selling it?</em></h1>
  <p class="lead">Campus Thrift brings lost-and-found and secondhand selling into one simple place, just for students.</p>
  <div class="ct-features">
    <div class="ct-feature"><div class="ic">{icon("search")}</div><div><b>One search for everything</b>
      <span>Lost reports, found items and listings together.</span></div></div>
    <div class="ct-feature"><div class="ic">{icon("spark")}</div><div><b>Smart match suggestions</b>
      <span>Report a lost item and see likely matches instantly.</span></div></div>
    <div class="ct-feature"><div class="ic">{icon("swap")}</div><div><b>Safe, tracked handovers</b>
      <span>Every claim and sale is tracked from request to meetup.</span></div></div>
  </div>
</div>"""

HOW_IT_WORKS = """
<div class="ct-how">
  <div class="step"><span class="num">1</span><b>Post or report</b>
    <span class="t">Lost something, found something, or want to sell a textbook or mini fridge? Post it in a minute.</span></div>
  <div class="step"><span class="num">2</span><b>Get matched</b>
    <span class="t">We suggest likely matches and let you know when a similar item is posted.</span></div>
  <div class="step"><span class="num">3</span><b>Meet and exchange</b>
    <span class="t">Send a request, agree on a meetup, and mark it done once the item changes hands.</span></div>
</div>"""


def auth_panel():
    login_tab, register_tab = st.tabs(["Log in", "Create account"])
    with login_tab:
        md('<div class="ct-authhead"><h3>Welcome back</h3><p>Log in with your campus email.</p></div>')
        with st.form("login_form", border=False):
            email = st.text_input("Campus email", value=st.session_state.get("login_prefill", ""),
                                  placeholder=f"you@{DOMAIN_LIST[0]}")
            password = st.text_input("Password", type="password")
            go_login = st.form_submit_button("Log in", type="primary", use_container_width=True)
        if go_login and attempt(lambda: controller().login(email, password)):
            st.session_state.pop("page", None)
            st.session_state.pop("login_prefill", None)
            st.rerun()
        md('<div class="ct-demo">Demo accounts: <code>ama@sfbu.edu</code> / <code>password123</code> · '
           '<code>admin@sfbu.edu</code> / <code>admin12345</code></div>')
    with register_tab:
        md(f'<div class="ct-authhead"><h3>Create your account</h3><p>Use your {esc(DOMAINS)} address. '
           f'</p></div>')
        with st.form("register_form", border=False):
            name = st.text_input("Full name")
            email = st.text_input("Campus email", key="reg_email", placeholder=f"you@{DOMAIN_LIST[-1]}")
            password = st.text_input(f"Password ({config.MIN_PASSWORD_LENGTH}+ characters)", type="password", key="reg_pw")
            go_register = st.form_submit_button("Create account", type="primary", use_container_width=True)
        if go_register and attempt(lambda: controller().register(name, email, password),
                                   "Account created. You can log in now."):
            st.session_state["login_prefill"] = email.strip().lower()
            st.rerun()


def signed_out():
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        md(LANDING)
    with right:
        with st.container(key="authcard"):
            auth_panel()
    md(HOW_IT_WORKS)


# ------------------------------------------------------------------ signed-in shell
def top_nav(user, pages):
    ctrl = controller()
    unread = ctrl.unread_count() if user["role"] == "STUDENT" else 0
    labels = {name: (f"Alerts · {unread}" if name == "Alerts" and unread else name) for name in pages}
    with st.container(key="topnav"):
        cols = st.columns([2.3] + [1] * len(pages) + [1.7], vertical_alignment="center")
        cols[0].markdown(f'<div class="ct-brand"><div class="ct-logo">{icon("tag", 20)}</div>'
                         f'<div>Campus Thrift<small>Lost &amp; found · Secondhand</small></div></div>',
                         unsafe_allow_html=True)
        for column, name in zip(cols[1:-1], pages):
            column.button(labels[name], key=f"nav_{name}", on_click=go, args=(name,), use_container_width=True,
                          type="primary" if st.session_state.get("page") == name else "secondary")
        with cols[-1].popover(f"{initials(user['name'])} · {user['name'].split()[0]}", use_container_width=True):
            st.markdown(f"**{user['name']}**  \n{user['email']}")
            st.caption("Administrator" if user["role"] == "ADMIN" else "Student")
            if st.button("Log out", key="logout", use_container_width=True):
                ctrl.logout()
                st.session_state.pop("page", None)
                st.rerun()


def main():
    st.markdown(CSS, unsafe_allow_html=True)
    user = controller().current_user()
    if user is None:
        signed_out()
    else:
        pages = ADMIN_PAGES if user["role"] == "ADMIN" else STUDENT_PAGES
        if st.session_state.get("page") not in pages:
            st.session_state["page"] = next(iter(pages))
        top_nav(user, pages)
        pages[st.session_state["page"]]()
    if "flash" in st.session_state:
        st.toast(st.session_state.pop("flash"))


main()