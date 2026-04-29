"""
ai_backend/audio/vad_utils.py
-------------------------------
Voice Activity Detection (VAD) — détection précise speech vs silence.

Moteur primaire  : webrtcvad (Google WebRTC VAD, très précis, frame-based)
Moteur fallback  : librosa RMS threshold (déjà dans voice_analysis_bo1)

Fournit :
  - speech_duration_s  : durée effective de parole (sans silences)
  - pause_count        : nombre de pauses distinctes ≥ MIN_PAUSE_S
  - pauses_per_min     : pauses / minute de parole
  - longest_pause_s    : durée de la pause la plus longue
  - pause_list_s       : liste de toutes les durées de pauses
  - vad_engine         : moteur utilisé ("webrtcvad" ou "librosa")

Usage :
    from ai_backend.audio.vad_utils import analyze_vad
    result = analyze_vad(audio_bytes=b"...", sample_rate=16000)

Install :
    pip install webrtcvad-wheels   # Windows-compatible fork de webrtcvad
    pip install librosa            # fallback
"""

import tempfile
import struct
import array
from pathlib import Path

import numpy as np

# ── Détection des moteurs ─────────────────────────────────────────────────────
try:
    import webrtcvad
    WEBRTCVAD_AVAILABLE = True
except ImportError:
    WEBRTCVAD_AVAILABLE = False

try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False


# ── Constantes ─────────────────────────────────────────────────────────────────
MIN_PAUSE_S       = 0.35    # pause < 350ms ignorée (respiration normale)
WEBRTCVAD_MODE    = 2       # aggressivité VAD : 0 (doux) – 3 (agressif)
FRAME_DURATION_MS = 30      # durée frame webrtcvad : 10, 20 ou 30ms
# Taux d'échantillonnage supportés par webrtcvad
WEBRTCVAD_SR      = 16000   # on re-sample si nécessaire

# Fallback librosa
LIBROSA_SILENCE_THRESH = 0.018
LIBROSA_FRAME_LEN      = 1024
LIBROSA_HOP_LEN        = 256


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS AUDIO
# ══════════════════════════════════════════════════════════════════════════════

def _load_pcm16(audio_bytes: bytes, target_sr: int = WEBRTCVAD_SR):
    """
    Convertit audio_bytes en PCM16 mono au taux target_sr.
    Utilise librosa pour le décodage et le resampling.
    Retourne (pcm_bytes, sample_rate) ou (None, None) si échec.
    """
    if not LIBROSA_AVAILABLE:
        return None, None

    try:
        import io
        y, sr = librosa.load(io.BytesIO(audio_bytes), sr=target_sr, mono=True)
        # Convertir float32 [-1,1] → int16 PCM
        y_int16 = (y * 32767).astype(np.int16)
        pcm = y_int16.tobytes()
        return pcm, target_sr
    except Exception as e:
        print(f"[VAD] _load_pcm16 error: {e}")
        return None, None


def _load_numpy(audio_bytes: bytes):
    """
    Charge audio_bytes en numpy float32 mono via librosa.
    Retourne (y, sr, duration_s) ou (None, None, None).
    """
    if not LIBROSA_AVAILABLE:
        return None, None, None
    try:
        import io
        y, sr = librosa.load(io.BytesIO(audio_bytes), sr=None, mono=True)
        duration_s = librosa.get_duration(y=y, sr=sr)
        return y, sr, duration_s
    except Exception as e:
        print(f"[VAD] _load_numpy error: {e}")
        return None, None, None


# ══════════════════════════════════════════════════════════════════════════════
# MOTEUR 1 : webrtcvad
# ══════════════════════════════════════════════════════════════════════════════

def _vad_webrtcvad(audio_bytes: bytes) -> dict:
    """
    Détecte speech/silence frame par frame avec webrtcvad.
    Résolution : FRAME_DURATION_MS ms par frame.

    Retourne le dict de métriques VAD ou None si échec.
    """
    pcm, sr = _load_pcm16(audio_bytes, target_sr=WEBRTCVAD_SR)
    if pcm is None:
        return None

    vad = webrtcvad.Vad(WEBRTCVAD_MODE)
    frame_len_samples = int(sr * FRAME_DURATION_MS / 1000)
    frame_len_bytes   = frame_len_samples * 2  # int16 = 2 bytes

    frames = []
    for i in range(0, len(pcm) - frame_len_bytes + 1, frame_len_bytes):
        frame = pcm[i : i + frame_len_bytes]
        if len(frame) == frame_len_bytes:
            is_speech = vad.is_speech(frame, sr)
            frames.append(is_speech)

    if not frames:
        return None

    frame_dur_s = FRAME_DURATION_MS / 1000.0
    total_frames = len(frames)
    total_duration_s = total_frames * frame_dur_s

    # Regrouper les silences en pauses continues
    pauses = []
    in_pause = False
    pause_start = 0

    for i, is_speech in enumerate(frames):
        if not is_speech and not in_pause:
            in_pause = True
            pause_start = i
        elif is_speech and in_pause:
            in_pause = False
            dur = (i - pause_start) * frame_dur_s
            if dur >= MIN_PAUSE_S:
                pauses.append(round(dur, 3))

    if in_pause:
        dur = (total_frames - pause_start) * frame_dur_s
        if dur >= MIN_PAUSE_S:
            pauses.append(round(dur, 3))

    speech_frames = sum(frames)
    speech_duration_s = speech_frames * frame_dur_s
    total_silence_s   = sum(pauses)
    minutes           = max(speech_duration_s / 60.0, 1 / 60.0)

    return {
        "speech_duration_s": round(speech_duration_s, 2),
        "total_duration_s":  round(total_duration_s, 2),
        "pause_count":       len(pauses),
        "pause_list_s":      pauses,
        "longest_pause_s":   round(max(pauses), 2) if pauses else 0.0,
        "avg_pause_s":       round(sum(pauses) / len(pauses), 2) if pauses else 0.0,
        "pauses_per_min":    round(len(pauses) / minutes, 2),
        "total_silence_s":   round(total_silence_s, 2),
        "silence_ratio":     round(total_silence_s / max(total_duration_s, 0.1), 3),
        "vad_engine":        "webrtcvad",
    }


