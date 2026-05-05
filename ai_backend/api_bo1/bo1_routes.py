from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response, StreamingResponse

import httpx

from ai_backend.api_bo1.schemas import (
    AvatarTalkRequest,
    AvatarTalkResponse,
    ProgressionStateResponse,
    ProgressionUpdateRequest,
    ProgressionUpdateResponse,
    SimulationEvaluateRequest,
    SimulationEvaluateResponse,
    SimulationMessageRequest,
    SimulationMessageResponse,
    SimulationStartRequest,
    SimulationStartResponse,
    SimulationVoiceResponse,
    TrainingFlashcardsRequest,
    TrainingMicroSimRequest,
    TrainingMicroSimEvaluateRequest,
    TrainingMicroSimEvaluateResponse,
    TrainingMicroSimResponse,
    TrainingQuizRequest,
)
from ai_backend.api_bo1.services.avatar_service import AvatarError, create_avatar_talk, get_avatar_talk_status
from ai_backend.api_bo1.services.bo1_service import (
    evaluate_micro_sim,
    evaluate_session,
    generate_flashcards,
    generate_pdf_report,
    generate_quiz,
    get_progression,
    run_micro_sim,
    send_text_message,
    send_voice_message,
    start_simulation,
    update_progression,
)

router = APIRouter(prefix="/bo1", tags=["bo1"])
logger = logging.getLogger("ava.bo1")


@router.post("/avatar/talk", response_model=AvatarTalkResponse)
async def avatar_talk(payload: AvatarTalkRequest):
    try:
        result = await create_avatar_talk(payload.text, payload.language)
        return {
            "talk_id": result.get("talk_id"),
            "video_url": result.get("video_url"),
            "status": result.get("status") or "done",
        }
    except AvatarError as e:
        # Do not break simulation: surface a clean message.
        raise HTTPException(status_code=getattr(e, "status_code", None) or 504, detail=str(e))
    except Exception as e:
        logger.exception("avatar talk failed")
        raise HTTPException(status_code=500, detail="Avatar generation failed")


@router.get("/avatar/talk/{talk_id}", response_model=AvatarTalkResponse)
async def avatar_talk_status(talk_id: str):
    try:
        result = await get_avatar_talk_status(talk_id)
        return {
            "talk_id": result.get("talk_id"),
            "video_url": result.get("video_url") or "",
            "status": result.get("status") or "processing",
        }
    except AvatarError as e:
        raise HTTPException(status_code=getattr(e, "status_code", None) or 504, detail=str(e))
    except Exception:
        logger.exception("avatar status failed")
        raise HTTPException(status_code=500, detail="Avatar status lookup failed")


@router.get("/avatar/video-proxy")
async def avatar_video_proxy(request: Request, url: str):
    if not url or not isinstance(url, str):
        raise HTTPException(status_code=400, detail="Missing video URL")

    # Pass-through Range header for smooth video playback.
    range_header = request.headers.get("range")
    upstream_headers = {}
    if range_header:
        upstream_headers["range"] = range_header

    client = httpx.AsyncClient(timeout=httpx.Timeout(30.0), follow_redirects=True)
    try:
        req = client.build_request("GET", url, headers=upstream_headers)
        upstream = await client.send(req, stream=True)
    except Exception:
        await client.aclose()
        raise HTTPException(status_code=502, detail="Failed to fetch video")

    if upstream.status_code >= 400:
        status = upstream.status_code
        await upstream.aclose()
        await client.aclose()
        raise HTTPException(status_code=status, detail=f"Failed to fetch video: {status}")

    content_type = upstream.headers.get("content-type") or "video/mp4"
    content_length = upstream.headers.get("content-length")
    content_range = upstream.headers.get("content-range")

    headers = {
        "Access-Control-Allow-Origin": "*",
        "Content-Type": content_type,
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=86400",
    }
    if content_length:
        headers["Content-Length"] = content_length
    if content_range:
        headers["Content-Range"] = content_range

    status_code = upstream.status_code

    async def _iter_bytes():
        try:
            async for chunk in upstream.aiter_bytes():
                yield chunk
        finally:
            try:
                await upstream.aclose()
            finally:
                await client.aclose()

    return StreamingResponse(_iter_bytes(), status_code=status_code, headers=headers, media_type=content_type)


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


