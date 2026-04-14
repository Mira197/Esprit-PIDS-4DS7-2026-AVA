import streamlit as st
import sys
import os

# 🔥 ROOT PATH (meilleure version)
ROOT_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../")
)

if ROOT_PATH not in sys.path:
    sys.path.append(ROOT_PATH)

# ✅ imports propres
from ai_backend.services.BO4.BO4_llm_service import generate_caption
from ai_backend.services.BO4.bo4_rag_service import product_exists_in_rag

# ⚠️ email (à adapter)
#from ai_backend.services.email_service import generate_email_content, send_email


st.set_page_config(page_title="AVA BO4", layout="centered")

st.title("💊 AVA - BO4 Marketing Generator")

# =========================
# 🔹 PARTIE CAPTION
# =========================

st.header("📢 Génération Caption Instagram")

product_name = st.text_input("Entrer le nom du produit")

if st.button("🚀 Generate Caption"):

    if product_name:

        # 🔍 CHECK RAG
        if not product_exists_in_rag(product_name):
            st.error("❌ Product not found in database")

        else:
            with st.spinner("Génération en cours..."):
                caption = generate_caption(product_name)

            if "❌" in caption:
                st.error(caption)
            else:
                st.success("✅ Caption généré")
                st.text_area("📢 Instagram Caption", caption, height=200)

    else:
        st.warning("⚠️ entrer un nom produit")


# =========================
# 🔹 PARTIE EMAIL
# =========================

st.header("📧 Email Marketing")

product_email = st.text_input("Produit (Email)")
doctor_email = st.text_input("Email du docteur")

if st.button("📤 Envoyer Email"):

    if product_email and doctor_email:

        with st.spinner("Génération email..."):
            email_content = generate_email_content(product_email)

        st.text_area("📨 Email généré", email_content, height=200)

        result = send_email(
            to_email=doctor_email,
            subject=f"Présentation produit {product_email}",
            body=email_content
        )

        if result is True:
            st.success("✅ Email envoyé avec succès")
        else:
            st.error(result)

    else:
        st.warning("⚠️ remplir tous les champs")