from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any

import requests
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ai_backend.rag.query.query_bo3_medical import get_engine, VoiceAssistant, generate_results_pdf, generate_prescription_pdf


class BO5AnalyzeRequest(BaseModel):
	dialogue: str = Field(..., min_length=1)
	rapport_type: str = Field(default="Analyse Objections")
	top_k: int = Field(default=5, ge=1, le=20)
	use_finetuned: bool = Field(default=False)


class BO5PdfRequest(BaseModel):
	dialogue: str = Field(..., min_length=1)
	result: dict[str, Any]
	rapport_type: str = Field(default="Analyse Objections")
	doctor_name: str | None = None
	delegate_name: str | None = None


class BO5SaveToCrmRequest(BaseModel):
	dialogue: str = Field(..., min_length=1)
	result: dict[str, Any]
	doctor_name: str | None = None
	delegate_name: str | None = None


app = FastAPI(title="AVA AI Backend", version="0.1.0")


allowed_origins = [
	os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173"),
	"http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Simple favicon endpoint to avoid browser 404 noise
@app.get("/favicon.ico")
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/health")
def health() -> dict[str, str]:
	return {"status": "ok"}


@app.post("/api/bo5/analyze")
def bo5_analyze(payload: BO5AnalyzeRequest) -> dict[str, Any]:
	try:
		from ai_backend.rag.query.query_bo5_medical import analyze_conversation

		return analyze_conversation(
			dialogue=payload.dialogue,
			rapport_type=payload.rapport_type,
			top_k=payload.top_k,
			use_finetuned=payload.use_finetuned,
		)
	except Exception as exc:
		raise HTTPException(status_code=500, detail=f"BO5 analyze failed: {exc}") from exc


def _get_crm_api_url() -> str:
	return os.environ.get("CRM_API_URL") or "http://localhost:5000/api/reports"


def _pdf_bytes_from_bo5(
	dialogue: str,
	result: dict[str, Any],
	rapport_type: str,
	doctor_name: str | None = None,
	delegate_name: str | None = None,
) -> bytes:
	from fpdf import FPDF
	import re
	from pathlib import Path

	pdf = FPDF(format="A4", unit="mm")
	pdf.set_margins(10, 10, 10)
	pdf.set_auto_page_break(auto=True, margin=10)
	pdf.add_page()

	font_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "fonts"))
	regular = os.path.join(font_dir, "DejaVuSans.ttf")
	bold = os.path.join(font_dir, "DejaVuSans-Bold.ttf")
	has_fonts = os.path.exists(regular) and os.path.exists(bold)

	if has_fonts:
		pdf.add_font("DejaVu", "", regular, uni=True)
		pdf.add_font("DejaVu", "B", bold, uni=True)
		font_regular = ("DejaVu", "", 10)
		font_bold = ("DejaVu", "B", 12)
		font_small = ("DejaVu", "", 8)
	else:
		font_regular = ("Helvetica", "", 10)
		font_bold = ("Helvetica", "B", 12)
		font_small = ("Helvetica", "", 8)

	def set_font(f: tuple[str, str, int]) -> None:
		family, style, size = f
		pdf.set_font(family, style, size)

	def _logo_path() -> str | None:
		# Configurable logo path (recommended: PNG). If missing, we skip the logo.
		custom = os.environ.get("BO5_PDF_LOGO_PATH")
		if custom and os.path.exists(custom):
			return custom

		assets_dir = Path(__file__).parent / "assets"
		candidates = [
			"ava_logo.png",
			"ava_logo.jpg",
			"ava_logo.jpeg",
			"vital_logo.png",
			"vital_logo.jpg",
			"vital_logo.jpeg",
			"logo_vital.png",
			"logo_vital.jpg",
			"logo_vital.jpeg",
			"vital.png",
			"vital.jpg",
			"vital.jpeg",
		]
		for name in candidates:
			p = assets_dir / name
			if p.exists():
				return str(p)
		return None

	def _try_add_logo() -> float:
		"""Add logo and return consumed vertical space (mm)."""
		logo = _logo_path()
		if not logo:
			return 0.0

		try:
			# Centered logo.
			logo_w = 44
			x = (pdf.w - logo_w) / 2
			y = pdf.get_y()
			pdf.image(logo, x=x, y=y, w=logo_w)
			# Reserve enough vertical space so the title doesn't touch the logo.
			return 30.0
		except Exception:
			# If image loading fails (missing Pillow, invalid file, etc.), keep PDF generation working.
			return 0.0

	def safe_text(text: str) -> str:
		"""Make text safe for fpdf2 layout.

		fpdf2 can raise `Not enough horizontal space to render a single character`
		when encountering very long unbroken tokens (e.g. JSON blobs, URLs).
		We proactively insert line breaks into such tokens.
		"""
		if text is None:
			return ""
		text = str(text)
		text = text.replace("\r\n", "\n").replace("\r", "\n")
		text = text.replace("\t", " ")
		text = text.replace("\x00", "")

		max_token_len = 80

		def _break_token(match: re.Match[str]) -> str:
			token = match.group(0)
			return "\n".join(token[i : i + max_token_len] for i in range(0, len(token), max_token_len))

		# Break long sequences with no whitespace to avoid overflow.
		return re.sub(rf"\S{{{max_token_len + 1},}}", _break_token, text)

	def strip_markdown(text: str) -> str:
		if not text:
			return ""
		text = str(text)
		# Remove common markdown tokens while preserving line breaks.
		text = re.sub(r"^\s{0,3}#{1,6}\s+", "", text, flags=re.MULTILINE)
		text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
		text = re.sub(r"\*(.*?)\*", r"\1", text)
		text = re.sub(r"`([^`]*)`", r"\1", text)
		return text

	def summarize_analysis(text: str, max_lines: int = 6, max_chars: int = 650) -> str:
		clean = strip_markdown(text).strip()
		if not clean:
			return ""
		lines = [l.strip(" -\t") for l in clean.split("\n") if l.strip()]
		picked = lines[:max_lines]
		summary = "\n".join(picked).strip()
		if len(summary) > max_chars:
			summary = summary[: max_chars - 1].rstrip() + "…"
		return summary

	def h2(title: str) -> None:
		set_font(font_bold)
		pdf.set_text_color(47, 116, 142)
		pdf.set_x(pdf.l_margin)
		pdf.multi_cell(0, 7, safe_text(title))
		pdf.set_text_color(0, 0, 0)

	def p(text: str) -> None:
		set_font(font_regular)
		pdf.set_x(pdf.l_margin)
		pdf.multi_cell(0, 5, safe_text(text))

	def small(text: str) -> None:
		set_font(font_small)
		pdf.set_text_color(32, 170, 153)
		pdf.set_x(pdf.l_margin)
		pdf.multi_cell(0, 4, safe_text(text))
		pdf.set_text_color(0, 0, 0)

	def centered_title(text: str) -> None:
		set_font((font_bold[0], font_bold[1], 16))
		pdf.set_text_color(47, 116, 142)
		pdf.cell(0, 9, safe_text(text), ln=1, align="C")
		pdf.set_text_color(0, 0, 0)

	def centered_subtitle(text: str) -> None:
		set_font(font_small)
		pdf.set_text_color(32, 170, 153)
		pdf.cell(0, 5, safe_text(text), ln=1, align="C")
		pdf.set_text_color(0, 0, 0)

	def draw_kv_table(rows: list[tuple[str, str]]) -> None:
		"""Clean 2-column table.

		We intentionally omit the header row (it can look odd and cause clipping depending
		on fonts). This keeps the PDF more aesthetic and robust.
		"""
		epw = getattr(pdf, "epw", (pdf.w - pdf.l_margin - pdf.r_margin))
		label_w = round(epw * 0.32, 2)
		value_w = epw - label_w
		row_h = 8
		pdf.set_draw_color(32, 170, 153)
		for idx, (k, v) in enumerate(rows):
			bg = (244, 251, 255) if idx % 2 == 0 else (255, 255, 255)
			pdf.set_fill_color(*bg)
			pdf.set_x(pdf.l_margin)
			set_font((font_bold[0], font_bold[1], 10))
			pdf.set_text_color(47, 116, 142)
			pdf.cell(label_w, row_h, safe_text(k), border=1, align="L", fill=True)
			set_font(font_regular)
			pdf.set_text_color(0, 0, 0)
			pdf.cell(value_w, row_h, safe_text(v), border=1, align="L", fill=True, ln=1)

	# Header
	space = _try_add_logo()
	if space:
		pdf.ln(space)
		pdf.ln(2)

	centered_title("RAPPORT")
	centered_subtitle("Laboratoires VITAL")
	set_font(font_small)
	pdf.set_text_color(47, 116, 142)
	pdf.cell(0, 5, safe_text(f"{datetime.now().strftime('%d/%m/%Y %H:%M')}  •  {rapport_type}"), ln=1, align="C")
	pdf.set_text_color(0, 0, 0)
	if doctor_name or delegate_name:
		set_font(font_small)
		pdf.set_text_color(47, 116, 142)
		pdf.cell(0, 5, safe_text(f"Médecin: {doctor_name or '-'}  •  Délégué: {delegate_name or '-'}"), ln=1, align="C")
		pdf.set_text_color(0, 0, 0)
	# Separator line
	pdf.set_draw_color(32, 170, 153)
	pdf.set_line_width(0.4)
	pdf.line(pdf.l_margin, pdf.get_y() + 2, pdf.w - pdf.r_margin, pdf.get_y() + 2)
	pdf.ln(6)

	visit_score = result.get("visit_score")
	sentiment = result.get("predicted_sentiment")
	interest = result.get("predicted_interest")
	lang = result.get("detected_language")
	spec = result.get("medical_specialty")

	h2("Métriques")
	rows = [
		("Score visite", str(visit_score) if visit_score is not None else "—"),
		("Sentiment", str(sentiment) if sentiment is not None else "—"),
		("Intérêt", str(interest) if interest is not None else "—"),
		("Langue", str(lang) if lang is not None else "—"),
		("Spécialité", str(spec) if spec is not None else "—"),
	]
	draw_kv_table(rows)
	pdf.ln(2)

	h2("Dialogue")
	p(dialogue)
	pdf.ln(2)

	h2("Analyse")
	analysis = str(result.get("analysis") or "")
	summary = summarize_analysis(analysis)
	if summary:
		small("Résumé")
		p(summary)
		pdf.ln(1)
	if analysis.strip():
		small("Détails")
		p(analysis)
	else:
		p("(Aucune analyse générée)")
	pdf.ln(2)

	h2("Objections & stratégies")
	objections = result.get("objections") or []
	if isinstance(objections, list) and objections:
		for idx, obj in enumerate(objections[:8], start=1):
			if not isinstance(obj, dict):
				continue
			obj_type = str(obj.get("type") or "Objection")
			obj_text = str(obj.get("text") or "")
			strategy = str(obj.get("strategy") or "")
			set_font(font_bold)
			pdf.set_x(pdf.l_margin)
			pdf.multi_cell(0, 5, safe_text(f"{idx}. {obj_type}"))
			set_font(font_regular)
			if obj_text:
				pdf.set_x(pdf.l_margin)
				pdf.multi_cell(0, 5, safe_text(obj_text))
			if strategy:
				pdf.set_x(pdf.l_margin)
				pdf.multi_cell(0, 5, safe_text("Stratégie:"))
				pdf.set_x(pdf.l_margin)
				pdf.multi_cell(0, 5, safe_text(strategy))
			pdf.ln(1)
	else:
		p("Aucune objection détectée.")

	return bytes(pdf.output(dest="S"))


