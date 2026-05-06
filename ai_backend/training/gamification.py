"""
ai_backend/training/gamification.py
-------------------------------------
Logique de gamification légère : points, badges, niveaux.
Stocké dans st.session_state["gamification"] côté Streamlit.
Pas de base de données — état en mémoire par session.

Usage:
    from ai_backend.training.gamification import update_progress, get_level_info
    state = update_progress(state, event="simulation_complete", score=7.5)
"""

# ── Barème de points ──────────────────────────────────────────────────────────

POINTS_TABLE = {
    "simulation_complete": 50,
    "simulation_score_7plus": 25,     # bonus si score >= 7
    "simulation_score_9plus": 50,     # bonus si score >= 9
    "quiz_question_correct": 10,
    "quiz_complete": 30,
    "flashcard_reviewed": 3,
    "flashcard_session_10": 20,       # bonus session 10 cartes
    "microsim_complete": 40,
}

# ── Niveaux ───────────────────────────────────────────────────────────────────

LEVELS = [
    {"level": 1, "name": "Stagiaire",     "min_points": 0,    "icon": "🌱"},
    {"level": 2, "name": "Junior",        "min_points": 200,  "icon": "🎓"},
    {"level": 3, "name": "Confirmé",      "min_points": 500,  "icon": "💪"},
    {"level": 4, "name": "Senior",        "min_points": 1000, "icon": "🏆"},
    {"level": 5, "name": "Expert VITAL",  "min_points": 2000, "icon": "⭐"},
]

# ── Badges ────────────────────────────────────────────────────────────────────

BADGES = {
    "first_sim":        {"label": "Première simulation",       "icon": "🎯", "condition": "simulations >= 1"},
    "sim_5":            {"label": "5 simulations",             "icon": "🔥", "condition": "simulations >= 5"},
    "sim_10":           {"label": "10 simulations",            "icon": "💯", "condition": "simulations >= 10"},
    "score_8":          {"label": "Score 8+",                  "icon": "⭐", "condition": "best_score >= 8"},
    "score_9":          {"label": "Score 9+",                  "icon": "🌟", "condition": "best_score >= 9"},
    "quiz_master":      {"label": "Quiz Master (50 questions)", "icon": "🧠", "condition": "quiz_correct >= 50"},
    "flashcard_100":    {"label": "100 flashcards",            "icon": "📚", "condition": "flashcards_reviewed >= 100"},
    "objections_pro":   {"label": "Maître des objections",     "icon": "🛡️", "condition": "microsim_objections >= 3"},
    "closing_expert":   {"label": "Expert closing",            "icon": "🎯", "condition": "microsim_closing >= 3"},
}

# ── Compétences trackées ──────────────────────────────────────────────────────

COMPETENCES = [
    "ouverture_permission",
    "gestion_objections",
    "argumentation",
    "closing_engagement",
    "sondage",
    "preuves",
]


# ── État par défaut ───────────────────────────────────────────────────────────

def default_state() -> dict:
    return {
        "total_points": 0,
        "simulations": 0,
        "best_score": 0,
        "quiz_correct": 0,
        "quiz_total": 0,
        "flashcards_reviewed": 0,
        "microsim_objections": 0,
        "microsim_closing": 0,
        "microsim_ouverture": 0,
        "badges_earned": [],
        "competence_scores": {c: [] for c in COMPETENCES},
        "history": [],
    }


# ── Mise à jour ───────────────────────────────────────────────────────────────

