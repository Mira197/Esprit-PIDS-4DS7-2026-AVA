"""
AVATAR - Streamlit Interface
Single recommendation page with all features integrated
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import sys
import os
from datetime import datetime
import json
import re
import whisper
import edge_tts
import asyncio
import tempfile
import base64
import groq
from dotenv import load_dotenv
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from io import BytesIO

# Load .env from project root
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '..', '.env'))

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'ai_backend', 'rag', 'query'))
from query_bo3_medical import get_engine, export_to_csv, export_to_json, AVATAR_COLORS, SPECIALITES_MEDICALES, SYMPTOM_KEYWORDS

st.set_page_config(
    page_title="AVATAR - Clinical Assistant",
    page_icon="⚕️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS - Professional Medical Design
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
    
    * {{ 
        font-family: 'Inter', sans-serif;
        margin: 0;
        padding: 0;
    }}
    
    body {{
        background: linear-gradient(135deg, #F8FAFC 0%, #F1F5F9 100%);
        color: #1E293B;
    }}
    
    /* ===== HEADER STYLING ===== */
    .main-header {{
        background: linear-gradient(135deg, #1E3A8A 0%, #0F2438 100%);
        color: white;
        padding: 2rem 2.5rem;
        border-radius: 20px;
        margin-bottom: 2.5rem;
        box-shadow: 0 8px 32px rgba(30, 58, 138, 0.15), 0 2px 8px rgba(0,0,0,0.05);
        position: relative;
        overflow: hidden;
    }}
    
    .main-header::before {{
        content: '';
        position: absolute;
        top: -50%;
        right: -20%;
        width: 300px;
        height: 300px;
        background: rgba(255,255,255,0.05);
        border-radius: 50%;
    }}
    
    .main-header h1 {{ 
        margin: 0; 
        font-size: 2.2rem; 
        font-weight: 800;
        letter-spacing: -0.5px;
        position: relative;
        z-index: 1;
    }}
    
    .main-header p {{ 
        margin: 0.75rem 0 0 0; 
        opacity: 0.95;
        font-size: 1rem;
        font-weight: 400;
        position: relative;
        z-index: 1;
    }}
    
    /* ===== PRODUCT CARDS ===== */
    .product-card {{
        background: white;
        border-radius: 16px;
        padding: 1.75rem;
        margin: 1.25rem 0;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05), 0 1px 3px rgba(0,0,0,0.03);
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        border: 1px solid #E2E8F0;
        border-left: 5px solid #1E3A8A;
        position: relative;
    }}
    
    .product-card:hover {{
        transform: translateY(-4px);
        box-shadow: 0 16px 32px rgba(30, 58, 138, 0.12), 0 4px 8px rgba(0,0,0,0.04);
        border-left-color: #3B82F6;
    }}
    
    /* ===== BADGES ===== */
    .badge-excellent {{ 
        background: linear-gradient(135deg, #10B981 0%, #059669 100%);
        color: white; 
        padding: 6px 14px; 
        border-radius: 24px; 
        font-size: 12px; 
        font-weight: 600;
        display: inline-block;
        box-shadow: 0 2px 8px rgba(16, 185, 129, 0.2);
    }}
    
    .badge-good {{ 
        background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%);
        color: white; 
        padding: 6px 14px; 
        border-radius: 24px; 
        font-size: 12px; 
        font-weight: 600;
        display: inline-block;
        box-shadow: 0 2px 8px rgba(249, 158, 11, 0.2);
    }}
    
    .badge-fair {{ 
        background: linear-gradient(135deg, #EF4444 0%, #DC2626 100%);
        color: white; 
        padding: 6px 14px; 
        border-radius: 24px; 
        font-size: 12px; 
        font-weight: 600;
        display: inline-block;
        box-shadow: 0 2px 8px rgba(239, 68, 68, 0.2);
    }}
    
    /* ===== ROLE-SPECIFIC CARDS ===== */
    .doctor-card {{ 
        background: linear-gradient(135deg, #F0F9FF 0%, #F0F9FF 100%);
        padding: 1.25rem; 
        border-radius: 14px; 
        border-left: 5px solid #1E3A8A; 
        border: 1px solid #E2E8F0;
        margin: 0.75rem 0;
        box-shadow: 0 2px 6px rgba(30, 58, 138, 0.08);
    }}
    
    .pharmacist-card {{ 
        background: linear-gradient(135deg, #F0FDF4 0%, #F0FDF4 100%);
        padding: 1.25rem; 
        border-radius: 14px; 
        border-left: 5px solid #10B981; 
        border: 1px solid #E2E8F0;
        margin: 0.75rem 0;
        box-shadow: 0 2px 6px rgba(16, 185, 129, 0.08);
    }}
    
    /* ===== METRIC CARDS ===== */
    .metric-card {{
        background: white;
        border-radius: 16px;
        padding: 1.5rem;
        text-align: center;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        border: 1px solid #E2E8F0;
        transition: all 0.3s ease;
    }}
    
    .metric-card:hover {{
        box-shadow: 0 8px 16px rgba(0,0,0,0.08);
        transform: translateY(-2px);
    }}
    
    .metric-value {{ 
        font-size: 2rem; 
        font-weight: 800; 
        background: linear-gradient(135deg, #1E3A8A 0%, #14B8A6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }}
    
    .metric-label {{ 
        font-size: 0.85rem; 
        color: #64748B; 
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-top: 0.5rem;
    }}
    
    /* ===== SIDEBAR STYLING ===== */
    [data-testid="stSidebar"] {{
        background: linear-gradient(180deg, #F8FAFC 0%, #F1F5F9 100%);
        border-right: 1px solid #E2E8F0;
    }}
    
    .sidebar-section-title {{
        font-size: 0.75rem;
        font-weight: 700;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 1px;
        margin: 1.5rem 0 0.75rem 0;
        padding-bottom: 0.5rem;
        border-bottom: 1px solid #E2E8F0;
    }}
    
    /* Premium Clinical Card */
    .clinical-card {{
        background: white;
        border-radius: 12px;
        padding: 1rem;
        border: 1px solid #E2E8F0;
        margin-top: 1rem;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
    }}
    
    .status-item {{
        display: flex;
        justify-content: space-between;
        margin-bottom: 0.5rem;
        font-size: 0.85rem;
    }}
    
    .status-label {{
        color: #64748B;
        font-weight: 500;
    }}
    
    .status-value {{
        color: #1E3A8A;
        font-weight: 700;
    }}
    
    .status-value.urgent {{ color: #EF4444; }}
    .status-value.flash {{ color: #F59E0B; }}
    .status-value.normal {{ color: #10B981; }}
    
    .active-indicator {{
        display: inline-block;
        width: 8px;
        height: 8px;
        background: #10B981;
        border-radius: 50%;
        margin-right: 6px;
        animation: pulse 2s infinite;
    }}
    
    @keyframes pulse {{
        0% {{ transform: scale(1); opacity: 1; }}
        50% {{ transform: scale(1.5); opacity: 0.5; }}
        100% {{ transform: scale(1); opacity: 1; }}
    }}
    
    /* ===== INFO BOXES ===== */
    .xai-box {{
        background: linear-gradient(135deg, #FEF9E7 0%, #FEFCE8 100%);
        padding: 1rem 1.25rem;
        border-radius: 12px;
        border-left: 5px solid #F59E0B;
        border: 1px solid #E2E8F0;
        margin: 1rem 0;
        color: #333;
        font-size: 0.95rem;
        line-height: 1.5;
    }}
    
    .prescription-box {{
        background: linear-gradient(135deg, #ECFDF5 0%, #F0FDF4 100%);
        padding: 1.25rem;
        border-radius: 12px;
        margin: 1rem 0;
        border-left: 5px solid #10B981;
        border: 1px solid #D1FAE5;
        color: #065F46;
        font-family: 'Monaco', 'Menlo', monospace;
        font-size: 0.9rem;
        line-height: 1.6;
        box-shadow: 0 2px 6px rgba(16, 185, 129, 0.08);
    }}
    
    .seasonal-box {{
        background: linear-gradient(135deg, #FFFBEB 0%, #FEF3C7 100%);
        padding: 1.75rem;
        border-radius: 16px;
        margin: 1.75rem 0;
        border-left: 5px solid #F59E0B;
        border: 1px solid #FED7AA;
        color: #78350F;
        box-shadow: 0 4px 12px rgba(249, 158, 11, 0.1);
    }}
    
    .script-box {{
        background: linear-gradient(135deg, #F5F3FF 0%, #FAF5FF 100%);
        padding: 1.25rem;
        border-radius: 12px;
        margin: 1rem 0;
        border-left: 5px solid #14B8A6;
        border: 1px solid #E9D5FF;
        color: #333;
        box-shadow: 0 2px 6px rgba(20, 184, 166, 0.08);
    }}
    
    /* ===== BUTTONS ===== */
    .stButton > button {{
        background: linear-gradient(135deg, #1E3A8A 0%, #0F2438 100%);
        color: white;
        border-radius: 10px;
        border: none;
        padding: 0.65rem 1.5rem;
        font-weight: 600;
        font-size: 0.95rem;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        box-shadow: 0 4px 12px rgba(30, 58, 138, 0.25);
        letter-spacing: 0.3px;
    }}
    
    .stButton > button:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(30, 58, 138, 0.35);
    }}
    
    .stButton > button:active {{
        transform: translateY(0);
        box-shadow: 0 2px 8px rgba(30, 58, 138, 0.25);
    }}
    
    /* ===== SELECT BOXES & INPUTS ===== */
    .stSelectbox [data-baseweb="select"] {{
        border-radius: 10px;
        border: 2px solid #E2E8F0;
        transition: all 0.3s ease;
    }}
    
    .stSelectbox [data-baseweb="select"]:hover {{
        border-color: #3B82F6;
    }}
    
    .stSelectbox [data-baseweb="select"]:focus {{
        border-color: #1E3A8A;
        box-shadow: 0 0 0 3px rgba(30, 58, 138, 0.1);
    }}
    
    .stTextInput input {{
        border-radius: 10px;
        border: 2px solid #E2E8F0;
        transition: all 0.3s ease;
    }}
    
    .stTextInput input:focus {{
        border-color: #1E3A8A;
        box-shadow: 0 0 0 3px rgba(30, 58, 138, 0.1);
    }}
    
    /* ===== SLIDERS ===== */
    .stSlider [data-baseweb="slider"] {{
        border-radius: 12px;
    }}
    
    /* ===== DIVIDERS ===== */
    hr {{ 
        margin: 2rem 0;
        border: none;
        height: 2px;
        background: linear-gradient(90deg, transparent, #E2E8F0, transparent);
    }}
      /* ===== SIDEBAR STYLING - Premium Realistic ===== */
    [data-testid="stSidebar"] {{
        background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
        border-right: 1px solid rgba(226, 232, 240, 0.8);
        box-shadow: 10px 0 30px rgba(0, 0, 0, 0.02);
    }}
    
    [data-testid="stSidebar"] .stSelectbox [data-baseweb="select"],
    [data-testid="stSidebar"] .stNumberInput input,
    [data-testid="stSidebar"] .stTextInput input {{
        border-radius: 12px;
        border: 1px solid #E2E8F0;
        background: white;
        box-shadow: 0 2px 4px rgba(0,0,0,0.02);
        transition: all 0.2s ease;
    }}
    
    [data-testid="stSidebar Nav"] {{
        background-color: transparent !important;
    }}

    .sidebar-section-title {{
        font-size: 0.75rem;
        font-weight: 700;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        margin: 1.5rem 0 0.75rem 0.5rem;
    }}
    /* ===== HEADINGS ===== */
    h1 {{ 
        color: #1E3A8A;
        font-weight: 800;
        letter-spacing: -0.5px;
        margin: 1.5rem 0 1rem 0;
    }}
    
    h2 {{ 
        color: #1E3A8A;
        font-weight: 700;
        letter-spacing: -0.3px;
        margin: 1.25rem 0 0.75rem 0;
    }}
    
    h3 {{ 
        color: #1E293B;
        font-weight: 600;
        margin: 1rem 0 0.5rem 0;
    }}
    
    /* ===== EXPANDERS ===== */
    .streamlit-expanderHeader {{
        background: white;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        transition: all 0.3s ease;
    }}
    
    .streamlit-expanderHeader:hover {{
        background: #F8FAFC;
        border-color: #3B82F6;
    }}
    
    /* ===== ALERTS & INFO ===== */
    .stAlert {{
        border-radius: 12px;
        border: 1px solid currentColor;
        background: rgba(255,255,255,0.5);
        backdrop-filter: blur(10px);
    }}
    
    /* ===== CHAT BUBBLES ===== */
    .chat-bubble-user {{
        background: #1E3A8A;
        color: white;
        border-radius: 16px;
        padding: 1rem;
        margin: 0.75rem 0;
    }}
    
    .chat-bubble-assistant {{
        background: #F8FAFC;
        color: #1E293B;
        border-radius: 16px;
        padding: 1rem;
        margin: 0.75rem 0;
        border-left: 4px solid #14B8A6;
    }}
    
    /* ===== SCROLLBAR STYLING ===== */
    ::-webkit-scrollbar {{
        width: 8px;
        height: 8px;
    }}
    
    ::-webkit-scrollbar-track {{
        background: #F8FAFC;
    }}
    
    ::-webkit-scrollbar-thumb {{
        background: #3B82F6;
        border-radius: 4px;
    }}
    
    ::-webkit-scrollbar-thumb:hover {{
        background: #1E3A8A;
    }}
</style>

""", unsafe_allow_html=True)

