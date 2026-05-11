from __future__ import annotations

import json
import os
import traceback
import logging
from datetime import datetime
from typing import Any, List, Optional, Dict

import requests
from fastapi import FastAPI, File, HTTPException, UploadFile, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables (ElevenLabs, D-ID, Groq keys)
load_dotenv(override=True)

# Startup verification
print("--- STARTUP: ENVIRONMENT CHECK ---")
print(f"GROQ_API_KEY: {'OK' if os.environ.get('GROQ_API_KEY') else 'MISSING'}")
print(f"DID_API_KEY: {'OK' if os.environ.get('DID_API_KEY') else 'MISSING'}")
print(f"ELEVEN_LABS_API_KEY: {'OK' if os.environ.get('ELEVEN_LABS_API_KEY') else 'MISSING'}")
print(f"DID_SOURCE_URL: {os.environ.get('DID_SOURCE_URL', 'MISSING')}")
print("----------------------------------")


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


app = FastAPI(title="AVA AI Backend", version="0.1.0")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
	from bridge_bo2 import router as bo2_router
except ImportError:
	from .bridge_bo2 import router as bo2_router

app.include_router(bo2_router)

# Initialize singletons
engine = None
ava = None

try:
	from rag.query.query_bo3_medical import get_engine, VoiceAssistant, generate_results_pdf, generate_prescription_pdf
	engine = get_engine()
	ava = VoiceAssistant()
	print("[INIT] Engine and Voice Assistant initialized successfully.")
except ImportError as e:
	print(f"[INIT] BO3 modules not available, running in BO5-only mode: {e}")
except Exception as e:
	print(f"[INIT ERROR] Failed to initialize engine or ava: {e}")


@app.get("/health")
def health() -> dict[str, str]:
	return {"status": "ok"}


@app.post("/api/bo5/analyze")
def bo5_analyze(payload: BO5AnalyzeRequest) -> dict[str, Any]:
	try:
		from rag.query.query_bo5_medical import analyze_conversation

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
		print(error_detail)
		raise HTTPException(status_code=500, detail=str(exc)) from exc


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
		error_detail = f"PDF generation failed: {str(exc)}\n{traceback.format_exc()}"
		logger.error(error_detail)
		print(error_detail)
		raise HTTPException(status_code=500, detail=str(exc)) from exc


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
		error_detail = f"Save to CRM failed: {str(exc)}\n{traceback.format_exc()}"
		logger.error(error_detail)
		print(error_detail)
		raise HTTPException(status_code=500, detail=str(exc)) from exc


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


# ==================== CORE ENDPOINTS ====================

@app.get("/api/status")
def status():
	"""Check API and module status."""
	return {
		"status": "running",
		"engine_initialized": engine is not None,
		"ava_initialized": ava is not None,
		"groq_key": "OK" if os.environ.get("GROQ_API_KEY") else "MISSING",
		"did_key": "OK" if os.environ.get("DID_API_KEY") else "MISSING",
		"eleven_key": "OK" if os.environ.get("ELEVEN_LABS_API_KEY") else "MISSING",
	}


@app.post("/api/test-search")
def test_search(query: str = "pregnancy products"):
	"""Test search functionality directly."""
	if not engine:
		return {"error": "Engine not initialized", "status": "BO5-only mode"}
	try:
		results = engine.recommend(
			query=query,
			role="pharmacist",
			filters={},
			lang="en"
		)
		return {
			"query": query,
			"results_count": len(results) if results else 0,
			"results": results[:3] if results else []
		}
	except Exception as e:
		return {"error": str(e), "query": query}


@app.get("/health")
def health() -> dict[str, str]:
	return {"status": "ok"}


@app.get("/api/voice/greet")
def get_greeting(lang: str = "en"):
	"""Get greeting message with optional audio."""
	if not ava:
		raise HTTPException(status_code=503, detail="Voice Assistant not initialized")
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
		return {"text": msg, "audio_base64": None, "error": str(e)}


