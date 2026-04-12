# ai_backend/services/BO4_caption_service.py
"""
Service de génération de captions Instagram pour VITAL SA
Utilise Groq LLM (llama-3.3-70b-versatile) via l'API OpenAI-compatible.
"""

from groq import Groq

def build_caption_prompt(
    product_name: str,
    gamme: str = "",
    indication: str = "",
    benefice: str = "",
    tone: str = "Professionnel & inspirant",
    langue: str = "français",
) -> str:
    """
    Construit le prompt pour générer une caption Instagram.
    """
    details = []
    if gamme:
        details.append(f"Gamme: {gamme}")
    if indication:
        details.append(f"Indication principale: {indication}")
    if benefice:
        details.append(f"Bénéfice clé: {benefice}")

    details_str = "\n".join(details) if details else "Aucun détail supplémentaire fourni."

    prompt = f"""Tu es un expert en marketing digital spécialisé dans la parapharmacie et les compléments alimentaires de la marque VITAL SA.

Génère une caption Instagram engageante, professionnelle et conforme aux règles de communication pour le produit suivant :

Produit: {product_name}
{details_str}
Ton souhaité: {tone}
Langue: {langue}

La caption doit :
1. Commencer par une accroche forte avec 1-2 emojis pertinents
2. Présenter le produit de façon attrayante (2-3 phrases)
3. Mettre en avant 2-3 bénéfices concrets
4. Inclure un appel à l'action clair (ex: "Disponible en pharmacie", "Demandez conseil à votre pharmacien")
5. Se terminer par 10-15 hashtags pertinents (#parapharmacie #bienetre #sante #complementalimentaire etc.)
6. Faire entre 150 et 250 mots au total
7. Respecter les règles de communication : pas de promesses médicales absolues, utiliser "peut aider", "contribue à", "favorise"

Réponds UNIQUEMENT avec la caption Instagram finale, sans introduction ni explication.
"""
    return prompt


def generate_instagram_caption(
    product_name: str,
    api_key: str,
    gamme: str = "",
    indication: str = "",
    benefice: str = "",
    tone: str = "Professionnel & inspirant",
    langue: str = "français",
    model: str = "llama-3.3-70b-versatile",
    temperature: float = 0.8,
    max_tokens: int = 700,
) -> dict:
    """
    Génère une caption Instagram pour un produit VITAL via Groq.

    Returns:
        dict avec les clés :
            - success (bool)
            - caption (str) si succès
            - error (str) si échec
            - model (str)
            - product (str)
    """
    try:
        client = Groq(api_key=api_key)

        prompt = build_caption_prompt(
            product_name=product_name,
            gamme=gamme,
            indication=indication,
            benefice=benefice,
            tone=tone,
            langue=langue,
        )

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Tu es un expert marketing digital spécialisé dans la parapharmacie. "
                        "Tu génères des captions Instagram percutantes, conformes et engageantes."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        caption = chat_completion.choices[0].message.content.strip()

        return {
            "success": True,
            "caption": caption,
            "model": model,
            "product": product_name,
        }

    except Exception as e:
        return {
            "success": False,
            "caption": "",
            "error": str(e),
            "model": model,
            "product": product_name,
        }


def generate_multiple_captions(
    product_name: str,
    api_key: str,
    tones: list[str] = None,
    **kwargs,
) -> list[dict]:
    """
    Génère plusieurs captions avec des tons différents pour le même produit.
    Utile pour A/B testing.
    """
    if tones is None:
        tones = ["Professionnel & inspirant", "Chaleureux & bienveillant", "Dynamique & motivant"]

    results = []
    for tone in tones:
        result = generate_instagram_caption(
            product_name=product_name,
            api_key=api_key,
            tone=tone,
            **kwargs,
        )
        result["tone"] = tone
        results.append(result)

    return results