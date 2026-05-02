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

# Pydantic models for request validation
class SearchRequest(BaseModel):
    query: str
    role: str = "Pharmacist"
    specialty: str = "All"
    budget: float = 500.0
    form: str = "All"
    target: str = "All"
    rating: str = "All"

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
            specialty=request.specialty,
            filters={
                "budget_max": request.budget,
                "form": request.form,
                "population": request.target,
                "min_rating": request.rating
            }
        )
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
        "ar": ["أبحث", "منتج", "أحتاج", "ألم", "عرض", "مرض", "دواء", "حامل", "تعب", "كريم", "جل", "أريد", "اطلب", "ماذا", "للأطفال", "للحامل", "تركيز", "ارهاق", "نوم", "ضغط", "ثقل", "أرجل", "حمل", "امرأة", "عادة"]
    }
    followup_keywords = {
        "en": ["effect", "side", "dose", "how", "price", "cost", "more", "another", "details", "explain", "tell", "about", "dosage", "interaction", "under", "over", "cheaper", "expensive", "best", "recommend", "suitable", "safe", "dinars", "tnd"],
        "fr": ["effet", "côté", "dose", "comment", "prix", "coût", "plus", "autre", "détails", "explique", "raconte", "sur", "posologie", "interaction", "sous", "moins", "cher", "meilleur", "recommande", "adapté", "sûr", "dinars", "tnd"],
        "ar": ["تأثير", "جانب", "جرعة", "كيف", "السعر", "التكلفة", "المزيد", "آخر", "التفاصيل", "اشرح", "عن", "الجرعة", "التفاعل", "تحت", "أقل", "أرخص", "أفضل", "مناسب", "دينار"]
    }
    
    # Initialize with base detection
    kw_lang = detected_lang if detected_lang in search_keywords else "en"
    is_new_search = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in search_keywords[kw_lang])
    is_followup = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in followup_keywords.get(kw_lang, []))
    
    # Override with Strong Follow-up Patterns (Contextual intelligence)
    followup_patterns = {
        "en": [r"can i use", r"for children", r"for kids", r"suitable for", r"dosage", r"side effect", r"is it safe", r"pregnant women"],
        "fr": [r"puis-je", r"pour enfant", r"pour les petits", r"est-ce adapté", r"posologie", r"effet secondaire", r"est-ce sûr"],
        "ar": [r"هل يمكن", r"للأطفال", r"مناسب ل", r"الجرعة", r"آثار جانبية"]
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
        "ar": [r"أريد منتجات لـ", r"ابحث عن", r"أعطني", r"محتاج", r"وريني"]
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

    # Disambiguate: Search vs Followup
    if is_new_search and is_followup:
        strong_followup_terms = ["which", "lequel", "أيها", "price", "cost", "prix", "coût", "détails", "details", "dose", "posologie", "comment", "how", "side", "effet", "interaction"]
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
        
        results = engine.recommend(
            query=transcribed_text,
            role=detected_role.lower(),
            specialty=ui_filters.get('specialty') if ui_filters.get('specialty') != "All" else None,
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

    # PHYSICAL LIMITING
    results = ava.limit_by_mode(results, current_mode)

    # 5. Generate Response
    ava_response, final_lang = ava.generate_llm_response(
        user_message=transcribed_text,
        conversation_history=conversation_history,
        results=results,
        mode=current_mode,
        force_lang=detected_lang,
        user_role=detected_role,
        clinical_error=clinical_error
    )

    # 6. Text to Speech
    tts_audio = ava.text_to_speech(ava_response, final_lang)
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

@app.post("/api/export/pdf")
def export_pdf(request: Dict[str, Any]):
    results = request.get("results", [])
    if not results: raise HTTPException(status_code=400, detail="No results provided")
    try:
        pdf_buffer = generate_results_pdf(results)
        return Response(
            content=pdf_buffer.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=avatar_results.pdf"}
        )
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/export/prescription")
def export_prescription(request: Dict[str, Any]):
    product = request.get("product")
    if not product: raise HTTPException(status_code=400, detail="No product provided")
    try:
        pdf_buffer = generate_prescription_pdf(product)
        return Response(
            content=pdf_buffer.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=ordonnance_medicale.pdf"}
        )
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
