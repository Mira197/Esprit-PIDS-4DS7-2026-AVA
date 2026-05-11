from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import re
import traceback
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List

# Import BO5 PDF helper from main app (shared PDF generator)
from ai_backend.app import _pdf_bytes_from_bo5

from fastapi import FastAPI, Request, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse
from pydantic import BaseModel, Field

from dotenv import load_dotenv

# Important on Windows/dev:
# - If GROQ_API_KEY is already set in the OS environment, default load_dotenv() won't override it.
# - If the server is started from another working directory, default load_dotenv() might not find the right .env.
# We want the repo root .env to win.
_REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)

from ai_backend.api_bo1.bo1_routes import router as bo1_router
from ai_backend.api_bo1.schemas import HealthResponse
from ai_backend.api_bo1.services.bo1_service import init_progression_store
from ai_backend.app import _get_crm_api_url

try:
    from ai_backend.bridge_bo2 import router as bo2_router
except Exception:
    bo2_router = None

# Initialize BO3 engine and assistant (optional)
engine = None
ava = None

try:
    from ai_backend.rag.query.query_bo3_medical import get_engine, VoiceAssistant
    engine = get_engine()
    ava = VoiceAssistant()
    logger_temp = logging.getLogger("ava.api")
    logger_temp.info("[INIT] BO3 Engine and Voice Assistant initialized successfully.")
except Exception as e:
    logger_temp = logging.getLogger("ava.api")
    logger_temp.warning(f"[INIT] BO3 modules not available, running in BO1/BO2-only mode: {e}")


class SearchRequest(BaseModel):
    query: str
    role: str = "Pharmacist"
    budget: float = 500.0
    form: str = "All"
    target: str = "All"
    rating: str = "All"
    mode: str = "normal"
    language: str = "en"


class BO5AnalyzeRequest(BaseModel):
    dialogue: str = Field(..., min_length=1)
    rapport_type: str = Field(default="Analyse Objections")
    top_k: int = Field(default=5, ge=1, le=20)
    use_finetuned: bool = Field(default=False)


class FeedbackRequest(BaseModel):
    product_name: str
    is_helpful: bool


class TranslateRequest(BaseModel):
    text: str
    target_lang: str


class TextProcessRequest(BaseModel):
    query: str
    mode: str = "normal"
    role: str = "pharmacist"
    history: List[Dict[str, Any]] = []
    filters: Dict[str, Any] = {}
    current_results: List[Dict[str, Any]] = []


PREGNANCY_QUERY_TERMS = [
    "femme enceinte",
    "femmes enceintes",
    "grossesse",
    "enceinte",
    "pregnant woman",
    "pregnancy",
]


def _contains_pregnancy_terms(query: str) -> bool:
    q = (query or "").lower()
    return any(term in q for term in PREGNANCY_QUERY_TERMS)


def _normalize_search_query(query: str) -> str:
    original_query = (query or "").strip()
    expanded_query = original_query

    if _contains_pregnancy_terms(original_query):
        expanded_query = (
            f"{original_query} pregnancy grossesse pregnant "
            "femme enceinte Vitonic Grossesse Vitonic Pregnancy Omevie Pregnancy"
        ).strip()

    logger.info(f"[SEARCH_NORMALIZE] original query = {original_query}")
    logger.info(f"[SEARCH_NORMALIZE] expanded query = {expanded_query}")
    return expanded_query


def _run_shared_search(
    query: str,
    role: str,
    lang: str,
    filters: Dict[str, Any],
    mode: str,
) -> List[Dict[str, Any]]:
    normalized_query = _normalize_search_query(query)
    normalized_filters = dict(filters or {})

    # If pregnancy is detected, force population when no explicit population filter is set.
    if _contains_pregnancy_terms(query) and normalized_filters.get("population") in (None, "", "All"):
        normalized_filters["population"] = "Pregnant"

    results = engine.recommend(
        query=normalized_query,
        role=role or "pharmacist",
        filters=normalized_filters,
        lang=lang or "en",
    )

    try:
        results = ava.limit_by_mode(results, mode or "normal")
    except Exception as limit_err:
        logger.warning(f"[SEARCH] limit_by_mode failed: {limit_err}")

    logger.info(f"[SEARCH_RESULTS] count = {len(results) if results else 0}")
    return results or []


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("ava.api")

