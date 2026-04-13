"""
app.py
------
Interface Streamlit pour AVA — Mode 1 : Training & Simulation
Lancer avec : streamlit run app.py
"""

import os
import json
import sys
from pathlib import Path

import streamlit as st
from groq import Groq
from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))
    
# Imports locaux
from ai_backend.rag.query.query_bo1_medical import retrieve
from ai_backend.prompts.system_prompts import get_doctor_system_prompt
from ai_backend.scoring.scorer import score_visit, get_coach_advice
from ai_backend.scoring.pdf_report import generate_session_report

load_dotenv()

# ── Config page ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AVA — Formation VM | VITAL SA",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS personnalisé ──────────────────────────────────────────────────────────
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
    box-shadow: 0 2px 8px rgba(0,0,0,0.05);
}
</style>
""", unsafe_allow_html=True)

# ── Initialisation session state ──────────────────────────────────────────────
def init_session():
    defaults = {
        "messages": [],
        "simulation_active": False,
        "score_data": None,
        "coach_feedback": None,
        "visit_count": 0,
        "context": "",
        "config": {},
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_session()

# ── Sidebar : Configuration ────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://via.placeholder.com/200x60?text=VITAL+SA", width=200)
    st.title("⚙️ Configuration")

    # API Key Groq
    api_key = st.text_input(
        "🔑 Clé API Groq",
        value=os.getenv("GROQ_API_KEY", ""),
        type="password",
        help="Votre clé API depuis console.groq.com"
    )

    st.divider()

    # Profil médecin
    st.subheader("👨‍⚕️ Profil du médecin")
    doctor_name = st.text_input("Nom du médecin", value="Salem Trabelsi")
    doctor_specialty = st.selectbox(
        "Spécialité",
        ["Médecin Généraliste (MG)", "Pédiatre", "Gynécologue", "ORL", "Dermatologue"]
    )
    doctor_style = st.selectbox(
        "Style relationnel",
        ["Analysant (orienté preuves)", "Contrôlant (peu de temps)", "Facilitant (relationnel)", "Promouvant (innovation)"]
    )

    st.divider()

    # Produit à présenter
    st.subheader("💊 Produit à présenter")
    product_focus = st.text_input(
        "Produit (ex: Fersang, PULMAX, Vitonic...)",
        value="Fersang",
        help="Le nom du produit VITAL SA que le VM doit présenter"
    )

    st.divider()

    # Niveau de difficulté
    st.subheader("🎯 Niveau de difficulté")
    difficulty = st.radio(
        "Niveau AVA simulé",
        ["Débutant", "Junior", "Confirmé", "Expert"],
        index=1,
    )

    st.divider()

    # Format de visite
    visit_format = st.selectbox(
        "Format de visite",
        ["Flash (20-60s)", "Standard (2-4 min)", "Approfondie (5-8 min)"]
    )

    st.divider()
    st.caption("💡 **Astuce** : Commencez par 'Bonjour Docteur...' comme en vraie visite !")

# ── Header principal ──────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1 style="margin:0">🩺 AVA — Simulateur de Visite Médicale</h1>
    <p style="margin:0.3rem 0 0 0; opacity:0.9">Mode Formation | VITAL SA — Entraînez-vous avant le terrain</p>
</div>
""", unsafe_allow_html=True)

# ── Layout principal ──────────────────────────────────────────────────────────
col_chat, col_info = st.columns([2, 1])

