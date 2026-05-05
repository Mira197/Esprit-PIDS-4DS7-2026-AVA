from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import tempfile
import os
import json
import re
from fastapi.responses import Response
from dotenv import load_dotenv

# Load environment variables (ElevenLabs, D-ID, Groq keys)
load_dotenv(override=True)

# Startup verification
print("--- STARTUP: ENVIRONMENT CHECK ---")
print(f"GROQ_API_KEY: {'OK' if os.environ.get('GROQ_API_KEY') else 'MISSING'}")
print(f"DID_API_KEY: {'OK' if os.environ.get('DID_API_KEY') else 'MISSING'}")
print(f"ELEVEN_LABS_API_KEY: {'OK' if os.environ.get('ELEVEN_LABS_API_KEY') else 'MISSING'}")
print(f"DID_SOURCE_URL: {os.environ.get('DID_SOURCE_URL', 'MISSING')}")
print("----------------------------------")

from rag.query.query_bo3_medical import get_engine, VoiceAssistant, generate_results_pdf, generate_prescription_pdf

app = FastAPI(title="AVATAR Medical API", version="1.0.0")

# Setup CORS to allow the React frontend to communicate with this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize singletons
try:
    engine = get_engine()
    ava = VoiceAssistant()
    print("[INIT] Engine and Voice Assistant initialized successfully.")
except Exception as e:
    print(f"[INIT ERROR] Failed to initialize engine or ava: {e}")

