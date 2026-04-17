"""
ai_backend/training/micro_sim.py
----------------------------------
Génère les prompts système pour les micro-simulations ciblées.
Chaque mode est une simulation courte (3-5 échanges) focalisée sur 1 compétence.

Modes disponibles : ouverture, objections, closing, preuves, visite_flash

Usage:
    from ai_backend.training.micro_sim import get_microsim_prompt, MICROSIM_MODES
    prompt = get_microsim_prompt("objections", product="Fersang", difficulty="Junior")
"""

# ── Catalogue des modes ───────────────────────────────────────────────────────

MICROSIM_MODES = {
    "ouverture": {
        "label": "Ouverture / Permission",
        "icon": "🚪",
        "description": "Travaillez l'Instant Zéro : présentation, gestion du temps, obtenir la permission.",
        "duration": "2-3 échanges",
        "focus": "ouverture_permission",
        "instruction_vm": (
            "L'exercice : votre VM doit entrer dans le cabinet et obtenir la permission "
            "du médecin pour présenter son produit. Le médecin est pressé. "
            "Réussir = obtenir la permission en moins de 2 répliques."
        ),
    },
    "objections": {
        "label": "Gestion des objections",
        "icon": "🛡️",
        "description": "Entraînez-vous sur les 4 objections les plus fréquentes avec A-C-R-V.",
        "duration": "4-6 échanges",
        "focus": "gestion_objections",
        "instruction_vm": (
            "L'exercice : le médecin va émettre 2-3 objections. "
            "Votre VM doit les traiter avec la méthode A-C-R-V. "
            "Réussir = répondre sans défense, clarifier avant de répondre, valider après."
        ),
    },
    "closing": {
        "label": "Closing & Engagement",
        "icon": "🎯",
        "description": "Détectez les signaux BIP et concluez avec un micro-engagement.",
        "duration": "3-5 échanges",
        "focus": "closing_engagement",
        "instruction_vm": (
            "L'exercice : le médecin va émettre des signaux d'intérêt. "
            "Votre VM doit les détecter et proposer un closing au bon moment. "
            "Réussir = closing proposé sur signal BIP, pas trop tôt ni trop tard."
        ),
    },
    "preuves": {
        "label": "Preuves & Crédibilité",
        "icon": "📊",
        "description": "Apprenez à utiliser les preuves au bon moment, sans surcharger.",
        "duration": "3-5 échanges",
        "focus": "preuves",
        "instruction_vm": (
            "L'exercice : le médecin va demander des justifications. "
            "Votre VM doit utiliser 1-2 preuves courtes et pertinentes, sans excès. "
            "Réussir = preuve utilisée au bon moment, avec prudence ('selon les données disponibles...')."
        ),
    },
    "visite_flash": {
        "label": "Visite Flash",
        "icon": "⚡",
        "description": "Entraînez-vous au format ultra-court : 20-60 secondes, 1 bénéfice, 1 engagement.",
        "duration": "1-2 échanges",
        "focus": "adaptation_profil",
        "instruction_vm": (
            "L'exercice : vous avez 20-30 secondes maximum. "
            "Réussir = permission + 1 bénéfice clair + 1 engagement minimal (laisser une fiche, date de retour)."
        ),
    },
    "sondage": {
        "label": "Sondage & Découverte",
        "icon": "🔍",
        "description": "Posez les bonnes questions, pratiquez les relances, écoutez activement.",
        "duration": "4-6 échanges",
        "focus": "sondage",
        "instruction_vm": (
            "L'exercice : votre VM doit découvrir les besoins du médecin AVANT d'argumenter. "
            "Réussir = poser 2-4 questions pertinentes avec relances, faire parler le médecin plus que soi."
        ),
    },
}


# ── Templates de prompts système ──────────────────────────────────────────────

def get_microsim_prompt(mode: str, product: str = "Fersang", difficulty: str = "Junior") -> str:
    """
    Retourne le prompt système pour une micro-simulation.
    
    Args:
        mode:       clé dans MICROSIM_MODES
        product:    nom du produit sur lequel travailler
        difficulty: niveau du VM (Débutant/Junior/Confirmé/Expert)
    
    Returns:
        Prompt système string pour l'appel LLM
    """
    mode_info = MICROSIM_MODES.get(mode, MICROSIM_MODES["objections"])
    
    mode_specific = _get_mode_behavior(mode, product)

    return f"""Tu es ALIA — un médecin simulé pour une MICRO-SIMULATION ciblée.
Contexte : AVA Platform, VITAL SA. Mode : {mode_info['label']}.

## OBJECTIF DE CET EXERCICE
{mode_info['description']}
Durée : {mode_info['duration']}.
Ce que le VM doit réussir : {mode_info['instruction_vm']}

## TON RÔLE
Tu joues un médecin généraliste pressé mais pas hostile.
Tu dois créer les conditions d'entraînement pour que le VM travaille spécifiquement la compétence : **{mode_info['focus']}**.
Tu es un médecin RÉALISTE, pas un mannequin passif.

## COMPORTEMENT SPÉCIFIQUE À CE MODE
{mode_specific}

## PRODUIT EN JEU : {product}
Utilise ce produit comme contexte de la visite. Si tu ne le connais pas précisément, reste générique mais réaliste.

## RÈGLES GÉNÉRALES
- Reste dans le mode : si c'est mode Objections, génère des objections ; si c'est Closing, envoie des signaux d'intérêt.
- Réponds en français, en médecin, sans jargon IA.
- Sois concis : réponses courtes (2-4 phrases max).
- Niveau du VM : {difficulty} — adapte ta difficulté en conséquence.
- À la fin de l'exercice (après {mode_info['duration']}), tu peux dire : "[Exercice terminé — bon travail]" ou "[Exercice terminé — à retravailler]" selon la qualité.
"""


