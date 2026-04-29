"""
test_audio_modules.py
----------------------
Script de diagnostic et test complet des modules audio AVA.

Lance depuis la racine du projet :
    python test_audio_modules.py

Ce script :
  1. Vérifie toutes les dépendances installées
  2. Diagnostique le bug WavLM
  3. Teste vad_utils, prosody_utils, wavlm_features
  4. Teste analyze_voice complet avec audio synthétique
  5. Affiche un rapport final clair

Aucune installation supplémentaire requise — tout est testé avec ce qui est dispo.
"""

import sys
import os
import wave
import struct
import math
import tempfile
from pathlib import Path

# ── Ajouter la racine du projet au path ───────────────────────────────────────
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SEPARATOR = "═" * 60


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — DIAGNOSTIC DÉPENDANCES
# ══════════════════════════════════════════════════════════════════════════════

def check_dependencies():
    print(f"\n{SEPARATOR}")
    print("  SECTION 1 — Dépendances installées")
    print(SEPARATOR)

    packages = {
        # (import_name, pip_name, obligatoire)
        "numpy":          ("numpy",           True),
        "librosa":        ("librosa",          True),
        "soundfile":      ("soundfile",        True),
        "webrtcvad":      ("webrtcvad-wheels", False),
        "parselmouth":    ("praat-parselmouth",False),
        "torch":          ("torch",            False),
        "transformers":   ("transformers",     False),
        "edge_tts":       ("edge-tts",         True),
        "elevenlabs":     ("elevenlabs",       True),
        "groq":           ("groq",             True),
        "streamlit":      ("streamlit",        True),
    }

    results = {}
    for import_name, (pip_name, required) in packages.items():
        try:
            mod = __import__(import_name)
            version = getattr(mod, "__version__", "?")
            print(f"  ✅ {import_name:<20} v{version}")
            results[import_name] = True
        except ImportError:
            tag = "⚠️ REQUIS" if required else "ℹ️ optionnel"
            print(f"  ❌ {import_name:<20} [{tag}]  →  pip install {pip_name}")
            results[import_name] = False

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — DIAGNOSTIC BUG WAVLM
# ══════════════════════════════════════════════════════════════════════════════

def diagnose_wavlm():
    print(f"\n{SEPARATOR}")
    print("  SECTION 2 — Diagnostic WavLM")
    print(SEPARATOR)

    try:
        import torch
        print(f"  ✅ torch importé — version {torch.__version__}")
    except ImportError:
        print("  ❌ torch non installé — WavLM impossible")
        print("     → pip install torch  (dans requirements.txt, décommenter #torch)")
        return

    try:
        from transformers import WavLMModel, AutoProcessor
        print("  ✅ transformers importé")
    except ImportError:
        print("  ❌ transformers non installé")
        print("     → pip install transformers>=4.30.0")
        return

    # Test du bug exact : expected str, bytes or os.PathLike object, not NoneType
    print("\n  Test chargement WavLM (microsoft/wavlm-base)...")
    print("  ⚠️  Ce test télécharge ~360 Mo si le modèle n'est pas en cache.")
    print("  Cache HuggingFace :", os.environ.get("HF_HOME", "~/.cache/huggingface"))

    try:
        processor = AutoProcessor.from_pretrained("microsoft/wavlm-base")
        print("  ✅ Processor chargé")
    except Exception as e:
        print(f"  ❌ Processor error : {e}")
        print("\n  DIAGNOSTIC du bug 'expected str, bytes or os.PathLike, not NoneType' :")
        print("  Ce bug vient d'un conflit entre WavLMModel et AutoProcessor.")
        print("  Fix : utiliser Wav2Vec2Processor au lieu de AutoProcessor.")
        print("  Le fix est déjà inclus dans wavlm_features.py v2 ci-dessous.")
        return

    try:
        model = WavLMModel.from_pretrained("microsoft/wavlm-base")
        model.eval()
        print("  ✅ Modèle WavLM chargé")
        print("  ✅ WavLM est opérationnel !")
    except Exception as e:
        print(f"  ❌ Modèle error : {e}")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3 — GÉNÉRATION AUDIO DE TEST
# ══════════════════════════════════════════════════════════════════════════════

