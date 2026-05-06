"""
ai_backend/training/flashcards.py
-----------------------------------
Génère des flashcards depuis les données JSON existantes.
Catégories :
  - produits : nom → indications/bénéfices/posologie
  - objections : objection → A-C-R-V
  - etapes : numéro → objectif + script
  - methodes : nom méthode → description

Usage:
    from ai_backend.training.flashcards import get_flashcards
    cards = get_flashcards(category="objections")
"""

import json
import random
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent.parent / "data"


def _to_list(val) -> list:
    if isinstance(val, list):
        return [str(v) for v in val if v]
    elif isinstance(val, str) and val.strip():
        return [val.strip()]
    return []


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


# ── Générateurs de flashcards ─────────────────────────────────────────────────

def _flashcards_produits() -> list[dict]:
    products = _load_products()
    cards = []
    for p in products:
        name = p.get("name", "")
        if not name:
            continue

        indications = _to_list(p.get("indications", []))
        benefices = _to_list(p.get("benefices", p.get("highlights", [])))
        posologie = _to_list(p.get("posologie_detaillee", []))
        ci = _to_list(p.get("contre_indications", []))

        front = f"**{name}**\nQue savez-vous de ce produit ?"
        back_parts = []
        if indications:
            back_parts.append(f"🎯 **Indications** : {', '.join(indications[:3])}")
        if benefices:
            back_parts.append(f"✅ **Bénéfices** : {', '.join(benefices[:2])}")
        if posologie:
            back_parts.append(f"💊 **Posologie** : {posologie[0]}")
        if ci:
            back_parts.append(f"⚠️ **CI** : {ci[0]}")

        if back_parts:
            cards.append({
                "category": "produits",
                "front": front,
                "back": "\n\n".join(back_parts),
                "tag": name,
            })
    return cards


def _flashcards_objections() -> list[dict]:
    scripts = _load_scripts()
    cards = []
    seen = set()

    for script in scripts:
        for obj in script.get("objections", []):
            objection_text = obj.get("objection", "")
            if not objection_text or objection_text in seen:
                continue
            seen.add(objection_text)

            clarifier = obj.get("clarifier", "")
            reponse = obj.get("reponse", "")

            back = f"**A** — Accueillir : *'Je comprends.'*\n\n"
            if clarifier:
                back += f"**C** — Clarifier : *'{clarifier}'*\n\n"
            if reponse:
                back += f"**R** — Répondre : {reponse}\n\n"
            back += "**V** — Valider : *'Est-ce que ça répond à votre point ?'*"

            cards.append({
                "category": "objections",
                "front": f"**Objection :** *'{objection_text}'*\n\nComment répondez-vous avec A-C-R-V ?",
                "back": back,
                "tag": script.get("produit", ""),
            })
    return cards


def _flashcards_etapes() -> list[dict]:
    manuel = _load_manuel()
    etapes = manuel.get("process_visite", {}).get("etapes", [])
    cards = []

    for etape in etapes:
        numero = etape.get("numero", "")
        nom = etape.get("nom", "")
        objectif = etape.get("objectif", "")
        script = etape.get("script_standard", etape.get("phrase_type", ""))

        if not nom:
            continue

        back = f"🎯 **Objectif** : {objectif}\n\n"
        if script:
            back += f"📝 **Script** : *'{script}'*"

        # Ajouter la méthode si dispo
        methode = etape.get("methode", {})
        if methode:
            back += "\n\n**Méthode** :\n"
            for lettre, desc in methode.items():
                back += f"  **{lettre}** — {desc}\n"

        cards.append({
            "category": "etapes",
            "front": f"**Étape {numero} : {nom}**\n\nQuel est l'objectif et comment l'exécuter ?",
            "back": back.strip(),
            "tag": f"Étape {numero}",
        })
    return cards