def update_progress(state: dict, event: str, **kwargs) -> dict:
    """
    Met à jour l'état gamification selon un événement.
    
    Args:
        state:  dict retourné par default_state() ou existant
        event:  type d'événement (clé dans POINTS_TABLE ou événement spécial)
        **kwargs: données supplémentaires (score, mode, correct, etc.)
    
    Returns:
        state mis à jour
    """
    if not state:
        state = default_state()

    # Points de base
    base_points = POINTS_TABLE.get(event, 0)
    state["total_points"] = state.get("total_points", 0) + base_points

    # Événements spéciaux
    if event == "simulation_complete":
        state["simulations"] = state.get("simulations", 0) + 1
        score = kwargs.get("score", 0)
        state["best_score"] = max(state.get("best_score", 0), score)

        # Bonus score
        if score >= 9:
            state["total_points"] += POINTS_TABLE["simulation_score_9plus"]
        elif score >= 7:
            state["total_points"] += POINTS_TABLE["simulation_score_7plus"]

        # Mise à jour compétences
        scores = kwargs.get("scores", {})
        for comp in COMPETENCES:
            if comp in scores:
                history = state.get("competence_scores", {}).get(comp, [])
                history.append(scores[comp])
                state.setdefault("competence_scores", {})[comp] = history[-10:]  # garder 10 derniers

        # Historique
        state.setdefault("history", []).append({
            "event": "simulation",
            "score": score,
            "points": base_points,
        })

    elif event == "quiz_question_correct":
        state["quiz_correct"] = state.get("quiz_correct", 0) + 1
        state["quiz_total"] = state.get("quiz_total", 0) + 1

    elif event == "quiz_question_wrong":
        state["quiz_total"] = state.get("quiz_total", 0) + 1

    elif event == "flashcard_reviewed":
        state["flashcards_reviewed"] = state.get("flashcards_reviewed", 0) + 1
        if state["flashcards_reviewed"] % 10 == 0:
            state["total_points"] += POINTS_TABLE["flashcard_session_10"]

    elif event == "microsim_complete":
        mode = kwargs.get("mode", "")
        key = f"microsim_{mode}"
        state[key] = state.get(key, 0) + 1

    # Vérification badges
    state = _check_badges(state)

    return state


def _check_badges(state: dict) -> dict:
    """Vérifie et attribue les badges non encore acquis."""
    earned = state.get("badges_earned", [])
    
    checks = {
        "first_sim":        state.get("simulations", 0) >= 1,
        "sim_5":            state.get("simulations", 0) >= 5,
        "sim_10":           state.get("simulations", 0) >= 10,
        "score_8":          state.get("best_score", 0) >= 8,
        "score_9":          state.get("best_score", 0) >= 9,
        "quiz_master":      state.get("quiz_correct", 0) >= 50,
        "flashcard_100":    state.get("flashcards_reviewed", 0) >= 100,
        "objections_pro":   state.get("microsim_objections", 0) >= 3,
        "closing_expert":   state.get("microsim_closing", 0) >= 3,
    }

    for badge_id, condition in checks.items():
        if condition and badge_id not in earned:
            earned.append(badge_id)

    state["badges_earned"] = earned
    return state


# ── Getters ───────────────────────────────────────────────────────────────────

def get_level_info(state: dict) -> dict:
    """Retourne le niveau actuel et la progression vers le suivant."""
    points = state.get("total_points", 0)
    current_level = LEVELS[0]
    next_level = None

    for i, lvl in enumerate(LEVELS):
        if points >= lvl["min_points"]:
            current_level = lvl
            if i + 1 < len(LEVELS):
                next_level = LEVELS[i + 1]

    progress_pct = 0
    if next_level:
        span = next_level["min_points"] - current_level["min_points"]
        earned = points - current_level["min_points"]
        progress_pct = min(100, int(earned / span * 100)) if span > 0 else 100

    return {
        "current": current_level,
        "next": next_level,
        "points": points,
        "progress_pct": progress_pct,
    }


def get_competence_trend(state: dict, competence: str) -> dict:
    """Retourne la tendance d'une compétence (moyenne, progression)."""
    scores = state.get("competence_scores", {}).get(competence, [])
    if not scores:
        return {"average": None, "trend": "no_data", "count": 0}

    avg = round(sum(scores) / len(scores), 1)
    trend = "stable"
    if len(scores) >= 3:
        recent = sum(scores[-3:]) / 3
        older = sum(scores[:len(scores)-3]) / max(1, len(scores) - 3) if len(scores) > 3 else avg
        if recent > older + 0.5:
            trend = "improving"
        elif recent < older - 0.5:
            trend = "declining"

    return {"average": avg, "trend": trend, "count": len(scores), "scores": scores}


def get_summary(state: dict) -> dict:
    """Résumé complet pour l'UI."""
    level_info = get_level_info(state)
    badges = [
        {**BADGES[b], "id": b}
        for b in state.get("badges_earned", [])
        if b in BADGES
    ]
    competences = {
        c: get_competence_trend(state, c)
        for c in COMPETENCES
    }

    return {
        "level": level_info,
        "badges": badges,
        "competences": competences,
        "simulations": state.get("simulations", 0),
        "best_score": state.get("best_score", 0),
        "quiz_accuracy": (
            round(state.get("quiz_correct", 0) / state.get("quiz_total", 1) * 100)
            if state.get("quiz_total", 0) > 0 else None
        ),
    }