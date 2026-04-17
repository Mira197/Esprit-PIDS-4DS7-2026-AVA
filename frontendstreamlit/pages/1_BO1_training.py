"""
frontendstreamlit/pages/1_BO1_training.py
------------------------------------------
Interface Streamlit pour AVA — Mode 1 : Training & Simulation
Version enrichie avec la couche "Training ciblé".

Structure :
  Tab 1 : Simulation complète (code original intact)
  Tab 2 : Entraînement ciblé (quiz, flashcards, micro-sim)
  Tab 3 : Ma progression (gamification)
"""

import os
import json
import sys
import random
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
        # Training (nouveau)
        "quiz_questions": [],
        "quiz_index": 0,
        "quiz_answered": {},
        "quiz_score": 0,
        "flashcards": [],
        "fc_index": 0,
        "fc_revealed": False,
        # Micro-sim (nouveau)
        "microsim_messages": [],
        "microsim_active": False,
        "microsim_mode": None,
        "microsim_score": None,
        # Gamification (nouveau)
        "gamification": default_state(),
        # Recommendations
        "recommendations": [],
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
# TAB 1 : SIMULATION COMPLÈTE (code original, intouché)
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

    with col_chat:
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
                    }
                    st.session_state.context = context
                    st.session_state.messages = []
                    st.session_state.simulation_active = True
                    st.session_state.score_data = None
                    st.session_state.coach_feedback = None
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
                        score = score_visit(
                            st.session_state.messages, api_key,
                            difficulty=st.session_state.config.get("difficulty", "Junior"),
                            visit_format=st.session_state.config.get("visit_format", "Standard (2-4 min)"),
                        )
                        st.session_state.score_data = score
                        if "error" not in score:
                            coach = get_coach_advice(score, st.session_state.messages, api_key)
                            st.session_state.coach_feedback = coach
                            # Mise à jour gamification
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
                st.rerun()

        st.divider()

        chat_container = st.container(height=450)
        with chat_container:
            if not st.session_state.messages:
                st.markdown("""
                <div style="text-align:center; color:#aaa; margin-top:5rem;">
                🩺 <strong>Démarrez la simulation</strong> puis introduisez-vous comme lors d'une vraie visite.<br>
                <em>Ex: "Bonjour Docteur, Prénom NOM - VITAL SA. Je fais très court..."</em>
                </div>
                """, unsafe_allow_html=True)
            else:
                for msg in st.session_state.messages:
                    if msg["role"] == "user":
                        with st.chat_message("user", avatar="👔"):
                            st.write(f"**Vous (VM):** {msg['content']}")
                    else:
                        with st.chat_message("assistant", avatar="🩺"):
                            st.write(f"**Dr. {st.session_state.config.get('doctor_name', 'Médecin')}:** {msg['content']}")

        if st.session_state.simulation_active:
            user_input = st.chat_input("Votre message au médecin...", key="chat_sim")
            if user_input:
                st.session_state.messages.append({"role": "user", "content": user_input})
                cfg = st.session_state.config
                system_prompt = get_doctor_system_prompt(
                    doctor_profile=f"{cfg.get('doctor_name', 'Trabelsi')}, {cfg.get('doctor_specialty', 'MG')}",
                    doctor_style=cfg.get("doctor_style", "Analysant"),
                    difficulty=cfg.get("difficulty", "Junior"),
                    context=st.session_state.context,
                    visit_format=cfg.get("visit_format", "Standard (2-4 min)"),
                    doctor_specialty=cfg.get("doctor_specialty", "Médecin Généraliste (MG)"),
                )
                client = Groq(api_key=api_key)
                with st.spinner("Dr. répond..."):
                    try:
                        response = client.chat.completions.create(
                            model="llama-3.3-70b-versatile",
                            max_tokens=400,
                            messages=[
                                {"role": "system", "content": system_prompt},
                                *st.session_state.messages,
                            ],
                        )
                        assistant_msg = response.choices[0].message.content
                        st.session_state.messages.append({"role": "assistant", "content": assistant_msg})
                    except Exception as e:
                        st.error(f"Erreur API Groq: {e}")
                st.rerun()
        else:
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
# TAB 2 : ENTRAÎNEMENT CIBLÉ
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
                        st.session_state.quiz_questions = ai_gen_quiz(
                            quiz_type="produit",
                            topic="produits VITAL",
                            product=product_focus,
                            n=n_questions,
                            api_key=api_key,
                            retriever_fn=retrieve,
                        )
                        # Fallback si génération vide
                        if not st.session_state.quiz_questions:
                            st.session_state.quiz_questions = get_product_quiz(n=n_questions)
                st.session_state.quiz_index = 0
                st.session_state.quiz_answered = {}
                st.session_state.quiz_score = 0
                st.rerun()

        with col_quiz:
            questions = st.session_state.quiz_questions
            if not questions:
                st.info("👈 Générez un quiz pour commencer.")
            else:
                idx = st.session_state.quiz_index
                total = len(questions)

                if idx < total:
                    q = questions[idx]
                    st.markdown(f"**Question {idx + 1}/{total}** — {q.get('product', '')}")
                    st.markdown(f"### {q['question']}")

                    already_answered = idx in st.session_state.quiz_answered
                    user_choice = st.radio(
                        "Votre réponse :",
                        q["options"],
                        key=f"quiz_q_{idx}",
                        disabled=already_answered,
                    )

                    if not already_answered:
                        if st.button("Valider", key=f"btn_q_{idx}"):
                            chosen_idx = q["options"].index(user_choice)
                            correct = chosen_idx == q["correct_index"]
                            st.session_state.quiz_answered[idx] = {
                                "chosen": chosen_idx,
                                "correct": correct,
                            }
                            if correct:
                                st.session_state.quiz_score += 1
                                st.session_state.gamification = update_progress(
                                    st.session_state.gamification,
                                    event="quiz_question_correct",
                                )
                            else:
                                st.session_state.gamification = update_progress(
                                    st.session_state.gamification,
                                    event="quiz_question_wrong",
                                )
                            st.rerun()
                    else:
                        answer = st.session_state.quiz_answered[idx]
                        if answer["correct"]:
                            st.success("✅ Bonne réponse !")
                        else:
                            correct_ans = q["options"][q["correct_index"]]
                            st.error(f"❌ Mauvaise réponse. La bonne réponse était : **{correct_ans}**")
                        st.info(f"💡 {q['explanation']}")

                        if st.button("Question suivante →", key=f"next_q_{idx}"):
                            st.session_state.quiz_index += 1
                            st.rerun()

                else:
                    # Quiz terminé
                    score_pct = int(st.session_state.quiz_score / total * 100)
                    st.balloons()
                    st.success(f"🎉 Quiz terminé ! Score : **{st.session_state.quiz_score}/{total}** ({score_pct}%)")
                    if score_pct >= 80:
                        st.success("🌟 Excellent ! Vous maîtrisez bien le catalogue VITAL.")
                    elif score_pct >= 60:
                        st.warning("👍 Bon score ! Relancez le quiz pour consolider.")
                    else:
                        st.error("📚 Des révisions s'imposent. Utilisez les flashcards produits pour revoir.")
                    if st.button("🔄 Nouveau quiz"):
                        st.session_state.quiz_questions = []
                        st.rerun()

    # ── Quiz situationnel ─────────────────────────────────────────────────────
    elif train_mode == "🎭 Quiz situationnel":
        st.subheader("🎭 Quiz Situationnel — Méthodologie VITAL")

        col_cfg, col_quiz = st.columns([1, 3])
        with col_cfg:
            topic_options = ["Tous", "ouverture", "objections", "synthese",
                             "closing", "sondage", "argumentation", "flash"]
            topic = st.selectbox("Thème", topic_options)
            n_q = st.number_input("Questions", 3, 8, 5)
            if st.button("🎲 Générer", type="primary", use_container_width=True):
                if not api_key:
                    st.warning("⚠️ Clé API Groq requise pour la génération IA.")
                    filter_val = None if topic == "Tous" else topic
                    st.session_state.quiz_questions = get_situational_quiz(n=n_q, subtopic_filter=filter_val)
                else:
                    with st.spinner("🤖 Génération IA en cours..."):
                        st.session_state.quiz_questions = ai_gen_quiz(
                            quiz_type="situationnel",
                            topic=topic,
                            product=product_focus,
                            n=n_q,
                            api_key=api_key,
                            retriever_fn=retrieve,
                        )
                        if not st.session_state.quiz_questions:
                            filter_val = None if topic == "Tous" else topic
                            st.session_state.quiz_questions = get_situational_quiz(n=n_q, subtopic_filter=filter_val)
                st.session_state.quiz_index = 0
                st.session_state.quiz_answered = {}
                st.session_state.quiz_score = 0
                st.rerun()

        with col_quiz:
            questions = st.session_state.quiz_questions
            if not questions:
                st.info("👈 Choisissez un thème et générez le quiz.")
            else:
                idx = st.session_state.quiz_index
                total = len(questions)

                if idx < total:
                    q = questions[idx]
                    subtag = q.get("subtopic", "")
                    st.markdown(f"**Scénario {idx + 1}/{total}** — thème : `{subtag}`")
                    st.markdown(f"### {q['question']}")

                    already_answered = idx in st.session_state.quiz_answered
                    user_choice = st.radio(
                        "Que faites-vous ?",
                        q["options"],
                        key=f"sit_q_{idx}",
                        disabled=already_answered,
                    )

                    if not already_answered:
                        if st.button("Valider", key=f"sit_btn_{idx}"):
                            chosen_idx = q["options"].index(user_choice)
                            correct = chosen_idx == q["correct_index"]
                            st.session_state.quiz_answered[idx] = {"chosen": chosen_idx, "correct": correct}
                            if correct:
                                st.session_state.quiz_score += 1
                                st.session_state.gamification = update_progress(
                                    st.session_state.gamification, event="quiz_question_correct"
                                )
                            else:
                                st.session_state.gamification = update_progress(
                                    st.session_state.gamification, event="quiz_question_wrong"
                                )
                            st.rerun()
                    else:
                        answer = st.session_state.quiz_answered[idx]
                        if answer["correct"]:
                            st.success("✅ Correct !")
                        else:
                            st.error(f"❌ La bonne réponse était : **{q['options'][q['correct_index']]}**")
                        st.info(f"💡 **Pourquoi ?** {q['explanation']}")
                        if st.button("Suivant →", key=f"sit_next_{idx}"):
                            st.session_state.quiz_index += 1
                            st.rerun()
                else:
                    score_pct = int(st.session_state.quiz_score / total * 100)
                    st.success(f"🎉 {st.session_state.quiz_score}/{total} ({score_pct}%)")
                    if st.button("🔄 Recommencer"):
                        st.session_state.quiz_questions = []
                        st.rerun()

    # ── Flashcards ────────────────────────────────────────────────────────────
    elif train_mode == "🃏 Flashcards":
        st.subheader("🃏 Flashcards")

        stats = get_flashcard_stats()
        col_cfg, col_card = st.columns([1, 3])

        with col_cfg:
            cat_options = {
                "Toutes catégories": "all",
                f"Produits ({stats.get('produits', 0)}+)": "produits",
                f"Objections ({stats.get('objections', 0)}+)": "objections",
                f"Étapes process ({stats.get('etapes', 0)}+)": "etapes",
                f"Méthodes ({stats.get('methodes', 0)}+)": "methodes",
            }
            cat_label = st.selectbox("Catégorie", list(cat_options.keys()))
            cat_value = cat_options[cat_label].split(" ")[0]  # strip count suffix

            n_cards = st.number_input("Nombre de cartes IA", min_value=3, max_value=15, value=6)

            gen_mode = st.radio(
                "Source",
                ["🤖 IA (RAG + LLM)", "📚 Statique (base)"],
                horizontal=True,
                label_visibility="visible",
            )

            if st.button("🔀 Charger les cartes", type="primary", use_container_width=True):
                if gen_mode == "🤖 IA (RAG + LLM)":
                    if not api_key:
                        st.warning("⚠️ Clé API Groq requise. Chargement statique à la place.")
                        st.session_state.flashcards = get_flashcards(category=cat_value)
                    else:
                        with st.spinner("🤖 Génération IA des flashcards..."):
                            cards = ai_gen_flashcards(
                                category=cat_value,
                                product=product_focus,
                                level=difficulty,
                                n=n_cards,
                                api_key=api_key,
                                retriever_fn=retrieve,
                            )
                            # Fallback si résultat vide ou erreur
                            if not cards or (len(cards) == 1 and "Génération indisponible" in cards[0].get("front", "")):
                                st.warning("⚠️ Génération IA échouée. Chargement statique.")
                                cards = get_flashcards(category=cat_value)
                            st.session_state.flashcards = cards
                else:
                    st.session_state.flashcards = get_flashcards(category=cat_value)

                st.session_state.fc_index = 0
                st.session_state.fc_revealed = False
                st.rerun()

            # Cache info
            with st.expander("⚙️ Cache"):
                cs = cache_stats()
                st.caption(f"📦 {cs['entries']} entrées — {cs['size_kb']} Ko")
                if st.button("🗑️ Vider le cache", use_container_width=True):
                    n_del = clear_cache()
                    st.success(f"Cache vidé ({n_del} fichiers supprimés)")
                    st.rerun()

        with col_card:
            cards = st.session_state.flashcards
            if not cards:
                st.info("👈 Choisissez une catégorie et chargez les cartes.")
            else:
                idx = st.session_state.fc_index
                total = len(cards)
                card = cards[idx]

                st.caption(f"Carte {idx + 1}/{total} — {card.get('category', '')} — {card.get('tag', '')}")
                st.progress((idx + 1) / total)

                # Face recto
                st.markdown(
                    f"<div class='flashcard-front'>{card['front']}</div>",
                    unsafe_allow_html=True
                )

                col_reveal, col_nav = st.columns([1, 2])
                with col_reveal:
                    if not st.session_state.fc_revealed:
                        if st.button("👁️ Voir la réponse", use_container_width=True):
                            st.session_state.fc_revealed = True
                            st.session_state.gamification = update_progress(
                                st.session_state.gamification, event="flashcard_reviewed"
                            )
                            st.rerun()

                if st.session_state.fc_revealed:
                    st.markdown(
                        f"<div class='flashcard-back'>{card['back']}</div>",
                        unsafe_allow_html=True
                    )
                    with col_nav:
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

            # Score micro-sim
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
# TAB 3 : PROGRESSION
# ══════════════════════════════════════════════════════════════════════════════
with tab_progress:
    gami = st.session_state.gamification
    summary = get_summary(gami)

    st.subheader("📈 Ma progression AVA")

    # Niveau et points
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

    # Badges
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

    # Badges à débloquer
    all_badge_ids = set(BADGES.keys())
    earned_ids = set(gami.get("badges_earned", []))
    remaining = all_badge_ids - earned_ids
    if remaining:
        with st.expander("🔒 Badges à débloquer"):
            for bid in remaining:
                b = BADGES.get(bid, {})
                st.caption(f"{b.get('icon', '')} {b.get('label', '')} — {b.get('condition', '')}")

    st.divider()

    # Compétences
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