def _flashcards_methodes() -> list[dict]:
    """Flashcards sur les méthodes clés : A-C-R-V, QARE, BIP, SONCAS, 4 styles."""
    methodes = [
        {
            "nom": "A-C-R-V",
            "contexte": "Gestion des objections",
            "contenu": (
                "**A** — Accueillir : *'Je comprends'* — ne jamais ignorer\n\n"
                "**C** — Clarifier : *'Quand vous dites X, c'est plutôt... ?'*\n\n"
                "**R** — Répondre : fait + preuve courte + option pratique\n\n"
                "**V** — Valider : *'Est-ce que ça répond à votre point ?'*"
            ),
        },
        {
            "nom": "QARE (Synthèse)",
            "contexte": "Phase synthèse — après le sondage",
            "contenu": (
                "Reformuler les besoins validés avant d'argumenter.\n\n"
                "Phrase type : *'Si je résume : votre priorité c'est X chez Y, "
                "et votre attente principale c'est Z. C'est bien ça ?'*\n\n"
                "L'accord du médecin = feu vert pour argumenter."
            ),
        },
        {
            "nom": "Signaux BIP",
            "contexte": "Phase closing — quand conclure ?",
            "contenu": (
                "**B**on **I**nvestissement **P**atient — signaux à détecter :\n\n"
                "• Questions détaillées (posologie, format, durée)\n"
                "• Disparition des objections\n"
                "• Demande de support / échantillon\n"
                "• Projection d'usage : *'Pour quel type de patient ?'*\n\n"
                "Closing modèle : *'Est-ce que vous seriez d'accord pour l'essayer "
                "chez 2-3 patients ?'*"
            ),
        },
        {
            "nom": "4 Styles médecins",
            "contexte": "Adaptation du discours",
            "contenu": (
                "**Analysant** → preuves, données, mécanisme\n\n"
                "**Contrôlant** → efficacité, aller à l'essentiel, pas de relation\n\n"
                "**Facilitant** → relation, confiance, écoute\n\n"
                "**Promouvant** → innovation, nouveauté, être pionnier"
            ),
        },
        {
            "nom": "SONCAS",
            "contexte": "Leviers d'argumentation",
            "contenu": (
                "**S** — Sécurité : preuve, tolérance, minimiser risques\n\n"
                "**O** — Orgueil : reconnaissance, être à la pointe\n\n"
                "**N** — Nouveauté : innovation, cutting-edge\n\n"
                "**C** — Confort : facilité, simplicité, observance\n\n"
                "**A** — Argent : rapport qualité/prix, coût\n\n"
                "**S** — Sympathie : relation, confiance, service"
            ),
        },
        {
            "nom": "Formats de visite",
            "contexte": "Choisir le bon format",
            "contenu": (
                "**Flash (20-60s)** : permission → 1 bénéfice → 1 engagement minimal\n\n"
                "**Standard (2-4 min)** : permission → 2 questions → synthèse → "
                "2-3 arguments → 1-2 objections → closing\n\n"
                "**Approfondie (5-8 min)** : découverte riche → segmentation → "
                "preuve → plan de test → suivi"
            ),
        },
    ]

    cards = []
    for m in methodes:
        cards.append({
            "category": "methodes",
            "front": f"**{m['nom']}**\n\n*Contexte : {m['contexte']}*\n\nDécrivez cette méthode.",
            "back": m["contenu"],
            "tag": m["nom"],
        })
    return cards


# ── Interface publique ────────────────────────────────────────────────────────

CATEGORY_GENERATORS = {
    "produits": _flashcards_produits,
    "objections": _flashcards_objections,
    "etapes": _flashcards_etapes,
    "methodes": _flashcards_methodes,
}


def get_flashcards(category: str = "all", topic: str = None, shuffle: bool = True) -> list[dict]:
    """
    Retourne les flashcards d'une catégorie.
    
    Args:
        category: "produits", "objections", "etapes", "methodes", ou "all"
        topic: filtre optionnel (compatibilité avec l'API)
        shuffle: mélanger l'ordre
    
    Returns:
        Liste de dicts {category, front, back, tag}
    """
    # Si topic est fourni, l'utiliser comme catégorie prioritaire
    effective_category = category
    
    if topic is not None:
        # Normaliser le topic
        topic_map = {
            "produit": "produits",
            "produits": "produits",
            "objections": "objections",
            "objection": "objections",
            "methode": "methodes",
            "methodes": "methodes",
            "etapes": "etapes",
            "etape": "etapes",
            "all": "all",
            "mixte": "all",
        }
        effective_category = topic_map.get(topic.lower(), category)
    
    # Générer les cartes selon la catégorie
    if effective_category == "all":
        cards = []
        for gen in CATEGORY_GENERATORS.values():
            cards.extend(gen())
    else:
        gen = CATEGORY_GENERATORS.get(effective_category)
        cards = gen() if gen else []
        
        # Si pas de cartes trouvées, prendre toutes les catégories
        if not cards:
            for gen in CATEGORY_GENERATORS.values():
                cards.extend(gen())

    if shuffle and cards:
        random.shuffle(cards)

    return cards


def get_flashcard_stats() -> dict:
    """Retourne le nombre de flashcards disponibles par catégorie."""
    return {cat: len(gen()) for cat, gen in CATEGORY_GENERATORS.items()}