@app.get("/api/stats")
def get_stats():
	"""Get global statistics."""
	if engine:
		try:
			return engine.get_stats()
		except Exception as e:
			raise HTTPException(status_code=500, detail=str(e))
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
		reco_path = os.path.join(os.path.dirname(__file__), "daily_reco.json")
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
				print(f"[RECO ERROR] {e}")
				return {"message": "No daily recommendation available yet.", "status": "pending"}
	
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


@app.post("/api/search")
def search_products(req: Request, payload: SearchRequest):
	"""Search for products with lazy engine initialization and proper error handling."""
	# Try to get engine/ava from app.state first
	engine_obj = getattr(req.app.state, "engine", None)
	ava_obj = getattr(req.app.state, "ava", None)

	# Fall back to global variables
	if not engine_obj:
		engine_obj = globals().get("engine")
	if not ava_obj:
		ava_obj = globals().get("ava")

	# If still missing, attempt lazy init
	if not engine_obj or not ava_obj:
		print("[SEARCH] engine available: False (attempting lazy init)")
		if not ensure_engine():
			print("[SEARCH] lazy init failed — engine unavailable")
			return {"success": False, "matches": [], "message": "Engine not initialized"}
		# After lazy init, get from globals
		engine_obj = globals().get("engine")
		ava_obj = globals().get("ava")
		# Also update app.state for next time
		try:
			req.app.state.engine = engine_obj
			req.app.state.ava = ava_obj
		except Exception:
			pass

	print(f"[SEARCH] engine available: {bool(engine_obj)}")
	try:
		if not engine_obj or not ava_obj:
			raise RuntimeError("Engine initialization failed")

		print(f"[INIT] engine object id: {id(engine_obj)}")

		# Build filters defensively
		filters = {
			"budget_max": getattr(payload, "budget", None) or None,
			"form": getattr(payload, "form", None) or None,
			"population": getattr(payload, "target", None) or None,
			"min_rating": getattr(payload, "rating", None) or None,
		}

		# Call recommendation engine
		results = engine_obj.recommend(
			query=getattr(payload, "query", "") or "",
			role=getattr(payload, "role", "pharmacist"),
			filters=filters,
			lang=getattr(payload, "language", "en"),
		)

		# Apply mode limits safely
		try:
			results = ava_obj.limit_by_mode(results, getattr(payload, "mode", "normal"))
		except Exception as limit_err:
			print(f"[WARN] limit_by_mode failed: {limit_err}")
			pass

		if not results:
			return {
				"success": True,
				"matches": [],
				"message": "No matches found. Try another keyword or remove filters.",
			}

		return {"success": True, "matches": results}

	except Exception as e:
		print(f"[SEARCH ERROR] {e}")
		traceback.print_exc()
		return {"success": False, "matches": [], "error": str(e)}