@router.post("/simulation/start", response_model=SimulationStartResponse)
def simulation_start(payload: SimulationStartRequest):
    try:
        cfg = payload.config.model_dump() if hasattr(payload.config, "model_dump") else payload.config.dict()
        session_id, session = start_simulation(
            config=cfg,
            interaction_mode=payload.interaction_mode,
        )
        return {
            "session_id": session_id,
            "simulation_active": session.simulation_active,
            "config": payload.config,
            "context_loaded": bool(session.context),
        }
    except Exception as e:
        logger.exception("start failed")
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/simulation/message", response_model=SimulationMessageResponse)
def simulation_message(payload: SimulationMessageRequest):
    try:
        session = send_text_message(
            session_id=payload.session_id,
            text=payload.text,
            groq_api_key=payload.groq_api_key,
        )
        return {
            "session_id": payload.session_id,
            "assistant_text": session.messages[-1]["content"],
            "messages": session.messages,
        }
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("message failed")
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/simulation/voice", response_model=SimulationVoiceResponse)
def simulation_voice(
    session_id: str = Form(...),
    file: UploadFile = File(...),
    groq_api_key: Optional[str] = Form(default=None),
    elevenlabs_api_key: Optional[str] = Form(default=None),
    enable_tts: bool = Form(default=True),
):
    try:
        audio_bytes = file.file.read()
        result = send_voice_message(
            session_id=session_id,
            audio_bytes=audio_bytes,
            filename=file.filename or "recording.wav",
            groq_api_key=groq_api_key,
            elevenlabs_api_key=elevenlabs_api_key,
            enable_tts=enable_tts,
        )
        session = result["session"]
        return {
            "session_id": session_id,
            "transcription": result["transcription"],
            "assistant_text": result["assistant_text"],
            "audio_mp3_base64": result["audio_mp3_base64"],
            "voice_analysis": result["voice_analysis"],
            "messages": session.messages,
            "vocal_messages": session.vocal_messages,
        }
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("voice failed")
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/simulation/evaluate", response_model=SimulationEvaluateResponse)
def simulation_evaluate(payload: SimulationEvaluateRequest):
    try:
        result = evaluate_session(
            session_id=payload.session_id,
            groq_api_key=payload.groq_api_key,
            user_id=payload.user_id,
        )
        return {
            "session_id": payload.session_id,
            "score_data": result["score"],
            "coach_feedback": result["coach_feedback"],
            "recommendations": result["recommendations"],
            "progression": result.get("progression"),
        }
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("evaluate failed")
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/report/pdf")
def report_pdf(session_id: str = Form(...)):
    try:
        pdf_bytes = generate_pdf_report(session_id=session_id)
        return Response(content=pdf_bytes, media_type="application/pdf")
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("pdf failed")
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


# ── Training ───────────────────────────────────────────────────────────────

