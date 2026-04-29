"""
ai_backend/audio/wavlm_features.py
-------------------------------------
Extraction de features audio avancées via WavLM (Microsoft).

Stratégie : Option B — WavLM OPTIONNEL.
  - Si disponible : extrait des embeddings audio → enrichit les scores
  - Si absent     : fallback transparent sur heuristiques existantes

WavLM est utilisé uniquement comme EXTRACTEUR DE FEATURES, sans fine-tuning.
On utilise le modèle pré-entraîné "microsoft/wavlm-base" (94M params, ~360 Mo).

Rôle des embeddings WavLM dans l'analyse vocale :
  - Capturer la "texture" acoustique au-delà des heuristiques
  - Estimer un engagement perçu via statistiques sur les embeddings
  - Détecter l'hésitation globale (clustering des frames hésitantes)
  - Préparer le terrain pour une classification future (sans l'implémenter)

Architecture :
  1. Charger WavLM une seule fois (@cached)
  2. Extraire embeddings de la couche cachée 6 (compromis précision/vitesse)
  3. Calculer statistiques descriptives → scores heuristiques

Install (optionnel) :
    pip install transformers torch torchaudio

Usage :
    from ai_backend.audio.wavlm_features import extract_wavlm_features
    features = extract_wavlm_features(audio_bytes=b"...")
    # features["engagement_score"]  : float /10
    # features["hesitation_raw"]    : float 0–1
    # features["wavlm_available"]   : bool
"""

import io
import numpy as np

# ── Détection WavLM ───────────────────────────────────────────────────────────
WAVLM_AVAILABLE = False
_wavlm_model    = None
_wavlm_processor = None

try:
    import torch
    from transformers import WavLMModel, AutoProcessor
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False

# WavLM model ID (base = léger, pas de fine-tuning nécessaire)
WAVLM_MODEL_ID   = "microsoft/wavlm-base"
WAVLM_LAYER      = 6      # couche cachée à extraire (0-based, parmi 12)
WAVLM_TARGET_SR  = 16000  # WavLM attend du 16kHz


# ══════════════════════════════════════════════════════════════════════════════
# CHARGEMENT MODÈLE (singleton lazy)
# ══════════════════════════════════════════════════════════════════════════════

def _load_wavlm():
    """
    Charge WavLM une seule fois en mémoire (singleton).
    Retourne (model, processor) ou (None, None) si échec.
    """
    global _wavlm_model, _wavlm_processor, WAVLM_AVAILABLE

    if _wavlm_model is not None:
        return _wavlm_model, _wavlm_processor

    if not TORCH_AVAILABLE:
        return None, None

    try:
        print(f"[WavLM] Chargement du modèle {WAVLM_MODEL_ID}...")

        # FIX : AutoProcessor échoue sur wavlm-base avec
        # "expected str, bytes or os.PathLike object, not NoneType"
        # car il tente de charger un tokenizer qui n'existe pas pour ce modèle.
        # Solution : utiliser Wav2Vec2FeatureExtractor directement.
        try:
            from transformers import Wav2Vec2FeatureExtractor
            processor = Wav2Vec2FeatureExtractor.from_pretrained(WAVLM_MODEL_ID)
        except Exception:
            # Fallback sur AutoProcessor si le fix ne marche pas
            processor = AutoProcessor.from_pretrained(WAVLM_MODEL_ID)

        model = WavLMModel.from_pretrained(WAVLM_MODEL_ID)
        model.eval()  # mode inférence uniquement

        _wavlm_model     = model
        _wavlm_processor = processor
        WAVLM_AVAILABLE  = True
        print(f"[WavLM] ✅ Modèle chargé ({WAVLM_MODEL_ID})")
        return model, processor

    except Exception as e:
        print(f"[WavLM] ⚠️ Chargement impossible: {e}")
        return None, None


# ══════════════════════════════════════════════════════════════════════════════
# EXTRACTION AUDIO
# ══════════════════════════════════════════════════════════════════════════════

def _load_audio_16k(audio_bytes: bytes) -> np.ndarray:
    """
    Charge audio_bytes en numpy float32 mono @ 16kHz (requis par WavLM).
    """
    if not LIBROSA_AVAILABLE:
        return None
    try:
        y, _ = librosa.load(io.BytesIO(audio_bytes), sr=WAVLM_TARGET_SR, mono=True)
        return y
    except Exception as e:
        print(f"[WavLM] Audio load error: {e}")
        return None


# ══════════════════════════════════════════════════════════════════════════════
# EXTRACTION FEATURES
# ══════════════════════════════════════════════════════════════════════════════