# ── Colonne droite : infos & score ────────────────────────────────────────────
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
3. **Synthèse** — QARE : reformuler le besoin
4. **Objections** — A-C-R-V : Accueillir-Clarifier-Répondre-Valider
5. **Argumentation** — Besoin→Avantage→Preuve→Usage
6. **Conclusion** — BIP + micro-engagement
        """)

    if st.session_state.score_data and "error" not in st.session_state.score_data:
        sd = st.session_state.score_data
        st.subheader("🏆 Résultats")

        score = sd.get("score_global", 0)
        color_class = "score-good" if score >= 8 else "score-avg" if score >= 6 else "score-bad"
        st.markdown(f"**Score global** : <span class='{color_class}'>{score}/10</span>", unsafe_allow_html=True)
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
                bar_color = "🟢" if val >= 8 else "🟡" if val >= 6 else "🔴"
                st.write(f"{bar_color} **{label}**: {val}/10")

        if sd.get("points_forts"):
            with st.expander("✅ Points forts"):
                for pt in sd["points_forts"]:
                    st.success(pt)

        if sd.get("points_ameliorer"):
            with st.expander("📈 Points à améliorer"):
                for pt in sd["points_ameliorer"]:
                    st.warning(f"**{pt['critere']}**\n\n{pt['observation']}\n\n💡 *{pt['action']}*")

    if st.session_state.coach_feedback:
        st.subheader("🎓 Feedback Coach")
        st.markdown(f'<div class="feedback-box">{st.session_state.coach_feedback}</div>',
                    unsafe_allow_html=True)

# ── Colonne gauche : Chat ─────────────────────────────────────────────────────
with col_chat:
    btn_col1, btn_col2, btn_col3, btn_col4 = st.columns(4)

    with btn_col1:
        if st.button("🚀 Démarrer la simulation", type="primary", use_container_width=True):
            if not api_key:
                st.error("❌ Entrez votre clé API Groq dans la sidebar.")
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
                st.success(f"✅ Simulation #{st.session_state.visit_count} démarrée ! Parlez en premier comme le VM.")
                st.rerun()

    with btn_col2:
        if st.button("📊 Évaluer ma visite", use_container_width=True,
                     disabled=len(st.session_state.messages) < 4):
            if not api_key:
                st.error("❌ Entrez votre clé API Groq.")
            else:
                with st.spinner("🔍 AVA analyse votre performance..."):
                    score = score_visit(st.session_state.messages, api_key)
                    st.session_state.score_data = score
                    if "error" not in score:
                        coach = get_coach_advice(score, st.session_state.messages, api_key)
                        st.session_state.coach_feedback = coach
                st.session_state.simulation_active = False
                st.rerun()

    with btn_col3:
        # ── Export PDF ─────────────────────────────────────────────────────
        pdf_ready = (
            st.session_state.score_data is not None
            and "error" not in st.session_state.score_data
        )
        if pdf_ready:
            with st.spinner("📄 Génération du rapport PDF..."):
                try:
                    pdf_bytes = generate_session_report(
                        score_data=st.session_state.score_data,
                        messages=st.session_state.messages,
                        config=st.session_state.config,
                        coach_feedback=st.session_state.coach_feedback or "",
                        visit_number=st.session_state.visit_count,
                    )
                    doctor_slug = st.session_state.config.get("doctor_name", "medecin").replace(" ", "_")
                    product_slug = st.session_state.config.get("product_focus", "produit").replace(" ", "_")
                    from datetime import datetime
                    date_slug = datetime.now().strftime("%Y%m%d_%H%M")
                    filename = f"rapport_AVA_{date_slug}_{doctor_slug}_{product_slug}.pdf"

                    st.download_button(
                        label="📥 Télécharger le rapport PDF",
                        data=pdf_bytes,
                        file_name=filename,
                        mime="application/pdf",
                        use_container_width=True,
                    )
                except Exception as e:
                    st.error(f"❌ Erreur génération PDF : {e}")
        else:
            st.button(
                "📄 Exporter en PDF",
                use_container_width=True,
                disabled=True,
                help="Évaluez d'abord votre visite pour générer le rapport PDF.",
            )

    with btn_col4:
        if st.button("🔄 Réinitialiser", use_container_width=True):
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
        user_input = st.chat_input("Votre message au médecin...", key="chat_input")

        if user_input:
            st.session_state.messages.append({"role": "user", "content": user_input})

            cfg = st.session_state.config
            system_prompt = get_doctor_system_prompt(
                doctor_profile=f"{cfg.get('doctor_name', 'Trabelsi')}, {cfg.get('doctor_specialty', 'MG')}",
                doctor_style=cfg.get("doctor_style", "Analysant"),
                difficulty=cfg.get("difficulty", "Junior"),
                context=st.session_state.context,
            )

            # ── Appel Groq API ──────────────────────────────────────────────
            client = Groq(api_key=api_key)
            with st.spinner("Dr. répond..."):
                try:
                    response = client.chat.completions.create(
                        model="llama-3.3-70b-versatile",   # modèle Groq recommandé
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
            st.info("💡 Simulation terminée. Cliquez sur **Évaluer ma visite** ou **Démarrer** pour une nouvelle simulation.")
        else:
            st.info("👆 Cliquez sur **Démarrer la simulation** pour commencer.")

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    st.caption(f"🗣️ Échanges: {len(st.session_state.messages)}")
with col_f2:
    st.caption(f"🔁 Simulations: {st.session_state.visit_count}")
with col_f3:
    if st.session_state.score_data and "score_global" in st.session_state.score_data:
        st.caption(f"🏆 Dernier score: {st.session_state.score_data['score_global']}/10")