@app.get("/api/daily-reco")
def get_daily_reco(lang: str = "fr"):
    reco_path = os.path.join(os.path.dirname(__file__), "daily_reco.json")
    if os.path.exists(reco_path):
        try:
            with open(reco_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Localize if not French
            if lang.lower() in ["ar", "en"]:
                # Use a simplified localization payload
                payload = [{
                    "id": 0,
                    "name": data.get("product_name", ""),
                    "explanation": data.get("explanation", ""),
                    "city": data.get("city", "Tunis")
                }]
                translated = engine._smart_batch_localize(payload, lang.lower())
                if translated and len(translated) > 0:
                    data["product_name"] = translated[0].get("name", data["product_name"])
                    data["explanation"] = translated[0].get("explanation", data["explanation"])
                    data["city"] = translated[0].get("city", data["city"])
            
            return data
        except Exception as e:
            print(f"[RECO ERROR] {e}")
            raise HTTPException(status_code=500, detail=f"Error reading reco: {e}")
    return {"message": "No daily recommendation available yet.", "status": "pending"}

# Pydantic models for request validation
class SearchRequest(BaseModel):
    query: str
    role: str = "Pharmacist"
    budget: float = 500.0
    form: str = "All"
    target: str = "All"
    rating: str = "All"
    mode: str = "normal"
    language: str = "en"

class TextProcessRequest(BaseModel):
    query: str
    mode: str = "normal"
    role: str = "pharmacist"
    history: List[Dict[str, Any]] = []
    filters: Dict[str, Any] = {}
    current_results: List[Dict[str, Any]] = []

class FeedbackRequest(BaseModel):
    product_name: str
    is_helpful: bool

class TranslateRequest(BaseModel):
    text: str
    target_lang: str

@app.post("/api/translate")
def translate_text(request: TranslateRequest):
    try:
        translated = ava.translate(request.text, request.target_lang)
        return {"translated_text": translated}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
def health_check():
    return {"status": "AVATAR API is running"}

@app.get("/api/voice/greet")
def get_greeting(lang: str = "en"):
    greetings = {
        "en": "Hello, I am AVA, your clinical assistant. How can I help you today?",
        "fr": "Bonjour, je suis AVA, votre assistante clinique. Comment puis-je vous aider aujourd'hui ?",
        "ar": "مرحباً، أنا AVA، مساعدتك السريرية. كيف يمكنني مساعدتك اليوم؟"
    }
    msg = greetings.get(lang, greetings["en"])
    tts_audio = ava.text_to_speech(msg, lang)
    import base64
    audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None
    return {"text": msg, "audio_base64": audio_b64}

@app.get("/api/stats")
def get_stats():
    try:
        return engine.get_stats()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/search")
def search_products(request: SearchRequest):
    try:
        target_lang = str(request.language).lower()
        results = engine.recommend(
            query=request.query,
            role=request.role.lower(),
            filters={
                "budget_max": request.budget,
                "form": request.form,
                "population": request.target,
                "min_rating": request.rating
            },
            lang=target_lang
        )
        # Apply clinical mode limits (Normal: 5, Urgent: 2, Flash: 1)
        results = ava.limit_by_mode(results, request.mode)
            
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/text/process")
def process_text(request: TextProcessRequest):
    """Mirror process_voice but for direct text input."""
    try:
        transcribed_text = request.query
        mode = request.mode
        role = request.role
        conversation_history = request.history
        ui_filters = request.filters
        prev_results = request.current_results
        
        detected_lang = ava.detect_language(transcribed_text)
        transcribed_lower = transcribed_text.lower()
        detected_role = ava.detect_role_from_input(transcribed_text) or role
        
        # Re-using the same logic blocks as process_voice
        clinical_concepts = engine.detector.detect_medical_concepts(transcribed_text, detected_lang)
        extracted_params = {
            'budget': clinical_concepts.get('budget'),
            'form': clinical_concepts.get('form_preference'),
            'population': clinical_concepts.get('population'),
            'mode': clinical_concepts.get('mode'),
            'role': clinical_concepts.get('role')
        }
        clinical_error = clinical_concepts.get('clinical_error')
        
        current_mode = extracted_params.get('mode') or mode or "normal"
        if "flash" in transcribed_lower: current_mode = "flash"
        elif "urgent" in transcribed_lower or "urgency" in transcribed_lower: current_mode = "urgent"

        search_keywords = {
            "en": ["find", "product", "recommend", "need", "pain", "symptom", "problem", "medicine", "pregnant", "tired", "cream", "gel", "looking", "show", "what", "any", "children", "fatigue", "concentration", "focus", "memory", "stress", "sleep", "heavy", "legs", "pregnancy", "woman", "period", "cough", "fever", "cold", "flu", "sore", "throat"],
            "fr": ["cherche", "produit", "recommande", "besoin", "douleur", "symptôme", "problème", "médicament", "enceinte", "fatigue", "crème", "gel", "chercher", "trouvez", "avoir", "quoi", "enfants", "surmenage", "concentration", "examen", "mémoire", "stress", "sommeil", "jambes", "grossesse", "femme", "adulte", "règles", "toux", "fièvre", "rhume", "grippe", "gorge"],
            "ar": ["أبحث", "منتج", "أحتاج", "ألم", "عرض", "مرض", "دواء", "حامل", "تعب", "كريم", "جل", "أريد", "اطلب", "ماذا", "للأطفال", "للحامل", "تركيز", "ارهاق", "نوم", "ضغط", "ثقل", "أرجل", "حمل", "امرأة", "عادة", "دورة", "شهرية", "وجع", "مغص", "رأس", "ظهر", "مفاصل", "عضلات", "سعال", "حمى", "كريب"]
        }
        followup_keywords = {
            "en": ["effect", "side", "dose", "how", "price", "cost", "more", "another", "details", "explain", "tell", "about", "dosage", "interaction", "under", "over", "cheaper", "expensive", "best", "recommend", "suitable", "safe", "dinars", "tnd", "counter-indications", "contraindications", "composition", "ingredients", "indications"],
            "fr": ["effet", "côté", "dose", "comment", "prix", "coût", "plus", "autre", "détails", "explique", "raconte", "sur", "posologie", "interaction", "sous", "moins", "cher", "meilleur", "recommande", "adapté", "sûr", "dinars", "tnd", "contre-indications", "composition", "ingrédients", "indications"],
            "ar": ["تأثير", "جانب", "جرعة", "كيف", "السعر", "التكلفة", "المزيد", "آخر", "التفاصيل", "اشرح", "عن", "الجرعة", "التفاعل", "تحت", "أقل", "أرخص", "أفضل", "مناسب", "دينار", "موانع الاستعمال", "تركيبة", "مكونات", "دواعي", "استعمال", "استخدام", "نصيحة", "طريقة", "كيفية", "أعراض", "جانبية", "أضرار", "فوائد"]
        }
        
        kw_lang = detected_lang if detected_lang in search_keywords else "en"
        is_new_search = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in search_keywords[kw_lang])
        is_followup = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in followup_keywords.get(kw_lang, []))
        
        # Reuse strong search terms logic for consistency
        strong_search_terms = [
            "surmenage", "concentration", "examen", "fatigue", "stress", "mémoire", "fever", "grippe", "rhume", "douleur", "pain", "tired", "back", "headache", "period", "règle", "menstrual", "child", "enfant", "bébé", "baby", "nourrisson",
            "toux", "cough", "fièvre", "fever", "cold", "grippe", "flu", "sore throat", "mal de gorge",
            "peau", "skin", "sèche", "dry", "hydrat", "acné", "bouton", "acne", "visage", "face", "cheveux", "hair", "chute", "loss", "solaire", "sun", "brûlure", "burn", "cicatris", "scar", "eczéma", "eczema", "minceur", "weight", "slimming"
        ]
        if any(re.search(rf"\b{re.escape(term)}\b", transcribed_lower, re.I) for term in strong_search_terms):
            is_new_search = True
            is_followup = False

        target_ui_lang = detected_lang if detected_lang in ['ar', 'fr', 'en'] else ui_filters.get('language', 'en')

        print(f"[TEXT_PROCESS] is_new_search={is_new_search}, is_followup={is_followup}, lang={detected_lang}")

        # Execution Logic
        results = []
        if is_new_search:
            _noise = r'\b(patient|has|a|severe|flash|urgent|normal|mode|doctor|médecin|pharmacist|pharmacien|docteur|i\'m a|je suis|im a)\b'
            search_query = re.sub(_noise, '', transcribed_text, flags=re.I).strip()
            search_query = search_query or transcribed_text
            
            print(f"[TEXT_PROCESS] Cleaned search_query: '{search_query}'")

            voice_synced_filters = {
                'budget_max': extracted_params.get('budget'),
                'form': extracted_params.get('form'),
                'population': extracted_params.get('population'),
                'min_rating': None
            }

            results = engine.recommend(
                query=search_query,
                role=detected_role.lower(),
                filters=voice_synced_filters,
                urgent_mode=(current_mode == "urgent" or current_mode == "flash"),
                lang=target_ui_lang
            )
            print(f"[TEXT_PROCESS] Found {len(results)} products")
        else:
            print(f"[TEXT_PROCESS] Treating as follow-up. results={len(prev_results)}")
            results = prev_results

        results = ava.limit_by_mode(results, current_mode)
        
        if results and target_ui_lang != "fr":
            results = ava.translate_product_descriptions(results, target_ui_lang)

        ava_response, final_lang = ava.generate_llm_response(
            user_message=transcribed_text,
            conversation_history=conversation_history,
            results=results,
            mode=current_mode,
            force_lang=target_ui_lang,
            user_role=detected_role,
            clinical_error=clinical_error,
            is_new_search=is_new_search
        )

        tts_text = ava.clean_for_tts(ava_response)
        tts_audio = ava.text_to_speech(tts_text, final_lang)
        import base64
        audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None

        return {
            "user_text": transcribed_text,
            "ava_text": ava_response,
            "detected_lang": final_lang,
            "products": results,
            "audio_base64": audio_b64,
            "detected_params": {
                "mode": current_mode,
                "role": detected_role,
                "budget": extracted_params.get('budget')
            }
        }
    except Exception as e:
        print(f"[TEXT ERROR] {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/voice/process")
