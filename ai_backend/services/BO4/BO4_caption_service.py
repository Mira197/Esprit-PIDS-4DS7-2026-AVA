# ai_backend/services/BO4/BO4_caption_service.py
from groq import Groq

def build_caption_prompt(product_name, gamme="", indication="", benefice="", tone="Professionnel & inspirant", langue="français"):
    details = []
    if gamme:      details.append(f"Gamme: {gamme}")
    if indication: details.append(f"Indication principale: {indication}")
    if benefice:   details.append(f"Bénéfice clé: {benefice}")
    details_str = "\n".join(details) if details else "Aucun détail supplémentaire fourni."

    # Map langue code -> instruction claire
    lang_instruction = {
        "français":  "IMPORTANT: Rédige EXCLUSIVEMENT en français. Chaque mot doit être en français.",
        "english":   "IMPORTANT: Write EXCLUSIVELY in English. Every single word must be in English.",
        "العربية":   "مهم جداً: اكتب النص بالكامل باللغة العربية فقط. يجب أن تكون كل كلمة بالعربية.",
    }.get(langue, f"IMPORTANT: Rédige EXCLUSIVEMENT en {langue}.")

    return f"""Tu es un expert en marketing digital spécialisé dans la parapharmacie et les compléments alimentaires de la marque VITAL SA.

{lang_instruction}

Génère une caption Instagram engageante, professionnelle et conforme aux règles de communication pour le produit suivant :

Produit: {product_name}
{details_str}
Ton souhaité: {tone}
Langue cible: {langue}

La caption doit :
1. Commencer par une accroche forte avec 1-2 emojis pertinents
2. Présenter le produit de façon attrayante (2-3 phrases)
3. Mettre en avant 2-3 bénéfices concrets
4. Inclure un appel à l'action clair
5. Se terminer par 10-15 hashtags pertinents (en {langue})
6. Faire entre 150 et 250 mots au total
7. Respecter les règles : pas de promesses médicales absolues

{lang_instruction}
Réponds UNIQUEMENT avec la caption Instagram finale, sans introduction ni explication.
"""


def generate_instagram_caption(product_name, api_key, gamme="", indication="", benefice="",
                                tone="Professionnel & inspirant", langue="français",
                                model="llama-3.3-70b-versatile", temperature=0.8, max_tokens=700):
    try:
        client = Groq(api_key=api_key)
        prompt = build_caption_prompt(product_name, gamme, indication, benefice, tone, langue)
        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": f"Tu es un expert marketing digital spécialisé dans la parapharmacie. Tu génères des captions Instagram percutantes, conformes et engageantes. Tu réponds TOUJOURS dans la langue demandée : {langue}."},
                {"role": "user", "content": prompt},
            ],
            model=model, temperature=temperature, max_tokens=max_tokens,
        )
        return {"success": True, "caption": chat_completion.choices[0].message.content.strip(), "model": model, "product": product_name}
    except Exception as e:
        return {"success": False, "caption": "", "error": str(e), "model": model, "product": product_name}


# ✅ NOUVELLE FONCTION — correction NLP via Groq
def improve_caption(text: str, api_key: str, langue: str = "français",
                    model: str = "llama-3.3-70b-versatile") -> dict:
    """
    Corrige uniquement l'orthographe et la grammaire du texte fourni.
    Conserve les emojis, hashtags, structure et sens.
    """
    try:
        client = Groq(api_key=api_key)

        system_prompt = """Tu es un correcteur orthographique et grammatical expert.
Corrige UNIQUEMENT les fautes d'orthographe, de grammaire et de syntaxe.
Ne change PAS le sens, ne reformule PAS, ne supprime PAS de contenu.
Conserve TOUS les emojis, hashtags (#), sauts de ligne et la structure d'origine.
IMPORTANT: Conserve la langue d'origine du texte — ne traduis JAMAIS.
Réponds UNIQUEMENT avec le texte corrigé, sans explication ni commentaire."""

        user_prompt = f"Langue: {langue}\n\nTexte à corriger:\n{text}"

        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            model=model,
            temperature=0.1,   # très bas pour une correction fidèle
            max_tokens=1000,
        )
        corrected = chat_completion.choices[0].message.content.strip()
        return {"success": True, "caption": corrected}

    except Exception as e:
        return {"success": False, "error": str(e)}