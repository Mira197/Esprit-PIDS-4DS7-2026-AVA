"""
frontendstreamlit/pages/1_BO1_training.py
------------------------------------------
Interface Streamlit pour AVA — Mode 1 : Training & Simulation
Version enrichie avec la couche "Training ciblé" + Mode Vocal.

Structure :
  Tab 1 : Simulation complète (avec toggle Texte / Vocal)
  Tab 2 : Entraînement ciblé (quiz, flashcards, micro-sim)
  Tab 3 : Ma progression (gamification)
"""

import os
import json
import sys
import random
import tempfile
from pathlib import Path

import streamlit as st
from groq import Groq
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

# Imports existants
from ai_backend.rag.query.query_bo1_medical import retrieve
from ai_backend.prompts.system_prompts import get_doctor_system_prompt
from ai_backend.scoring.scorer import score_visit, get_coach_advice
from ai_backend.scoring.pdf_report import generate_session_report

# Imports nouveaux training
from ai_backend.training.recommendations import get_recommendations, get_recommendation_summary
from ai_backend.training.quiz_generator import get_product_quiz, get_situational_quiz, get_mixed_quiz
from ai_backend.training.flashcards import get_flashcards, get_flashcard_stats
from ai_backend.training.micro_sim import MICROSIM_MODES, get_microsim_prompt, get_microsim_scoring_note
from ai_backend.training.gamification import (
    default_state, update_progress, get_level_info, get_summary, BADGES
)
from ai_backend.training.ai_generator import (
    generate_flashcards as ai_gen_flashcards,
    generate_quiz as ai_gen_quiz,
    cache_stats, clear_cache,
)

# ── Import Audio (nouveaux modules) ──────────────────────────────────────────
from ai_backend.audio.stt_bo1 import transcribe_bytes
from ai_backend.audio.voice_analysis_bo1 import analyze_voice
from ai_backend.audio.tts_bo1 import (
    text_to_speech_bytes,
    get_voice_for_style,
    is_tts_available,
    get_tts_engine,
)

load_dotenv()

# ── Helper flashcard navigation ───────────────────────────────────────────────
def _advance_flashcard(idx: int, total: int):
    if idx + 1 < total:
        st.session_state.fc_index += 1
    else:
        st.session_state.fc_index = 0  # boucle
    st.session_state.fc_revealed = False
    st.rerun()