@app.post("/api/text/process")
def process_text(request: TextProcessRequest):
	"""Process text input."""
	if not engine or not ava:
		raise HTTPException(status_code=503, detail="Engine not initialized")
	
	try:
		import re
		import base64
		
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
			'form': clinical_concepts.get('form_preference'),
			'population': clinical_concepts.get('population'),
			'mode': clinical_concepts.get('mode'),
			'role': clinical_concepts.get('role')
		}
		clinical_error = clinical_concepts.get('clinical_error')
		
		current_mode = extracted_params.get('mode') or mode or "normal"
		if "flash" in transcribed_lower: current_mode = "flash"
		elif "urgent" in transcribed_lower or "urgency" in transcribed_lower: current_mode = "urgent"

		# Search intent vs Follow-up detection
		follow_up_keywords = {
			"en": ["which", "best", "price", "under", "dinar", "composition", "how to", "posology", "dosage", "dose", "side effect", "why", "detail", "more", "about", "this one", "this product", "first", "second", "third", "mode", "filter", "cheap"],
			"fr": ["lequel", "meilleur", "prix", "moins de", "dinar", "composition", "comment", "posologie", "postologie", "dose", "dosage", "pourquoi", "détail", "plus", "sur", "celui", "ce produit", "premier", "deuxième", "mode", "filtre", "moins cher", "effets secondaires", "contre-indication"],
			"ar": ["أيها", "أفضل", "سعر", "أقل", "دينار", "مكونات", "كيف", "لماذا", "تفاصيل", "أكثر", "عن", "هذا", "المنتج", "الأول", "الثاني", "وضع", "أرخص", "جرعة", "أعراض", "موانع"]
		}
		kw_lang = detected_lang if detected_lang in follow_up_keywords else "en"
		definitely_follow_up = len(prev_results) > 0 and any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in follow_up_keywords[kw_lang])

		search_keywords = {
			"en": ["find", "product", "recommend", "need", "pain", "symptom", "problem", "medicine", "for"],
			"fr": ["cherche", "produit", "recommande", "besoin", "douleur", "symptôme", "pour"],
			"ar": ["أبحث", "منتج", "أحتاج", "ألم", "عرض", "مرض", "لـ"]
		}
		
		kw_lang_search = detected_lang if detected_lang in search_keywords else "en"
		is_new_search = not definitely_follow_up and any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in search_keywords[kw_lang_search])
		
		# Fallback: if we have NO previous results, always try a new search
		if not prev_results:
			is_new_search = True
		
		target_ui_lang = detected_lang if detected_lang in ['ar', 'fr', 'en'] else ui_filters.get('language', 'en')

		results = []
		if is_new_search:
			_noise = r'\b(patient|has|a|severe|flash|urgent|normal|mode|doctor|médecin)\b'
			search_query = re.sub(_noise, '', transcribed_text, flags=re.I).strip()
			search_query = search_query or transcribed_text
			
			results = engine.recommend(
				query=search_query,
				role=detected_role.lower(),
				filters={'budget_max': extracted_params.get('budget')},
				lang=target_ui_lang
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
	"""Process voice input."""
	try:
		import re
		import base64
		
		conversation_history = json.loads(history)
		ui_filters = json.loads(filters)
		prev_results = json.loads(current_results)
	except:
		conversation_history = []
		ui_filters = {}
		prev_results = []

	try:
		audio_bytes = audio.file.read()
		
		# Fallback transcription if ava not available
		if ava:
			transcribed_text, detected_lang = ava.speech_to_text(audio_bytes)
		else:
			print("[VOICE] AVA not initialized, returning error")
			raise HTTPException(status_code=503, detail="Voice assistant not initialized. BO3 modules may be missing.")
		
		if not transcribed_text:
			fallback_msg = "Je n'ai pas pu vous entendre. Pourriez-vous répéter ?" if detected_lang == 'fr' else "I couldn't hear you. Could you repeat?"
			tts_audio = ava.text_to_speech(fallback_msg, detected_lang) if ava else b""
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

		print(f"[VOICE] Transcribed: {transcribed_text}")
		transcribed_lower = transcribed_text.lower()
		detected_role = ava.detect_role_from_input(transcribed_text) if ava else role
		detected_role = detected_role or role
		
		# Clinical detection
		if engine:
			try:
				clinical_concepts = engine.detector.detect_medical_concepts(transcribed_text, detected_lang)
				extracted_params = {
					'budget': clinical_concepts.get('budget'),
					'form': clinical_concepts.get('form_preference'),
					'population': clinical_concepts.get('population'),
					'mode': clinical_concepts.get('mode'),
					'role': clinical_concepts.get('role')
				}
				clinical_error = clinical_concepts.get('clinical_error')
			except Exception as e:
				print(f"[VOICE] Clinical detection failed: {e}")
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
			"en": ["find", "product", "recommend", "need", "pain", "symptom", "problem", "medicine", "pregnancy", "pregnant"],
			"fr": ["cherche", "produit", "recommande", "besoin", "douleur", "symptôme", "enceinte", "grossesse"],
			"ar": ["أبحث", "منتج", "أحتاج", "ألم", "عرض", "مرض", "حامل"]
		}
		
		kw_lang = detected_lang if detected_lang in search_keywords else "en"
		is_new_search = any(re.search(rf"\b{re.escape(kw)}\b", transcribed_lower, re.I) for kw in search_keywords[kw_lang])
		
		target_ui_lang = detected_lang if detected_lang in ['ar', 'fr', 'en'] else ui_filters.get('language', 'en')

		results = []
		if is_new_search and engine:
			try:
				_noise = r'\b(patient|has|a|severe|flash|urgent|normal|mode|doctor|médecin)\b'
				search_query = re.sub(_noise, '', transcribed_text, flags=re.I).strip()
				search_query = search_query or transcribed_text
				
				print(f"[VOICE] Executing search: '{search_query}' with role={detected_role}")
				results = engine.recommend(
					query=search_query,
					role=detected_role.lower(),
					filters={'budget_max': extracted_params.get('budget')},
					lang=target_ui_lang
				)
				print(f"[VOICE] Found {len(results) if results else 0} products")
			except Exception as e:
				print(f"[VOICE] Search failed: {e}")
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
				print(f"[VOICE] LLM response generation failed: {e}")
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
				print(f"[VOICE] TTS failed: {e}")
		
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
		print(f"[VOICE ERROR] {e}")
		raise HTTPException(status_code=500, detail=f"Voice processing error: {str(e)}")


