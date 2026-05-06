from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


LanguageCode = Literal["fr", "en", "ar"]
InteractionMode = Literal["text", "voice"]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class SimulationConfig(BaseModel):
    doctor_name: str = Field(default="Salem Trabelsi")
    doctor_specialty: str = Field(default="Médecin Généraliste (MG)")
    doctor_style: str = Field(default="Analysant")
    difficulty: str = Field(default="Junior")
    product_focus: str = Field(default="Fersang")
    visit_format: str = Field(default="Standard (2-4 min)")
    language: LanguageCode = Field(default="fr")


class SimulationStartRequest(BaseModel):
    user_id: Optional[str] = Field(default=None, description="Optional user id for progression.")
    config: SimulationConfig
    interaction_mode: InteractionMode = Field(default="text")


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class VocalMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    audio_mp3_base64: Optional[str] = None


class SimulationStartResponse(BaseModel):
    session_id: str
    simulation_active: bool
    config: SimulationConfig
    context_loaded: bool


class SimulationMessageRequest(BaseModel):
    session_id: str
    text: str
    groq_api_key: Optional[str] = Field(default=None, description="Optional; falls back to env GROQ_API_KEY.")


class SimulationMessageResponse(BaseModel):
    session_id: str
    assistant_text: str
    messages: List[ChatMessage]


class SimulationVoiceResponse(BaseModel):
    session_id: str
    transcription: str
    assistant_text: str
    audio_mp3_base64: Optional[str] = None
    voice_analysis: Optional[Dict[str, Any]] = None
    messages: List[ChatMessage]
    vocal_messages: List[VocalMessage]


class SimulationEvaluateRequest(BaseModel):
    session_id: str
    groq_api_key: Optional[str] = Field(default=None, description="Optional; falls back to env GROQ_API_KEY.")
    user_id: Optional[str] = None


class SimulationEvaluateResponse(BaseModel):
    session_id: str
    score_data: Dict[str, Any]
    coach_feedback: Optional[str] = None
    recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    progression: Optional[Dict[str, Any]] = None


class TrainingQuizRequest(BaseModel):
    n: int = Field(default=5, ge=1, le=30)
    groq_api_key: Optional[str] = None
    topic: str = Field(default="Tous", description="Thème prioritaire (ex: objections, closing, sondage, ouverture, flash, preuves, Tous).")
    product: str = Field(default="Fersang", description="Produit principal (quiz produit / mixte).")
    generation: Literal["auto", "new", "cached"] = Field(
        default="auto",
        description="auto: utilise cache si dispo sinon LLM; new: force RAG+IA; cached: cache uniquement (sans LLM).",
    )


class TrainingFlashcardsRequest(BaseModel):
    topic: str = Field(default="mixte")
    product: str = Field(default="Fersang", description="Produit focus (utilisé pour le RAG quand pertinent).")
    n: int = Field(default=10, ge=1, le=30)
    generation: Literal["auto", "new", "cached"] = Field(
        default="auto",
        description="auto: utilise cache si dispo sinon LLM; new: force RAG+IA; cached: cache uniquement (sans LLM).",
    )
    groq_api_key: Optional[str] = None


class TrainingMicroSimRequest(BaseModel):
    mode: str
    product: str = Field(default="Fersang")
    difficulty: str = Field(default="Junior")
    groq_api_key: Optional[str] = None
    messages: List[ChatMessage] = Field(default_factory=list)
    user_text: str = Field(default="")


class TrainingMicroSimResponse(BaseModel):
    messages: List[ChatMessage]


class TrainingMicroSimEvaluateRequest(BaseModel):
    mode: str
    difficulty: str = Field(default="Junior")
    groq_api_key: Optional[str] = None
    first_message: Optional[str] = None
    messages: List[ChatMessage] = Field(default_factory=list)


class TrainingMicroSimEvaluateResponse(BaseModel):
    focus: str
    focus_score: float
    score: Dict[str, Any]


class TrainingRecommendationsRequest(BaseModel):
    score_data: Dict[str, Any]
    max_recs: int = Field(default=3, ge=1, le=10)


class ProgressionStateResponse(BaseModel):
    user_id: str
    state: Dict[str, Any]
    summary: Dict[str, Any]


class ProgressionUpdateRequest(BaseModel):
    user_id: str
    event: str
    score: Optional[float] = None
    scores: Optional[Dict[str, Any]] = None
    mode: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None


class ProgressionUpdateResponse(BaseModel):
    user_id: str
    state: Dict[str, Any]
    summary: Dict[str, Any]


# ── Avatar (D-ID) ──────────────────────────────────────────────────────────


class AvatarTalkRequest(BaseModel):
    text: str
    language: LanguageCode = Field(default="fr")


class AvatarTalkResponse(BaseModel):
    talk_id: Optional[str] = None
    video_url: Optional[str] = None
    status: str = Field(default="done")