st.set_page_config(
    page_title="AVA — Formation VM | VITAL SA",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.main-header {
    background: linear-gradient(135deg, #1a5276, #2980b9);
    color: white;
    padding: 1.5rem 2rem;
    border-radius: 10px;
    margin-bottom: 1.5rem;
}
.metric-card {
    background: #f8f9fa;
    border-left: 4px solid #2980b9;
    padding: 0.8rem 1rem;
    border-radius: 5px;
    margin: 0.3rem 0;
}
.score-good { color: #27ae60; font-weight: bold; }
.score-avg  { color: #f39c12; font-weight: bold; }
.score-bad  { color: #e74c3c; font-weight: bold; }
.feedback-box {
    background: linear-gradient(135deg, #f8fbff, #eaf4fc);
    border: 1px solid #d4e6f1;
    padding: 1.2rem;
    border-radius: 10px;
    margin-top: 1rem;
    color: #1b2631;
}
.flashcard-front {
    background: linear-gradient(135deg, #1a5276, #2471a3);
    color: white;
    padding: 2rem;
    border-radius: 12px;
    min-height: 120px;
    text-align: center;
}
.flashcard-back {
    background: #eaf4fc;
    border: 2px solid #2980b9;
    padding: 2rem;
    border-radius: 12px;
    min-height: 120px;
    color: #1b2631;
}
.rec-card {
    background: #fff9e6;
    border-left: 4px solid #f39c12;
    padding: 1rem;
    border-radius: 8px;
    margin: 0.5rem 0;
    color: #1b2631;
}
.badge-pill {
    display: inline-block;
    background: #eaf4fc;
    border: 1px solid #aed6f1;
    border-radius: 20px;
    padding: 4px 12px;
    margin: 3px;
    font-size: 0.85em;
}
.vocal-box {
    background: linear-gradient(135deg, #f0fff4, #e8f8f0);
    border: 2px dashed #27ae60;
    border-radius: 12px;
    padding: 1rem 1.2rem;
    margin: 0.5rem 0;
}
.voice-analysis-box {
    background: linear-gradient(135deg, #f4f6f9, #eaf0fb);
    border: 1px solid #aed6f1;
    border-radius: 12px;
    padding: 1rem 1.2rem;
    margin: 0.8rem 0;
    color: #1b2631;
}
.voice-metric-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 4px 0;
    border-bottom: 1px solid #e8edf3;
    font-size: 0.92em;
}
.voice-metric-row:last-child { border-bottom: none; }
.voice-metric-label { color: #555; }
.voice-metric-value { font-weight: 600; color: #1a5276; }
.badge-green  { background:#27ae60; color:white; padding:2px 8px; border-radius:10px; font-size:0.8em; }
.badge-orange { background:#f39c12; color:white; padding:2px 8px; border-radius:10px; font-size:0.8em; }
.badge-red    { background:#e74c3c; color:white; padding:2px 8px; border-radius:10px; font-size:0.8em; }
.transcription-box {
    background: #fefefe;
    border-left: 4px solid #27ae60;
    padding: 0.6rem 0.8rem;
    border-radius: 6px;
    font-style: italic;
    color: #1b2631;
    margin: 0.4rem 0;
}
</style>
""", unsafe_allow_html=True)


# ── Session state ─────────────────────────────────────────────────────────────
def init_session():
    defaults = {
        # Simulation (existant)
        "messages": [],
        "simulation_active": False,
        "score_data": None,
        "coach_feedback": None,
        "visit_count": 0,
        "context": "",
        "config": {},
        # Training (existant)
        "quiz_questions": [],
        "quiz_index": 0,
        "quiz_answered": {},
        "quiz_score": 0,
        "flashcards": [],
        "fc_index": 0,
        "fc_revealed": False,
        # Micro-sim (existant)
        "microsim_messages": [],
        "microsim_active": False,
        "microsim_mode": None,
        "microsim_score": None,
        # Gamification (existant)
        "gamification": default_state(),
        # Recommendations
        "recommendations": [],
        # ── VOCAL (nouveau) ──────────────────────────────────────────────────
        # Langue de la session — verrouillée pour toute la session
        "session_language": "fr",
        "vocal_mode": False,
        "autoplay_audio": True,
        # vocal_messages : [{role, content, audio_bytes?}]
        # Séparé de messages[] pour garder la logique texte intacte
        "vocal_messages": [],
        # Clé incrémentale pour forcer le re-render de st.audio_input
        # après chaque traitement → permet de re-enregistrer
        "audio_input_key": 0,
        # Hash du dernier audio traité — évite le double-processing
        "last_audio_hash": None,
        # Analyse vocale — résultats stockés après chaque enregistrement
        # Accumulés tour par tour : liste de dicts par échange vocal du VM
        "voice_analyses": [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_session()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://via.placeholder.com/200x60?text=VITAL+SA", width=200)
    st.title("⚙️ Configuration")

    api_key = st.text_input(
        "🔑 Clé API Groq",
        value=os.getenv("GROQ_API_KEY", ""),
        type="password",
    )

    elevenlabs_api_key = st.text_input(
        "🎙️ Clé API ElevenLabs",
        value=os.getenv("ELEVENLABS_API_KEY", ""),
        type="password",
        help="Optionnel. Si renseignée, active la voix ElevenLabs (ultra-naturelle). Sinon, edge-tts est utilisé.",
    )

    # Afficher le moteur TTS actif
    _active_engine = get_tts_engine(elevenlabs_api_key or None)
    if _active_engine == "elevenlabs":
        st.success("🎙️ Voix : **ElevenLabs** (naturelle)", icon="✅")
    elif _active_engine == "edge-tts":
        st.info("🔈 Voix : **edge-tts** (fallback)", icon="ℹ️")
    else:
        st.warning("⚠️ Aucun moteur TTS — `pip install edge-tts`")

    st.divider()
    # ── Sélecteur de langue ──────────────────────────────────────────────────
    st.subheader("🌐 Langue de la session")
    _lang_options = {"🇫🇷 Français": "fr", "🇬🇧 English": "en", "🇹🇳 العربية": "ar"}
    _lang_label = st.selectbox(
        "Langue",
        list(_lang_options.keys()),
        index=list(_lang_options.values()).index(st.session_state.session_language),
        key="lang_selector",
        help="Verrouille la langue pour toute la session : médecin, scoring et feedback.",
        label_visibility="collapsed",
    )
    # Mise à jour uniquement si la simulation n'est pas en cours
    if not st.session_state.simulation_active:
        st.session_state.session_language = _lang_options[_lang_label]

    _lang_flag = {"fr": "🇫🇷 Français", "en": "🇬🇧 English", "ar": "🇹🇳 العربية"}.get(
        st.session_state.session_language, "🇫🇷 Français"
    )
    st.caption(f"Langue active : **{_lang_flag}**")
    if st.session_state.simulation_active:
        st.caption("⚠️ Langue verrouillée pendant la simulation.")

    st.divider()
    st.subheader("👨‍⚕️ Profil du médecin")
    doctor_name = st.text_input("Nom", value="Salem Trabelsi")
    doctor_specialty = st.selectbox(
        "Spécialité",
        ["Médecin Généraliste (MG)", "Pédiatre", "Gynécologue", "ORL", "Dermatologue"]
    )
    doctor_style = st.selectbox(
        "Style",
        ["Analysant (orienté preuves)", "Contrôlant (peu de temps)",
         "Facilitant (relationnel)", "Promouvant (innovation)"]
    )

    st.divider()
    st.subheader("💊 Produit")
    product_focus = st.text_input("Produit", value="Fersang")

    st.divider()
    st.subheader("🎯 Niveau")
    difficulty = st.radio("Niveau AVA", ["Débutant", "Junior", "Confirmé", "Expert"], index=1)

    visit_format = st.selectbox(
        "Format", ["Flash (20-60s)", "Standard (2-4 min)", "Approfondie (5-8 min)"]
    )

    st.divider()
    # Progression rapide dans la sidebar
    gami = st.session_state.gamification
    level_info = get_level_info(gami)
    cur = level_info["current"]
    st.caption(f"{cur['icon']} **{cur['name']}** — {level_info['points']} pts")
    st.progress(level_info["progress_pct"] / 100)
    if level_info["next"]:
        st.caption(f"Prochain niveau : {level_info['next']['name']} "
                   f"({level_info['next']['min_points']} pts)")


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1 style="margin:0">🩺 AVA — Formation & Simulation</h1>
    <p style="margin:0.3rem 0 0 0; opacity:0.9">Mode Training | VITAL SA</p>
</div>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# TABS PRINCIPAUX
# ══════════════════════════════════════════════════════════════════════════════
tab_sim, tab_training, tab_progress = st.tabs([
    "🩺 Simulation complète",
    "🎓 Entraînement ciblé",
    "📈 Ma progression",
])


# ══════════════════════════════════════════════════════════════════════════════
# HELPER : pipeline LLM commun (texte ou vocal utilisent le même)
# ══════════════════════════════════════════════════════════════════════════════
def _run_llm_pipeline(user_text: str) -> str:
    """
    Appelle RAG + LLM et stocke la réponse dans messages[].
    Retourne le texte de réponse du médecin.
    """
    st.session_state.messages.append({"role": "user", "content": user_text})

    cfg      = st.session_state.config
    language = st.session_state.get("session_language", "fr")

    system_prompt = get_doctor_system_prompt(
        doctor_profile=f"{cfg.get('doctor_name', 'Trabelsi')}, {cfg.get('doctor_specialty', 'MG')}",
        doctor_style=cfg.get("doctor_style", "Analysant"),
        difficulty=cfg.get("difficulty", "Junior"),
        context=st.session_state.context,
        visit_format=cfg.get("visit_format", "Standard (2-4 min)"),
        doctor_specialty=cfg.get("doctor_specialty", "Médecin Généraliste (MG)"),
        language=language,
    )
    groq_client = Groq(api_key=api_key)
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=400,
        messages=[
            {"role": "system", "content": system_prompt},
            *st.session_state.messages,
        ],
    )
    assistant_msg = response.choices[0].message.content
    # Stocker dans messages[] pour scoring
    st.session_state.messages.append({"role": "assistant", "content": assistant_msg})
    return assistant_msg


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 : SIMULATION COMPLÈTE
# ══════════════════════════════════════════════════════════════════════════════
with tab_sim:
    col_chat, col_info = st.columns([2, 1])

    with col_info:
        st.subheader("📋 Brief de visite")
        if product_focus:
            st.info(f"""
**Produit**: {product_focus}  
**Médecin**: Dr. {doctor_name}  
**Spécialité**: {doctor_specialty}  
**Style**: {doctor_style}  
**Difficulté**: {difficulty}  
**Format**: {visit_format}
            """)

        with st.expander("📖 Les 6 étapes (rappel)"):
            st.markdown("""
1. **Introduction** — Permission + gestion du temps
2. **Sondage** — 2-4 questions + écoute
3. **Synthèse** — QARE
4. **Objections** — A-C-R-V
5. **Argumentation** — Besoin→Avantage→Preuve→Usage
6. **Conclusion** — BIP + micro-engagement
            """)

        if st.session_state.score_data and "error" not in st.session_state.score_data:
            sd = st.session_state.score_data
            st.subheader("🏆 Résultats")
            score = sd.get("score_global", 0)
            color_class = "score-good" if score >= 8 else "score-avg" if score >= 6 else "score-bad"
            st.markdown(f"**Score global** : <span class='{color_class}'>{score}/10</span>",
                        unsafe_allow_html=True)
            st.markdown(f"**Niveau détecté** : `{sd.get('niveau_detecte', 'N/A')}`")

            with st.expander("📊 Scores détaillés"):
                scores = sd.get("scores", {})
                score_labels = {
                    "preparation": "Préparation",
                    "ouverture_permission": "Ouverture/Permission",
                    "gestion_temps": "Gestion du temps",
                    "sondage": "Sondage",
                    "ecoute_active": "Écoute active",
                    "synthese": "Synthèse (QARE)",
                    "argumentation": "Argumentation",
                    "preuves": "Preuves",
                    "gestion_objections": "Gestion objections",
                    "adaptation_profil": "Adaptation profil",
                    "closing_engagement": "Closing & engagement",
                    "crm_tracabilite": "CRM/traçabilité",
                    "conformite_prudence": "Conformité",
                    "resilience_terrain": "Résilience terrain",
                }
                for key, label in score_labels.items():
                    val = scores.get(key, 0)
                    bar = "🟢" if val >= 8 else "🟡" if val >= 6 else "🔴"
                    st.write(f"{bar} **{label}**: {val}/10")

            if sd.get("points_forts"):
                with st.expander("✅ Points forts"):
                    for pt in sd["points_forts"]:
                        st.success(pt)

            if sd.get("points_ameliorer"):
                with st.expander("📈 Points à améliorer"):
                    for pt in sd["points_ameliorer"]:
                        st.warning(f"**{pt['critere']}**\n\n{pt['observation']}\n\n💡 *{pt['action']}*")

            # ── Recommandations automatiques ──────────────────────────────
            recs = get_recommendations(sd, max_recs=3)
            if recs:
                st.subheader("💡 Exercices recommandés")
                for rec in recs:
                    deficit_label = f"Score : {rec['score']:.1f}/10"
                    st.markdown(
                        f"<div class='rec-card'>"
                        f"{rec['icon']} <strong>{rec['label']}</strong><br>"
                        f"<small>{rec['description']}</small><br>"
                        f"<small style='color:#888'>{deficit_label}</small>"
                        f"</div>",
                        unsafe_allow_html=True
                    )
                st.caption("👆 Rendez-vous dans l'onglet **Entraînement ciblé** pour ces exercices.")

        if st.session_state.coach_feedback:
            st.subheader("🎓 Feedback Coach")
            st.markdown(f'<div class="feedback-box">{st.session_state.coach_feedback}</div>',
                        unsafe_allow_html=True)

        # ── Analyse Vocale Enrichie ───────────────────────────────────────────
        voice_analyses = st.session_state.get("voice_analyses", [])
        if voice_analyses and st.session_state.vocal_mode:
            st.subheader("🎤 Analyse vocale avancée")

            # Agréger sur tous les tours du VM
            def _avg(key):
                vals = [a[key] for a in voice_analyses if isinstance(a.get(key), (int, float))]
                return round(sum(vals) / len(vals), 1) if vals else 0.0

            last = voice_analyses[-1]

            avg_confidence    = _avg("confidence")
            avg_fluency       = _avg("fluency")
            avg_engagement    = _avg("engagement")
            avg_hesitation    = _avg("hesitation_score")
            avg_rate          = _avg("speaking_rate")
            avg_art_rate      = _avg("articulation_rate")
            avg_rate_score    = _avg("speaking_rate_score")
            avg_energy        = _avg("energy_score")
            avg_fillers_min   = _avg("fillers_per_min")
            avg_pauses_min    = _avg("pauses_per_min")
            avg_longest       = _avg("longest_pause_s")
            avg_pitch_var     = _avg("pitch_variation")
            avg_mono          = _avg("monotonicity_score")
            total_fillers     = sum(a.get("fillers_count", 0) for a in voice_analyses)
            total_pauses      = sum(a.get("pauses_count", 0) for a in voice_analyses)
            engines           = last.get("engines", {})
            lbls              = last.get("labels", {})

            # Badge helpers
            def _badge(score):
                cls = "badge-green" if score >= 7 else "badge-orange" if score >= 5 else "badge-red"
                return f"<span class='{cls}'>{score}/10</span>"

            def _badge_lbl(label, good=("faibles","faible","bonne","élevé","équilibré","expressif")):
                cls = "badge-green" if label in good else "badge-orange" if label in ("moyens","moyennes","moyen","moyenne","correcte","équilibré","modérée") else "badge-red"
                return f"<span class='{cls}'>{label}</span>"

            # Indicateur moteurs utilisés
            engine_info = []
            if engines.get("vad") not in ("none", ""):
                engine_info.append(f"VAD: {engines['vad']}")
            if engines.get("prosody") not in ("none", ""):
                engine_info.append(f"Prosodie: {engines['prosody']}")
            if engines.get("wavlm"):
                engine_info.append("WavLM: ✅")
            engine_str = " &nbsp;|&nbsp; ".join(engine_info) if engine_info else "Analyse texte seule"

            st.markdown(f"""
<div class="voice-analysis-box">
<p style="font-size:0.78em;color:#888;margin:0 0 0.8rem 0">Moteurs : {engine_str}</p>

<div style="display:grid;grid-template-columns:1fr 1fr;gap:0.4rem;">

<div class="voice-metric-row">
  <span class="voice-metric-label">💪 Confiance</span>
  <span class="voice-metric-value">{_badge(avg_confidence)} {_badge_lbl(lbls.get("confidence","—"))}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">🌊 Fluidité</span>
  <span class="voice-metric-value">{_badge(avg_fluency)} {_badge_lbl(lbls.get("fluency","—"))}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">🔥 Engagement</span>
  <span class="voice-metric-value">{_badge(avg_engagement)} {_badge_lbl(lbls.get("engagement","—"))}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">😰 Hésitation</span>
  <span class="voice-metric-value">{_badge_lbl(lbls.get("hesitation","—"), ("faible",))} ({avg_hesitation}/10)</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">⏸️ Pauses/min</span>
  <span class="voice-metric-value">{avg_pauses_min} &nbsp;{_badge_lbl(lbls.get("pauses","—"), ("faibles",))}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">⏱️ Pause max</span>
  <span class="voice-metric-value">{avg_longest} s</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">🗣️ Fillers/min</span>
  <span class="voice-metric-value">{avg_fillers_min} ({total_fillers} total) &nbsp;{_badge_lbl(lbls.get("fillers","—"), ("faibles",))}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">⚡ Débit parole</span>
  <span class="voice-metric-value">{avg_rate} mots/sec &nbsp;{_badge(avg_rate_score)}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">✍️ Articulation</span>
  <span class="voice-metric-value">{avg_art_rate} mots/sec (parole nette)</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">🎵 Variation pitch</span>
  <span class="voice-metric-value">{avg_pitch_var:.2f} &nbsp;{_badge_lbl(lbls.get("prosody","—"), ("expressif","équilibré"))}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">📊 Prosodie</span>
  <span class="voice-metric-value">{_badge_lbl(lbls.get("prosody","—"), ("expressif","équilibré"))}</span>
</div>
<div class="voice-metric-row">
  <span class="voice-metric-label">🔋 Énergie</span>
  <span class="voice-metric-value">{_badge(avg_energy)} {_badge_lbl(lbls.get("energy","—"), ("élevée","moyenne"))}</span>
</div>

</div>
</div>
""", unsafe_allow_html=True)

            if not last.get("audio_available"):
                st.caption("ℹ️ Analyse texte uniquement. Pour les métriques audio : `pip install librosa webrtcvad-wheels praat-parselmouth`")

            with st.expander("🔍 Détails bruts"):
                import json as _json
                st.code(_json.dumps(last.get("details", {}), indent=2, ensure_ascii=False), language="json")

    # ══════════════════════════════════════════════════════════════════════════
    # COLONNE CHAT PRINCIPALE
    # ══════════════════════════════════════════════════════════════════════════
    with col_chat:

        # ── Boutons d'action ──────────────────────────────────────────────────
        btn_col1, btn_col2, btn_col3, btn_col4 = st.columns(4)

        with btn_col1:
            if st.button("🚀 Démarrer", type="primary", use_container_width=True):
                if not api_key:
                    st.error("❌ Entrez votre clé API Groq.")
                else:
                    query = f"{product_focus} {doctor_specialty} visite médicale argumentation objection"
                    context = retrieve(query)
                    st.session_state.config = {
                        "doctor_name": doctor_name,
                        "doctor_specialty": doctor_specialty,
                        "doctor_style": doctor_style.split(" (")[0],
                        "difficulty": difficulty,
                        "product_focus": product_focus,
                        "visit_format": visit_format,
                        "language": st.session_state.get("session_language", "fr"),
                    }
                    st.session_state.context = context
                    st.session_state.messages = []
                    st.session_state.simulation_active = True
                    st.session_state.score_data = None
                    st.session_state.coach_feedback = None
                    st.session_state.vocal_messages = []
                    st.session_state.last_audio_hash = None
                    st.session_state.audio_input_key += 1
                    st.session_state.voice_analyses = []
                    st.session_state.visit_count += 1
                    st.success(f"✅ Simulation #{st.session_state.visit_count} démarrée !")
                    st.rerun()

        with btn_col2:
            if st.button("📊 Évaluer", use_container_width=True,
                         disabled=len(st.session_state.messages) < 4):
                if not api_key:
                    st.error("❌ Entrez votre clé API Groq.")
                else:
                    with st.spinner("🔍 AVA analyse..."):
                        _lang = st.session_state.get("session_language", "fr")
                        score = score_visit(
                            st.session_state.messages, api_key,
                            difficulty=st.session_state.config.get("difficulty", "Junior"),
                            visit_format=st.session_state.config.get("visit_format", "Standard (2-4 min)"),
                            language=_lang,
                        )
                        st.session_state.score_data = score
                        if "error" not in score:
                            coach = get_coach_advice(score, st.session_state.messages, api_key, language=_lang)
                            st.session_state.coach_feedback = coach
                            st.session_state.gamification = update_progress(
                                st.session_state.gamification,
                                event="simulation_complete",
                                score=score.get("score_global", 0),
                                scores=score.get("scores", {}),
                            )
                    st.session_state.simulation_active = False
                    st.rerun()

        with btn_col3:
            pdf_ready = (
                st.session_state.score_data is not None
                and "error" not in st.session_state.score_data
            )
            if pdf_ready:
                with st.spinner("📄 Génération PDF..."):
                    try:
                        pdf_bytes = generate_session_report(
                            score_data=st.session_state.score_data,
                            messages=st.session_state.messages,
                            config=st.session_state.config,
                            coach_feedback=st.session_state.coach_feedback or "",
                            visit_number=st.session_state.visit_count,
                        )
                        from datetime import datetime
                        date_slug = datetime.now().strftime("%Y%m%d_%H%M")
                        filename = f"rapport_AVA_{date_slug}.pdf"
                        st.download_button(
                            "📥 Télécharger PDF", pdf_bytes, filename,
                            mime="application/pdf", use_container_width=True,
                        )
                    except Exception as e:
                        st.error(f"❌ Erreur PDF : {e}")
            else:
                st.button("📄 PDF", use_container_width=True, disabled=True)

        with btn_col4:
            if st.button("🔄 Reset", use_container_width=True):
                st.session_state.messages = []
                st.session_state.simulation_active = False
                st.session_state.score_data = None
                st.session_state.coach_feedback = None
                st.session_state.vocal_messages = []
                st.session_state.last_audio_hash = None
                st.session_state.audio_input_key += 1
                st.session_state.voice_analyses = []
                st.rerun()

        st.divider()

        # ══════════════════════════════════════════════════════════════════════
        # TOGGLE MODE TEXTE / VOCAL  ← NOUVEAU
        # ══════════════════════════════════════════════════════════════════════
        tts_ok = is_tts_available(elevenlabs_api_key or None)

        mode_col, opt_col = st.columns([2, 2])
        with mode_col:
            mode_choice = st.radio(
                "🎙️ Mode d'interaction",
                ["💬 Texte", "🎤 Vocal"],
                horizontal=True,
                key="mode_toggle",
                help="Le mode Vocal nécessite edge-tts (pip install edge-tts) et une clé Groq pour Whisper.",
            )
            st.session_state.vocal_mode = (mode_choice == "🎤 Vocal")

        with opt_col:
            if st.session_state.vocal_mode:
                st.session_state.autoplay_audio = st.checkbox(
                    "🔊 Lecture auto de la réponse",
                    value=st.session_state.autoplay_audio,
                    key="autoplay_toggle",
                )
                if not tts_ok:
                    st.warning("⚠️ edge-tts non installé : `pip install edge-tts`  \nLa transcription STT fonctionnera quand même.")

        st.divider()

        # ══════════════════════════════════════════════════════════════════════
        # AFFICHAGE DU CHAT
        # En mode texte : affiche messages[]
        # En mode vocal : affiche vocal_messages[] avec audio inline
        # ══════════════════════════════════════════════════════════════════════
        chat_container = st.container(height=450)
        with chat_container:
            # Sélectionner la bonne liste de messages selon le mode
            display_msgs = (
                st.session_state.vocal_messages
                if st.session_state.vocal_mode
                else st.session_state.messages
            )

            if not display_msgs:
                st.markdown("""
                <div style="text-align:center; color:#aaa; margin-top:5rem;">
                🩺 <strong>Démarrez la simulation</strong> puis introduisez-vous comme lors d'une vraie visite.<br>
                <em>Ex: "Bonjour Docteur, Prénom NOM - VITAL SA. Je fais très court..."</em>
                </div>
                """, unsafe_allow_html=True)
            else:
                for msg_idx, msg in enumerate(display_msgs):
                    if msg["role"] == "user":
                        with st.chat_message("user", avatar="👔"):
                            st.write(f"**Vous (VM):** {msg['content']}")
                    else:
                        with st.chat_message("assistant", avatar="🩺"):
                            st.write(
                                f"**Dr. {st.session_state.config.get('doctor_name', 'Médecin')}:** "
                                f"{msg['content']}"
                            )
                            # En mode vocal : afficher le player audio inline pour chaque réponse
                            # autoplay uniquement sur le dernier message (dernier index assistant)
                            if st.session_state.vocal_mode and msg.get("audio_bytes"):
                                is_last = (msg_idx == len(display_msgs) - 1)
                                st.audio(
                                    msg["audio_bytes"],
                                    format="audio/mp3",
                                    autoplay=(is_last and st.session_state.autoplay_audio),
                                )

        # ══════════════════════════════════════════════════════════════════════
        # INPUT — MODE TEXTE (inchangé)
        # ══════════════════════════════════════════════════════════════════════
        if st.session_state.simulation_active and not st.session_state.vocal_mode:
            user_input = st.chat_input("Votre message au médecin...", key="chat_sim")
            if user_input:
                with st.spinner("Dr. répond..."):
                    try:
                        _run_llm_pipeline(user_input)
                    except Exception as e:
                        st.error(f"Erreur API Groq: {e}")
                st.rerun()

        # ══════════════════════════════════════════════════════════════════════
        # INPUT — MODE VOCAL
        # Architecture calquée sur BO3 de référence :
        #   • audio_input avec clé dynamique → re-render forcé après chaque tour
        #   • hash de déduplication correct  → pas de double traitement
        #   • messages vocaux séparés        → vocal_messages[] avec audio_bytes
        #   • audio affiché inline dans le chat (pas en dehors)
        # ══════════════════════════════════════════════════════════════════════
        elif st.session_state.simulation_active and st.session_state.vocal_mode:

            st.markdown('<div class="vocal-box">', unsafe_allow_html=True)
            st.caption("🎤 Appuyez sur le bouton micro, parlez, puis relâchez.")

            # Clé dynamique = le widget est recréé après chaque tour
            # → le bouton micro est réinitialisé → on peut re-enregistrer
            audio_data = st.audio_input(
                "Parler au médecin",
                key=f"audio_recorder_{st.session_state.audio_input_key}",
            )

            if audio_data is not None:
                audio_bytes_raw = audio_data.read()
                audio_hash = hash(audio_bytes_raw)

                # Éviter le double-traitement du même enregistrement
                if audio_hash != st.session_state.last_audio_hash:
                    st.session_state.last_audio_hash = audio_hash

                    progress_placeholder = st.empty()
                    progress_placeholder.info("🔄 Transcription en cours (Whisper)...")

                    try:
                        # ── STT ────────────────────────────────────────────
                        user_text = transcribe_bytes(
                            audio_bytes=audio_bytes_raw,
                            filename="recording.wav",
                            api_key=api_key,
                            language=st.session_state.get("session_language", "fr"),
                        )

                        if not user_text.strip():
                            progress_placeholder.warning(
                                "⚠️ Transcription vide — réessayez en parlant plus fort."
                            )
                        else:
                            progress_placeholder.info(
                                f"📝 Transcrit : *« {user_text} »* — Dr. répond..."
                            )

                            # ── Analyse vocale (nouveau) ────────────────────
                            # Analyse lancée en parallèle de la transcription
                            # audio_bytes_raw déjà disponible ici
                            try:
                                voice_data = analyze_voice(
                                    transcript=user_text,
                                    audio_bytes=audio_bytes_raw,
                                )
                                st.session_state.voice_analyses.append(voice_data)
                            except Exception as ve:
                                print(f"[VoiceAnalysis] {ve}")

                            # ── Stocker message VM dans vocal_messages (display uniquement) ─
                            # Note : messages[] est géré par _run_llm_pipeline pour le scoring
                            vm_msg = {"role": "user", "content": user_text}

                            # ── Pipeline LLM (réutilisation pipeline existant) ──
                            try:
                                assistant_msg = _run_llm_pipeline(user_text)
                            except Exception as e:
                                progress_placeholder.error(f"❌ Erreur LLM : {e}")
                                st.session_state.audio_input_key += 1
                                st.rerun()

                            # ── TTS ────────────────────────────────────────
                            audio_response_bytes = None
                            el_key = elevenlabs_api_key or None
                            if tts_ok:
                                progress_placeholder.info("🔊 Synthèse vocale...")
                                # ── Mapping voix par langue ─────────────────────
                                # ElevenLabs : UNIQUEMENT voix PREMADE (plan free)
                                # "ar" → Sarah (EXAVITQu4vr4xnSDxMaL) + eleven_multilingual_v2
                                #         supporte l'arabe nativement, voix premade gratuite
                                # IMPORTANT : GLRyn2pNxpZ4FAjmlY3z = Voice Library → 402 sur plan free
                                _VOICE_BY_LANG_EL = {
                                    "fr": None,                      # auto via get_voice_for_style
                                    "en": "EXAVITQu4vr4xnSDxMaL",   # Sarah — premade ✅
                                    "ar": "EXAVITQu4vr4xnSDxMaL",   # Sarah — multilingual_v2 parle arabe ✅
                                }
                                # edge-tts : voix arabes Microsoft Neural
                                _VOICE_BY_LANG_EDGE = {
                                    "fr": None,                      # auto via get_voice_for_style
                                    "en": "en-GB-SoniaNeural",       # féminine anglaise ✅
                                    "ar": "ar-SA-ZariyahNeural",     # féminine arabe Saudi ✅
                                }
                                # Fallback edge-tts si ElevenLabs échoue pour l'arabe
                                _EDGE_FALLBACK = {
                                    "ar": "ar-SA-ZariyahNeural",
                                    "en": "en-GB-SoniaNeural",
                                    "fr": "fr-FR-DeniseNeural",
                                }

                                session_lang = st.session_state.get("session_language", "fr")
                                active_engine = get_tts_engine(el_key)

                                # Résoudre la voix selon langue et moteur
                                if session_lang != "fr":
                                    if active_engine == "elevenlabs":
                                        voice = _VOICE_BY_LANG_EL[session_lang]
                                    else:
                                        voice = _VOICE_BY_LANG_EDGE[session_lang]
                                else:
                                    voice = get_voice_for_style(
                                        st.session_state.config.get("doctor_style", "Analysant"),
                                        engine=active_engine,
                                    )

                                # Tentative TTS avec fallback edge-tts explicite pour l'arabe
                                try:
                                    audio_response_bytes = text_to_speech_bytes(
                                        assistant_msg,
                                        voice=voice,
                                        elevenlabs_api_key=el_key,
                                        is_ava=False,
                                    )
                                except Exception as e_el:
                                    # ElevenLabs a échoué → forcer edge-tts avec voix correcte
                                    print(f"[TTS] ElevenLabs failed ({e_el}), trying edge-tts fallback")
                                    try:
                                        edge_voice = _EDGE_FALLBACK.get(session_lang, "fr-FR-HenriNeural")
                                        audio_response_bytes = text_to_speech_bytes(
                                            assistant_msg,
                                            voice=edge_voice,
                                            elevenlabs_api_key=None,  # force edge-tts
                                            is_ava=False,
                                        )
                                    except Exception as e_edge:
                                        progress_placeholder.warning(f"⚠️ TTS indisponible : {e_edge}")

                            # ── Stocker réponse dans vocal_messages avec audio ──
                            # Ajouter les deux messages (VM + médecin) ensemble, seulement si succès
                            st.session_state.vocal_messages.append(vm_msg)
                            st.session_state.vocal_messages.append({
                                "role": "assistant",
                                "content": assistant_msg,
                                "audio_bytes": audio_response_bytes,
                            })

                            progress_placeholder.empty()

                            # ── Incrémenter la clé → force re-render audio_input ──
                            # Le widget est recréé "vide" → le VM peut re-enregistrer
                            st.session_state.audio_input_key += 1
                            st.rerun()

                    except Exception as e:
                        progress_placeholder.error(f"❌ Erreur STT : {e}")
                        st.session_state.audio_input_key += 1

            st.markdown('</div>', unsafe_allow_html=True)

        # ── État simulation inactive ──────────────────────────────────────────
        else:
            if not st.session_state.simulation_active:
                if st.session_state.messages:
                    st.info("💡 Simulation terminée. Cliquez sur **Évaluer** ou **Démarrer** pour une nouvelle.")
                else:
                    st.info("👆 Cliquez sur **Démarrer** pour commencer.")

    st.divider()
    c1, c2, c3 = st.columns(3)
    with c1:
        st.caption(f"🗣️ Échanges: {len(st.session_state.messages)}")
    with c2:
        st.caption(f"🔁 Simulations: {st.session_state.visit_count}")
    with c3:
        if st.session_state.score_data and "score_global" in st.session_state.score_data:
            st.caption(f"🏆 Dernier score: {st.session_state.score_data['score_global']}/10")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 : ENTRAÎNEMENT CIBLÉ (inchangé)
# ══════════════════════════════════════════════════════════════════════════════
with tab_training:
    train_mode = st.radio(
        "Mode d'entraînement",
        ["📝 Quiz produits", "🎭 Quiz situationnel", "🃏 Flashcards", "⚡ Micro-simulation"],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.divider()

    # ── Quiz produits ─────────────────────────────────────────────────────────
    if train_mode == "📝 Quiz produits":
        st.subheader("📝 Quiz Produits VITAL")

        col_cfg, col_quiz = st.columns([1, 3])
        with col_cfg:
            n_questions = st.number_input("Nombre de questions", 3, 15, 5)
            if st.button("🎲 Générer un quiz", type="primary", use_container_width=True):
                if not api_key:
                    st.warning("⚠️ Clé API Groq requise pour la génération IA.")
                    st.session_state.quiz_questions = get_product_quiz(n=n_questions)
                else:
                    with st.spinner("🤖 Génération IA en cours..."):
                        try:
                            result = ai_gen_quiz(
                                quiz_type="produit",
                                n=n_questions,
                                api_key=api_key,
                            )
                            st.session_state.quiz_questions = result
                        except Exception:
                            st.session_state.quiz_questions = get_product_quiz(n=n_questions)
                st.session_state.quiz_index = 0
                st.session_state.quiz_answered = {}
                st.session_state.quiz_score = 0
                st.rerun()

        with col_quiz:
            questions = st.session_state.quiz_questions
            if not questions:
                st.info("👈 Configurez et générez un quiz.")
            else:
                idx = st.session_state.quiz_index
                answered = st.session_state.quiz_answered

                if idx < len(questions):
                    q = questions[idx]
                    st.markdown(f"**Question {idx + 1}/{len(questions)}**")
                    st.markdown(f"### {q.get('question', '')}")
                    choices = q.get("choices", [])
                    if choices:
                        choice = st.radio("Votre réponse :", choices, key=f"quiz_{idx}")
                        if st.button("✅ Valider", key=f"val_{idx}"):
                            correct = q.get("correct_answer", "")
                            is_ok = choice.strip() == correct.strip()
                            answered[idx] = {"choice": choice, "correct": is_ok}
                            if is_ok:
                                st.session_state.quiz_score += 1
                            st.session_state.quiz_answered = answered
                            st.session_state.quiz_index += 1
                            st.rerun()
                    if idx in answered:
                        r = answered[idx]
                        if r["correct"]:
                            st.success(f"✅ Correct ! {q.get('explanation', '')}")
                        else:
                            st.error(f"❌ Incorrect. Bonne réponse : **{q.get('correct_answer', '')}**\n\n{q.get('explanation', '')}")
                else:
                    total = len(questions)
                    score_q = st.session_state.quiz_score
                    pct = int(score_q / total * 100) if total else 0
                    color = "score-good" if pct >= 70 else "score-avg" if pct >= 50 else "score-bad"
                    st.markdown(f"## Résultat : <span class='{color}'>{score_q}/{total} ({pct}%)</span>", unsafe_allow_html=True)
                    if st.button("🔄 Nouveau quiz"):
                        st.session_state.quiz_questions = []
                        st.session_state.quiz_index = 0
                        st.session_state.quiz_answered = {}
                        st.session_state.quiz_score = 0
                        st.rerun()

    # ── Quiz situationnel ─────────────────────────────────────────────────────
    elif train_mode == "🎭 Quiz situationnel":
        st.subheader("🎭 Quiz Situationnel")
        col_cfg, col_quiz = st.columns([1, 3])
        with col_cfg:
            n_sit = st.number_input("Nombre de scénarios", 3, 10, 4)
            if st.button("🎲 Générer scénarios", type="primary", use_container_width=True):
                if not api_key:
                    st.session_state.quiz_questions = get_situational_quiz(n=n_sit)
                else:
                    with st.spinner("🤖 Génération IA..."):
                        try:
                            result = ai_gen_quiz(quiz_type="situationnel", n=n_sit, api_key=api_key)
                            st.session_state.quiz_questions = result
                        except Exception:
                            st.session_state.quiz_questions = get_situational_quiz(n=n_sit)
                st.session_state.quiz_index = 0
                st.session_state.quiz_answered = {}
                st.session_state.quiz_score = 0
                st.rerun()

        with col_quiz:
            questions = st.session_state.quiz_questions
            if not questions:
                st.info("👈 Générez des scénarios.")
            else:
                idx = st.session_state.quiz_index
                answered = st.session_state.quiz_answered
                if idx < len(questions):
                    q = questions[idx]
                    st.markdown(f"**Scénario {idx + 1}/{len(questions)}**")
                    st.markdown(f"### {q.get('question', q.get('scenario', ''))}")
                    choices = q.get("choices", [])
                    if choices:
                        choice = st.radio("Votre réponse :", choices, key=f"sit_{idx}")
                        if st.button("✅ Valider", key=f"sitval_{idx}"):
                            correct = q.get("correct_answer", "")
                            is_ok = choice.strip() == correct.strip()
                            answered[idx] = {"choice": choice, "correct": is_ok}
                            if is_ok:
                                st.session_state.quiz_score += 1
                            st.session_state.quiz_answered = answered
                            st.session_state.quiz_index += 1
                            st.rerun()
                else:
                    total = len(questions)
                    sc = st.session_state.quiz_score
                    pct = int(sc / total * 100) if total else 0
                    color = "score-good" if pct >= 70 else "score-avg" if pct >= 50 else "score-bad"
                    st.markdown(f"## Résultat : <span class='{color}'>{sc}/{total} ({pct}%)</span>", unsafe_allow_html=True)
                    if st.button("🔄 Nouveau quiz situationnel"):
                        st.session_state.quiz_questions = []
                        st.session_state.quiz_index = 0
                        st.session_state.quiz_answered = {}
                        st.session_state.quiz_score = 0
                        st.rerun()

    # ── Flashcards ────────────────────────────────────────────────────────────
    elif train_mode == "🃏 Flashcards":
        st.subheader("🃏 Flashcards Produits VITAL")
        col_cfg, col_card = st.columns([1, 2])
        with col_cfg:
            fc_topic = st.selectbox("Thème", ["Produit", "Objections", "Méthode", "Mixte"])
            if st.button("🃏 Charger flashcards", type="primary", use_container_width=True):
                if not api_key:
                    st.session_state.flashcards = get_flashcards(topic=fc_topic.lower())
                else:
                    with st.spinner("🤖 Génération IA..."):
                        try:
                            result = ai_gen_flashcards(topic=fc_topic.lower(), api_key=api_key)
                            st.session_state.flashcards = result
                        except Exception:
                            st.session_state.flashcards = get_flashcards(topic=fc_topic.lower())
                st.session_state.fc_index = 0
                st.session_state.fc_revealed = False
                st.rerun()

            if st.session_state.flashcards:
                stats = get_flashcard_stats(st.session_state.flashcards)
                st.metric("Total", stats.get("total", 0))

        with col_card:
            cards = st.session_state.flashcards
            if not cards:
                st.info("👈 Chargez des flashcards.")
            else:
                idx = st.session_state.fc_index
                total = len(cards)
                card = cards[idx % total]
                st.caption(f"Carte {idx + 1} / {total}")

                if not st.session_state.fc_revealed:
                    st.markdown(
                        f'<div class="flashcard-front">❓ {card.get("question", card.get("front", ""))}</div>',
                        unsafe_allow_html=True
                    )
                    if st.button("👁️ Révéler", use_container_width=True):
                        st.session_state.fc_revealed = True
                        st.rerun()
                else:
                    st.markdown(
                        f'<div class="flashcard-front">❓ {card.get("question", card.get("front", ""))}</div>',
                        unsafe_allow_html=True
                    )
                    st.markdown(
                        f'<div class="flashcard-back">✅ {card.get("answer", card.get("back", ""))}</div>',
                        unsafe_allow_html=True
                    )
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.button("✅ Je savais", use_container_width=True):
                            _advance_flashcard(idx, total)
                    with c2:
                        if st.button("🔄 À revoir", use_container_width=True):
                            _advance_flashcard(idx, total)

    # ── Micro-simulation ──────────────────────────────────────────────────────
    elif train_mode == "⚡ Micro-simulation":
        st.subheader("⚡ Micro-simulation Ciblée")

        col_cfg, col_chat = st.columns([1, 2])

        with col_cfg:
            mode_labels = {v["label"]: k for k, v in MICROSIM_MODES.items()}
            selected_label = st.selectbox(
                "Mode",
                list(mode_labels.keys()),
            )
            selected_mode = mode_labels[selected_label]
            mode_info = MICROSIM_MODES[selected_mode]

            st.info(f"{mode_info['icon']} {mode_info['description']}\n\n⏱️ {mode_info['duration']}")

            if st.button("🚀 Démarrer cet exercice", type="primary", use_container_width=True):
                if not api_key:
                    st.error("❌ Clé API Groq requise.")
                else:
                    st.session_state.microsim_messages = []
                    st.session_state.microsim_active = True
                    st.session_state.microsim_mode = selected_mode
                    st.session_state.microsim_score = None
                    st.rerun()

            if st.session_state.microsim_active:
                if st.button("⏹️ Terminer & évaluer", use_container_width=True,
                             disabled=len(st.session_state.microsim_messages) < 2):
                    if api_key:
                        from ai_backend.scoring.scorer import score_visit
                        with st.spinner("Évaluation..."):
                            note = get_microsim_scoring_note(st.session_state.microsim_mode)
                            score = score_visit(
                                st.session_state.microsim_messages,
                                api_key,
                                difficulty=difficulty,
                            )
                            st.session_state.microsim_score = score
                            st.session_state.microsim_active = False
                            if "error" not in score:
                                mode_key = st.session_state.microsim_mode
                                st.session_state.gamification = update_progress(
                                    st.session_state.gamification,
                                    event="microsim_complete",
                                    mode=mode_key,
                                )
                        st.rerun()

                if st.button("🔄 Reset exercice", use_container_width=True):
                    st.session_state.microsim_messages = []
                    st.session_state.microsim_active = False
                    st.session_state.microsim_score = None
                    st.rerun()

            if st.session_state.microsim_score and "error" not in st.session_state.microsim_score:
                ms = st.session_state.microsim_score
                focus = MICROSIM_MODES.get(
                    st.session_state.microsim_mode, {}
                ).get("focus", "")
                focus_score = ms.get("scores", {}).get(focus, 0)
                color = "score-good" if focus_score >= 7 else "score-avg" if focus_score >= 5 else "score-bad"
                st.markdown(
                    f"**Score {mode_info['icon']} {selected_label}** : "
                    f"<span class='{color}'>{focus_score}/10</span>",
                    unsafe_allow_html=True
                )
                if focus_score >= 7:
                    st.success("✅ Exercice réussi !")
                else:
                    st.warning("⚠️ À retravailler. Recommencez cet exercice.")

        with col_chat:
            if not st.session_state.microsim_active and not st.session_state.microsim_messages:
                st.info("👈 Choisissez un mode et démarrez l'exercice.")
            else:
                chat_ms = st.container(height=400)
                with chat_ms:
                    for msg in st.session_state.microsim_messages:
                        if msg["role"] == "user":
                            with st.chat_message("user", avatar="👔"):
                                st.write(msg["content"])
                        else:
                            with st.chat_message("assistant", avatar="🩺"):
                                st.write(msg["content"])

                if st.session_state.microsim_active:
                    ms_input = st.chat_input("Votre message...", key="chat_microsim")
                    if ms_input:
                        st.session_state.microsim_messages.append(
                            {"role": "user", "content": ms_input}
                        )
                        system = get_microsim_prompt(
                            mode=st.session_state.microsim_mode,
                            product=product_focus,
                            difficulty=difficulty,
                        )
                        client = Groq(api_key=api_key)
                        with st.spinner("..."):
                            try:
                                resp = client.chat.completions.create(
                                    model="llama-3.3-70b-versatile",
                                    max_tokens=250,
                                    messages=[
                                        {"role": "system", "content": system},
                                        *st.session_state.microsim_messages,
                                    ],
                                )
                                reply = resp.choices[0].message.content
                                st.session_state.microsim_messages.append(
                                    {"role": "assistant", "content": reply}
                                )
                            except Exception as e:
                                st.error(f"Erreur: {e}")
                        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 : PROGRESSION (inchangé)
# ══════════════════════════════════════════════════════════════════════════════
with tab_progress:
    gami = st.session_state.gamification
    summary = get_summary(gami)

    st.subheader("📈 Ma progression AVA")

    level_info = summary["level"]
    cur = level_info["current"]
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Niveau", f"{cur['icon']} {cur['name']}")
    with col2:
        st.metric("Points", level_info["points"])
    with col3:
        st.metric("Simulations", summary["simulations"])
    with col4:
        best = summary["best_score"]
        st.metric("Meilleur score", f"{best}/10" if best else "—")

    if level_info["next"]:
        pct = level_info["progress_pct"]
        st.caption(f"Progression vers {level_info['next']['icon']} {level_info['next']['name']}")
        st.progress(pct / 100, text=f"{pct}%")

    st.divider()

    st.subheader("🏅 Badges obtenus")
    badges = summary["badges"]
    if badges:
        badges_html = " ".join(
            f"<span class='badge-pill'>{b['icon']} {b['label']}</span>"
            for b in badges
        )
        st.markdown(badges_html, unsafe_allow_html=True)
    else:
        st.caption("Aucun badge encore. Complétez votre première simulation !")

    all_badge_ids = set(BADGES.keys())
    earned_ids = set(gami.get("badges_earned", []))
    remaining = all_badge_ids - earned_ids
    if remaining:
        with st.expander("🔒 Badges à débloquer"):
            for bid in remaining:
                b = BADGES.get(bid, {})
                st.caption(f"{b.get('icon', '')} {b.get('label', '')} — {b.get('condition', '')}")

    st.divider()

    st.subheader("📊 Progression par compétence")
    competences = summary["competences"]
    comp_labels = {
        "ouverture_permission": "Ouverture / Permission",
        "gestion_objections": "Gestion des objections",
        "argumentation": "Argumentation",
        "closing_engagement": "Closing & engagement",
        "sondage": "Sondage",
        "preuves": "Preuves & crédibilité",
    }

    trend_icons = {"improving": "📈", "declining": "📉", "stable": "➡️", "no_data": "—"}

    for comp_key, comp_label in comp_labels.items():
        data = competences.get(comp_key, {})
        avg = data.get("average")
        trend = data.get("trend", "no_data")
        count = data.get("count", 0)
        icon = trend_icons.get(trend, "—")

        if avg is not None:
            color = "score-good" if avg >= 8 else "score-avg" if avg >= 6 else "score-bad"
            st.markdown(
                f"**{comp_label}** {icon} "
                f"— <span class='{color}'>{avg}/10</span> "
                f"<small style='color:#888'>({count} mesures)</small>",
                unsafe_allow_html=True
            )
            st.progress(avg / 10)
        else:
            st.markdown(f"**{comp_label}** — *Pas encore de données. Lancez une simulation.*")

    st.divider()
    st.caption("💡 Les données de progression sont stockées pour cette session uniquement.")