@app.post("/api/feedback")
def submit_feedback(request: FeedbackRequest):
	"""Submit feedback on a product."""
	if engine:
		try:
			engine.add_feedback(request.product_name, request.is_helpful)
			return {"status": "Feedback received"}
		except Exception as e:
			raise HTTPException(status_code=500, detail=str(e))
	return {"status": "Feedback received"}


@app.post("/api/translate")
def translate_text(request: TranslateRequest):
	"""Translate text."""
	if ava:
		try:
			translated = ava.translate(request.text, request.target_lang)
			return {"translated_text": translated}
		except Exception as e:
			raise HTTPException(status_code=500, detail=str(e))
	return {"original": request.text, "translated": request.text, "language": request.target_lang}


@app.post("/api/export/csv")
def export_csv(request: Dict[str, Any]):
	"""Export results as CSV."""
	results = request.get("results", [])
	if not results:
		raise HTTPException(status_code=400, detail="No results provided")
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
	except Exception as e:
		raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/export/json")
def export_json(request: Dict[str, Any]):
	"""Export results as JSON."""
	results = request.get("results", [])
	if not results:
		raise HTTPException(status_code=400, detail="No results provided")
	try:
		json_data = json.dumps(results, ensure_ascii=False, indent=2)
		return Response(
			content=json_data,
			media_type="application/json",
			headers={"Content-Disposition": "attachment; filename=avatar_results.json"}
		)
	except Exception as e:
		raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/export/pdf")
def export_pdf(request: Dict[str, Any]):
	"""Export results as PDF."""
	results = request.get("results", [])
	lang = request.get("lang", "fr")
	if not results:
		raise HTTPException(status_code=400, detail="No results provided")
	try:
		if not ava:
			raise HTTPException(status_code=503, detail="PDF generation not available")
		pdf_buffer = generate_results_pdf(results, lang=lang)
		return Response(
			content=pdf_buffer.getvalue(),
			media_type="application/pdf",
			headers={"Content-Disposition": f"attachment; filename=avatar_results_{lang}.pdf"}
		)
	except HTTPException:
		raise
	except Exception as e:
		raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/export-prescription")
def export_prescription(request: Dict):
	"""Export prescription."""
	try:
		product = request.get('product')
		lang = request.get('lang', 'fr')
		if not product:
			raise HTTPException(status_code=400, detail="Product data missing")
		
		if not ava:
			raise HTTPException(status_code=503, detail="Prescription generation not available")
		
		pdf_buffer = generate_prescription_pdf(product, lang=lang)
		return StreamingResponse(
			pdf_buffer,
			media_type="application/pdf",
			headers={"Content-Disposition": f"attachment; filename=ordonnance_{lang}.pdf"}
		)
	except HTTPException:
		raise
	except Exception as e:
		raise HTTPException(status_code=500, detail=str(e))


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


@app.post("/api/did/talk")
async def did_talk(request: Dict[str, Any]):
	"""Generate talking avatar video using D-ID API."""
	import httpx
	import asyncio
	import base64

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
			print(f"[D-ID] Create ({create_res.status_code}): {create_res.text[:300]}")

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
			print(f"[D-ID] Level 1: ElevenLabs premade voice ({lang})")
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
		raise HTTPException(status_code=503, detail=f"Video proxy error: {e}")

