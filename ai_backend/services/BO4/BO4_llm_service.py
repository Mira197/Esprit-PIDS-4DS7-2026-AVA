from ai_backend.services.BO4.BO4_caption_service import generate_instagram_caption
from ai_backend.services.BO4.bo4_rag_service import search_product_context
from dotenv import load_dotenv
import os

# ✅ charger .env
load_dotenv()

def generate_caption(product_name: str):

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        return "❌ API key Groq manquante."

    # 🔍 RAG search
    context = search_product_context(product_name)

    # ❌ produit non trouvé
    if not context or context.strip() == "":
        return "❌ Produit non trouvé dans la base VITAL."

    # 🧠 utiliser contexte intelligemment
    result = generate_instagram_caption(
        product_name=product_name,
        api_key=api_key,
        indication=context[:200],
        benefice="Basé sur les données VITAL"
    )

    if result["success"]:
        return result["caption"]
    else:
        return f"❌ erreur Groq: {result['error']}"