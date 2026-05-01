"""
AVA — Interface Streamlit — Simulation Visite Médicale Réaliste
Design: Layout viewport 100vh — topbar fixe + chat scrollable + input collé en bas
Backend : main_dynamic + llm_engine
STT : Groq Whisper API  |  TTS : gTTS
"""

import streamlit as st
import os, json, re, base64, io, sys, hashlib
import requests
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import inch

# ── Backend path ──────────────────────────────────────────────────────────────
backend_path = str(Path(__file__).parents[2] / "ai_backend")
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)
load_dotenv()

try:
    from rag.bo2.main_dynamic import (
        generate_response, make_fresh_session_profile,
        detect_conversation_stage, detect_specialty, detect_need,
        detect_time_pressure, detect_style, detect_sentiment,
        detect_objection as detect_objection_backend,
        retrieve_product_dynamic, get_fallback_product,
        validate_product_consistency, get_patient_segment_label,
        evaluate_simulation, generate_crm_output, SOURCE_ICON,
    )
    from rag.bo2.llm_engine import remove_duplicate_product_intro, check_groq_available
    from rag.bo2.calendar_engine import (
        IntelligentCalendarEngine,
        compute_next_visit_days,
        determine_event_color,
        get_calendar_events_dict
    )
    BACKEND_OK = True
    GROQ_AVAILABLE = check_groq_available() if callable(check_groq_available) else False
except ImportError as e:
    print(f"⚠️  Backend non disponible: {e}")
    BACKEND_OK = False
    GROQ_AVAILABLE = False
    IntelligentCalendarEngine = None
    compute_next_visit_days = None
    determine_event_color = None
    get_calendar_events_dict = None

try:
    from groq import Groq; GROQ_OK = True
except ImportError:
    GROQ_OK = False

try:
    from gtts import gTTS; TTS_OK = True
except ImportError:
    TTS_OK = False

try:
    import speech_recognition as sr; SR_OK = True
except ImportError:
    SR_OK = False


# ══════════════════════════════════════════════════════════════════════════════
# PAGE CONFIG
# ══════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="AVA — Visite Médicale",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════════════════════════════════════
# CSS — VIEWPORT-LOCKED LAYOUT
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@300;400;500;600&display=swap');

/* ══ 1. VIEWPORT ROOT ══ */
html, body {
    height: 100vh !important;
    overflow: hidden !important;
    background: #080a10 !important;
    font-family: 'Geist', sans-serif !important;
    color: #f0f2f8 !important;
}

#root,
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stAppViewBlockContainer"] {
    height: 100vh !important;
    overflow: hidden !important;
    background: #080a10 !important;
}

/* ══ 2. SIDEBAR ══ */
[data-testid="stSidebar"] {
    height: 100vh !important;
    overflow: hidden !important;
    background: #0d1018 !important;
    border-right: 1px solid rgba(255,255,255,0.07) !important;
}
[data-testid="stSidebarContent"],
[data-testid="stSidebar"] > div:first-child {
    height: 100vh !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    padding: 0 !important;
    background: #0d1018 !important;
    scrollbar-width: thin;
    scrollbar-color: rgba(255,255,255,0.1) transparent;
}
[data-testid="stSidebarContent"]::-webkit-scrollbar { width: 3px; }
[data-testid="stSidebarContent"]::-webkit-scrollbar-thumb {
    background: rgba(255,255,255,0.1); border-radius: 2px;
}

/* ══ 3. MAIN COLUMN ══ */
[data-testid="stMain"],
.main {
    height: 100vh !important;
    overflow: hidden !important;
    display: flex !important;
    flex-direction: column !important;
}

.main .block-container,
[data-testid="stMainBlockContainer"] {
    height: 100vh !important;
    max-width: 100% !important;
    padding: 0 !important;
    display: flex !important;
    flex-direction: column !important;
    overflow: hidden !important;
    gap: 0 !important;
}

/* ══ 4. CHAT SCROLL ZONE ══ */
.ava-chat-scroll {
    flex: 1 1 0 !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    padding: 22px 32px 12px !important;
    display: flex;
    flex-direction: column;
    gap: 16px;
    scrollbar-width: thin;
    scrollbar-color: rgba(255,255,255,0.08) transparent;
    background: #080a10;
}
.ava-chat-scroll::-webkit-scrollbar { width: 3px; }
.ava-chat-scroll::-webkit-scrollbar-thumb {
    background: rgba(255,255,255,0.1); border-radius: 2px;
}

/* ══ 5. INPUT BAR ══ */
.ava-input-bar {
    flex-shrink: 0 !important;
    background: #0a0c14;
    border-top: 1px solid rgba(255,255,255,0.07);
    padding: 12px 32px 14px;
}

/* ══ 6. TOPBAR ══ */
.ava-topbar {
    flex-shrink: 0 !important;
    height: 56px;
    padding: 0 28px;
    border-bottom: 1px solid rgba(255,255,255,0.07);
    background: #0a0c14;
    display: flex; align-items: center; justify-content: space-between;
    z-index: 10;
}

/* ══ 7. STAGE BAR ══ */
.ava-stagebar {
    flex-shrink: 0 !important;
    padding: 8px 28px;
    border-bottom: 1px solid rgba(255,255,255,0.05);
    background: #080a10;
    display: flex; align-items: center; gap: 0;
    overflow-x: auto;
}
.ava-stagebar::-webkit-scrollbar { height: 0; }

/* ══ 8. HIDE STREAMLIT CHROME ══ */
#MainMenu, footer, header, [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"] {
    display: none !important; visibility: hidden !important;
}

