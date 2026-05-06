"""
ai_backend/audio/stt_bo1.py
----------------------------
Speech-to-Text via Groq Whisper API.
Convertit un fichier audio en texte (français).

Usage:
    from ai_backend.audio.stt_bo1 import transcribe_audio
    text = transcribe_audio("chemin/vers/audio.wav", api_key="gsk_...")
"""

import os
from pathlib import Path
from groq import Groq


# Modèle Whisper disponible sur Groq
WHISPER_MODEL = "whisper-large-v3-turbo"  # rapide + précis, supporte le français


def transcribe_audio(file_path: str, api_key: str = None, language: str = "fr") -> str:
    """
    Transcrit un fichier audio en texte via Groq Whisper.

    Args:
        file_path : Chemin vers le fichier audio (wav, mp3, m4a, webm, ogg)
        api_key   : Clé API Groq (ou variable d'env GROQ_API_KEY)
        language  : Code langue ISO 639-1 (défaut: "fr")

    Returns:
        Texte transcrit (str) — chaîne vide si erreur

    Raises:
        FileNotFoundError : si le fichier audio n'existe pas
        ValueError        : si la clé API est absente
    """
    # Résolution de la clé API
    resolved_key = api_key or os.getenv("GROQ_API_KEY", "")
    if not resolved_key:
        raise ValueError("Clé API Groq requise pour la transcription (STT).")

    audio_path = Path(file_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"Fichier audio introuvable : {file_path}")

    client = Groq(api_key=resolved_key)

    with open(audio_path, "rb") as audio_file:
        transcription = client.audio.transcriptions.create(
            model=WHISPER_MODEL,
            file=audio_file,
            language=language,
            response_format="text",  # retourne directement un string
        )

    # response_format="text" retourne un str directement
    if isinstance(transcription, str):
        return transcription.strip()
    # fallback si l'API retourne un objet
    return getattr(transcription, "text", "").strip()


def transcribe_bytes(audio_bytes: bytes, filename: str, api_key: str = None, language: str = "fr") -> str:
    """
    Transcrit des bytes audio directement (utile pour st.audio_input de Streamlit).

    Args:
        audio_bytes : Bytes bruts du fichier audio
        filename    : Nom de fichier avec extension (ex: "recording.wav")
        api_key     : Clé API Groq
        language    : Code langue

    Returns:
        Texte transcrit
    """
    import tempfile

    suffix = Path(filename).suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        return transcribe_audio(tmp_path, api_key=api_key, language=language)
    finally:
        Path(tmp_path).unlink(missing_ok=True)