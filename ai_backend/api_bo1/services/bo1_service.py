from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from groq import Groq

from dotenv import load_dotenv

# Ensure we always load the correct .env regardless of CWD.
_REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)

from ai_backend.rag.query.query_bo1_medical import retrieve
from ai_backend.prompts.system_prompts import get_doctor_system_prompt
from ai_backend.scoring.scorer import score_visit, get_coach_advice
from ai_backend.scoring.pdf_report import generate_session_report

from ai_backend.training.recommendations import get_recommendations
from ai_backend.training.quiz_generator import get_product_quiz, get_situational_quiz
from ai_backend.training.flashcards import get_flashcards
from ai_backend.training.micro_sim import MICROSIM_MODES, get_microsim_prompt
from ai_backend.training.gamification import default_state, update_progress, get_summary
from ai_backend.training.ai_generator import (
    generate_flashcards as ai_gen_flashcards,
    generate_quiz as ai_gen_quiz,
)

from ai_backend.audio.stt_bo1 import transcribe_bytes
from ai_backend.audio.voice_analysis_bo1 import analyze_voice
from ai_backend.audio.tts_bo1 import (
    text_to_speech_bytes,
    get_voice_for_style,
    is_tts_available,
    get_tts_engine,
)

logger = logging.getLogger("ava.bo1")


def _dedup_window_sec() -> float:
    try:
        return float(os.getenv("AVA_DEDUP_WINDOW_SEC") or "2.5")
    except Exception:
        return 2.5


def _voice_min_words() -> int:
    try:
        return int(os.getenv("AVA_VOICE_MIN_WORDS") or "3")
    except Exception:
        return 3


def _is_low_value_utterance(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t:
        return True
    # Remove trivial punctuation
    t = "".join(ch for ch in t if ch.isalnum() or ch.isspace()).strip()
    if not t:
        return True

    # Very short utterances are often STT artifacts when the recording is clipped.
    if len(t) <= 4:
        return True

    common = {
        "merci",
        "thank you",
        "thanks",
        "ok",
        "okay",
        "oui",
        "non",
        "bonjour",
        "salut",
    }
    if t in common:
        return True

    # Word-count threshold (configurable)
    words = [w for w in t.split() if w]
    return len(words) < _voice_min_words()


def _resolve_groq_api_key(provided: Optional[str]) -> str:
    # Allow hot-swapping the key during dev without restarting the API.
    # Also ensure .env overrides any previously set OS env vars.
    load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)
    key = (provided or os.getenv("GROQ_API_KEY", "")).strip()
    if not key:
        raise ValueError("Clé API Groq absente (fournir groq_api_key ou définir GROQ_API_KEY).")
    return key


def _get_groq_api_key_optional(provided: Optional[str]) -> str:
    """Returns Groq key from provided/env, or empty string if none.

    Used by endpoints that can fall back to non-LLM generators.
    """
    load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)
    return (provided or os.getenv("GROQ_API_KEY", "")).strip()


