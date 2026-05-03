"""
ai_backend/training/ai_generator.py
-------------------------------------
Génération dynamique de flashcards et de quiz via RAG (ChromaDB) + LLM (Groq).
Cache local JSON pour éviter les appels répétés.

Fonctions publiques :
    generate_flashcards(category, product, level, n, api_key, retriever_fn) -> list[dict]
    generate_flashcards_simple(topic, api_key) -> list[dict]  # Version simplifiée pour l'API
    generate_quiz(quiz_type, topic, product, n, api_key, retriever_fn) -> list[dict]
    generate_quiz_simple(quiz_type, n, api_key) -> list[dict]  # Version simplifiée pour l'API
"""

import json
import hashlib
import time
from pathlib import Path
from groq import Groq

# ── Cache ─────────────────────────────────────────────────────────────────────
# NOTE: This project lives under D:\AVA\... (repo/workspace root).
# Using parents[3] from ai_backend/training would resolve to the drive root (D:\),
# which stores cache in D:\cache\ai_generator. We want it inside the repo:
# D:\AVA\cache\ai_generator.
_REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = _REPO_ROOT / "cache" / "ai_generator"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Backward-compat: older versions wrote cache to the drive root.
_OLD_CACHE_DIR = Path(__file__).resolve().parents[3] / "cache" / "ai_generator"
CACHE_TTL_SECONDS = 24 * 3600  # 24 h

GROQ_MODEL = "llama-3.3-70b-versatile"


