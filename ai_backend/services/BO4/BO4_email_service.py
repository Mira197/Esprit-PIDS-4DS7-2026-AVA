# ai_backend/services/BO4/BO4_email_service.py
from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

def generate_email_content(
    product_name: str,
    target: str = "Doctor",
    language: str = "français",
) -> str:
    """
    Génère un email professionnel destiné à un professionnel de santé
    pour présenter un produit VITAL.
    """
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        return "❌ API key Groq manquante."

    prompt = f"""Tu es un expert marketing pharmaceutique de la marque VITAL SA.

Rédige un email professionnel destiné à un(e) {target} pour présenter le produit suivant :

Produit: {product_name}
Langue: {language}

L'email doit :
- Avoir une salutation formelle adaptée (ex: "Madame, Monsieur le Docteur,")
- Être professionnel et concis (5-8 lignes)
- Présenter brièvement le produit et ses bénéfices clés
- Inclure un appel à l'action clair (ex: demander une réunion, consulter la fiche produit)
- Se terminer par une formule de politesse professionnelle
- Utiliser un ton formel

Réponds UNIQUEMENT avec le contenu de l'email, sans introduction ni explication.
"""

    try:
        client = Groq(api_key=api_key)

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Tu es un expert marketing pharmaceutique. "
                        "Tu rédiges des emails professionnels clairs et percutants."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            model="llama-3.3-70b-versatile",
            temperature=0.7,
            max_tokens=500,
        )

        return chat_completion.choices[0].message.content.strip()

    except Exception as e:
        return f"❌ Erreur génération email: {str(e)}"