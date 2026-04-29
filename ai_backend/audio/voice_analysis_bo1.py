"""
ai_backend/audio/voice_analysis_bo1.py
----------------------------------------
Analyse vocale enrichie du VM (Visiteur Médical).

Orchestrateur combinant 3 couches complémentaires :

  Couche 1 — Texte (transcript Whisper)
    Fillers, répétitions, longueur des phrases, speaking rate estimé

  Couche 2 — Audio heuristique (vad_utils + prosody_utils)
    VAD précis via webrtcvad → librosa fallback
    Pitch / prosodie via Parselmouth → librosa pyin fallback
    Articulation rate, pauses/min, longest pause

  Couche 3 — ML optionnel (wavlm_features)
    Embeddings WavLM pour engagement et hésitation perçue
    Entièrement optionnel — fallback transparent si absent

Rétrocompatibilité totale :
  Signature analyze_voice(transcript, audio_bytes, audio_path) conservée.
  Tous les champs de l'ancienne version présents dans le dict retourné.
"""

import re
import io
import tempfile
from pathlib import Path
import numpy as np

# ── Modules locaux (avec fallback gracieux) ───────────────────────────────────
try:
    from ai_backend.audio.vad_utils import analyze_vad
except ImportError:
    def analyze_vad(audio_bytes):
        return {"speech_duration_s":0.0,"total_duration_s":0.0,"pause_count":0,
                "pause_list_s":[],"longest_pause_s":0.0,"avg_pause_s":0.0,
                "pauses_per_min":0.0,"total_silence_s":0.0,"silence_ratio":0.0,"vad_engine":"none"}

try:
    from ai_backend.audio.prosody_utils import analyze_prosody
except ImportError:
    def analyze_prosody(audio_bytes):
        return {"pitch_mean_hz":0.0,"pitch_std_hz":0.0,"pitch_variation":0.0,
                "monotonicity_score":5.0,"energy_score":5.0,
                "prosody_label":"—","prosody_engine":"none","details":{}}

try:
    from ai_backend.audio.wavlm_features import extract_wavlm_features
except ImportError:
    def extract_wavlm_features(audio_bytes):
        return {"engagement_score":5.0,"hesitation_raw":0.5,
                "embedding_quality":0.0,"wavlm_available":False,"wavlm_engine":"none"}

try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False


# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTES
# ══════════════════════════════════════════════════════════════════════════════

FILLER_PATTERNS = re.compile(
    r'\b(euh+|uh+|hmm+|hm+|erm+|ben(?:\s|$)|bah(?:\s|$)|'
    r'voila(?:\s|$)|donc\s+euh|alors\s+euh|genre\s+euh)\b',
    re.IGNORECASE,
)

RATE_IDEAL_MIN = 2.0
RATE_IDEAL_MAX = 3.5


# ══════════════════════════════════════════════════════════════════════════════
# COUCHE 1 — ANALYSE TEXTE
# ══════════════════════════════════════════════════════════════════════════════

def _analyze_text(transcript: str) -> dict:
    words = transcript.split()
    total_words = max(len(words), 1)
    matches = FILLER_PATTERNS.findall(transcript)
    filler_count = len(matches)
    filler_ratio = filler_count / total_words
    filler_examples = list(set(m.strip().lower() for m in matches))[:5]
    reps = sum(1 for i in range(1, len(words)) if words[i].lower() == words[i-1].lower())
    sentences = [s.strip() for s in re.split(r'[.!?]+', transcript) if s.strip()]
    avg_sent_len = (sum(len(s.split()) for s in sentences) / len(sentences)) if sentences else 0.0
    return {
        "total_words": total_words,
        "filler_count": filler_count,
        "filler_ratio": round(filler_ratio, 4),
        "filler_examples": filler_examples,
        "repetitions": reps,
        "avg_sentence_len": round(avg_sent_len, 1),
    }


# ══════════════════════════════════════════════════════════════════════════════
# COUCHE 2 — MÉTRIQUES DÉRIVÉES
# ══════════════════════════════════════════════════════════════════════════════

def _compute_rates(text_data: dict, vad_data: dict) -> dict:
    total_words  = text_data["total_words"]
    total_dur    = vad_data["total_duration_s"]
    speech_dur   = vad_data["speech_duration_s"]
    if total_dur <= 0:
        total_dur  = total_words / 2.5
        speech_dur = total_dur * 0.75
    return {
        "speaking_rate":     round(total_words / max(total_dur, 0.1), 2),
        "articulation_rate": round(total_words / max(speech_dur, 0.1), 2),
        "total_duration_s":  round(total_dur, 1),
        "speech_duration_s": round(speech_dur, 1),
    }