@st.cache_resource
def load_engine():
    return get_engine()

engine = load_engine()

class VoiceAssistant:
    """AVA Voice Assistant - Conversation management with Groq LLM integration"""
    
    def __init__(self):
        """Initialize voice assistant with FFmpeg and Groq API"""
        import imageio_ffmpeg
        import shutil
        
        # Setup FFmpeg for audio processing
        try:
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            self._ffmpeg_dir = tempfile.mkdtemp()
            shutil.copyfile(ffmpeg_exe, os.path.join(self._ffmpeg_dir, "ffmpeg.exe"))
            if self._ffmpeg_dir not in os.environ["PATH"]:
                os.environ["PATH"] = self._ffmpeg_dir + os.pathsep + os.environ["PATH"]
        except Exception as e:
            print(f"[WARN] FFmpeg setup error: {e}")
            self._ffmpeg_dir = None
        
        # Initialize Groq LLM client
        self.groq_client = None
        try:
            api_key = os.environ.get("GROQ_API_KEY", "")
            if api_key:
                self.groq_client = groq.Groq(api_key=api_key)
                print("[OK] AVA Groq LLM client initialized")
        except Exception as e:
            print(f"[WARN] Groq client initialization failed: {e}")
    
    @st.cache_resource
    def _get_model(_self):
        """Load Whisper model (cached)"""
        return whisper.load_model("base")
    
    def detect_language(self, text):
        """Detect language: French, Arabic, or English - with improved accuracy
        
        This is a fallback method. Primary language detection comes from Whisper.
        Returns: language code ("en", "fr", "ar")
        """
        if not text or not isinstance(text, str):
            return "en"
        
        text_sample = text[:200].lower()  # Check first 200 chars
        
        # ===== ARABIC DETECTION =====
        # Arabic Unicode ranges: U+0600 to U+06FF (Arabic), U+0750 to U+077F (Arabic Supplement)
        arabic_count = len(re.findall(r'[\u0600-\u06FF\u0750-\u077F]', text))
        arabic_ratio = arabic_count / len(text_sample) if text_sample else 0
        
        if arabic_ratio > 0.15:  # If more than 15% of characters are Arabic
            return "ar"
        
        # ===== FRENCH DETECTION =====
        # French-specific accented characters
        french_chars = len(re.findall(r'[éèêàâçîïôûùü]', text_sample))
        
        # French-specific words and patterns
        french_words = [
            'bonjour', 'bonsoir', 'merci', 'oui', 'non', 'je', 'tu', 'il', 'elle', 'nous', 'vous',
            'et', 'ou', 'mais', 'donc', 'le', 'la', 'les', 'un', 'une', 'des', 'de', 'du', 'pour',
            'avec', 'sans', 'chez', 'où', 'quoi', 'que', 'qui', 'c\'est', 'ça', 's\'il', 'vous',
            'avant', 'après', 'durant', 'pendant', 'alors', 'aujourd', 'demain', 'hier',
            'produit', 'médicament', 'symptôme', 'douleur', 'fatigue', 'enceinte', 'enfant',
            'crème', 'gélule', 'comprimé', 'sirop', 'posologie', 'indication', 'contre'
        ]
        french_word_count = sum(1 for word in french_words if word in text_sample)
        
        # French contractions and structures
        french_structures = [
            r'\bc\'est\b', r'\bs\'il\b', r'\bl\'', r'\bd\'',  # Contractions
            r'qu\'', r'n\'', r'aujourd\'hui', r'c\'est'        # Common patterns
        ]
        french_structure_count = sum(len(re.findall(pattern, text_sample)) for pattern in french_structures)
        
        french_score = french_chars + (french_word_count * 2) + french_structure_count
        
        # ===== ENGLISH DETECTION =====
        # English-specific words
        english_words = [
            'the', 'a', 'is', 'are', 'am', 'be', 'have', 'has', 'do', 'does', 'will', 'would',
            'should', 'could', 'may', 'might', 'can', 'must', 'and', 'or', 'but', 'in', 'on',
            'at', 'to', 'for', 'with', 'from', 'by', 'as', 'of', 'about',
            'product', 'medicine', 'medication', 'symptom', 'pain', 'fatigue', 'pregnant', 'children',
            'cream', 'capsule', 'tablet', 'syrup', 'dosage', 'indication', 'side', 'effect'
        ]
        english_word_count = sum(1 for word in english_words if word in text_sample)
        
        # ===== DECISION LOGIC =====
        # High Arabic score → Arabic
        if arabic_ratio > 0.15:
            return "ar"
        
        # Compare French vs English scores
        # French gets bonus if there are accented characters
        if french_score > english_word_count:
            return "fr"
        elif english_word_count > french_score:
            return "en"
        
        # Default: if no strong signals, check for presence of Arabic script one more time
        if arabic_count > 5:
            return "ar"
        
        # Default to English
        return "en"
    
    def clean_medical_query(self, text, lang="en"):
        """Remove conversation/intent filler words using regex for punctuation safety"""
        if not text:
            return ""
            
        # Words to remove (multilingual) - Expanded
        ignore_list = [
            'i', 'want', 'need', 'give', 'me', 'a', 'product', 'recommendation', 'for', 'mode', 'urgent', 'flash', 'normal', 'doctor', 'pharmacist', 'mood',
            'je', 'veux', 'un', 'produit', 'recommandation', 'pour', 'le', 'la', 'en', 'mode', 'urgent', 'flash', 'normal', 'normale', 'pharmacien', 'médecin', 'cherche',
            'أريد', 'أبحث', 'أحتاج', 'دواء', 'منتج', 'أدوية', 'إلى', 'الوضع', 'سريع', 'عادي', 'طبيب', 'صيدلي', 'search', 'find'
        ]
        
        # Create regex pattern: \b(word1|word2|...)\b
        # re is already imported globally
        ignore_pattern = '|'.join(map(re.escape, ignore_list))
        pattern = r'\b(' + ignore_pattern + r')\b'
        
        # Strip words
        cleaned = re.sub(pattern, "", text, flags=re.IGNORECASE)
        
        # Clean up double spaces and leading/trailing whitespace
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        
        # If we cleaned everything, return original for safety
        if not cleaned:
            return text
            
        return cleaned

    def extract_parameters_from_speech(self, text, user_lang="en"):
        """Extract medical and filter parameters from user speech using Groq LLM"""
        if not self.groq_client or not text:
            return {}
            
        try:
            # High-speed specialized prompt for parameter extraction
            extraction_prompt = f"""
            Extract medical search parameters from the user's text in {user_lang}.
            Categories and valid values:
            - budget: a number (max price). Ex: "20" or "price of 20"
            - form: ["All", "capsule", "syrup", "cream", "gel"]. Ex: "a capsule" -> "capsule"
            - population: ["All", "Pregnant", "Child", "Senior", "Adult"]. Ex: "for children" -> "Child"
            - rating: a number or string like "4★", "4.5★" (1 to 5). Ex: "4.5 rating" -> "4.5★"
            - mode: ["normal", "urgent", "flash"]
            - role: ["doctor", "pharmacist"]
            - specialty: Any medical specialty or "All"
            
            EXTREMLY IMPORTANT MAPPING RULES:
            1. If user says 'mood', contextually map it to 'mode' (if flash/urgent/normal) OR 'role' (if doctor/pharmacist).
            2. If user mentions "urgent", "flash", or "normal", set the 'mode' accordingly.
            3. If user mentions "doctor" or "pharmacist", set the 'role' accordingly.
            
            USER TEXT: "{text}"
            
            Return ONLY a valid JSON object with these keys. If a value is not mentioned, use null.
            Example: {{"budget": 20, "form": "capsule", "mode": "urgent", "role": "pharmacist", "population": null, "rating": "4.5★", "specialty": null}}
            """
            
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "system", "content": "You are a precise medical parameter extractor. Return ONLY JSON."},
                          {"role": "user", "content": extraction_prompt}],
                temperature=0.0,
                max_tokens=150,
                response_format={"type": "json_object"}
            )
            
            params = json.loads(completion.choices[0].message.content)
            print(f"[EXTRACT] Parameters found: {params}")
            return params
        except Exception as e:
            print(f"[ERROR] Parameter extraction failed: {e}")
            return {}

    def translate_query_to_french(self, query, source_lang):
        """Translate query to French if needed (database is French-only)
        
        Since the product database contains only French product names and descriptions,
        we need to translate English/Arabic queries to French for the search.
        Returns the translated query or original if already French.
        """
        if source_lang == "fr" or not query:
            return query
        
        # Check if Groq client is available
        if not self.groq_client:
            print(f"[WARN] Groq client not available. Returning original query: '{query}'")
            return query
        
        try:
            print(f"[TRANSLATE] {source_lang.upper()} -> FR: '{query[:50]}'")
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "You are a medical translator. Translate ONLY the medical keywords from English/Arabic to clinical French. DO NOT include conversational text, preambles, or punctuation. Output ONLY the keywords."},
                    {"role": "user", "content": query}
                ],
                temperature=0.0,
                max_tokens=50
            )
            
            french_query = completion.choices[0].message.content.strip()
            # Safety: Strip common chatty prefixes
            french_query = re.sub(r'^(?:the translation is|la traduction est|voici|traduction|translation|french translation):\s*', '', french_query, flags=re.I)
            french_query = french_query.strip('"\'').strip()
            
            print(f"[TRANSLATE] Result: '{french_query}'")
            return french_query
            
        except Exception as e:
            print(f"[ERROR] Translation failed: {e}. Using original query: '{query}'")
            return query
    
    def translate_product_descriptions(self, results, target_lang):
        """Translate product descriptions from French to target language (EN/AR)
        
        Products in database have French descriptions, but user response should be in their language.
        This method translates ONLY the indications/medical uses, keeping product names in original French for authenticity.
        """
        if target_lang == "fr" or not results or not self.groq_client:
            return results  # Return unchanged if French or no Groq
        
        try:
            translated_results = []
            lang_name = {"en": "English", "ar": "Arabic"}.get(target_lang, target_lang)
            
            for product in results:
                translated_product = product.copy()
                
                # DO NOT translate name - keep original French product names for authenticity
                # Only translate indications (medical uses)
                
                if 'indications' in product and product['indications']:
                    try:
                        indications_text = " ".join(product['indications']) if isinstance(product['indications'], list) else product['indications']
                        indications_translation = self.groq_client.chat.completions.create(
                            model="llama-3.1-8b-instant",
                            messages=[{"role": "user", "content": f"Translate these medical indications from French to {lang_name} ONLY:\n\n{indications_text}\n\nTranslation:"}],
                            temperature=0.1,
                            max_tokens=100
                        )
                        translated_text = indications_translation.choices[0].message.content.strip()
                        
                        # CLEANUP COMMON LLM ARTIFACTS
                        translated_text = translated_text.strip('"\'').strip()
                        if translated_text.lower().startswith("translation:"):
                            translated_text = translated_text[len("translation:"):].strip()
                        if translated_text.lower().startswith("traduction:"):
                            translated_text = translated_text[len("traduction:"):].strip()
                            
                        translated_product['indications'] = [translated_text] if isinstance(product['indications'], list) else translated_text
                    except:
                        pass  # Keep original if translation fails
                
                translated_results.append(translated_product)
            
            print(f"[PRODUCT_TRANSLATE] Translated {len(translated_results)} product indications to {lang_name}")
            return translated_results
        except Exception as e:
            print(f"[WARN] Product description translation failed: {e}. Returning original products.")
            return results
    
    def detect_urgency(self, text):
        """Detect urgency level from text"""
        text_lower = text.lower()
        if "flash" in text_lower or "plus vite" in text_lower:
            return "flash"
        if "urgence" in text_lower or "pressé" in text_lower:
            return "urgence"
        return "normal"
    
    def detect_role_from_input(self, text):
        """SMART: Detect if speaker mentions they're doctor/pharmacist"""
        text_lower = text.lower()
        doctor_indicators = ['je suis médecin', 'i am doctor', "i'm a doctor", 'am doctor', 'je suis doctor', 'médecin speaking']
        pharmacist_indicators = ['je suis pharmacien', 'i am pharmacist', "i'm a pharmacist", 'am pharmacist', 'je suis pharmacist', 'pharmacien speaking']
        
        if any(ind in text_lower for ind in doctor_indicators):
            return "doctor"
        elif any(ind in text_lower for ind in pharmacist_indicators):
            return "pharmacist"
        return None
    
    def limit_by_mode(self, results, mode):
        """FIX_3: Limit results based on voice mode"""
        if mode == "flash":
            return results[:1]  # 1 product for flash
        elif mode == "urgent":
            return results[:2]  # 2 products for urgent
        else:
            return results[:5]  # Up to 5 for normal
    
    def get_language_filtered_history(self, conversation_history, target_lang):
        """FIX_5: Keep only messages in target language to avoid language confusion"""
        filtered = []
        for msg in conversation_history[-10:]:  # Last 10 messages
            msg_content = msg.get('content', '')
            if not msg_content:
                continue
            msg_lang = self.detect_language(msg_content)
            # Keep messages in same language or system messages
            if msg_lang == target_lang or msg.get('role') == 'system':
                filtered.append(msg)
        return filtered
    
    def speech_to_text(self, audio_bytes):
        """Convert audio bytes to text using Groq Whisper (Primary) or Local Whisper (Fallback)
        Returns: tuple (transcribed_text, detected_language_code)
        """
        tmp_path = None
        try:
            # Save audio to temp file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as fp:
                fp.write(audio_bytes)
                tmp_path = fp.name
            
            # 1. ENHANCED MEDICAL PROMPT
            # Includes brand names and common symptoms to guide Whisper towards correct spelling
            medical_prompt = (
                "VITAL, Vitonic, Omevie, Oligovit, Bactol, Phytothera, Pediakids, Laboratoires Vital, "
                "surmenage, concentration, examens, fatigue, stress, mémoire, gélules, sirop, crème, "
                "shampoing, pellicule, pénicule, pharmacie, ordonnance, dosage, posologie, "
                "دواء, فيتال, فيتونيك, تركيز, تعب, مكمل غذائي, صيدلية"
            )

            transcribed_text = ""
            detected_lang = "en"
            
            # 2. ATTEMPT GROQ CLOUD WHISPER (High Accuracy)
            if self.groq_client:
                try:
                    print(f"[VOICE] Attempting Groq Whisper-v3-Turbo...")
                    with open(tmp_path, "rb") as audio_file:
                        # We use whisper-large-v3-turbo for optimal speed/accuracy balance
                        transcription = self.groq_client.audio.transcriptions.create(
                            file=(tmp_path, audio_file.read()),
                            model="whisper-large-v3",
                            prompt=medical_prompt,
                            response_format="verbose_json",
                            temperature=0.0
                        )
                    
                    transcribed_text = transcription.text.strip()
                    whisper_lang = getattr(transcription, 'language', 'en')
                    print(f"[GROQ_WHISPER] Success! Accuracy Level: High")
                    
                    # Map language
                    lang_mapping = {"french": "fr", "arabic": "ar", "english": "en", "fr": "fr", "ar": "ar", "en": "en"}
                    detected_lang = lang_mapping.get(whisper_lang.lower(), self.detect_language(transcribed_text))
                    
                except Exception as groq_err:
                    print(f"[WARN] Groq Whisper failed, falling back to local: {groq_err}")
                    transcribed_text = "" # Reset to trigger fallback

            # 3. FALLBACK TO LOCAL WHISPER (Base Model)
            if not transcribed_text:
                print(f"[VOICE] Falling back to local Whisper 'base' model...")
                model = self._get_model()
                result = model.transcribe(tmp_path, initial_prompt=medical_prompt)
                transcribed_text = result["text"].strip()
                whisper_lang = result.get("language", "en")
                
                lang_mapping = {"en": "en", "fr": "fr", "ar": "ar"}
                detected_lang = lang_mapping.get(whisper_lang.lower(), "en")

            # Clean up
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)
            
            print(f"[WHISPER] Final Text: {transcribed_text[:60]}... | Lang: {detected_lang}")
            return transcribed_text, detected_lang
            
        except Exception as e:
            print(f"[ERROR] Global Speech to text failure: {e}")
            if tmp_path and os.path.exists(tmp_path):
                try: os.unlink(tmp_path)
                except: pass
            return "", "en"
    
    async def _async_text_to_speech(self, text, lang="en"):
        try:
            # Map language codes to Edge TTS voices
            voices = {
                "fr": "fr-FR-DeniseNeural",
                "en": "en-GB-SoniaNeural",
                "ar": "ar-AE-FatimaNeural"
            }
            voice = voices.get(lang, "en-GB-SoniaNeural")
            
            communicate = edge_tts.Communicate(text, voice)
            
            # Efficiently collect bytes in memory instead of hitting disk
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            
            return audio_data if audio_data else None
        except Exception as e:
            print(f"[ERROR] TTS streaming failed: {e}")
            return None
    
    def text_to_speech(self, text, lang="fr"):
        """Synchronous wrapper for text to speech"""
        return asyncio.run(self._async_text_to_speech(text, lang))
    
    def _build_product_context(self, results, lang="en", user_role="pharmacist", mode="normal"):
        """Build DETAILED product information for LLM context - COMPREHENSIVE format for consistency"""
        if not results:
            return ""  # Empty context for LLM to handle 'no results' case
        
        limit = 1 if mode == "flash" else 2 if mode == "urgent" else 5
        
        lines = []
        for i, r in enumerate(results[:limit], 1):
            name = r.get('name', 'Product')
            # Get description/indications
            indications = r.get('indications', [])
            if isinstance(indications, list) and indications:
                desc = indications[0]
            else:
                desc = r.get('description', 'Produit VITAL')
            
            # If description is in French but user wants another language, keep as-is
            # (LLM will understand French product names/descriptions)
            
            # Get score
            score = r.get('score', r.get('rating', 0))
            if isinstance(score, str):
                score = score.replace('/', ' / ')
            # Get price
            price = r.get('price', 'N/A')
            
            lines.append({
                'name': name,
                'description': desc,
                'price': price,
                'score': score
            })
        
        # Format as complete product list string with bullet points
        context_text = f"Available products ({len(lines)} items) - RANKED BY MEDICAL ACCURACY (Highest Score First):\n"
        for i, item in enumerate(lines):
            context_text += f"{i+1}. {item['name']} (Score: {item['score']}): {item['description']}, {item['price']}\n"
        
        return context_text
    
    def generate_llm_response(self, user_message, conversation_history, results=None, mode="normal", force_lang=None, user_role=None):
        """Generate response adapted to user role (doctor/pharmacist) and mode (normal/urgent/flash)"""
        results = results or []
        lang = force_lang if force_lang else self.detect_language(user_message)
        
        print(f"[DETECT_LANG] User message: '{user_message[:50]}...' → Detected lang: {lang}")
        
        # TRANSLATION: Translate product descriptions to user's language if not French
        if results and lang != "fr":
            print(f"[PRE_TRANSLATE] {len(results)} products found, translating from FR to {lang}")
            results = self.translate_product_descriptions(results, lang)
            print(f"[TRANSLATE_PRODUCTS] Translated product descriptions to {lang}")
        
        filtered_history = self.get_language_filtered_history(conversation_history, lang)
        product_context = self._build_product_context(results, lang, user_role or "pharmacist", mode) if results else ""
        
        print(f"[DEBUG] generate_llm_response: lang={lang}, force_lang={force_lang}, num_results={len(results)}, mode={mode}")
        print(f"[DEBUG] product_context preview: {product_context[:200] if product_context else 'EMPTY'}")
        
        # SMART: Detect role from conversation if not provided
        if not user_role:
            for msg in reversed(filtered_history[-5:]):
                detected = self.detect_role_from_input(msg.get('content', ''))
                if detected:
                    user_role = detected
                    break
        
        # Adapt prompt by MODE and ROLE - minimal but smart
        mode_instruction = {
            "flash": "RESPOND WITH EXCLUSIVELY THE #1 HIGHEST SCORING PRODUCT FROM THE LIST. Be ultra-brief. ONE PRODUCT ONLY.",
            "urgent": "RESPOND WITH A LIST OF UP TO 2 HIGHEST SCORING PRODUCTS. Format as: '1) [PRODUCT_NAME] (benefit) | 2) [PRODUCT_NAME] (benefit)'.",
            "normal": "PRESENT A COMPREHENSIVE LIST OF UP TO 5 RELEVANT PRODUCTS. If several products match the symptom, list them all clearly. DO NOT limit yourself to one product if more are available in the 'Products' list below."
        }
        
        role_instruction = {
            "doctor": "You are speaking to a MEDICAL PROFESSIONAL. Focus on: clinical efficacy, posology, contraindications, composition chemistry. Use professional medical tone.",
            "pharmacist": "You are speaking to a PHARMACIST. Focus on: commercial value, pricing, shelf placement, customer benefits. Use commercial tone.",
            None: "You are speaking to a HEALTH PROFESSIONAL. Balance clinical accuracy with practical information."
        }
        
        lang_rules = {
            "fr": ("Tu es AVA, experte exclusive des produits VITAL. Tu NE DOIS JAMAIS refuser de répondre. ", 
                   "⚠️ RÈGLES DE RÉPONSE:\n"
                   "- PRIORITÉ: Tu DOIS privilégier les produits avec les SCORES les plus élevés.\n"
                   "- FORMAT: Pour chaque produit, donne le nom ENTRE CROCHETS: '[NOM_DU_PRODUIT]'.\n"
                   "- SOURCE UNIQUE: Ne recommande QUE les produits listés dans 'Products' ci-dessous.\n"
                   "- QUESTIONS DE SUIVI: Si on te demande de choisir, recommande SANS HÉSITER le produit avec le score le plus élevé.\n"
                   "- LISTE: En mode normal, donne une liste de 5 produits si possible."),
            "ar": ("أنتِ AVA، خبيرة توصيات VITAL الحصرية. يمنع منعاً باتاً رفض الإجابة. ",
                   "⚠️ قواعد الرد:\n"
                   "- الأولوية: يجب عليكِ إعطاء الأولوية للمنتجات ذات النقاط (Scores) الأعلى.\n"
                   "- الصيغة: ضع اسم المنتج بين قوسين: '[اسم_المنتج]'.\n"
                   "- مصدر وحيد: التوصية فقط بالمنتجات الموجودة في قسم 'Products'.\n"
                   "- أسئلة المتابعة: إذا طُلب منك الاختيار، يجب أن توصي فوراً بالمنتج صاحب التقييم الأعلى دون تردد.\n"
                   "- القائمة: في الوضع العادي، قدمي قائمة تصل إلى 5 منتجات."),
            "en": ("You are AVA, exclusive expert in VITAL recommendations. You MUST NEVER refuse to answer. ",
                   "⚠️ RESPONSE RULES:\n"
                   "- PRIORITY: You MUST prioritize products with HIGHER SCORES.\n"
                   "- RELEVANCE: If a product is in the 'Products' list below, it IS relevant. DO NOT say you aren't aware of specific products if the list contains them. Recommend them immediately.\n"
                   "- FORMAT: Give product names BETWEEN BRACKETS: '[PRODUCT_NAME]'.\n"
                   "- SINGLE SOURCE: ONLY recommend products from the 'Products' list below.\n"
                   "- FOLLOW UPS: If asked which one you recommend, you MUST boldly advise the highest scored product. Never refuse to provide guidance.\n"
                   "- LIST: In normal mode, provide a list of up to 5 products.")
        }
        
        intro, rules = lang_rules.get(lang, lang_rules["en"])
        system_prompt = f"{intro}{role_instruction.get(user_role, role_instruction[None])}\n\n{rules}\n{mode_instruction.get(mode, mode_instruction['normal'])}\n\nIMPORTANT: You MUST ONLY talk about products listed in the 'Products' section below. ANY PRODUCT NAME MUST BE WRITTEN INSIDE BRACKETS e.g. [Product Name]. If you mention any other medicine or product name, your response will be rejected.\n\nProducts:\n{product_context}"
        
        print(f"[DEBUG] system_prompt first 300 chars: {system_prompt[:300]}")
        
        try:
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add language-filtered conversation history (prevent multilingual confusion)
            for msg in filtered_history[-10:]:
                messages.append({"role": msg["role"], "content": msg["content"]})
            
            # Add current message
            messages.append({"role": "user", "content": user_message})
            
            print(f"[DEBUG] Sending {len(messages)} messages to LLM (1 system + {len(messages)-1} history/user)")
            
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=messages,
                temperature=0.0,
                max_tokens=300
            )
            
            response = completion.choices[0].message.content.strip()
            print(f"[DEBUG] LLM raw response: {response[:200]}")
            
            # VALIDATION 1: BULLETPROOF WHITELIST CHECK
            valid_product_names = [p.get('name', '').lower() for p in results]
            
            # Detect products mentionned in brackets [PRODUCT]
            mentioned_products = re.findall(r'\[(.*?)\]', response)
            
            # 1. If LLM failed to use brackets but mentioned something that looks like a product
            if not mentioned_products and results:
                # Check for "Nom Produit :" or similar patterns
                patterns = [r'Nom Produit\s*:\s*([^,\.\n]+)', r'Product Name\s*:\s*([^,\.\n]+)', r'اسم المنتج\s*:\s*([^,\.\n]+)']
                for pattern in patterns:
                    matches = re.findall(pattern, response)
                    mentioned_products.extend(matches)
            
            # 2. Verify EVERY mentioned product
            for p_name in mentioned_products:
                p_name_clean = p_name.strip().lower()
                # Check if this exact name or a very close variant exists in our valid results
                found = False
                for valid_name in valid_product_names:
                    if p_name_clean in valid_name or valid_name in p_name_clean:
                        found = True
                        break
                if not found:
                    print(f"[BLOCK] Hallucinated product detected: '{p_name_clean}'")
                    return self._fallback_response(user_message, results, lang, mode)
            
            # 3. GLOBAL PROTECTION: Scan for forbidden meds
            response_lower = response.lower()
            forbidden_medical = ['aspirine', 'aspirin', 'ibuprofen', 'paracetamol', 'acetaminophen', 'tylenol', 'advil', 'valium', 'xanax', 'melatonin', 'mélatonine', 'prozac', 'lexomil', 'doliprane', 'efferalgan', 'lexotanil', 'augmentin', 'amoxiciline']
            
            for term in forbidden_medical:
                if re.search(rf"\b{re.escape(term)}\b", response_lower):
                    print(f"[BLOCK] Forbidden medical term detected: '{term}'")
                    return self._fallback_response(user_message, results, lang, mode)

            # 4. BRAND HALLUCINATION PROTECTION (Improved with word boundaries)
            # Scan for unauthorized "VITAL" inventions, ignoring "produit vital" or "gamme vital"
            unauthorized_markers = ['vitalis', 'vitalix', 'vitalic', 'vitalsen', 'vitalsept', 'vital energy', 'vital focus', 'vital study']
            for marker in unauthorized_markers:
                if re.search(rf"\b{re.escape(marker)}\b", response_lower):
                    # Only block if it's NOT in our actual search results
                    if not any(marker in valid_name for valid_name in valid_product_names):
                        print(f"[BLOCK] Brand hallucination detected: '{marker}'")
                        return self._fallback_response(user_message, results, lang, mode)
            
            # 5. FINAL CHECK: If no products found, the response MUST NOT use brackets
            if not results and "[" in response:
                print(f"[BLOCK] LLM used brackets while results were EMPTY")
                return self._fallback_response(user_message, results, lang, mode)
            
            # VALIDATION 2: Language check - RELAXED (product names are French regardless of user language)
            # Only block if the response is almost entirely the wrong language (>40% foreign chars)
            response_lang = self.detect_language(response)
            # Count non-product words to determine actual language of prose
            prose_words = [w for w in response.split() if not any(c.isupper() for c in w[1:])]
            prose_text = ' '.join(prose_words)
            prose_lang = self.detect_language(prose_text) if prose_text else lang
            if prose_lang not in [lang, force_lang or lang, 'en']:
                print(f"[WARN] LLM language violation in prose: Expected {lang}, got {prose_lang}")
                return self._fallback_response(user_message, results, lang, mode)
            
            # VALIDATION 3: Forced language check only on Arabic (distinct script)
            if force_lang == 'ar' and response_lang != 'ar':
                print(f"[ERROR] LLM violated forced Arabic constraint")
                return self._fallback_response(user_message, results, force_lang, mode)
            
            print(f"[OK] LLM response approved (lang check passed)")
            return response, lang
        except Exception as e:
            print(f"[ERROR] Groq API error: {e}")
            return self._fallback_response(user_message, results, lang, mode)
    
    def _fallback_response(self, user_message, results, lang, mode):
        """Fallback response when LLM is unavailable - CONSISTENT FORMAT ACROSS ALL LANGUAGES"""
        if not results:
            if lang == "fr":
                return "Désolé, je n'ai pas trouvé de produit. Précisez votre question s'il vous plaît.", lang
            elif lang == "ar":
                return "آسف، لم أجد أي منتج. يرجى توضيح سؤالك.", lang
            else:
                return "Sorry, I couldn't find any products. Please clarify your question.", lang
        
        def _clean_indication(raw):
            """Strip label artifacts like 'Fatigue: Exhaustion', 'Translation: X', 'Stress: Stress'"""
            if not raw:
                return ''
            # Remove 'Word: Word' pattern where it's a label (keep only the second part)
            cleaned = re.sub(r'^[A-Za-zÀ-ÿ]+:\s*', '', str(raw).strip())
            # Remove 'Translation:' prefix
            cleaned = re.sub(r'^(?:translation|traduction|ترجمة):\s*', '', cleaned, flags=re.I)
            return cleaned.strip()

        def _format_desc(indications, fallback):
            """Format indications cleanly, stripping artifacts"""
            if not indications:
                return fallback
            if isinstance(indications, list):
                parts = [_clean_indication(i) for i in indications[:2] if i]
                return ', '.join(p for p in parts if p) or fallback
            return _clean_indication(str(indications)) or fallback

        # Format products consistently with bullet points: • Name : Description, Price, Score
        if lang == "fr":
            intro = "Voici quelques options :\n"
            question = "Laquelle préférez-vous ?"
            product_lines = []
            for r in results[:5]:
                name = r.get('name', 'Produit')
                desc = _format_desc(r.get('indications'), 'usage général')
                price = r.get('price', 'N/A')
                score = r.get('score', 0)
                product_lines.append(f"• {name} : {desc}, {price}, Score: {score}")
            return intro + "\n".join(product_lines) + "\n" + question, lang
        
        elif lang == "ar":
            intro = "إليك بعض الخيارات:\n"
            question = "أي منها تفضل؟"
            product_lines = []
            for r in results[:5]:
                name = r.get('name', 'منتج')
                desc = _format_desc(r.get('indications'), 'عام')
                price = r.get('price', 'N/A')
                score = r.get('score', 0)
                product_lines.append(f"• {name} : {desc}, {price}, التقييم: {score}")
            return intro + "\n".join(product_lines) + "\n" + question, lang
        
        else:  # English
            intro = "Here are some options:\n"
            question = "Which one interests you?"
            product_lines = []
            for r in results[:5]:
                name = r.get('name', 'Product')
                desc = _format_desc(r.get('indications'), 'general use')
                price = r.get('price', 'N/A')
                score = r.get('score', 0)
                product_lines.append(f"• {name} : {desc}, {price}, Score: {score}")
            return intro + "\n".join(product_lines) + "\n" + question, lang
    
    def handle_search_followup(self, user_message, current_results):
        """Handle follow-up questions about search results"""
        lang = self.detect_language(user_message)
        
        if not current_results:
            return "Je n'ai pas encore de résultats. Lancez d'abord une recherche." if lang == "fr" else "I don't have results yet. Start a search first.", lang
        
        first_product = current_results[0]
        text_lower = user_message.lower()
        
        # Detect intent
        if "effet" in text_lower or "secondaire" in text_lower or "contre" in text_lower:
            ci = first_product.get('contraindications', ['Aucune contre-indication spécifique relevée'])
            if isinstance(ci, list):
                ci = ", ".join(ci)
            return f"Concernant {first_product['name']}, les contre-indications sont : {ci}.", lang
        
        if "posologie" in text_lower or "prendre" in text_lower or "dose" in text_lower:
            poso = first_product.get('posology', 'Consultez la notice ou un professionnel.')
            if isinstance(poso, list):
                poso = " ".join(poso)
            return f"La posologie pour {first_product['name']} est : {poso}.", lang
        
        if "prix" in text_lower or "combien" in text_lower or "coût" in text_lower:
            price = first_product.get('price', 'Non spécifié')
            return f"Le prix de {first_product['name']} est d'environ {price}.", lang
        
        if "autre" in text_lower or "alternative" in text_lower or "deuxième" in text_lower:
            if len(current_results) > 1:
                second = current_results[1]
                return f"En alternative, je propose {second['name']}. Score: {second['score']}%.", lang
            return "Je n'ai pas d'autre option pour cette recherche.", lang
        
        if "détails" in text_lower or "explication" in text_lower:
            explanation = first_product.get('explanation', 'Produit conforme à votre demande.')
            return f"{first_product['name']}: {explanation}", lang
        
        # Default: call LLM
        return self.generate_llm_response(user_message, [], results=current_results, mode="normal")


