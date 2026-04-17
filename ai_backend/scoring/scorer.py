"""
ai_backend/scoring/scorer.py
-----------------
Analyse la transcription de la visite et retourne un score structuré.
Utilise Groq API pour l'évaluation basée sur un prompt détaillé.
"""

import json
from groq import Groq
from ai_backend.prompts.system_prompts import get_scorer_system_prompt, get_coach_feedback_prompt

# Modèle Groq utilisé pour le scoring (bon rapport qualité/vitesse)
GROQ_MODEL = "llama-3.3-70b-versatile"


def format_conversation(messages: list[dict]) -> str:
    """Formate la conversation Streamlit en texte lisible pour l'évaluateur."""
    lines = []
    for msg in messages:
        role = "VM (Visiteur Médical)" if msg["role"] == "user" else "Médecin (ALIA)"
        lines.append(f"{role}: {msg['content']}")
    return "\n".join(lines)


def score_visit(
    messages: list[dict],
    api_key: str,
    difficulty: str = "Junior",
    visit_format: str = "Standard (2-4 min)",
) -> dict:
    """
    Évalue la performance du VM sur une conversation.

    Args:
        messages:     Liste des messages [{"role": "user"|"assistant", "content": str}]
        api_key:      Clé API Groq
        difficulty:   Niveau choisi pour la simulation (Débutant/Junior/Confirmé/Expert)
        visit_format: Format de visite (Flash/Standard/Approfondie)

    Returns:
        Dict avec scores et feedback structuré
    """
    if len(messages) < 4:
        return {"error": "Conversation trop courte pour être évaluée (minimum 4 échanges)."}

    conversation_text = format_conversation(messages)
    client = Groq(api_key=api_key)

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            max_tokens=2000,
            messages=[
                {"role": "system", "content": get_scorer_system_prompt(difficulty, visit_format)},
                {
                    "role": "user",
                    "content": f"Voici la transcription de la visite à évaluer:\n\n{conversation_text}"
                },
            ],
        )

        raw = response.choices[0].message.content.strip()

        # Nettoyer les balises markdown si présentes
        if "```" in raw:
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        score_data = json.loads(raw)
        return score_data

    except json.JSONDecodeError as e:
        return {"error": f"Erreur parsing JSON: {e}", "raw": raw}
    except Exception as e:
        return {"error": f"Erreur API Groq: {e}"}


def get_coach_advice(score_data: dict, messages: list[dict], api_key: str) -> str:
    """
    Génère un feedback coach court basé sur le score.
    """
    conversation_text = format_conversation(messages)
    client = Groq(api_key=api_key)

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            max_tokens=500,
            messages=[
                {
                    "role": "user",
                    "content": get_coach_feedback_prompt(score_data, conversation_text)
                }
            ],
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Erreur lors de la génération du feedback: {e}"