def _compute_fillers_per_min(filler_count: int, total_duration_s: float) -> float:
    minutes = max(total_duration_s / 60.0, 1/60.0)
    return round(filler_count / minutes, 2)


# ══════════════════════════════════════════════════════════════════════════════
# SCORING
# ══════════════════════════════════════════════════════════════════════════════

def _score_fillers(filler_ratio: float) -> float:
    if filler_ratio <= 0.0:   return 10.0
    if filler_ratio <= 0.04:  return round(10.0 - (filler_ratio/0.04)*2.5, 1)
    if filler_ratio <= 0.08:  return round(7.5 - ((filler_ratio-0.04)/0.04)*2.5, 1)
    if filler_ratio <= 0.12:  return round(5.0 - ((filler_ratio-0.08)/0.04)*3.0, 1)
    return max(1.0, round(2.0 - ((filler_ratio-0.12)/0.05), 1))


def _score_pauses(pauses_per_min: float, longest_pause_s: float) -> float:
    if pauses_per_min <= 1.5:   base = 10.0
    elif pauses_per_min <= 4.0: base = round(10.0 - ((pauses_per_min-1.5)/2.5)*2.5, 1)
    elif pauses_per_min <= 8.0: base = round(7.5 - ((pauses_per_min-4.0)/4.0)*3.0, 1)
    else:                       base = max(1.5, round(4.5 - ((pauses_per_min-8.0)/4.0)*3.0, 1))
    if longest_pause_s >= 3.0:  base = max(1.0, base - 2.0)
    elif longest_pause_s >= 2.0: base = max(1.0, base - 1.0)
    return round(base, 1)


def _score_speaking_rate(rate: float) -> float:
    if rate <= 0:                              return 5.0
    if RATE_IDEAL_MIN <= rate <= RATE_IDEAL_MAX: return 10.0
    if 1.5 <= rate < RATE_IDEAL_MIN:           return round(10.0 - ((RATE_IDEAL_MIN-rate)/0.5)*2.0, 1)
    if RATE_IDEAL_MAX < rate <= 4.5:           return round(10.0 - ((rate-RATE_IDEAL_MAX)/1.0)*2.5, 1)
    if rate < 1.5:                             return max(2.0, round(8.0 - ((1.5-rate)/1.0)*5.0, 1))
    return max(1.5, round(7.5 - ((rate-4.5)/1.0)*5.0, 1))


def _score_fluency(filler_ratio, pause_ratio, repetitions, total_words, pauses_per_min):
    base = _score_fillers(filler_ratio)
    rep_penalty   = min((repetitions / max(total_words, 1)) * 25, 2.5)
    pause_penalty = min(pauses_per_min / 8.0, 2.0)
    return max(1.0, round(min(base - rep_penalty - pause_penalty, 10.0), 1))


def _score_hesitation(filler_ratio, pauses_per_min, longest_pause_s,
                      repetitions, total_words, wavlm_hesitation=0.5, wavlm_available=False):
    filler_s = 1.0 - _score_fillers(filler_ratio) / 10.0
    rep_s    = min((repetitions / max(total_words, 1)) * 10, 1.0)
    pause_s  = min(pauses_per_min / 10.0, 1.0)
    long_s   = min(longest_pause_s / 4.0, 1.0)
    if wavlm_available:
        raw = filler_s*0.30 + rep_s*0.15 + pause_s*0.25 + long_s*0.15 + wavlm_hesitation*0.15
    else:
        raw = filler_s*0.353 + rep_s*0.176 + pause_s*0.294 + long_s*0.176
    return round(raw * 10.0, 1)


def _score_confidence(filler_ratio, pause_ratio, avg_sentence_len,
                      speaking_rate, pitch_variation, hesitation_score):
    base = 7.0
    if avg_sentence_len >= 10: base += 1.0
    elif avg_sentence_len >= 7: base += 0.5
    base -= min(filler_ratio * 18, 3.0)
    base -= min(pause_ratio * 4, 1.5)
    if RATE_IDEAL_MIN <= speaking_rate <= RATE_IDEAL_MAX: base += 0.5
    base += min(pitch_variation * 1.5, 1.0)
    base -= min((hesitation_score / 10.0) * 2.0, 2.0)
    return max(1.0, round(min(base, 10.0), 1))