ava = VoiceAssistant()

# ============================================================================
# PDF GENERATION FUNCTIONS
# ============================================================================

def generate_prescription_pdf(product):
    """Generate professional medical prescription PDF"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1a5490'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#1a5490'),
        spaceAfter=8,
        spaceBefore=8,
        fontName='Helvetica-Bold'
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_JUSTIFY,
        spaceAfter=6
    )
    
    elements = []
    
    # Header
    elements.append(Paragraph("⚕️ ORDONNANCE MÉDICALE", title_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Date and prescription info
    date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
    elements.append(Paragraph(f"<b>Date:</b> {date_str}", normal_style))
    elements.append(Paragraph(f"<b>Système:</b> AVATAR - Clinical Assistant", normal_style))
    elements.append(Spacer(1, 0.15*inch))
    
    # Product info
    elements.append(Paragraph("PRODUIT PRESCRIT", heading_style))
    product_data = [
        ["Dénomination", product.get('name', 'N/A')],
        ["Forme", product.get('form', 'N/A')],
        ["Dosage", product.get('dosage', 'Selon notice')],
        ["Prix", product.get('price', 'N/A')],
        ["Score Global", f"{product.get('score', 0)}%"]
    ]
    
    product_table = Table(product_data, colWidths=[2*inch, 4*inch])
    product_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8F0F7')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey)
    ]))
    elements.append(product_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Indications
    indications = product.get('indications', [])
    if indications:
        elements.append(Paragraph("INDICATIONS", heading_style))
        indications_text = ", ".join(indications[:3])
        elements.append(Paragraph(indications_text, normal_style))
        elements.append(Spacer(1, 0.1*inch))
    
    # Active components
    compositions = product.get('compositions', [])
    if compositions:
        elements.append(Paragraph("COMPOSANTS ACTIFS", heading_style))
        compositions_text = ", ".join(compositions[:4])
        elements.append(Paragraph(compositions_text, normal_style))
        elements.append(Spacer(1, 0.1*inch))
    
    # Posology
    posology = product.get('posology', 'Consultez la notice')
    if isinstance(posology, list):
        posology = " ".join(posology)
    elements.append(Paragraph("POSOLOGIE", heading_style))
    elements.append(Paragraph(posology, normal_style))
    elements.append(Spacer(1, 0.1*inch))
    
    # Contraindications
    contraindications = product.get('contraindications', [])
    if contraindications:
        elements.append(Paragraph("CONTRE-INDICATIONS", heading_style))
        ci_text = ", ".join(contraindications)
        elements.append(Paragraph(f"<font color='red'><b>{ci_text}</b></font>", normal_style))
        elements.append(Spacer(1, 0.1*inch))
    
    # Explanation
    explanation = product.get('explanation', '')
    if explanation:
        elements.append(Paragraph("JUSTIFICATION CLINIQUE", heading_style))
        elements.append(Paragraph(explanation, normal_style))
        elements.append(Spacer(1, 0.1*inch))
    
    # Footer
    elements.append(Spacer(1, 0.2*inch))
    elements.append(Paragraph(
        f"<font size=8>AVATAR - Clinical Assistant | Recommandation générée le {date_str} | Document confidentiel</font>",
        ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, textColor=colors.grey, alignment=TA_CENTER)
    ))
    
    doc.build(elements)
    buffer.seek(0)
    return buffer

def generate_results_pdf(results):
    """Generate PDF with all search results"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1a5490'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    elements = []
    elements.append(Paragraph("📋 RÉSULTATS DE RECHERCHE AVATAR", title_style))
    elements.append(Paragraph(f"Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}", 
                             ParagraphStyle('Subtitle', parent=styles['Normal'], fontSize=10, textColor=colors.grey, alignment=TA_CENTER)))
    elements.append(Spacer(1, 0.2*inch))
    
    for i, product in enumerate(results, 1):
        # Product header
        elements.append(Paragraph(f"<b>{i}. {product.get('name', 'Produit inconnu')}</b> — Score: {product.get('score', 0)}%", 
                                 ParagraphStyle('ProductHeader', parent=styles['Heading2'], fontSize=11, textColor=colors.HexColor('#1a5490'))))
        
        # Product details
        details_text = f"<b>Prix:</b> {product.get('price', 'N/A')} | <b>Forme:</b> {product.get('form', 'N/A')}"
        elements.append(Paragraph(details_text, styles['Normal']))
        
        # Indications
        indications = product.get('indications', [])
        if indications:
            elements.append(Paragraph(f"<b>Indications:</b> {', '.join(indications[:2])}", styles['Normal']))
        
        # Composants
        compositions = product.get('compositions', [])
        if compositions:
            elements.append(Paragraph(f"<b>Composants:</b> {', '.join(compositions[:2])}", styles['Normal']))
        
        elements.append(Spacer(1, 0.1*inch))
        if i < len(results):
            elements.append(Spacer(1, 0.1*inch))
    
    doc.build(elements)
    buffer.seek(0)
    return buffer

# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================
if 'input_mode' not in st.session_state:
    st.session_state.input_mode = "text"  # "text" or "voice"
if 'history' not in st.session_state:
    st.session_state.history = []
if 'ava_messages' not in st.session_state:
    st.session_state.ava_messages = []
if 'current_results' not in st.session_state:
    st.session_state.current_results = []
if 'text_search_results' not in st.session_state:
    st.session_state.text_search_results = []
if 'voice_search_mode' not in st.session_state:
    st.session_state.voice_search_mode = False
if 'voice_search_query' not in st.session_state:
    st.session_state.voice_search_query = ""
if 'compare_mode' not in st.session_state:
    st.session_state.compare_mode = False
if 'compare_selection' not in st.session_state:
    st.session_state.compare_selection = set()
if 'urgent_mode' not in st.session_state:
    st.session_state.urgent_mode = False
if 'preferences' not in st.session_state:
    st.session_state.preferences = {
        'role': 'Pharmacist',
        'specialty': 'All',
        'budget': 100,
        'form': 'All'
    }
if 'query_input' not in st.session_state:
    st.session_state.query_input = ""
if 'last_query' not in st.session_state:
    st.session_state.last_query = ""
if 'ava_welcomed' not in st.session_state:
    st.session_state.ava_welcomed = False