def process_voice(
    audio: UploadFile = File(...),
    mode: str = Form("normal"),
    role: str = Form("pharmacist"),
    history: str = Form("[]"),
    filters: str = Form("{}"),
    current_results: str = Form("[]")
):
    try:
        conversation_history = json.loads(history)
        ui_filters = json.loads(filters)
        prev_results = json.loads(current_results)
    except:
        conversation_history = []
        ui_filters = {}
        prev_results = []

    audio_bytes = audio.file.read()
    transcribed_text, detected_lang = ava.speech_to_text(audio_bytes)
    
    if not transcribed_text:
        fallback_msg = "Je n'ai pas pu vous entendre. Pourriez-vous répéter ?" if detected_lang == 'fr' else "I couldn't hear you. Could you repeat?"
        tts_audio = ava.text_to_speech(fallback_msg, detected_lang)
        import base64
        audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None
        return {
            "user_text": "",
            "ava_text": fallback_msg,
            "detected_lang": detected_lang,
            "products": [],
            "audio_base64": audio_b64,
            "detected_params": {}
        }

    transcribed_lower = transcribed_text.lower()
    detected_role = ava.detect_role_from_input(transcribed_text) or role
    
    # ONE-SHOT DETECTION: Merged Clinical + Parameter Extraction
    clinical_concepts = engine.detector.detect_medical_concepts(transcribed_text, detected_lang)
    extracted_params = {
        'budget': clinical_concepts.get('budget'),
        'form': clinical_concepts.get('form_preference'),
        'population': clinical_concepts.get('population'),
        'mode': clinical_concepts.get('mode'),
        'role': clinical_concepts.get('role')
    }
    clinical_error = clinical_concepts.get('clinical_error')
    
    # 2. STRICT MODE DETECTION (Highest Priority)
    current_mode = extracted_params.get('mode') or mode or "normal"
    if "flash" in transcribed_lower: current_mode = "flash"
    elif "urgent" in transcribed_lower or "urgency" in transcribed_lower: current_mode = "urgent"

    # 3. INTENT DETECTION
    search_keywords = {
        "en": ["find", "product", "recommend", "need", "pain", "symptom", "problem", "medicine", "pregnant", "tired", "cream", "gel", "looking", "show", "what", "any", "children", "fatigue", "concentration", "focus", "memory", "stress", "sleep", "heavy", "legs", "pregnancy", "woman", "period"],
        "fr": ["cherche", "produit", "recommande", "besoin", "douleur", "symptôme", "problème", "médicament", "enceinte", "fatigue", "crème", "gel", "chercher", "trouvez", "avoir", "quoi", "enfants", "surmenage", "concentration", "examen", "mémoire", "stress", "sommeil", "jambes", "grossesse", "femme", "adulte", "règles"],
        "ar": ["أبحث", "منتج", "أحتاج", "ألم", "عرض", "مرض", "دواء", "حامل", "تعب", "كريم", "جل", "أريد", "اطلب", "ماذا", "للأطفال", "للحامل", "تركيز", "ارهاق", "نوم", "ضغط", "ثقل", "أرجل", "حمل", "امرأة", "عادة", "دورة", "شهرية", "وجع", "مغص", "رأس", "ظهر", "مفاصل", "عضلات"]
    }
    followup_keywords = {
        "en": ["effect", "side", "dose", "how", "price", "cost", "more", "another", "details", "explain", "tell", "about", "dosage", "interaction", "under", "over", "cheaper", "expensive", "best", "recommend", "suitable", "safe", "dinars", "tnd", "counter-indications", "contraindications", "composition", "ingredients", "indications"],
        "fr": ["effet", "côté", "dose", "comment", "prix", "coût", "plus", "autre", "détails", "explique", "raconte", "sur", "posologie", "interaction", "sous", "moins", "cher", "meilleur", "recommande", "adapté", "sûr", "dinars", "tnd", "contre-indications", "composition", "ingrédients", "indications"],
        "ar": ["تأثير", "جانب", "جرعة", "كيف", "السعر", "التكلفة", "المزيد", "آخر", "التفاصيل", "اشرح", "عن", "الجرعة", "التفاعل", "تحت", "أقل", "أرخص", "أفضل", "مناسب", "دينار", "موانع الاستعمال", "تركيبة", "مكونات", "دواعي", "استعمال", "استخدام", "نصيحة", "طريقة", "كيفية", "أعراض", "جانبية", "أضرار", "فوائد"]
    }
    
    # Initialize with base detection
    kw_lang = detected_lang if detected_lang in search_keywords else "en"
    is_new_search = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in search_keywords[kw_lang])
    is_followup = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in followup_keywords.get(kw_lang, []))
    
    # Override with Strong Follow-up Patterns (Contextual intelligence)
    followup_patterns = {
        "en": [r"can i use", r"for children", r"for kids", r"suitable for", r"dosage", r"side effect", r"is it safe", r"pregnant women"],
        "fr": [r"puis-je", r"pour enfant", r"pour les petits", r"est-ce adapté", r"posologie", r"effet secondaire", r"est-ce sûr"],
        "ar": [r"هل يمكن", r"للأطفال", r"مناسب ل", r"الجرعة", r"آثار جانبية", r"هل هو آمن", r"للحامل", r"للرضع", r"كيف أستعمل", r"ما هي فوائد"]
    }
    
    fp_lang = detected_lang if detected_lang in followup_patterns else "en"
    if any(re.search(pattern, transcribed_lower, re.I) for pattern in followup_patterns[fp_lang]):
        is_followup = True
        # If it's a "can I use this" question, it's a followup, not a new search
        if not any(kw in transcribed_lower for kw in ["search", "recherche", "find", "trouve"]):
            is_new_search = False

    # Strong Search Indicators (Force new search regardless of follow-up patterns)
    search_indicators = {
        "en": [r"i want (?:a |some )?products? for", r"search for", r"give me (?:a |some )?products? for", r"find", r"looking for", r"show me (?:a |some )?products? for"],
        "fr": [r"je veux (?:des |un )?produits? pour", r"cherche (?:des |un )?produits? pour", r"donne-moi (?:des |un )?produits? pour", r"montre-moi", r"trouve", r"besoin de"],
        "ar": [r"أريد منتجات لـ", r"ابحث عن", r"أعطني", r"محتاج", r"وريني", r"فتش على", r"لوج على", r"حاجتي بـ"]
    }
    
    si_lang = detected_lang if detected_lang in search_indicators else "en"
    if any(re.search(pattern, transcribed_lower, re.I) for pattern in search_indicators[si_lang]):
        is_new_search = True
        is_followup = False

    # Phonetic Synonyms for common transcription errors
    if "dinner" in transcribed_lower or "dennar" in transcribed_lower:
        transcribed_lower = transcribed_lower.replace("dinner", "dinar").replace("dennar", "dinar")
        is_followup = True
        is_new_search = False

    # Strong Search Terms (Symptoms) - Force new search if these are present
    strong_search_terms = [
        "surmenage", "concentration", "examen", "fatigue", "stress", "mémoire", "fever", "grippe", "rhume", "douleur", "pain", "tired", "back", "headache", "period", "règle", "menstrual", "child", "enfant", "bébé", "baby", "nourrisson",
        "peau", "skin", "sèche", "dry", "hydrat", "acné", "bouton", "acne", "visage", "face", "cheveux", "hair", "chute", "loss", "solaire", "sun", "brûlure", "burn", "cicatris", "scar", "eczéma", "eczema", "minceur", "weight", "slimming"
    ]
    if any(re.search(rf"\b{re.escape(term)}\b", transcribed_lower, re.I) for term in strong_search_terms):
        # But if it's "for children?" (question about current product), it's still a followup
        # Check if price filtering was intended, which implies context preservation
        price_keywords = ["under", "over", "moins", "plus", "تحت", "أقل", "price", "prix", "سعر", "dinars", "dinar", "tnd", "dinners", "dinner"]
        is_price_query = any(k in transcribed_lower for k in price_keywords) and re.search(r'\d+', transcribed_lower)
        
        if not re.search(r"\?", transcribed_lower) and not is_price_query:
            is_new_search = True
            is_followup = False

    # 3.5 CONTEXT-AWARE FOLLOWUP (Improved Fuzzy Matching)
    mentioning_prev_product = False
    context_words = ["this product", "that product", "it", "ce produit", "celui-ci", "celui ci", "le produit", "each", "all", "them", "every", "both", "these", "those", "tous", "chaque", "chacun", "هذا المنتج", "ذلك المنتج", "هو", "هي", "إياه", "كلهم", "جميعهم", "هذين", "هذان"]
    
    def clean_text(text):
        # Basic accent removal and punctuation cleanup
        import unicodedata
        text = "".join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn')
        # SUPPORT ARABIC: Preserve Arabic Unicode block (0600-06FF)
        return re.sub(r'[^a-z0-9\u0600-\u06FF ]', ' ', text.lower())

    clean_query = clean_text(transcribed_text)
    
    if prev_results:
        # 1. Check for explicit or partial name mentions (Accent insensitive)
        for p in prev_results:
            p_name_clean = clean_text(p.get('name', ''))
            p_parts = [part.strip() for part in p_name_clean.split() if len(part.strip()) > 3]
            # Use word-boundary match to avoid 'diab' matching 'diabetes' etc.
            if p_name_clean in clean_query or any(
                re.search(rf'\b{re.escape(part)}\b', clean_query) for part in p_parts
            ):
                mentioning_prev_product = True
                print(f"[CONTEXT] Matched product: {p.get('name')}")
                break
        
        # 2. Check for generic context references
        if not mentioning_prev_product:
            if any(re.search(rf"\b{re.escape(cw)}\b", transcribed_lower, re.I) for cw in context_words):
                mentioning_prev_product = True
                print(f"[CONTEXT] Matched context word")

        # 3. Check for "Data Questions" (Composition, Price, etc.) - If results exist, these are usually follow-ups
        data_keywords = ["composition", "ingredient", "indication", "contre", "side effect", "effet", "prix", "price", "cost", "dose", "posologie", "how to", "advice", "conseil", "prescription", "ordonnance", "مكونات", "تركيبة", "عناصر", "دواعي", "استعمال", "موانع", "أعراض", "جانبية", "سعر", "ثمن", "تكلفة", "جرعة", "كيفية", "نصيحة", "وصفة"]
        if any(kw in transcribed_lower for kw in data_keywords):
            # If we have results and ask a data question, it's a follow-up UNLESS a new search indicator is strong
            is_followup = True
    
    if mentioning_prev_product:
        is_followup = True
        is_new_search = False
        print(f"[INTENT] Forced Follow-up (Context/Name Detected)")

    # Mode change logic: Refinement vs Expansion
    if extracted_params.get('mode') and any(kw in transcribed_lower for kw in ['normal', 'flash', 'urgent']):
        new_mode = extracted_params.get('mode')
        prev_mode = ui_filters.get('mode', 'normal')
        
        # Rank: flash(1) < urgent(2) < normal(5)
        mode_ranks = {'flash': 1, 'urgent': 2, 'normal': 5}
        new_rank = mode_ranks.get(new_mode, 5)
        prev_rank = mode_ranks.get(prev_mode, 5)

        if not prev_results or new_rank > prev_rank:
            # Expansion: Trigger a fresh search to get more products
            is_new_search = True
            is_followup = False
            mentioning_prev_product = False
            print(f"[INTENT] Mode expansion detected ({prev_mode} -> {new_mode}) → forced new search")
        else:
            # Refinement: Just filter the existing results
            is_new_search = False
            is_followup = True
            print(f"[INTENT] Mode refinement detected ({prev_mode} -> {new_mode}) → refining current view")

    # Disambiguate: Search vs Followup
    if is_new_search and is_followup:
        strong_followup_terms = [
            "which", "lequel", "أيها",
            "price", "cost", "prix", "coût",
            "détails", "details",
            "dose", "posologie",
            "comment", "how",
            "side", "effet",
            "interaction",
            "advice", "conseil",
            "this product", "ce produit", "it",
            # Data-query keywords - asking about a known product's clinical info
            "counter", "contra", "contre", "contraindication", "counter-indication",
            "indication", "composition", "ingredient", "ingredients",
            "component", "composant",
            # Ordinal references - "the first product", "the second one"
            "the first", "the second", "the third", "first product", "second product",
            "le premier", "la première", "le second", "le deuxième",
            # Follow-up question starters
            "what are", "what is", "tell me", "give me", "show me",
            "for this", "about this", "for that", "about that",
            # CLINICAL POPULATION SAFETY QUESTIONS — "Can I use this for children?" is ALWAYS a follow-up
            "can i use", "puis-je utiliser", "هل يمكن استخدام",
            "is it safe for", "est-ce sûr pour", "هل هو آمن",
            "suitable for children", "for kids", "for a child",
            "is it for children", "is this for children", "for babies",
            "convient aux enfants", "pour les enfants", "pour bébé",
            "للأطفال", "للرضع", "هل مناسب للأطفال",
            "is it for pregnant", "for pregnant women", "for pregnancy",
            "est-ce pour", "convient aux", "adapté pour", "destiné à",
            # Arabic strong followup terms
            "أي واحد", "أيهما", "الأول", "الثاني", "الثالث", "المكونات", "السعر", "الثمن", "الجرعة", "الفوائد", "الأعراض", "كيف", "هذا", "ذلك"
        ]
        if any(re.search(rf"\b{re.escape(term)}\b", transcribed_lower, re.I) for term in strong_followup_terms):
            is_new_search = False
            is_followup = True
        else:
            # If no strong followup terms, but search terms are present, prioritize Search
            is_followup = False

    # 4. Execute Path
    results = []
    clinical_error = None
    
    # Initialize filters with a safe default to avoid UnboundLocalError
    voice_synced_filters = {
        'budget_max': None,
        'form': None,
        'population': None,
        'min_rating': None
    }

    # PRE-EXECUTION CLINICAL CHECK: Reuse already-computed clinical_concepts (no extra LLM call)
    if clinical_concepts.get('clinical_error'):
        clinical_error = clinical_concepts.get('clinical_error')
        print(f"[CLINICAL] Hard blocking request: {clinical_error}")
        results = []
    elif is_new_search and not is_followup:
        budget_match = re.search(r'(?:under|below|less than|sous|moins de|inf[eé]rieur[s]?(?: à|à)?)\s*(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s*(?:dinar|tnd|dt|dinner)\b', transcribed_lower, re.I)
        if budget_match:
            try: extracted_params['budget'] = float((budget_match.group(1) or budget_match.group(2)).replace(',', '.'))
            except: pass
            
        budget_in_query = extracted_params.get('budget')
        
        # Detect population from voice (e.g. 'child', 'pregnant', 'senior')
        detected_population = extracted_params.get('population') or clinical_concepts.get('population')
        if detected_population in ('general', 'unknown', None, 'All'): detected_population = None
        
        voice_synced_filters = {
            'budget_max': float(budget_in_query) if budget_in_query and float(budget_in_query) > 0 else None,
            'form': extracted_params.get('form') if extracted_params.get('form') not in ('none', None) else None,
            'population': detected_population,
            'min_rating': None
        }
        
    # 4.7 UI-LANGUAGE SYNCHRONIZATION
    # We prioritize the language detected from speech for product metadata translation
    # to ensure consistency between the voice response and the results panel.
    target_ui_lang = detected_lang if detected_lang in ['ar', 'fr', 'en'] else ui_filters.get('language', 'en')

    # 4. Execute Path
    if is_new_search:
        # Strip mode/role/param words so they don't pollute the clinical search
        _noise = r'\b(flash|urgent|normal|mode|doctor|médecin|pharmacist|pharmacien|docteur|i\'m a|je suis|im a)\b'
        search_query = re.sub(_noise, '', transcribed_text, flags=re.I).strip()
        search_query = search_query or transcribed_text  # fallback to original if stripped empty

        results = engine.recommend(
            query=search_query,
            role=detected_role.lower(),
            filters=voice_synced_filters,
            urgent_mode=(current_mode == "urgent" or current_mode == "flash"),
            lang=target_ui_lang
        )
    else:
        results = prev_results
        budget_match = re.search(r'(?:under|below|less than|sous|moins de|inf[eé]rieur[s]?(?: à|à)?)\s*(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s*(?:dinar|tnd|dt)\b', transcribed_lower, re.I)
        if budget_match:
            try:
                new_budget = float((budget_match.group(1) or budget_match.group(2)).replace(',', '.'))
                extracted_params['budget'] = new_budget
                results = [p for p in results if engine._extract_price_float(p.get('prix_original', p.get('price', '999'))) <= new_budget]
            except: pass

    # 4.5 PRODUCT FOCUSING (Refine results for followup)
    # Skip narrowing for prescription queries — keep all results in the drawer
    is_prescription_query = any(kw in transcribed_lower for kw in ["prescription", "ordonnance", "download", "télécharger"])
    if is_followup and not is_new_search and prev_results and not is_prescription_query:
        targeted_results = []
        for p in prev_results:
            p_name_clean = clean_text(p.get('name', ''))
            p_parts = [part.strip() for part in p_name_clean.split() if len(part.strip()) > 3]
            if p_name_clean in clean_query or any(part in clean_query for part in p_parts):
                targeted_results.append(p)
        if targeted_results:
            results = targeted_results
            print(f"[FOCUS] Targeted {len(results)} specific products for follow-up")
        elif any(cw in transcribed_lower for cw in ["each", "all", "them", "every", "both", "tous", "chaque"]):
            results = prev_results
            print(f"[FOCUS] Keeping all {len(results)} products for group comparison")
    elif is_prescription_query and prev_results:
        results = prev_results  # keep full result set for prescription queries
        print(f"[FOCUS] Prescription query — keeping all {len(results)} products in drawer")

    # PHYSICAL LIMITING
    results = ava.limit_by_mode(results, current_mode)
    
    # SINGLE TRANSLATION POINT: Translate once here, before LLM response generation.
    # Products are passed pre-translated to generate_llm_response — no translation happens there.
    if results and target_ui_lang != "fr":
        print(f"[TRANSLATE] Translating {len(results)} products to {target_ui_lang}")
        results = ava.translate_product_descriptions(results, target_ui_lang)


    # 5. Generate Response
    # Pass target_ui_lang to ensure internal consistency
    ava_response, final_lang = ava.generate_llm_response(
        user_message=transcribed_text,
        conversation_history=conversation_history,
        results=results,
        mode=current_mode,
        force_lang=target_ui_lang,
        user_role=detected_role,
        clinical_error=clinical_error,
        is_new_search=is_new_search
    )

    # 6. Text to Speech - clean text for TTS (strip [brackets] and TND → dinars)
    tts_text = ava.clean_for_tts(ava_response)
    tts_audio = ava.text_to_speech(tts_text, final_lang)
    import base64
    audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None

    return {
        "user_text": transcribed_text,
        "ava_text": ava_response,
        "detected_lang": final_lang,
        "products": results,
        "audio_base64": audio_b64,
        "detected_params": {
            "mode": current_mode,
            "role": detected_role,
            "budget": extracted_params.get('budget')
        }
    }