/* ══ SIDEBAR COMPONENTS ══ */
.sb-header {
    padding: 20px 16px 14px;
    border-bottom: 1px solid rgba(255,255,255,0.07);
    background: #0d1018;
    flex-shrink: 0;
}
.sb-logo-row { display: flex; align-items: center; gap: 10px; margin-bottom: 3px; }
.sb-logo-icon {
    width: 34px; height: 34px;
    background: linear-gradient(135deg, #00e5a0, #4f8fff);
    border-radius: 9px;
    display: flex; align-items: center; justify-content: center;
    font-size: 17px; flex-shrink: 0;
}
.sb-logo-text {
    font-family: 'Instrument Serif', serif; font-size: 20px;
    background: linear-gradient(135deg, #00e5a0, #4f8fff);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    background-clip: text;
}
.sb-logo-sub {
    font-size: 9px; color: #3a3f50;
    letter-spacing: 0.11em; text-transform: uppercase;
    padding-left: 44px;
}
.sb-section { font-size: 9px; font-weight: 600; letter-spacing: 0.1em;
    text-transform: uppercase; color: #3a3f50; margin: 12px 0 6px; }
.sb-pad { padding: 0 14px; }

/* Stage list */
.stages { display: flex; flex-direction: column; gap: 2px; }
.stage-row {
    display: flex; align-items: center; gap: 8px;
    padding: 6px 8px; border-radius: 7px;
    font-size: 11px; font-weight: 500;
}
.stage-row.done   { color: #00e5a0; background: rgba(0,229,160,0.09); }
.stage-row.active { color: #4f8fff; background: rgba(79,143,255,0.11); }
.stage-row.future { color: #3a3f50; }
.s-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
.s-dot.done   { background: #00e5a0; }
.s-dot.active { background: #4f8fff; }
.s-dot.future { background: #3a3f50; }
.s-conn { width: 1px; height: 7px; background: rgba(255,255,255,0.06); margin: 0 0 0 14px; }

/* Profile chips */
.pgrid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
.pchip {
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 8px; padding: 7px 9px;
}
.plbl { font-size: 9px; color: #3a3f50; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 2px; }
.pval { font-size: 11px; font-weight: 500; color: #f0f2f8; }
.pval.g { color: #00e5a0; } .pval.b { color: #4f8fff; }

/* Sentiment */
.sent-row { display: flex; justify-content: space-between; font-size: 10px; color: #3a3f50; margin-bottom: 4px; }
.sent-bar { height: 3px; background: rgba(255,255,255,0.07); border-radius: 2px; overflow: hidden; }
.sent-fill { height: 100%; border-radius: 2px; background: linear-gradient(90deg, #ff5c5c, #f5a623, #00e5a0); }

/* Product */
.prod-card {
    background: linear-gradient(135deg, rgba(0,229,160,0.07), rgba(79,143,255,0.07));
    border: 1px solid rgba(0,229,160,0.2);
    border-radius: 9px; padding: 11px; margin-top: 4px;
}
.prod-name { font-family: 'Instrument Serif', serif; font-size: 13px; color: #00e5a0; margin-bottom: 3px; }
.prod-desc { font-size: 10px; color: #5a6070; line-height: 1.5; }

/* Score */
.score-box {
    background: #111520; border: 1px solid rgba(255,255,255,0.07);
    border-radius: 9px; padding: 12px; text-align: center;
}
.score-num {
    font-family: 'Instrument Serif', serif; font-size: 36px; line-height: 1;
    background: linear-gradient(135deg, #00e5a0, #4f8fff);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text;
}
.score-sub { font-size: 10px; color: #3a3f50; margin-top: 1px; }
.score-grid { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 4px; margin-top: 8px; }
.score-cell {
    background: rgba(255,255,255,0.03); border-radius: 6px; padding: 5px; text-align: center;
}
.sc-val { font-size: 14px; font-weight: 600; color: #f0f2f8; }
.sc-lbl { font-size: 9px; color: #3a3f50; margin-top: 1px; }

/* Objection tags */
.obj-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
.obj-tag {
    padding: 2px 8px; border-radius: 20px; font-size: 10px; font-weight: 500;
    background: rgba(245,166,35,0.1); color: #f5a623;
    border: 1px solid rgba(245,166,35,0.22);
}

/* Status pills */
.status-pill {
    padding: 5px 9px; border-radius: 7px;
    font-size: 10px; font-weight: 500; margin-bottom: 4px;
}

/* CRM rows */
.crm-row {
    display: flex; justify-content: space-between;
    padding: 6px 0; border-bottom: 1px solid rgba(255,255,255,0.05); font-size: 11px;
}
.crm-lbl { color: #5a6070; }
.crm-val { color: #f0f2f8; font-weight: 500; }

/* ══ TOPBAR ELEMENTS ══ */
.tb-avatar {
    width: 34px; height: 34px; border-radius: 50%;
    background: rgba(79,143,255,0.14);
    border: 1px solid rgba(79,143,255,0.28);
    display: flex; align-items: center; justify-content: center;
    font-size: 12px; font-weight: 600; color: #4f8fff;
}
.tb-left { display: flex; align-items: center; gap: 11px; }
.tb-name { font-size: 13px; font-weight: 500; color: #f0f2f8; }
.tb-sub  { font-size: 10px; color: #5a6070; }
.tb-right { display: flex; align-items: center; gap: 8px; }
.tbadge {
    padding: 3px 10px; border-radius: 20px;
    font-size: 9px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase;
}
.tbadge.live  { background: rgba(0,229,160,0.11); color: #00e5a0; border: 1px solid rgba(0,229,160,0.22); }
.tbadge.stage { background: rgba(79,143,255,0.11); color: #4f8fff; border: 1px solid rgba(79,143,255,0.22); }
.tbadge.lang  { background: rgba(255,255,255,0.04); color: #5a6070; border: 1px solid rgba(255,255,255,0.08); }

/* ══ STAGE BAR ITEMS ══ */
.sbh { display: flex; align-items: center; gap: 5px; font-size: 10px; font-weight: 500;
    padding: 3px 9px; border-radius: 20px; white-space: nowrap; }
.sbh.done   { color: #00e5a0; background: rgba(0,229,160,0.07); }
.sbh.active { color: #4f8fff; background: rgba(79,143,255,0.09); }
.sbh.future { color: #3a3f50; }
.sbh-dot { width: 5px; height: 5px; border-radius: 50%; }
.sbh-dot.done   { background: #00e5a0; }
.sbh-dot.active { background: #4f8fff; }
.sbh-dot.future { background: #3a3f50; }
.sbh-sep { color: #2a2f3a; margin: 0 1px; font-size: 11px; }

/* ══ MESSAGE BUBBLES ══ */
.day-div {
    display: flex; align-items: center; gap: 10px;
    color: #2a2f3a; font-size: 9px;
    letter-spacing: 0.1em; text-transform: uppercase; margin: 4px 0;
}
.day-div::before, .day-div::after {
    content: ''; flex: 1; height: 1px; background: rgba(255,255,255,0.05);
}

.mg-ava  { display: flex; flex-direction: column; gap: 3px; max-width: 70%; align-self: flex-start; }
.mg-user { display: flex; flex-direction: column; gap: 3px; max-width: 70%; align-self: flex-end; align-items: flex-end; }

.msg-meta {
    font-size: 9px; color: #2a2f3a; font-weight: 500;
    display: flex; align-items: center; gap: 5px; padding: 0 2px;
}
.mmtag {
    background: rgba(255,255,255,0.04); border-radius: 3px;
    padding: 1px 5px; font-size: 8px; color: #5a6070;
}
.mmtag.rag { background: rgba(0,229,160,0.07); color: #00c48a; }

.bava {
    background: #111520;
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 3px 14px 14px 14px;
    padding: 12px 16px;
    font-size: 13px; line-height: 1.7; color: #dde0ea;
    position: relative;
}
.bava::before {
    content: '';
    position: absolute; left: -1px; top: -1px;
    width: 3px; height: 26px;
    background: linear-gradient(180deg, #00e5a0, transparent);
    border-radius: 3px 0 0 0;
}
.bava strong { color: #00e5a0; font-weight: 600; }

.buser {
    background: linear-gradient(135deg, rgba(79,143,255,0.15), rgba(79,143,255,0.08));
    border: 1px solid rgba(79,143,255,0.2);
    border-radius: 14px 3px 14px 14px;
    padding: 12px 16px;
    font-size: 13px; line-height: 1.7; color: #dde0ea;
}

/* Typing dots */
.typing-wrap {
    display: flex; align-items: center; gap: 4px;
    padding: 11px 15px;
    background: #111520; border: 1px solid rgba(255,255,255,0.07);
    border-radius: 3px 14px 14px 14px;
    width: fit-content;
}
.td {
    width: 6px; height: 6px; background: #00e5a0;
    border-radius: 50%; opacity: 0.4;
    animation: tdot 1.2s infinite;
}
.td:nth-child(2) { animation-delay: .2s; }
.td:nth-child(3) { animation-delay: .4s; }
@keyframes tdot {
    0%,60%,100% { transform: translateY(0); opacity:.4; }
    30% { transform: translateY(-5px); opacity:1; }
}

/* ══ INPUT BAR ELEMENTS ══ */
.input-row { display: flex; align-items: center; gap: 12px; }
.input-hint {
    display: flex; align-items: center; justify-content: space-between;
    margin-top: 8px; font-size: 10px; color: #3a3f50;
}
.lang-pill {
    display: flex; align-items: center; gap: 5px;
    padding: 3px 8px; background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 6px; font-size: 10px; color: #5a6070;
}
.ldot { width: 5px; height: 5px; background: #00e5a0; border-radius: 50%; }

/* ══ VISIT DONE BANNER ══ */
.done-banner {
    margin: 16px 32px;
    padding: 14px 18px;
    background: linear-gradient(135deg, rgba(0,229,160,0.09), rgba(79,143,255,0.07));
    border: 1px solid rgba(0,229,160,0.22);
    border-radius: 10px;
    display: flex; align-items: center; gap: 12px;
}
.done-title { font-size: 13px; font-weight: 600; color: #00e5a0; }
.done-sub   { font-size: 11px; color: #5a6070; margin-top: 2px; }

/* ══ STREAMLIT WIDGET OVERRIDES ══ */
audio, .stAudio, [data-testid="stAudio"] { display: none !important; }

[data-testid="stMainBlockContainer"] > div { padding: 0 !important; }
[data-testid="stVerticalBlock"] { gap: 0 !important; }

.stButton > button {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(255,255,255,0.1) !important;
    color: #9098b0 !important; border-radius: 8px !important;
    font-family: 'Geist', sans-serif !important; font-size: 11px !important;
    transition: all .2s !important;
}
.stButton > button:hover {
    background: rgba(255,255,255,0.08) !important;
    border-color: rgba(255,255,255,0.18) !important; color: #f0f2f8 !important;
}
.stDownloadButton > button {
    background: rgba(0,229,160,0.09) !important;
    border: 1px solid rgba(0,229,160,0.28) !important;
    color: #00e5a0 !important; border-radius: 8px !important;
    font-family: 'Geist', sans-serif !important; font-size: 11px !important;
}
.stTextInput > div > div > input,
.stTextArea  > div > div > textarea {
    background: #111520 !important;
    border: 1px solid rgba(255,255,255,0.1) !important;
    border-radius: 9px !important; color: #f0f2f8 !important;
    font-family: 'Geist', sans-serif !important;
}
.stTextInput > div > div > input:focus,
.stTextArea  > div > div > textarea:focus {
    border-color: rgba(0,229,160,0.4) !important;
    box-shadow: 0 0 0 2px rgba(0,229,160,0.08) !important;
}
.stToggle > label { color: #9098b0 !important; font-size: 12px !important; }
div[data-testid="stAudioInput"] {
    background: #111520 !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 12px !important;
}
div[data-testid="stAudioInput"] button {
    background: linear-gradient(135deg,rgba(0,229,160,0.2),rgba(79,143,255,0.15)) !important;
    border: 1px solid rgba(0,229,160,0.3) !important;
    border-radius: 50% !important;
}
div[data-testid="stAlert"] {
    border-radius: 9px !important; font-family: 'Geist',sans-serif !important;
    font-size: 12px !important; margin: 4px 32px !important;
}
.stSpinner > div { color: #00e5a0 !important; }
.stDivider { border-color: rgba(255,255,255,0.06) !important; }
.stExpander { border: 1px solid rgba(255,255,255,0.07) !important; border-radius: 9px !important; }
.stExpander > div:first-child { background: #111520 !important; }
.stMetric label { color: #5a6070 !important; font-size: 10px !important; }

/* Sidebar specific widget overrides */
[data-testid="stSidebar"] label { color: #9098b0 !important; font-size: 11px !important; }
[data-testid="stSidebar"] .stTextInput > div > div > input {
    background: #111520 !important; border: 1px solid rgba(255,255,255,0.09) !important;
    color: #f0f2f8 !important; font-size: 12px !important;
}
[data-testid="stSidebar"] p { color: #9098b0 !important; font-size: 11px !important; }

/* ══ TAB OVERRIDES ══ */
.stTabs [data-baseweb="tab-list"] {
    background: transparent !important;
    gap: 4px !important;
    border-bottom: 1px solid rgba(255,255,255,0.07) !important;
    padding: 0 !important;
    margin-bottom: 10px !important;
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    color: #5a6070 !important;
    font-family: 'Geist', sans-serif !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    border: none !important;
    border-radius: 0 !important;
    padding: 6px 14px !important;
}
.stTabs [aria-selected="true"] {
    color: #00e5a0 !important;
    border-bottom: 2px solid #00e5a0 !important;
    background: transparent !important;
}
.stTabs [data-baseweb="tab-panel"] {
    padding: 0 !important;
}

/* Send button override for text tab */
.stFormSubmitButton > button {
    background: linear-gradient(135deg, rgba(0,229,160,0.18), rgba(79,143,255,0.12)) !important;
    border: 1px solid rgba(0,229,160,0.35) !important;
    color: #00e5a0 !important;
    border-radius: 8px !important;
    font-family: 'Geist', sans-serif !important;
    font-size: 12px !important;
    font-weight: 600 !important;
    height: 38px !important;
    transition: all .2s !important;
}
.stFormSubmitButton > button:hover {
    background: linear-gradient(135deg, rgba(0,229,160,0.28), rgba(79,143,255,0.2)) !important;
    border-color: rgba(0,229,160,0.55) !important;
}
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════
def fix_duplicate_product_name(text: str) -> str:
    for brand in ["Phytothera","Vitonic","Pédiakids","Plantexil","Oligovit","FerBiotic","Energivie"]:
        text = re.sub(rf'\b({re.escape(brand)})\s+\1\b', r'\1', text, flags=re.IGNORECASE)
    return text


# ══════════════════════════════════════════════════════════════════════════════
# SESSION STATE
# ══════════════════════════════════════════════════════════════════════════════
def init_session():
    defaults = {
        "history": [], "profile": make_fresh_session_profile() if BACKEND_OK else {},
        "stage": "introduction", "sondage_turn": 0, "product_info": None,
        "objections_encountered": [], "engagement_obtained": False,
        "visit_finished": False, "crm_data": None, "doctor_name": "visiteur",
        "tts_audio": None, "last_audio_hash": None, "audio_counter": 0,
        "processing": False, "score": 0.0, "xp": 0,
        "stages_done": set(), "lang_locked": None,
        "calendar_engine": IntelligentCalendarEngine() if IntelligentCalendarEngine else None,
        "last_visit_date": None,
        "followup_event": None,
        "followup_recommendation": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
    if BACKEND_OK and "language" not in st.session_state.profile:
        st.session_state.profile["language"] = "FR"

init_session()

STAGES = ["introduction","sondage","synthese","argumentation","objections","conclusion","engagement_validated"]
STAGE_LABELS = {
    "introduction":"Introduction","sondage":"Sondage","synthese":"Synthèse",
    "argumentation":"Argument.","objections":"Objections",
    "conclusion":"Conclusion","engagement_validated":"Engagement",
}
OBJECTION_LABELS = {
    "price":"💰 Prix","doubt":"🤔 Doute","tolerance":"⚠️ Tolérance",
    "habit":"🔄 Habitudes","time":"⏱️ Temps","efficacy":"📊 Preuves","safety":"🛡️ Sécurité",
}
LANG_FLAGS = {"FR":"🇫🇷 FR","EN":"🇬🇧 EN","AR":"🇸🇦 AR"}


# ══════════════════════════════════════════════════════════════════════════════
# STT
# ══════════════════════════════════════════════════════════════════════════════
def normalize_language_code(raw):
    if not raw: return "FR"
    c = str(raw).strip().lower().replace("_","-")
    if c.startswith("fr") or c in {"french","francais","français"}: return "FR"
    if c.startswith("en") or c in {"english","anglais"}: return "EN"
    if c.startswith("ar") or c in {"arabic","arabe"}: return "AR"
    return "FR"

def stt_groq(audio_bytes, api_key):
    if not GROQ_OK or not api_key: return "","",""
    try:
        resp = Groq(api_key=api_key).audio.transcriptions.create(
            file=("audio.wav", audio_bytes), model="whisper-large-v3-turbo",
            response_format="verbose_json")
        return getattr(resp,"text","").strip(), normalize_language_code(getattr(resp,"language","fr")), "🚀 Groq Whisper"
    except Exception as e:
        return "","",str(e)[:80]

def detect_lang_stable(text, current=None):
    if any(c in text for c in "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"): return "AR"
    eng = ["hello","hi","doctor","patient","treatment","pain","fever","i have","i need","can you","thank you","thanks"]
    if any(w in text.lower() for w in eng): return "EN"
    if current == "EN" and len(text.split()) <= 2: return "EN"
    return current or "FR"

def stt_google(audio_bytes):
    if not SR_OK: return "","SR non installé"
    try:
        rec = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(audio_bytes)) as src:
            data = rec.record(src)
        return rec.recognize_google(data, language=None).strip(), "🌐 Google STT"
    except sr.UnknownValueError: return "","Audio non reconnu"
    except Exception as e: return "",str(e)[:80]

def transcribe(audio_bytes, api_key):
    if api_key and GROQ_OK:
        t, lang, m = stt_groq(audio_bytes, api_key)
        if t:
            cur = st.session_state.profile.get("language","FR")
            stable = detect_lang_stable(t, cur)
            return t, (stable if lang=="FR" and stable in {"EN","AR"} else lang), m
    t, m = stt_google(audio_bytes)
    if t:
        cur = st.session_state.profile.get("language","FR")
        return t, detect_lang_stable(t, cur), m
    return "","FR",f"Échec — {m}"


# ══════════════════════════════════════════════════════════════════════════════
# TTS
# ══════════════════════════════════════════════════════════════════════════════
def tts_gen(text, lang):
    if not TTS_OK or not text: return None
    try:
        tts = gTTS(text=text, lang={"FR":"fr","EN":"en","AR":"ar"}.get(lang,"fr"), slow=False)
        buf = io.BytesIO(); tts.write_to_fp(buf); buf.seek(0); return buf.read()
    except: return None

def autoplay(audio_bytes):
    b64 = base64.b64encode(audio_bytes).decode()
    st.markdown(f'<audio autoplay style="display:none"><source src="data:audio/mp3;base64,{b64}"></audio>',
                unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# BUSINESS LOGIC
# ══════════════════════════════════════════════════════════════════════════════
def detect_obj(text):
    if not BACKEND_OK: return {"detected":False,"type":None}
    try: return detect_objection_backend(text)
    except: return {"detected":False,"type":None}

def create_intelligent_followup():
    if not st.session_state.calendar_engine:
        return None
    try:
        visit_result = {
            "interest_level": "high" if st.session_state.engagement_obtained else "medium",
            "objection": st.session_state.objections_encountered[0] if st.session_state.objections_encountered else None,
            "engagement_obtained": st.session_state.engagement_obtained,
            "needs_clarification": bool(st.session_state.objections_encountered),
        }
        engine = st.session_state.calendar_engine
        followup_event = engine.create_followup_event(
            datetime.now(),
            visit_result,
            st.session_state.doctor_name,
            visit_id=f"visit_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        if followup_event:
            st.session_state.followup_event = followup_event
            recommendation = engine.get_followup_recommendation(visit_result)
            st.session_state.followup_recommendation = recommendation
            return followup_event
        return None
    except Exception as e:
        print(f"⚠️ Erreur création follow-up: {e}")
        return None

def compute_score():
    astages = {m.get("stage") for m in st.session_state.history if m["role"]=="assistant"}
    s = len(astages)*1.5
    s += 3 if st.session_state.engagement_obtained else 0
    s += min(2, len(st.session_state.objections_encountered))
    s += 2 if st.session_state.product_info else 0
    s += max(0, st.session_state.profile.get("sentiment_score",0)*1.5)
    return round(min(10.0, max(0.0, s)), 1)

def process_input(user_msg, detected_lang, api_key):
    if not user_msg.strip() or st.session_state.processing: return
    st.session_state.processing = True
    st.session_state.history.append({
        "role":"user","content":user_msg,
        "stage":st.session_state.stage,"ts":datetime.now().strftime("%H:%M"),
    })
    profile = st.session_state.profile
    if st.session_state.lang_locked is None:
        st.session_state.lang_locked = detected_lang
    profile["language"] = st.session_state.lang_locked

    profile = detect_specialty(user_msg, profile)
    profile = detect_need(user_msg, profile)
    profile = detect_time_pressure(user_msg, profile)
    profile = detect_style(user_msg, profile)
    profile["sentiment_score"] = detect_sentiment(user_msg)
    profile["turn_count"] = profile.get("turn_count",0)+1
    st.session_state.profile = profile

    new_stage = detect_conversation_stage(
        st.session_state.history, st.session_state.stage, st.session_state.sondage_turn)
    if new_stage != st.session_state.stage:
        st.session_state.stage = new_stage
        if new_stage != "sondage": st.session_state.sondage_turn = 0
        st.session_state.stages_done.add(new_stage)
    elif st.session_state.stage == "sondage":
        st.session_state.sondage_turn += 1

    obj = detect_obj(user_msg); objtype = None
    if obj["detected"] and st.session_state.stage in ["argumentation","objections"]:
        st.session_state.objections_encountered.append(obj["type"])
        objtype = obj["type"]
        profile["objections_handled"] = profile.get("objections_handled",0)+1
        st.session_state.stage = "objections"
        st.session_state.stages_done.add("objections")
        st.session_state.profile = profile

    if st.session_state.stage == "argumentation" and st.session_state.product_info is None:
        need = profile.get("detected_need","")
        spec = profile.get("specialty","")
        is_adult = profile.get("patient_is_adult", False)
        lang = profile.get("language","FR")
        if lang == "AR":
            pn, be = get_fallback_product(need, is_adult)
            pi = {"found":True,"product":pn,"benefices":be,"posologie":"selon recommandation"}
        else:
            pi = retrieve_product_dynamic(need, spec, profile)
            if not (pi and pi.get("found")):
                pn, be = get_fallback_product(need, is_adult)
                pi = {"found":True,"product":pn,"benefices":be,"posologie":"selon recommandation"}
        profile["detected_product"] = pi["product"]
        st.session_state.product_info = pi
        st.session_state.profile = profile

    if st.session_state.stage == "conclusion" and not st.session_state.engagement_obtained:
        ul = user_msg.lower()
        ok = any(w in ul for w in ["essayer","test","d'accord","ok","oui","pourquoi pas",
                                    "yes","agree","alright","sounds good","let's try","absolutely"])
        ok = ok or any(w in user_msg for w in ["نعم","موافق","حسناً","بالتأكيد","تمام","صحيح"])
        if ok:
            st.session_state.engagement_obtained = True
            profile["engagement_count"] = profile.get("engagement_count",0)+1
            st.session_state.profile = profile

    lang = profile.get("language","FR")
    pfl = None
    if st.session_state.stage in ["argumentation","objections","conclusion"] and st.session_state.product_info:
        pfl = dict(st.session_state.product_info)
        if lang == "EN":
            pfl["product"] = pfl["product"].replace("Magnésium","Magnesium").replace("Vitamine","Vitamin")
            pfl["benefices"] = pfl.get("benefices","").replace("action relaxante","relaxing action").replace("gestion du stress","stress management").replace("bien-être","well-being")
        elif lang == "AR":
            pfl["benefices"] = pfl.get("benefices","").replace("action relaxante","تأثير مريح").replace("gestion du stress","إدارة الإجهاد").replace("bien-être","الرفاهية")

    reply, source = generate_response(
        conversation_history=st.session_state.history,
        profile=st.session_state.profile,
        conversation_stage=st.session_state.stage,
        product_info=pfl,
        doctor_strategy=None,
        query=user_msg,
        objection_type=objtype,
        groq_available=GROQ_AVAILABLE,
        api_key=api_key,
    )

    pi = st.session_state.product_info
    if st.session_state.stage in ["argumentation","conclusion"] and pi and pi.get("product"):
        reply = validate_product_consistency(reply, pi["product"], st.session_state.stage)
        reply = remove_duplicate_product_intro(reply, pi["product"])
    reply = fix_duplicate_product_name(reply)

    src_icon = SOURCE_ICON.get(source, source) if BACKEND_OK and SOURCE_ICON else source
    st.session_state.history.append({
        "role":"assistant","content":reply,
        "stage":st.session_state.stage,"source":src_icon,
        "ts":datetime.now().strftime("%H:%M"),
    })
    st.session_state.tts_audio = tts_gen(reply, st.session_state.profile.get("language", detected_lang))
    st.session_state.score = compute_score()

    if st.session_state.stage == "engagement_validated":
        ev = evaluate_simulation(st.session_state.history, st.session_state.profile,
                                  st.session_state.engagement_obtained, st.session_state.product_info)
        crm = generate_crm_output(st.session_state.doctor_name, st.session_state.profile,
                                   ev, st.session_state.objections_encountered)
        st.session_state.crm_data = crm
        st.session_state.visit_finished = True

        # ✅ SAUVEGARDE MONGODB - Envoi au backend
        try:
            data = {
                "doctorName": crm.get("doctor_name"),
                "specialty": crm.get("specialty"),
                "date": datetime.now().isoformat(),
                "type": "visit",
                "priority": "HIGH" if crm.get("score_visite", 0) > 7 else "MEDIUM",
                "notes": json.dumps(crm)  # garder tout le CRM
            }

            print("📦 DATA envoyée:", json.dumps(data, indent=2))

            response = requests.post(
                "http://localhost:5000/api/bo2-visits/add",
                json=data,
                timeout=5
            )

            print(f"✅ Status Code: {response.status_code}")
            print(f"✅ Réponse serveur: {response.text}")

        except requests.exceptions.ConnectionError as e:
            print(f"❌ Erreur de connexion: Serveur indisponible sur port 5000")
            print(f"   Détail: {e}")
        except requests.exceptions.Timeout:
            print(f"❌ Timeout: Serveur ne répond pas")
        except Exception as e:
            print(f"❌ Erreur Mongo: {type(e).__name__}: {e}")

        create_intelligent_followup()
    st.session_state.processing = False


# ══════════════════════════════════════════════════════════════════════════════
# 🧠 CALENDRIER INTELLIGENT
# ══════════════════════════════════════════════════════════════════════════════

def fetch_visits_from_mongo():
    """Récupère les visites sauvegardées dans MongoDB"""
    try:
        response = requests.get("http://localhost:5000/api/bo2-visits/all", timeout=5)
        if response.status_code == 200:
            return response.json()
        else:
            print(f"⚠️  Status code: {response.status_code}")
            return []
    except requests.exceptions.ConnectionError:
        print("⚠️  Mongo non disponible (serveur port 5000)")
        return []
    except Exception as e:
        print(f"⚠️  Erreur récupération visites: {e}")
        return []


def parse_iso_date(date_str):
    """Parse les dates ISO8601 avec ou sans 'Z' (UTC)"""
    if not date_str:
        return None
    try:
        # Remplace 'Z' par '+00:00' pour fromisoformat()
        date_str = str(date_str).replace('Z', '+00:00')
        dt = datetime.fromisoformat(date_str)
        # Retourne en timezone-aware ou naive selon le besoin
        return dt.replace(tzinfo=None) if dt.tzinfo else dt
    except Exception as e:
        print(f"⚠️  Erreur parse date '{date_str}': {e}")
        return None


def create_calendar_events_from_mongo():
    """
    Récupère les visites MongoDB et crée les événements calendrier
    ✅ Chaque visite = 2 événements : visite + follow-up intelligent
    """
    from datetime import datetime, timedelta
    
    events = []
    visits = fetch_visits_from_mongo()
    
    if not visits:
        return events
    
    for v in visits:
        # EVENT VISITE
        events.append({
            "title": f"Visit - {v['doctorName']}",
            "start": v["date"],
            "color": "red"
        })

        # ✅ EVENT FOLLOW-UP
        visit_date = parse_iso_date(v["date"])
        
        if not visit_date:
            continue

        next_date = visit_date + timedelta(days=3)

        events.append({
            "title": f"Follow-up - {v['doctorName']}",
            "start": next_date.isoformat(),
            "color": "green"
        })
    
    return events


def render_smart_calendar_sidebar():
    if not st.session_state.calendar_engine:
        return
    engine = st.session_state.calendar_engine
    profile = st.session_state.profile
    doctor_name = st.session_state.doctor_name
    next_visit = engine.get_next_optimal_visit(profile, st.session_state.last_visit_date)

    st.markdown(f"""
    <div class="sb-pad">
        <div class="sb-section">🧠 Calendrier Intelligent</div>
    </div>""", unsafe_allow_html=True)

    with st.expander("📅 Prochaine visite optimale", expanded=True):
        st.markdown(f"""
        **📍 Date:** {next_visit['recommended_date']} ({next_visit['day_name']})  
        **⏰ Meilleur horaire:** {next_visit['best_time']}  
        **⏱️ Durée:** {next_visit['optimal_duration']}  
        **✅ Confiance:** {next_visit['confidence']}
        """)
        st.markdown("**💡 Conseils de style:**")
        for tip in next_visit["style_tips"]:
            st.markdown(f"- {tip}")

    with st.expander("📊 Planning 12 semaines"):
        schedule = engine.generate_visit_schedule(profile, datetime.now(), num_weeks=12)
        schedule_data = []
        for v in schedule[:12]:
            icon = "🔴" if v["priority"] == "HIGH" else "⚪"
            schedule_data.append({
                "Sem": f"S{v['week']:02d}",
                "Date": v["date"],
                "Jour": v["day_name"][:3],
                "Horaire": v["time"].split(" ")[0],
                "": icon
            })
        st.dataframe(schedule_data, width="stretch", hide_index=True)

    with st.expander("📥 Export Google Calendar"):
        schedule = engine.generate_visit_schedule(profile, datetime.now(), num_weeks=12)
        ics_content = engine.generate_ics_calendar(doctor_name, schedule)
        st.download_button(
            label="⬇️ Télécharger (.ics)",
            data=ics_content,
            file_name=f"visits_{doctor_name.replace(' ','_')}_{datetime.now().strftime('%Y%m%d')}.ics",
            mime="text/calendar",
            use_container_width=True
        )
        st.caption("📌 Importable dans Google Calendar, Outlook, etc.")

    # ✨ NOUVEAU : Visites sauvegardées avec Follow-ups
    with st.expander("🏥 Historique Visites + Follow-ups"):
        visits = fetch_visits_from_mongo()
        
        if visits:
            st.success(f"✅ {len(visits)} visite(s) trouvée(s) dans MongoDB")
            
            for v in visits:
                visit_date = parse_iso_date(v.get("date", ""))
                
                if not visit_date:
                    continue
                
                priority = v.get("priority", "MEDIUM")
                
                # Calcul du follow-up intelligent
                if priority == "HIGH":
                    follow_up_days = 3
                    follow_up_emoji = "🟢"
                elif priority == "MEDIUM":
                    follow_up_days = 7
                    follow_up_emoji = "🔵"
                else:
                    follow_up_days = 14
                    follow_up_emoji = "⚪"
                
                follow_up_date = visit_date + timedelta(days=follow_up_days)
                
                st.markdown(f"""
                **{v.get('doctorName', 'Unknown')}** · {v.get('specialty', 'N/A')}
                - 🏥 Visite: **{visit_date.strftime('%d/%m/%Y %H:%M')}** ({priority})
                - {follow_up_emoji} Follow-up: **{follow_up_date.strftime('%d/%m/%Y')}** (+{follow_up_days}j)
                """)
        else:
            st.info("📭 Aucune visite enregistrée pour le moment")


# ══════════════════════════════════════════════════════════════════════════════
# PDF
# ══════════════════════════════════════════════════════════════════════════════
def gen_conv_pdf():
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=.5*inch, bottomMargin=.5*inch)
    s = getSampleStyleSheet()
    story = [Paragraph(f"Conversation AVA — {st.session_state.doctor_name} · {datetime.now().strftime('%d/%m/%Y %H:%M')}", s['Heading1'])]
    story.append(Spacer(1, .15*inch))
    al = ParagraphStyle('A',parent=s['Normal'],fontSize=11,backColor=colors.HexColor('#f5f5f5'),leftIndent=8,rightIndent=8,spaceAfter=5)
    dl = ParagraphStyle('D',parent=s['Normal'],fontSize=11,backColor=colors.HexColor('#e8f0ff'),leftIndent=8,rightIndent=8,spaceAfter=5,alignment=1)
    ll = ParagraphStyle('L',parent=s['Normal'],fontSize=9,textColor=colors.HexColor('#888'),spaceAfter=2,fontName='Helvetica-Oblique')
    for m in st.session_state.history:
        if m["role"]=="user":
            story.append(Paragraph(f"<b>{st.session_state.doctor_name}</b> · {m.get('ts','')}", ll))
            story.append(Paragraph(m["content"], dl))
        else:
            story.append(Paragraph(f"<b>AVA</b> · {STAGE_LABELS.get(m.get('stage',''),'')} · {m.get('ts','')}", ll))
            story.append(Paragraph(m["content"], al))
        story.append(Spacer(1,.03*inch))
    doc.build(story); buf.seek(0); return buf.getvalue()

def gen_crm_pdf():
    if not st.session_state.crm_data: return b""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=.5*inch, bottomMargin=.5*inch)
    s = getSampleStyleSheet(); crm = st.session_state.crm_data
    story = [Paragraph(f"CRM — {st.session_state.doctor_name} · {datetime.now().strftime('%d/%m/%Y %H:%M')}", s['Heading1']),
             Spacer(1,.15*inch)]
    rows = [["Champ","Valeur"],["Médecin",st.session_state.doctor_name],
            ["Spécialité",crm.get("specialty","—")],["Score",f"{crm.get('score_visite',0):.1f}/10"],
            ["Engagement","Oui" if crm.get("engagement_obtenu") else "Non"],
            ["Produit",crm.get("produit_propose","—")],["Besoin",crm.get("besoin_valide","—")],
            ["Next action",crm.get("next_action","—")]]
    t = Table(rows, colWidths=[2.5*inch,4*inch])
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(0,-1),colors.HexColor('#eeeeee')),
                            ('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),
                            ('FONTSIZE',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),8),
                            ('GRID',(0,0),(-1,-1),1,colors.HexColor('#cccccc'))]))
    story.append(t); doc.build(story); buf.seek(0); return buf.getvalue()


# ══════════════════════════════════════════════════════════════════════════════
# RENDER HELPERS
# ══════════════════════════════════════════════════════════════════════════════
def render_topbar():
    name = st.session_state.doctor_name.capitalize()
    initials = "".join(p[0].upper() for p in name.split()[:2]) if name != "visiteur" else "Dr"
    lang = st.session_state.profile.get("language","FR")
    flag = LANG_FLAGS.get(lang,"🇫🇷 FR")
    stage_lbl = STAGE_LABELS.get(st.session_state.stage, st.session_state.stage)
    spec = st.session_state.profile.get("specialty","")
    spec_txt = f"· {spec}" if spec and spec != "inconnu" else ""
    st.markdown(f"""
    <div class="ava-topbar">
        <div class="tb-left">
            <div class="tb-avatar">{initials}</div>
            <div>
                <div class="tb-name">Dr. {name}</div>
                <div class="tb-sub">Médecin {spec_txt}</div>
            </div>
        </div>
        <div class="tb-right">
            <div class="tbadge live">● En cours</div>
            <div class="tbadge stage">{stage_lbl}</div>
            <div class="tbadge lang">{flag}</div>
        </div>
    </div>""", unsafe_allow_html=True)


def render_stagebar():
    sidx = STAGES.index(st.session_state.stage) if st.session_state.stage in STAGES else 0
    astages = {m.get("stage") for m in st.session_state.history if m["role"]=="assistant"}
    html = '<div class="ava-stagebar">'
    for i, s in enumerate(STAGES):
        lbl = "Engagement" if s=="engagement_validated" else STAGE_LABELS.get(s,s)
        cls = ("done" if s in astages and i < sidx else "active" if s==st.session_state.stage else "future")
        sep = '<span class="sbh-sep">›</span>' if i < len(STAGES)-1 else ""
        html += f'<div class="sbh {cls}"><div class="sbh-dot {cls}"></div>{lbl}</div>{sep}'
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


def render_msg(msg):
    role = msg["role"]
    content = msg["content"].replace("\n","<br>")
    ts = msg.get("ts",""); stage = msg.get("stage",""); src = msg.get("source","")
    if role == "user":
        st.markdown(
            f'<div class="mg-user">'
            f'<div class="msg-meta" style="justify-content:flex-end;">'
            f'{st.session_state.doctor_name} <span style="color:#2a2f3a;">{ts}</span></div>'
            f'<div class="buser">{content}</div></div>',
            unsafe_allow_html=True)
    else:
        slbl = STAGE_LABELS.get(stage,stage)
        src_tag = f'<span class="mmtag rag">{src}</span>' if src else ""
        st.markdown(
            f'<div class="mg-ava">'
            f'<div class="msg-meta"><strong style="color:#5a6070;">AVA</strong>'
            f'<span class="mmtag">{slbl}</span>{src_tag}'
            f'<span style="color:#2a2f3a;">{ts}</span></div>'
            f'<div class="bava">{content}</div></div>',
            unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    # Logo
    st.markdown("""
    <div class="sb-header">
        <div class="sb-logo-row">
            <div class="sb-logo-icon">💊</div>
            <div class="sb-logo-text">AVA</div>
        </div>
        <div class="sb-logo-sub">Vital Laboratoire · Visite Médicale</div>
    </div>""", unsafe_allow_html=True)

    st.markdown('<div class="sb-pad">', unsafe_allow_html=True)

    # Config
    st.markdown('<div class="sb-section">Configuration</div>', unsafe_allow_html=True)
    api_key = st.text_input("Clé API", type="password",
        value=os.getenv("GROQ_API_KEY",""), placeholder="🔑 Clé API Groq...",
        label_visibility="collapsed")
    doctor_name = st.text_input("Médecin", value=st.session_state.doctor_name,
        placeholder="👨‍⚕️ Nom du médecin...", label_visibility="collapsed")
    if doctor_name != st.session_state.doctor_name:
        st.session_state.doctor_name = doctor_name
    tts_on = st.toggle("🔊 Voix AVA", value=True)

    st.markdown('</div>', unsafe_allow_html=True)
    st.divider()

    # Status
    groq_ok = bool(api_key and GROQ_OK)
    pills = [
        ("🚀 Groq Whisper actif","#00e5a0","rgba(0,229,160,0.09)") if groq_ok else
        ("🌐 Google STT","#f5a623","rgba(245,166,35,0.09)") if SR_OK else
        ("🎤 STT désactivé","#ff5c5c","rgba(255,92,92,0.09)"),
        ("✅ Backend OK","#00e5a0","rgba(0,229,160,0.09)") if BACKEND_OK else
        ("❌ Backend manquant","#ff5c5c","rgba(255,92,92,0.09)"),
    ]
    ph = '<div class="sb-pad">'
    for lbl, col, bg in pills:
        ph += f'<div class="status-pill" style="background:{bg};color:{col};">{lbl}</div>'
    ph += '</div>'
    st.markdown(ph, unsafe_allow_html=True)
    st.divider()

    # Progression
    sidx = STAGES.index(st.session_state.stage) if st.session_state.stage in STAGES else 0
    astages = {m.get("stage") for m in st.session_state.history if m["role"]=="assistant"}
    sh = '<div class="sb-pad"><div class="sb-section">Progression</div><div class="stages">'
    for i, s in enumerate(STAGES):
        lbl = "Engagement" if s=="engagement_validated" else STAGE_LABELS.get(s,s)
        cls = ("done" if s in astages and i<sidx else "active" if s==st.session_state.stage else "future")
        sh += f'<div class="stage-row {cls}"><div class="s-dot {cls}"></div>{lbl}</div>'
        if i < len(STAGES)-1: sh += '<div class="s-conn"></div>'
    sh += '</div></div>'
    st.markdown(sh, unsafe_allow_html=True)
    st.divider()

    # Profil
    p = st.session_state.profile
    spec = p.get("specialty","—") if p.get("specialty","inconnu") != "inconnu" else "—"
    sty  = p.get("style","—") if p.get("style","inconnu") != "inconnu" else "—"
    need = p.get("detected_need") or "—"
    seg  = get_patient_segment_label(p) if BACKEND_OK else "—"
    lang_v = p.get("language","FR")
    lang_lbl = {"FR":"🇫🇷 Français","EN":"🇬🇧 English","AR":"🇸🇦 العربية"}.get(lang_v,"🇫🇷 Français")
    st.markdown(f"""
    <div class="sb-pad">
        <div class="sb-section">Profil médecin</div>
        <div class="pgrid">
            <div class="pchip"><div class="plbl">Spécialité</div><div class="pval">{spec}</div></div>
            <div class="pchip"><div class="plbl">Style</div><div class="pval b">{sty}</div></div>
            <div class="pchip"><div class="plbl">Besoin</div><div class="pval g">{need}</div></div>
            <div class="pchip"><div class="plbl">Segment</div><div class="pval">{seg}</div></div>
        </div>
        <div style="margin-top:6px;padding:5px 8px;background:rgba(255,255,255,0.02);
            border:1px solid rgba(255,255,255,0.06);border-radius:7px;
            font-size:10px;color:#5a6070;">🌐 {lang_lbl}</div>
    </div>""", unsafe_allow_html=True)

    sent = p.get("sentiment_score",0)
    pct  = int((sent+1)/2*100)
    slbl = "😊 Positif" if sent>.2 else "😟 Négatif" if sent<-.2 else "😐 Neutre"
    scol = "#00e5a0" if sent>.2 else "#ff5c5c" if sent<-.2 else "#f5a623"
    st.markdown(f"""
    <div class="sb-pad" style="margin-top:6px;">
        <div class="sent-row"><span>Sentiment</span>
            <span style="color:{scol};">{slbl}</span></div>
        <div class="sent-bar"><div class="sent-fill" style="width:{pct}%;"></div></div>
    </div>""", unsafe_allow_html=True)
    st.divider()

    # Produit
    if st.session_state.product_info:
        prod = st.session_state.product_info
        st.markdown(f"""
        <div class="sb-pad">
            <div class="sb-section">Produit identifié</div>
            <div class="prod-card">
                <div class="prod-name">💊 {prod["product"]}</div>
                <div class="prod-desc">{prod["benefices"]}</div>
            </div>
        </div>""", unsafe_allow_html=True)
        st.divider()

    # Score
    sc = st.session_state.score
    n_stages = len({m.get("stage") for m in st.session_state.history if m["role"]=="assistant"})
    xp = st.session_state.xp + int(sc*10)
    lvl = "Débutant" if xp<100 else "Intermédiaire" if xp<300 else "Avancé" if xp<600 else "Expert"
    st.markdown(f"""
    <div class="sb-pad">
        <div class="sb-section">Score</div>
        <div class="score-box">
            <div class="score-num">{sc:.1f}</div>
            <div class="score-sub">/ 10 · {lvl}</div>
            <div class="score-grid">
                <div class="score-cell"><div class="sc-val">{n_stages}/6</div><div class="sc-lbl">Étapes</div></div>
                <div class="score-cell"><div class="sc-val">{len(st.session_state.objections_encountered)}</div><div class="sc-lbl">Objections</div></div>
                <div class="score-cell"><div class="sc-val">{"✅" if st.session_state.engagement_obtained else "—"}</div><div class="sc-lbl">Accord</div></div>
            </div>
        </div>""", unsafe_allow_html=True)
    if st.session_state.objections_encountered:
        tags = "".join(f'<span class="obj-tag">{OBJECTION_LABELS.get(o,o)}</span>'
                       for o in st.session_state.objections_encountered)
        st.markdown(f'<div class="obj-tags" style="margin-top:6px;">{tags}</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.divider()

    # 🧠 CALENDRIER INTELLIGENT
    if st.session_state.calendar_engine and st.session_state.profile:
        render_smart_calendar_sidebar()
    st.divider()

    # CRM si terminé
    if st.session_state.visit_finished and st.session_state.crm_data:
        with st.expander("📋 CRM Compte-rendu"):
            crm = st.session_state.crm_data
            rows = [("Médecin",st.session_state.doctor_name),("Spécialité",crm.get("specialty","—")),
                    ("Besoin",crm.get("besoin_valide") or "—"),("Produit",crm.get("produit_propose") or "—"),
                    ("Engagement","✅ Oui" if crm.get("engagement_obtenu") else "❌ Non"),
                    ("Score",f"{crm.get('score_visite',0):.1f}/10"),("Next action",crm.get("next_action","—"))]
            st.markdown("".join(f'<div class="crm-row"><span class="crm-lbl">{l}</span><span class="crm-val">{v}</span></div>'
                                for l,v in rows), unsafe_allow_html=True)
            st.download_button("⬇️ JSON",json.dumps(crm,indent=2,ensure_ascii=False),
                file_name=f"crm_{st.session_state.doctor_name}_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
                mime="application/json", use_container_width=True)

    # Nouvelle visite
    st.markdown('<div class="sb-pad" style="margin-top:4px;">', unsafe_allow_html=True)
    if st.button("↺  Nouvelle visite", use_container_width=True):
        xp_c = st.session_state.xp + int(st.session_state.score*10)
        for k in list(st.session_state.keys()): del st.session_state[k]
        init_session(); st.session_state.xp = xp_c; st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN AREA
# ══════════════════════════════════════════════════════════════════════════════
if not BACKEND_OK:
    st.markdown("""
    <div style="height:100vh;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:12px;">
        <div style="font-size:36px;">⚠️</div>
        <div style="font-size:16px;font-weight:600;color:#ff5c5c;">Backend non disponible</div>
        <div style="font-size:12px;color:#5a6070;">Vérifiez main_dynamic / llm_engine dans sys.path</div>
    </div>""", unsafe_allow_html=True)
    st.stop()

# 1. Topbar
render_topbar()

# 2. Stage bar
render_stagebar()

# ══ VISITE TERMINÉE ══
if st.session_state.visit_finished and st.session_state.crm_data:
    st.markdown('<div class="ava-chat-scroll">', unsafe_allow_html=True)
    st.markdown(f'<div class="day-div">Visite du {datetime.now().strftime("%d/%m/%Y")}</div>', unsafe_allow_html=True)
    for msg in st.session_state.history:
        render_msg(msg)
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("""
    <div class="ava-input-bar">
        <div class="done-banner">
            <div style="font-size:22px;">🎉</div>
            <div>
                <div class="done-title">Visite terminée avec succès !</div>
                <div class="done-sub">CRM disponible dans la barre latérale · Lancez une nouvelle visite</div>
            </div>
        </div>
    </div>""", unsafe_allow_html=True)

    if st.session_state.get("followup_recommendation"):
        rec = st.session_state.followup_recommendation
        st.markdown(f"""
        <div style="
            background: {rec['color']}20;
            border: 2px solid {rec['color']};
            border-radius: 12px;
            padding: 16px;
            margin: 12px 0;
            text-align: center;
            font-size: 16px;
            font-weight: 600;
            color: {rec['color']};
        ">
            {rec['emoji']} {rec['text']}
        </div>
        """, unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        st.download_button("📥 Conversation (PDF)", data=gen_conv_pdf(),
            file_name=f"conv_{st.session_state.doctor_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            mime="application/pdf", use_container_width=True)
    with col2:
        st.download_button("📊 CRM (PDF)", data=gen_crm_pdf(),
            file_name=f"crm_{st.session_state.doctor_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            mime="application/pdf", use_container_width=True)
    st.stop()


# ══ VISITE EN COURS ══

# 3. Chat scroll zone
st.markdown('<div class="ava-chat-scroll" id="chatscroll">', unsafe_allow_html=True)

if not st.session_state.history:
    st.markdown(f"""
    <div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;
        min-height:300px;gap:10px;color:#3a3f50;">
        <div style="font-size:32px;opacity:0.3;">💊</div>
        <div style="font-family:'Instrument Serif',serif;font-size:18px;color:#4a5060;">
            Prêt pour la visite médicale
        </div>
        <div style="font-size:11px;color:#2a2f3a;text-align:center;max-width:320px;">
            Utilisez le micro ou tapez votre message ci-dessous<br>
            AVA détecte automatiquement votre langue (FR / EN / AR)
        </div>
    </div>""", unsafe_allow_html=True)
else:
    st.markdown(f'<div class="day-div">{datetime.now().strftime("%d/%m/%Y")}</div>', unsafe_allow_html=True)
    for msg in st.session_state.history:
        render_msg(msg)
    if st.session_state.processing:
        st.markdown("""
        <div class="mg-ava">
            <div class="msg-meta"><strong style="color:#5a6070;">AVA</strong></div>
            <div class="typing-wrap">
                <div class="td"></div><div class="td"></div><div class="td"></div>
            </div>
        </div>""", unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)  # close ava-chat-scroll

# Auto-scroll to bottom
st.markdown("""
<script>
(function() {
    var el = document.getElementById('chatscroll');
    if (el) el.scrollTop = el.scrollHeight;
    setTimeout(function(){
        var el2 = document.getElementById('chatscroll');
        if (el2) el2.scrollTop = el2.scrollHeight;
    }, 200);
})();
</script>""", unsafe_allow_html=True)

# TTS
if st.session_state.tts_audio and tts_on:
    autoplay(st.session_state.tts_audio)
    st.session_state.tts_audio = None

# 4. Input bar — hint
lang = st.session_state.profile.get("language","FR")
flag = LANG_FLAGS.get(lang,"🇫🇷 FR")
groq_hint = "· Groq Whisper actif" if api_key and GROQ_OK else ""

st.markdown(f"""
<div class="ava-input-bar">
    <div class="input-hint">
        <span>🎤 Micro ou ⌨️ Texte — AVA répond dans votre langue</span>
        <div class="lang-pill">
            <div class="ldot"></div>
            <span>{flag} {groq_hint}</span>
        </div>
    </div>
</div>""", unsafe_allow_html=True)

# ── Onglets : Micro / Texte ───────────────────────────────────────────────────
tab_mic, tab_txt = st.tabs(["🎤 Microphone", "⌨️ Écrire un message"])

# ── Onglet Microphone ─────────────────────────────────────────────────────────
with tab_mic:
    audio_input = st.audio_input(
        "Microphone",
        label_visibility="collapsed",
        key=f"mic_{st.session_state.audio_counter}"
    )

    if audio_input is not None:
        audio_bytes = audio_input.read()
        if len(audio_bytes) > 2000:
            ahash = hashlib.md5(audio_bytes).hexdigest()
            if ahash != st.session_state.last_audio_hash:
                st.session_state.last_audio_hash = ahash
                with st.spinner("Transcription…"):
                    transcribed, det_lang, method = transcribe(audio_bytes, api_key)
                if transcribed:
                    st.markdown(f"""
                    <div style="margin:4px 0 8px;padding:9px 14px;
                        background:rgba(79,143,255,0.08);border:1px solid rgba(79,143,255,0.18);
                        border-radius:9px;font-size:12px;color:#9ab8ff;">
                        🗣️ <strong>Transcription :</strong> {transcribed}
                        <span style="color:#3a3f50;float:right;">{method}</span>
                    </div>""", unsafe_allow_html=True)
                    if not api_key or not api_key.strip():
                        st.error("❌ Clé API Groq requise pour le LLM.")
                    else:
                        with st.spinner("AVA réfléchit…"):
                            process_input(transcribed, det_lang, api_key)
                        st.session_state.audio_counter += 1
                        st.rerun()
                else:
                    st.markdown(f"""
                    <div style="margin:4px 0 8px;padding:9px 14px;
                        background:rgba(245,166,35,0.07);border:1px solid rgba(245,166,35,0.18);
                        border-radius:9px;font-size:12px;color:#f5a623;">
                        ⚠️ Audio non reconnu — réessayez en parlant plus clairement ({method})
                    </div>""", unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="margin:4px 0 8px;padding:7px 14px;
                background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);
                border-radius:9px;font-size:11px;color:#3a3f50;">
                Enregistrement trop court — parlez au moins 2 secondes
            </div>""", unsafe_allow_html=True)

# ── Onglet Texte ──────────────────────────────────────────────────────────────
with tab_txt:
    with st.form(key="text_input_form", clear_on_submit=True):
        col_inp, col_btn = st.columns([5, 1])
        with col_inp:
            text_input = st.text_input(
                "Message",
                placeholder="💬 Écrivez votre message ici et appuyez sur Envoyer…",
                label_visibility="collapsed",
            )
        with col_btn:
            submitted = st.form_submit_button("Envoyer ➤", use_container_width=True)

    if submitted and text_input and text_input.strip():
        if not api_key or not api_key.strip():
            st.error("❌ Clé API Groq requise pour le LLM.")
        else:
            cur_lang = st.session_state.profile.get("language", "FR")
            det_lang = detect_lang_stable(text_input.strip(), cur_lang)
            with st.spinner("AVA réfléchit…"):
                process_input(text_input.strip(), det_lang, api_key)
            st.rerun()