@app.post("/api/bo5/pdf")
def bo5_pdf(payload: BO5PdfRequest) -> Response:
	try:
		pdf_bytes = _pdf_bytes_from_bo5(
			payload.dialogue,
			payload.result,
			payload.rapport_type,
			doctor_name=payload.doctor_name,
			delegate_name=payload.delegate_name,
		)
		filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
		return Response(
			content=pdf_bytes,
			media_type="application/pdf",
			headers={"Content-Disposition": f"attachment; filename={filename}"},
		)
	except Exception as exc:
		raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}") from exc


@app.post("/api/bo5/save-to-crm")
def bo5_save_to_crm(payload: BO5SaveToCrmRequest) -> dict[str, Any]:
	try:
		result = payload.result or {}
		objections = result.get("objections") or []
		strategies: list[str] = []
		if isinstance(objections, list):
			for obj in objections:
				if isinstance(obj, dict) and obj.get("strategy"):
					strategies.append(str(obj.get("strategy")))

		crm_payload = {
			"doctor_id": "DOC_001",
			"doctor_name": payload.doctor_name or "Médecin",
			"delegate_name": payload.delegate_name or "Délégué",
			"transcript": payload.dialogue,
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
		if resp.status_code == 201:
			data = resp.json() if resp.content else {}
			return {
				"success": True,
				"message": data.get("message", "✅ Rapport sauvegardé"),
				"visit_id": data.get("visit_id"),
				"report_id": data.get("report_id"),
			}
		return {"success": False, "message": f"CRM error {resp.status_code}: {resp.text}"}
	except requests.exceptions.ConnectionError as exc:
		return {
			"success": False,
			"message": f"❌ Impossible de se connecter au CRM: {_get_crm_api_url()} ({exc})",
		}
	except Exception as exc:
		raise HTTPException(status_code=500, detail=f"Save to CRM failed: {exc}") from exc


@app.post("/api/bo5/extract-text")
async def bo5_extract_text(file: UploadFile = File(...)) -> dict[str, str]:
	"""Extract dialogue text from an uploaded PDF or JSON file.

	Matches the Streamlit helpers in `frontendstreamlit/pages/5_BO5_reporting.py`.
	"""

	content_type = (file.content_type or "").lower()
	filename = (file.filename or "").lower()

	try:
		raw = await file.read()
	except Exception as exc:
		raise HTTPException(status_code=400, detail=f"Failed to read upload: {exc}") from exc

	try:
		if content_type == "application/pdf" or filename.endswith(".pdf"):
			from pypdf import PdfReader

			import io

			reader = PdfReader(io.BytesIO(raw))
			text_parts: list[str] = []
			for page in reader.pages:
				page_text = page.extract_text() or ""
				if page_text:
					text_parts.append(page_text)
			return {"dialogue": "\n".join(text_parts).strip()}

		if content_type in {"application/json", "text/json"} or filename.endswith(".json"):
			data = json.loads(raw.decode("utf-8"))
			if isinstance(data, dict):
				return {"dialogue": str(data.get("dialogue", data)).strip()}
			if isinstance(data, list):
				return {"dialogue": "\n".join(str(item) for item in data).strip()}
			return {"dialogue": str(data).strip()}

		raise HTTPException(status_code=415, detail="Only PDF or JSON supported")
	except HTTPException:
		raise
	except Exception as exc:
		raise HTTPException(status_code=400, detail=f"Failed to extract text: {exc}") from exc

# Initialize singletons
engine = None
ava = None

try:
    engine = get_engine()
    ava = VoiceAssistant()
    print("[INIT] Engine and Voice Assistant initialized successfully.")
except Exception as e:
    print(f"[INIT ERROR] Failed to initialize engine or ava: {e}")
    import traceback
    traceback.print_exc()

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
    specialty: str = "All"
    budget: float = 500.0
    form: str = "All"
    target: str = "All"
    rating: str = "All"
    mode: str = "normal"

class FeedbackRequest(BaseModel):
    product_name: str
    is_helpful: bool

@app.get("/")
def health_check():
    return {"status": "AVATAR API is running"}

@app.get("/api/voice/greet")
def get_greeting(lang: str = "en"):
    if ava is None:
        raise HTTPException(status_code=503, detail="Voice Assistant not initialized. Please try again later.")
    greetings = {
        "en": "Hello, I am AVA, your clinical assistant. How can I help you today?",
        "fr": "Bonjour, je suis AVA, votre assistante clinique. Comment puis-je vous aider aujourd'hui ?",
        "ar": "مرحباً، أنا AVA، مساعدتك السريرية. كيف يمكنني مساعدتك اليوم؟"
    }
    msg = greetings.get(lang, greetings["en"])
    try:
        tts_audio = ava.text_to_speech(msg, lang)
        import base64
        audio_b64 = base64.b64encode(tts_audio).decode('utf-8') if tts_audio else None
        return {"text": msg, "audio_base64": audio_b64}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/stats")
def get_stats():
    if engine is None:
        raise HTTPException(status_code=503, detail="Engine not initialized. Please try again later.")
    try:
        return engine.get_stats()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/search")
def search_products(request: SearchRequest):
    if engine is None:
        raise HTTPException(status_code=503, detail="Engine not initialized. Please try again later.")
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
        # Apply clinical mode limits (Normal: 5, Urgent: 2, Flash: 1)
        results = ava.limit_by_mode(results, request.mode)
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
        "en": ["effect", "side", "dose", "how", "price", "cost", "more", "another", "details", "explain", "tell", "about", "dosage", "interaction", "under", "over", "cheaper", "expensive", "best", "recommend", "suitable", "safe", "dinars", "tnd", "counter-indications", "contraindications", "composition", "ingredients", "indications"],
        "fr": ["effet", "côté", "dose", "comment", "prix", "coût", "plus", "autre", "détails", "explique", "raconte", "sur", "posologie", "interaction", "sous", "moins", "cher", "meilleur", "recommande", "adapté", "sûr", "dinars", "tnd", "contre-indications", "composition", "ingrédients", "indications"],
        "ar": ["تأثير", "جانب", "جرعة", "كيف", "السعر", "التكلفة", "المزيد", "آخر", "التفاصيل", "اشرح", "عن", "الجرعة", "التفاعل", "تحت", "أقل", "أرخص", "أفضل", "مناسب", "دينار", "موانع الاستعمال", "تركيبة", "مكونات"]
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

    # 3.5 CONTEXT-AWARE FOLLOWUP (Improved Fuzzy Matching)
    mentioning_prev_product = False
    context_words = ["this product", "that product", "it", "ce produit", "celui-ci", "celui ci", "le produit", "each", "all", "them", "every", "both", "these", "those", "tous", "chaque", "chacun"]
    
    def clean_text(text):
        # Basic accent removal and punctuation cleanup
        import unicodedata
        text = "".join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn')
        return re.sub(r'[^a-z0-9 ]', ' ', text.lower())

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
        data_keywords = ["composition", "ingredient", "indication", "contre", "side effect", "effet", "prix", "price", "cost", "dose", "posologie", "how to", "advice", "conseil", "prescription", "ordonnance"]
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
    if engine is None:
        raise HTTPException(status_code=503, detail="Engine not initialized. Please try again later.")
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
