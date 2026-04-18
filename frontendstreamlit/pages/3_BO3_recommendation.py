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
        """Detect language: French, Arabic, or English"""
        # Arabic detection - Arabic Unicode range
        if re.search(r'[\u0600-\u06FF]', text):
            return "ar"
        
        # French detection - French specific characters and common words
        french_indicators = r'[éèêàâçîïôûùü]|bon|bonjour|jour|merci|oui|non|pour|et|le|la|de|des|un|une|ça|c\'est'
        if re.search(french_indicators, text, re.IGNORECASE):
            return "fr"
        
        # Default to English
        return "en"
    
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
        """Convert audio bytes to text using Whisper - multilingual"""
        try:
            model = self._get_model()
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as fp:
                fp.write(audio_bytes)
                tmp_path = fp.name
            
            # Medical keywords for all supported languages
            medical_prompt = "medicine, medication, product, pregnancy, children, adults, pain, fatigue, cream, syrup, capsule, medicament, ordonnance, injection, mal, enceinte, enfants, traitement, مرض, دواء, حامل, أطفال, ألم, كريم, شراب"
            
            # Transcribe with auto-language detection
            result = model.transcribe(tmp_path, initial_prompt=medical_prompt)
            try:
                os.unlink(tmp_path)
            except:
                pass
            
            transcribed_text = result["text"].strip()
            detected_lang = result.get("language", "en")  # Whisper detects language
            
            return transcribed_text
        except Exception as e:
            print(f"[ERROR] Speech to text failed: {e}")
            return ""
    
    async def _async_text_to_speech(self, text, lang="en"):
        """Convert text to speech using Edge TTS with multilingual support"""
        try:
            # Map language codes to Edge TTS voices
            voices = {
                "fr": "fr-FR-DeniseNeural",
                "en": "en-GB-SoniaNeural",
                "ar": "ar-AE-FatimaNeural"
            }
            voice = voices.get(lang, "en-GB-SoniaNeural")
            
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
    
    def _build_product_context(self, results, lang="en"):
        """Build product information for LLM context - brief summaries for voice"""
        if not results:
            if lang == "fr":
                return "No products found."
            elif lang == "ar":
                return "لم يتم العثور على منتجات."
            else:
                return "No products found."
        
        if lang == "fr":
            lines = ["Voici mes recommandations:"]
            for i, r in enumerate(results[:5], 1):
                name = r.get('name', 'Produit inconnu')
                score = r.get('score', 0)
                indications = ', '.join(r.get('indications', [])[:1]) if r.get('indications') else 'Général'
                target_pop = ', '.join(r.get('target_population', ['Adulte'])[:1])
                
                product_line = f"\n{i}. {name} ({score}%) - Pour: {indications} - Cible: {target_pop}"
                lines.append(product_line)
        elif lang == "ar":
            lines = ["إليك توصياتي:"]
            for i, r in enumerate(results[:5], 1):
                name = r.get('name', 'منتج مجهول')
                score = r.get('score', 0)
                indications = ', '.join(r.get('indications', [])[:1]) if r.get('indications') else 'عام'
                
                product_line = f"\n{i}. {name} ({score}%) - ل: {indications}"
                lines.append(product_line)
        else:  # English
            lines = ["Here are my recommendations:"]
            for i, r in enumerate(results[:5], 1):
                name = r.get('name', 'Unknown Product')
                score = r.get('score', 0)
                indications = ', '.join(r.get('indications', [])[:1]) if r.get('indications') else 'General'
                target_pop = ', '.join(r.get('target_population', ['Adult'])[:1])
                
                product_line = f"\n{i}. {name} ({score}%) - For: {indications} - Target: {target_pop}"
                lines.append(product_line)
        
        return "\n".join(lines)
    
    def generate_llm_response(self, user_message, conversation_history, results=None, mode="normal", force_lang=None):
        """Generate natural response using Groq API with conversation context
        
        Args:
            force_lang: Force output language ('en', 'fr', 'ar') - overrides detection
        """
        results = results or []
        # Use forced language if provided, otherwise detect from user message
        lang = force_lang if force_lang else self.detect_language(user_message)
        
        # Use language-filtered history to prevent LLM confusion with multilingual context
        filtered_history = self.get_language_filtered_history(conversation_history, lang)
        
        product_context = self._build_product_context(results, lang) if results else ""
        
        # Build system prompt based on language with STRICTER language-purity rules
        if lang == "fr":
            system_prompt = (
                "🇫🇷 **PARLEZ UNIQUEMENT EN FRANÇAIS - PAS UN SEUL MOT DANS UNE AUTRE LANGUE** 🇫🇷\n\n"
                "Tu es AVA, assistante médicale vocale experte et empathique.\n"
                "Tu aides les médecins et pharmaciens à trouver produits VITAL.\n\n"
                "RÈGLES STRICTES - **ABSOLUMENT NON-NÉGOCIABLES**:\n"
                "1) **TOUTE réponse DOIT être 100% EN FRANÇAIS** - pas un seul mot en anglais, arabe, ou autre langue\n"
                "2) Parle BRIÈVEMENT (3-4 phrases max) des produits trouvés\n"
                "3) ⚠️ CRITIQUE: UNIQUEMENT les produits VITAL ci-dessous, JAMAIS Aspirine/Ibuprofen/Paracetamol\n"
                "4) Si NO produits trouvés: dis 'Aucun produit VITAL trouvé'\n"
                "5) Termine TOUJOURS par une question en FRANÇAIS\n"
                "6) Ne jamais mélanger avec d'autres langues\n\n"
                f"Produits disponibles:\n{product_context}\n\n"
                "Format: Sois naturelle, conversationnelle, brève, vocale-friendly et **100% FRANÇAISE**."
            )
        elif lang == "ar":
            system_prompt = (
                "🇸🇦 **تحدثي بالعربية فقط - لا كلمات بلغات أخرى** 🇸🇦\n\n"
                "أنتِ AVA، مساعدة طبية صوتية خبيرة وتعاطفية.\n"
                "تساعدين الأطباء والصيادلة في العثور على منتجات VITAL.\n\n"
                "القواعد الصارمة - **ملزمة تماماً**:\n"
                "1) **جميع ردودك يجب أن تكون بالعربية حصراً 100٪** - لا فرنسية ولا إنجليزية ولا لغات أخرى\n"
                "2) تحدثي بإيجاز (3-4 جمل كحد أقصى) عن المنتجات الموجودة\n"
                "3) استخدمي منتجات VITAL فقط، بدون Aspirine أو Ibuprofen أو Paracetamol\n"
                "4) إذا لا توجد منتجات: قولي 'لم يتم العثور على منتجات VITAL'\n"
                "5) أنهي دائماً بسؤال بالعربية\n"
                "6) لا تخلطي مع لغات أخرى\n\n"
                f"المنتجات المتاحة:\n{product_context}\n\n"
                "الصيغة: كوني طبيعية وحوارية وموجزة وملائمة للصوت و**عربية بنسبة 100٪**."
            )
        else:  # English
            system_prompt = (
                "🇺🇸 **SPEAK ONLY IN ENGLISH - NOT A SINGLE WORD IN OTHER LANGUAGES** 🇺🇸\n\n"
                "You are AVA, an expert and empathetic voice medical assistant.\n"
                "You help doctors and pharmacists find VITAL products.\n\n"
                "STRICT RULES - **ABSOLUTELY NON-NEGOTIABLE**:\n"
                "1) **ALL responses MUST be 100% ENGLISH** - never French, Arabic, or other languages\n"
                "2) Speak BRIEFLY (3-4 sentences max) about found products\n"
                "3) Use ONLY provided VITAL products, NEVER Aspirin/Ibuprofen/Paracetamol\n"
                "4) If NO products found, say: 'No VITAL products found for this search'\n"
                "5) ALWAYS end with a question in ENGLISH\n"
                "6) Never mix with other languages\n\n"
                f"Available products:\n{product_context}\n\n"
                "Style: Be natural, conversational, brief, voice-friendly and **100% ENGLISH**."
            )
        
        try:
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add language-filtered conversation history (prevent multilingual confusion)
            for msg in filtered_history[-10:]:
                messages.append({"role": msg["role"], "content": msg["content"]})
            
            # Add current message
            messages.append({"role": "user", "content": user_message})
            
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=messages,
                temperature=0.3,
                max_tokens=300
            )
            
            response = completion.choices[0].message.content.strip()
            
            # VALIDATION 1: Check for hallucinated non-VITAL products
            forbidden_terms = ['aspirine', 'aspirin', 'ibuprofen', 'paracetamol', 'acetaminophen', 'tylenol', 'advil']
            if any(term in response.lower() for term in forbidden_terms):
                return self._fallback_response(user_message, results, lang, mode)
            
            # VALIDATION 2: Language purity check - if forced language, ensure response is in that language
            if force_lang:
                response_lang = self.detect_language(response)
                if response_lang != lang:
                    # LLM mixed languages - use fallback to ensure purity
                    return self._fallback_response(user_message, results, lang, mode)
            
            return response, lang
        except Exception as e:
            print(f"[ERROR] Groq API error: {e}")
            return self._fallback_response(user_message, results, lang, mode)
    
    def _fallback_response(self, user_message, results, lang, mode):
        """Fallback response when LLM is unavailable - multilingual support"""
        if not results:
            if lang == "fr":
                return "Désolé, je n'ai pas trouvé de produit. Précisez votre question s'il vous plaît.", lang
            elif lang == "ar":
                return "آسف، لم أجد أي منتج. يرجى توضيح سؤالك.", lang
            else:
                return "Sorry, I couldn't find any products. Please clarify your question.", lang
        
        # Build response with product details
        if lang == "fr":
            if mode == "flash":
                name = results[0].get('name', 'ce produit')
                indications = ', '.join(results[0].get('indications', [])[:1]) if results[0].get('indications') else 'usage général'
                return f"J'ai trouvé {name} pour {indications}. Consultez le panel pour plus de détails. Autre question ?", lang
            elif mode == "urgent":
                name = results[0].get('name', 'ce produit')
                indications = ', '.join(results[0].get('indications', [])[:1]) if results[0].get('indications') else 'usage général'
                return f"Top résultat : {name} ({indications}). Consultez le panel pour plus. Avez-vous d'autres questions ?", lang
            else:
                top_names = ", ".join([r.get('name', 'produit')[:20] for r in results[:3]])
                return f"J'ai trouvé {len(results)} produits. Top 3 : {top_names}. Consultez le panel pour details complets. Qui vous intéresse ?", lang
        elif lang == "ar":
            if mode == "flash":
                name = results[0].get('name', 'هذا المنتج')
                indications = ', '.join(results[0].get('indications', [])[:1]) if results[0].get('indications') else 'الاستخدام العام'
                return f"وجدت {name} ل {indications}. اطلع على اللوحة لمزيد من التفاصيل. سؤال آخر؟", lang
            elif mode == "urgent":
                name = results[0].get('name', 'هذا المنتج')
                return f"النتيجة الأولى: {name}. راجع اللوحة للمزيد. هل لديك أسئلة أخرى؟", lang
            else:
                top_names = ", ".join([r.get('name', 'منتج')[:20] for r in results[:3]])
                return f"وجدت {len(results)} منتج. أفضل 3: {top_names}. اطلع على اللوحة للتفاصيل. ما الذي يهمك؟", lang
        else:  # English
            if mode == "flash":
                name = results[0].get('name', 'this product')
                indications = ', '.join(results[0].get('indications', [])[:1]) if results[0].get('indications') else 'general use'
                return f"I found {name} for {indications}. Check the panel for more details. Any other questions?", lang
            elif mode == "urgent":
                name = results[0].get('name', 'this product')
                indications = ', '.join(results[0].get('indications', [])[:1]) if results[0].get('indications') else 'general use'
                return f"Top result: {name} ({indications}). Check the panel for more. Interested?", lang
            else:
                top_names = ", ".join([r.get('name', 'product')[:20] for r in results[:3]])
                return f"I found {len(results)} products. Top 3: {top_names}. Check the panel for full details. Which interests you?", lang
    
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
# SIDEBAR
# ============================================================================

