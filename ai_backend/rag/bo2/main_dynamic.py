# main_dynamic.py — ALIA v2 — BO2 compliant — terrain professionnel

import os
import json
import re
import requests
from datetime import datetime
import hashlib

# ── Imports LangChain compatibles ─────────────────────────────────────────────
try:
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_community.vectorstores import Chroma
except ImportError:
    try:
        from langchain_huggingface import HuggingFaceEmbeddings
        from langchain_chroma import Chroma
    except ImportError:
        from langchain.embeddings import HuggingFaceEmbeddings
        from langchain.vectorstores import Chroma

# ── Moteur LLM ────────────────────────────────────────────────────────────────
try:
    from rag.bo2.llm_engine import generate_llm_response, check_ollama_available, remove_duplicate_product_intro
    LLM_ENGINE_AVAILABLE = True
except ImportError:
    print("⚠️  llm_engine.py introuvable — mode fallback templates")
    LLM_ENGINE_AVAILABLE = False
    def generate_llm_response(*a, **k): return None
    def check_ollama_available(): return False
    def remove_duplicate_product_intro(t, p): return t

# ── Modules métier ────────────────────────────────────────────────────────────
try:
    from rag.bo2.state_manager import ALIAStateManager
    from rag.bo2.learning_engine import ALIALearningEngine
    from rag.query.query_bo2_medical import DynamicRAG
except ImportError:
    class ALIAStateManager:
        def __init__(self): self.global_state = {"alia_level": {"current": "Debutant", "xp": 0}}
        def get_doctor_profile(self, id): return None
        def save_doctor_profile(self, id, p): pass
        def save_session(self, s): pass
        def get_doctor_analytics(self, id): return {}
        def get_global_analytics(self): return {"total_sessions": 0, "avg_score": 0}
        def export_training_data(self): return []

    class ALIALearningEngine:
        def __init__(self, sm): pass
        def adapt_to_doctor(self, id): return {"strategy": "standard"}
        def get_best_response_for_objection(self, obj, ctx=None):
            return {"clarify": "Je comprends.", "response": "Pouvez-vous m'en dire plus ?"}
        def learn_from_session(self, s): pass

    class DynamicRAG:
        def __init__(self, db): pass
        def retrieve_products_dynamic(self, n, s, p): return []
        def update_product_weight(self, p, s, sc): pass


# ========================
# Configuration
# ========================

CHROMA_PATH = "rag/chroma_db"
EMBED_MODEL = "all-MiniLM-L6-v2"


# ========================
# Chargement datasets
# ========================