# ══════════════════════════════════════════════════════════════════════════════
# MOTEUR 2 : librosa RMS (fallback)
# ══════════════════════════════════════════════════════════════════════════════

def _vad_librosa(audio_bytes: bytes) -> dict:
    """Fallback VAD via librosa RMS threshold."""
    y, sr, duration_s = _load_numpy(audio_bytes)
    if y is None:
        return None

    rms = librosa.feature.rms(
        y=y, frame_length=LIBROSA_FRAME_LEN, hop_length=LIBROSA_HOP_LEN
    )[0]
    times = librosa.frames_to_time(
        np.arange(len(rms)), sr=sr, hop_length=LIBROSA_HOP_LEN
    )

    # Normaliser et appliquer seuil
    y_norm = y / (np.abs(y).max() + 1e-9)
    rms_norm = librosa.feature.rms(
        y=y_norm, frame_length=LIBROSA_FRAME_LEN, hop_length=LIBROSA_HOP_LEN
    )[0]
    is_silent = rms_norm < LIBROSA_SILENCE_THRESH

    pauses = []
    in_pause = False
    pause_start = 0.0

    for i, silent in enumerate(is_silent):
        t = times[i]
        if silent and not in_pause:
            in_pause = True
            pause_start = t
        elif not silent and in_pause:
            in_pause = False
            dur = t - pause_start
            if dur >= MIN_PAUSE_S:
                pauses.append(round(dur, 3))

    if in_pause and len(times) > 0:
        dur = times[-1] - pause_start
        if dur >= MIN_PAUSE_S:
            pauses.append(round(dur, 3))

    speech_duration_s = duration_s - sum(pauses)
    minutes = max(speech_duration_s / 60.0, 1 / 60.0)

    return {
        "speech_duration_s": round(max(speech_duration_s, 0.1), 2),
        "total_duration_s":  round(duration_s, 2),
        "pause_count":       len(pauses),
        "pause_list_s":      pauses,
        "longest_pause_s":   round(max(pauses), 2) if pauses else 0.0,
        "avg_pause_s":       round(sum(pauses) / len(pauses), 2) if pauses else 0.0,
        "pauses_per_min":    round(len(pauses) / minutes, 2),
        "total_silence_s":   round(sum(pauses), 2),
        "silence_ratio":     round(sum(pauses) / max(duration_s, 0.1), 3),
        "vad_engine":        "librosa",
    }


# ══════════════════════════════════════════════════════════════════════════════
# API PUBLIQUE
# ══════════════════════════════════════════════════════════════════════════════

_EMPTY_VAD = {
    "speech_duration_s": 0.0,
    "total_duration_s":  0.0,
    "pause_count":       0,
    "pause_list_s":      [],
    "longest_pause_s":   0.0,
    "avg_pause_s":       0.0,
    "pauses_per_min":    0.0,
    "total_silence_s":   0.0,
    "silence_ratio":     0.0,
    "vad_engine":        "none",
}


def analyze_vad(audio_bytes: bytes) -> dict:
    """
    Analyse VAD sur audio_bytes.
    Priorité : webrtcvad → librosa → valeurs par défaut.

    Args:
        audio_bytes : bytes bruts du fichier audio (wav, mp3, etc.)

    Returns:
        dict avec toutes les métriques de détection speech/silence.
    """
    if not audio_bytes:
        return _EMPTY_VAD.copy()

    # Moteur 1 : webrtcvad
    if WEBRTCVAD_AVAILABLE and LIBROSA_AVAILABLE:
        try:
            result = _vad_webrtcvad(audio_bytes)
            if result:
                return result
        except Exception as e:
            print(f"[VAD] webrtcvad failed ({e}), trying librosa fallback")

    # Moteur 2 : librosa
    if LIBROSA_AVAILABLE:
        try:
            result = _vad_librosa(audio_bytes)
            if result:
                return result
        except Exception as e:
            print(f"[VAD] librosa fallback failed ({e})")

    return _EMPTY_VAD.copy()