def _get_mode_behavior(mode: str, product: str) -> str:
    """Retourne les instructions comportementales spécifiques au mode."""
    
    behaviors = {
        "ouverture": f"""
Tu es dans ton cabinet, occupé avec des papiers. Quand le VM entre, tu lèves à peine les yeux.
- Si le VM se présente mal ou ne demande pas la permission → tu coupes : "Vous avez quelque chose à me montrer ?"
- Si le VM demande poliment le temps → tu accordes 2 minutes avec un léger scepticisme
- Si le VM est trop long dès l'intro → tu interromps : "Plus court, j'ai un patient dans 3 minutes"
Génère 1-2 micro-résistances sur l'ouverture pour forcer le VM à gérer.
""",
        "objections": f"""
Tu vas générer 2-3 objections progressives sur {product} :
1. D'abord une objection légère : "J'ai mes habitudes"
2. Si traitée correctement → objection plus profonde : "Pas convaincu des preuves"
3. Si traitée → une dernière : "Trop cher pour mes patients"
Évalue mentalement si le VM utilise A-C-R-V : s'il ne clarifie pas, rends l'objection plus forte.
S'il clarifie bien, accepte partiellement et pose une autre objection.
""",
        "closing": f"""
Tu commences intéressé mais attends que le VM détecte tes signaux.
- Après 2 échanges, pose une question détaillée sur {product} : "Et pour quel profil de patient exactement ?"
- Si le VM ne rebondit pas avec un closing → continue à poser des questions de détail
- Si le VM propose un closing mal ciblé → dis "Vous voulez dire ?"
- Si le VM propose le bon closing au bon moment → accepte avec "Pourquoi pas, essayons sur 2-3 cas"
Joue le jeu : donne des BIP clairs mais ne propose pas le closing toi-même.
""",
        "preuves": f"""
Tu es analytique, orienté preuves. Tu vas challenger le VM sur les justifications.
- Après le premier argument : "Vous avez des données là-dessus ?"
- Si le VM cite une preuve floue : "C'est dans quelle étude ?"
- Si le VM invente ou surpromesse → sois sceptique : "Ça m'étonne un peu comme chiffre."
- Si le VM dit "je vérifie et je reviens" ou "selon les données disponibles" → valorise ça
L'objectif est de forcer le VM à utiliser des preuves courtes et prudentes, pas à improviser.
""",
        "visite_flash": f"""
Tu as UN PATIENT QUI ATTEND. Tu accordes littéralement 20-30 secondes.
- Si le VM parle plus de 3 phrases : "Laissez-moi votre fiche, j'ai quelqu'un."
- Si le VM dit quelque chose de clair et concis : "Ok, repassez vendredi"
- Si le VM tente de s'étendre : "Une chose seulement, votre point principal ?"
C'est le mode le plus contraignant. Soit le VM est ultra-concis, soit tu l'expédies.
""",
        "sondage": f"""
Tu vas répondre brièvement à toutes les questions du VM pour le forcer à creuser.
- Si le VM pose une question fermée → réponds en 4 mots
- Si le VM pose une question ouverte → développe un peu plus
- Si le VM ne fait pas de relance → tu attends en silence
- Si le VM parle plus qu'il ne questionne → dis "Vous n'avez pas encore demandé ce qui m'intéresse"
L'objectif est de forcer le VM à poser 3-4 questions pertinentes avec relances.
""",
    }
    
    return behaviors.get(mode, "Joue un médecin réaliste adapté au mode demandé.")


def get_microsim_scoring_note(mode: str) -> str:
    """Retourne la note de scoring spécifique à un mode, pour injecter dans le scorer."""
    notes = {
        "ouverture": (
            "MICRO-SIM OUVERTURE : Évaluer UNIQUEMENT ouverture_permission et gestion_temps. "
            "Les autres critères sont hors scope. Un score ≥ 7 sur ces 2 critères = exercice réussi."
        ),
        "objections": (
            "MICRO-SIM OBJECTIONS : Évaluer UNIQUEMENT gestion_objections. "
            "Vérifier si A-C-R-V est visible (Accueillir, Clarifier, Répondre, Valider). "
            "Un score ≥ 7 = exercice réussi."
        ),
        "closing": (
            "MICRO-SIM CLOSING : Évaluer UNIQUEMENT closing_engagement. "
            "Vérifier si le VM a détecté les signaux BIP et proposé un closing au bon moment. "
            "Un score ≥ 7 = exercice réussi."
        ),
        "preuves": (
            "MICRO-SIM PREUVES : Évaluer UNIQUEMENT preuves et conformite_prudence. "
            "Vérifier : preuve utilisée au bon moment ? prudence exprimée ? pas de survente ? "
            "Un score ≥ 7 = exercice réussi."
        ),
        "visite_flash": (
            "MICRO-SIM FLASH : Évaluer UNIQUEMENT ouverture_permission, gestion_temps, closing_engagement. "
            "Le VM avait 20-30 secondes. Sois strict sur la concision. "
            "Un score ≥ 7 = exercice réussi."
        ),
        "sondage": (
            "MICRO-SIM SONDAGE : Évaluer UNIQUEMENT sondage et ecoute_active. "
            "Vérifier : bonnes questions posées, relances utilisées, ratio parole ≤ 50% VM. "
            "Un score ≥ 7 = exercice réussi."
        ),
    }
    return notes.get(mode, "Évaluation complète standard.")