def _cache_key(params: dict) -> str:
    raw = json.dumps(params, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(raw.encode()).hexdigest()


def _cache_path(key: str, base_dir: Path = CACHE_DIR) -> Path:
    return base_dir / f"{key}.json"


def _cache_read(key: str):
    # Prefer new cache location
    for base in (CACHE_DIR, _OLD_CACHE_DIR):
        p = _cache_path(key, base)
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if time.time() - data.get("ts", 0) < CACHE_TTL_SECONDS:
                return data.get("payload")
        except Exception:
            continue
    return None


def _cache_write(key: str, payload) -> None:
    try:
        _cache_path(key, CACHE_DIR).write_text(
            json.dumps({"ts": time.time(), "payload": payload}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


# ── Helpers LLM ───────────────────────────────────────────────────────────────

def _call_groq(api_key: str, system: str, user: str, max_tokens: int = 1200) -> str:
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=GROQ_MODEL,
        max_tokens=max_tokens,
        temperature=0.4,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return resp.choices[0].message.content.strip()


def _extract_json(raw: str):
    """Extrait un JSON depuis la réponse LLM même si entouré de backticks."""
    raw = raw.strip()
    if "```" in raw:
        parts = raw.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            if part.startswith("[") or part.startswith("{"):
                raw = part
                break
    return json.loads(raw)


# ══════════════════════════════════════════════════════════════════════════════
# FLASHCARDS DYNAMIQUES
# ══════════════════════════════════════════════════════════════════════════════

_FLASHCARD_SYSTEM = """Tu es un expert pédagogique pour la formation de visiteurs médicaux VITAL SA.
Génère UNIQUEMENT à partir du contexte fourni — n'invente rien hors contexte.
Réponds EXCLUSIVEMENT avec un tableau JSON valide, sans texte avant ni après.
Format strict de chaque carte :
{
  "category": "<catégorie>",
  "tag": "<tag court>",
  "front": "<question pédagogique claire>",
  "back": "<réponse structurée avec émojis et markdown>",
  "level": "<Débutant|Junior|Confirmé|Expert>"
}
Règles :
- Utilise **gras**, émojis, listes pour le 'back'.
- Le 'front' pose UNE question claire.
- N'invente pas de données chiffrées ou d'études si absentes du contexte.
- Si le contexte est insuffisant pour une carte de qualité, n'en génère pas."""

_FLASHCARD_CATEGORY_HINTS = {
    "produits": "Génère des flashcards sur les produits : indications, bénéfices, posologie, contre-indications.",
    "objections": "Génère des flashcards sur les objections médicales avec la méthode A-C-R-V (Accueillir-Clarifier-Répondre-Valider).",
    "etapes": "Génère des flashcards sur les étapes du process de visite médicale VITAL SA.",
    "methodes": "Génère des flashcards sur les méthodes clés : A-C-R-V, SONCAS, BIP, 4 styles médecins, QARE.",
    "all": "Génère un mix de flashcards couvrant produits, objections, étapes de visite et méthodes.",
}


def generate_flashcards(
    category: str,
    product: str,
    level: str,
    n: int,
    api_key: str,
    retriever_fn,
    cache_mode: str = "use",
) -> list[dict]:
    """
    Génère n flashcards dynamiques via RAG + Groq.

    Args:
        category:     "produits"|"objections"|"etapes"|"methodes"|"all"
        product:      nom du produit focus (ex: "Fersang")
        level:        niveau du VM (Débutant/Junior/Confirmé/Expert)
        n:            nombre de cartes à générer
        api_key:      clé Groq
        retriever_fn: fonction retrieve(query, collections, n_results) -> str
    Returns:
        Liste de dicts {category, tag, front, back, level}
    """
    params = {"type": "flashcard", "category": category, "product": product, "level": level, "n": n}
    key = _cache_key(params)
    if cache_mode != "refresh":
        cached = _cache_read(key)
        if cached:
            return cached
        if cache_mode == "only":
            raise ValueError("Aucune flashcard en cache pour ces paramètres")

    # Construire la requête RAG selon la catégorie
    hint = _FLASHCARD_CATEGORY_HINTS.get(category, _FLASHCARD_CATEGORY_HINTS["all"])
    query = f"{hint} produit {product} niveau {level}"

    collections_map = {
        "produits": ["products", "scripts"],
        "objections": ["scripts", "methodology"],
        "etapes": ["methodology"],
        "methodes": ["methodology", "competence_levels"],
        "all": ["products", "scripts", "methodology"],
    }
    collections = collections_map.get(category, ["products", "scripts", "methodology"])

    try:
        context = retriever_fn(query=query, collections=collections, n_results=3)
    except Exception:
        context = "(contexte RAG indisponible)"

    user_msg = f"""Contexte récupéré depuis la base VITAL SA :
{context}

Génère {n} flashcards de catégorie '{category}' pour un VM de niveau '{level}', 
axées sur le produit '{product}' si pertinent.
{hint}
Retourne UNIQUEMENT le tableau JSON."""

    try:
        raw = _call_groq(api_key, _FLASHCARD_SYSTEM, user_msg, max_tokens=1400)
        cards = _extract_json(raw)
        if not isinstance(cards, list):
            raise ValueError("Pas un tableau")
        # Validation minimale
        valid = []
        for c in cards:
            if isinstance(c, dict) and c.get("front") and c.get("back"):
                c.setdefault("category", category)
                c.setdefault("tag", product)
                c.setdefault("level", level)
                valid.append(c)
        if valid:
            _cache_write(key, valid)
        return valid
    except Exception as e:
        return [{"category": category, "tag": "erreur", "front": "Génération indisponible",
                 "back": f"Erreur : {e}", "level": level}]


def generate_flashcards_simple(
    topic: str,
    api_key: str,
) -> list[dict]:
    """
    Version simplifiée pour l'API.
    
    Args:
        topic: "produits"|"objections"|"etapes"|"methodes"|"all"|"mixte"
        api_key: clé Groq
    
    Returns:
        Liste de flashcards générées par IA
    """
    from ai_backend.rag.query.query_bo1_medical import retrieve
    
    def retriever_fn(query, collections, n_results):
        return retrieve(query, collections, n_results)
    
    # Normaliser le topic
    if topic in ["mixte", "all", "toutes"]:
        category = "all"
    elif topic == "produit":
        category = "produits"
    elif topic == "objection":
        category = "objections"
    elif topic == "methode":
        category = "methodes"
    elif topic == "etape":
        category = "etapes"
    else:
        category = topic
    
    return generate_flashcards(
        category=category,
        product="",
        level="Junior",
        n=8,
        api_key=api_key,
        retriever_fn=retriever_fn
    )


def generate_quiz_simple(
    quiz_type: str,
    n: int,
    api_key: str,
) -> list[dict]:
    """
    Version simplifiée pour l'API.
    
    Args:
        quiz_type: "produit"|"situationnel"|"mixte"
        n: nombre de questions
        api_key: clé Groq
    
    Returns:
        Liste de questions QCM générées par IA
    """
    from ai_backend.rag.query.query_bo1_medical import retrieve
    
    def retriever_fn(query, collections, n_results):
        return retrieve(query, collections, n_results)
    
    # Déterminer le topic et le produit par défaut
    topic = "Tous"
    product = "Fersang"
    
    return generate_quiz(
        quiz_type=quiz_type,
        topic=topic,
        product=product,
        n=n,
        api_key=api_key,
        retriever_fn=retriever_fn
    )


# ══════════════════════════════════════════════════════════════════════════════
# QUIZ DYNAMIQUES
# ══════════════════════════════════════════════════════════════════════════════

_QUIZ_SYSTEM = """Tu es un expert pédagogique pour la formation de visiteurs médicaux VITAL SA.
Génère des QCM UNIQUEMENT à partir du contexte fourni — n'invente rien hors contexte.
Réponds EXCLUSIVEMENT avec un tableau JSON valide, sans texte avant ni après.
Format strict de chaque question :
{
  "type": "<produit|situationnel>",
  "subtopic": "<sous-thème>",
  "product": "<nom produit ou vide>",
  "question": "<question claire>",
  "options": ["<option A>", "<option B>", "<option C>", "<option D>"],
  "correct_index": <0|1|2|3>,
  "explanation": "<explication pédagogique courte>"
}
Règles STRICTES :
- Exactement 4 options par question.
- Une seule bonne réponse.
- Si le contexte est insuffisant, génère moins de questions mais ne fabrique rien.
- Les distracteurs doivent être plausibles mais clairement incorrects.
- Pas d'explication qui révèle la réponse avant que l'utilisateur réponde."""

_QUIZ_TYPE_HINTS = {
    "produit": "QCM sur les produits VITAL : indications, bénéfices, posologie, contre-indications, bon produit selon cas patient.",
    "situationnel": "QCM situationnels : scénarios de visite médicale, gestion d'objections, closing, sondage, ouverture. Les 4 options présentent des comportements différents — 1 seul est correct selon la méthodologie VITAL.",
    "mixte": "Mix de QCM produits VITAL et situationnels sur la méthodologie de visite médicale.",
}


def generate_quiz(
    quiz_type: str,
    topic: str,
    product: str,
    n: int,
    api_key: str,
    retriever_fn,
    cache_mode: str = "use",
) -> list[dict]:
    """
    Génère n questions de quiz dynamiques via RAG + Groq.

    Args:
        quiz_type:    "produit"|"situationnel"|"mixte"
        topic:        thème filtre (ex: "objections", "closing", "Tous")
        product:      produit focus
        n:            nombre de questions
        api_key:      clé Groq
        retriever_fn: fonction retrieve(query, collections, n_results) -> str
    Returns:
        Liste de dicts conformes au format quiz existant
    """
    params = {"type": "quiz", "quiz_type": quiz_type, "topic": topic, "product": product, "n": n}
    key = _cache_key(params)
    if cache_mode != "refresh":
        cached = _cache_read(key)
        if cached:
            return cached
        if cache_mode == "only":
            raise ValueError("Aucun quiz en cache pour ces paramètres")

    hint = _QUIZ_TYPE_HINTS.get(quiz_type, _QUIZ_TYPE_HINTS["mixte"])

    # Requête RAG ciblée
    if quiz_type == "produit":
        query = f"produit {product} indications bénéfices posologie contre-indications"
        collections = ["products", "scripts"]
    elif quiz_type == "situationnel":
        query = f"visite médicale {topic} objections closing sondage méthode VITAL"
        collections = ["methodology", "scripts", "competence_levels"]
    else:
        query = f"produit {product} visite médicale {topic} méthode VITAL"
        collections = ["products", "scripts", "methodology"]

    try:
        context = retriever_fn(query=query, collections=collections, n_results=4)
    except Exception:
        context = "(contexte RAG indisponible)"

    topic_note = f"Thème à couvrir en priorité : '{topic}'." if topic and topic != "Tous" else ""

    user_msg = f"""Contexte récupéré depuis la base VITAL SA :
{context}

{hint}
{topic_note}
Produit principal : '{product}'.
Génère {n} questions QCM.
Retourne UNIQUEMENT le tableau JSON."""

    try:
        raw = _call_groq(api_key, _QUIZ_SYSTEM, user_msg, max_tokens=1600)
        questions = _extract_json(raw)
        if not isinstance(questions, list):
            raise ValueError("Pas un tableau")
        valid = []
        for q in questions:
            if (isinstance(q, dict) and q.get("question")
                    and isinstance(q.get("options"), list) and len(q["options"]) == 4
                    and isinstance(q.get("correct_index"), int)):
                q.setdefault("type", quiz_type)
                q.setdefault("subtopic", topic if topic != "Tous" else "general")
                q.setdefault("product", product)
                q.setdefault("explanation", "")
                valid.append(q)
        if valid:
            _cache_write(key, valid)
        return valid
    except Exception as e:
        return [{
            "type": quiz_type,
            "subtopic": topic,
            "product": product,
            "question": f"Génération indisponible ({e})",
            "options": ["Erreur A", "Erreur B", "Erreur C", "Erreur D"],
            "correct_index": 0,
            "explanation": "Veuillez relancer la génération.",
        }]


def clear_cache() -> int:
    """Vide le cache local. Retourne le nombre de fichiers supprimés."""
    count = 0
    for f in CACHE_DIR.glob("*.json"):
        try:
            f.unlink()
            count += 1
        except Exception:
            pass
    return count


def cache_stats() -> dict:
    """Retourne des stats sur le cache local."""
    files = list(CACHE_DIR.glob("*.json"))
    total_kb = sum(f.stat().st_size for f in files) / 1024
    return {"entries": len(files), "size_kb": round(total_kb, 1)}