def _score_engagement(energy_score, pitch_variation, speaking_rate,
                      monotonicity_score, wavlm_engagement=5.0, wavlm_available=False):
    e  = energy_score / 10.0
    p  = min(pitch_variation * 1.5, 1.0)
    r  = 1.0 if RATE_IDEAL_MIN <= speaking_rate <= RATE_IDEAL_MAX else 0.5
    m  = 1.0 - (monotonicity_score / 10.0)
    if wavlm_available:
        raw = e*0.25 + p*0.20 + r*0.15 + m*0.15 + (wavlm_engagement/10.0)*0.25
    else:
        raw = e*0.30 + p*0.25 + r*0.20 + m*0.25
    return max(1.0, round(min(raw * 10.0, 10.0), 1))


# ══════════════════════════════════════════════════════════════════════════════
# LABELS
# ══════════════════════════════════════════════════════════════════════════════

def _lbl(score, t=(4.0, 7.0), l=("faible","moyen","élevé")):
    return l[0] if score < t[0] else l[1] if score < t[1] else l[2]


# ══════════════════════════════════════════════════════════════════════════════
# FONCTION PRINCIPALE
# ══════════════════════════════════════════════════════════════════════════════

def analyze_voice(transcript: str, audio_bytes: bytes = None, audio_path: str = None) -> dict:
    """
    Analyse vocale enrichie — orchestrateur principal.

    Args:
        transcript  : Texte transcrit par Whisper (requis)
        audio_bytes : Bytes bruts de l'enregistrement (recommandé)
        audio_path  : Chemin fichier audio (alternatif)

    Returns:
        dict complet avec scores /10, métriques brutes, labels, engines utilisés.
    """

    # Valeurs par défaut
    empty = {
        "confidence":5.0,"fluency":5.0,"engagement":5.0,"hesitation_score":5.0,
        "speaking_rate":0.0,"articulation_rate":0.0,"fillers_per_min":0.0,
        "fillers_count":0,"pauses_per_min":0.0,"pauses_count":0,"longest_pause_s":0.0,
        "pitch_variation":0.0,"monotonicity_score":5.0,"energy_score":5.0,
        "labels":{"confidence":"—","fluency":"—","engagement":"—","hesitation":"—",
                  "prosody":"—","fillers":"—","pauses":"—","energy":"—"},
        "engines":{"vad":"none","prosody":"none","wavlm":False},
        "audio_available":False,"details":{},
        # rétrocompatibilité
        "pauses_label":"—","fillers_label":"—","energy_label":"—",
        "speaking_rate_score":5.0,"pauses_avg_s":0.0,
    }

    if not transcript or not transcript.strip():
        return empty

    # ── Couche 1 : texte ──────────────────────────────────────────────────────
    text = _analyze_text(transcript)

    # ── Résoudre audio bytes ──────────────────────────────────────────────────
    _audio = audio_bytes
    if _audio is None and audio_path:
        try:
            _audio = Path(audio_path).read_bytes()
        except Exception:
            pass

    # ── Couche 2A : VAD ───────────────────────────────────────────────────────
    _empty_vad = {"speech_duration_s":0.0,"total_duration_s":0.0,"pause_count":0,
                  "pause_list_s":[],"longest_pause_s":0.0,"avg_pause_s":0.0,
                  "pauses_per_min":0.0,"total_silence_s":0.0,"silence_ratio":0.0,"vad_engine":"none"}
    vad = analyze_vad(_audio) if _audio else _empty_vad

    # ── Couche 2B : Prosodie ──────────────────────────────────────────────────
    _empty_prosody = {"pitch_mean_hz":0.0,"pitch_std_hz":0.0,"pitch_variation":0.0,
                      "monotonicity_score":5.0,"energy_score":5.0,
                      "prosody_label":"—","prosody_engine":"none","details":{}}
    prosody = analyze_prosody(_audio) if _audio else _empty_prosody

    # ── Couche 3 : WavLM (optionnel) ──────────────────────────────────────────
    _empty_wavlm = {"engagement_score":5.0,"hesitation_raw":0.5,
                    "embedding_quality":0.0,"wavlm_available":False,"wavlm_engine":"none"}
    wavlm    = extract_wavlm_features(_audio) if _audio else _empty_wavlm
    wavlm_ok = wavlm.get("wavlm_available", False)

    audio_available = vad["vad_engine"] != "none" or prosody["prosody_engine"] != "none"

    # ── Métriques dérivées ────────────────────────────────────────────────────
    rates          = _compute_rates(text, vad)
    fillers_per_min = _compute_fillers_per_min(text["filler_count"], rates["total_duration_s"])

    # ── Scores ────────────────────────────────────────────────────────────────
    hesitation = _score_hesitation(
        text["filler_ratio"], vad["pauses_per_min"], vad["longest_pause_s"],
        text["repetitions"], text["total_words"],
        wavlm.get("hesitation_raw", 0.5), wavlm_ok,
    )
    fluency    = _score_fluency(
        text["filler_ratio"], vad["silence_ratio"],
        text["repetitions"], text["total_words"], vad["pauses_per_min"],
    )
    confidence = _score_confidence(
        text["filler_ratio"], vad["silence_ratio"],
        text["avg_sentence_len"], rates["speaking_rate"],
        prosody["pitch_variation"], hesitation,
    )
    engagement = _score_engagement(
        prosody["energy_score"], prosody["pitch_variation"],
        rates["speaking_rate"], prosody["monotonicity_score"],
        wavlm.get("engagement_score", 5.0), wavlm_ok,
    )
    rate_score     = _score_speaking_rate(rates["speaking_rate"])
    filler_score   = _score_fillers(text["filler_ratio"])
    pause_score    = _score_pauses(vad["pauses_per_min"], vad["longest_pause_s"])

    # Labels
    prosody_label = prosody["prosody_label"]
    if prosody_label not in ("monotone", "équilibré", "expressif"):
        prosody_label = "—"

    return {
        "confidence":         confidence,
        "fluency":            fluency,
        "engagement":         engagement,
        "hesitation_score":   hesitation,
        "speaking_rate":      rates["speaking_rate"],
        "articulation_rate":  rates["articulation_rate"],
        "fillers_per_min":    fillers_per_min,
        "fillers_count":      text["filler_count"],
        "pauses_per_min":     vad["pauses_per_min"],
        "pauses_count":       vad["pause_count"],
        "longest_pause_s":    vad["longest_pause_s"],
        "pitch_variation":    prosody["pitch_variation"],
        "monotonicity_score": prosody["monotonicity_score"],
        "energy_score":       prosody["energy_score"],
        "audio_available":    audio_available,
        "labels": {
            "confidence": _lbl(confidence,  (4,7), ("faible","moyenne","bonne")),
            "fluency":    _lbl(fluency,     (4,7), ("faible","correcte","bonne")),
            "engagement": _lbl(engagement,  (4,7), ("faible","moyen","élevé")),
            "hesitation": ("faible" if hesitation<3.5 else "modérée" if hesitation<6.5 else "forte"),
            "prosody":    prosody_label,
            "fillers":    _lbl(filler_score,(4,7), ("élevés","moyens","faibles")),
            "pauses":     _lbl(pause_score, (4,7), ("fréquentes","moyennes","faibles")),
            "energy":     _lbl(prosody["energy_score"],(4,7),("faible","moyenne","élevée")),
        },
        "engines": {
            "vad":     vad["vad_engine"],
            "prosody": prosody["prosody_engine"],
            "wavlm":   wavlm_ok,
        },
        # Rétrocompatibilité
        "pauses_label":        _lbl(pause_score,  (4,7), ("fréquentes","moyennes","faibles")),
        "fillers_label":       _lbl(filler_score, (4,7), ("élevés","moyens","faibles")),
        "energy_label":        _lbl(prosody["energy_score"],(4,7),("faible","moyenne","élevée")),
        "speaking_rate_score": rate_score,
        "pauses_avg_s":        vad["avg_pause_s"],
        "details": {
            "total_words":       text["total_words"],
            "filler_ratio":      text["filler_ratio"],
            "filler_examples":   text["filler_examples"],
            "repetitions":       text["repetitions"],
            "avg_sentence_len":  text["avg_sentence_len"],
            "duration_s":        rates["total_duration_s"],
            "speech_duration_s": rates["speech_duration_s"],
            "pause_ratio":       vad["silence_ratio"],
            "pause_total_s":     vad["total_silence_s"],
            "longest_pause_s":   vad["longest_pause_s"],
            "pause_list_s":      vad["pause_list_s"][:10],
            "pitch_mean_hz":     prosody["pitch_mean_hz"],
            "pitch_std_hz":      prosody["pitch_std_hz"],
            "pitch_min_hz":      prosody.get("details",{}).get("pitch_min_hz", 0.0),
            "pitch_max_hz":      prosody.get("details",{}).get("pitch_max_hz", 0.0),
            "intensity_mean":    prosody.get("details",{}).get("intensity_mean", 0.0),
            "wavlm_engagement":  wavlm.get("engagement_score", 5.0),
            "wavlm_hesitation":  wavlm.get("hesitation_raw", 0.5),
            "wavlm_available":   wavlm_ok,
            "vad_engine":        vad["vad_engine"],
            "prosody_engine":    prosody["prosody_engine"],
            "librosa_available": LIBROSA_AVAILABLE,
        },
    }