with st.sidebar:
    st.markdown("### 👤 Configuration")
    
    role = st.radio(
        "Your Role",
        ["👨‍⚕️ Doctor", "💊 Pharmacist"],
        index=1,
        key="role_selector"
    )
    role_key = "doctor" if "Doctor" in role else "pharmacist"
    st.session_state.preferences['role'] = role
    
    if "Doctor" in role:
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
    st.session_state.compare_mode = st.toggle("📊 Comparison Mode", help="Select multiple products to compare")
    
    st.markdown("---")
    st.markdown("### 🎙️ Voice Configuration")
    
    # Input mode toggle
    input_mode_choice = st.selectbox(
        "🔄 Input Mode",
        ["📝 Text Search", "🎤 Voice Assistant"],
        index=0 if st.session_state.input_mode == "text" else 1,
        help="Choose between text search or voice conversation"
    )
    st.session_state.input_mode = "text" if "📝" in input_mode_choice else "voice"
    
    if 'voice_mode' not in st.session_state:
        st.session_state.voice_mode = "normal"
    m_index = {"normal": 0, "urgent": 1, "flash": 2}.get(st.session_state.voice_mode, 0)
    st.session_state.voice_mode = st.selectbox("Voice Mode", ["normal", "urgent", "flash"], index=m_index, help="Urgent: 2 products | Flash: 1 only")
    
    st.markdown("---")
    
    st.markdown("### 📎 Export Results")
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
                label="📥 Download CSV",
                data=csv_buffer.getvalue(),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True,
                key="export_csv_btn"
            )
        elif export_format == "JSON":
            import json
            st.download_button(
                label="📥 Download JSON",
                data=json.dumps(export_data, ensure_ascii=False, indent=2),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
                use_container_width=True,
                key="export_json_btn"
            )
        else:  # PDF
            pdf_buffer = generate_results_pdf(st.session_state.current_results)
            st.download_button(
                label="📥 Download PDF",
                data=pdf_buffer.getvalue(),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                mime="application/pdf",
                use_container_width=True,
                key="export_pdf_btn"
            )
    else:
        st.info("No results to export. Run a search first.", icon="ℹ️")
    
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
                            should_autoplay = msg.get("audio_autoplay", False)
                            st.audio(msg["audio_file"], format="audio/mp3", autoplay=should_autoplay)
                        except Exception as e:
                            print(f"[WARN] Audio playback error: {e}")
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
                    transcribed = ava.speech_to_text(audio_bytes)
                    
                    if transcribed:
                        transcribed_lower = transcribed.lower()
                        
                        # Detect language from transcribed text
                        user_lang = ava.detect_language(transcribed)
                        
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
                        
                        # Multilingual intent detection
                        search_keywords = {
                            "en": ["find", "product", "recommend", "need", "pain", "symptom", "problem", "medicine", "pregnant", "tired", "cream", "gel", "looking", "show", "what", "any", "children"],
                            "fr": ["cherche", "produit", "recommande", "besoin", "douleur", "symptôme", "problème", "médicament", "enceinte", "fatigue", "crème", "gel", "chercher", "trouvez", "avoir", "quoi", "enfants"],
                            "ar": ["أبحث", "منتج", "أحتاج", "ألم", "عرض", "مرض", "دواء", "حامل", "تعب", "كريم", "جل", "أريد", "اطلب", "ماذا", "للأطفال", "للحامل"]
                        }
                        # Followup keywords (for questions about already-recommended products)
                        # Removed: "pour"(FR), "for"(EN), "للأطفال"/"للحامل"(AR) - these are NEW_SEARCH indicators
                        followup_keywords = {
                            "en": ["effect", "side", "dose", "how", "price", "cost", "more", "another", "details", "explain", "tell", "about", "dosage", "side effect"],
                            "fr": ["effet", "côté", "dose", "comment", "prix", "coût", "plus", "autre", "détails", "explique", "raconte", "sur", "posologie", "interaction"],
                            "ar": ["تأثير", "جانب", "جرعة", "كيف", "السعر", "التكلفة", "المزيد", "آخر", "التفاصيل", "اشرح", "عن", "الجرعة", "التفاعل"]
                        }
                        
                        keywords_by_lang = search_keywords.get(user_lang, search_keywords["en"])
                        followup_by_lang = followup_keywords.get(user_lang, followup_keywords["en"])
                        
                        is_new_search = any(kw in transcribed_lower for kw in keywords_by_lang)
                        is_followup = any(kw in transcribed_lower for kw in followup_by_lang)
                        
                        # Disambiguate: if both detected, check message length
                        if is_new_search and is_followup:
                            is_new_search = len(transcribed.split()) > 5
                        
                        # Generate response and products
                        if is_new_search and not is_followup:
                            # New search - recommend products
                            voice_results = engine.recommend(
                                transcribed,
                                role=role_key,
                                filters={'budget_max': budget if budget > 0 else None},
                                urgent_mode=False
                            )
                            st.session_state.current_results = voice_results
                            
                            # Track current symptom for persistence (FIX_2)
                            st.session_state.current_symptom = transcribed
                            
                            # Apply mode limiting (FIX_3) - limit results based on voice mode
                            limited_results = ava.limit_by_mode(voice_results, st.session_state.voice_mode)
                            
                            # Use LLM for intelligent product-aware response with language forcing (FIX_1)
                            response_text, resp_lang = ava.generate_llm_response(
                                transcribed,
                                st.session_state.ava_messages,
                                results=limited_results,
                                mode=st.session_state.voice_mode,
                                force_lang=st.session_state.current_user_lang  # Force consistency
                            )
                            lang = resp_lang
                        else:
                            # Follow-up question or no intent detected - use LLM with current results
                            current_results = st.session_state.get('current_results', [])
                            
                            # Apply mode limiting to follow-up results too
                            limited_results = ava.limit_by_mode(current_results, st.session_state.voice_mode)
                            
                            # Use LLM with language forcing
                            response_text, resp_lang = ava.generate_llm_response(
                                transcribed,
                                st.session_state.ava_messages,
                                results=limited_results,
                                mode=st.session_state.voice_mode,
                                force_lang=st.session_state.current_user_lang  # Force consistency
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
                            <strong>⚠️ Contraindications:</strong> {', '.join(product.get('contraindications', ['None known'])[:1])}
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
        st.success(f"✅ {len(products_to_show)} product(s) ready (from {len(results)} found)", icon="✅")
        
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
        
        # Display products - COMPLETE STRUCTURE WITH ALL DETAILS
        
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
                labels = ['🧠 Semantic', '👥 Population', '🎯 Symptom', '💊 Composition', '💰 Price']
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
            
            # XAI EXPLANATION BOX - "Why this product?"
            explanation = product.get('explanation', 'Product matching your search')
            st.markdown(f"""
            <div class="xai-box">
                <strong>💡 Why this product?</strong><br>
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
                    posology_text = product.get('posology', 'See package') if isinstance(product.get('posology'), str) else 'See package'
                
                st.markdown(f"""
                <div class="doctor-card">
                    <strong>📋 CLINICAL INFORMATION</strong><br><br>
                    <strong>🔬 Clinical Indication:</strong> {', '.join(product.get('indications', ['N/A'])[:3])}<br>
                    <strong>💊 Active Composition:</strong> {', '.join(product.get('compositions', ['N/A'])[:3])}<br>
                    <strong>🎯 Target Populations:</strong> {', '.join(product.get('target_population', ['Adult']))}<br>
                    <strong>💉 Dosage:</strong><br>{posology_text}<br>
                    <strong>⚠️ Contraindications:</strong> {', '.join(product.get('contraindications', ['None known']))}
                </div>
                """, unsafe_allow_html=True)
            
            else:
                # ========== PHARMACIST MODE ==========
                # Format posology list
                posology_list = product.get('posology', [])
                if isinstance(posology_list, list) and posology_list:
                    posology_text = '<br>'.join([f"• {p}" for p in posology_list])
                else:
                    posology_text = product.get('posology', 'See package') if isinstance(product.get('posology'), str) else 'See package'
                
                st.markdown(f"""
                <div class="pharmacist-card">
                    <strong>💊 PHARMACIST ADVICE</strong><br><br>
                    <strong>👤 For Whom?</strong> {', '.join(product.get('target_population', ['General use']))}<br>
                    <strong>🩺 For What?</strong> {', '.join(product.get('indications', ['General wellness'])[:2])}<br>
                    <strong>✨ Benefits:</strong> {', '.join(product.get('benefits', ['Wellness'])[:2])}<br>
                    <strong>💡 How to Take?</strong> {product.get('advice', 'See package')}<br>
                    <strong>💰 Price:</strong> {price}
                </div>
                """, unsafe_allow_html=True)
        
        # PRESCRIPTION DETAILS
        prescription = product.get('prescription')
        if prescription:
            with st.expander("💊 Prescription Details"):
                st.markdown(f"""
                <div class="prescription-box">
                    {prescription.replace(chr(10), '<br>')}
                </div>
                """, unsafe_allow_html=True)
        
        # FULL DETAILS EXPANDABLE
        with st.expander(f"📖 Full Details - {name}"):
            col_det1, col_det2 = st.columns(2)
            
            with col_det1:
                st.markdown("**📋 Detailed Indications:**")
                for ind in product.get('indications', []):
                    st.markdown(f"- {ind}")
            
            with col_det2:
                st.markdown("**💊 Detailed Compositions:**")
                for comp in product.get('compositions', []):
                    st.markdown(f"- {comp}")
            
            # Contraindications detailed
            contraindications = product.get('contraindications', [])
            if contraindications:
                st.markdown("**⚠️ Detailed Contraindications:**")
                for ci in contraindications[:3]:
                    st.markdown(f"- {ci}")
            
            # Benefits detailed
            benefits = product.get('benefits', [])
            if benefits:
                st.markdown("**✨ Detailed Benefits:**")
                for ben in benefits:
                    st.markdown(f"- {ben}")
        
        # ACTION BUTTONS
        action_col1, action_col2, action_col3 = st.columns(3)
        
        with action_col1:
            pdf_buffer = generate_prescription_pdf(product)
            st.download_button(
                label="📄 Download Prescription PDF",
                data=pdf_buffer.getvalue(),
                file_name=f"prescription_{name[:20]}.pdf",
                mime="application/pdf",
                use_container_width=True,
                key=f"pdf_{i}"
            )
        
        with action_col2:
            if st.button("👍 Helpful", key=f"helpful_{i}", use_container_width=True):
                engine.add_feedback(name, True)
                st.toast("✓ Thank you for your feedback!")
        
        with action_col3:
            if st.button("👎 Not Helpful", key=f"not_helpful_{i}", use_container_width=True):
                engine.add_feedback(name, False)
                st.toast("ℹ️ We will improve this recommendation")
        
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