def generate_test_audio(duration_s: float = 8.0, sr: int = 16000) -> bytes:
    """
    Génère un audio WAV synthétique avec :
    - parole simulée (onde sinusoïdale 220 Hz avec variation de fréquence)
    - 2 silences artificiels (pauses)
    Retourne les bytes WAV.
    """
    n_samples = int(duration_s * sr)
    samples = []

    for i in range(n_samples):
        t = i / sr
        # Silence aux instants 2.0–2.5s et 5.0–5.6s (pauses simulées)
        if 2.0 <= t <= 2.5 or 5.0 <= t <= 5.6:
            samples.append(0)
        else:
            # Variation de fréquence pour simuler la prosodie
            freq = 220 + 40 * math.sin(2 * math.pi * 0.5 * t)
            amplitude = 16000
            sample = int(amplitude * math.sin(2 * math.pi * freq * t))
            samples.append(max(-32767, min(32767, sample)))

    # Encoder en WAV PCM16
    import io
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack(f'<{len(samples)}h', *samples))
    return buf.getvalue()


TEST_TRANSCRIPT = (
    "Bonjour Docteur, je m'appelle Alia de VITAL SA. "
    "Je voulais vous présenter le Fersang, un produit pour la gestion du fer. "
    "Euh, c'est un complément alimentaire qui, euh, améliore l'absorption du fer. "
    "Est-ce que vous avez des patients avec des carences ?"
)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 4 — TEST VAD
# ══════════════════════════════════════════════════════════════════════════════

def test_vad(audio_bytes: bytes):
    print(f"\n{SEPARATOR}")
    print("  SECTION 4 — Test vad_utils")
    print(SEPARATOR)

    try:
        from ai_backend.audio.vad_utils import analyze_vad
        result = analyze_vad(audio_bytes)

        print(f"  Moteur VAD utilisé : {result['vad_engine']}")
        print(f"  Durée totale       : {result['total_duration_s']:.1f} s")
        print(f"  Durée parole       : {result['speech_duration_s']:.1f} s")
        print(f"  Pauses détectées   : {result['pause_count']}")
        print(f"  Pauses/min         : {result['pauses_per_min']:.1f}")
        print(f"  Pause la plus longue: {result['longest_pause_s']:.2f} s")
        print(f"  Ratio silence      : {result['silence_ratio']:.1%}")

        # Vérification que les 2 pauses synthétiques sont détectées
        expected_pauses = 2
        if result['pause_count'] >= expected_pauses:
            print(f"  ✅ Pauses correctement détectées ({result['pause_count']} >= {expected_pauses})")
        else:
            print(f"  ⚠️  Pauses sous-détectées ({result['pause_count']} < {expected_pauses})")

        return result

    except Exception as e:
        print(f"  ❌ Erreur vad_utils : {e}")
        import traceback; traceback.print_exc()
        return None


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 5 — TEST PROSODIE
# ══════════════════════════════════════════════════════════════════════════════

def test_prosody(audio_bytes: bytes):
    print(f"\n{SEPARATOR}")
    print("  SECTION 5 — Test prosody_utils")
    print(SEPARATOR)

    try:
        from ai_backend.audio.prosody_utils import analyze_prosody
        result = analyze_prosody(audio_bytes)

        print(f"  Moteur prosodie    : {result['prosody_engine']}")
        print(f"  Pitch moyen        : {result['pitch_mean_hz']:.1f} Hz")
        print(f"  Pitch std          : {result['pitch_std_hz']:.1f} Hz")
        print(f"  Variation pitch    : {result['pitch_variation']:.3f} (0=monotone, 1=expressif)")
        print(f"  Score monotonie    : {result['monotonicity_score']}/10")
        print(f"  Score énergie      : {result['energy_score']}/10")
        print(f"  Label prosodie     : {result['prosody_label']}")

        # Vérification : notre audio synthétique a une variation de fréquence
        if result['pitch_variation'] > 0.0:
            print(f"  ✅ Variation pitch détectée")
        else:
            print(f"  ⚠️  Variation pitch = 0 (audio trop court ou moteur indispo)")

        return result

    except Exception as e:
        print(f"  ❌ Erreur prosody_utils : {e}")
        import traceback; traceback.print_exc()
        return None


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 6 — TEST WAVLM (si disponible)
# ══════════════════════════════════════════════════════════════════════════════

