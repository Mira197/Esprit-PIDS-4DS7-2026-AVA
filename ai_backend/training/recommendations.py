"""
ai_backend/training/recommendations.py
---------------------------------------
Analyse les scores d'une simulation et recommande les exercices ciblés
les plus pertinents à faire ensuite.

Usage:
    from ai_backend.training.recommendations import get_recommendations
    recs = get_recommendations(score_data)
"""

# Seuil en dessous duquel une compétence est considérée "faible"
WEAK_THRESHOLD = 6.5

# Mapping critère de score → mode d'entraînement recommandé
SCORE_TO_MODE = {
    "ouverture_permission": {
        "mode": "ouverture",
        "label": "Mode Ouverture / Permission",
        "description": "Travailler l'Instant Zéro : présentation, gestion du temps, obtenir la permission.",
        "icon": "🚪",
        "priority": 1,
    },
    "gestion_objections": {
        "mode": "objections",
        "label": "Mode Objections",
        "description": "S'entraîner sur les 4 objections les plus fréquentes avec la méthode A-C-R-V.",
        "icon": "🛡️",
        "priority": 1,
    },
    "preuves": {
        "mode": "preuves",
        "label": "Mode Preuves & Crédibilité",
        "description": "Apprendre à utiliser les preuves au bon moment, sans surcharger.",
        "icon": "📊",
        "priority": 2,
    },
    "closing_engagement": {
        "mode": "closing",
        "label": "Mode Closing & Engagement",
        "description": "Détecter les signaux BIP et conclure avec un micro-engagement.",
        "icon": "🎯",
        "priority": 1,
    },
    "sondage": {
        "mode": "sondage",
        "label": "Mode Sondage & Découverte",
        "description": "Poser les bonnes questions, enchaîner les relances, pratiquer l'écoute active.",
        "icon": "🔍",
        "priority": 2,
    },
    "argumentation": {
        "mode": "argumentation",
        "label": "Mode Argumentation",
        "description": "Structurer : besoin validé → avantage → preuve → usage. Sans surcharger.",
        "icon": "💬",
        "priority": 2,
    },
    "synthese": {
        "mode": "synthese",
        "label": "Mode Synthèse QARE",
        "description": "Pratiquer la reformulation et la validation du besoin avant d'argumenter.",
        "icon": "🔄",
        "priority": 3,
    },
    "adaptation_profil": {
        "mode": "visite_flash",
        "label": "Mode Visite Flash",
        "description": "S'entraîner à adapter rapidement son discours selon le style du médecin.",
        "icon": "⚡",
        "priority": 3,
    },
}

# Mapping mode → exercices complémentaires (quiz, flashcards)
MODE_TO_EXERCISES = {
    "ouverture": ["flashcard_etapes", "quiz_situations_ouverture"],
    "objections": ["flashcard_objections", "quiz_situations_objections"],
    "preuves": ["quiz_produits_preuves", "flashcard_produits"],
    "closing": ["flashcard_etapes", "quiz_situations_closing"],
    "sondage": ["flashcard_methodes", "quiz_situations_sondage"],
    "argumentation": ["quiz_produits", "flashcard_produits"],
    "synthese": ["flashcard_methodes", "quiz_situations_synthese"],
    "visite_flash": ["quiz_situations_flash", "flashcard_etapes"],
}


def get_recommendations(score_data: dict, max_recs: int = 3) -> list[dict]:
    """
    Analyse le score_data et retourne une liste ordonnée de recommandations.
    
    Args:
        score_data: Dict retourné par scorer.score_visit()
        max_recs:   Nombre max de recommandations à retourner
    
    Returns:
        Liste de dicts avec mode, label, description, icon, score, exercises
    """
    if not score_data or "scores" not in score_data:
        return []

    scores = score_data.get("scores", {})
    weak_areas = []

    for critere, mapping in SCORE_TO_MODE.items():
        score = scores.get(critere, 10)
        if score < WEAK_THRESHOLD:
            weak_areas.append({
                **mapping,
                "score": score,
                "critere": critere,
                "deficit": WEAK_THRESHOLD - score,
                "exercises": MODE_TO_EXERCISES.get(mapping["mode"], []),
            })

    # Trier par : priorité (asc) puis déficit (desc)
    weak_areas.sort(key=lambda x: (x["priority"], -x["deficit"]))

    return weak_areas[:max_recs]


def get_recommendation_summary(score_data: dict) -> str:
    """Retourne un texte court de synthèse pour afficher après simulation."""
    recs = get_recommendations(score_data, max_recs=2)
    if not recs:
        return "✅ Belle performance ! Continuez avec une simulation en mode Expert."
    
    labels = [r["label"] for r in recs]
    return f"💡 Entraînement recommandé : {' → '.join(labels)}"