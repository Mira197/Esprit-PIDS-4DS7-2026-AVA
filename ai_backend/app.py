from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import tempfile
import os
import json
import re
from fastapi.responses import Response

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
def get_daily_reco():
    reco_path = os.path.join(os.path.dirname(__file__), "daily_reco.json")
    if os.path.exists(reco_path):
        try:
            with open(reco_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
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

class FeedbackRequest(BaseModel):
    product_name: str
    is_helpful: bool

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
        results = engine.recommend(
            query=request.query,
            role=request.role,
            filters={
                "budget_max": request.budget,
                "form": request.form,
                "population": request.target,
                "min_rating": request.rating
            }
        )
        # Apply clinical mode limits (Normal: 5, Urgent: 2, Flash: 1)
        results = ava.limit_by_mode(results, request.mode)
        
        # Translate products if language is not French
        if results and request.language != "fr":
            print(f"[SEARCH] Translating {len(results)} products to {request.language}")
            results = ava.translate_product_descriptions(results, request.language)
            
        return {"results": results}
    except Exception as e:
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
    
    # 1. Parameter Extraction
    extracted_params = ava.extract_parameters_from_speech(transcribed_text, detected_lang)
    
    # 2. STRICT MODE DETECTION (Highest Priority)
    current_mode = "normal" 
    if "flash" in transcribed_lower: current_mode = "flash"
    elif "urgent" in transcribed_lower or "urgency" in transcribed_lower or "ru" in transcribed_lower: current_mode = "urgent"
    elif "normal" in transcribed_lower: current_mode = "normal"
    else: current_mode = extracted_params.get('mode') or mode or "normal"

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

    # Mode change always wins — switching modes resets to a fresh search
    if extracted_params.get('mode') and any(
        kw in transcribed_lower for kw in ['normal', 'flash', 'urgent']
    ):
        is_new_search = True
        is_followup = False
        mentioning_prev_product = False
        print(f"[INTENT] Mode change detected → forced new search")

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
    
    # PRE-EXECUTION CLINICAL CHECK
    detection = engine.detector.detect_medical_concepts(transcribed_text)
    if detection.get('clinical_error'):
        clinical_error = detection['clinical_error']
        print(f"[CLINICAL] Hard blocking request: {clinical_error}")
        results = []
    elif is_new_search and not is_followup:
        budget_match = re.search(r'(?:under|below|less than|sous|moins de|inf[eé]rieur[s]?(?: à|à)?)\s*(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s*(?:dinar|tnd|dt)\b', transcribed_lower, re.I)
        if budget_match:
            try: extracted_params['budget'] = float((budget_match.group(1) or budget_match.group(2)).replace(',', '.'))
            except: pass
            
        # RESET LOGIC: For a brand new search, we ignore previous budget filters 
        # unless a new budget is explicitly mentioned in this specific query.
        budget_in_query = extracted_params.get('budget')
        voice_synced_filters = {
            'budget_max': float(budget_in_query) if budget_in_query and float(budget_in_query) > 0 else None,
            'form': None,
            'population': None,
            'min_rating': None
        }
        
        # Strip mode/role/param words so they don't pollute the clinical search
        _noise = r'\b(flash|urgent|normal|mode|doctor|médecin|pharmacist|pharmacien|docteur|i\'m a|je suis|im a)\b'
        search_query = re.sub(_noise, '', transcribed_text, flags=re.I).strip()
        search_query = search_query or transcribed_text  # fallback to original if stripped empty

        results = engine.recommend(
            query=search_query,
            role=detected_role.lower(),
            filters=voice_synced_filters,
            urgent_mode=(current_mode == "urgent" or current_mode == "flash")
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

    # 4.7 UI-LANGUAGE TRANSLATION: Translate products to the selected UI language
    ui_lang = ui_filters.get('language', 'en')
    if results and ui_lang != "fr":
        print(f"[VOICE] Translating {len(results)} products to UI language: {ui_lang}")
        results = ava.translate_product_descriptions(results, ui_lang)

    # 5. Generate Response
    ava_response, final_lang = ava.generate_llm_response(
        user_message=transcribed_text,
        conversation_history=conversation_history,
        results=results,
        mode=current_mode,
        force_lang=detected_lang,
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
