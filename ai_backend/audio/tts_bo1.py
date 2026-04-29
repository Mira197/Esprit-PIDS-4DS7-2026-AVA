"""
ai_backend/audio/tts_bo1.py
----------------------------
Text-to-Speech avec deux moteurs :

  1. ElevenLabs (PRIMAIRE) — voix ultra-naturelle, émotions, accents
     pip install elevenlabs
     ELEVENLABS_API_KEY dans .env

  2. edge-tts (FALLBACK) — gratuit, offline-capable
     pip install edge-tts

═══════════════════════════════════════════════════

Voix MÉDECIN (selon style ALIA) :
  Analysant  → Sarah   (EXAVITQu4vr4xnSDxMaL) — warm, professional ✅
  Contrôlant → Matilda (XrExE9yKIg1WjnnlVkGX) — professional, alto ✅
  Facilitant → Alice   (Xb7hH8MSUJpSbSDYk0k2) — british FÉMININE, confident ✅
  Promouvant → Lily    (pFZP5JQG7iQjIQuC4Bku) — british, velvety ✅

Voix AVA (assistante, féminine) :
  Sarah      (EXAVITQu4vr4xnSDxMaL) — young adult, warm, professional ✅ PRIMARY
  Matilda    (XrExE9yKIg1WjnnlVkGX) — professional woman, alto ✅ ALTERNATIVE
  Lily       (pFZP5JQG7iQjIQuC4Bku) — british, velvety ✅ ALTERNATIVE

"""

import os
import re
import asyncio
import threading

# Detection des moteurs disponibles
try:
    from elevenlabs.client import ElevenLabs
    from elevenlabs import VoiceSettings
    ELEVENLABS_AVAILABLE = True
except ImportError:
    ELEVENLABS_AVAILABLE = False

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False


# ==============================================================================
# VOIX ELEVENLABS — PREMADE (plan free)
# ==============================================================================

# Médecin — par style
ELEVENLABS_DOCTOR_VOICES = {
    "analysant":  "EXAVITQu4vr4xnSDxMaL",  # Sarah   — warm, professional ✅
    "controlant": "XrExE9yKIg1WjnnlVkGX",  # Matilda — professional, alto ✅
    "facilitant": "Xb7hH8MSUJpSbSDYk0k2",  # Alice   — british FEMININE, confident ✅
    "promouvant": "pFZP5JQG7iQjIQuC4Bku",  # Lily    — british, velvety ✅
    "default":    "EXAVITQu4vr4xnSDxMaL",  # Sarah
}

# AVA — assistante IA (féminine, professionnelle)
ELEVENLABS_AVA_VOICES = {
    "primary":     "EXAVITQu4vr4xnSDxMaL",  # Sarah   — warm, professional ✅
    "alternative": "XrExE9yKIg1WjnnlVkGX",  # Matilda — professional, alto ✅
    "british":     "pFZP5JQG7iQjIQuC4Bku",  # Lily    — british, velvety ✅
}
ELEVENLABS_AVA_DEFAULT = ELEVENLABS_AVA_VOICES["primary"]  # Sarah

# Settings — médecin : stable, ton médical neutre
ELEVENLABS_SETTINGS_DOCTOR = VoiceSettings(
    stability=0.60,
    similarity_boost=0.80,
    style=0.15,
    use_speaker_boost=True,
) if ELEVENLABS_AVAILABLE else None

# Settings — AVA : plus expressive, chaleureuse
ELEVENLABS_SETTINGS_AVA = VoiceSettings(
    stability=0.50,
    similarity_boost=0.75,
    style=0.30,
    use_speaker_boost=True,
) if ELEVENLABS_AVAILABLE else None

ELEVENLABS_MODEL = "eleven_multilingual_v2"


# ==============================================================================
# VOIX EDGE-TTS (fallback)
# ==============================================================================

EDGE_DOCTOR_VOICES = {
    "analysant":  "fr-FR-HenriNeural",
    "controlant": "fr-FR-AlainNeural",
    "facilitant": "fr-FR-DeniseNeural",   # FÉMININE ✅
    "promouvant": "fr-FR-DeniseNeural",   # FÉMININE ✅
    "default":    "fr-FR-DeniseNeural",
}

EDGE_AVA_VOICE = "fr-FR-DeniseNeural"    # féminine pour AVA


# ==============================================================================
# HELPERS INTERNES
# ==============================================================================

def _strip_action_brackets(text: str) -> str:
    """
    Supprime tout ce qui est entre crochets [ ] avant la synthèse vocale.
    Les actions entre crochets sont affichées dans le chat mais pas lues à voix haute.

    Ex: "Bonjour. [Se levant] Au revoir." → "Bonjour. Au revoir."
    """
    # Supprime [contenu] y compris si multi-mots
    cleaned = re.sub(r'\[.*?\]', '', text, flags=re.DOTALL)
    # Nettoie les espaces multiples laissés par la suppression
    cleaned = re.sub(r' {2,}', ' ', cleaned)
    # Nettoie la ponctuation orpheline précédée d'un espace
    cleaned = re.sub(r'\s([,.!?;:])', r'\1', cleaned)
    return cleaned.strip()


def _run_async_in_thread(coro) -> bytes:
    """Thread isolé pour edge-tts — fix conflit asyncio Streamlit."""
    container = {}

    def target():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            container["result"] = loop.run_until_complete(coro)
        except Exception as e:
            container["error"] = e
        finally:
            loop.close()

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(timeout=30)
    if "error" in container:
        raise container["error"]
    return container.get("result", b"")