def test_wavlm(audio_bytes: bytes):
    print(f"\n{SEPARATOR}")
    print("  SECTION 6 — Test wavlm_features")
    print(SEPARATOR)

    try:
        from ai_backend.audio.wavlm_features import extract_wavlm_features, is_wavlm_available
        
        if not is_wavlm_available():
            print("  ℹ️  WavLM non disponible (torch/transformers non installés)")
            print("     → pour activer : pip install torch transformers")
            print("     → décommenter #torch et #transformers dans requirements.txt")
            return None

        print("  Chargement WavLM (peut prendre 10-30s la première fois)...")
        result = extract_wavlm_features(audio_bytes)

        print(f"  WavLM disponible   : {result['wavlm_available']}")
        print(f"  Moteur             : {result['wavlm_engine']}")
        print(f"  Score engagement   : {result['engagement_score']}/10")
        print(f"  Hésitation brute   : {result['hesitation_raw']:.3f}")
        print(f"  Qualité embedding  : {result['embedding_quality']:.2f}")

        if result['wavlm_available']:
            print("  ✅ WavLM opérationnel !")
        else:
            print("  ❌ WavLM a échoué malgré torch installé")

        return result

    except Exception as e:
        print(f"  ❌ Erreur wavlm_features : {e}")
        import traceback; traceback.print_exc()
        return None


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 7 — TEST ANALYZE_VOICE COMPLET
# ══════════════════════════════════════════════════════════════════════════════

def test_analyze_voice(audio_bytes: bytes, transcript: str):
    print(f"\n{SEPARATOR}")
    print("  SECTION 7 — Test analyze_voice (orchestrateur)")
    print(SEPARATOR)

    try:
        from ai_backend.audio.voice_analysis_bo1 import analyze_voice
        result = analyze_voice(transcript=transcript, audio_bytes=audio_bytes)

        print(f"\n  {'─'*40}")
        print(f"  SCORES PRINCIPAUX")
        print(f"  {'─'*40}")
        print(f"  💪 Confiance        : {result['confidence']}/10  ({result['labels']['confidence']})")
        print(f"  🌊 Fluidité         : {result['fluency']}/10  ({result['labels']['fluency']})")
        print(f"  🔥 Engagement       : {result['engagement']}/10  ({result['labels']['engagement']})")
        print(f"  😰 Hésitation       : {result['hesitation_score']}/10  ({result['labels']['hesitation']})")

        print(f"\n  {'─'*40}")
        print(f"  MÉTRIQUES AUDIO")
        print(f"  {'─'*40}")
        print(f"  ⚡ Débit parole      : {result['speaking_rate']} mots/sec")
        print(f"  ✍️  Articulation      : {result['articulation_rate']} mots/sec")
        print(f"  ⏸️  Pauses/min        : {result['pauses_per_min']}")
        print(f"  ⏱️  Pause max         : {result['longest_pause_s']} s")
        print(f"  🗣️  Fillers/min       : {result['fillers_per_min']}  ({result['fillers_count']} détectés)")
        print(f"  🎵 Variation pitch   : {result['pitch_variation']:.3f}")
        print(f"  📊 Prosodie          : {result['labels']['prosody']}")
        print(f"  🔋 Énergie           : {result['energy_score']}/10  ({result['labels']['energy']})")

        print(f"\n  {'─'*40}")
        print(f"  MOTEURS UTILISÉS")
        print(f"  {'─'*40}")
        engines = result.get('engines', {})
        print(f"  VAD      : {engines.get('vad', '?')}")
        print(f"  Prosodie : {engines.get('prosody', '?')}")
        print(f"  WavLM    : {'✅ actif' if engines.get('wavlm') else '❌ inactif (optionnel)'}")
        print(f"  Audio dispo : {result['audio_available']}")

        # Vérification fillers (transcript contient 2x "euh")
        expected_fillers = 2
        if result['fillers_count'] >= expected_fillers:
            print(f"\n  ✅ Fillers détectés : {result['fillers_count']} (attendu ≥ {expected_fillers})")
        else:
            print(f"\n  ⚠️  Fillers : {result['fillers_count']} (attendu ≥ {expected_fillers})")

        return result

    except Exception as e:
        print(f"  ❌ Erreur analyze_voice : {e}")
        import traceback; traceback.print_exc()
        return None


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 8 — RAPPORT FINAL
# ══════════════════════════════════════════════════════════════════════════════