@router.post("/training/quiz")
def training_quiz(payload: TrainingQuizRequest):
    try:
        return generate_quiz(
            quiz_type="produit",
            n=payload.n,
            groq_api_key=payload.groq_api_key,
            topic=payload.topic,
            product=payload.product,
            generation=payload.generation,
        )
    except Exception as e:
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/training/situational-quiz")
def training_situational_quiz(payload: TrainingQuizRequest):
    try:
        return generate_quiz(
            quiz_type="situationnel",
            n=payload.n,
            groq_api_key=payload.groq_api_key,
            topic=payload.topic,
            product=payload.product,
            generation=payload.generation,
        )
    except Exception as e:
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/training/flashcards")
def training_flashcards(payload: TrainingFlashcardsRequest):
    try:
        return generate_flashcards(
            topic=payload.topic.lower(),
            product=payload.product,
            n=payload.n,
            generation=payload.generation,
            groq_api_key=payload.groq_api_key,
        )
    except Exception as e:
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/training/micro-simulation", response_model=TrainingMicroSimResponse)
def training_micro_sim(payload: TrainingMicroSimRequest):
    try:
        messages = [m.model_dump() if hasattr(m, "model_dump") else m.dict() for m in payload.messages]
        out = run_micro_sim(
            mode=payload.mode,
            product=payload.product,
            difficulty=payload.difficulty,
            groq_api_key=payload.groq_api_key,
            messages=messages,
            user_text=payload.user_text,
        )
        return {"messages": out}
    except Exception as e:
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/training/recommendations")
def training_recommendations(payload: dict):
    """Return get_recommendations(score_data) output.

    Body shape:
      {"score_data": {...}, "max_recs": 3}
    """
    try:
        from ai_backend.training.recommendations import get_recommendations

        score_data = payload.get("score_data")
        max_recs = payload.get("max_recs", 3)
        if not isinstance(score_data, dict):
            raise ValueError("score_data dict requis")
        return get_recommendations(score_data, max_recs=max_recs) or []
    except Exception as e:
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


# ── Progression ─────────────────────────────────────────────────────────────

@router.get("/progression/{user_id}", response_model=ProgressionStateResponse)
def progression_get(user_id: str):
    try:
        state, summary = get_progression(user_id=user_id)
        return {"user_id": user_id, "state": state, "summary": summary}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/progression/update", response_model=ProgressionUpdateResponse)
def progression_update(payload: ProgressionUpdateRequest):
    try:
        state, summary = update_progression(
            user_id=payload.user_id,
            event=payload.event,
            score=payload.score,
            scores=payload.scores,
            mode=payload.mode,
            meta=payload.meta,
        )
        return {"user_id": payload.user_id, "state": state, "summary": summary}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
# Ajouter après les endpoints existants

@router.get("/progression/{user_id}/history")
def progression_history(user_id: str):
    """Retourne l'historique des compétences pour le graphique."""
    try:
        from ai_backend.training.gamification import get_competence_trend
        
        state, _ = get_progression(user_id=user_id)
        competences = {}
        for comp in ["ouverture_permission", "gestion_objections", "argumentation", 
                     "closing_engagement", "sondage", "preuves"]:
            competences[comp] = get_competence_trend(state, comp)
        return {"user_id": user_id, "competences": competences}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/training/micro-simulation/start")
def micro_sim_start(payload: TrainingMicroSimRequest):
    """Démarre une micro-simulation - retourne le premier message du médecin."""
    try:
        # Utiliser la logique IA existante (mêmes modèles, fallback, gestion clé env, etc.)
        out = run_micro_sim(
            mode=payload.mode,
            product=payload.product,
            difficulty=payload.difficulty,
            groq_api_key=payload.groq_api_key,
            messages=[],
            user_text="",
        )

        first_message = ""
        if out:
            last = out[-1]
            if isinstance(last, dict):
                first_message = str(last.get("content") or "")

        return {
            "mode": payload.mode,
            "product": payload.product,
            "difficulty": payload.difficulty,
            "first_message": first_message,
            # Le frontend actuel n'utilise pas ce champ au démarrage; on le garde pour compat.
            "messages": [],
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/training/micro-simulation/evaluate", response_model=TrainingMicroSimEvaluateResponse)
def micro_sim_evaluate(payload: TrainingMicroSimEvaluateRequest):
    """Termine une micro-simulation et renvoie le score sur le critère focus du mode."""
    try:
        messages = [m.model_dump() if hasattr(m, "model_dump") else m.dict() for m in payload.messages]
        out = evaluate_micro_sim(
            mode=payload.mode,
            difficulty=payload.difficulty,
            groq_api_key=payload.groq_api_key,
            messages=messages,
            first_message=payload.first_message,
        )
        return out
    except Exception as e:
        if _is_rate_limit_error(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