async def _edge_synthesize(text: str, voice: str) -> bytes:
    communicate = edge_tts.Communicate(text, voice)
    chunks = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def _elevenlabs_synthesize(text: str, voice_id: str, api_key: str, settings=None) -> bytes:
    client = ElevenLabs(api_key=api_key)
    gen = client.text_to_speech.convert(
        voice_id=voice_id,
        text=text,
        model_id=ELEVENLABS_MODEL,
        voice_settings=settings or ELEVENLABS_SETTINGS_DOCTOR,
        output_format="mp3_44100_128",
    )
    return b"".join(gen)


def _is_elevenlabs_id(voice: str) -> bool:
    """True si la chaine ressemble a un Voice ID ElevenLabs (18-26 chars, pas fr-)."""
    return voice is not None and 18 <= len(voice) <= 26 and not voice.startswith("fr-")


# ==============================================================================
# API PUBLIQUE
# ==============================================================================

def get_voice_for_style(doctor_style: str, engine: str = "auto") -> str:
    """
    Retourne le Voice ID ou nom de voix selon le style du médecin.

    Args:
        doctor_style : "Analysant", "Facilitant (relationnel)", "Contrôlant (peu de temps)"...
        engine       : "elevenlabs" | "edge-tts" | "auto"
    """
    if engine == "auto":
        el_key = os.getenv("ELEVENLABS_API_KEY", "")
        engine = "elevenlabs" if (ELEVENLABS_AVAILABLE and el_key) else "edge-tts"

    style_lower = doctor_style.lower()

    # Mapping mots-cles → style normalise (gere accents et variantes)
    KEYWORDS = {
        "analysant":  ["analysant"],
        "controlant": ["contrôlant", "controlant", "contrôl", "control"],
        "facilitant": ["facilitant"],
        "promouvant": ["promouvant"],
    }

    matched = "default"
    for style_key, keywords in KEYWORDS.items():
        if any(kw in style_lower for kw in keywords):
            matched = style_key
            break

    if engine == "elevenlabs":
        return ELEVENLABS_DOCTOR_VOICES.get(matched, ELEVENLABS_DOCTOR_VOICES["default"])
    else:
        return EDGE_DOCTOR_VOICES.get(matched, EDGE_DOCTOR_VOICES["default"])


def text_to_speech_bytes(
    text: str,
    voice: str = None,
    elevenlabs_api_key: str = None,
    is_ava: bool = False,
) -> bytes:
    """
    Synthétise le texte en MP3. Priorité : ElevenLabs → edge-tts.

    Les actions entre crochets [comme ça] sont automatiquement supprimées
    du texte lu — elles restent visibles dans le chat mais ne sont pas vocalisées.

    Args:
        text               : Texte (les [actions] seront filtrées avant synthèse)
        voice              : Voice ID/nom forcé (None = auto)
        elevenlabs_api_key : Clé API ElevenLabs
        is_ava             : True = voix AVA (Sarah, féminine) | False = voix médecin
    """
    # Filtrer les [actions entre crochets] AVANT synthèse
    clean_text = _strip_action_brackets(text or "")[:2500]
    if not clean_text:
        raise ValueError("Texte vide après filtrage.")

    el_key = elevenlabs_api_key or os.getenv("ELEVENLABS_API_KEY", "")

    # Moteur 1 : ElevenLabs
    if ELEVENLABS_AVAILABLE and el_key:
        if voice and _is_elevenlabs_id(voice):
            voice_id = voice
        elif is_ava:
            voice_id = ELEVENLABS_AVA_DEFAULT          # Sarah
        else:
            voice_id = ELEVENLABS_DOCTOR_VOICES["default"]  # Sarah (default médecin)

        settings = ELEVENLABS_SETTINGS_AVA if is_ava else ELEVENLABS_SETTINGS_DOCTOR

        try:
            audio = _elevenlabs_synthesize(clean_text, voice_id, el_key, settings)
            if audio:
                return audio
        except Exception as e:
            print(f"[TTS] ElevenLabs {e.__class__.__name__}: {e} → fallback edge-tts")

    # Moteur 2 : edge-tts
    if EDGE_TTS_AVAILABLE:
        if _is_elevenlabs_id(voice):
            # ID ElevenLabs passé à edge-tts → utiliser voix edge appropriée
            edge_voice = EDGE_AVA_VOICE if is_ava else EDGE_DOCTOR_VOICES["default"]
        elif voice and not _is_elevenlabs_id(voice):
            edge_voice = voice  # nom edge-tts explicite
        else:
            edge_voice = EDGE_AVA_VOICE if is_ava else EDGE_DOCTOR_VOICES["default"]

        audio = _run_async_in_thread(_edge_synthesize(clean_text, edge_voice))
        if audio:
            return audio
        raise RuntimeError("edge-tts audio vide.")

    raise ImportError(
        "Aucun TTS disponible.\n"
        "  pip install elevenlabs  (+ ELEVENLABS_API_KEY dans .env)\n"
        "  pip install edge-tts    (fallback gratuit)"
    )


def get_tts_engine(elevenlabs_api_key: str = None) -> str:
    """Retourne 'elevenlabs', 'edge-tts', ou 'none'."""
    el_key = elevenlabs_api_key or os.getenv("ELEVENLABS_API_KEY", "")
    if ELEVENLABS_AVAILABLE and el_key:
        return "elevenlabs"
    if EDGE_TTS_AVAILABLE:
        return "edge-tts"
    return "none"


def is_tts_available(elevenlabs_api_key: str = None) -> bool:
    return get_tts_engine(elevenlabs_api_key) != "none"


TTS_ENGINE = get_tts_engine()