@app.post("/api/feedback")
def submit_feedback(request: FeedbackRequest):
    try:
        engine.add_feedback(request.product_name, request.is_helpful)
        return {"status": "Feedback received"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/export/csv")
def export_csv(request: Dict[str, Any]):
    results = request.get("results", [])
    if not results: raise HTTPException(status_code=400, detail="No results provided")
    try:
        import io
        import csv
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=["name", "score", "brand", "form", "price", "indications"])
        writer.writeheader()
        for r in results:
            writer.writerow({
                "name": r.get("name", "N/A"),
                "score": f"{r.get('score', 0)}%",
                "brand": r.get("brand", "N/A"),
                "form": r.get("form", "N/A"),
                "price": r.get("price", "N/A"),
                "indications": ", ".join(r.get("indications", [])) if isinstance(r.get("indications"), list) else r.get("indications", "N/A")
            })
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=avatar_results.csv"}
        )
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/export/json")
def export_json(request: Dict[str, Any]):
    results = request.get("results", [])
    if not results: raise HTTPException(status_code=400, detail="No results provided")
    try:
        json_data = json.dumps(results, ensure_ascii=False, indent=2)
        return Response(
            content=json_data,
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=avatar_results.json"}
        )
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/export/pdf")
def export_pdf(request: Dict[str, Any]):
    results = request.get("results", [])
    lang = request.get("lang", "fr")
    if not results: raise HTTPException(status_code=400, detail="No results provided")
    try:
        pdf_buffer = generate_results_pdf(results, lang=lang)
        return Response(
            content=pdf_buffer.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=avatar_results_{lang}.pdf"}
        )

    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/export-prescription")