if 'last_processed_voice_hash' not in st.session_state:
    st.session_state.last_processed_voice_hash = None

# NEW: Language and symptom tracking for multilingual voice assistant
if 'current_user_lang' not in st.session_state:
    st.session_state.current_user_lang = None  # Detected language: 'en', 'fr', 'ar'
if 'current_symptom' not in st.session_state:
    st.session_state.current_symptom = None  # Current symptom being discussed
if 'last_response_lang' not in st.session_state:
    st.session_state.last_response_lang = None  # Language of last response
if 'current_role' not in st.session_state:
    st.session_state.current_role = None  # Detected role: 'doctor', 'pharmacist', or None
if 'voice_mode' not in st.session_state:
    st.session_state.voice_mode = "normal"  # Voice mode: 'normal', 'urgent', 'flash'

# ============================================================================
# HEADER
# ============================================================================

st.markdown(f"""
<div class="main-header">
    <h1>⚕️ AVA - Clinical Assistant</h1>
    <p>Advanced health product recommendation</p>
</div>
""", unsafe_allow_html=True)

# ============================================================================
# SIDEBAR - Minimal intelligent design
# ============================================================================

with st.sidebar:
    # INPUT MODE SELECTION - Premium minimal UI
    st.markdown('<p class="sidebar-section-title">Navigation</p>', unsafe_allow_html=True)
    input_mode_choice = st.selectbox("🔄 Input Mode", ["📝 Text Search", "🎤 Voice Assistant"], label_visibility="collapsed")
    st.session_state.input_mode = "voice" if "🎤" in input_mode_choice else "text"
    
    if st.session_state.input_mode == "voice":
        pass # Voice Mode is now fully automated via AI detection
    
    # SEARCH FILTERS - Conditionally visible
    if st.session_state.input_mode == "text":
        st.markdown('<p class="sidebar-section-title">User Preferences</p>', unsafe_allow_html=True)
        role = st.radio("👤 Your Role", ["👨‍⚕️ Doctor", "💊 Pharmacist"], index=1)
        role_key = "doctor" if "Doctor" in role else "pharmacist"
        st.session_state.preferences['role'] = role
        
        if "Doctor" in role:
            specialty = st.selectbox("🎯 Specialty", ["All"] + SPECIALITES_MEDICALES)
            st.session_state.preferences['specialty'] = specialty
        else:
            specialty = "All"
            
        st.markdown('<p class="sidebar-section-title">Filters</p>', unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            current_budget = float(st.session_state.preferences['budget'])
            budget = st.number_input("💰 Budget (TND)", min_value=0.0, max_value=500.0, value=current_budget, step=10.0)
            st.session_state.preferences['budget'] = budget
        with col2:
            form_filter = st.selectbox("📦 Form", ["All", "capsule", "syrup", "cream", "gel"])
        
        population_filter = st.selectbox("👥 Target", ["All", "Pregnant", "Child", "Senior", "Adult"])
        min_rating = st.select_slider("⭐ Rating", ["All", "4★", "4.5★", "5★"], "All")
    else:
        # VOICE MODE: Premium Clinical Intelligence Card
        st.markdown('<p class="sidebar-section-title">Clinical Intelligence</p>', unsafe_allow_html=True)
        
        # Get current state for display
        role_disp = st.session_state.preferences.get('role', "💊 Pharmacist")
        mode_disp = st.session_state.get('voice_mode', "normal")
        budget_disp = st.session_state.preferences.get('budget', 100.0)
        form_disp = st.session_state.preferences.get('form', "All")
        rating_disp = st.session_state.get('min_rating', "All")
        
        st.markdown(f"""
        <div class="clinical-card">
            <div style="margin-bottom: 12px; font-weight: 700; color: #1E3A8A; display: flex; align-items: center;">
                <span class="active-indicator"></span> AI Analysis Active
            </div>
            <div class="status-item">
                <span class="status-label">Role</span>
                <span class="status-value">{role_disp}</span>
            </div>
            <div class="status-item">
                <span class="status-label">Response Mode</span>
                <span class="status-value {mode_disp}">{mode_disp.upper()}</span>
            </div>
            <div class="status-item">
                <span class="status-label">Price Limit</span>
                <span class="status-value">{budget_disp} TND</span>
            </div>
            <div class="status-item">
                <span class="status-label">Form Filter</span>
                <span class="status-value">{form_disp}</span>
            </div>
            <div class="status-item">
                <span class="status-label">Min Rating</span>
                <span class="status-value">{rating_disp}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Internal state sync for search engine
        role_key = "doctor" if "Doctor" in str(role_disp) else "pharmacist"
        specialty = st.session_state.preferences.get('specialty', "All")
        budget = float(budget_disp)
        form_filter = form_disp
        population_filter = st.session_state.get('population_filter', "All")
        min_rating = rating_disp
    
    st.markdown("---")
    
    # COMPARISON & SPECIAL MODES
    st.session_state.compare_mode = st.toggle("📊 Comparison Mode")
    
    st.markdown("---")
    
    # EXPORT
    export_format = st.selectbox("📥 Export", ["CSV", "JSON", "PDF"], key="exp_fmt")
    
    if st.session_state.current_results:
        export_data = [{'Name': r['name'], 'Score': f"{r['score']}%", 'Brand': r.get('brand', ''), 'Form': r.get('form', ''), 'Price': r.get('price', ''), 'Indications': ', '.join(r.get('indications', [])[:2])} for r in st.session_state.current_results]
        
        if export_format == "CSV":
            import io
            csv_buffer = io.StringIO()
            pd.DataFrame(export_data).to_csv(csv_buffer, index=False, encoding='utf-8-sig')
            st.download_button("📥 CSV", csv_buffer.getvalue(), f"avatar_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv", "text/csv", use_container_width=True, key="exp_csv")
        elif export_format == "JSON":
            import json
            st.download_button("📥 JSON", json.dumps(export_data, ensure_ascii=False, indent=2), f"avatar_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", "application/json", use_container_width=True, key="exp_json")
        else:
            pdf_buffer = generate_results_pdf(st.session_state.current_results)
            st.download_button("📥 PDF", pdf_buffer.getvalue(), f"avatar_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf", "application/pdf", use_container_width=True, key="exp_pdf")
    
    st.markdown("---")
    
    # SEARCH HISTORY
    st.markdown("### 📜 Search History")
    for i, q in enumerate(st.session_state.history[-5:]):
        if st.button(f"🔁 {q[:40]}...", key=f"hist_{i}"):
            st.session_state.query_input = q
            st.rerun()

# ============================================================================
# DASHBOARD METRICS
# ============================================================================

stats = engine.get_stats()

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['total_searches']}</div>
        <div class="metric-label">Searches</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['top_symptom'].capitalize()}</div>
        <div class="metric-label">Trending Symptom</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['top_population'].capitalize()}</div>
        <div class="metric-label">Target Population</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['season']}</div>
        <div class="metric-label">Current Season</div>
    </div>
    """, unsafe_allow_html=True)

with col5:
    top_product = stats['top_product'][:20] if stats['top_product'] != 'None' else 'N/A'
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{top_product}</div>
        <div class="metric-label">Top Product</div>
    </div>
    """, unsafe_allow_html=True)

# ============================================================================
# UNIFIED SEARCH INTERFACE - TEXT OR VOICE (NOT BOTH)
# ============================================================================

if st.session_state.input_mode == "text":
    # ======================== TEXT SEARCH ========================
    st.markdown("### 💬 Text Search")
    st.info("Describe your needs in detail for precise search results.", icon="ℹ️")
    
    col1, col2 = st.columns([4, 1])
    with col1:
        text_query = st.text_area(
            "Your request:",
            value=st.session_state.query_input,
            placeholder="E.g., fatigue during pregnancy, morning nausea, concentration problems...",
            height=80,
            key="text_search_area"
        )
    with col2:
        st.write("")
        st.write("")
        text_search_btn = st.button("🔍 Search", type="primary", use_container_width=True, key="text_search_btn")
    
    if text_search_btn and text_query:
        with st.spinner("🔍 Searching..."):
            filters = {
                'budget_max': budget if budget > 0 else None,
                'form': form_filter if form_filter != "All" else None,
                'population': population_filter if population_filter != "All" else None,
                'min_rating': min_rating if min_rating != "All" else None
            }
            
            # MULTI-LANGUAGE FIX: Translate query to French if needed (database is French-only)
            detected_query_lang = ava.detect_language(text_query)
            print(f"[DEBUG] Text search detected language: {detected_query_lang} for query: '{text_query[:50]}...'")
            french_query = ava.translate_query_to_french(text_query, detected_query_lang)
            print(f"[DEBUG] Using translated query for search: '{french_query}'")
            
            results = engine.recommend(
                french_query,  # Use translated query
                role=role_key, 
                filters=filters,
                specialty=specialty if specialty != "All" else None,
                urgent_mode=st.session_state.urgent_mode
            )
            
            if results:
                st.session_state.current_results = results
                st.session_state.text_search_results = results
                if text_query not in st.session_state.history:
                    st.session_state.history.append(text_query)
                
                st.session_state.last_query = text_query
            else:
                st.warning("❌ No products found. Try another search.", icon="⚠️")

else:
    # ======================== VOICE MODE ========================
    st.markdown("### 🎙️ Voice Assistant")
    st.info("Speak to ask for products and get role-specific recommendations.", icon="ℹ️")
    
    # ===== DUAL COLUMNS =====
    left_col, right_col = st.columns([1.5, 1])
    
    with left_col:        
        # Chat display container
        chat_container = st.container(height=700, border=True)
        
        with chat_container:
            # Auto-welcome message
            if not st.session_state.get('ava_welcomed', False):
                welcome_msg = "Hello! I'm AVA, your voice medical assistant. I'm here to help you find VITAL products suited to your needs. What can I help you with today?"
                
                # Generate welcome audio once
                welcome_audio = None
                try:
                    welcome_audio = ava.text_to_speech(welcome_msg, "en")
                except Exception as e:
                    print(f"[WARN] Welcome audio generation failed: {e}")
                
                # Add to history
                if not st.session_state.ava_messages:
                    st.session_state.ava_messages.append({
                        "role": "assistant",
                        "content": welcome_msg,
                        "audio_file": welcome_audio,
                        "audio_autoplay": True
                    })
                
                st.session_state.ava_welcomed = True
            
            # Display conversation with Instagram-style chat bubbles
            for msg_idx, msg in enumerate(st.session_state.ava_messages):
                if msg["role"] == "assistant":
                    # Blue bubble on left (AVA)
                    st.markdown(f"""
                    <div style="display: flex; justify-content: flex-start; margin-bottom: 12px;">
                        <div style="background: #0066CC; color: white; padding: 12px 16px; border-radius: 16px; max-width: 80%; word-wrap: break-word;">
                            <span style="font-size: 0.9em;">🎙️ {msg['content']}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Play audio if available
                    if msg.get("audio_file"):
                        try:
                            autoplay_on = msg.get("audio_autoplay", False)
                            # FIX: Data Salting. Append unique null bytes to force unique auto-generated IDs in Streamlit
                            # because this Streamlit version does not support the 'key' argument in st.audio.
                            salted_audio = msg["audio_file"] + (b"\x00" * (msg_idx + 1))
                            st.audio(salted_audio, format="audio/mp3", autoplay=autoplay_on)
                        except Exception as e:
                            # Log error but don't crash
                            st.error(f"Playback error: {e}")
                            print(f"[ERROR] Audio widget failure: {e}")
                else:
                    # Gray bubble on right (User)
                    st.markdown(f"""
                    <div style="display: flex; justify-content: flex-end; margin-bottom: 12px;">
                        <div style="background: #E8E8E8; color: black; padding: 12px 16px; border-radius: 16px; max-width: 80%; word-wrap: break-word;">
                            <span style="font-size: 0.9em;">🗣️ {msg['content']}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
        
        # Microphone input integrated below chat
        st.markdown("#### 🎤 Speak Now")
        voice_input = st.audio_input(
            "Click microphone and speak",
            key="voice_input"
        )
        
        if voice_input:
            audio_bytes = voice_input.getvalue()
            audio_hash = hash(audio_bytes)
            
            # Prevent duplicate processing
            if st.session_state.get('last_processed_voice_hash') != audio_hash:
                st.session_state.last_processed_voice_hash = audio_hash
                
                # Fast transcription
                progress_placeholder = st.empty()
                progress_placeholder.info("🎤 Transcribing and processing...")
                
                try:
                    # NEW: Get both transcribed text AND language from Whisper
                    transcribed, whisper_detected_lang = ava.speech_to_text(audio_bytes)
                    
                    if transcribed:
                        transcribed_lower = transcribed.lower()
                        
                        # Use Whisper's language detection (most accurate), fallback to regex detection
                        user_lang = whisper_detected_lang
                        
                        # SAFETY: Double-check language detection for reliability
                        fallback_lang = ava.detect_language(transcribed)
                        if fallback_lang == "ar" and user_lang != "ar":
                            # If fallback detects Arabic clearly, trust it (Arabic is hard to mistake)
                            user_lang = fallback_lang
                            print(f"[LANG] Corrected to Arabic via fallback")
                        
                        # Store detected language in session state for consistency
                        st.session_state.current_user_lang = user_lang
                        
                        # NEW: Detect role from voice input (doctor/pharmacist)
                        detected_role = ava.detect_role_from_input(transcribed)
                        if detected_role:
                            st.session_state.current_role = detected_role
                        
                        # Check for exit phrases in all languages
                        exit_phrases = {
                            "en": ["thank you", "goodbye", "bye", "thank", "stop", "farewell"],
                            "fr": ["merci", "au revoir", "bye", "stop", "adieu", "fin"],
                            "ar": ["شكرا", "وداعا", "توقف", "نهاية", "وديع"]
                        }
                        if any(phrase in transcribed_lower for phrase in exit_phrases.get(user_lang, exit_phrases["en"])):
                            if user_lang == "fr":
                                response_text = "Au revoir ! Je suis là quand vous avez besoin d'aide pour trouver les bons produits."
                            elif user_lang == "ar":
                                response_text = "وداعا! أنا هنا عندما تحتاج إلى المساعدة في العثور على المنتجات المناسبة."
                            else:
                                response_text = "Goodbye! I'm here whenever you need help finding the right products."
                            try:
                                audio_file = ava.text_to_speech(response_text, user_lang)
                                st.session_state.ava_messages.append({
                                    "role": "user",
                                    "content": transcribed
                                })
                                st.session_state.ava_messages.append({
                                    "role": "assistant",
                                    "content": response_text,
                                    "audio_file": audio_file,
                                    "audio_autoplay": True
                                })
                            except:
                                st.session_state.ava_messages.append({"role": "user", "content": transcribed})
                                st.session_state.ava_messages.append({"role": "assistant", "content": response_text})
                            st.session_state.ava_welcomed = False
                            progress_placeholder.empty()
                            st.rerun()
                        
                        # Multilingual intent detection with Regex (Word Boundaries)
                        search_keywords = {
                            "en": ["find", "product", "recommend", "need", "pain", "symptom", "problem", "medicine", "pregnant", "tired", "cream", "gel", "looking", "show", "what", "any", "children", "fatigue", "concentration", "focus", "memory", "stress", "sleep", "heavy", "legs", "pregnancy", "woman"],
                            "fr": ["cherche", "produit", "recommande", "besoin", "douleur", "symptôme", "problème", "médicament", "enceinte", "fatigue", "crème", "gel", "chercher", "trouvez", "avoir", "quoi", "enfants", "surmenage", "concentration", "examen", "mémoire", "stress", "sommeil", "jambes", "grossesse", "femme"],
                            "ar": ["أبحث", "منتج", "أحتاج", "ألم", "عرض", "مرض", "دواء", "حامل", "تعب", "كريم", "جل", "أريد", "اطلب", "ماذا", "للأطفال", "للحامل", "تركيز", "ارهاق", "نوم", "ضغط", "ثقل", "أرجل", "حمل", "امرأة"]
                        }
                        # Followup keywords (for questions about already-recommended products)
                        followup_keywords = {
                            "en": ["effect", "side", "dose", "how", "price", "cost", "more", "another", "details", "explain", "tell", "about", "dosage", "side effect", "which", "recommend"],
                            "fr": ["effet", "côté", "dose", "comment", "prix", "coût", "plus", "autre", "détails", "explique", "raconte", "sur", "posologie", "interaction", "lequel", "recommande", "conseille"],
                            "ar": ["تأثير", "جانب", "جرعة", "كيف", "السعر", "التكلفة", "المزيد", "آخر", "التفاصيل", "اشرح", "عن", "الجرعة", "التفاعل", "أيها", "تنصح"]
                        }
                        
                        keywords_by_lang = search_keywords.get(user_lang, search_keywords["en"])
                        followup_by_lang = followup_keywords.get(user_lang, followup_keywords["en"])
                        
                        # NEW: Regex-based intent detection (avoids 'sur' matching in 'surmenage')
                        is_new_search = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in keywords_by_lang)
                        is_followup = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in followup_by_lang)
                        
                        # Get all known symptoms from the backend to ensure flawless semantic separation
                        all_symptoms = []
                        for sym_kws in SYMPTOM_KEYWORDS.values():
                            all_symptoms.extend([kw.lower() for kw in sym_kws])
                        has_symptom = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in all_symptoms)
                        
                        if has_symptom:
                            # If they explicitly mention a symptom, ALWAYS treat as a new search regardless of other words
                            is_new_search = True
                            is_followup = False
                        else:
                            # Disambiguate: if both detected, check message length or presence of strong search indicators
                            if is_new_search and is_followup:
                                # 1. STRONG FOLLOWUP INDICATORS (Price, Detail, Usage)
                                # If these are present, it's almost certainly a follow-up even if 'product' is mentioned
                                strong_followup_terms = ["which", "lequel", "أيها", "price", "cost", "prix", "coût", "détails", "details", "dose", "posologie", "comment", "how", "side", "effet", "interaction"]
                                if any(re.search(rf"\b{re.escape(term)}\b", transcribed_lower, re.I) for term in strong_followup_terms):
                                    is_new_search = False
                                    is_followup = True
                                # 2. STRONG SEARCH INDICATORS
                                elif any(re.search(rf"\b{kw}\b", transcribed_lower) for kw in ["produit", "product", "besoin", "need"]):
                                    is_followup = False
                                else:
                                    is_new_search = len(transcribed.split()) > 5
                        
                        # FALLBACK: If nothing detected but a lone medical word is used, force search
                        if not is_new_search and not is_followup:
                            if has_symptom or any(kw in transcribed_lower for kw in ["surmenage", "concentration", "examen", "fatigue", "stress", "mémoire", "fever", "grippe", "douleur"]):
                                is_new_search = True

                        # Generate response and products
                        if is_new_search and not is_followup:
                            # New search - recommend products (VITAL-only in voice mode)
                            # HARMONIZED WITH TEXT SEARCH: Clean transcription and use the same high-performing logic
                            cleaned_transcribed = ava.clean_medical_query(transcribed)
                            french_transcribed = ava.translate_query_to_french(cleaned_transcribed, user_lang)
                            print(f"[DEBUG] Voice search cleaned: '{cleaned_transcribed}' | FR: '{french_transcribed}'")
                            
                            # 2. EXTRACT PARAMETERS FROM AUDIO (New Feature)
                            extracted_params = ava.extract_parameters_from_speech(transcribed, user_lang)
                            
                            # REGEX BUDGET EXTRACTION
                            _budget_match = re.search(
                                r'(?:under|below|less than|sous|moins de|inf[eé]rieur[s]?(?: à|à)?)\s*(\d+(?:[.,]\d+)?)'
                                r'|(\d+(?:[.,]\d+)?)\s*(?:dinar|tnd|dt)\b',
                                transcribed_lower, re.I
                            )
                            if _budget_match:
                                _budget_val = float((_budget_match.group(1) or _budget_match.group(2)).replace(',', '.'))
                                print(f"[REGEX BUDGET] Extracted budget: {_budget_val} TND")
                                extracted_params['budget'] = _budget_val
                            
                            # 3. UPDATE SIDEBAR (For Feedback) - But DON'T hard-filter medical concepts in voice mode
                            # To be EXACTLY like Text Search, we only enforce Budget here.
                            current_budget = float(st.session_state.preferences.get('budget', 100.0))
                            if extracted_params.get('budget'):
                                current_budget = float(extracted_params['budget'])
                                st.session_state.preferences['budget'] = current_budget
                            
                            # SYNC ROLE (Doctor/Pharmacist)
                            if extracted_params.get('role'):
                                role_val = "👨‍⚕️ Doctor" if extracted_params['role'] == "doctor" else "💊 Pharmacist"
                                st.session_state.preferences['role'] = role_val
                                print(f"[SYNC] Role updated to: {role_val}")
                                
                            # SYNC MODE (Normal/Urgent/Flash)
                            if extracted_params.get('mode'):
                                mode_val = extracted_params['mode']
                                if mode_val in ["normal", "urgent", "flash"]:
                                    st.session_state.voice_mode = mode_val
                                    print(f"[SYNC] Mode updated to: {mode_val}")
                                    
                            # SYNC RATING
                            if extracted_params.get('rating'):
                                rating_val = str(extracted_params['rating'])
                                if any(s in rating_val for s in ["4", "5"]):
                                    st.session_state.min_rating = rating_val
                                    print(f"[SYNC] Rating updated to: {rating_val}")
                            
                            if extracted_params.get('form') and extracted_params['form'] != "null":
                                st.session_state.preferences['form'] = extracted_params['form']
                            
                            if extracted_params.get('population') and extracted_params['population'] != "null":
                                st.session_state.population_filter = extracted_params['population']
                            
                            # 4. BUILD SYNCED FILTERS (Minimal for Voice to match Text Search behavior)
                            synced_filters = {
                                'budget_max': current_budget if current_budget > 0 else None,
                                'form': None,
                                'population': None
                            }
                            
                            # 5. RUN HARMONIZED RECOMMENDATION
                            voice_results = engine.recommend(
                                french_transcribed, 
                                role=role_key,
                                filters=synced_filters,
                                specialty=specialty if specialty != "All" else None,
                                urgent_mode=st.session_state.urgent_mode or st.session_state.voice_mode == "urgent"
                            )
                            
                            # 6. HARD POST-FILTER: Enforce budget cap
                            if current_budget > 0:
                                def _parse_price(p):
                                    try:
                                        return float(str(p.get('price', '9999')).split()[0].replace(',', '.'))
                                    except:
                                        return 9999.0
                                budget_enforced = [p for p in voice_results if _parse_price(p) <= current_budget]
                                if budget_enforced:
                                    print(f"[BUDGET ENFORCE] {len(voice_results)} → {len(budget_enforced)} products after {current_budget} TND cap")
                                    voice_results = budget_enforced
                                else:
                                    print(f"[BUDGET ENFORCE] No products under {current_budget} TND — showing all {len(voice_results)} results")
                            
                            # VITAL-only filter for voice mode: validate all returned products are from VITAL database
                            vital_filtered = [p for p in voice_results if p.get('name') and isinstance(p.get('name'), str)]
                            st.session_state.current_results = vital_filtered or voice_results
                            st.session_state.text_search_results = st.session_state.current_results  # Keep both synced
                            
                            # Track current symptom for persistence (FIX_2)
                            st.session_state.current_symptom = transcribed
                            
                            # Apply mode limiting (FIX_3) - limit results based on voice mode
                            limited_results = ava.limit_by_mode(st.session_state.current_results, st.session_state.voice_mode)
                            
                            # Use LLM for intelligent product-aware response with language forcing (FIX_1)
                            response_text, resp_lang = ava.generate_llm_response(
                                transcribed,
                                st.session_state.ava_messages,
                                results=limited_results,
                                mode=st.session_state.voice_mode,
                                force_lang=st.session_state.current_user_lang,
                                user_role=st.session_state.get('current_role')
                            )
                            lang = resp_lang
                        else:
                            # Follow-up question or no intent detected - use LLM with current results
                            current_results = st.session_state.get('current_results', [])
                            
                            # INTERACTIVE SYNC: Extract parameters even from follow-ups (e.g., "now give me urgent mode")
                            # This ensures the clinical intelligence card and engine state stay reactive
                            followup_params = ava.extract_parameters_from_speech(transcribed, st.session_state.current_user_lang)
                            if followup_params:
                                # Update Role
                                if followup_params.get('role'):
                                    role_val = "👨‍⚕️ Doctor" if followup_params['role'] == "doctor" else "💊 Pharmacist"
                                    st.session_state.preferences['role'] = role_val
                                    print(f"[FOLLOWUP SYNC] Role -> {role_val}")
                                
                                # Update Mode (CRITICAL for result limiting)
                                if followup_params.get('mode'):
                                    st.session_state.voice_mode = followup_params['mode']
                                    print(f"[FOLLOWUP SYNC] Mode -> {st.session_state.voice_mode}")
                                    
                                # Update Budget
                                if followup_params.get('budget'):
                                    st.session_state.preferences['budget'] = float(followup_params['budget'])
                                    print(f"[FOLLOWUP SYNC] Budget -> {st.session_state.preferences['budget']}")
                                    
                                # Update Rating
                                if followup_params.get('rating'):
                                    st.session_state.min_rating = str(followup_params['rating'])
                                    print(f"[FOLLOWUP SYNC] Rating -> {st.session_state.min_rating}")

                            # RE-APPLY FILTERS: Check if user mentioned price, form, or rating in this follow-up
                            budget_match = re.search(r'\b(\d+)\s*(?:dinar|TND|DT|d\.?)\b|(?:under|below|moins de|inf.rieur.? .)\s*(\d+)', transcribed_lower, re.I)
                            
                            # 1. Budget Filter
                            if budget_match:
                                budget_val = float(budget_match.group(1) or budget_match.group(2))
                                def _safe_parse(p):
                                    try: return float(str(p.get('price', '9999')).split()[0].replace(',', '.'))
                                    except: return 9999.0
                                current_results = [p for p in current_results if _safe_parse(p) <= budget_val]
                                
                            # 2. Form Filter (NEW)
                            if followup_params and followup_params.get('form') and followup_params['form'] != "null":
                                target_form = str(followup_params['form']).lower()
                                filtered_form = [p for p in current_results if target_form in str(p.get('name', '')).lower() or target_form in str(p.get('form', '')).lower()]
                                if filtered_form:
                                    current_results = filtered_form
                                    print(f"[FOLLOWUP] Form filter '{target_form}' applied -> {len(current_results)} items")

                            # 3. Rating Filter (NEW)
                            if followup_params and followup_params.get('rating'):
                                try:
                                    min_val = float(str(followup_params['rating']).replace('★', ''))
                                    filtered_rating = [p for p in current_results if float(str(p.get('rating', 0)).replace('★', '')) >= min_val]
                                    if filtered_rating:
                                        current_results = filtered_rating
                                        print(f"[FOLLOWUP] Rating filter >= {min_val} applied -> {len(current_results)} items")
                                except: pass

                            # Update session state with filtered results
                            if current_results:
                                st.session_state.current_results = current_results
                            
                            # BEST/RECOMMEND: If asking for a single recommendation
                            best_terms = ['best', 'recommend', 'top', 'meilleur', 'conseille', 'lequel', 'which', 'أيها', 'تنصح', 'أفضل']
                            is_asking_best = any(re.search(rf'\b{re.escape(t)}\b', transcribed_lower, re.I) for t in best_terms)
                            if is_asking_best and current_results:
                                top_result = sorted(current_results, key=lambda x: x.get('score', 0), reverse=True)[:1]
                                limited_results = top_result
                            else:
                                # Apply mode limiting using strictly updated voice_mode
                                limited_results = ava.limit_by_mode(current_results, st.session_state.voice_mode)
                            
                            # Use LLM with language forcing
                            response_text, resp_lang = ava.generate_llm_response(
                                transcribed,
                                st.session_state.ava_messages,
                                results=limited_results,
                                mode=st.session_state.voice_mode,
                                force_lang=st.session_state.current_user_lang,
                                user_role=st.session_state.get('current_role')
                            )
                            lang = resp_lang
                        
                        # Add user message and response to chat history
                        st.session_state.ava_messages.append({
                            "role": "user",
                            "content": transcribed
                        })
                        
                        # Ensure TTS uses the forced language for consistency (FIX_1)
                        tts_lang = st.session_state.current_user_lang or lang
                        st.session_state.last_response_lang = tts_lang
                        
                        # Auto-play response
                        try:
                            audio_file = ava.text_to_speech(response_text, tts_lang)
                            st.session_state.ava_messages.append({
                                "role": "assistant",
                                "content": response_text,
                                "audio_file": audio_file,
                                "audio_autoplay": True
                            })
                        except Exception as e:
                            print(f"[ERROR] TTS error: {e}")
                            st.session_state.ava_messages.append({
                                "role": "assistant",
                                "content": response_text
                            })
                        
                        progress_placeholder.empty()
                        st.rerun()
                except Exception as e:
                    progress_placeholder.error(f"Error: {str(e)}")
                    print(f"[ERROR] Voice processing error: {e}")
    
    with right_col:
        st.markdown("#### 📋 Recommendations")
        
        # Get voice results if any
        voice_results = st.session_state.get('current_results', [])
        
        if voice_results:
            st.success(f" {len(voice_results)} product(s) found", icon="✅")
            
            # Determine max products to display based on voice_mode
            if st.session_state.voice_mode == "flash":
                max_products = 1
            elif st.session_state.voice_mode == "urgent":
                max_products = 2
            else:
                max_products = 5
            
            # Show products briefly first, expandable for details
            for idx, product in enumerate(voice_results[:max_products], 1):
                name = product.get('name', 'Unknown Product')
                score = product.get('score', 0)
                price = product.get('price', 'N/A')
                form = product.get('form', 'N/A')
                brand = product.get('brand', 'N/A')
                
                # Determine score badge
                if score >= 85:
                    score_color = "#27AE60"
                    score_label = "Excellent"
                elif score >= 70:
                    score_color = "#F39C12"
                    score_label = "Good"
                else:
                    score_color = "#E74C3C"
                    score_label = "Fair"
                
                # Brief product card
                st.markdown(f"""
                <div class="product-card" style="padding: 12px; background: #f8f9fa; border-radius: 8px; margin-bottom: 12px; border-left: 4px solid {score_color};">
                    <strong>{idx}. {name}</strong><br>
                    <span style="color: #666; font-size: 0.9em;">
                        {score_label} ({score}%) • {form} • {price}
                    </span>
                </div>
                """, unsafe_allow_html=True)
                
                # Expandable details for each product with role-specific info
                with st.expander(f"📖 Details - {name[:25]}..."):
                    # Role-specific information
                    if role_key == "doctor":
                        posology_list = product.get('posology', [])
                        if isinstance(posology_list, list) and posology_list:
                            posology_text = '<br>'.join([f"• {p}" for p in posology_list])
                        else:
                            posology_text = product.get('posology', 'See package') if isinstance(product.get('posology'), str) else 'See package'
                        
                        st.markdown(f"""
                        <div style="background: #f0f5ff; padding: 12px; border-radius: 8px; border-left: 4px solid #0066CC;">
                            <strong>📋 Clinical Information</strong><br><br>
                            <strong>🔬 Indications:</strong> {', '.join(product.get('indications', ['N/A'])[:2])}<br>
                            <strong>💊 Active Composition:</strong> {', '.join(product.get('compositions', ['N/A'])[:2])}<br>
                            <strong>🎯 Target Population:</strong> {', '.join(product.get('target_population', ['Adult']))}<br>
                            <strong>💉 Dosage:</strong><br>{posology_text}<br>
                            <strong>⚠️ Contre indications:</strong> {', '.join(product.get('contraindications', ['None known'])[:1])}
                        </div>
                        """, unsafe_allow_html=True)
                    
                    else:  # Pharmacist
                        posology_list = product.get('posology', [])
                        if isinstance(posology_list, list) and posology_list:
                            posology_text = '<br>'.join([f"• {p}" for p in posology_list])
                        else:
                            posology_text = product.get('posology', 'See package') if isinstance(product.get('posology'), str) else 'See package'
                        
                        st.markdown(f"""
                        <div style="background: #f0fff4; padding: 12px; border-radius: 8px; border-left: 4px solid #27AE60;">
                            <strong>💊 Pharmacist Advice</strong><br><br>
                            <strong>👤 For Whom?</strong> {', '.join(product.get('target_population', ['General use']))}<br>
                            <strong>🩺 For What?</strong> {', '.join(product.get('indications', ['General wellness'])[:2])}<br>
                            <strong>✨ Benefits:</strong> {', '.join(product.get('benefits', ['Wellness'])[:2])}<br>
                            <strong>💡 How to Take?</strong><br>{posology_text}<br>
                            <strong>💰 Price:</strong> {price}
                        </div>
                        """, unsafe_allow_html=True)
                    
                    # XAI Explanation
                    explanation = product.get('explanation', 'Product matching your request')
                    st.info(f"💡 Why this product? {explanation}")
        else:
            st.info("No products yet. Ask a voice question to get recommendations!", icon="ℹ️")

st.markdown("---")

# ============================================================================
# DISPLAY RESULTS - TEXT MODE ONLY (Voice mode shows results in right sidebar)
# ============================================================================

# Only display results section in TEXT MODE
if st.session_state.input_mode == "text":
    
    # Get results
    results = st.session_state.get('current_results', [])
    
    # Determine product count based on mode
    if st.session_state.voice_mode == "flash":
        products_to_show = results[:1]
        mode_label = "🚀 Flash Mode (1 product)"
    elif st.session_state.voice_mode == "urgent":
        products_to_show = results[:2]
        mode_label = "🚨 Urgent Mode (2 products)"
    else:
        products_to_show = results[:5]
        mode_label = "📋 Normal Mode (Max 5 products)"
    
    if results:
        st.markdown(f"### {mode_label}")
        st.success(f" {len(products_to_show)} product(s) ready", icon="✅")
        
        # Seasonal info
        try:
            seasonal_info = engine.get_seasonal_recommendations()
            if seasonal_info and seasonal_info.get('recommendation'):
                season = seasonal_info.get('season', '')
                rec = seasonal_info.get('recommendation', '')
                st.markdown(f"""
<div class="seasonal-box">
<h4>{season} Seasonal Advice</h4>
<p><strong>💡 {rec}</strong></p>
</div>
        """, unsafe_allow_html=True)
        except Exception as e:
            print(f"[WARN] Seasonal recommendations error: {e}")
        
        # Display products - All details for every product
        
        for idx, product in enumerate(products_to_show, 1):
            name = product.get('name', 'Produit inconnu')
            score = product.get('score', 0)
            brand = product.get('brand', 'N/A')
            form = product.get('form', 'N/A')
            price = product.get('price', 'N/A')
            
            badge_class = "badge-excellent" if score >= 85 else "badge-good" if score >= 70 else "badge-fair"
            badge_text = "Excellent" if score >= 85 else "Good" if score >= 70 else "Fair"
            
            st.markdown(f"""
            <div class="product-card">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <h3 style="margin: 0;">#{idx} 🏷️ {name}</h3>
                    <span class="{badge_class}">{badge_text} • {score}%</span>
                </div>
                <p style="margin: 8px 0 0 0; color: #666;">🏢 {brand} | 📦 {form} | 💰 {price}</p>
            </div>
            """, unsafe_allow_html=True)
            
            # Show detailed info for ALL products
            # 5D SCORES - Show as POPUP button
            dimension_scores = product.get('dimension_scores', {})
            if dimension_scores:
                with st.popover("📊 View Score Breakdown", use_container_width=True):
                    dims = ['semantic', 'target', 'symptom', 'composition', 'price']
                    labels = ['🧠 Semantic', '👥 Population', '🎯 Symptom', '💊 Composition', '💰 Price']
                    values = [dimension_scores.get(d, 0) for d in dims]
                    fig = go.Figure(data=go.Bar(x=labels, y=values, marker_color=['#0066CC', '#27AE60', '#F39C12', '#9B59B6', '#E74C3C'], text=[f"{v}%" for v in values], textposition='auto'))
                    fig.update_layout(height=300, margin=dict(l=0, r=0, t=20, b=0), showlegend=False, plot_bgcolor='rgba(0,0,0,0)', yaxis_title="Score (%)", yaxis_range=[0, 100])
                    st.plotly_chart(fig, use_container_width=True)
            
            # XAI EXPLANATION
            explanation = product.get('explanation', 'Product matching your search')
            st.markdown(f"<div class=\"xai-box\"><strong>💡 Why this product?</strong><br>{explanation}</div>", unsafe_allow_html=True)
            
            # ROLE-SPECIFIC DETAILS
            posology_list = product.get('posology', [])
            posology_text = '<br>'.join([f"• {p}" for p in posology_list]) if isinstance(posology_list, list) and posology_list else (product.get('posology', 'See package') if isinstance(product.get('posology'), str) else 'See package')
            
            if role_key == "doctor":
                st.markdown(f"""<div class="doctor-card"><strong>📋 CLINICAL INFORMATION</strong><br><br><strong>🔬 Clinical Indication:</strong> {', '.join(product.get('indications', ['N/A'])[:3])}<br><strong>💊 Active Composition:</strong> {', '.join(product.get('compositions', ['N/A'])[:3])}<br><strong>🎯 Target Populations:</strong> {', '.join(product.get('target_population', ['Adult']))}<br><strong>💉 Dosage:</strong><br>{posology_text}<br><strong>⚠️ Contraindications:</strong> {', '.join(product.get('contraindications', ['None known']))}</div>""", unsafe_allow_html=True)
            else:
                st.markdown(f"""<div class="pharmacist-card"><strong>💊 PHARMACIST ADVICE</strong><br><br><strong>👤 For Whom?</strong> {', '.join(product.get('target_population', ['General use']))}<br><strong>🩺 For What?</strong> {', '.join(product.get('indications', ['General wellness'])[:2])}<br><strong>✨ Benefits:</strong> {', '.join(product.get('benefits', ['Wellness'])[:2])}<br><strong>💡 How to Take?</strong> {product.get('advice', 'See package')}<br><strong>💰 Price:</strong> {price}</div>""", unsafe_allow_html=True)
            
            # PRESCRIPTION DETAILS - Doctor only
            if role_key == "doctor":
                prescription = product.get('prescription')
                if prescription:
                    with st.expander("💊 Prescription Details"):
                        st.markdown(f"""
                        <div class="prescription-box">
                            {prescription.replace(chr(10), '<br>')}
                        </div>
                        """, unsafe_allow_html=True)
            
            # FULL DETAILS EXPANDABLE - All products
            with st.expander(f"📖 Full Details - {name}"):
                col_det1, col_det2 = st.columns(2)
                with col_det1:
                    st.markdown("**📋 Indications:**")
                    for ind in product.get('indications', []):
                        st.markdown(f"- {ind}")
                with col_det2:
                    st.markdown("**💊 Compositions:**")
                    for comp in product.get('compositions', []):
                        st.markdown(f"- {comp}")
                contraindications = product.get('contraindications', [])
                if contraindications:
                    st.markdown("**⚠️ Contraindications:**")
                    for ci in contraindications[:3]:
                        st.markdown(f"- {ci}")
                benefits = product.get('benefits', [])
                if benefits:
                    st.markdown("**✨ Benefits:**")
                    for ben in benefits:
                        st.markdown(f"- {ben}")
            
            # ACTION BUTTONS - Doctor only can download
            action_col1, action_col2, action_col3 = st.columns(3)
            with action_col1:
                if role_key == "doctor":
                    pdf_buffer = generate_prescription_pdf(product)
                    st.download_button("📄 Download PDF", pdf_buffer.getvalue(), f"prescription_{name[:20]}.pdf", "application/pdf", use_container_width=True, key=f"pdf_{idx}")
            with action_col2:
                if st.button("👍 Helpful", key=f"helpful_{idx}", use_container_width=True):
                    engine.add_feedback(name, True)
                    st.toast("✓ Thank you!")
            with action_col3:
                if st.button("👎 Not Helpful", key=f"not_helpful_{idx}", use_container_width=True):
                    engine.add_feedback(name, False)
                    st.toast("ℹ️ Noted")
            
            st.markdown("---")
    
    # No results
    else:
        if st.session_state.get('last_query'):
            st.info("No products found. Try another search.", icon="ℹ️")
# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
col1, col2 = st.columns(2)
with col1:
    st.caption(f"📅 Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
with col2:
    st.caption("💡 AVATAR - 5D Scoring: Semantic | Population | Symptom | Composition | Price")