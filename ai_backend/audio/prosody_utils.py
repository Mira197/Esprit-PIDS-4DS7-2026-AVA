"""
ai_backend/audio/prosody_utils.py
-----------------------------------
Analyse prosodique — pitch (F0), énergie, monotonie.

Moteur primaire  : Parselmouth (Python binding de Praat)
Moteur fallback  : librosa PYIN / ZCR

Fournit :
  - pitch_mean_hz     : fréquence fondamentale moyenne (Hz)
  - pitch_std_hz      : écart-type F0 (variation de pitch)
  - pitch_variation   : score 0–1 de variation (0 = monotone, 1 = très expressif)
  - monotonicity_score: score /10 (10 = très monotone, 1 = très expressif)
  - energy_mean       : énergie RMS moyenne normalisée
  - energy_std        : variation d'énergie
  - energy_score      : score /10 d'engagement énergétique
  - prosody_label     : "monotone" | "équilibré" | "expressif"
  - prosody_engine    : moteur utilisé

Usage :
    from ai_backend.audio.prosody_utils import analyze_prosody
    result = analyze_prosody(audio_bytes=b"...")

Install :
    pip install praat-parselmouth   # Parselmouth (Praat)
    pip install librosa numpy       # fallback
"""

import io
import tempfile
from pathlib import Path

import numpy as np

# ── Détection des moteurs ─────────────────────────────────────────────────────
try:
    import parselmouth
    from parselmouth.praat import call
    PARSELMOUTH_AVAILABLE = True
except ImportError:
    PARSELMOUTH_AVAILABLE = False

try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False


# ── Constantes Praat ──────────────────────────────────────────────────────────
PITCH_FLOOR_HZ   = 75    # fréquence plancher F0 (voix humaine adulte)
PITCH_CEILING_HZ = 500   # fréquence plafond F0

# Normalisation pitch_std pour score 0–1
# ~5 Hz std = très monotone, ~50 Hz std = très expressif
PITCH_STD_MIN = 5.0
PITCH_STD_MAX = 60.0


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS AUDIO
# ══════════════════════════════════════════════════════════════════════════════

def _to_tempfile(audio_bytes: bytes, suffix: str = ".wav") -> str:
    """Écrit audio_bytes dans un fichier temporaire et retourne le chemin."""
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    tmp.write(audio_bytes)
    tmp.close()
    return tmp.name


def _load_numpy(audio_bytes: bytes):
    """Charge audio en numpy float32 mono via librosa."""
    if not LIBROSA_AVAILABLE:
        return None, None, None
    try:
        y, sr = librosa.load(io.BytesIO(audio_bytes), sr=None, mono=True)
        duration_s = librosa.get_duration(y=y, sr=sr)
        return y, sr, duration_s
    except Exception as e:
        print(f"[Prosody] _load_numpy error: {e}")
        return None, None, None


# ══════════════════════════════════════════════════════════════════════════════
# MOTEUR 1 : Parselmouth (Praat)
# ══════════════════════════════════════════════════════════════════════════════

def _prosody_parselmouth(audio_bytes: bytes) -> dict:
    """
    Analyse prosodique via Parselmouth (Praat).
    Extrait F0 frame par frame → pitch_mean, pitch_std, variation.
    """
    tmp_path = None
    try:
        tmp_path = _to_tempfile(audio_bytes)
        snd = parselmouth.Sound(tmp_path)

        # ── Pitch (F0) ────────────────────────────────────────────────────────
        pitch_obj = snd.to_pitch(
            time_step=0.01,
            pitch_floor=PITCH_FLOOR_HZ,
            pitch_ceiling=PITCH_CEILING_HZ,
        )
        pitch_values = pitch_obj.selected_array["frequency"]
        # Filtrer les frames non voisées (F0 = 0)
        voiced = pitch_values[pitch_values > 0]

        if len(voiced) > 5:
            pitch_mean = float(np.mean(voiced))
            pitch_std  = float(np.std(voiced))
            pitch_min  = float(np.min(voiced))
            pitch_max  = float(np.max(voiced))
        else:
            pitch_mean, pitch_std, pitch_min, pitch_max = 0.0, 0.0, 0.0, 0.0

        # ── Intensité (énergie Praat) ──────────────────────────────────────────
        intensity_obj = snd.to_intensity(minimum_pitch=PITCH_FLOOR_HZ)
        intensities   = intensity_obj.values.T.flatten()
        intensities   = intensities[intensities > 0]

        if len(intensities) > 0:
            intensity_mean = float(np.mean(intensities))
            intensity_std  = float(np.std(intensities))
        else:
            intensity_mean, intensity_std = 0.0, 0.0

        return {
            "pitch_mean_hz":   round(pitch_mean, 1),
            "pitch_std_hz":    round(pitch_std, 1),
            "pitch_min_hz":    round(pitch_min, 1),
            "pitch_max_hz":    round(pitch_max, 1),
            "voiced_frames":   len(voiced),
            "intensity_mean":  round(intensity_mean, 2),
            "intensity_std":   round(intensity_std, 2),
            "prosody_engine":  "parselmouth",
        }

    except Exception as e:
        print(f"[Prosody] Parselmouth error: {e}")
        return None
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# MOTEUR 2 : librosa PYIN (fallback)
# ══════════════════════════════════════════════════════════════════════════════

