import streamlit as st
import sys
import os
import re

# 🔥 PATH backend
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../ai_backend")))

from rag.bo2.main_dynamic import (
    generate_response,
    make_fresh_session_profile,
    detect_conversation_stage,
    detect_language,
    detect_specialty,
    detect_need,
    detect_time_pressure,
    detect_style,
    detect_sentiment,
    detect_objection,
    retrieve_product_dynamic,
    get_fallback_product,
    validate_product_consistency,
    get_patient_segment_label,
    evaluate_simulation,
    generate_crm_output,
)

try:
    from rag.bo2.llm_engine import remove_duplicate_product_intro, check_ollama_available
    OLLAMA_AVAILABLE = check_ollama_available()
except ImportError:
    def remove_duplicate_product_intro(t, p): return t
    OLLAMA_AVAILABLE = False

st.set_page_config(page_title="BO2 Commercial", layout="wide")
st.title("💊 ALIA v2 — BO2 Commercial Simulation")

# ─────────────────────────────────────────────
# FIX: "Phytothera Phytothera 4Gr" → "Phytothera Calmodent 4Gr"
# ─────────────────────────────────────────────
def fix_duplicate_product_name(text: str) -> str:
    """Corrige les noms de produits dupliqués ex: 'Phytothera Phytothera 4Gr'"""
    brands = ["Phytothera", "Vitonic", "Pédiakids", "Plantexil", "Oligovit", "FerBiotic", "Energivie"]
    for brand in brands:
        pattern = rf'\b({re.escape(brand)})\s+\1\b'
        text = re.sub(pattern, r'\1', text, flags=re.IGNORECASE)
    return text

