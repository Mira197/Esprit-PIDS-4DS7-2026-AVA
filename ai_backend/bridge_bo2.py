"""
BO2 Bridge API (FastAPI router)

Purpose:
- Expose the existing BO2 simulation engine (rag.bo2.main_dynamic + llm_engine)
    over HTTP so non-Streamlit frontends (React) can reuse the same logic.
- Keep per-session state in-memory (history/profile/stage/product/etc.).

Notes:
- This module is mounted by ai_backend/app.py.
- Run the full backend with: `uvicorn app:app --host 0.0.0.0 --port 8000 --reload`
    from inside the ai_backend folder.
"""

from __future__ import annotations

import base64
import hashlib
import io
import importlib
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import sys

from dotenv import load_dotenv

load_dotenv()

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = str(_THIS_DIR.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

for _stream_name in ("stdout", "stderr"):
    _stream = getattr(sys, _stream_name, None)
    if _stream and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

try:
    from fastapi import APIRouter, HTTPException
    from pydantic import BaseModel, Field
except Exception as e:  # pragma: no cover
    raise RuntimeError(
        "FastAPI dependencies missing. Install: pip install fastapi uvicorn pydantic"
    ) from e

# ---- Optional deps (STT/TTS) -------------------------------------------------
try:
    from groq import Groq

    GROQ_STT_OK = True
except Exception:
    GROQ_STT_OK = False

try:
    _gtts_mod = importlib.import_module("gtts")
    gTTS = getattr(_gtts_mod, "gTTS")
    TTS_OK = True
except Exception:
    gTTS = None
    TTS_OK = False


# ---- BO2 engine imports ------------------------------------------------------
try:
    try:
        from rag.bo2.main_dynamic import (
            SOURCE_ICON,
            auto_detect_doctor_type_comprehensive,
            detect_language,
            detect_conversation_stage,
            detect_need,
            detect_sentiment,
            detect_specialty,
            detect_style,
            detect_time_pressure,
            detect_objection as detect_objection_backend,
            enrich_profile_from_specialty,   # 🔥 SUPPRIMÉ – ne plus appeler
            evaluate_simulation,
            generate_crm_output,
            generate_response,
            get_fallback_product,
            get_patient_segment_label,
            make_fresh_session_profile,
            retrieve_product_dynamic,
            validate_product_consistency,
        )
        from rag.bo2.llm_engine import check_groq_available, remove_duplicate_product_intro
    except ImportError:
        from ai_backend.rag.bo2.main_dynamic import (
            SOURCE_ICON,
            auto_detect_doctor_type_comprehensive,
            detect_language,
            detect_conversation_stage,
            detect_need,
            detect_sentiment,
            detect_specialty,
            detect_style,
            detect_time_pressure,
            detect_objection as detect_objection_backend,
            enrich_profile_from_specialty,   # 🔥 SUPPRIMÉ – ne plus appeler
            evaluate_simulation,
            generate_crm_output,
            generate_response,
            get_fallback_product,
            get_patient_segment_label,
            make_fresh_session_profile,
            retrieve_product_dynamic,
            validate_product_consistency,
        )
        from ai_backend.rag.bo2.llm_engine import check_groq_available, remove_duplicate_product_intro

    BACKEND_OK = True
    GROQ_LLM_AVAILABLE = check_groq_available() if callable(check_groq_available) else False
except Exception as e:
    BACKEND_OK = False
    GROQ_LLM_AVAILABLE = False
    _IMPORT_ERROR = str(e)


# =============================================================================
# Models
# =============================================================================


class SessionNewRequest(BaseModel):
    doctor_name: str = Field(default="visiteur")
    language: Optional[str] = Field(default=None, description="Optional: FR/EN/AR")


class SessionNewResponse(BaseModel):
    session_id: str
    assistant_message: Dict[str, Any]
    state: Dict[str, Any]


class ChatRequest(BaseModel):
    session_id: str
    message: str
    doctor_name: Optional[str] = None
    language: Optional[str] = Field(default=None, description="Optional: FR/EN/AR. First value locks language")
    api_key: Optional[str] = Field(default=None, description="Optional Groq API key. If omitted, uses env GROQ_API_KEY")


class ChatResponse(BaseModel):
    session_id: str
    assistant_message: Dict[str, Any]
    state: Dict[str, Any]


class ResetRequest(BaseModel):
    session_id: str


class ResetResponse(BaseModel):
    session_id: str
    ok: bool


class TTSRequest(BaseModel):
    text: str
    language: str = Field(default="FR", description="FR/EN/AR")


class TTSResponse(BaseModel):
    audio_b64: str


class STTRequest(BaseModel):
    audio_b64: str
    api_key: Optional[str] = Field(default=None, description="Groq API key for Whisper")


class STTResponse(BaseModel):
    text: str
    language: str
    method: str


# =============================================================================
# Session state
# =============================================================================


def _normalize_language_code(raw: Optional[str]) -> str:
    if not raw:
        return "FR"
    c = str(raw).strip().lower().replace("_", "-")
    if c.startswith("fr") or c in {"french", "francais", "français"}:
        return "FR"
    if c.startswith("en") or c in {"english", "anglais"}:
        return "EN"
    if c.startswith("ar") or c in {"arabic", "arabe"}:
        return "AR"
    return "FR"


def _detect_lang_stable(text: str, current: Optional[str] = None) -> str:
    if any(c in text for c in "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"):
        return "AR"
    eng = [
        "hello",
        "hi",
        "doctor",
        "patient",
        "treatment",
        "pain",
        "fever",
        "i have",
        "i need",
        "can you",
        "thank you",
        "thanks",
    ]
    if any(w in text.lower() for w in eng):
        return "EN"
    if current == "EN" and len(text.split()) <= 2:
        return "EN"
    return current or "FR"


def _fix_duplicate_product_name(text: str) -> str:
    for brand in [
        "Phytothera",
        "Vitonic",
        "Pédiakids",
        "Plantexil",
        "Oligovit",
        "FerBiotic",
        "Energivie",
    ]:
        text = re.sub(rf"\b({re.escape(brand)})\s+\1\b", r"\1", text, flags=re.IGNORECASE)
    return text


def _compute_score(history: List[Dict[str, Any]], engagement_obtained: bool, objections: List[str], product_info: Optional[Dict[str, Any]], profile: Dict[str, Any]) -> float:
    astages = {m.get("stage") for m in history if m.get("role") == "assistant"}
    score = len(astages) * 1.5
    score += 3 if engagement_obtained else 0
    score += min(2, len(objections))
    score += 2 if product_info else 0
    score += max(0, float(profile.get("sentiment_score", 0)) * 1.5)
    return round(min(10.0, max(0.0, score)), 1)


def _now_hhmm() -> str:
    return datetime.now().strftime("%H:%M")


def _parse_iso_datetime(raw_value: Any) -> datetime:
    if isinstance(raw_value, datetime):
        return raw_value

    text = str(raw_value or "").strip()
    if not text:
        return datetime.now()

    if text.endswith("Z"):
        text = text[:-1] + "+00:00"

    if "." in text:
        head, tail = text.split(".", 1)
        suffix = ""
        fraction = tail
        for marker in ("+", "-"):
            if marker in tail:
                fraction, suffix = tail.split(marker, 1)
                suffix = marker + suffix
                break
        fraction = re.sub(r"\D.*$", "", fraction)
        fraction = fraction[:6]
        text = f"{head}.{fraction}{suffix}"

    return datetime.fromisoformat(text)


@dataclass
class BO2Session:
    session_id: str
    doctor_name: str = "visiteur"
    history: List[Dict[str, Any]] = field(default_factory=list)
    profile: Dict[str, Any] = field(default_factory=dict)
    stage: str = "introduction"
    sondage_turn: int = 0
    product_info: Optional[Dict[str, Any]] = None
    objections: List[str] = field(default_factory=list)
    engagement_obtained: bool = False
    visit_finished: bool = False
    crm_data: Optional[Dict[str, Any]] = None
    lang_locked: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def snapshot(self) -> Dict[str, Any]:
        return {
            "doctor_name": self.doctor_name,
            "stage": self.stage,
            "profile": self.profile,
            "product_info": self.product_info,
            "objections": self.objections,
            "engagement_obtained": self.engagement_obtained,
            "visit_finished": self.visit_finished,
            "crm_data": self.crm_data,
            "score": _compute_score(self.history, self.engagement_obtained, self.objections, self.product_info, self.profile),
        }


_SESSIONS: Dict[str, BO2Session] = {}


def _get_session_or_404(session_id: str) -> BO2Session:
    s = _SESSIONS.get(session_id)
    if not s:
        raise HTTPException(status_code=404, detail="Unknown session_id")
    return s


# =============================================================================
# Core chat processing (ported from Streamlit BO2_reel2.py)
# =============================================================================


def _detect_obj(text: str) -> Dict[str, Any]:
    if not BACKEND_OK:
        return {"detected": False, "type": None}
    try:
        return detect_objection_backend(text)
    except Exception:
        return {"detected": False, "type": None}


def _ensure_backend_ok() -> None:
    if not BACKEND_OK:
        raise HTTPException(
            status_code=500,
            detail=f"BO2 backend import failed: {_IMPORT_ERROR}",
        )


def _assistant_msg(content: str, stage: str, source: str) -> Dict[str, Any]:
    src_icon = SOURCE_ICON.get(source, source) if isinstance(SOURCE_ICON, dict) else source
    return {
        "role": "assistant",
        "content": content,
        "stage": stage,
        "source": src_icon,
        "ts": _now_hhmm(),
    }


def _user_msg(content: str, stage: str) -> Dict[str, Any]:
    return {
        "role": "user",
        "content": content,
        "stage": stage,
        "ts": _now_hhmm(),
    }


def _start_session(doctor_name: str, language: Optional[str]) -> Tuple[BO2Session, Dict[str, Any]]:
    _ensure_backend_ok()

    session_id = uuid.uuid4().hex
    profile = make_fresh_session_profile()

    # Optional language lock at session start
    if language:
        profile["language"] = _normalize_language_code(language)

    s = BO2Session(session_id=session_id, doctor_name=doctor_name or "visiteur", profile=profile)

    # Initial assistant message (introduction)
    reply, source = generate_response(
        conversation_history=s.history,
        profile=s.profile,
        conversation_stage=s.stage,
        product_info=None,
        doctor_strategy=None,
        query=None,
        objection_type=None,
        groq_available=GROQ_LLM_AVAILABLE,
        api_key=os.getenv("GROQ_API_KEY"),
    )
    reply = _fix_duplicate_product_name(reply)
    assistant = _assistant_msg(reply, s.stage, source)
    s.history.append(assistant)

    _SESSIONS[session_id] = s
    return s, assistant


def _process_input(s: BO2Session, user_text: str, detected_lang: str, api_key: Optional[str], doctor_name: Optional[str]) -> Dict[str, Any]:
    _ensure_backend_ok()

    user_text = (user_text or "").strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Empty message")

    if doctor_name:
        s.doctor_name = doctor_name

    s.history.append(_user_msg(user_text, s.stage))

    # Lock language on first turn unless already locked
    if s.lang_locked is None:
        s.lang_locked = _normalize_language_code(detected_lang)
    s.profile["language"] = s.lang_locked

    # Mirror main_dynamic pipeline order as closely as possible
    s.profile = detect_language(user_text, s.profile)
    s.profile = auto_detect_doctor_type_comprehensive(user_text, s.profile)
    if callable(enrich_profile_from_specialty):
        s.profile = enrich_profile_from_specialty(s.profile)
    s.profile = detect_time_pressure(user_text, s.profile)
    s.profile["sentiment_score"] = detect_sentiment(user_text)
    s.profile["turn_count"] = int(s.profile.get("turn_count", 0)) + 1

    if s.profile.get("style") == "inconnu":
        if s.profile.get("detected_need") in ["stress", "fatigue", "stress chronique", "fatigue chronique"]:
            s.profile["style"] = "Facilitant"
            s.profile["soncas"] = ["Confort", "Sécurité"]

    # Engagement detection happens before stage transition in main_dynamic
    if s.stage == "conclusion" and not s.engagement_obtained:
        agreement_words = [
            "essayer",
            "test",
            "d'accord",
            "ok",
            "oui",
            "pourquoi pas",
            "allez-y",
            "yes",
            "agree",
            "alright",
            "sounds good",
            "let's try",
            "absolutely",
            "agreed",
            "نعم",
            "موافق",
            "حسناً",
            "بالتأكيد",
            "تمام",
            "صحيح",
            "حسنا",
            "اتفق",
        ]
        if any(w in user_text.lower() for w in agreement_words):
            s.engagement_obtained = True
            s.profile["engagement_count"] = int(s.profile.get("engagement_count", 0)) + 1

    # Stage advancement
    new_stage = detect_conversation_stage(s.history, s.stage, s.sondage_turn)
    if new_stage != s.stage:
        s.stage = new_stage
        if new_stage != "sondage":
            s.sondage_turn = 0
    elif s.stage == "sondage":
        s.sondage_turn += 1

    if s.profile.get("specialty") == "inconnu" and s.stage in ["sondage", "synthese", "argumentation"]:
        s.profile["specialty"] = "General Practitioner"

    # Objection detection
    objection_type: Optional[str] = None
    obj = _detect_obj(user_text)
    if obj.get("detected") and s.stage in ["argumentation", "objections"]:
        objection_type = obj.get("type")
        if objection_type:
            s.objections.append(objection_type)
        s.profile["objections_handled"] = int(s.profile.get("objections_handled", 0)) + 1
        s.stage = "objections"

    # Product retrieval (once)
    if s.stage == "argumentation" and s.product_info is None:
        need = s.profile.get("detected_need", "") or ""
        spec = s.profile.get("specialty", "") or ""
        is_adult = bool(s.profile.get("patient_is_adult", False))
        lang = s.profile.get("language", "FR")

        if lang == "AR":
            product_name, benefices = get_fallback_product(need, is_adult)
            s.product_info = {
                "found": True,
                "product": product_name,
                "benefices": benefices,
                "posologie": "selon recommandation",
            }
        else:
            pi = retrieve_product_dynamic(need, spec, s.profile)
            if not (pi and pi.get("found")):
                product_name, benefices = get_fallback_product(need, is_adult)
                pi = {
                    "found": True,
                    "product": product_name,
                    "benefices": benefices,
                    "posologie": "selon recommandation",
                }
            s.profile["detected_product"] = pi.get("product")
            s.product_info = pi

    # Pass localized product info
    lang = s.profile.get("language", "FR")
    pfl = None
    if s.stage in ["argumentation", "objections", "conclusion"] and s.product_info:
        pfl = dict(s.product_info)
        if lang == "EN":
            if isinstance(pfl.get("product"), str):
                pfl["product"] = pfl["product"].replace("Magnésium", "Magnesium").replace("Vitamine", "Vitamin")
            if isinstance(pfl.get("benefices"), str):
                pfl["benefices"] = (
                    pfl.get("benefices", "")
                    .replace("action relaxante", "relaxing action")
                    .replace("gestion du stress", "stress management")
                    .replace("bien-être", "well-being")
                )
        elif lang == "AR":
            if isinstance(pfl.get("benefices"), str):
                pfl["benefices"] = (
                    pfl.get("benefices", "")
                    .replace("action relaxante", "تأثير مريح")
                    .replace("gestion du stress", "إدارة الإجهاد")
                    .replace("bien-être", "الرفاهية")
                )

    # 🔥 FIX SUPPRIMÉ : protection qui forçait encore General Practitioner
    # if s.profile.get("patient_is_adult") and s.profile.get("specialty") == "Pediatrician":
    #     s.profile["specialty"] = "General Practitioner"

    # Resolve api key: request > env
    resolved_api_key = (api_key or "").strip() or os.getenv("GROQ_API_KEY")

    reply, source = generate_response(
        conversation_history=s.history,
        profile=s.profile,
        conversation_stage=s.stage,
        product_info=pfl,
        doctor_strategy=None,
        query=user_text,
        objection_type=objection_type,
        groq_available=GROQ_LLM_AVAILABLE,
        api_key=resolved_api_key,
    )

    # 🔥 FIX SUPPRIMÉ : override personnalisé pour stage "synthese"
    # if s.stage == "synthese" and need and segment:
    #     reply = f"Vous rencontrez donc des {segment}, ..."

    if s.stage in ["argumentation", "conclusion"] and s.product_info and s.product_info.get("product"):
        reply = validate_product_consistency(reply, s.product_info["product"], s.stage)
        reply = remove_duplicate_product_intro(reply, s.product_info["product"])

    reply = _fix_duplicate_product_name(reply)

    assistant = _assistant_msg(reply, s.stage, source)
    s.history.append(assistant)

    # Finalization
    if s.stage == "engagement_validated" and not s.visit_finished:
        ev = evaluate_simulation(s.history, s.profile, s.engagement_obtained, s.product_info)
        crm = generate_crm_output(s.doctor_name, s.profile, ev, s.objections)
        s.crm_data = crm
        s.visit_finished = True

    return assistant


# =============================================================================
# FastAPI router
# =============================================================================


router = APIRouter()


@router.get("/bo2/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "backend_ok": BACKEND_OK,
        "groq_llm_available": GROQ_LLM_AVAILABLE,
        "sessions": len(_SESSIONS),
    }


@router.post("/bo2/session/new", response_model=SessionNewResponse)
def session_new(req: SessionNewRequest) -> SessionNewResponse:
    s, assistant = _start_session(req.doctor_name, req.language)
    return SessionNewResponse(session_id=s.session_id, assistant_message=assistant, state=s.snapshot())


@router.post("/bo2/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    s = _get_session_or_404(req.session_id)

    # If frontend forces language on first turn
    if req.language and s.lang_locked is None:
        s.lang_locked = _normalize_language_code(req.language)

    detected_lang = _detect_lang_stable(req.message, s.profile.get("language", "FR"))
    assistant = _process_input(s, req.message, detected_lang, req.api_key, req.doctor_name)
    return ChatResponse(session_id=s.session_id, assistant_message=assistant, state=s.snapshot())


@router.post("/bo2/session/reset", response_model=ResetResponse)
def session_reset(req: ResetRequest) -> ResetResponse:
    if req.session_id in _SESSIONS:
        del _SESSIONS[req.session_id]
    return ResetResponse(session_id=req.session_id, ok=True)


@router.post("/bo2/tts", response_model=TTSResponse)
def tts(req: TTSRequest) -> TTSResponse:
    if not TTS_OK:
        raise HTTPException(status_code=500, detail="gTTS not installed")
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    lang = {"FR": "fr", "EN": "en", "AR": "ar"}.get(_normalize_language_code(req.language), "fr")
    buf = io.BytesIO()
    gTTS(text=text, lang=lang, slow=False).write_to_fp(buf)
    audio_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return TTSResponse(audio_b64=audio_b64)


@router.post("/bo2/stt", response_model=STTResponse)
def stt(req: STTRequest) -> STTResponse:
    if not GROQ_STT_OK:
        raise HTTPException(status_code=500, detail="groq python package not installed")

    api_key = (req.api_key or "").strip() or os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="Missing Groq API key")

    try:
        audio_bytes = base64.b64decode(req.audio_b64)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid audio_b64")

    try:
        resp = Groq(api_key=api_key).audio.transcriptions.create(
            file=("audio.wav", audio_bytes),
            model="whisper-large-v3-turbo",
            response_format="verbose_json",
        )
        text = getattr(resp, "text", "")
        lang = getattr(resp, "language", "fr")
        return STTResponse(text=str(text).strip(), language=_normalize_language_code(lang), method="Groq Whisper")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"STT error: {str(e)[:120]}")