def _extract_embeddings(y: np.ndarray, model, processor) -> np.ndarray:
    """
    Extrait les hidden states de la couche WAVLM_LAYER.
    Retourne un tableau (T, 768) ou None si échec.

    T = nombre de frames temporelles (~50 frames/seconde avec WavLM-base)
    768 = dimension des hidden states (WavLM-base)
    """
    try:
        import torch

        # WavLM accepte des séquences de max ~30s pour éviter OOM
        max_samples = WAVLM_TARGET_SR * 30
        y_trunc = y[:max_samples]

        # Wav2Vec2FeatureExtractor et AutoProcessor ont la même API ici
        inputs = processor(
            y_trunc,
            sampling_rate=WAVLM_TARGET_SR,
            return_tensors="pt",
            padding=True,
        )

        with torch.no_grad():
            outputs = model(
                input_values=inputs["input_values"],
                output_hidden_states=True,
            )

        # Récupérer la couche choisie
        hidden = outputs.hidden_states[WAVLM_LAYER]  # shape: (1, T, 768)
        embeddings = hidden.squeeze(0).numpy()        # shape: (T, 768)
        return embeddings

    except Exception as e:
        print(f"[WavLM] Embedding extraction error: {e}")
        return None


# ══════════════════════════════════════════════════════════════════════════════
# SCORES HEURISTIQUES À PARTIR DES EMBEDDINGS
# ══════════════════════════════════════════════════════════════════════════════

def _score_engagement_from_embeddings(embeddings: np.ndarray) -> float:
    """
    Heuristique d'engagement à partir des embeddings WavLM.

    Principe :
    - Embeddings très similaires frame à frame → voix monotone/désengagée
    - Forte variation inter-frames → voix dynamique/engagée

    Métrique : moyenne des cosine distances entre frames consécutives.
    Normalisation : 0.05–0.35 range typique → score /10.
    """
    if embeddings is None or len(embeddings) < 2:
        return 5.0

    # Normaliser chaque frame
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1e-9, norms)
    e_norm = embeddings / norms

    # Cosine similarity entre frames consécutives
    cosine_sims = np.sum(e_norm[:-1] * e_norm[1:], axis=1)
    # Distance = 1 - similarity
    cosine_dists = 1.0 - cosine_sims
    mean_dist = float(np.mean(cosine_dists))

    # Normaliser [0.05, 0.35] → [0, 1] → score /10
    MIN_DIST, MAX_DIST = 0.03, 0.30
    norm = (mean_dist - MIN_DIST) / (MAX_DIST - MIN_DIST)
    norm = max(0.0, min(norm, 1.0))
    score = round(2.0 + norm * 8.0, 1)  # range [2, 10]

    return score


def _score_hesitation_from_embeddings(embeddings: np.ndarray) -> float:
    """
    Heuristique d'hésitation à partir de la variance locale des embeddings.

    Principe :
    - Segments d'hésitation (euh, pauses remplies) ont des embeddings instables
    - Haute variance locale → hésitation probable

    Retourne un score brut 0–1 (plus élevé = plus d'hésitation perçue).
    """
    if embeddings is None or len(embeddings) < 4:
        return 0.5

    # Variance sur fenêtres glissantes de 4 frames (~80ms)
    window = 4
    variances = []
    for i in range(0, len(embeddings) - window, window):
        chunk = embeddings[i:i + window]
        variances.append(float(np.mean(np.var(chunk, axis=0))))

    if not variances:
        return 0.5

    mean_var = float(np.mean(variances))

    # Normalisation heuristique : 0.001–0.020 range typique
    MIN_VAR, MAX_VAR = 0.001, 0.020
    norm = (mean_var - MIN_VAR) / (MAX_VAR - MIN_VAR)
    hesitation_raw = max(0.0, min(norm, 1.0))

    return round(hesitation_raw, 3)


# ══════════════════════════════════════════════════════════════════════════════
# API PUBLIQUE
# ══════════════════════════════════════════════════════════════════════════════

_EMPTY_WAVLM = {
    "engagement_score":  5.0,   # /10
    "hesitation_raw":    0.5,   # 0–1
    "embedding_quality": 0.0,   # ratio frames extraites
    "wavlm_available":   False,
    "wavlm_engine":      "none",
}


def extract_wavlm_features(audio_bytes: bytes) -> dict:
    """
    Extrait des features avancées via WavLM (optionnel).
    Si WavLM n'est pas disponible, retourne des valeurs neutres.

    Args:
        audio_bytes : bytes bruts de l'audio

    Returns:
        dict avec engagement_score, hesitation_raw, wavlm_available.
    """
    if not audio_bytes:
        return _EMPTY_WAVLM.copy()

    model, processor = _load_wavlm()
    if model is None:
        return _EMPTY_WAVLM.copy()

    y = _load_audio_16k(audio_bytes)
    if y is None:
        return _EMPTY_WAVLM.copy()

    embeddings = _extract_embeddings(y, model, processor)
    if embeddings is None:
        return _EMPTY_WAVLM.copy()

    engagement  = _score_engagement_from_embeddings(embeddings)
    hesitation  = _score_hesitation_from_embeddings(embeddings)
    quality     = round(min(len(embeddings) / 150.0, 1.0), 2)  # 150 frames ≈ 3s = référence

    return {
        "engagement_score":  engagement,
        "hesitation_raw":    hesitation,
        "embedding_quality": quality,
        "wavlm_available":   True,
        "wavlm_engine":      WAVLM_MODEL_ID,
    }


def is_wavlm_available() -> bool:
    """Vérifie si WavLM peut être chargé (torch + transformers installés)."""
    return TORCH_AVAILABLE and LIBROSA_AVAILABLE