def print_final_report(deps: dict, vad_ok: bool, prosody_ok: bool, wavlm_ok, voice_ok: bool):
    print(f"\n{SEPARATOR}")
    print("  RAPPORT FINAL")
    print(SEPARATOR)

    # Niveau de couverture
    audio_libs = all(deps.get(k, False) for k in ["librosa", "soundfile", "numpy"])
    vad_advanced = deps.get("webrtcvad", False)
    prosody_advanced = deps.get("parselmouth", False)
    ml_layer = deps.get("torch", False) and deps.get("transformers", False)

    print("\n  Couverture par couche :")
    print(f"  Couche 1 (texte)        : ✅ toujours actif")
    print(f"  Couche 2A (VAD)         : {'✅ webrtcvad (précis)' if vad_advanced else '⚠️ librosa (fallback)'  if audio_libs else '❌ indispo'}")
    print(f"  Couche 2B (prosodie)    : {'✅ parselmouth/Praat' if prosody_advanced else '⚠️ librosa pyin (fallback)' if audio_libs else '❌ indispo'}")
    print(f"  Couche 3 (WavLM ML)     : {'✅ actif' if ml_layer else '❌ optionnel (torch non installé)'}")

    print("\n  Pipeline global :")
    print(f"  analyze_voice()         : {'✅ opérationnel' if voice_ok else '❌ erreur'}")

    if not audio_libs:
        print("\n  ⚠️  Action requise — installer les libs audio :")
        print("     pip install librosa soundfile")

    if not vad_advanced:
        print("\n  ℹ️  Pour VAD précis (webrtcvad) :")
        print("     pip install webrtcvad-wheels")

    if not prosody_advanced:
        print("\n  ℹ️  Pour prosodie Praat (pitch précis) :")
        print("     pip install praat-parselmouth")

    if not ml_layer:
        print("\n  ℹ️  Pour WavLM (engagement ML) :")
        print("     pip install torch transformers")
        print("     (décommenter dans requirements.txt)")

    print(f"\n{SEPARATOR}\n")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print(f"\n{'═'*60}")
    print("  AVA — Test & Diagnostic modules audio")
    print(f"{'═'*60}")
    print(f"  Python : {sys.version.split()[0]}")
    print(f"  Racine : {ROOT}")

    # 1. Dépendances
    deps = check_dependencies()

    # 2. Diagnostic WavLM
    diagnose_wavlm()

    # 3. Générer audio de test
    print(f"\n{SEPARATOR}")
    print("  SECTION 3 — Génération audio de test")
    print(SEPARATOR)
    try:
        audio_bytes = generate_test_audio(duration_s=8.0, sr=16000)
        print(f"  ✅ Audio synthétique généré : {len(audio_bytes)} bytes (~8s, 16kHz, mono PCM16)")
        print(f"  Transcript de test : '{TEST_TRANSCRIPT[:60]}...'")
        print(f"  Fillers attendus   : 2 ('euh')")
        print(f"  Pauses attendues   : 2 (à t=2.0s et t=5.0s)")
    except Exception as e:
        print(f"  ❌ Erreur génération audio : {e}")
        audio_bytes = None

    # 4–7. Tests modules
    vad_result     = test_vad(audio_bytes) if audio_bytes else None
    prosody_result = test_prosody(audio_bytes) if audio_bytes else None
    wavlm_result   = test_wavlm(audio_bytes) if audio_bytes else None
    voice_result   = test_analyze_voice(audio_bytes, TEST_TRANSCRIPT) if audio_bytes else None

    # 8. Rapport final
    print_final_report(
        deps=deps,
        vad_ok=vad_result is not None,
        prosody_ok=prosody_result is not None,
        wavlm_ok=wavlm_result,
        voice_ok=voice_result is not None,
    )