def load_training_data():
    try:
        with open("data/ava_training_dataset_vital_COMPLET.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print("⚠️ Training dataset non trouvé")
        return []

def load_crm_data():
    try:
        with open("data/vital_bo6_datasetProduit.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print("⚠️ CRM dataset non trouvé")
        return []

TRAINING_DATA = load_training_data()
CRM_DATA      = load_crm_data()
print(f"📊 Datasets chargés: Training={len(TRAINING_DATA)} | CRM={len(CRM_DATA)}")


# ========================
# Fonctions datasets
# ========================

def get_training_response(query: str) -> str:
    if not TRAINING_DATA:
        return None
    query_lower = query.lower()
    for item in TRAINING_DATA:
        question = item.get("question_ava", "")
        if question and query_lower in question.lower():
            return item.get("reponse_attendue_delegue", "")
        for kw in ["toux", "fer", "fatigue", "stress", "immunité"]:
            if kw in query_lower and kw in question.lower():
                return item.get("reponse_attendue_delegue", "")
    return None

def get_doctor_history(specialty: str) -> list:
    if not CRM_DATA or specialty == "inconnu":
        return []
    products = []
    for item in CRM_DATA:
        if item.get("doctor_specialty") == specialty:
            p = item.get("product_name")
            if p and p not in products:
                products.append(p)
    return products[:5]

def get_crm_insights(specialty: str) -> dict:
    if not CRM_DATA or specialty == "inconnu":
        return {}
    objections, interests = [], []
    for item in CRM_DATA:
        if item.get("doctor_specialty") == specialty:
            obj = item.get("main_objection_type")
            if obj: objections.append(obj)
            interest = item.get("interest_level")
            if interest: interests.append(interest)
    return {
        "common_objections": list(set(objections))[:3] if objections else [],
        "avg_interest": sum(1 for i in interests if i == "high") / len(interests) if interests else 0,
    }


# ========================
# Initialisations
# ========================

state_manager   = ALIAStateManager()
learning_engine = ALIALearningEngine(state_manager)

try:
    print("⏳ Chargement base vectorielle...")
    embedding   = HuggingFaceEmbeddings(model_name=EMBED_MODEL)
    db          = Chroma(persist_directory=CHROMA_PATH, embedding_function=embedding)
    dynamic_rag = DynamicRAG(db)
    print("✅ Base vectorielle chargée")
except Exception as e:
    print(f"⚠️ RAG non disponible: {e}")
    dynamic_rag = None


# ========================
# Mapping styles
# ========================

STYLE_MAPPING = {
    "Promouvant": {
        "soncas":   ["Orgueil", "Notoriété"],
        "keywords": ["innovant", "premier", "meilleur", "référence", "leader", "nouveau", "avancée", "technologie", "modernité", "performance"],
    },
    "Facilitant": {
        "soncas":   ["Sécurité", "Confort", "Sympathie"],
        "keywords": ["simple", "facile", "confort", "sécurité", "pratique", "bien-être", "patient", "observance", "usage", "efficace"],
    },
    "Contrôlant": {
        "soncas":   ["Argent", "Orgueil", "Sécurité"],
        "keywords": ["prix", "coût", "rapport", "économie", "budget", "rentabilité", "efficacité", "résultat", "preuve", "données"],
    },
    "Analysant": {
        "soncas":   ["Sécurité", "Confort"],
        "keywords": ["étude", "preuve", "donnée", "chiffre", "mécanisme", "scientifique", "recherche", "analyse", "démonstration", "clinique"],
    },
}


# ========================
# Fonctions de détection
# ========================

def detect_objection(message: str) -> dict:
    msg = message.lower()
    objections = {
        "time":      ["pas le temps", "vite", "pressé", "minutes"],
        "habit":     ["habitudes", "déjà", "utilise", "concurrent", "autre produit"],
        "doubt":     ["pas convaincu", "sceptique", "doute", "je ne sais pas"],
        "price":     ["cher", "prix", "cout", "coût", "trop", "remboursé"],
        "tolerance": ["intolérance", "nausée", "effet", "digestion"],
        "efficacy":  ["efficacité", "marche", "preuve", "données"],
        "safety":    ["effet secondaire", "danger", "sécurité", "risque"],
    }
    for obj_type, keywords in objections.items():
        if any(kw in msg for kw in keywords):
            return {"type": obj_type, "detected": True}
    return {"type": None, "detected": False}

def detect_style(message: str, profile: dict) -> dict:
    msg    = message.lower()
    scores = {s: 0 for s in STYLE_MAPPING}
    for style, data in STYLE_MAPPING.items():
        for kw in data["keywords"]:
            if kw in msg:
                scores[style] += 1
    best = max(scores, key=scores.get)
    if scores[best] > 0:
        profile["style"]  = best
        profile["soncas"] = STYLE_MAPPING[best]["soncas"]
    return profile

def detect_specialty(message: str, profile: dict) -> dict:
    msg = message.lower()
    specialties = {
        "Pediatrician":         ["pédiatrie", "bébé", "nourrisson", "pédiatre", "enfant", "enfants", "pédiatrique"],
        "Gynecologist":         ["grossesse", "enceinte", "allaitement", "gynéco", "femme enceinte", "post-partum", "maternité"],
        "Cardiologist":         ["cœur", "coeur", "cardio", "tension", "hypertension", "crise cardiaque"],
        "Dermatologist":        ["peau", "dermatite", "acné", "dermato", "psoriasis", "eczéma"],
        "Pulmonologist":        ["toux", "poumon", "bronchite", "asthme", "respiratoire", "respiration"],
        "General Practitioner": ["généraliste", "mg", "omnipraticien", "médecin généraliste", "généralisme", "adulte", "cas"],
        "Pharmacist":           ["pharmacie", "officine", "pharmacien"],
        "Rheumatologist":       ["articulations", "arthrose", "rhumato", "arthrite", "articulaire"],
        "Endocrinologist":      ["diabète", "thyroïde", "endocrino", "métabolique"],
    }
    for specialty, keywords in specialties.items():
        if any(kw in msg for kw in keywords):
            profile["specialty"] = specialty
            break
    return profile

def detect_need(message: str, profile: dict) -> dict:
    """Détecte le besoin une seule fois (non écrasé). Enrichit le segment patient."""
    msg = message.lower()

    if "adulte" in msg:
        profile["patient_is_adult"] = True

    if not profile.get("detected_need"):
        if   "toux sèche"  in msg or "toux seche"  in msg: profile["detected_need"] = "toux sèche"
        elif "toux grasse" in msg:                           profile["detected_need"] = "toux grasse"
        elif "toux"        in msg:                           profile["detected_need"] = "toux"
        elif "fer"         in msg or "anémie"  in msg:       profile["detected_need"] = "carence en fer"
        elif "fatigue chronique" in msg:                     profile["detected_need"] = "fatigue chronique"
        elif "fatigue"     in msg:                           profile["detected_need"] = "fatigue"
        elif "stress chronique"  in msg:                     profile["detected_need"] = "stress chronique"
        elif "stress"      in msg:                           profile["detected_need"] = "stress"
        elif "immunité"    in msg or "immunite" in msg:      profile["detected_need"] = "immunité"
        elif "sommeil"     in msg or "insomnie" in msg:      profile["detected_need"] = "troubles du sommeil"
        elif "articulation" in msg or "arthrose" in msg:     profile["detected_need"] = "douleurs articulaires"

    if not profile.get("patient_segment"):
        if   "surcharge"        in msg or "burnout"         in msg: profile["patient_segment"] = "adultes en surcharge professionnelle"
        elif "post-partum"      in msg or "allaitement"     in msg: profile["patient_segment"] = "femmes en post-partum"
        elif "senior"           in msg or "personnes âgées" in msg: profile["patient_segment"] = "patients seniors"
        elif "sportif"          in msg or "sport"           in msg: profile["patient_segment"] = "patients sportifs"
        elif "enfant"           in msg or "pédiatrique"     in msg: profile["patient_segment"] = "enfants"
        elif "stressé"          in msg or "stressés"        in msg: profile["patient_segment"] = "adultes en situation de stress chronique"

    # Âge précis uniquement (pas les fourchettes)
    age_match = re.search(r'(?<!\d)(\d{1,3})\s*(?:ans|an|mois)(?!\s*(?:et|à|-)\s*\d)', msg)
    if age_match:
        profile["patient_age"] = age_match.group(1)

    if   "nuit" in msg or "nocturne" in msg: profile["patient_symptom"] = "nocturne"
    elif "jour" in msg:                       profile["patient_symptom"] = "diurne"
    return profile

def detect_language(message: str, profile: dict) -> dict:
    arabic_chars = sum(1 for c in message if '\u0600' <= c <= '\u06FF')
    if arabic_chars > 3:
        profile["language"] = "AR"
    elif any(w in message.lower() for w in ["the ", "what ", "how ", "i need"]):
        profile["language"] = "EN"
    return profile

def detect_sentiment(message: str) -> float:
    msg      = message.lower()
    positive = ["oui", "d'accord", "ok", "parfait", "bon", "bien", "merci", "exact", "correct", "intéressant", "pourquoi pas"]
    negative = ["non", "pas", "problème", "cher", "trop", "doute", "sceptique", "jamais"]
    pos   = sum(1 for w in positive if w in msg)
    neg   = sum(1 for w in negative if w in msg)
    total = pos + neg
    return (pos - neg) / total if total > 0 else 0

def detect_time_pressure(message: str, profile: dict) -> dict:
    if any(w in message.lower() for w in ["pas le temps", "vite", "rapidement", "2 minutes", "pressé", "court"]):
        profile["time_pressure"] = True
    return profile


# ========================
# RAG produit
# ========================

def retrieve_product_dynamic(need: str, specialty: str, profile: dict) -> dict:
    if not dynamic_rag:
        return {"found": False, "product": None}
    try:
        query   = f"{need} complément alimentaire {specialty}"
        results = dynamic_rag.retrieve_products_dynamic(query, specialty, profile)
        if not results:
            return {"found": False, "product": None}
        best = results[0]
        doc  = best["doc"]
        name = best["product"]
        if name:
            content   = doc.page_content
            benefices = ""
            if "BÉNÉFICES :" in content:
                benefices = content.split("BÉNÉFICES :")[1].split("\n")[0][:200]
            elif "highlights" in content.lower():
                benefices = content[:200]
            posologie = ""
            if "POSOLOGIE :" in content:
                posologie = content.split("POSOLOGIE :")[1].split("\n")[0][:100]
            return {
                "found":     True,
                "product":   name,
                "benefices": benefices or "action ciblée et bonne tolérance",
                "posologie": posologie,
                "score":     best["weighted_score"],
            }
    except Exception as e:
        print(f"⚠️ Erreur RAG: {e}")
    return {"found": False, "product": None}


# ========================
# Fallback produits
# ========================

FALLBACK_PRODUCTS = {
    "fatigue":             {"adult": ("Vitonic Zinc Vit.D3 30 Gélules",         "peut aider en support de la fatigue, apporte zinc et vitamine D3"),
                            "child": ("Pédiakids Tonus 125ml",                  "formule douce pédiatrique pour le tonus")},
    "fatigue chronique":   {"adult": ("Vitonic Zinc Vit.D3 30 Gélules",         "en support de la fatigue persistante, zinc + D3"),
                            "child": ("Pédiakids Tonus 125ml",                  "formule douce pédiatrique")},
    "carence en fer":      {"adult": ("FerBiotic Gélules",                      "combine le fer avec probiotiques, excellente tolérance intestinale"),
                            "child": ("Pédiakids Fer + 125ml",                  "formule liquide pédiatrique, bien tolérée")},
    "stress":              {"adult": ("Oligovit Magnésium",                     "en support de la gestion du stress, action relaxante naturelle"),
                            "child": ("Pédiakids Tonus 125ml",                  "formule apaisante, bien tolérée")},
    "stress chronique":    {"adult": ("Oligovit Magnésium",                     "pour le stress chronique professionnel, magnésium + vitamine B6"),
                            "child": ("Pédiakids Tonus 125ml",                  "formule apaisante pédiatrique")},
    "immunité":            {"adult": ("Vitonic Zinc Vit.D3 30 Gélules",         "en support de l'immunité, action antioxydante"),
                            "child": ("Pédiakids Immuno 125ml",                 "soutien des défenses naturelles de l'enfant")},
    "toux sèche":          {"adult": ("Plantexil Toux Sèche Adulte Sans Sucre", "peut aider à calmer la toux sèche, sans sucre"),
                            "child": ("Pédiakids Apitou N°2",                   "formule douce pédiatrique toux sèche")},
    "toux grasse":         {"adult": ("Plantexil Toux Grasse Adulte",           "peut aider à fluidifier les sécrétions bronchiques"),
                            "child": ("Pédiakids Apitou N°1",                   "dégagement des voies respiratoires enfant")},
    "toux":                {"adult": ("Plantexil Toux Sèche Adulte Sans Sucre", "peut aider à calmer les voies respiratoires"),
                            "child": ("Pédiakids Apitou N°2",                   "formule douce toux enfant")},
    "troubles du sommeil": {"adult": ("LV Mélatonuit",                          "mélatonine naturelle, formule apaisante pour l'endormissement"),
                            "child": ("Pédiakids Sommeil Calme",                "formule douce apaisante pédiatrique")},
}
DEFAULT_FALLBACK = {
    "adult": ("VITAL Gamme Adulte",      "action ciblée et bonne tolérance"),
    "child": ("VITAL Gamme Pédiatrique", "formule douce adaptée au profil pédiatrique"),
}

def get_fallback_product(need: str, is_adult: bool) -> tuple:
    age_key = "adult" if is_adult else "child"
    if need and need in FALLBACK_PRODUCTS:
        return FALLBACK_PRODUCTS[need][age_key]
    return DEFAULT_FALLBACK[age_key]


# ========================
# Validation cohérence produit — CORRIGÉ (no double phrase)
# ========================

def validate_product_consistency(reply: str, expected_product: str, stage: str) -> str:
    """
    CORRIGÉ : n'insère plus de préfixe si le produit est déjà présent dans la réponse.
    Remplace uniquement les noms de produits concurrents dans la réponse.
    """
    if not expected_product:
        return reply

    vital_products = ["Vitonic", "Pédiakids", "Plantexil", "Oligovit", "FerBiotic",
                      "Energivie", "Phytothera", "Apitou", "Calmodent"]

    # Remplacer les produits concurrents mentionnés par erreur
    for product in vital_products:
        if not expected_product.lower().startswith(product.lower()) and product.lower() in reply.lower():
            reply = re.sub(product, expected_product.split()[0], reply, flags=re.IGNORECASE)

    # CORRIGÉ : insérer le produit UNIQUEMENT s'il est vraiment absent
    # et uniquement en remplaçant "ce produit" — PAS de préfixe ajouté
    if stage in ["argumentation", "conclusion"] and expected_product.lower() not in reply.lower():
        if re.search(r'\bce produit\b', reply, re.IGNORECASE):
            reply = re.sub(r'\bce produit\b', expected_product, reply, count=1, flags=re.IGNORECASE)
        # Si le produit n'est pas là et qu'il n'y a pas "ce produit" → on laisse tel quel
        # (le LLM a généré sans le nom, plutôt que de doubler on accepte)

    return reply


# ========================
# Segment patient label
# ========================

def get_patient_segment_label(profile: dict) -> str:
    seg      = profile.get("patient_segment")
    if seg:
        return seg
    is_adult = profile.get("patient_is_adult", False)
    age      = profile.get("patient_age")
    need     = profile.get("detected_need", "")
    if age and str(age).isdigit():
        return f"{'adultes' if is_adult else 'enfants'} de {age} ans"
    elif is_adult:
        if "stress"  in need: return "adultes en surcharge professionnelle"
        if "fatigue" in need: return "adultes présentant une fatigue fonctionnelle"
        if "toux"    in need: return "adultes présentant des symptômes respiratoires"
        return "patients adultes"
    return "profil pédiatrique"


# ========================
# Templates fallback (uniquement si LLM indisponible)
# ========================

def build_argumentation_template(profile: dict, product_info: dict) -> str:
    need    = profile.get("detected_need", "le besoin identifié")
    segment = get_patient_segment_label(profile)
    product = product_info.get("product", "notre gamme VITAL") if product_info else "notre gamme VITAL"
    bene    = product_info.get("benefices", "action ciblée et bonne tolérance") if product_info else "action ciblée"
    pos     = product_info.get("posologie", "selon recommandation") if product_info else "prise simple"
    return (
        f"Sur vos {segment} présentant {need}, {product} peut être pertinent en support. "
        f"Premier avantage : {bene}. "
        f"Deuxième avantage : la prise est simple, ce qui favorise l'observance. "
        f"En pratique : {pos}. "
        f"Est-ce que ça correspond à ce que vous rencontrez ?"
    )

def build_acrv_template(objection_type: str, profile: dict, product_info: dict) -> str:
    product = product_info.get("product", "ce produit") if product_info else "ce produit"
    segment = get_patient_segment_label(profile)
    templates = {
        "price":     (f"Je comprends, le coût peut être un point de vigilance. Sur quels profils cela représente-t-il le frein principal ? "
                      f"Sur {segment} avec un besoin documenté, le rapport usage/résultat tend à être favorable — un test sur 2 à 3 patients permettrait de le vérifier. "
                      f"Est-ce que cette approche vous semblerait pertinente ?"),
        "doubt":     (f"Je comprends votre prudence. Sur quels critères auriez-vous besoin de plus d'éléments ? "
                      f"{product} est positionné en support sur un besoin fonctionnel précis, avec une formule bien tolérée. "
                      f"Est-ce que ça répond à votre préoccupation ?"),
        "tolerance": (f"Je comprends votre attention sur la tolérance. Avez-vous eu des retours spécifiques sur ce profil ? "
                      f"La formule de {product} est conçue pour minimiser les effets digestifs. "
                      f"Est-ce que ça répond à votre préoccupation ?"),
        "habit":     (f"Je comprends, vous avez un protocole en place. Sur quel profil êtes-vous le moins satisfait ? "
                      f"{product} pourrait être pertinent en test sur ce profil spécifique. Ça vous semble faisable ?"),
        "time":      (f"Je serai très bref. Sur {segment}, le bénéfice principal de {product} est une prise simple avec bonne tolérance. "
                      f"Je vous laisse une fiche et je repasse. Ça vous convient ?"),
    }
    return templates.get(objection_type, (
        f"Je comprends votre point. Pourriez-vous me préciser ce qui vous préoccupe le plus ? "
        f"{product} est positionné en support du besoin identifié, avec une bonne tolérance. "
        f"Est-ce que ça répond à votre question ?"
    ))

def build_conclusion_template(profile: dict, product_info: dict) -> str:
    need    = profile.get("detected_need", "le besoin identifié")
    segment = get_patient_segment_label(profile)
    product = product_info.get("product", "notre solution") if product_info else "notre solution"
    return (
        f"Pour récapituler : sur vos {segment} présentant {need}, {product} peut être pertinent en support "
        f"avec une prise simple qui favorise l'observance. "
        f"Seriez-vous d'accord pour le tester sur 2 à 3 patients correspondant à ce profil ? "
        f"Je repasse dans deux semaines pour votre retour."
    )


# ========================
# Génération de réponse
# ========================

SOURCE_ICON = {"llm": "🤖", "training": "📚", "template": "📝"}

def generate_response(
    conversation_history: list,
    profile: dict,
    conversation_stage: str,
    product_info: dict     = None,
    doctor_strategy: dict  = None,
    query: str             = None,
    objection_type: str    = None,
    ollama_available: bool = False
) -> tuple:
    """Priorité : LLM Mistral → training → templates. Templates = fallback uniquement."""

    # ── 1. LLM Mistral (PRIORITAIRE) ────────────────────────────────
    if ollama_available and LLM_ENGINE_AVAILABLE:
        llm_reply = generate_llm_response(
            stage                = conversation_stage,
            profile              = profile,
            product_info         = product_info,
            conversation_history = conversation_history,
            objection_type       = objection_type,
        )
        if llm_reply:
            return llm_reply, "llm"
        print("  ⚠️  LLM réponse vide — fallback template")

    # ── 2. Training dataset ──────────────────────────────────────────
    if query and conversation_stage in ["argumentation", "sondage"]:
        training_reply = get_training_response(query)
        if training_reply:
            return training_reply, "training"

    # ── 3. Templates terrain ─────────────────────────────────────────
    need    = profile.get("detected_need") or "un besoin de santé"
    segment = get_patient_segment_label(profile)

    if conversation_stage == "introduction":
        reply = (
            f"Bonjour Docteur, ALIA pour VITAL SA. Je serai très brève. "
            f"Je souhaitais vous partager un point pratique sur {need}. "
            f"Est-ce le bon moment ?"
        )
    elif conversation_stage == "sondage":
        reply = (
            f"Dans votre pratique, chez ces patients présentant {need}, "
            f"quel est le profil le plus fréquent — âge, contexte, situation clinique ?"
        )
    elif conversation_stage == "synthese":
        reply = (
            f"Vous rencontrez donc des {segment} présentant {need}, "
            f"pour lesquels vous cherchez un support adapté. "
            f"C'est bien ce profil ?"
        )
    elif conversation_stage == "argumentation":
        reply = build_argumentation_template(profile, product_info)
    elif conversation_stage == "objections":
        reply = build_acrv_template(objection_type or "doubt", profile, product_info)
    elif conversation_stage == "conclusion":
        reply = build_conclusion_template(profile, product_info)
    else:
        reply = "Merci Docteur pour votre temps. Je repasserai pour votre retour d'expérience."

    return reply, "template"


# ========================
# Détection de l'étape
# ========================

VALIDATION_WORDS = ["oui", "d'accord", "ok", "exact", "c'est ça", "correct",
                    "effectivement", "tout à fait", "absolument", "allez-y", "pourquoi pas"]

# Dans main_dynamic.py, corrigez detect_conversation_stage :

def detect_conversation_stage(conversation_history: list, current_stage: str, sondage_turn: int) -> str:
    if not conversation_history:
        return "introduction"

    last_user_msg = ""
    for msg in reversed(conversation_history):
        if msg["role"] == "user":
            last_user_msg = msg["content"].lower().strip()
            break

    validation_words = ["oui", "d'accord", "ok", "exact", "c'est ça", "correct", 
                        "effectivement", "tout à fait", "absolument", "allez-y", 
                        "pourquoi pas", "oui docteur", "bien", "je vous écoute"]
    
    if current_stage == "introduction":
        if any(w in last_user_msg for w in validation_words):
            return "sondage"

    elif current_stage == "sondage":
        word_count = len(last_user_msg.split())
        # Si le médecin donne des infos cliniques
        if any(word in last_user_msg for word in ["patient", "adulte", "enfant", "fatigue", "stress", "toux", "profil", "an", "ans"]):
            return "synthese"
        # Anti-boucle
        if sondage_turn >= 1 and word_count >= 3:
            return "synthese"
        if sondage_turn >= 2:
            return "synthese"

    elif current_stage == "synthese":
        if any(w in last_user_msg for w in validation_words):
            return "argumentation"

    elif current_stage == "argumentation":
        objection = detect_objection(last_user_msg)
        if objection["detected"]:
            return "objections"
        if any(w in last_user_msg for w in validation_words):
            return "conclusion"

    elif current_stage == "objections":
        objection = detect_objection(last_user_msg)
        if objection["detected"]:
            return "objections"
        if any(w in last_user_msg for w in validation_words) or len(last_user_msg) <= 5:
            return "conclusion"

    return current_stage
# ========================
# Évaluation
# ========================

def evaluate_simulation(conversation_history, profile, engagement_obtained, product_info):
    stages_completed = set()
    for msg in conversation_history:
        if msg["role"] == "assistant":
            c = msg["content"].lower()
            if "bonjour" in c and ("bon moment" in c or "brève" in c):
                stages_completed.add("introduction")
            if "dans votre pratique" in c or "quel est le profil" in c:
                stages_completed.add("sondage")
            if ("vous rencontrez donc" in c or "si je reformule" in c
                    or "vous décrivez" in c or "en résumé" in c):
                stages_completed.add("synthese")
            if "premier avantage" in c or "peut être pertinent en support" in c:
                stages_completed.add("argumentation")
            if "je comprends" in c and ("est-ce que" in c or "répond" in c):
                stages_completed.add("objections")
            if "2 à 3 patients" in c or "je repasse" in c:
                stages_completed.add("conclusion")

    structure_score  = len(stages_completed) * 1.5
    engagement_score = 3 if engagement_obtained else 0
    objections_score = min(2, profile.get("objections_handled", 0))
    product_score    = 3 if product_info and product_info.get("found") else 0
    sentiment_bonus  = max(0, profile.get("sentiment_score", 0) * 1.5)
    score = min(10, max(0, structure_score + engagement_score + objections_score + product_score + sentiment_bonus))

    return {
        "score":               round(score, 1),
        "stages_completed":    list(stages_completed),
        "engagement_obtained": engagement_obtained,
        "objections_handled":  profile.get("objections_handled", 0),
        "product_proposed":    product_info.get("product") if product_info and product_info.get("found") else None,
        "sentiment":           profile.get("sentiment_score", 0),
        "patient_segment":     get_patient_segment_label(profile),
    }


# ========================
# CRM Output
# ========================

def generate_crm_output(doctor_name: str, profile: dict, eval_result: dict, objections: list) -> dict:
    return {
        "timestamp":         datetime.now().isoformat(),
        "doctor_name":       doctor_name,
        "specialty":         profile.get("specialty", "inconnu"),
        "style":             profile.get("style", "inconnu"),
        "besoin_valide":     profile.get("detected_need", "non détecté"),
        "segment_patient":   get_patient_segment_label(profile),
        "produit_propose":   eval_result.get("product_proposed", "non proposé"),
        "objections":        objections,
        "engagement_obtenu": eval_result.get("engagement_obtained", False),
        "score_visite":      eval_result.get("score", 0),
        "etapes_completees": eval_result.get("stages_completed", []),
        "next_action":       (
            "Repasser dans 2 semaines pour retour d'expérience"
            if eval_result.get("engagement_obtained")
            else "Relancer sur profil patient précis"
        ),
        "sentiment": eval_result.get("sentiment", 0),
    }

def print_crm_output(crm: dict):
    print(f"\n{'─'*60}")
    print(f"📋 COMPTE-RENDU VISITE (CRM)")
    print(f"{'─'*60}")
    print(f"   Médecin         : {crm['doctor_name']} ({crm['specialty']})")
    print(f"   Style détecté   : {crm['style']}")
    print(f"   Besoin validé   : {crm['besoin_valide']}")
    print(f"   Segment patient : {crm['segment_patient']}")
    print(f"   Produit proposé : {crm['produit_propose']}")
    print(f"   Objections      : {', '.join(crm['objections']) if crm['objections'] else 'aucune'}")
    print(f"   Engagement      : {'✅ OUI' if crm['engagement_obtenu'] else '❌ NON'}")
    print(f"   Score visite    : {crm['score_visite']:.1f}/10")
    print(f"   Étapes OK       : {' → '.join(crm['etapes_completees']) if crm['etapes_completees'] else 'aucune'}")
    print(f"   Next action     : {crm['next_action']}")
    print(f"{'─'*60}\n")


# ========================
# Affichage profil
# ========================

def print_profile(profile: dict, ollama_available: bool = False):
    lang          = {"FR": "🇫🇷", "EN": "🇬🇧", "AR": "🇸🇦"}.get(profile.get("language", "FR"), "🇫🇷")
    time_icon     = "⚡" if profile.get("time_pressure") else "🕐"
    style_display = profile.get("style", "à détecter")
    sent          = profile.get("sentiment_score", 0)
    sent_icon     = "😊" if sent > 0.2 else ("😐" if sent > -0.2 else "😟")
    llm_tag       = "🤖 LLM actif" if ollama_available else "📝 fallback"

    print(f"  ┌─ Médecin: {profile.get('specialty','inconnu'):<18} | Style: {style_display:<12} | {lang} {time_icon} {sent_icon} | {llm_tag}")
    if profile.get("soncas"):
        print(f"  ├─ SONCAS: {', '.join(profile['soncas'])}")
    if profile.get("detected_need"):
        seg = get_patient_segment_label(profile)
        print(f"  ├─ Besoin: {profile['detected_need']} | Segment: {seg}")
    if profile.get("detected_product"):
        print(f"  ├─ Produit proposé: {profile['detected_product']}")
    level = state_manager.global_state.get("alia_level", {})
    print(f"  └─ Niveau ALIA: {level.get('current','Debutant'):<8} | XP: {level.get('xp',0)}")


# ========================
# Profil vierge
# ========================

def make_fresh_session_profile() -> dict:
    return {
        "specialty": "inconnu", "style": "inconnu", "soncas": [],
        "language": "FR", "time_pressure": False,
        "turn_count": 0, "engagement_count": 0, "objections_handled": 0,
        "sentiment_score": 0.0, "detected_product": None,
        "detected_need": None, "patient_age": None,
        "patient_is_adult": False, "patient_symptom": None,
        "patient_segment": None,
    }


# ========================
# Identification médecin
# ========================

def get_doctor_id() -> tuple:
    print("\n👨‍⚕️ Identification médecin")
    name = input("Nom du médecin (ou 'visiteur'): ").strip()
    if not name or name.lower() == "visiteur":
        name = f"visiteur_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    doctor_id = hashlib.md5(name.encode()).hexdigest()[:8]
    return doctor_id, name


# ========================
# MAIN
# ========================

def main():
    ollama_available = check_ollama_available() if LLM_ENGINE_AVAILABLE else False

    print(f"\n{'='*60}")
    print(f"💊 ALIA v2 — Visite Médicale VITAL SA (BO2 terrain)")
    print(f"   🔥 Training : {len(TRAINING_DATA)} exemples | CRM : {len(CRM_DATA)} visites")
    print(f"   🤖 LLM      : {'✅ actif' if ollama_available else '❌ fallback templates terrain'}")
    print(f"   🎯 Niveau   : {state_manager.global_state.get('alia_level',{}).get('current','Debutant')}")
    print(f"\n   Commandes : exit | reset | score | analytics | export | crm")
    print(f"{'='*60}\n")

    doctor_id, doctor_name = get_doctor_id()

    existing_profile = state_manager.get_doctor_profile(doctor_id)
    if existing_profile:
        print(f"✅ Bienvenue Dr. {doctor_name} — visite #{existing_profile.get('visit_count', 1)}")
        profile = make_fresh_session_profile()
        saved   = existing_profile.get("profile", {})
        for key in ["style", "soncas", "language", "specialty"]:
            if saved.get(key) and saved[key] not in ("inconnu", []):
                profile[key] = saved[key]
        doctor_strategy = learning_engine.adapt_to_doctor(doctor_id)
        print(f"   🎯 Stratégie : {doctor_strategy.get('strategy','standard')}")
    else:
        print(f"👋 Nouveau médecin : Dr. {doctor_name}")
        profile         = make_fresh_session_profile()
        doctor_strategy = {"strategy": "standard", "confidence": 0}

    conversation_history   = []
    conversation_stage     = "introduction"
    engagement_obtained    = False
    product_info           = None
    objections_encountered = []
    response_sources       = []
    last_crm               = None
    sondage_turn           = 0

    while True:
        try:
            query = input("\n🩺 Médecin : ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Fermeture...")
            break

        if not query:
            continue
        if query.lower() in ("exit", "quit"):
            break

        # ── Commandes ───────────────────────────────────────────────
        if query.lower() == "crm":
            if last_crm:
                print_crm_output(last_crm)
            else:
                eval_r = evaluate_simulation(conversation_history, profile, engagement_obtained, product_info)
                print_crm_output(generate_crm_output(doctor_name, profile, eval_r, objections_encountered))
            continue

        if query.lower() == "reset":
            if conversation_history:
                eval_r   = evaluate_simulation(conversation_history, profile, engagement_obtained, product_info)
                crm      = generate_crm_output(doctor_name, profile, eval_r, objections_encountered)
                last_crm = crm
                print_crm_output(crm)
                state_manager.save_session({
                    "doctor_id": doctor_id, "doctor_name": doctor_name,
                    "conversation": conversation_history, "profile": profile,
                    "score": eval_r["score"], "product_proposed": eval_r["product_proposed"],
                    "objections": objections_encountered, "engagement_obtained": engagement_obtained,
                    "stages_completed": eval_r["stages_completed"],
                    "response_sources": response_sources, "crm": crm,
                })
                learning_engine.learn_from_session({**eval_r, "conversation": conversation_history})
                if dynamic_rag and product_info and product_info.get("product"):
                    dynamic_rag.update_product_weight(product_info["product"], engagement_obtained, eval_r["score"])
            profile                = make_fresh_session_profile()
            conversation_history   = []
            conversation_stage     = "introduction"
            engagement_obtained    = False
            product_info           = None
            objections_encountered = []
            response_sources       = []
            sondage_turn           = 0
            print(f"\n🔄 Nouvelle visite — Dr. {doctor_name}")
            print("─" * 60)
            continue

        if query.lower() == "score":
            eval_r = evaluate_simulation(conversation_history, profile, engagement_obtained, product_info)
            total  = len(response_sources)
            llm_n  = response_sources.count("llm")
            print(f"\n📊 ÉVALUATION")
            print(f"   Score         : {eval_r['score']}/10")
            print(f"   Étapes        : {' → '.join(eval_r['stages_completed']) or 'aucune'}")
            print(f"   Engagement    : {'✅' if eval_r['engagement_obtained'] else '❌'}")
            print(f"   Objections    : {eval_r['objections_handled']}")
            print(f"   Produit       : {eval_r['product_proposed'] or 'Non proposé'}")
            print(f"   Segment       : {eval_r['patient_segment']}")
            print(f"   Sentiment     : {eval_r['sentiment']:.2f}")
            print(f"   Réponses LLM  : {llm_n}/{total} ({int(llm_n/total*100) if total else 0}%)\n")
            continue

        if query.lower() == "analytics":
            analytics = state_manager.get_doctor_analytics(doctor_id)
            if analytics:
                print(f"\n📈 ANALYTICS Dr. {doctor_name}")
                print(f"   Visites    : {analytics['visit_count']}")
                print(f"   Score moy. : {analytics['avg_score']:.1f}/10")
                print(f"   Meilleur   : {analytics['best_score']}/10")
                print(f"   Produits   : {list(analytics.get('products_interested',{}).keys())[:3]}")
                print(f"   Objections : {list(analytics.get('objections_pattern',{}).keys())[:3]}")
                print(f"   Persona    : {analytics.get('persona','inconnu')}\n")
            else:
                print("📊 Pas encore de données pour ce médecin.\n")
            continue

        if query.lower() == "export":
            data_export = state_manager.export_training_data()
            path_export = f"training_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(path_export, 'w', encoding='utf-8') as f:
                json.dump(data_export, f, indent=2, ensure_ascii=False)
            print(f"✅ Exporté → {path_export} ({len(data_export)} sessions)\n")
            continue

        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # Pipeline principal
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

        conversation_history.append({"role": "user", "content": query})

        # 1. Détection profil
        profile = detect_language(query, profile)
        profile = detect_specialty(query, profile)
        profile = detect_need(query, profile)
        profile = detect_time_pressure(query, profile)
        profile = detect_style(query, profile)
        profile["sentiment_score"] = detect_sentiment(query)
        profile["turn_count"]      = profile.get("turn_count", 0) + 1

        # 🔥 DÉFAUT STYLE : si toujours "inconnu" mais besoin détecté
        if profile["style"] == "inconnu":
            if profile.get("detected_need") in ["stress", "fatigue", "stress chronique", "fatigue chronique"]:
                profile["style"] = "Facilitant"
                profile["soncas"] = ["Confort", "Sécurité"]

        if profile["specialty"] != "inconnu":
            past = get_doctor_history(profile["specialty"])
            if past:
                print(f"  └─ 📊 Historique spécialité : {', '.join(past)}")
            crm_insights = get_crm_insights(profile["specialty"])
            if crm_insights.get("common_objections"):
                print(f"  └─ 📊 Objections fréquentes : {', '.join(crm_insights['common_objections'])}")

        # 2. Transition d'étape
        new_stage = detect_conversation_stage(conversation_history, conversation_stage, sondage_turn)
        if new_stage != conversation_stage:
            print(f"  └─ 🔄 {conversation_stage.upper()} → {new_stage.upper()}")
            conversation_stage = new_stage
            if new_stage != "sondage":
                sondage_turn = 0
        else:
            if conversation_stage == "sondage":
                sondage_turn += 1

        # 🔥 DÉFAUT SPÉCIALITÉ : si toujours "inconnu" au stage sondage
        if profile.get("specialty") == "inconnu" and conversation_stage in ["sondage", "synthese", "argumentation"]:
            profile["specialty"] = "General Practitioner"
            print(f"  ├─ 📋 Spécialité défaut : {profile['specialty']}")

        # 3. Détection objection
        objection      = detect_objection(query)
        objection_type = None
        if objection["detected"] and conversation_stage in ["argumentation", "synthese", "objections"]:
            objections_encountered.append(objection["type"])
            objection_type = objection["type"]
            profile["objections_handled"] = profile.get("objections_handled", 0) + 1
            if conversation_stage != "objections":
                print(f"  └─ 🔄 {conversation_stage.upper()} → OBJECTIONS")
            conversation_stage = "objections"

        # 4. RAG produit
        if conversation_stage == "argumentation" and product_info is None:
            need      = profile.get("detected_need", "")
            specialty = profile.get("specialty", "")
            is_adult  = profile.get("patient_is_adult", False)
            product_info = retrieve_product_dynamic(need, specialty, profile)
            if not (product_info and product_info.get("found")):
                pname, bene  = get_fallback_product(need, is_adult)
                product_info = {"found": True, "product": pname, "benefices": bene, "posologie": "selon recommandation"}
            profile["detected_product"] = product_info["product"]
            print(f"  └─ 🎯 Produit RAG : {product_info['product']}")

        # 5. Engagement
        if conversation_stage == "conclusion" and not engagement_obtained:
            if any(w in query.lower() for w in ["essayer", "test", "d'accord", "ok", "oui", "pourquoi pas"]):
                engagement_obtained = True
                profile["engagement_count"] = profile.get("engagement_count", 0) + 1
                print(f"  └─ 🎯 Engagement obtenu !")

        # 6. Génération LLM → training → template
        pi_for_reply = product_info if conversation_stage in ["argumentation", "objections", "conclusion"] else None
        reply, source = generate_response(
            conversation_history = conversation_history,
            profile              = profile,
            conversation_stage   = conversation_stage,
            product_info         = pi_for_reply,
            doctor_strategy      = doctor_strategy,
            query                = query,
            objection_type       = objection_type,
            ollama_available     = ollama_available,
        )

        # 7. Validation cohérence produit (CORRIGÉ : plus de double phrase)
        if conversation_stage in ["argumentation", "conclusion"] and product_info and product_info.get("product"):
            reply = validate_product_consistency(reply, product_info["product"], conversation_stage)
            # Supprimer le doublon si validate a quand même ajouté un préfixe
            reply = remove_duplicate_product_intro(reply, product_info["product"])

        response_sources.append(source)
        conversation_history.append({"role": "assistant", "content": reply})

        # 8. Affichage
        stage_icon = {
            "introduction": "👋", "sondage": "🔍", "synthese": "📋",
            "objections":   "⚡", "argumentation": "💊", "conclusion": "🎯",
        }.get(conversation_stage, "💬")

        print_profile(profile, ollama_available)
        print(f"\n{stage_icon} ALIA [{conversation_stage}] {SOURCE_ICON.get(source,'📝')} : {reply}")
        print("─" * 60)

        # 9. Fin de visite
        if conversation_stage == "conclusion" and engagement_obtained:
            eval_r   = evaluate_simulation(conversation_history, profile, engagement_obtained, product_info)
            crm      = generate_crm_output(doctor_name, profile, eval_r, objections_encountered)
            last_crm = crm
            print("\n🎉 Visite réussie !")
            print_crm_output(crm)
            break

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Sauvegarde finale
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    if conversation_history:
        eval_r  = evaluate_simulation(conversation_history, profile, engagement_obtained, product_info)
        crm     = generate_crm_output(doctor_name, profile, eval_r, objections_encountered)
        llm_n   = response_sources.count("llm")

        session_data = {
            "doctor_id": doctor_id, "doctor_name": doctor_name,
            "conversation": conversation_history, "profile": profile,
            "score": eval_r["score"], "product_proposed": eval_r["product_proposed"],
            "objections": objections_encountered, "engagement_obtained": engagement_obtained,
            "stages_completed": eval_r["stages_completed"],
            "llm_responses": llm_n, "total_responses": len(response_sources), "crm": crm,
        }
        state_manager.save_session(session_data)
        learning_engine.learn_from_session(session_data)
        if dynamic_rag and product_info and product_info.get("product"):
            dynamic_rag.update_product_weight(product_info["product"], engagement_obtained, eval_r["score"])
        state_manager.save_doctor_profile(doctor_id, profile)

        if not (conversation_stage == "conclusion" and engagement_obtained):
            print_crm_output(crm)

        print(f"✅ Session sauvegardée")
        print(f"   Score        : {eval_r['score']}/10")
        print(f"   Réponses LLM : {llm_n}/{len(response_sources)}")
        level = state_manager.global_state.get("alia_level", {})
        print(f"   Niveau ALIA  : {level.get('current','Debutant')}")
        analytics = state_manager.get_global_analytics()
        print(f"\n📊 Global : {analytics.get('total_sessions',0)} sessions | {analytics.get('avg_score',0):.1f}/10 moy.")

    print("\n👋 Au revoir !")


if __name__ == "__main__":
    main()