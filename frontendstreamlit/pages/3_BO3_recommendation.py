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
from query_bo3_medical import get_engine, export_to_csv, export_to_json, AVATAR_COLORS, SPECIALITES_MEDICALES

st.set_page_config(
    page_title="AVATAR - Clinical Assistant",
    page_icon="⚕️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    
    * {{ font-family: 'Inter', sans-serif; }}
    
    .main-header {{
        background: linear-gradient(135deg, {AVATAR_COLORS['primary']} 0%, {AVATAR_COLORS['primary_dark']} 100%);
        color: white;
        padding: 1.5rem 2rem;
        border-radius: 16px;
        margin-bottom: 2rem;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }}
    
    .main-header h1 {{ margin: 0; font-size: 1.8rem; }}
    .main-header p {{ margin: 0.5rem 0 0 0; opacity: 0.9; }}
    
    .product-card {{
        background: white;
        border-radius: 16px;
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
        transition: transform 0.2s, box-shadow 0.2s;
        border-left: 4px solid {AVATAR_COLORS['primary']};
    }}
    
    .product-card:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(0,0,0,0.1);
    }}
    
    .badge-excellent {{ background: {AVATAR_COLORS['success']}; color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }}
    .badge-good {{ background: {AVATAR_COLORS['warning']}; color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }}
    .badge-fair {{ background: {AVATAR_COLORS['danger']}; color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }}
    
    .doctor-card {{ background: {AVATAR_COLORS['bg_doctor']}; padding: 1rem; border-radius: 12px; border-left: 4px solid {AVATAR_COLORS['primary']}; margin: 0.5rem 0; }}
    .pharmacist-card {{ background: {AVATAR_COLORS['bg_pharmacist']}; padding: 1rem; border-radius: 12px; border-left: 4px solid {AVATAR_COLORS['success']}; margin: 0.5rem 0; }}
    
    .metric-card {{
        background: white;
        border-radius: 12px;
        padding: 1rem;
        text-align: center;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }}
    .metric-value {{ font-size: 1.8rem; font-weight: 700; color: {AVATAR_COLORS['primary']}; }}
    .metric-label {{ font-size: 0.75rem; color: #666; margin-top: 0.25rem; }}
    
    .xai-box {{
        background: #FEF9E7;
        padding: 0.75rem 1rem;
        border-radius: 10px;
        border-left: 4px solid {AVATAR_COLORS['warning']};
        margin: 0.75rem 0;
        font-style: italic;
        color: #333;
    }}
    
    .prescription-box {{
        background: #E8F5E9;
        padding: 1rem;
        border-radius: 12px;
        margin: 0.75rem 0;
        border-left: 4px solid {AVATAR_COLORS['success']};
        color: #1b5e20;
        font-family: monospace;
        font-size: 0.9rem;
    }}
    
    .seasonal-box {{
        background: linear-gradient(135deg, #FFE0B2 0%, #FFD54F 100%);
        padding: 1.5rem;
        border-radius: 12px;
        margin: 1.5rem 0;
        border-left: 4px solid #FF9800;
        color: #333;
    }}
    
    .script-box {{
        background: #F3E5F5;
        padding: 1rem;
        border-radius: 12px;
        margin: 0.75rem 0;
        border-left: 4px solid #9C27B0;
        color: #333;
    }}
    
    .stButton > button {{
        background-color: {AVATAR_COLORS['primary']};
        color: white;
        border-radius: 8px;
        border: none;
        padding: 0.5rem 1rem;
        font-weight: 500;
    }}
    
    .stButton > button:hover {{
        background-color: {AVATAR_COLORS['primary_dark']};
        color: white;
    }}
    
    hr {{ margin: 1.5rem 0; }}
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
        """Detect French or English from text"""
        if re.search(r'[éèêàâçîïôûùü]', text, re.IGNORECASE) or 'pour' in text.lower() or 'et' in text.lower():
            return "fr"
        return "en"
    
    def detect_urgency(self, text):
        """Detect urgency level from text"""
        text_lower = text.lower()
        if "flash" in text_lower or "plus vite" in text_lower:
            return "flash"
        if "urgence" in text_lower or "pressé" in text_lower:
            return "urgence"
        return "normal"
    
    def speech_to_text(self, audio_bytes):
        """Convert audio bytes to text using Whisper"""
        try:
            model = self._get_model()
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as fp:
                fp.write(audio_bytes)
                tmp_path = fp.name
            
            medical_prompt = "Je cherche un médicament, grossesse, femme enceinte, fatigue, douleur, paracetamol, ordonnance, urgence, mode flash, détails."
            result = model.transcribe(tmp_path, language="fr", initial_prompt=medical_prompt)
            try:
                os.unlink(tmp_path)
            except:
                pass
            return result["text"].strip()
        except Exception as e:
            print(f"[ERROR] Speech to text failed: {e}")
            return ""
    
    async def _async_text_to_speech(self, text, lang="fr"):
        """Convert text to speech using Edge TTS"""
        try:
            voice = "fr-FR-DeniseNeural" if lang == "fr" else "en-GB-SoniaNeural"
            communicate = edge_tts.Communicate(text, voice)
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
                temp_file = fp.name
            await communicate.save(temp_file)
            return temp_file
        except Exception as e:
            print(f"[ERROR] Text to speech failed: {e}")
            return None
    
    def text_to_speech(self, text, lang="fr"):
        """Synchronous wrapper for text to speech"""
        return asyncio.run(self._async_text_to_speech(text, lang))
    
    def _build_product_context(self, results):
        """Build product information for LLM context - detailed format for voice"""
        if not results:
            return "Aucun produit trouvé."
        
        lines = ["Voici mes recommandations:"]
        for i, r in enumerate(results[:5], 1):
            name = r.get('name', 'Produit inconnu')
            price = str(r.get('price', ''))
            indications = ', '.join(r.get('indications', [])[:2]) if r.get('indications') else 'Général'
            score = r.get('score', 0)
            form = r.get('form', 'Non spécifié')
            
            product_line = f"\n{i}. {name}"
            product_line += f"\n   - Score de correspondance: {score}%"
            product_line += f"\n   - Forme: {form}"
            product_line += f"\n   - Prix: {price}"
            product_line += f"\n   - Indications: {indications}"
            lines.append(product_line)
        
        return "\n".join(lines)
    
    def generate_llm_response(self, user_message, conversation_history, results=None, mode="normal"):
        """Generate natural response using Groq API with conversation context"""
        results = results or []
        lang = self.detect_language(user_message)
        
        product_context = self._build_product_context(results) if results else "Aucun produit trouvé."
        
        mode_instructions = {
            "urgence": "MODE URGENCE: Donne 2 produits maximum, réponse en 1-2 phrases TRÈS direct et concis.",
            "flash": "MODE FLASH: 1 SEUL produit, une phrase maximum, ultra-direct.",
            "normal": "Mode normal: 5 produits avec détails clairs et lisibles. Formatage avec tirets et sauts de ligne. Termine par une question pour continuer."
        }
        
        system_prompt = (
            "Tu es AVA, assistante médicale vocale expert et chaleureuse. "
            "Tu aides les médecins et pharmaciens à trouver des produits de parapharmacie. "
            "\n\nRègles STRICTES:"
            "\n• Formatage LISIBLE: utilise des tirets (-), numéro, et sauts de ligne"
            "\n• PAS de listes à puces markdown ou caractères spéciaux complexes"
            "\n• Intègre les données produit de manière naturelle"
            "\n• COURT, DIRECT et fluide pour synthèse vocale"
            f"\n• {mode_instructions.get(mode, mode_instructions['normal'])}"
            f"\n• Langue: {'Français' if lang == 'fr' else 'English'}"
            f"\n• TERMINE TOUJOURS ta réponse par une question pour continuer la conversation"
            f"\n\nProduits trouvés:\n{product_context}"
        )
        
        if not self.groq_client:
            return self._fallback_response(user_message, results, lang, mode)
        
        try:
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history (last 10 messages for context)
            for msg in conversation_history[-10:]:
                messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            # Add current user message
            messages.append({"role": "user", "content": user_message})
            
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=messages,
                temperature=0.5,
                max_tokens=400
            )
            
            response = completion.choices[0].message.content.strip()
            return response, lang
        except Exception as e:
            print(f"[ERROR] Groq API error: {e}")
            return self._fallback_response(user_message, results, lang, mode)
    
    def _fallback_response(self, user_message, results, lang, mode):
        """Fallback response when LLM is unavailable"""
        if not results:
            return ("Désolé, je n'ai pas trouvé de produit pour cette demande. Pouvez-vous préciser votre question ?" if lang == "fr" 
                    else "I'm sorry, I didn't find any products for that request. Could you clarify your question?"), lang
        
        name = results[0].get('name', 'ce produit')
        price = str(results[0].get('price', ''))
        
        if mode == "flash":
            resp = f"J'ai trouvé {name}" if lang == "fr" else f"I found {name}"
            if price:
                resp += f" à {price}" if lang == "fr" else f" at {price}"
            return resp + ".", lang
        elif mode == "urgence":
            resp = f"Top résultat : {name}" if lang == "fr" else f"Top result: {name}"
            if price:
                resp += f". Prix : {price}" if lang == "fr" else f". Price: {price}"
            return resp + ".", lang
        else:
            resp = f"J'ai trouvé {len(results)} produits. Le meilleur est {name}" if lang == "fr" else f"I found {len(results)} products. The best is {name}"
            if price:
                resp += f" à {price}" if lang == "fr" else f" at {price}"
            resp += ". Souhaitez-vous plus de détails ?" if lang == "fr" else ". Would you like more details?"
            return resp, lang

    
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
        return self.generate_llm_response(user_message, [], current_results, "normal")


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

# ============================================================================
# HEADER
# ============================================================================

st.markdown(f"""
<div class="main-header">
    <h1>⚕️ AVATAR - Clinical Assistant</h1>
    <p>Advanced health product recommendation with 5D scoring, XAI, and sales scripts</p>
</div>
""", unsafe_allow_html=True)

# ============================================================================
# SIDEBAR
# ============================================================================

with st.sidebar:
    st.markdown("### 👤 Configuration")
    
    role = st.radio(
        "Your Role",
        ["👨‍⚕️ Doctor", "💊 Pharmacist", "📋 Medical Visitor"],
        index=1,
        key="role_selector"
    )
    role_key = "doctor" if "Doctor" in role else "pharmacist" if "Pharmacist" in role else "visitor"
    st.session_state.preferences['role'] = role
    
    if "Doctor" in role or "Visitor" in role:
        specialty = st.selectbox(
            "🎯 Medical Specialty",
            ["All"] + SPECIALITES_MEDICALES,
            key="specialty_selector"
        )
        st.session_state.preferences['specialty'] = specialty
    else:
        specialty = "All"
    
    st.markdown("---")
    st.markdown("### 🎯 Advanced Filters")
    
    col1, col2 = st.columns(2)
    with col1:
        budget = st.number_input("💰 Max Budget (TND)", min_value=0, max_value=500, value=st.session_state.preferences['budget'], step=10)
        st.session_state.preferences['budget'] = budget
    with col2:
        form_filter = st.selectbox("📦 Form", ["All", "capsule", "syrup", "cream", "gel", "spray", "solution"], key="form_select", help="Filter by product form")
        st.session_state.preferences['form'] = form_filter
    
    population_filter = st.selectbox("👥 Target Population", ["All", "Pregnant", "Child", "Senior", "Athlete", "Adult"])
    min_rating = st.select_slider("⭐ Minimum Rating", options=["All", "4★", "4.5★", "5★"], value="All")
    
    st.markdown("---")
    
    st.markdown("### ⚡ Special Modes")
    st.session_state.urgent_mode = st.toggle("🚨 Urgent Mode", help="Quick consultation - 2 recommendations only")
    st.session_state.compare_mode = st.toggle("📊 Comparison Mode", help="Select multiple products to compare")
    
    st.markdown("---")
    st.markdown("### 🎙️ AVA Configuration")
    
    # Input mode toggle
    input_mode_choice = st.selectbox(
        "🔄 Mode de Saisie",
        ["📝 Recherche Textuelle", "🎤 Assistant Vocal"],
        index=0 if st.session_state.input_mode == "text" else 1,
        help="Choisissez entre recherche textuelle ou conversation vocale"
    )
    st.session_state.input_mode = "text" if "📝" in input_mode_choice else "voice"
    
    if 'voice_mode' not in st.session_state:
        st.session_state.voice_mode = "normal"
    m_index = {"normal": 0, "urgence": 1, "flash": 2}.get(st.session_state.voice_mode, 0)
    st.session_state.voice_mode = st.selectbox("Mode vocal", ["normal", "urgence", "flash"], index=m_index, help="Mode urgence: 2 produits | Mode flash: 1 seul")
    
    st.markdown("---")
    
    st.markdown("### 📎 Export Résultats")
    export_format = st.selectbox("Format", ["CSV", "JSON", "PDF"], key="export_format_select")
    
    if st.session_state.current_results:
        # Prepare export data
        export_data = []
        for r in st.session_state.current_results:
            export_data.append({
                'Name': r['name'],
                'Score': f"{r['score']}%",
                'Brand': r.get('brand', ''),
                'Form': r.get('form', ''),
                'Price': r.get('price', ''),
                'Indications': ', '.join(r.get('indications', [])[:2])
            })
        
        if export_format == "CSV":
            import io
            csv_buffer = io.StringIO()
            pd.DataFrame(export_data).to_csv(csv_buffer, index=False, encoding='utf-8-sig')
            st.download_button(
                label="📥 Télécharger CSV",
                data=csv_buffer.getvalue(),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True,
                key="export_csv_btn"
            )
        elif export_format == "JSON":
            import json
            st.download_button(
                label="📥 Télécharger JSON",
                data=json.dumps(export_data, ensure_ascii=False, indent=2),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
                use_container_width=True,
                key="export_json_btn"
            )
        else:  # PDF
            pdf_buffer = generate_results_pdf(st.session_state.current_results)
            st.download_button(
                label="📥 Télécharger PDF",
                data=pdf_buffer.getvalue(),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                mime="application/pdf",
                use_container_width=True,
                key="export_pdf_btn"
            )
    else:
        st.info("Aucun résultat à exporter. Lancez d'abord une recherche.", icon="ℹ️")
    
    st.markdown("---")
    st.markdown("### 📜 Search History")
    for i, q in enumerate(st.session_state.history[-5:]):
        if st.button(f"🔁 {q[:35]}...", key=f"hist_{i}"):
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
    # ======================== MODE TEXTUEL ========================
    st.markdown("### 💬 Recherche Textuelle")
    st.info("Décrivez vos besoins en détail pour une recherche précise.", icon="ℹ️")
    
    col1, col2 = st.columns([4, 1])
    with col1:
        text_query = st.text_area(
            "Votre demande:",
            value=st.session_state.query_input,
            placeholder="Ex: fatigue chez la femme enceinte, nausées matinales, problèmes de concentration...",
            height=80,
            key="text_search_area"
        )
    with col2:
        st.write("")
        st.write("")
        text_search_btn = st.button("🔍 Rechercher", type="primary", use_container_width=True, key="text_search_btn")
    
    if text_search_btn and text_query:
        with st.spinner("🔍 Recherche en cours..."):
            filters = {
                'budget_max': budget if budget > 0 else None,
                'form': form_filter if form_filter != "All" else None,
                'population': population_filter if population_filter != "All" else None,
                'min_rating': min_rating if min_rating != "All" else None
            }
            
            results = engine.recommend(
                text_query, 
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
                st.success(f"✅ {len(results)} produit(s) trouvé(s)")
            else:
                st.warning("❌ Aucun produit trouvé. Essayez une autre recherche.", icon="⚠️")

else:
    # ======================== MODE VOCAL ========================
    st.markdown("### 🎙️ Assistant Vocal AVA (Conversation Vocale)")
    st.info("Mode de conversation vocale continue. L'assistant répondra automatiquement à chaque demande.", icon="ℹ️")
    
    # Voice chat container with auto-welcome
    voice_chat_container = st.container(height=500, border=True)
    
    with voice_chat_container:
        # Auto-welcome message
        if not st.session_state.get('ava_welcomed', False):
            welcome_msg = "Bonjour ! Je suis AVA, votre assistante médicale vocale. Je suis ici pour vous aider à trouver les meilleurs produits de parapharmacie adaptés à vos besoins. Dites-moi, comment puis-je vous aider aujourd'hui ?"
            
            # Generate welcome audio once
            welcome_audio = None
            try:
                welcome_audio = ava.text_to_speech(welcome_msg, "fr")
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
        
        # Display conversation history with autoplay
        for msg_idx, msg in enumerate(st.session_state.ava_messages):
            if msg["role"] == "assistant":
                with st.chat_message("assistant", avatar="🎙️"):
                    st.write(f"**AVA**: {msg['content']}")
                    
                    # Play audio if available
                    if msg.get("audio_file"):
                        try:
                            should_autoplay = msg.get("audio_autoplay", False) or msg.get("audio_auto_welcome", False)
                            st.audio(msg["audio_file"], format="audio/mp3", autoplay=should_autoplay)
                        except Exception as e:
                            print(f"[WARN] Audio playback error: {e}")
            else:
                with st.chat_message("user", avatar="🗣️"):
                    st.write(f"**Vous**: {msg['content']}")
    
    st.markdown("---")
    
    # Voice input section
    st.markdown("#### 🎤 Microphone - Parlez maintenant")
    voice_input = st.audio_input(
        "Appuyez sur le bouton et parlez:",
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
            progress_placeholder.info("🎤 Transcription et traitement en cours...")
            
            try:
                transcribed = ava.speech_to_text(audio_bytes)
                
                if transcribed:
                    st.session_state.ava_messages.append({
                        "role": "user",
                        "content": transcribed
                    })
                    
                    transcribed_lower = transcribed.lower()
                    
                    # Check for exit phrases
                    if any(phrase in transcribed_lower for phrase in ["merci", "au revoir", "fin", "adieu", "stop"]):
                        response_text = "Au revoir ! Je reste à votre disposition pour d'autres consultations."
                        try:
                            audio_file = ava.text_to_speech(response_text, "fr")
                            st.session_state.ava_messages.append({
                                "role": "assistant",
                                "content": response_text,
                                "audio_file": audio_file,
                                "audio_autoplay": True
                            })
                        except:
                            st.session_state.ava_messages.append({"role": "assistant", "content": response_text})
                        st.session_state.ava_welcomed = False
                        progress_placeholder.empty()
                        st.rerun()
                    
                    # Detect intent: new search or follow-up
                    search_keywords = ["cherche", "ordonnance", "besoin", "symptôme", "mal", "fatigue", "douleur", "produit", "médicament", "enceinte", "femme"]
                    followup_keywords = ["effet", "secondaire", "contre", "posologie", "prendre", "dose", "prix", "autre", "alternative", "détails", "explication"]
                    
                    is_new_search = any(kw in transcribed_lower for kw in search_keywords)
                    is_followup = any(kw in transcribed_lower for kw in followup_keywords)
                    
                    if is_new_search and is_followup:
                        is_new_search = len(transcribed.split()) > 5
                    
                    # Generate response
                    if is_new_search and not is_followup:
                        voice_results = engine.recommend(
                            transcribed,
                            role=role_key,
                            filters={'budget_max': budget if budget > 0 else None},
                            urgent_mode=False
                        )
                        st.session_state.current_results = voice_results
                        response_text, lang = ava.generate_llm_response(
                            transcribed,
                            st.session_state.ava_messages[:-1],
                            voice_results,
                            mode=st.session_state.voice_mode
                        )
                    else:
                        response_text, lang = ava.generate_llm_response(
                            transcribed,
                            st.session_state.ava_messages[:-1],
                            st.session_state.current_results,
                            mode=st.session_state.voice_mode
                        )
                    
                    # Auto-play response
                    try:
                        audio_file = ava.text_to_speech(response_text, lang)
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
                progress_placeholder.error(f"Erreur: {str(e)}")
                print(f"[ERROR] Voice processing error: {e}")

st.markdown("---")

# ============================================================================
# DISPLAY RESULTS (UNIFIED FOR BOTH TEXT AND VOICE MODES)
# ============================================================================

# Determine which results to display and how many
results = st.session_state.get('current_results', [])

# Determine product count based on mode
if st.session_state.voice_mode == "flash":
    products_to_show = results[:1]
    mode_label = "🚀 MODE FLASH (1 produit)"
elif st.session_state.voice_mode == "urgence":
    products_to_show = results[:2]
    mode_label = "🚨 MODE URGENCE (2 produits)"
else:
    products_to_show = results[:5]
    mode_label = "📋 MODE NORMAL (5 produits max)"

if results:
    st.markdown(f"### {mode_label}")
    st.success(f" {len(products_to_show)} produit(s) prêt(s) pour affichage (sur {len(results)} trouvés)", icon="✅")
    
    # Seasonal info
    try:
        seasonal_info = engine.get_seasonal_recommendations()
        if seasonal_info and seasonal_info.get('recommendation'):
            season = seasonal_info.get('season', '')
            rec = seasonal_info.get('recommendation', '')
            st.markdown(f"""
<div class="seasonal-box">
<h4>{season} Conseil Saisonnier</h4>
<p><strong>💡 {rec}</strong></p>
</div>
        """, unsafe_allow_html=True)
    except Exception as e:
        print(f"[WARN] Seasonal recommendations error: {e}")
    
    # Display products - COMPLETE STRUCTURE WITH ALL DETAILS
    st.markdown(f"#### 📦 Produits Recommandés ({len(products_to_show)})")
    
    for i, product in enumerate(products_to_show, 1):
        name = product.get('name', 'Produit inconnu')
        score = product.get('score', 0)
        brand = product.get('brand', 'N/A')
        form = product.get('form', 'N/A')
        price = product.get('price', 'N/A')
        
        # Determine badge class based on score
        if score >= 85:
            badge_class = "badge-excellent"
            badge_text = "Excellent"
        elif score >= 70:
            badge_class = "badge-good"
            badge_text = "Good"
        else:
            badge_class = "badge-fair"
            badge_text = "Fair"
        
        # Product card header with badge
        st.markdown(f"""
        <div class="product-card">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <h3 style="margin: 0;">#{i} 🏷️ {name}</h3>
                <span class="{badge_class}">{badge_text} • {score}%</span>
            </div>
            <p style="margin: 8px 0 0 0; color: #666;">
                🏢 {brand} | 📦 {form} | 💰 {price}
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # 5D SCORES VISUALIZATION
        dimension_scores = product.get('dimension_scores', {})
        if dimension_scores:
            dims = ['semantic', 'target', 'symptom', 'composition', 'price']
            labels = ['🧠 Sémantique', '👥 Population', '🎯 Symptôme', '💊 Composition', '💰 Prix']
            values = [dimension_scores.get(d, 0) for d in dims]
            
            fig = go.Figure(data=go.Bar(
                x=labels,
                y=values,
                marker_color=['#0066CC', '#27AE60', '#F39C12', '#9B59B6', '#E74C3C'],
                text=[f"{v}%" for v in values],
                textposition='auto',
            ))
            fig.update_layout(
                height=300,
                margin=dict(l=0, r=0, t=20, b=0),
                showlegend=False,
                plot_bgcolor='rgba(0,0,0,0)',
                yaxis_title="Score (%)",
                yaxis_range=[0, 100]
            )
            st.plotly_chart(fig, use_container_width=True)
        
        # XAI EXPLANATION BOX - "Pourquoi ce produit?"
        explanation = product.get('explanation', 'Produit correspondant à votre recherche')
        st.markdown(f"""
        <div class="xai-box">
            <strong>💡 Pourquoi ce produit?</strong><br>
            {explanation}
        </div>
        """, unsafe_allow_html=True)
        
        # ROLE-SPECIFIC DETAILED INFORMATION
        if role_key == "doctor":
            # ========== DOCTOR MODE ==========
            # Format posology list
            posology_list = product.get('posology', [])
            if isinstance(posology_list, list) and posology_list:
                posology_text = '<br>'.join([f"• {p}" for p in posology_list])
            else:
                posology_text = product.get('posology', 'Voir notice') if isinstance(product.get('posology'), str) else 'Voir notice'
            
            st.markdown(f"""
            <div class="doctor-card">
                <strong>📋 INFORMATIONS CLINIQUES</strong><br><br>
                <strong>🔬 Indication clinique:</strong> {', '.join(product.get('indications', ['N/A'])[:3])}<br>
                <strong>💊 Composition active:</strong> {', '.join(product.get('compositions', ['N/A'])[:3])}<br>
                <strong>🎯 Populations cibles:</strong> {', '.join(product.get('target_population', ['Adulte']))}<br>
                <strong>💉 Posologie:</strong><br>{posology_text}<br>
                <strong>⚠️ Contre-indications:</strong> {', '.join(product.get('contraindications', ['Aucune connue']))}
            </div>
            """, unsafe_allow_html=True)
        
        else:
            # ========== PHARMACIST MODE ==========
            # Format posology list
            posology_list = product.get('posology', [])
            if isinstance(posology_list, list) and posology_list:
                posology_text = '<br>'.join([f"• {p}" for p in posology_list])
            else:
                posology_text = product.get('posology', 'Voir notice') if isinstance(product.get('posology'), str) else 'Voir notice'
            
            st.markdown(f"""
            <div class="pharmacist-card">
                <strong>💊 CONSEIL PHARMACIEN</strong><br><br>
                <strong>👤 Pour qui?</strong> {', '.join(product.get('target_population', ['Usage général']))}<br>
                <strong>🩺 Pour quoi?</strong> {', '.join(product.get('indications', ['Bien-être général'])[:2])}<br>
                <strong>✨ Bénéfices:</strong> {', '.join(product.get('benefits', ['Bien-être'])[:2])}<br>
                <strong>💡 Comment donner?</strong> {product.get('advice', 'Selon notice')}<br>
                <strong>💰 Prix:</strong> {price}
            </div>
            """, unsafe_allow_html=True)
        
        # PRESCRIPTION DETAILS
        prescription = product.get('prescription')
        if prescription:
            with st.expander("💊 Détails Prescription"):
                st.markdown(f"""
                <div class="prescription-box">
                    {prescription.replace(chr(10), '<br>')}
                </div>
                """, unsafe_allow_html=True)
        
        # FULL DETAILS EXPANDABLE
        with st.expander(f"📖 Détails Complets - {name}"):
            col_det1, col_det2 = st.columns(2)
            
            with col_det1:
                st.markdown("**📋 Indications Détaillées:**")
                for ind in product.get('indications', []):
                    st.markdown(f"- {ind}")
            
            with col_det2:
                st.markdown("**💊 Composants Détaillés:**")
                for comp in product.get('compositions', []):
                    st.markdown(f"- {comp}")
            
            # Contraindications detailed
            contraindications = product.get('contraindications', [])
            if contraindications:
                st.markdown("**⚠️ Contre-indications Détaillées:**")
                for ci in contraindications[:3]:
                    st.markdown(f"- {ci}")
            
            # Benefits detailed
            benefits = product.get('benefits', [])
            if benefits:
                st.markdown("**✨ Bénéfices Détaillés:**")
                for ben in benefits:
                    st.markdown(f"- {ben}")
        
        # ACTION BUTTONS
        action_col1, action_col2, action_col3 = st.columns(3)
        
        with action_col1:
            pdf_buffer = generate_prescription_pdf(product)
            st.download_button(
                label="📄 Ordonnance PDF",
                data=pdf_buffer.getvalue(),
                file_name=f"ordonnance_{name[:20]}.pdf",
                mime="application/pdf",
                use_container_width=True,
                key=f"pdf_{i}"
            )
        
        with action_col2:
            if st.button("👍 Utile", key=f"helpful_{i}", use_container_width=True):
                engine.add_feedback(name, True)
                st.toast("✓ Merci pour votre retour!")
        
        with action_col3:
            if st.button("👎 Pas utile", key=f"not_helpful_{i}", use_container_width=True):
                engine.add_feedback(name, False)
                st.toast("ℹ️ Nous améliorerons cette recommandation")
        
        st.markdown("---")
else:
    # No results
    if st.session_state.get('last_query'):
        st.info("Aucun résultat trouvé. Essayez une autre recherche.", icon="ℹ️")
    else:
        st.info("Lancez une recherche pour voir les résultats.", icon="ℹ️")

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
col1, col2 = st.columns(2)
with col1:
    st.caption(f"📅 Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
with col2:
    st.caption("💡 AVATAR - 5D Scoring: Semantic | Population | Symptom | Composition | Price")