app = FastAPI(
    title="AVA BO1 API",
    version="0.1.0",
)


@app.on_event("startup")
def _startup():
    init_progression_store()
    logger.info("BO1 API startup complete")


# CORS for React dev
origins_env = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
origins: List[str] = [o.strip() for o in origins_env.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"] ,
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse()


app.include_router(bo1_router)

# Also expose BO2 bridge routes on the same app instance when available.
if bo2_router is not None:
    app.include_router(bo2_router)


# ==================== BO3 ENDPOINTS ====================

@app.get("/api/stats")
def get_stats():
    """Get global statistics."""
    if engine:
        try:
            return engine.get_stats()
        except Exception as e:
            logger.error(f"[STATS ERROR] {e}")
    return {
        "total_searches": 1250,
        "trending_symptom": "Fatigue ↑23%",
        "trending_product": "Vitonic Grossesse",
        "active_users": 145,
    }


@app.get("/api/daily-reco")
def get_daily_reco(lang: str = "fr"):
    """Get daily recommendation."""
    if engine and ava:
        reco_path = os.path.join(os.path.dirname(__file__), "..", "daily_reco.json")
        if os.path.exists(reco_path):
            try:
                with open(reco_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Localize if not French
                if lang.lower() in ["ar", "en"]:
                    payload = [{
                        "id": 0,
                        "name": data.get("product_name", ""),
                        "explanation": data.get("explanation", ""),
                        "city": data.get("city", "Tunis")
                    }]
                    try:
                        translated = engine._smart_batch_localize(payload, lang.lower())
                        if translated and len(translated) > 0:
                            data["product_name"] = translated[0].get("name", data["product_name"])
                            data["explanation"] = translated[0].get("explanation", data["explanation"])
                            data["city"] = translated[0].get("city", data["city"])
                    except:
                        pass
                
                return data
            except Exception as e:
                logger.warning(f"[RECO ERROR] {e}")
                pass
    
    # Fallback recommendations
    recommendations = {
        "fr": {
            "title": "Recommandation du jour",
            "product": "Vitonic Grossesse",
            "reason": "En hausse cette semaine",
        },
        "en": {
            "title": "Today's Recommendation",
            "product": "Vitonic Pregnancy",
            "reason": "Trending this week",
        },
        "ar": {
            "title": "التوصية اليومية",
            "product": "Vitonic Pregnancy",
            "reason": "في ارتفاع هذا الأسبوع",
        },
    }
    return recommendations.get(lang.lower(), recommendations["en"])


@app.post("/api/bo5/analyze")
def bo5_analyze(payload: BO5AnalyzeRequest) -> Dict[str, Any]:
    """Analyze BO5 dialogue for objections and recommendations."""
    try:
        from ai_backend.rag.query.query_bo5_medical import analyze_conversation

        result = analyze_conversation(
            dialogue=payload.dialogue,
            rapport_type=payload.rapport_type,
            top_k=payload.top_k,
            use_finetuned=payload.use_finetuned,
        )
        return result
    except Exception as exc:
        error_detail = f"BO5 analyze failed: {str(exc)}\n{traceback.format_exc()}"
        logger.error(error_detail)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
@app.post("/api/bo5/pdf")
async def bo5_pdf(request: Request) -> Response:
    """Generate BO5 PDF. Accept flexible JSON payloads and log details for debugging."""
    try:
        request_data = await request.json()
        print("[BO5 PDF] received payload:", request_data)
        logger.info("[BO5 PDF] keys: %s", list(request_data.keys()))

        # Accept either 'dialogue' + 'result' (BO5) or 'results' (avatar-style)
        dialogue = request_data.get("dialogue") or request_data.get("transcript") or ""
        result_obj = request_data.get("result") or request_data.get("results") or {}
        rapport_type = request_data.get("rapport_type") or request_data.get("rapportType") or "Analyse Objections"
        doctor_name = request_data.get("doctor_name") or request_data.get("doctor") or None
        delegate_name = request_data.get("delegate_name") or request_data.get("delegate") or None

        if not isinstance(result_obj, dict):
            # try to coerce lists/different shapes into dicts
            try:
                if isinstance(result_obj, list):
                    result_obj = {k: v for item in result_obj for k, v in (item.items() if isinstance(item, dict) else [])}
                else:
                    result_obj = dict(result_obj)
            except Exception:
                result_obj = {}

        if not dialogue and not result_obj:
            raise HTTPException(status_code=400, detail="Missing 'dialogue' and 'result' for PDF generation")

        pdf_bytes = _pdf_bytes_from_bo5(
            dialogue or "",
            result_obj or {},
            rapport_type,
            doctor_name=doctor_name,
            delegate_name=delegate_name,
        )

        if not isinstance(pdf_bytes, (bytes, bytearray)):
            try:
                pdf_bytes = bytes(pdf_bytes)
            except Exception:
                raise ValueError("PDF generator did not return bytes")

        filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except HTTPException:
        raise
    except Exception as exc:
        print("[BO5 PDF ERROR]", str(exc))
        traceback.print_exc()
        logger.error("[BO5 PDF ERROR] %s", str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/bo5/save-to-crm")
async def bo5_save_to_crm_endpoint(request: Request):
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    try:
        result = data.get("result") or {}
        objections = result.get("objections") or []
        strategies: list[str] = []
        if isinstance(objections, list):
            for obj in objections:
                if isinstance(obj, dict) and obj.get("strategy"):
                    strategies.append(str(obj.get("strategy")))

        crm_payload = {
            "doctor_id": "DOC_001",
            "doctor_name": data.get("doctor_name") or data.get("doctor") or "Médecin",
            "delegate_name": data.get("delegate_name") or data.get("delegate") or "Délégué",
            "transcript": data.get("dialogue") or data.get("transcript"),
            "objections_detected": bool(objections),
            "main_objection_type": result.get("predicted_main_objection"),
            "strategies": strategies,
            "sentiment": float(result.get("predicted_sentiment") or 0),
            "interest": float(result.get("predicted_interest") or 0),
            "visit_score": float(result.get("visit_score") or 0),
            "json_data": result,
            "detected_language": result.get("detected_language"),
            "medical_specialty": result.get("medical_specialty"),
            "engagement": result.get("engagement"),
            "detected_needs": result.get("detected_needs"),
            "client_typology": result.get("client_typology"),
            "proposed_product": result.get("proposed_product"),
            "report_date": result.get("report_date"),
        }

        resp = requests.post(_get_crm_api_url(), json=crm_payload, timeout=15)
        origin = request.headers.get("origin") or os.getenv("CORS_ALLOWED_ORIGIN", "*")
        headers = {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Credentials": "true"}
        if resp.status_code == 201:
            data_resp = resp.json() if resp.content else {}
            return JSONResponse({
                "success": True,
                "message": data_resp.get("message", "✅ Rapport sauvegardé"),
                "visit_id": data_resp.get("visit_id"),
                "report_id": data_resp.get("report_id"),
            }, headers=headers)
        return JSONResponse({"success": False, "message": f"CRM error {resp.status_code}: {resp.text}"}, headers=headers)
    except requests.exceptions.ConnectionError as exc:
        origin = request.headers.get("origin") or os.getenv("CORS_ALLOWED_ORIGIN", "*")
        headers = {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Credentials": "true"}
        return JSONResponse({"success": False, "message": f"❌ Impossible de se connecter au CRM: {_get_crm_api_url()} ({exc})"}, headers=headers)
    except Exception as exc:
        error_detail = f"Save to CRM failed: {str(exc)}\n{traceback.format_exc()}"
        logger.error(error_detail)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.options("/api/bo5/save-to-crm")
def bo5_save_to_crm_options(request: Request):
    # Echo Origin header for preflight
    origin = request.headers.get("origin") or os.getenv("CORS_ALLOWED_ORIGIN", "*")
    headers = {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
        "Access-Control-Allow-Credentials": "true",
    }
    return Response(status_code=200, headers=headers)



@app.post("/api/search")
def search_products(payload: SearchRequest):
    """Search for products with proper error handling."""
    logger.info(f"[SEARCH] payload: {payload}")
    
    if not engine or not ava:
        logger.warning("[SEARCH] engine not initialized")
        return {"success": False, "matches": [], "message": "Engine not initialized"}

    try:
        filters = {
            "budget_max": payload.budget or None,
            "form": payload.form or None,
            "population": payload.target or None,
            "min_rating": payload.rating or None,
        }

        # Shared engine path used by Recommendation Engine and sim.ava.
        results = _run_shared_search(
            query=payload.query or "",
            role=payload.role or "pharmacist",
            lang=payload.language or "en",
            filters=filters,
            mode=payload.mode or "normal",
        )

        if not results:
            return {
                "success": True,
                "matches": [],
                "message": "No matches found. Try another keyword or remove filters.",
            }

        return {"success": True, "matches": results}

    except Exception as e:
        logger.error(f"[SEARCH ERROR] {e}")
        return {"success": False, "matches": [], "message": str(e)}


@app.post("/api/feedback")
def submit_feedback(request: FeedbackRequest):
    """Submit feedback on a product."""
    if engine:
        try:
            engine.add_feedback(request.product_name, request.is_helpful)
            return {"status": "Feedback received"}
        except Exception as e:
            logger.warning(f"[FEEDBACK] {e}")
            pass
    return {"status": "Feedback received"}


@app.post("/api/translate")
def translate_text(request: TranslateRequest):
    """Translate text using AVA when available."""
    if ava:
        try:
            translated = ava.translate(request.text, request.target_lang)
            return {"translated_text": translated}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    return {"translated_text": request.text}


@app.post("/api/tts")
def tts_endpoint(request: Dict[str, Any]):
    """Text-to-Speech endpoint."""
    text = request.get("text", "")
    lang = request.get("lang", "fr")
    if not text:
        raise HTTPException(status_code=400, detail="No text provided")
    try:
        if not ava:
            raise HTTPException(status_code=503, detail="TTS not available")
        audio_bytes = ava.text_to_speech(text, lang)
        if not audio_bytes:
            raise HTTPException(status_code=500, detail="TTS generation failed")
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-cache"}
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/export/csv")
def export_csv(data: Dict[str, Any]):
    """Export results as CSV."""
    results = data.get("results", [])
    if not results:
        return Response(content="name,score,brand,form,price\n", media_type="text/csv",
                       headers={"Content-Disposition": "attachment; filename=avatar_results.csv"})
    try:
        import csv
        import io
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
    except Exception as e:
        logger.error(f"[EXPORT CSV ERROR] {e}")
        return Response(content="", media_type="text/csv", status_code=500)


@app.post("/api/export/json")
def export_json(data: Dict[str, Any]):
    """Export results as JSON."""
    results = data.get("results", [])
    if not results:
        return Response(
            content="[]",
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=avatar_results.json"}
        )
    try:
        json_data = json.dumps(results, ensure_ascii=False, indent=2)
        return Response(
            content=json_data,
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=avatar_results.json"}
        )
    except Exception as e:
        logger.error(f"[EXPORT JSON ERROR] {e}")
        return Response(content="", media_type="application/json", status_code=500)


@app.post("/api/export/pdf")
def export_pdf(data: Dict[str, Any]):
    """Export results as PDF."""
    results = data.get("results", [])
    lang = data.get("lang", "fr")
    if not results:
        return Response(content=b"", media_type="application/pdf", status_code=400)
    
    try:
        if ava:
            # Try to use BO3 PDF generation if available
            try:
                from ai_backend.rag.query.query_bo3_medical import generate_results_pdf
                pdf_buffer = generate_results_pdf(results, lang=lang)
                return Response(
                    content=pdf_buffer.getvalue(),
                    media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=avatar_results_{lang}.pdf"}
                )
            except Exception as pdf_err:
                logger.warning(f"[PDF GEN ERROR] {pdf_err}")
                pass
        
        # Fallback: return a simple placeholder PDF
        from fpdf import FPDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        pdf.cell(0, 10, txt="AVA Search Results", ln=True)
        for r in results[:10]:
            title = r.get("name", "Unknown")
            pdf.set_font("Arial", "B", size=11)
            pdf.cell(0, 8, txt=title, ln=True)
            pdf.set_font("Arial", size=10)
            pdf.cell(0, 6, txt=f"Score: {r.get('score', 0)}", ln=True)
        
        import io
        buffer = io.BytesIO()
        pdf_output = pdf.output(dest="S")
        if isinstance(pdf_output, str):
            buffer.write(pdf_output.encode())
        else:
            buffer.write(pdf_output)
        buffer.seek(0)
        
        return Response(
            content=buffer.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=avatar_results_{lang}.pdf"}
        )
    except Exception as e:
        logger.error(f"[EXPORT PDF ERROR] {e}")
        return Response(content=b"", media_type="application/pdf", status_code=500)


@app.post("/api/export-prescription")
def export_prescription(data: Dict[str, Any]):
    """Export prescription."""
    try:
        product = data.get('product')
        lang = data.get('lang', 'fr')
        if not product:
            return Response(content=b"", media_type="application/pdf", status_code=400)
        
        if ava:
            # Try to use BO3 prescription generation if available
            try:
                from ai_backend.rag.query.query_bo3_medical import generate_prescription_pdf
                pdf_buffer = generate_prescription_pdf(product, lang=lang)
                return Response(
                    content=pdf_buffer.getvalue() if hasattr(pdf_buffer, 'getvalue') else pdf_buffer,
                    media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=ordonnance_{lang}.pdf"}
                )
            except Exception as pdf_err:
                logger.warning(f"[PRESCRIPTION GEN ERROR] {pdf_err}")
                pass
        
        # Fallback: return a simple placeholder PDF
        from fpdf import FPDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", "B", size=14)
        pdf.cell(0, 10, txt="PRESCRIPTION", ln=True)
        pdf.set_font("Arial", size=11)
        product_name = product.get('name', 'Unknown Product')
        pdf.cell(0, 8, txt=f"Product: {product_name}", ln=True)
        pdf.cell(0, 8, txt=f"Form: {product.get('form', 'N/A')}", ln=True)
        pdf.cell(0, 8, txt=f"Dosage: {product.get('posology', ['N/A'])[0]}", ln=True)
        
        import io
        buffer = io.BytesIO()
        pdf_output = pdf.output(dest="S")
        if isinstance(pdf_output, str):
            buffer.write(pdf_output.encode())
        else:
            buffer.write(pdf_output)
        buffer.seek(0)
        
        return Response(
            content=buffer.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=ordonnance_{lang}.pdf"}
        )
    except Exception as e:
        logger.error(f"[EXPORT PRESCRIPTION ERROR] {e}")
        return Response(content=b"", media_type="application/pdf", status_code=500)


@app.post("/api/text/process")
def process_text(request: TextProcessRequest):
    """Process text input."""
    if not engine or not ava:
        raise HTTPException(status_code=503, detail="Engine not initialized")
    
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
        
        # Clinical detection
        clinical_concepts = engine.detector.detect_medical_concepts(transcribed_text, detected_lang)
        extracted_params = {
            'budget': clinical_concepts.get('budget'),
            'form': clinical_concepts.get('form'),
            'population': clinical_concepts.get('population'),
            'mode': clinical_concepts.get('mode'),
            'role': clinical_concepts.get('role')
        }
        clinical_error = clinical_concepts.get('clinical_error')
        
        logger.info(f"[TEXT] Detected params: {extracted_params}")
        
        current_mode = extracted_params.get('mode') or mode or "normal"
        if "flash" in transcribed_lower: 
            current_mode = "flash"
        elif "urgent" in transcribed_lower or "urgency" in transcribed_lower: 
            current_mode = "urgent"

        # Search intent detection
        search_keywords = {
            "en": ["find", "product", "products", "recommend", "need", "pain", "symptom", "problem", "medicine", "pregnancy", "pregnant"],
            "fr": ["cherche", "produit", "produits", "recommande", "besoin", "douleur", "symptome", "enceinte", "grossesse", "veux"],
            "ar": ["ابحث", "منتج", "احتاج", "الم", "عرض", "مرض", "حامل"]
        }
        
        kw_lang = detected_lang if detected_lang in search_keywords else "en"
        is_new_search = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in search_keywords[kw_lang])
        is_new_search = is_new_search or _contains_pregnancy_terms(transcribed_text)
        
        target_ui_lang = detected_lang if detected_lang in ['ar', 'fr', 'en'] else ui_filters.get('language', 'en')

        results = []
        if is_new_search:
            noise_pattern = r'\b(patient|has|a|severe|flash|urgent|normal|mode|doctor|medecin)\b'
            search_query = re.sub(noise_pattern, '', transcribed_text, flags=re.I).strip()
            search_query = search_query or transcribed_text
            
            # Build comprehensive filters from detected parameters
            filters = {
                "budget_max": extracted_params.get('budget'),
                "form": extracted_params.get('form'),
                "population": extracted_params.get('population'),
                "min_rating": None,
            }
            
            results = _run_shared_search(
                query=search_query,
                role=detected_role.lower(),
                lang=target_ui_lang,
                filters=filters,
                mode=current_mode,
            )
        else:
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
        logger.error(f"[TEXT ERROR] {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/voice/process")
def process_voice(
    audio: UploadFile = File(...),
    audio_mime: str = Form(""),
    mode: str = Form("normal"),
    role: str = Form("pharmacist"),
    history: str = Form("[]"),
    filters: str = Form("{}"),
    current_results: str = Form("[]")
):
    """Process voice input."""
    try:
        conversation_history = json.loads(history)
        ui_filters = json.loads(filters)
        prev_results = json.loads(current_results)
    except:
        conversation_history = []
        ui_filters = {}
        prev_results = []

    try:
        audio_bytes = audio.file.read()
        
        if ava:
            logger.info(f"[VOICE] incoming audio filename={audio.filename}, mime={audio_mime}")
            transcribed_text, detected_lang = ava.speech_to_text(
                audio_bytes,
                source_name=audio.filename,
                mime_type=audio_mime,
            )
        else:
            logger.warning("[VOICE] AVA not initialized, returning error")
            raise HTTPException(status_code=503, detail="Voice assistant not initialized. BO3 modules may be missing.")
        
        if transcribed_text == "__STT_STORAGE_ERROR__":
            fallback_msg = "Le service audio est temporairement indisponible (espace disque insuffisant sur le serveur)."
            tts_audio = ava.text_to_speech(fallback_msg, "fr") if ava else b""
            audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None
            return {
                "user_text": "",
                "ava_text": fallback_msg,
                "detected_lang": "fr",
                "products": [],
                "audio_base64": audio_b64,
                "detected_params": {}
            }

        if not transcribed_text:
            fallback_msg = "Je n'ai pas pu vous entendre. Pourriez-vous repeter ?" if detected_lang == 'fr' else "I couldn't hear you. Could you repeat?"
            tts_audio = ava.text_to_speech(fallback_msg, detected_lang) if ava else b""
            audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None
            return {
                "user_text": "",
                "ava_text": fallback_msg,
                "detected_lang": detected_lang,
                "products": [],
                "audio_base64": audio_b64,
                "detected_params": {}
            }

        logger.info(f"[VOICE] Transcribed: {transcribed_text}")
        transcribed_lower = transcribed_text.lower()
        detected_role = ava.detect_role_from_input(transcribed_text) if ava else role
        detected_role = detected_role or role
        
        # Clinical detection
        if engine:
            try:
                clinical_concepts = engine.detector.detect_medical_concepts(transcribed_text, detected_lang)
                extracted_params = {
                    'budget': clinical_concepts.get('budget'),
                    'form': clinical_concepts.get('form'),
                    'population': clinical_concepts.get('population'),
                    'mode': clinical_concepts.get('mode'),
                    'role': clinical_concepts.get('role')
                }
                clinical_error = clinical_concepts.get('clinical_error')
                logger.info(f"[VOICE] Detected params: {extracted_params}")
            except Exception as e:
                logger.warning(f"[VOICE] Clinical detection failed: {e}")
                extracted_params = {'budget': None, 'form': None, 'population': None, 'mode': None, 'role': None}
                clinical_error = None
        else:
            extracted_params = {'budget': None, 'form': None, 'population': None, 'mode': None, 'role': None}
            clinical_error = None
        
        current_mode = extracted_params.get('mode') or mode or "normal"
        if "flash" in transcribed_lower: 
            current_mode = "flash"
        elif "urgent" in transcribed_lower or "urgency" in transcribed_lower: 
            current_mode = "urgent"

        # Search intent detection
        search_keywords = {
            "en": ["find", "product", "products", "recommend", "need", "pain", "symptom", "problem", "medicine", "pregnancy", "pregnant"],
            "fr": ["cherche", "produit", "produits", "recommande", "besoin", "douleur", "symptome", "enceinte", "grossesse", "veux"],
            "ar": ["ابحث", "منتج", "احتاج", "الم", "عرض", "مرض", "حامل"]
        }
        
        kw_lang = detected_lang if detected_lang in search_keywords else "en"
        is_new_search = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in search_keywords[kw_lang])
        is_new_search = is_new_search or _contains_pregnancy_terms(transcribed_text)
        
        target_ui_lang = detected_lang if detected_lang in ['ar', 'fr', 'en'] else ui_filters.get('language', 'en')

        results = []
        if is_new_search and engine:
            try:
                noise_pattern = r'\b(patient|has|a|severe|flash|urgent|normal|mode|doctor|medecin)\b'
                search_query = re.sub(noise_pattern, '', transcribed_text, flags=re.I).strip()
                search_query = search_query or transcribed_text
                
                logger.info(f"[VOICE] Executing search: '{search_query}' with role={detected_role}")
                
                # Build comprehensive filters from detected parameters
                filters = {
                    "budget_max": extracted_params.get('budget'),
                    "form": extracted_params.get('form'),
                    "population": extracted_params.get('population'),
                    "min_rating": None,
                }
                
                results = _run_shared_search(
                    query=search_query,
                    role=detected_role.lower(),
                    lang=target_ui_lang,
                    filters=filters,
                    mode=current_mode,
                )
                logger.info(f"[VOICE] Found {len(results) if results else 0} products")
            except Exception as e:
                logger.error(f"[VOICE] Search failed: {e}")
                results = []
        else:
            results = prev_results

        if results and ava:
            try:
                results = ava.limit_by_mode(results, current_mode)
            except:
                pass
            
            if target_ui_lang != "fr":
                try:
                    results = ava.translate_product_descriptions(results, target_ui_lang)
                except:
                    pass

        # Generate LLM response
        if ava:
            try:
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
            except Exception as e:
                logger.error(f"[VOICE] LLM response generation failed: {e}")
                ava_response = "I couldn't process your request properly."
                final_lang = target_ui_lang
        else:
            ava_response = "Voice assistant not available."
            final_lang = target_ui_lang

        # TTS
        tts_audio = b""
        if ava:
            try:
                tts_text = ava.clean_for_tts(ava_response)
                tts_audio = ava.text_to_speech(tts_text, final_lang)
            except Exception as e:
                logger.error(f"[VOICE] TTS failed: {e}")
        
        audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None

        return {
            "user_text": transcribed_text,
            "ava_text": ava_response,
            "detected_lang": final_lang,
            "products": results if results else [],
            "audio_base64": audio_b64,
            "detected_params": {
                "mode": current_mode,
                "role": detected_role,
                "budget": extracted_params.get('budget')
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[VOICE ERROR] {e}")
        raise HTTPException(status_code=500, detail=f"Voice processing error: {str(e)}")


@app.post("/api/did/talk")
async def did_talk(request: Dict[str, Any]):
    """Generate talking avatar video using D-ID API."""
    import httpx
    
    text = request.get("text", "")
    lang = request.get("lang", "fr")
    if not text:
        raise HTTPException(status_code=400, detail="No text provided")

    did_api_key = os.environ.get("DID_API_KEY", "")
    did_source_url = os.environ.get("DID_SOURCE_URL", "")
    eleven_key = os.environ.get("ELEVEN_LABS_API_KEY", "")

    if not did_api_key or not did_source_url:
        raise HTTPException(status_code=500, detail="D-ID credentials not configured")

    # Build Authorization header
    if ":" in did_api_key:
        auth_value = base64.b64encode(did_api_key.encode()).decode()
    else:
        auth_value = did_api_key

    headers = {
        "Authorization": f"Basic {auth_value}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    # ElevenLabs voices
    MATILDA = "XrExE9yKIg1WjnnlVkGX"
    ALICE = "Xb7hH8MSUJpSbSDYk0k2"
    JESSICA = "cgSgspJ2msm6clMCkdW9"
    
    eleven_voices = {
        "en": os.environ.get("ELEVEN_LABS_VOICE_EN", JESSICA),
        "fr": os.environ.get("ELEVEN_LABS_VOICE_FR", MATILDA),
        "ar": os.environ.get("ELEVEN_LABS_VOICE_AR", ALICE),
    }

    # Microsoft fallback voice map
    ms_voices = {
        "ar": "ar-SA-ZariyahNeural",
        "fr": "fr-FR-DeniseNeural",
        "en": "en-US-JennyNeural",
    }

    async def _attempt(provider_obj):
        """POST to D-ID and poll for result_url."""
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
            logger.info(f"[D-ID] Create ({create_res.status_code}): {create_res.text[:300]}")

            if create_res.status_code == 402:
                raise HTTPException(status_code=402, detail="D-ID insufficient credits")

            if create_res.status_code not in (200, 201):
                return None
            talk_id = create_res.json().get("id")
            if not talk_id:
                return None

            # Poll up to 45s
            for _ in range(22):
                await asyncio.sleep(2)
                status_res = await client.get(f"https://api.d-id.com/talks/{talk_id}", headers=headers)
                data = status_res.json()
                status = str(data.get("status", "")).lower()
                logger.info(f"[D-ID] Poll: {status}")
                if status == "done":
                    return data.get("result_url")
                if status in ("error", "failed", "canceled"):
                    logger.error(f"[D-ID] Failed: {data}")
                    return None
            return None

    try:
        video_url = None

        # Level 1: ElevenLabs premade voice provider
        if eleven_key and eleven_voices.get(lang):
            logger.info(f"[D-ID] Level 1: ElevenLabs premade voice ({lang})")
            video_url = await _attempt({
                "type": "elevenlabs",
                "voice_id": eleven_voices[lang],
                "model_id": "eleven_multilingual_v2",
                "api_key": eleven_key
            })
            if video_url:
                logger.info(f"[D-ID] ✅ ElevenLabs video ready: {video_url}")
                return {"video_url": video_url}
            logger.warning("[D-ID] Level 1 failed, trying Microsoft fallback")

        # Level 2: Microsoft Neural (fallback)
        logger.info(f"[D-ID] Level 2: Microsoft provider ({lang})")
        video_url = await _attempt({
            "type": "microsoft",
            "voice_id": ms_voices.get(lang, "en-US-JennyNeural"),
            "language": {"ar": "ar-SA", "fr": "fr-FR", "en": "en-US"}.get(lang, "en-US")
        })
        if video_url:
            logger.info(f"[D-ID] ✅ Microsoft video ready: {video_url}")
            return {"video_url": video_url}

        raise HTTPException(status_code=502, detail="D-ID video generation failed on all providers")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[D-ID ERROR] {e}")
        raise HTTPException(status_code=503, detail=f"D-ID network error: {str(e)}")


@app.get("/api/did/video-proxy")
async def did_video_proxy(url: str):
    """CORS proxy for D-ID video URLs."""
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
        logger.error(f"[VIDEO PROXY ERROR] {e}")
        raise HTTPException(status_code=503, detail=f"Video proxy error: {str(e)}")
