import streamlit as st
import sys
import os
import re
import io
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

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
    from rag.bo2.llm_engine import remove_duplicate_product_intro, check_groq_available
    GROQ_AVAILABLE = check_groq_available()
except ImportError:
    def remove_duplicate_product_intro(t, p): return t
    GROQ_AVAILABLE = False

st.set_page_config(page_title="BO2 Commercial", layout="wide")

# ─────────────────────────────────────────────
# HEADER & TITLE
# ─────────────────────────────────────────────
col1, col2, col3 = st.columns([2, 1, 1])
with col1:
    st.title("💊 ALIA v2 — BO2 Commercial Simulation")
with col2:
    lvm_status = "✅ Groq" if GROQ_AVAILABLE else "⚠️ Fallback"
    st.metric("LLM", lvm_status)
with col3:
    st.metric("Étape", st.session_state.stage.upper() if "stage" in st.session_state else "—")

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
# PDF EXPORT FUNCTION
# ─────────────────────────────────────────────
def generate_crm_pdf(crm_data: dict) -> bytes:
    """Génère un PDF du compte-rendu CRM"""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=0.5*inch, leftMargin=0.5*inch,
                           topMargin=0.75*inch, bottomMargin=0.75*inch)
    story = []
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor('#1f77b4'),
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#2ca02c'),
        spaceAfter=8,
        spaceBefore=8,
        fontName='Helvetica-Bold'
    )
    label_style = ParagraphStyle(
        'Label',
        parent=styles['Normal'],
        fontSize=9,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#555555')
    )
    
    # Header
    title = Paragraph("💊 COMPTE-RENDU CRM — BO2 COMMERCIAL", title_style)
    story.append(title)
    today = datetime.now().strftime("%d/%m/%Y à %H:%M")
    timestamp = Paragraph(f"<i>Généré le {today}</i>", styles['Normal'])
    story.append(timestamp)
    story.append(Spacer(1, 0.2*inch))
    
    # Section 1: Informations Médecin
    story.append(Paragraph("📋 INFORMATIONS MÉDECIN", heading_style))
    doctor_data = [
        ["Médecin", crm_data.get('doctor_name', 'N/A')],
        ["Spécialité", crm_data.get('specialty', 'N/A')],
        ["Style", crm_data.get('style', 'N/A')],
        ["Besoin Validé", crm_data.get('besoin_valide', 'N/A')],
    ]
    doctor_table = Table(doctor_data, colWidths=[1.5*inch, 3.5*inch])
    doctor_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f4f8')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(doctor_table)
    story.append(Spacer(1, 0.15*inch))
    
    # Section 2: Contexte Patient
    story.append(Paragraph("👥 CONTEXTE PATIENT", heading_style))
    segment = crm_data.get('segment_patient', 'N/A')
    patient_data = [
        ["Segment Patient", segment],
    ]
    patient_table = Table(patient_data, colWidths=[1.5*inch, 3.5*inch])
    patient_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(patient_table)
    story.append(Spacer(1, 0.15*inch))
    
    # Section 3: Produit Proposé
    story.append(Paragraph("💊 PRODUIT PROPOSÉ", heading_style))
    product = crm_data.get('produit_propose', 'N/A')
    product_data = [
        ["Produit", product],
    ]
    product_table = Table(product_data, colWidths=[1.5*inch, 3.5*inch])
    product_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#fff3cd')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(product_table)
    story.append(Spacer(1, 0.15*inch))
    
    # Section 4: Objections & Engagement
    story.append(Paragraph("⚠️ OBJECTIONS ET ENGAGEMENT", heading_style))
    objections = crm_data.get('objections', [])
    objections_str = ', '.join(objections) if objections else 'Aucune'
    engagement = '✅ OUI' if crm_data.get('engagement_obtenu', False) else '❌ NON'
    ob_eng_data = [
        ["Objections", objections_str],
        ["Engagement Obtenu", engagement],
    ]
    ob_eng_table = Table(ob_eng_data, colWidths=[1.5*inch, 3.5*inch])
    ob_eng_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, 0), colors.HexColor('#ffe6e6')),
        ('BACKGROUND', (0, 1), (0, 1), colors.HexColor('#d4edda')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(ob_eng_table)
    story.append(Spacer(1, 0.15*inch))
    
    # Section 5: Étapes et Score
    story.append(Paragraph("📊 RÉSULTATS", heading_style))
    etapes = crm_data.get('etapes_completees', [])
    etapes_str = ' → '.join(etapes) if etapes else 'Aucune'
    score = crm_data.get('score_visite', 0)
    results_data = [
        ["Étapes Complétées", etapes_str],
        ["Score de Visite", f"{score:.1f}/10"],
    ]
    results_table = Table(results_data, colWidths=[1.5*inch, 3.5*inch])
    results_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e6f3ff')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(results_table)
    story.append(Spacer(1, 0.15*inch))
    
    # Section 6: Next Action
    story.append(Paragraph("🎯 PROCHAINE ACTION", heading_style))
    next_action = crm_data.get('next_action', 'N/A')
    next_action_para = Paragraph(f"<b>{next_action}</b>", styles['Normal'])
    story.append(next_action_para)
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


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
col1, col2, col3 = st.sidebar.columns(3)
with col1:
    if st.sidebar.button("🔄 Nouvelle visite"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()
with col2:
    if st.sidebar.button("📊 Analytics"):
        st.sidebar.info("Feature à venir")
with col3:
    if st.sidebar.button("💾 Export"):
        if st.session_state.crm_data:
            pdf_data = generate_crm_pdf(st.session_state.crm_data)
            doctor_name = st.session_state.crm_data.get('doctor_name', 'visite').replace(' ', '_')
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"CRM_BO2_{doctor_name}_{timestamp}.pdf"
            st.download_button(
                label="⬇️ Télécharger PDF",
                data=pdf_data,
                file_name=filename,
                mime="application/pdf"
            )
        else:
            st.sidebar.info("❌ Finalisez la visite pour exporter le CRM")

# ─────────────────────────────────────────────
# DOCTOR INFO (si première interaction)
# ─────────────────────────────────────────────
if not st.session_state.history and st.session_state.doctor_name == "visiteur":
    st.info("👋 **Bienvenue!** Commencez une conversation avec ALIA.")
    st.write("Vous pouvez vous présenter (nom, spécialité) ou directement poser une question.")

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
            
            # Export button
            st.markdown("---")
            pdf_data = generate_crm_pdf(crm)
            doctor_name = crm.get('doctor_name', 'visite').replace(' ', '_')
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"CRM_BO2_{doctor_name}_{timestamp}.pdf"
            st.download_button(
                label="📥 Télécharger le CRM en PDF",
                data=pdf_data,
                file_name=filename,
                mime="application/pdf",
                use_container_width=True,
                key="crm_pdf_download"
            )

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
        groq_available=GROQ_AVAILABLE,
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
st.sidebar.subheader("📋 Profil Médecin")

profile = st.session_state.profile
col1, col2 = st.sidebar.columns(2)
with col1:
    st.sidebar.write("**Spécialité:**")
    st.sidebar.write(f"🏥 {profile.get('specialty', '❓ Détection...')}")
with col2:
    st.sidebar.write("**Style:**")
    st.sidebar.write(f"🎯 {profile.get('style', '❓ Détection...')}")

st.sidebar.markdown("---")
st.sidebar.subheader("🎯 Contexte Visite")

col1, col2 = st.sidebar.columns(2)
with col1:
    st.sidebar.write("**Besoin:**")
    st.sidebar.write(f"💊 {profile.get('detected_need', '❓ À déterminer')}")
with col2:
    st.sidebar.write("**Segment:**")
    st.sidebar.write(f"👥 {get_patient_segment_label(profile)}")

st.sidebar.markdown("---")
st.sidebar.subheader("💾 Session Status")

col1, col2 = st.sidebar.columns(2)
with col1:
    st.sidebar.write("**Produit:**")
    prod = profile.get('detected_product', '—')
    st.sidebar.write(f"🩺 {prod if prod else '❌ Non défini'}")
with col2:
    st.sidebar.write("**Objections:**")
    ob_count = len(st.session_state.objections_encountered)
    st.sidebar.write(f"⚠️ {ob_count} " + ("détectée" if ob_count < 2 else "détectées"))

col1, col2 = st.sidebar.columns(2)
with col1:
    st.sidebar.write("**Engagement:**")
    eng = "✅ OUI" if st.session_state.engagement_obtained else "❌ NON"
    st.sidebar.write(eng)
with col2:
    lvm_status = "✅ Groq" if GROQ_AVAILABLE else "⚠️ Fallback"
    st.sidebar.write("**LLM:**")
    st.sidebar.write(lvm_status)