def _is_rate_limit_error(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    if status == 429:
        return True
    msg = str(exc)
    return (
        "Rate limit reached" in msg
        or "rate_limit_exceeded" in msg
        or "Error code: 429" in msg
        or "tokens per day" in msg
        or "TPD" in msg
    )


def _get_groq_chat_model() -> str:
    return (os.getenv("GROQ_CHAT_MODEL") or "llama-3.3-70b-versatile").strip()


def _get_groq_chat_fallback_model() -> str:
    return (os.getenv("GROQ_CHAT_MODEL_FALLBACK") or "").strip()


def _get_groq_chat_max_tokens() -> int:
    try:
        return int(os.getenv("GROQ_CHAT_MAX_TOKENS") or "400")
    except Exception:
        return 400


def _b64encode(data: Optional[bytes]) -> Optional[str]:
    if not data:
        return None
    return base64.b64encode(data).decode("utf-8")


@dataclass
class BO1Session:
    session_id: str
    created_at: float = field(default_factory=lambda: time.time())
    simulation_active: bool = True
    session_language: str = "fr"
    interaction_mode: str = "text"  # text|voice

    config: Dict[str, Any] = field(default_factory=dict)
    context: str = ""

    messages: List[Dict[str, str]] = field(default_factory=list)  # scoring source of truth

    # Voice-mode display helpers
    vocal_messages: List[Dict[str, Any]] = field(default_factory=list)
    voice_analyses: List[Dict[str, Any]] = field(default_factory=list)

    # Evaluation artifacts
    score_data: Optional[Dict[str, Any]] = None
    coach_feedback: Optional[str] = None

    visit_number: int = 1

    # Anti-duplicate request guards (best-effort)
    _last_text_hash: Optional[str] = None
    _last_text_at: float = 0.0

    _last_audio_hash: Optional[str] = None
    _last_audio_at: float = 0.0
    _last_voice_result: Optional[Dict[str, Any]] = None


class _SessionStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._sessions: Dict[str, BO1Session] = {}

    def create(self, session: BO1Session) -> BO1Session:
        with self._lock:
            self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> BO1Session:
        with self._lock:
            session = self._sessions.get(session_id)
        if not session:
            raise KeyError(f"Unknown session_id: {session_id}")
        return session

    def update(self, session: BO1Session) -> None:
        with self._lock:
            self._sessions[session.session_id] = session


_SESSIONS = _SessionStore()


class _ProgressionStore:
    def __init__(self, file_path: Path):
        self._lock = threading.Lock()
        self._file_path = file_path
        self._states: Dict[str, Dict[str, Any]] = {}

    def load(self) -> None:
        with self._lock:
            if not self._file_path.exists():
                self._states = {}
                return
            try:
                self._states = json.loads(self._file_path.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning("Failed to load progression store: %s", e)
                self._states = {}

    def save(self) -> None:
        with self._lock:
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            self._file_path.write_text(json.dumps(self._states, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_state(self, user_id: str) -> Dict[str, Any]:
        with self._lock:
            state = self._states.get(user_id)
            if not state:
                state = default_state()
                self._states[user_id] = state
        return state

    def set_state(self, user_id: str, state: Dict[str, Any]) -> None:
        with self._lock:
            self._states[user_id] = state


_PROGRESS = _ProgressionStore(Path(__file__).resolve().parents[1] / "data" / "progression_store.json")


def init_progression_store() -> None:
    _PROGRESS.load()


def _run_llm_pipeline(session: BO1Session, user_text: str, groq_api_key: str) -> str:
    """Matches Streamlit _run_llm_pipeline: append user message, build system prompt, call Groq, append assistant."""
    session.messages.append({"role": "user", "content": user_text})

    cfg = session.config
    language = session.session_language

    system_prompt = get_doctor_system_prompt(
        doctor_profile=f"{cfg.get('doctor_name', 'Trabelsi')}, {cfg.get('doctor_specialty', 'MG')}",
        doctor_style=cfg.get("doctor_style", "Analysant"),
        difficulty=cfg.get("difficulty", "Junior"),
        context=session.context,
        visit_format=cfg.get("visit_format", "Standard (2-4 min)"),
        doctor_specialty=cfg.get("doctor_specialty", "Médecin Généraliste (MG)"),
        language=language,
    )

    client = Groq(api_key=groq_api_key)
    model = _get_groq_chat_model()
    fallback_model = _get_groq_chat_fallback_model()
    max_tokens = _get_groq_chat_max_tokens()

    try:
        response = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system_prompt},
                *session.messages,
            ],
        )
    except Exception as e:
        if fallback_model and _is_rate_limit_error(e) and fallback_model != model:
            logger.warning("Groq rate limit on %s; retrying with fallback model %s", model, fallback_model)
            response = client.chat.completions.create(
                model=fallback_model,
                max_tokens=min(max_tokens, 300),
                messages=[
                    {"role": "system", "content": system_prompt},
                    *session.messages,
                ],
            )
        else:
            raise
    assistant_msg = response.choices[0].message.content
    session.messages.append({"role": "assistant", "content": assistant_msg})
    return assistant_msg


def start_simulation(
    *,
    config: Dict[str, Any],
    interaction_mode: str = "text",
) -> Tuple[str, BO1Session]:
    """Initialize session exactly like Streamlit's "Démarrer"."""
    session_id = str(uuid.uuid4())

    product_focus = config.get("product_focus", "")
    doctor_specialty = config.get("doctor_specialty", "")

    query = f"{product_focus} {doctor_specialty} visite médicale argumentation objection".strip()
    context = retrieve(query) if query else ""

    language = config.get("language", "fr")

    session = BO1Session(
        session_id=session_id,
        simulation_active=True,
        session_language=language,
        interaction_mode=interaction_mode,
        config={
            "doctor_name": config.get("doctor_name", "Salem Trabelsi"),
            "doctor_specialty": doctor_specialty or "Médecin Généraliste (MG)",
            "doctor_style": (config.get("doctor_style", "Analysant") or "Analysant"),
            "difficulty": config.get("difficulty", "Junior"),
            "product_focus": product_focus or "Fersang",
            "visit_format": config.get("visit_format", "Standard (2-4 min)"),
            "language": language,
        },
        context=context,
        messages=[],
        vocal_messages=[],
        voice_analyses=[],
        score_data=None,
        coach_feedback=None,
        visit_number=1,
    )

    _SESSIONS.create(session)
    return session_id, session


def send_text_message(*, session_id: str, text: str, groq_api_key: Optional[str]) -> BO1Session:
    session = _SESSIONS.get(session_id)
    if not session.simulation_active:
        raise ValueError("Simulation inactive. Redémarrer une nouvelle session.")

    cleaned = (text or "").strip()
    if cleaned:
        now = time.time()
        text_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        if session._last_text_hash == text_hash and (now - (session._last_text_at or 0.0)) <= _dedup_window_sec():
            logger.info("Dedup text message for session %s", session_id)
            return session
        session._last_text_hash = text_hash
        session._last_text_at = now

    resolved_key = _resolve_groq_api_key(groq_api_key)
    _run_llm_pipeline(session, text, resolved_key)
    _SESSIONS.update(session)
    return session


def send_voice_message(
    *,
    session_id: str,
    audio_bytes: bytes,
    filename: str,
    groq_api_key: Optional[str],
    elevenlabs_api_key: Optional[str] = None,
    enable_tts: bool = True,
) -> Dict[str, Any]:
    session = _SESSIONS.get(session_id)
    if not session.simulation_active:
        raise ValueError("Simulation inactive. Redémarrer une nouvelle session.")

    # Dedup identical audio posts that can happen due to UI double-events/retries.
    now = time.time()
    if audio_bytes:
        audio_hash = hashlib.sha256(audio_bytes).hexdigest()
        if (
            session._last_audio_hash == audio_hash
            and (now - (session._last_audio_at or 0.0)) <= _dedup_window_sec()
            and session._last_voice_result is not None
        ):
            logger.info("Dedup voice upload for session %s", session_id)
            return {
                "session": session,
                **session._last_voice_result,
            }
        session._last_audio_hash = audio_hash
        session._last_audio_at = now

    resolved_key = _resolve_groq_api_key(groq_api_key)

    # STT
    transcription = transcribe_bytes(
        audio_bytes=audio_bytes,
        filename=filename or "recording.wav",
        api_key=resolved_key,
        language=session.session_language,
    )
    transcription = (transcription or "").strip()
    if not transcription:
        raise ValueError("Transcription vide.")

    # Note: We intentionally do NOT hard-fail on short transcriptions.
    # Whisper can legitimately return short utterances (e.g., greetings) and the UX should continue.
    # We keep the helper for logging/analytics only.
    if _is_low_value_utterance(transcription):
        logger.info("Low-value transcription accepted (session %s): %r", session_id, transcription)

    # Voice analysis (best-effort)
    voice_data = None
    try:
        voice_data = analyze_voice(transcript=transcription, audio_bytes=audio_bytes)
        session.voice_analyses.append(voice_data)
    except Exception as e:
        logger.info("Voice analysis failed: %s", e)

    # LLM reply
    assistant_text = _run_llm_pipeline(session, transcription, resolved_key)

    # TTS (optional)
    audio_response_bytes = None
    if enable_tts and is_tts_available(elevenlabs_api_key or None):
        session_lang = session.session_language
        el_key = elevenlabs_api_key or None
        active_engine = get_tts_engine(el_key)

        _VOICE_BY_LANG_EL = {
            "fr": None,
            "en": "EXAVITQu4vr4xnSDxMaL",
            "ar": "EXAVITQu4vr4xnSDxMaL",
        }
        _VOICE_BY_LANG_EDGE = {
            "fr": None,
            "en": "en-GB-SoniaNeural",
            "ar": "ar-SA-ZariyahNeural",
        }
        _EDGE_FALLBACK = {
            "ar": "ar-SA-ZariyahNeural",
            "en": "en-GB-SoniaNeural",
            "fr": "fr-FR-DeniseNeural",
        }

        if session_lang != "fr":
            voice = _VOICE_BY_LANG_EL[session_lang] if active_engine == "elevenlabs" else _VOICE_BY_LANG_EDGE[session_lang]
        else:
            voice = get_voice_for_style(session.config.get("doctor_style", "Analysant"), engine=active_engine)

        try:
            audio_response_bytes = text_to_speech_bytes(
                assistant_text,
                voice=voice,
                elevenlabs_api_key=el_key,
                is_ava=False,
            )
        except Exception as e_el:
            logger.info("TTS primary failed (%s). Trying edge-tts fallback.", e_el)
            try:
                edge_voice = _EDGE_FALLBACK.get(session_lang, "fr-FR-HenriNeural")
                audio_response_bytes = text_to_speech_bytes(
                    assistant_text,
                    voice=edge_voice,
                    elevenlabs_api_key=None,
                    is_ava=False,
                )
            except Exception as e_edge:
                logger.info("TTS fallback failed: %s", e_edge)

    # Store vocal display messages
    session.vocal_messages.append({"role": "user", "content": transcription})
    session.vocal_messages.append(
        {
            "role": "assistant",
            "content": assistant_text,
            "audio_mp3_base64": _b64encode(audio_response_bytes),
        }
    )

    _SESSIONS.update(session)

    result = {
        "transcription": transcription,
        "assistant_text": assistant_text,
        "audio_mp3_base64": _b64encode(audio_response_bytes),
        "voice_analysis": voice_data,
    }
    session._last_voice_result = result
    return {"session": session, **result}


def evaluate_session(*, session_id: str, groq_api_key: Optional[str], user_id: Optional[str] = None) -> Dict[str, Any]:
    session = _SESSIONS.get(session_id)
    resolved_key = _resolve_groq_api_key(groq_api_key)

    score = score_visit(
        session.messages,
        resolved_key,
        difficulty=session.config.get("difficulty", "Junior"),
        visit_format=session.config.get("visit_format", "Standard (2-4 min)"),
        language=session.session_language,
    )
    session.score_data = score

    coach = None
    recs: List[Dict[str, Any]] = []

    if "error" not in score:
        coach = get_coach_advice(score, session.messages, resolved_key, language=session.session_language)
        session.coach_feedback = coach
        recs = get_recommendations(score, max_recs=3) or []

    session.simulation_active = False
    _SESSIONS.update(session)

    progression_summary = None
    if user_id:
        state = _PROGRESS.get_state(user_id)
        if "error" not in score:
            state = update_progress(
                state,
                event="simulation_complete",
                score=score.get("score_global", 0),
                scores=score.get("scores", {}),
            )
            _PROGRESS.set_state(user_id, state)
            _PROGRESS.save()
        progression_summary = get_summary(state)

    return {
        "session": session,
        "score": score,
        "coach_feedback": coach,
        "recommendations": recs,
        "progression": progression_summary,
    }


def generate_pdf_report(*, session_id: str) -> bytes:
    session = _SESSIONS.get(session_id)
    if not session.score_data or "error" in (session.score_data or {}):
        raise ValueError("Aucun score valide disponible pour générer le PDF.")

    return generate_session_report(
        score_data=session.score_data,
        messages=session.messages,
        config=session.config,
        coach_feedback=session.coach_feedback or "",
        visit_number=session.visit_number,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Training endpoints (stateless)
# ─────────────────────────────────────────────────────────────────────────────

def generate_quiz(
    *,
    quiz_type: str,
    n: int,
    groq_api_key: Optional[str],
    topic: str = "Tous",
    product: str = "Fersang",
    generation: str = "auto",
) -> List[Dict[str, Any]]:
    """Generate quiz questions.

    - If `generation` is 'cached': returns cached quiz only (no LLM).
    - If 'new': forces a fresh RAG+IA generation (ignores cache).
    - If 'auto': uses cache if available, otherwise generates via RAG+IA if key exists.
    """
    from ai_backend.training.ai_generator import generate_quiz as ai_gen_quiz_dyn
    from ai_backend.rag.query.query_bo1_medical import retrieve

    def retriever_fn(query, collections, n_results):
        return retrieve(query, collections, n_results)

    # Map API value to ai_generator cache_mode.
    cache_mode = "use"
    if generation == "new":
        cache_mode = "refresh"
    elif generation == "cached":
        cache_mode = "only"

    # 'cached' does not require an API key.
    if generation == "cached":
        return ai_gen_quiz_dyn(
            quiz_type=quiz_type,
            topic=topic,
            product=product,
            n=n,
            api_key="__unused__",
            retriever_fn=retriever_fn,
            cache_mode=cache_mode,
        )

    resolved_key = _get_groq_api_key_optional(groq_api_key)
    if resolved_key:
        try:
            return ai_gen_quiz_dyn(
                quiz_type=quiz_type,
                topic=topic,
                product=product,
                n=n,
                api_key=resolved_key,
                retriever_fn=retriever_fn,
                cache_mode=cache_mode,
            )
        except Exception:
            pass

    if quiz_type == "produit":
        return get_product_quiz(n=n)
    if quiz_type == "situationnel":
        # Basic theme filter support in static fallback
        subtopic = (topic or "").strip().lower()
        if subtopic in {"tous", "", "general"}:
            return get_situational_quiz(n=n)
        return get_situational_quiz(n=n, subtopic_filter=subtopic)

    # fallback
    return get_product_quiz(n=n)


def generate_flashcards(
    *,
    topic: str,
    product: str = "Fersang",
    n: int = 10,
    generation: str = "auto",
    groq_api_key: Optional[str],
) -> List[Dict[str, Any]]:
    """Generate flashcards.

    - If `generation` is 'cached': returns cached flashcards only (no LLM).
    - If 'new': forces a fresh RAG+IA generation (ignores cache).
    - If 'auto': uses cache if available, otherwise generates via RAG+IA if key exists.
    """
    from ai_backend.training.ai_generator import generate_flashcards as ai_gen_flashcards
    from ai_backend.rag.query.query_bo1_medical import retrieve

    def retriever_fn(query, collections, n_results):
        return retrieve(query, collections, n_results)

    # Map API value to ai_generator cache_mode.
    cache_mode = "use"
    if generation == "new":
        cache_mode = "refresh"
    elif generation == "cached":
        cache_mode = "only"

    category = topic if topic in ["produits", "objections", "etapes", "methodes"] else "all"
    product_norm = (product or "").strip()

    # 'cached' does not require an API key.
    if generation == "cached":
        return ai_gen_flashcards(
            category=category,
            product=product_norm,
            level="Junior",
            n=n,
            api_key="__unused__",
            retriever_fn=retriever_fn,
            cache_mode=cache_mode,
        )

    resolved_key = _get_groq_api_key_optional(groq_api_key)
    if resolved_key:
        try:
            return ai_gen_flashcards(
                category=category,
                product=product_norm,
                level="Junior",
                n=n,
                api_key=resolved_key,
                retriever_fn=retriever_fn,
                cache_mode=cache_mode,
            )
        except Exception:
            pass

    # Fallback statique
    from ai_backend.training.flashcards import get_flashcards as static_flashcards

    cards = static_flashcards(
        category=category,
        topic=topic,
    )
    return (cards or [])[: max(0, int(n) or 0)]


def run_micro_sim(
    *,
    mode: str,
    product: str,
    difficulty: str,
    groq_api_key: Optional[str],
    messages: List[Dict[str, str]],
    user_text: str,
) -> List[Dict[str, str]]:
    resolved_key = _resolve_groq_api_key(groq_api_key)

    if mode not in MICROSIM_MODES:
        raise ValueError(f"Mode micro-sim inconnu: {mode}")

    if user_text:
        # Some clients send the new user turn both in `messages` and `user_text`.
        # Avoid duplicating the last user message.
        ut = user_text.strip()
        last = messages[-1] if messages else None
        last_is_same_user_turn = (
            isinstance(last, dict)
            and last.get("role") == "user"
            and str(last.get("content") or "").strip() == ut
        )
        if ut and not last_is_same_user_turn:
            messages = [*messages, {"role": "user", "content": ut}]

    system = get_microsim_prompt(mode=mode, product=product, difficulty=difficulty)
    client = Groq(api_key=resolved_key)
    model = _get_groq_chat_model()
    fallback_model = _get_groq_chat_fallback_model()

    try:
        resp = client.chat.completions.create(
            model=model,
            max_tokens=250,
            messages=[
                {"role": "system", "content": system},
                *messages,
            ],
        )
    except Exception as e:
        if fallback_model and _is_rate_limit_error(e) and fallback_model != model:
            logger.warning("Groq rate limit on %s; retrying micro-sim with fallback model %s", model, fallback_model)
            resp = client.chat.completions.create(
                model=fallback_model,
                max_tokens=200,
                messages=[
                    {"role": "system", "content": system},
                    *messages,
                ],
            )
        else:
            raise
    reply = resp.choices[0].message.content
    return [*messages, {"role": "assistant", "content": reply}]


def evaluate_micro_sim(
    *,
    mode: str,
    difficulty: str,
    groq_api_key: Optional[str],
    messages: List[Dict[str, str]],
    first_message: Optional[str] = None,
) -> Dict[str, Any]:
    """Score a micro-simulation conversation and return the focus score for the selected mode."""
    resolved_key = _resolve_groq_api_key(groq_api_key)

    if mode not in MICROSIM_MODES:
        raise ValueError(f"Mode micro-sim inconnu: {mode}")

    convo = messages
    if first_message and first_message.strip():
        convo = [{"role": "assistant", "content": first_message.strip()}, *convo]

    score = score_visit(convo, resolved_key, difficulty=difficulty)
    focus = MICROSIM_MODES.get(mode, {}).get("focus", "")
    focus_score = 0
    try:
        focus_score = score.get("scores", {}).get(focus, 0) if isinstance(score, dict) else 0
    except Exception:
        focus_score = 0

    return {"score": score, "focus": focus, "focus_score": focus_score}


# ─────────────────────────────────────────────────────────────────────────────
# Progression endpoints
# ─────────────────────────────────────────────────────────────────────────────

def get_progression(*, user_id: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    state = _PROGRESS.get_state(user_id)
    return state, get_summary(state)


def update_progression(
    *,
    user_id: str,
    event: str,
    score: Optional[float] = None,
    scores: Optional[Dict[str, Any]] = None,
    mode: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    state = _PROGRESS.get_state(user_id)
    kwargs: Dict[str, Any] = {}
    if score is not None:
        kwargs["score"] = score
    if scores is not None:
        kwargs["scores"] = scores
    if mode is not None:
        kwargs["mode"] = mode
    if meta:
        kwargs.update(meta)

    state = update_progress(state, event=event, **kwargs)
    _PROGRESS.set_state(user_id, state)
    _PROGRESS.save()
    return state, get_summary(state)
