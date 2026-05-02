import streamlit as st
import sys
import os
from PIL import Image

# =========================
# 🔥 ROOT PATH
# =========================
ROOT_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../")
)

if ROOT_PATH not in sys.path:
    sys.path.append(ROOT_PATH)

# =========================
# ✅ IMPORTS BACKEND
# =========================
from ai_backend.services.BO4.BO4_llm_service import generate_caption
from ai_backend.services.BO4.bo4_rag_service import product_exists_in_rag
from ai_backend.services.BO4.bo4_flux_service import generate_relooked_product_image
#from ai_backend.services.BO4.bo4_gemini_image import generate_gemini_image
from ai_backend.services.BO4.BO4_email_service import generate_email_content
from ai_backend.services.BO4.email_sender import send_email

# =========================
# 🎨 UI
# =========================
st.set_page_config(page_title="AVA BO4", layout="centered")
st.title("💊 AVA - BO4 Marketing Generator")
langue = st.selectbox(
    "🌍 Choisir la langue",
    ["français", "english", "العربية"]
)

# =====================================================
# 📢 1. CAPTION
# =====================================================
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

# =====================================================
# 🎨 2. IMAGE AVEC FLUX / SD
# =====================================================
st.header("🎨 Relooker image produit (Flux / SD)")

uploaded_file = st.file_uploader(
    "Importer une image produit",
    type=["png", "jpg", "jpeg", "webp"]
)

style_prompt = st.text_area(
    "Prompt visuel",
    value="""modern clean bathroom scene, soft lighting, lavender flowers, towel, 
    premium pharmaceutical advertisement, realistic, high quality, instagram style"""
)

if st.button("✨ Generate Product Visual"):
    if not uploaded_file:
        st.warning("⚠️ importer une image")
    else:
        temp_dir = "temp_uploads"
        os.makedirs(temp_dir, exist_ok=True)
        temp_path = os.path.join(temp_dir, uploaded_file.name)

        with open(temp_path, "wb") as f:
            f.write(uploaded_file.read())

        st.image(temp_path, caption="Image originale", use_container_width=True)

        with st.spinner("Relooking image..."):
            try:
                result = generate_relooked_product_image(
                    image_path=temp_path,
                    prompt=style_prompt
                )

                st.success("✅ Image générée")

                # 👉 si c'est une URL image
                if isinstance(result, str) and result.startswith("http"):
                    st.image(result, caption="Image générée", use_container_width=True)
                else:
                    st.write(result)

            except Exception as e:
                st.error(f"Erreur image: {str(e)}")

# =====================================================
# 🤖 3. TEST GEMINI (OPTIONNEL)
# =====================================================
st.header("🧪 Test Gemini (Nano Banana)")

''''uploaded_gemini = st.file_uploader(
    "Upload image pour Gemini",
    type=["png", "jpg", "jpeg"],
    key="gemini"
)

prompt_gemini = st.text_area(
    "Prompt Gemini",
    value="Create a professional Instagram product post with a clean background, realistic lighting, and modern style"
)

if st.button("🚀 Generate with Gemini"):
    if not uploaded_gemini:
        st.warning("Upload image")
    else:
        temp_path = "temp_gemini.png"

        with open(temp_path, "wb") as f:
            f.write(uploaded_gemini.read())

        try:
            with st.spinner("Gemini processing..."):
                result = generate_gemini_image(temp_path, prompt_gemini)

            st.success("✅ Gemini output")
            st.write(result)

        except Exception as e:
            st.error(f"Erreur Gemini: {str(e)}") '''

# =====================================================
# 📧 4. EMAIL (OPTIONNEL)
# =====================================================
st.header("📧 Email Marketing")

product_email = st.text_input("Nom du produit")
doctor_email = st.text_input("Email du docteur")

uploaded_file_email = st.file_uploader(
    "📎 Ajouter un fichier (optionnel)",
    type=["pdf", "png", "jpg", "jpeg"]
)

if st.button("📤 Envoyer Email"):

    if not product_email or not doctor_email:
        st.warning("⚠️ remplir tous les champs")

    else:
        try:
            with st.spinner("Génération email..."):
                email_content = generate_email_content(product_email)

            st.text_area("📨 Email généré", email_content, height=200)

            # 🔥 GESTION DU FICHIER
            attachment_path = None

            if uploaded_file_email:
                temp_dir = "temp_email"
                os.makedirs(temp_dir, exist_ok=True)

                attachment_path = os.path.join(temp_dir, uploaded_file_email.name)

                with open(attachment_path, "wb") as f:
                    f.write(uploaded_file_email.read())

            # 🔥 ENVOI EMAIL AVEC OU SANS FICHIER
            result = send_email(
                to_email=doctor_email,
                subject=f"Présentation produit {product_email}",
                body=email_content,
                attachment_path=attachment_path
            )

            if result == True:
                st.success("✅ Email envoyé avec succès")
            else:
                st.error(f"❌ {result}")

        except Exception as e:
            st.error(f"❌ Erreur email: {str(e)}")