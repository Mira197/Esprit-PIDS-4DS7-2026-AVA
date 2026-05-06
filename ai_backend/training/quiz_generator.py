"""
ai_backend/training/quiz_generator.py
---------------------------------------
Génère des QCM à partir du catalogue produit JSON et des scripts.
Deux types :
  - quiz_produit : indications, bénéfices, composition, posologie, CI, bon produit selon cas
  - quiz_situationnel : scénarios "Que feriez-vous si..." basés sur les étapes et objections

Usage:
    from ai_backend.training.quiz_generator import get_product_quiz, get_situational_quiz
    questions = get_product_quiz(products, n=5)
"""

import json
import random
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent.parent / "data"


# ── Loaders ──────────────────────────────────────────────────────────────────

def _load_products() -> list[dict]:
    try:
        with open(DATA_DIR / "parapharmacie_vital_final_v2.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _load_scripts() -> list[dict]:
    try:
        with open(DATA_DIR / "scripts_top_sellers.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _load_manuel() -> dict:
    try:
        with open(DATA_DIR / "manuel_visite.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _to_list(val) -> list:
    if isinstance(val, list):
        return [str(v) for v in val if v]
    elif isinstance(val, str) and val.strip():
        return [val.strip()]
    return []


# ── Quiz Produits ─────────────────────────────────────────────────────────────

def get_product_quiz(n: int = 5, topic_filter: str = None) -> list[dict]:
    """
    Génère n questions QCM sur les produits VITAL.
    
    Chaque question a :
        question, options (list[str]), correct_index (int), explanation (str), product (str)
    
    Args:
        n: nombre de questions
        topic_filter: filtre optionnel ("indications", "benefices", "posologie", etc.)
    """
    products = _load_products()
    if not products:
        return _fallback_product_quiz(n)

    # Filtrer les produits avec assez d'infos
    valid = [p for p in products if p.get("name") and (
        _to_list(p.get("indications", [])) or
        p.get("description", "").strip()
    )]

    if len(valid) < 4:
        return _fallback_product_quiz(n)

    questions = []
    generators = [
        _q_indication,
        _q_benefice,
        _q_bon_produit,
        _q_contre_indication,
    ]

    attempts = 0
    while len(questions) < n and attempts < n * 5:
        attempts += 1
        product = random.choice(valid)
        gen = random.choice(generators)
        q = gen(product, valid)
        if q:
            questions.append(q)

    return questions[:n]


def _q_indication(product: dict, all_products: list) -> dict | None:
    """Question : quelle est l'indication principale de ce produit ?"""
    indications = _to_list(product.get("indications", []))
    if not indications:
        return None

    correct = indications[0]
    
    # Distracteurs depuis d'autres produits
    distractors = []
    for p in random.sample(all_products, min(6, len(all_products))):
        if p["name"] != product["name"]:
            d_list = _to_list(p.get("indications", []))
            if d_list:
                distractors.append(d_list[0])
    
    if len(distractors) < 3:
        return None

    options = [correct] + random.sample(distractors, 3)
    random.shuffle(options)

    return {
        "type": "produit",
        "subtopic": "indication",
        "product": product.get("name", ""),
        "question": f"Quelle est l'indication principale de **{product.get('name', '')}** ?",
        "options": options,
        "correct_index": options.index(correct),
        "explanation": f"{product.get('name', '')} est indiqué pour : {', '.join(indications[:2])}.",
    }


def _q_benefice(product: dict, all_products: list) -> dict | None:
    """Question : quel est un bénéfice clé de ce produit ?"""
    benefices = _to_list(product.get("benefices", product.get("highlights", [])))
    if not benefices:
        return None

    correct = benefices[0]
    distractors = []
    for p in random.sample(all_products, min(6, len(all_products))):
        if p["name"] != product["name"]:
            b_list = _to_list(p.get("benefices", p.get("highlights", [])))
            if b_list:
                distractors.append(b_list[0])

    if len(distractors) < 3:
        return None

    options = [correct] + random.sample(distractors, 3)
    random.shuffle(options)

    return {
        "type": "produit",
        "subtopic": "benefice",
        "product": product.get("name", ""),
        "question": f"Quel est un bénéfice clé de **{product.get('name', '')}** ?",
        "options": options,
        "correct_index": options.index(correct),
        "explanation": f"Les bénéfices de {product.get('name', '')} incluent : {', '.join(benefices[:2])}.",
    }


def _q_bon_produit(target: dict, all_products: list) -> dict | None:
    """Question : quel produit recommandez-vous dans ce cas patient ?"""
    indications = _to_list(target.get("indications", []))
    if not indications:
        return None

    correct = target.get("name", "")
    distractors = [p.get("name", "") for p in all_products
                   if p.get("name", "") and p.get("name", "") != correct]

    if len(distractors) < 3:
        return None

    options = [correct] + random.sample(distractors, 3)
    random.shuffle(options)

    cas = indications[0]
    return {
        "type": "produit",
        "subtopic": "bon_produit",
        "product": correct,
        "question": f"Un médecin cherche un produit pour : *{cas}*. Quel produit VITAL recommandez-vous ?",
        "options": options,
        "correct_index": options.index(correct),
        "explanation": f"{correct} est le produit adapté pour cette indication.",
    }


def _q_contre_indication(product: dict, all_products: list) -> dict | None:
    """Question : quelle contre-indication est correcte pour ce produit ?"""
    cis = _to_list(product.get("contre_indications", []))
    if not cis:
        return None

    correct = cis[0]
    # Distracteurs : CI d'autres produits ou fausses CI
    false_cis = [
        "Utilisation après les repas",
        "Association avec un autre complément",
        "Prise le matin à jeun",
        "Cure de moins de 30 jours",
    ]
    
    distractors = []
    for p in random.sample(all_products, min(5, len(all_products))):
        if p["name"] != product["name"]:
            c_list = _to_list(p.get("contre_indications", []))
            if c_list:
                distractors.append(c_list[0])
    distractors += false_cis
    distractors = [d for d in distractors if d != correct]

    if len(distractors) < 3:
        return None

    options = [correct] + random.sample(distractors, 3)
    random.shuffle(options)

    return {
        "type": "produit",
        "subtopic": "contre_indication",
        "product": product.get("name", ""),
        "question": f"Quelle contre-indication s'applique à **{product.get('name', '')}** ?",
        "options": options,
        "correct_index": options.index(correct),
        "explanation": f"Contre-indication principale de {product.get('name', '')} : {correct}.",
    }


def _fallback_product_quiz(n: int) -> list[dict]:
    """Questions de secours si le JSON est vide."""
    return [{
        "type": "produit",
        "subtopic": "general",
        "product": "VITAL SA",
        "question": "Quel est le processus de visite recommandé par VITAL SA ?",
        "options": ["6 étapes structurées", "3 étapes libres", "Script fixe", "Improvisation"],
        "correct_index": 0,
        "explanation": "Le process VITAL comporte 6 étapes : Introduction, Sondage, Synthèse, Objections, Argumentation, Conclusion.",
    }] * min(n, 1)


# ── Quiz Situationnels ─────────────────────────────────────────────────────────

# Banque de questions situationnelles basées sur la méthodologie VITAL
_SITUATIONAL_BANK = [
    {
        "subtopic": "ouverture",
        "question": "Le médecin vous dit dès l'entrée : 'J'ai 30 secondes, pas plus.' Que faites-vous ?",
        "options": [
            "Basculer immédiatement en mode Flash : 1 bénéfice + 1 engagement minimal",
            "Présenter quand même tout votre argumentaire standard",
            "Demander un rendez-vous pour la prochaine fois et partir",
            "Insister poliment pour avoir plus de temps",
        ],
        "correct_index": 0,
        "explanation": "En mode Flash, on adapte : permission → 1 bénéfice → 1 engagement (laisser une fiche, repasser). Respecter le temps, c'est respecter le médecin.",
    },
    {
        "subtopic": "objections",
        "question": "Le médecin dit : 'J'ai mes habitudes, ça marche bien.' Quelle est la meilleure réponse A-C-R-V ?",
        "options": [
            "Clarifier : 'Sur quel profil de patient êtes-vous le moins satisfait ?' puis proposer un plan B",
            "Argumenter immédiatement les avantages de votre produit",
            "Valider sans répondre : 'Je comprends tout à fait.'",
            "Citer des études comparatives pour contrer ses habitudes",
        ],
        "correct_index": 0,
        "explanation": "A-C-R-V : Accueillir → Clarifier (identifier le profil insatisfait) → Répondre (plan B ciblé) → Valider. Ne jamais attaquer les habitudes de front.",
    },
    {
        "subtopic": "synthese",
        "question": "Après le sondage, le médecin a exprimé deux préoccupations. Que faites-vous avant d'argumenter ?",
        "options": [
            "Reformuler les deux besoins et demander validation : 'Si je résume, votre priorité c'est X et Y, c'est bien ça ?'",
            "Argumenter directement sur le premier besoin exprimé",
            "Poser encore des questions pour explorer d'autres besoins",
            "Lancer votre argumentaire produit complet",
        ],
        "correct_index": 0,
        "explanation": "La Synthèse QARE (Que / Aligner / Reformuler / Engager) est essentielle pour valider la compréhension avant d'argumenter. Ça évite d'argumenter à côté.",
    },
    {
        "subtopic": "closing",
        "question": "Le médecin commence à poser des questions détaillées sur la posologie. Quel signal est-ce ?",
        "options": [
            "Signal BIP : il s'intéresse concrètement → préparer le closing",
            "Objection déguisée : il cherche à esquiver",
            "Signe d'indifférence : les questions de détail ne signifient rien",
            "Invitation à approfondir l'argumentation scientifique",
        ],
        "correct_index": 0,
        "explanation": "Les questions détaillées (posologie, profil patient, format) sont des signaux BIP (Bon Investissement Patient). C'est le moment d'orienter vers le closing.",
    },
    {
        "subtopic": "sondage",
        "question": "Vous avez posé 2 questions. Le médecin répond brièvement. Que faire ensuite ?",
        "options": [
            "Utiliser une relance ouverte : 'Et sur quel profil patient ça vous pose le plus problème ?'",
            "Commencer l'argumentation, vous avez assez d'informations",
            "Poser 3 questions supplémentaires pour être sûr",
            "Faire une synthèse immédiatement",
        ],
        "correct_index": 0,
        "explanation": "La relance ouvre la réponse courte du médecin. Ratio parole ≤ 50% pour le VM : écouter plus qu'argumenter.",
    },
    {
        "subtopic": "objections",
        "question": "Le médecin dit : 'Pas convaincu.' Quelle est la première chose à faire selon A-C-R-V ?",
        "options": [
            "Clarifier : 'Il vous manque plutôt une preuve, un profil patient ou une info tolérance ?'",
            "Argumenter plus fort pour le convaincre",
            "Valider son ressenti et passer à autre chose",
            "Lui proposer un échantillon pour clore la discussion",
        ],
        "correct_index": 0,
        "explanation": "Avant de répondre, clarifier QUEL aspect manque. Sinon, vous répondez à côté et perdez en crédibilité.",
    },
    {
        "subtopic": "argumentation",
        "question": "Quelle structure d'argumentation est recommandée par VITAL SA ?",
        "options": [
            "Besoin validé → avantage → preuve courte → profil patient + usage",
            "Composition → études → prix → avantages",
            "Avantages → objections potentielles → closing",
            "Message produit → gamme complète → suivi CRM",
        ],
        "correct_index": 0,
        "explanation": "Structure : besoin (1 phrase) → 2-3 avantages max orientés patient → 1 preuve courte → pour qui et comment. Ne pas surcharger.",
    },
    {
        "subtopic": "flash",
        "question": "En visite Flash, vous avez 20 secondes. Quelle est la structure optimale ?",
        "options": [
            "Permission → 1 bénéfice patient → 1 engagement minimal (fiche, prochain passage)",
            "Introduction complète → 2 arguments → closing",
            "Poser des questions découverte pour comprendre le besoin",
            "Présenter la gamme complète rapidement",
        ],
        "correct_index": 0,
        "explanation": "Flash : permission + 1 bénéfice + 1 engagement minimal. Tout le reste est pour les formats Standard et Approfondi.",
    },
]


def get_situational_quiz(n: int = 5, subtopic_filter: str = None) -> list[dict]:
    """
    Retourne n questions situationnelles.
    
    Args:
        n: nombre de questions
        subtopic_filter: filtre par thème (objections, ouverture, closing, etc.)
    """
    bank = _SITUATIONAL_BANK
    if subtopic_filter:
        bank = [q for q in bank if q.get("subtopic") == subtopic_filter]
    
    if not bank:
        bank = _SITUATIONAL_BANK

    # Ajouter infos de type
    questions = []
    for q in random.sample(bank, min(n, len(bank))):
        questions.append({
            "type": "situationnel",
            **q,
        })

    return questions


def get_mixed_quiz(n: int = 8, product_ratio: float = 0.5) -> list[dict]:
    """
    Génère un quiz mixte : moitié produits, moitié situationnel.
    """
    n_prod = int(n * product_ratio)
    n_sit = n - n_prod

    product_qs = get_product_quiz(n=n_prod)
    sit_qs = get_situational_quiz(n=n_sit)

    combined = product_qs + sit_qs
    random.shuffle(combined)
    return combined