def _prosody_librosa(audio_bytes: bytes) -> dict:
    """
    Fallback : estimation F0 via librosa pyin + énergie RMS.
    Moins précis que Praat mais fonctionnel.
    """
    y, sr, duration_s = _load_numpy(audio_bytes)
    if y is None:
        return None

    try:
        # pyin : pitch tracking probabiliste
        f0, voiced_flag, voiced_probs = librosa.pyin(
            y,
            fmin=PITCH_FLOOR_HZ,
            fmax=PITCH_CEILING_HZ,
            sr=sr,
        )
        voiced = f0[voiced_flag & ~np.isnan(f0)]

        if len(voiced) > 5:
            pitch_mean = float(np.mean(voiced))
            pitch_std  = float(np.std(voiced))
            pitch_min  = float(np.min(voiced))
            pitch_max  = float(np.max(voiced))
        else:
            pitch_mean, pitch_std, pitch_min, pitch_max = 0.0, 0.0, 0.0, 0.0

    except Exception:
        # pyin peut échouer sur des audios très courts
        pitch_mean, pitch_std, pitch_min, pitch_max = 0.0, 0.0, 0.0, 0.0
        voiced = np.array([])

    # Énergie RMS
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    intensity_mean = float(np.mean(rms)) * 100   # scaling grossier vers dB-like
    intensity_std  = float(np.std(rms)) * 100

    return {
        "pitch_mean_hz":   round(pitch_mean, 1),
        "pitch_std_hz":    round(pitch_std, 1),
        "pitch_min_hz":    round(pitch_min, 1),
        "pitch_max_hz":    round(pitch_max, 1),
        "voiced_frames":   len(voiced),
        "intensity_mean":  round(intensity_mean, 2),
        "intensity_std":   round(intensity_std, 2),
        "prosody_engine":  "librosa_pyin",
    }


# ══════════════════════════════════════════════════════════════════════════════
# SCORING PROSODIQUE
# ══════════════════════════════════════════════════════════════════════════════

def _pitch_variation_score(pitch_std: float) -> float:
    """
    Convertit pitch_std (Hz) en score de variation 0–1.
    < 5 Hz  → 0.0 (très monotone)
    > 60 Hz → 1.0 (très expressif)
    """
    if pitch_std <= 0:
        return 0.0
    clamped = max(PITCH_STD_MIN, min(pitch_std, PITCH_STD_MAX))
    return round((clamped - PITCH_STD_MIN) / (PITCH_STD_MAX - PITCH_STD_MIN), 3)


def _monotonicity_score(pitch_variation: float) -> float:
    """
    Score de monotonie /10 (inversé de la variation).
    pitch_variation proche de 0 → score monotonie proche de 10.
    """
    return round(10.0 - pitch_variation * 9.0, 1)


def _energy_score_prosody(intensity_mean: float, intensity_std: float) -> float:
    """
    Score d'énergie /10 basé sur intensité Praat (dB) ou RMS-like (librosa).
    Seuils calibrés pour la parole médicale en consultation.
    """
    # Praat : intensité typique voix normale ≈ 60–75 dB
    # librosa RMS scaled ≈ 1.0–10.0 pour une voix normale
    # On normalise de façon permissive
    norm = min(intensity_mean / 70.0, 1.0) if intensity_mean > 1.0 else min(intensity_mean / 7.0, 1.0)
    return max(1.0, round(min(norm * 10.0, 10.0), 1))


def _prosody_label(pitch_variation: float) -> str:
    if pitch_variation < 0.20:
        return "monotone"
    elif pitch_variation < 0.55:
        return "équilibré"
    return "expressif"


# ══════════════════════════════════════════════════════════════════════════════
# API PUBLIQUE
# ══════════════════════════════════════════════════════════════════════════════

_EMPTY_PROSODY = {
    "pitch_mean_hz":     0.0,
    "pitch_std_hz":      0.0,
    "pitch_variation":   0.0,
    "monotonicity_score": 5.0,
    "energy_score":      5.0,
    "prosody_label":     "—",
    "prosody_engine":    "none",
    "details": {},
}


def analyze_prosody(audio_bytes: bytes) -> dict:
    """
    Analyse prosodique complète.
    Priorité : Parselmouth → librosa pyin → valeurs par défaut.

    Args:
        audio_bytes : bytes bruts (wav, mp3...)

    Returns:
        dict avec pitch, énergie, scores, label.
    """
    if not audio_bytes:
        return _EMPTY_PROSODY.copy()

    raw = None

    # Moteur 1 : Parselmouth
    if PARSELMOUTH_AVAILABLE:
        try:
            raw = _prosody_parselmouth(audio_bytes)
        except Exception as e:
            print(f"[Prosody] Parselmouth failed ({e}), trying librosa")

    # Moteur 2 : librosa pyin
    if raw is None and LIBROSA_AVAILABLE:
        try:
            raw = _prosody_librosa(audio_bytes)
        except Exception as e:
            print(f"[Prosody] librosa pyin failed ({e})")

    if raw is None:
        return _EMPTY_PROSODY.copy()

    pitch_std       = raw["pitch_std_hz"]
    pitch_variation = _pitch_variation_score(pitch_std)
    mono_score      = _monotonicity_score(pitch_variation)
    energy_score    = _energy_score_prosody(raw["intensity_mean"], raw["intensity_std"])
    p_label         = _prosody_label(pitch_variation)

    return {
        "pitch_mean_hz":      raw["pitch_mean_hz"],
        "pitch_std_hz":       pitch_std,
        "pitch_variation":    pitch_variation,
        "monotonicity_score": mono_score,
        "energy_score":       energy_score,
        "prosody_label":      p_label,
        "prosody_engine":     raw["prosody_engine"],
        "details": {
            "pitch_min_hz":    raw.get("pitch_min_hz", 0.0),
            "pitch_max_hz":    raw.get("pitch_max_hz", 0.0),
            "voiced_frames":   raw.get("voiced_frames", 0),
            "intensity_mean":  raw["intensity_mean"],
            "intensity_std":   raw["intensity_std"],
        },
    }