# ─────────────────────────────────────────────
# SESSION STATE
# ─────────────────────────────────────────────
def init_session():
    defaults = {
        "history": [],
        "profile": make_fresh_session_profile(),
        "stage": "introduction",
        "sondage_turn": 0,
        "product_info": None,
        "objections_encountered": [],
        "engagement_obtained": False,
        "visit_finished": False,
        "crm_data": None,
        "doctor_name": "visiteur",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_session()

# ─────────────────────────────────────────────
# RESET
# ─────────────────────────────────────────────
if st.sidebar.button("🔄 Nouvelle visite"):
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.rerun()

# ─────────────────────────────────────────────
# VISITE TERMINÉE → afficher CRM + bloquer input
# ─────────────────────────────────────────────
if st.session_state.visit_finished:
    for msg in st.session_state.history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if st.session_state.crm_data:
        crm = st.session_state.crm_data
        st.success("🎉 Visite réussie !")
        with st.expander("📋 Compte-rendu CRM", expanded=True):
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**Médecin :** {crm['doctor_name']} ({crm['specialty']})")
                st.write(f"**Style :** {crm['style']}")
                st.write(f"**Besoin validé :** {crm['besoin_valide']}")
                st.write(f"**Segment patient :** {crm['segment_patient']}")
            with col2:
                st.write(f"**Produit proposé :** {crm['produit_propose']}")
                st.write(f"**Objections :** {', '.join(crm['objections']) if crm['objections'] else 'aucune'}")
                st.write(f"**Engagement :** {'✅ OUI' if crm['engagement_obtenu'] else '❌ NON'}")
                st.write(f"**Score visite :** {crm['score_visite']:.1f}/10")
            st.write(f"**Étapes :** {' → '.join(crm['etapes_completees']) if crm['etapes_completees'] else 'aucune'}")
            st.write(f"**Next action :** {crm['next_action']}")

    st.info("Cliquez sur **🔄 Nouvelle visite** pour recommencer.")
    st.stop()

# ─────────────────────────────────────────────
# INPUT USER
# ─────────────────────────────────────────────
user_input = st.chat_input("Entrez votre message...")

if user_input:
    st.session_state.history.append({"role": "user", "content": user_input})

    # ── 1. Détection profil ───────────────────────────────────────
    profile = st.session_state.profile
    profile = detect_language(user_input, profile)
    profile = detect_specialty(user_input, profile)
    profile = detect_need(user_input, profile)
    profile = detect_time_pressure(user_input, profile)
    profile = detect_style(user_input, profile)
    profile["sentiment_score"] = detect_sentiment(user_input)
    profile["turn_count"] = profile.get("turn_count", 0) + 1
    st.session_state.profile = profile

    # ── 2. Transition d'étape ─────────────────────────────────────
    new_stage = detect_conversation_stage(
        st.session_state.history,
        st.session_state.stage,
        st.session_state.sondage_turn,
    )
    if new_stage != st.session_state.stage:
        st.session_state.stage = new_stage
        if new_stage != "sondage":
            st.session_state.sondage_turn = 0
    else:
        if st.session_state.stage == "sondage":
            st.session_state.sondage_turn += 1

    # ── 3. Détection objection ────────────────────────────────────
    objection = detect_objection(user_input)
    objection_type = None
    if objection["detected"] and st.session_state.stage in ["argumentation", "synthese", "objections"]:
        st.session_state.objections_encountered.append(objection["type"])
        objection_type = objection["type"]
        profile["objections_handled"] = profile.get("objections_handled", 0) + 1
        st.session_state.stage = "objections"
        st.session_state.profile = profile

    # ── 4. RAG produit ────────────────────────────────────────────
    if st.session_state.stage == "argumentation" and st.session_state.product_info is None:
        need      = profile.get("detected_need", "")
        specialty = profile.get("specialty", "")
        is_adult  = profile.get("patient_is_adult", False)
        product_info = retrieve_product_dynamic(need, specialty, profile)
        if not (product_info and product_info.get("found")):
            pname, bene = get_fallback_product(need, is_adult)
            product_info = {
                "found": True,
                "product": pname,
                "benefices": bene,
                "posologie": "selon recommandation",
            }
        profile["detected_product"] = product_info["product"]
        st.session_state.product_info = product_info
        st.session_state.profile = profile

    # ── 5. Engagement ─────────────────────────────────────────────
    if st.session_state.stage == "conclusion" and not st.session_state.engagement_obtained:
        if any(w in user_input.lower() for w in ["essayer", "test", "d'accord", "ok", "oui", "pourquoi pas"]):
            st.session_state.engagement_obtained = True
            profile["engagement_count"] = profile.get("engagement_count", 0) + 1
            st.session_state.profile = profile

    # ── 6. Génération réponse ──────────────────────────────────────
    pi_for_reply = (
        st.session_state.product_info
        if st.session_state.stage in ["argumentation", "objections", "conclusion"]
        else None
    )
    reply, source = generate_response(
        conversation_history=st.session_state.history,
        profile=st.session_state.profile,
        conversation_stage=st.session_state.stage,
        product_info=pi_for_reply,
        doctor_strategy=None,
        query=user_input,
        objection_type=objection_type,
        ollama_available=OLLAMA_AVAILABLE,
    )

    # ── 7. Corrections noms produit ───────────────────────────────
    pi = st.session_state.product_info
    if st.session_state.stage in ["argumentation", "conclusion"] and pi and pi.get("product"):
        reply = validate_product_consistency(reply, pi["product"], st.session_state.stage)
        reply = remove_duplicate_product_intro(reply, pi["product"])
    reply = fix_duplicate_product_name(reply)

    st.session_state.history.append({"role": "assistant", "content": reply})

    # ── 8. Fin de visite : équivalent du break terminal ───────────
    if st.session_state.stage == "conclusion" and st.session_state.engagement_obtained:
        eval_r = evaluate_simulation(
            st.session_state.history,
            st.session_state.profile,
            st.session_state.engagement_obtained,
            st.session_state.product_info,
        )
        crm = generate_crm_output(
            st.session_state.doctor_name,
            st.session_state.profile,
            eval_r,
            st.session_state.objections_encountered,
        )
        st.session_state.crm_data = crm
        st.session_state.visit_finished = True
        st.rerun()

# ─────────────────────────────────────────────
# AFFICHAGE CHAT
# ─────────────────────────────────────────────
for msg in st.session_state.history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ─────────────────────────────────────────────
# SIDEBAR DEBUG
# ─────────────────────────────────────────────
st.sidebar.markdown("---")
st.sidebar.write("**Stage:**", st.session_state.stage)
st.sidebar.write("**Sondage turn:**", st.session_state.sondage_turn)
profile = st.session_state.profile
st.sidebar.write("**Besoin:**", profile.get("detected_need", "—"))
st.sidebar.write("**Segment:**", get_patient_segment_label(profile))
st.sidebar.write("**Spécialité:**", profile.get("specialty", "inconnu"))
st.sidebar.write("**Style:**", profile.get("style", "inconnu"))
st.sidebar.write("**Produit:**", profile.get("detected_product", "—"))
st.sidebar.write("**Objections:**", st.session_state.objections_encountered)
st.sidebar.write("**Engagement:**", st.session_state.engagement_obtained)
st.sidebar.write("**LLM actif:**", OLLAMA_AVAILABLE)