def export_prescription(request: Dict):
    try:
        product = request.get('product')
        lang = request.get('lang', 'fr')
        if not product:
            raise HTTPException(status_code=400, detail="Product data missing")
            
        pdf_buffer = generate_prescription_pdf(product, lang=lang)
        from fastapi.responses import StreamingResponse
        return StreamingResponse(
            pdf_buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=ordonnance_{lang}.pdf"}
        )

    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tts")
def tts_endpoint(request: Dict[str, Any]):
    """Text-to-Speech endpoint — used by frontend hover reader for Arabic (Edge TTS)."""
    text = request.get("text", "")
    lang = request.get("lang", "fr")
    if not text:
        raise HTTPException(status_code=400, detail="No text provided")
    try:
        audio_bytes = ava.text_to_speech(text, lang)
        if not audio_bytes:
            raise HTTPException(status_code=500, detail="TTS generation failed")
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-cache"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/did/talk")
async def did_talk(request: Dict[str, Any]):
    """
    Calls D-ID API to generate a talking avatar video using ElevenLabs voices (primary)
    or Microsoft Neural voices (fallback). Returns the result_url once processing is done.
    """
    import httpx, asyncio

    text = request.get("text", "")
    lang = request.get("lang", "fr")
    if not text:
        raise HTTPException(status_code=400, detail="No text provided")

    did_api_key = os.environ.get("DID_API_KEY", "")
    did_source_url = os.environ.get("DID_SOURCE_URL", "")
    eleven_key = os.environ.get("ELEVEN_LABS_API_KEY", "")

    if not did_api_key or not did_source_url:
        raise HTTPException(status_code=500, detail="D-ID credentials not configured")

    # Build Authorization header — D-ID expects Base64(email:key) as Basic auth
    import base64
    if ":" in did_api_key:
        auth_value = base64.b64encode(did_api_key.encode()).decode()
    else:
        auth_value = did_api_key

    headers = {
        "Authorization": f"Basic {auth_value}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    # Premade ElevenLabs voices (work on free/starter plan, multilingual v2)
    MATILDA = "XrExE9yKIg1WjnnlVkGX"  # Professional female - EN/FR
    ALICE   = "Xb7hH8MSUJpSbSDYk0k2"  # Clear educator - great for Arabic
    JESSICA = "cgSgspJ2msm6clMCkdW9"  # Warm female - EN
    library_voice_ids = {"21m00Tcm4TlvDq8ikWAM", "aF9wTE4apSrh9D2pdwwI", "G1HOkzin3NMwRHSq60UI"}

    eleven_voices_raw = {
        "en": os.environ.get("ELEVEN_LABS_VOICE_EN", JESSICA),
        "fr": os.environ.get("ELEVEN_LABS_VOICE_FR", MATILDA),
        "ar": os.environ.get("ELEVEN_LABS_VOICE_AR", ALICE),
    }
    # Auto-correct old library voice IDs to working premade ones
    eleven_voices = {}
    for k, v in eleven_voices_raw.items():
        eleven_voices[k] = v if v not in library_voice_ids else {"en": JESSICA, "fr": MATILDA, "ar": ALICE}[k]

    # Microsoft fallback voice map
    ms_voices = {
        "ar": "ar-SA-ZariyahNeural",
        "fr": "fr-FR-DeniseNeural",
        "en": "en-US-JennyNeural",
    }

    async def _attempt(provider_obj):
        """POST to D-ID and poll for result_url. Returns None on any failure or no credits."""
        payload = {
            "source_url": did_source_url,
            "script": {
                "type": "text",
                "input": text[:400],
                "provider": provider_obj
            },
            "config": {"stitch": True, "fluent": True}
        }
        async with httpx.AsyncClient(timeout=30) as client:
            create_res = await client.post("https://api.d-id.com/talks", headers=headers, json=payload)
            print(f"[D-ID] Create ({create_res.status_code}): {create_res.text[:300]}")

            # 402 = no credits — fast fail, no point retrying
            if create_res.status_code == 402:
                raise HTTPException(status_code=402, detail="D-ID insufficient credits")

            if create_res.status_code not in (200, 201):
                return None
            talk_id = create_res.json().get("id")
            if not talk_id:
                return None

            # Poll up to 45 s
            for _ in range(22):
                await asyncio.sleep(2)
                status_res = await client.get(f"https://api.d-id.com/talks/{talk_id}", headers=headers)
                data = status_res.json()
                status = str(data.get("status", "")).lower()
                print(f"[D-ID] Poll: {status}")
                if status == "done":
                    return data.get("result_url")
                if status in ("error", "failed", "canceled"):
                    print(f"[D-ID] Failed: {data}")
                    return None
            return None

    try:
        video_url = None

        # Level 1: ElevenLabs premade voice provider
        if eleven_key and eleven_voices.get(lang):
            print(f"[D-ID] Level 1: ElevenLabs premade voice ({lang}, voice={eleven_voices[lang][:8]}...)")
            video_url = await _attempt({
                "type": "elevenlabs",
                "voice_id": eleven_voices[lang],
                "model_id": "eleven_multilingual_v2",
                "api_key": eleven_key
            })
            if video_url:
                print(f"[D-ID] ✅ ElevenLabs video ready: {video_url}")
                return {"video_url": video_url}
            print("[D-ID] Level 1 failed, trying Microsoft fallback")

        # Level 2: Microsoft Neural (fallback)
        print(f"[D-ID] Level 2: Microsoft provider ({lang})")
        video_url = await _attempt({
            "type": "microsoft",
            "voice_id": ms_voices.get(lang, "en-US-JennyNeural"),
            "language": {"ar": "ar-SA", "fr": "fr-FR", "en": "en-US"}.get(lang, "en-US")
        })
        if video_url:
            print(f"[D-ID] ✅ Microsoft video ready: {video_url}")
            return {"video_url": video_url}

        raise HTTPException(status_code=502, detail="D-ID video generation failed on all providers")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"D-ID network error: {e}")


@app.get("/api/did/video-proxy")
async def did_video_proxy(url: str):
    """CORS proxy for D-ID video URLs so the browser can play them directly."""
    import httpx
    if not url:
        raise HTTPException(status_code=400, detail="Missing url parameter")
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            upstream = await client.get(url)
            if not upstream.is_success:
                raise HTTPException(status_code=upstream.status_code, detail="Upstream fetch failed")
            return Response(
                content=upstream.content,
                media_type=upstream.headers.get("content-type", "video/mp4"),
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "Cache-Control": "public, max-age=86400"
                }
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Video proxy error: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