@router.post("/bo2/calendar/profile/analyze")
def analyze_doctor_profile(payload: dict):
    try:
        from rag.bo2.calendar_engine import IntelligentCalendarEngine
    except ImportError:
        from ai_backend.rag.bo2.calendar_engine import IntelligentCalendarEngine

    engine = IntelligentCalendarEngine()
    result = engine.analyze_doctor_profile(payload.get("doctor", {}), payload.get("doctor_name", "Visiteur"))
    return result


@router.post("/bo2/calendar/schedule")
def generate_schedule(payload: dict):
    try:
        from rag.bo2.calendar_engine import IntelligentCalendarEngine
    except ImportError:
        from ai_backend.rag.bo2.calendar_engine import IntelligentCalendarEngine

    engine = IntelligentCalendarEngine()
    start_date = _parse_iso_datetime(payload.get("start_date", datetime.now().isoformat()))
    schedule = engine.generate_visit_schedule(
        doctor_data=payload.get("doctor", {}),
        start_date=start_date,
        num_weeks=payload.get("num_weeks", 12),
        doctor_name=payload.get("doctor_name", "Visiteur")
    )
    return schedule


@router.post("/bo2/calendar/ics")
def generate_ics(payload: dict):
    try:
        from rag.bo2.calendar_engine import IntelligentCalendarEngine
    except ImportError:
        from ai_backend.rag.bo2.calendar_engine import IntelligentCalendarEngine

    engine = IntelligentCalendarEngine()
    ics = engine.generate_ics_calendar(
        doctor_name=payload.get("doctor_name", "Visiteur"),
        schedule=payload.get("schedule", [])
    )
    return {"ics_content": ics}


if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI

    dev_app = FastAPI(title="AVA BO2 Bridge Dev")
    dev_app.include_router(router)
    uvicorn.run(dev_app, host="127.0.0.1", port=int(os.getenv("AI_BRIDGE_PORT", "8000")))