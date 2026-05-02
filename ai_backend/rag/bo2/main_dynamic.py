# ═══════════════════════════════════════════════════════════════════════════════
# main_dynamic.py — ALIA v2 — BO2 compliant — terrain professionnel
# 
# 🌍 MULTILINGUAL SUPPORT (NEW!):
#   • Auto-detects input language: French (FR), English (EN), Arabic (AR)
#   • System prompts adapt to detected language
#   • Professional medical delegate style maintained across all languages
#   • fastText (ML) + langdetect (fallback) + keyword detection
#
# USAGE: No changes needed! Language detection is automatic.
# See: rag/bo2/LANGUAGE_DETECTION.md for detailed documentation
# ═══════════════════════════════════════════════════════════════════════════════

import os
import json
import re
import requests
from datetime import datetime
import hashlib

# ── Imports LangChain compatibles ─────────────────────────────────────────────
try:
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_chroma import Chroma
except ImportError:
    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        from langchain_community.vectorstores import Chroma
    except ImportError:
        from langchain.embeddings import HuggingFaceEmbeddings
        from langchain.vectorstores import Chroma

# ── Sentence Transformers pour anti-hallucination ──────────────────────────────
try:
    from sentence_transformers import SentenceTransformer, util
    SENTENCE_TRANSFORMER_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMER_AVAILABLE = False
    print("⚠️  sentence-transformers non installé - validation anti-hallucination désactivée")

# ── Moteur LLM ────────────────────────────────────────────────────────────────
try:
    from .llm_engine import (
        generate_llm_response, 
        check_groq_available, 
        remove_duplicate_product_intro,
        get_system_prompt
    )
    LLM_ENGINE_AVAILABLE = True
except Exception as e:
    print(f"Note: llm_engine.py import failed: {str(e)[:100]} - mode fallback templates")
    LLM_ENGINE_AVAILABLE = False
    def generate_llm_response(*a, **k): return None
    def check_groq_available(): return False
    def remove_duplicate_product_intro(t, p): return t
    def get_system_prompt(l="FR"): return ""

# ── Modules métier ────────────────────────────────────────────────────────────
try:
    from .state_manager import ALIAStateManager
    from .learning_engine import ALIALearningEngine
    from ..query.query_bo2_medical import DynamicRAG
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
ANTI_HALLUCINATION_THRESHOLD = 0.5  # Seuil de similarité minimum (0.0-1.0)
AN_HALLUCINATION_ENABLED_STAGES = ["argumentation", "objections", "conclusion"]  # Stages validés


# ========================
# Chargement datasets
# ========================

def load_training_data():
    try:
        # Use absolute path based on module location
        module_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        data_path = os.path.join(module_dir, "data", "ava_training_dataset_vital_COMPLET.json")
        with open(data_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        print(f"⚠️ Training dataset non trouvé: {e}")
        return []

def load_crm_data():
    try:
        # Use absolute path based on module location
        module_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        data_path = os.path.join(module_dir, "data", "vital_bo6_datasetProduit.json")
        with open(data_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        print(f"⚠️ CRM dataset non trouvé: {e}")
        return []

TRAINING_DATA = load_training_data()
CRM_DATA      = load_crm_data()
print(f"📊 Datasets chargés: Training={len(TRAINING_DATA)} | CRM={len(CRM_DATA)}")

# ── Sentence Transformer Model (lazy loading) ─────────────────────────────────
_SENTENCE_MODEL = None
def get_sentence_model():
    global _SENTENCE_MODEL
    if _SENTENCE_MODEL is None and SENTENCE_TRANSFORMER_AVAILABLE:
        _SENTENCE_MODEL = SentenceTransformer(EMBED_MODEL)
    return _SENTENCE_MODEL

# ── Safe Responses (4 variantes pour bloquer hallucinations) ────────────────────
SAFE_RESPONSES = {
    "standard": {
        "FR": "Je préfère vérifier cette information et revenir vers vous avec une réponse confirmée.",
        "EN": "I prefer to verify this information and come back to you with a confirmed answer.",
        "AR": "أفضل التحقق من هذه المعلومة والعودة إليك برد مؤكد."
    },
    "natural": {
        "FR": "Je n'ai pas suffisamment d'informations fiables sur ce point, je vous confirme cela lors de mon prochain passage.",
        "EN": "I don't have enough reliable information on this point, I'll confirm it with you on my next visit.",
        "AR": "ليس لدي معلومات موثوقة كافية حول هذه النقطة، سأؤكدها لك في زيارتي القادمة."
    },
    "short": {
        "FR": "Je préfère vérifier ce point et je reviens vers vous.",
        "EN": "I prefer to check this point and I'll get back to you.",
        "AR": "أفضل التحقق من هذه النقطة وسأعود إليك."
    },
    "insist": {
        "FR": "C'est une excellente question, je préfère m'appuyer sur une source confirmée. Je vous apporte une réponse précise très rapidement.",
        "EN": "That's an excellent question, I prefer to rely on a confirmed source. I'll bring you a precise answer very quickly.",
        "AR": "هذا سؤال ممتاز، أفضل الاعتماد على مصدر مؤكد. سأحضر لك إجابة دقيقة جداً بسرعة."
    },
    # ✅ NOUVEAU: Closing intelligent pour questions hors contexte
    "closing_hors_contexte": {
        "FR": "Je préfère rester sur le sujet médical pour vous être utile. Je peux vous envoyer l'information si vous le souhaitez. Avant de vous laisser, seriez-vous d'accord pour tester ce produit sur 2 à 3 patients correspondant à ce profil ? Je repasse pour votre retour.",
        "EN": "I prefer to stay on the medical topic to be useful to you. I can send you the information if you wish. Before I leave, would you agree to test this product on 2 to 3 matching patients? I'll come back for your feedback.",
        "AR": "أفضل البقاء في الموضوع الطبي لأكون مفيداً لكم. يمكنني إرسال المعلومات إذا أردتم. قبل أن أتركم، هل توافقون على تجربة هذا المنتج على 2 إلى 3 مرضى مناسبين؟ سأعود لأخذ تقييمكم."
    },
    # ✅ NOUVEAU: Closing pour perte d'intérêt totale
    "closing_fin_visite": {
        "FR": "Je comprends Docteur. Je vous propose de le tester simplement sur 2 à 3 patients correspondant à ce profil, et je repasse pour avoir votre retour. Je vous laisse la fiche. Bonne journée.",
        "EN": "I understand Doctor. I suggest simply testing it on 2 to 3 matching patients, and I'll come back for your feedback. I'll leave you the product sheet. Have a good day.",
        "AR": "أفهم دكتور. أقترح تجربته ببساطة على 2 إلى 3 مرضى مناسبين، وسأعود لأخذ تقييمكم. سأترك لكم الملف. يوماً سعيداً."
    },
}
# ════════════════════════════════════════════════════════════════════════════════
# ANTI-HALLUCINATION: Validation avec sentence-transformers
# ════════════════════════════════════════════════════════════════════════════════

def validate_response_with_rag(
    llm_response: str,
    rag_documents: list,
    query: str = ""
) -> tuple:
    """
    Valide si la réponse LLM est basée sur le RAG via similarité sémantique.
    
    Args:
        llm_response: Réponse générée par le LLM
        rag_documents: Liste des documents du RAG (strings)
        query: Requête original (optionnel, pour contexte)
    
    Returns:
        (is_valid: bool, similarity_score: float)
        - is_valid: True si score >= threshold, False sinon
        - similarity_score: Score maximum de similarité (0.0-1.0)
    """
    if not SENTENCE_TRANSFORMER_AVAILABLE or not rag_documents:
        return True, 1.0  # Pas de validation si imports manquent
    
    model = get_sentence_model()
    if model is None:
        return True, 1.0
    
    try:
        # Encoder la réponse LLM
        response_embedding = model.encode(llm_response, convert_to_tensor=True)
        
        # Encoder les documents RAG et trouver la similarité maximale
        max_similarity = 0.0
        for doc in rag_documents:
            if not doc or not isinstance(doc, str):
                continue
            doc_embedding = model.encode(doc, convert_to_tensor=True)
            # Calculer cosinus similarity
            similarity = util.pytorch_cos_sim(response_embedding, doc_embedding).item()
            max_similarity = max(max_similarity, similarity)
        
        # Décision basée sur le threshold
        is_valid = max_similarity >= ANTI_HALLUCINATION_THRESHOLD
        return is_valid, max_similarity
    
    except Exception as e:
        print(f"⚠️  Erreur validation RAG: {str(e)[:100]}")
        return True, 1.0  # En cas d'erreur, valider (failsafe)


def get_safe_response(language: str = "FR", variant: str = "standard") -> str:
    """
    Retourne une réponse sûre (non-hallucination) aléatoire.
    
    Args:
        language: Langue (FR, EN, AR)
        variant: Variante (standard, natural, short, insist) ou 'random'
    
    Returns:
        Texte sûr pour bloquer hallucinations
    """
    import random
    
    if variant == "random":
        variant = random.choice(list(SAFE_RESPONSES.keys()))
    
    if variant not in SAFE_RESPONSES:
        variant = "standard"
    
    response_text = SAFE_RESPONSES[variant].get(language, SAFE_RESPONSES[variant]["FR"])
    return response_text

def get_closing_response(language: str = "FR", product_name: str = None, reason: str = "hors_contexte") -> str:
    """
    ✅ CLOSING INTELLIGENT — Recadre + propose micro-engagement + sort proprement.
    
    Args:
        language: Langue (FR, EN, AR)
        product_name: Nom du produit proposé (pour personnaliser)
        reason: "hors_contexte" ou "fin_visite"
    
    Returns:
        Texte de closing adapté
    """
    variant = "closing_hors_contexte" if reason == "hors_contexte" else "closing_fin_visite"
    base = SAFE_RESPONSES[variant].get(language, SAFE_RESPONSES[variant]["FR"])
    
    # Personnaliser avec le nom du produit si disponible
    if product_name:
        base = base.replace("ce produit", product_name)
        base = base.replace("this product", product_name)
        base = base.replace("هذا المنتج", product_name)
    
    return base
def is_meaningful_query(query: str, min_length: int = 5) -> bool:
    """
    ✅ FILTRE DE PERTINENCE: Détermine si une requête est assez substantielle pour être validée
    
    Les réponses courtes comme "oui", "non", "ok", "d'accord" sont IGNORÉES
    (elles ne doivent pas bloquer le flow conversationnel)
    
    Args:
        query: Texte à valider
        min_length: Longueur minimum pour être considéré comme une requête valide (défaut: 5)
    
    Returns:
        True si c'est une requête substantielle, False si c'est juste une réponse courte
    """
    if not query:
        return False
    
    text = query.lower().strip()
    
    # 🚫 Réponses courtes à ignorer (pas de validation RAG)
    short_responses = {
        # Français
        "oui", "non", "ok", "d'accord", "accord", "ouais", "nope", "nah",
        "peut-être", "meh", "bof", "ouais bof", "c'est bon", "bon",
        # Anglais
        "yes", "no", "yeah", "nope", "okay", "sure", "maybe", "perhaps",
        "mhm", "hmm", "alright", "fine", "ok",
        # Arabe
        "نعم", "لا", "حسنا", "موافق", "ممتاز", "جيد", "حسن",
        # Multi-langue
        "...", "?", "!!", "...", ",", ".",
    }
    
    # Si c'est une réponse courte → ignorer
    if text in short_responses:
        return False
    
    # Si c'est trop court → ignorer ("prix" est OK, mais "a" ne l'est pas)
    if len(text) < min_length:
        return False
    
    # Sinon, c'est une requête valide
    return True


def retrieve_rag_documents(
    query: str,
    embedding_model: object,
    chroma_db: object,
    k: int = 5
) -> list:
    """
    Récupère les documents RAG pour une requête donnée.
    
    Args:
        query: Requête de l'utilisateur
        embedding_model: Modèle d'embedding (Chroma)
        chroma_db: Instance Chroma
        k: Nombre de documents à retourner
    
    Returns:
        Liste des contenus des documents
    """
    if not query or chroma_db is None:
        return []
    
    try:
        results = chroma_db.similarity_search(query, k=k)
        return [doc.page_content for doc in results if doc.page_content]
    except Exception as e:
        print(f"⚠️  Erreur retrieval RAG: {str(e)[:100]}")
        return []


def check_hallucination_and_apply_fallback(
    llm_response: str,
    query: str,
    language: str,
    chroma_db: object
) -> tuple:
    """
    Validation complète: si hallucination détectée → retourner safe response.
    🚨 CORRECTION: Si rag_docs est vide, retourner safe response (question hors contexte)
    ✅ FILTRE: Ignore les réponses courtes (oui/non) - ne valide que les requêtes substantielles
    
    Args:
        llm_response: Réponse LLM à valider
        query: Requête original
        language: Langue pour safe response
        chroma_db: Instance Chroma pour retrieval
    
    Returns:
        (response_to_use: str, was_hallucination: bool, similarity_score: float)
    """
    # ✅ FILTRE 1: Ignorer les réponses courtes (oui/non/ok)
    if not is_meaningful_query(query):
        # Réponse courte → pas de validation, autoriser
        return llm_response, False, 1.0
    
    # Récupérer documents RAG (uniquement pour requêtes substantielles)
    rag_docs = retrieve_rag_documents(query, None, chroma_db, k=5)
    
    if not rag_docs:
        # ✅ CORRECTION: Si pas de docs RAG → question hors contexte → BLOQUER
        safe_response = get_safe_response(language, variant="standard")
        print(f"  📄 0 documents RAG pour query: {query[:50]}...")
        print(f"  🚫 QUESTION HORS CONTEXTE → BLOCAGE PRE-LLM")
        print(f"  ✅ Utilisation de safe response")
        return safe_response, True, 0.0  # hallucination=True, score=0 (aucune correspondance)
    
    # Valider réponse
    is_valid, similarity_score = validate_response_with_rag(llm_response, rag_docs, query)
    
    if not is_valid:
        # Hallucination détectée → utiliser safe response
        safe_response = get_safe_response(language, variant="standard")
        print(f"  🚫 HALLUCINATION DÉTECTÉE (score={similarity_score:.3f} < {ANTI_HALLUCINATION_THRESHOLD})")
        print(f"  ✅ Utilisation de safe response")
        return safe_response, True, similarity_score
    
    # Réponse valide
    return llm_response, False, similarity_score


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
        "keywords": ["innovant", "premier", "meilleur", "référence", "leader", "nouveau", "avancée", "technologie", "modernité", "performance",
                     "مبتكر", "أول", "أفضل", "مرجع", "قائد", "جديد", "تطور", "تكنولوجيا", "أداء"],
    },
    "Facilitant": {
        "soncas":   ["Sécurité", "Confort", "Sympathie"],
        "keywords": ["simple", "facile", "confort", "sécurité", "pratique", "bien-être", "patient", "observance", "usage", "efficace",
                     "بسيط", "سهل", "راحة", "أمان", "عملي", "صحة", "سهولة الاستخدام", "فعال"],
    },
    "Contrôlant": {
        "soncas":   ["Argent", "Orgueil", "Sécurité"],
        "keywords": ["prix", "coût", "rapport", "économie", "budget", "rentabilité", "efficacité", "résultat", "preuve", "données",
                     "سعر", "تكلفة", "ميزانية", "ربحية", "فعالية", "نتيجة", "إثبات", "بيانات"],
    },
    "Analysant": {
        "soncas":   ["Sécurité", "Confort"],
        "keywords": ["étude", "preuve", "donnée", "chiffre", "mécanisme", "scientifique", "recherche", "analyse", "démonstration", "clinique",
                     "دراسة", "إثبات", "بيانات", "أرقام", "آلية", "علمي", "بحث", "تحليل", "سريري"],
    },
}


# ========================
# Fonctions de détection
# ========================

def detect_objection(message: str) -> dict:
    msg = message.lower()
    objections = {
        "time":      ["pas le temps", "vite", "pressé", "minutes", "busy", "no time", "hurry", "quick", "don't have time", 
                      "ليس لدي وقت", "مشغول", "سريع", "الوقت قصير", "لا وقت"],
        "habit":     ["habitudes", "déjà", "utilise", "concurrent", "autre produit", "already", "use", "competitor", "alternative", "already using",
                      "استخدم بالفعل", "منتج آخر", "عادة", "بديل", "أستخدم بالفعل"],
        "doubt":     ["pas convaincu", "sceptique", "doute", "je ne sais pas", "unsure", "doubt", "skeptical", "not sure", "not convinced", "don't believe", "don't trust",
                      "غير مقتنع", "مشكوك", "شك", "لست متأكداً", "لا أصدق", "غير متأكد"],
        "price":     ["cher", "prix", "cout", "coût", "trop", "remboursé", "price", "cost", "expensive", "afford", "budget", "too expensive", "too costly", "too much",
                      "غالي", "السعر", "التكلفة", "مكلف جداً", "الميزانية", "تكلفة عالية"],
        "tolerance": ["intolérance", "nausée", "effet", "digestion", "intolerance", "nausea", "side effect", "stomach", "adverse effect", "harmful",
                      "عدم تحمل", "غثيان", "آثار جانبية", "ضرر", "تأثيرات سلبية"],
        "efficacy":  ["efficacité", "marche", "preuve", "données", "efficacy", "proof", "evidence", "data", "works", "proven", "effective", "results", "résultats",
                      "fعالية", "دليل", "بيانات", "إثبات", "يعمل", "نتائج", "فعالية"],
        "safety":    ["effet secondaire", "danger", "sécurité", "risque", "safety", "risk", "dangerous", "side effect", "contraindication", "toxicity",
                      "آثار جانبية", "خطر", "الأمان", "المخاطر", "خطير", "موانع استعمال", "سمية"],
    }
    
    detected_objections = []
    for obj_type, keywords in objections.items():
        for kw in keywords:
            if kw in msg:
                detected_objections.append(obj_type)
                break  # Un mot-clé par type suffit
    
    # Si plusieurs objections détectées, retourner la première
    # (la plus importante dans le contexte commercial)
    if detected_objections:
        return {"type": detected_objections[0], "detected": True, "all_types": detected_objections}
    return {"type": None, "detected": False, "all_types": []}

def detect_style(message: str, profile: dict) -> dict:
    msg    = message.lower()
    scores = {s: 0 for s in STYLE_MAPPING}
    for style, data in STYLE_MAPPING.items():
        for kw in data["keywords"]:
            if kw in msg:
                scores[style] += 1
    best = max(scores, key=scores.get)
    # Always assign a style, even if no keywords are found
    profile["style"]  = best
    profile["soncas"] = STYLE_MAPPING[best]["soncas"]
    return profile

def detect_specialty(message: str, profile: dict) -> dict:
    """Détecte la spécialité du médecin avec scoring. Toujours retourne une spécialité valide."""
    msg = message.lower()
    specialties = {
        "Pediatrician": [
            "pédiatrie", "bébé", "nourrisson", "pédiatre", "enfant", "enfants", "pédiatrique",
            "pédiatrique", "enfance", "jeune enfant", "allaitement enfant", "développement enfant",
            "طب الأطفال", "رضيع", "أطفال", "طب الطفولة", "الطفل"
        ],
        "Gynecologist": [
            "grossesse", "enceinte", "allaitement", "gynéco", "femme enceinte", "post-partum", "maternité",
            "gynécologie", "obstétrique", "obstétriques", "embryon", "fœtus", "accouchement",
            "الحمل", "الحامل", "الرضاعة", "طبيب نسائي", "النساء", "ما بعد الولادة", "الولادة"
        ],
        "Cardiologist": [
            "cœur", "coeur", "cardio", "tension", "hypertension", "crise cardiaque", "cardiologie",
            "arythmie", "infarctus", "angine", "coronaire", "vasculaire", "pression artérielle",
            "القلب", "قلبي", "ضغط الدم", "ارتفاع ضغط الدم", "أزمة قلبية"
        ],
        "Dermatologist": [
            "peau", "dermatite", "acné", "dermato", "psoriasis", "eczéma", "dermatologie",
            "dermatose", "épidémie cutanée", "infection cutanée", "lésion", "prurit", "urticaire",
            "الجلد", "الأمراض الجلدية", "حب الشباب", "الصدفية", "الإكزيما"
        ],
        "Pulmonologist": [
            "toux", "poumon", "bronchite", "asthme", "respiratoire", "respiration", "pneumonie",
            "pneumologue", "pulmonaire", "emphysème", "bronchopneumopathie", "mucoviscidose", "BPCO",
            "السعال", "الرئة", "التهاب الشعب الهوائية", "الربو", "التنفس"
        ],
        "General Practitioner": [
            "généraliste", "mg", "omnipraticien", "médecin généraliste", "généralisme", "adulte",
            "médecin traitant", "cabinet", "officiel", "consultation générale", "soins généraux",
            "طبيب عام", "ممارس عام", "طب عام"
        ],
        "Pharmacist": [
            "pharmacie", "officine", "pharmacien", "pharmacienne", "apothicaire", "pharmacologique",
            "الصيدلة", "صيدلي"
        ],
        "Rheumatologist": [
            "articulations", "arthrose", "rhumato", "arthrite", "articulaire", "rhumatologie",
            "rhumatismal", "tendinite", "bursite", "genou", "hanche", "colonne vertébrale",
            "المفاصل", "هشاشة العظام", "التهاب المفاصل"
        ],
        "Endocrinologist": [
            "diabète", "thyroïde", "endocrino", "métabolique", "endocrinologie", "insuline",
            "glucose", "glande", "hormonal", "obésité", "métabolisme", "hyper/hypo",
            "داء السكري", "الغدة الدرقية", "السكر", "الأيض"
        ],
    }
    
    # Scoring par spécialité
    scores = {}
    for specialty, keywords in specialties.items():
        score = sum(msg.count(kw) for kw in keywords if kw in msg)
        scores[specialty] = score
    
    # Retourner la meilleure correspondance, ou une par défaut
    best_specialty = max(scores, key=scores.get) if max(scores.values()) > 0 else "General Practitioner"
    profile["specialty"] = best_specialty
    return profile


def enrich_profile_from_specialty(profile: dict) -> dict:
    """
    ✅ NOUVEAU: Enrichit le profil avec les informations patient basées sur la spécialité.
    Définit patient_is_adult et patient_age approximatif selon la spécialité.
    """
    specialty = profile.get("specialty", "inconnu")
    
    specialty_patient_map = {
        "Pediatrician": {"is_adult": False, "age": 10},
        "Gynecologist": {"is_adult": True, "age": 35},  # Adultes, souvent femmes
        "Cardiologist": {"is_adult": True, "age": 65},  # Patients âgés/seniors
        "Dermatologist": {"is_adult": True, "age": 40},
        "Pulmonologist": {"is_adult": True, "age": 55},  # Patients chroniques souvent âgés
        "General Practitioner": {"is_adult": True, "age": 45},  # Mix, mais majority adultes
        "Pharmacist": {"is_adult": True, "age": 40},
        "Rheumatologist": {"is_adult": True, "age": 65},  # Arthrose surtout âgés
        "Endocrinologist": {"is_adult": True, "age": 50},  # Diabète, thyroïde adultes
    }
    
    if specialty in specialty_patient_map:
        patient_info = specialty_patient_map[specialty]
        profile["patient_is_adult"] = patient_info["is_adult"]
        profile["patient_age"] = patient_info["age"]
    
    return profile


def auto_detect_doctor_type_comprehensive(message: str, profile: dict) -> dict:
    """
    Détection automatique COMPREHENSIVE du type de médecin avec scoring multi-critères.
    Combine: spécialité, style, besoin patient, segment pour identifier le profil complet.
    """
    msg = message.lower()
    
    # 1. Détection spécialité
    profile = detect_specialty(message, profile)
    
    # 2. Détection style
    profile = detect_style(message, profile)
    
    # 3. Détection besoin patient
    profile = detect_need(message, profile)
    
    # 4. Détection segment patient
    if profile.get("patient_segment") is None and profile.get("detected_need"):
        if "burnout" in msg or "surcharge" in msg:
            profile["patient_segment"] = "adultes en surcharge professionnelle"
        elif "senior" in msg or "âgé" in msg or "personnes âgées" in msg:
            profile["patient_segment"] = "patients seniors"
        elif "enfant" in msg or "enfants" in msg:
            profile["patient_segment"] = "enfants"
    
    # 5. Détection type patient
    if "adulte" in msg:
        profile["patient_is_adult"] = True
    
    # Retourner le profil enrichi
    return profile


def detect_and_display_doctor_type(message: str, profile: dict) -> dict:
    """
    Détecte et affiche le type de médecin détecté automatiquement.
    """
    # Auto-détection complète
    profile = auto_detect_doctor_type_comprehensive(message, profile)
    
    # Affichage diagnostic
    specialty = profile.get("specialty", "inconnu")
    style = profile.get("style", "inconnu")
    segment = profile.get("patient_segment", "non identifié")
    
    print(f"\n  🔍 DÉTECTION AUTOMATIQUE DU TYPE MÉDECIN:")
    print(f"     • Spécialité      : {specialty}")
    print(f"     • Style commercial: {style}")
    print(f"     • Segment patient : {segment}\n")
    
    return profile

def detect_need(message: str, profile: dict) -> dict:
    """Détecte le besoin une seule fois (non écrasé). Enrichit le segment patient."""
    msg = message.lower()

    if "adulte" in msg or "adult" in msg or "بالغ" in msg or "بالغين" in msg:
        profile["patient_is_adult"] = True

    if not profile.get("detected_need"):
        if   "toux sèche"  in msg or "toux seche"  in msg or "سعال جاف" in msg: profile["detected_need"] = "toux sèche"
        elif "toux grasse" in msg or "سعال رطب" in msg:                           profile["detected_need"] = "toux grasse"
        elif "dry cough"   in msg:                           profile["detected_need"] = "toux sèche"
        elif "wet cough"   in msg or "productive cough" in msg: profile["detected_need"] = "toux grasse"
        elif "toux"        in msg or "سعال" in msg:          profile["detected_need"] = "toux"
        elif "cough"       in msg:                           profile["detected_need"] = "toux"
        elif "fer"         in msg or "anémie"  in msg or "فقر الدم" in msg or "نقص الحديد" in msg: profile["detected_need"] = "carence en fer"
        elif "iron"        in msg or "anemia" in msg or "anaemia" in msg: profile["detected_need"] = "carence en fer"
        elif "fatigue chronique" in msg or "إرهاق مزمن" in msg:                     profile["detected_need"] = "fatigue chronique"
        elif "chronic fatigue" in msg:                       profile["detected_need"] = "fatigue chronique"
        elif "fatigue"     in msg or "إرهاق" in msg or "التعب" in msg:                           profile["detected_need"] = "fatigue"
        elif "stress chronique"  in msg or "إجهاد مزمن" in msg or "الإجهاد المزمن" in msg:                     profile["detected_need"] = "stress chronique"
        elif "chronic stress" in msg:                        profile["detected_need"] = "stress chronique"
        elif "stress"      in msg or "الإجهاد" in msg or "التوتر" in msg:                           profile["detected_need"] = "stress"
        elif "immunité"    in msg or "immunite" in msg or "المناعة" in msg:      profile["detected_need"] = "immunité"
        elif "immunity"    in msg or "immune" in msg:        profile["detected_need"] = "immunité"
        elif "sommeil"     in msg or "insomnie" in msg or "النوم" in msg or "الأرق" in msg:      profile["detected_need"] = "troubles du sommeil"
        elif "sleep"       in msg or "insomnia" in msg:      profile["detected_need"] = "troubles du sommeil"
        elif "articulation" in msg or "arthrose" in msg or "المفاصل" in msg or "الألم المفصلي" in msg:     profile["detected_need"] = "douleurs articulaires"
        elif "joint"       in msg or "arthritis" in msg:     profile["detected_need"] = "douleurs articulaires"

    if not profile.get("patient_segment"):
        if   "surcharge"        in msg or "burnout" in msg or "overwork" in msg or "إرهاق عمل" in msg or "بالغون" in msg or "بالغين" in msg or "بالغ" in msg or "العمل" in msg or "ضغوط" in msg: profile["patient_segment"] = "adultes en surcharge professionnelle"
        elif "post-partum"      in msg or "allaitement"     in msg: profile["patient_segment"] = "femmes en post-partum"
        elif "senior"           in msg or "personnes âgées" in msg or "elderly" in msg or "كبار السن" in msg: profile["patient_segment"] = "patients seniors"
        elif "sportif"          in msg or "sport" in msg or "athlete" in msg or "رياضي" in msg: profile["patient_segment"] = "patients sportifs"
        elif "enfant"           in msg or "pédiatrique"     in msg or "طفل" in msg: profile["patient_segment"] = "enfants"
        elif "child"            in msg or "pediatric" in msg or "paediatric" in msg: profile["patient_segment"] = "enfants"
        elif "stressé"          in msg or "stressés" in msg or "stressed" in msg or "مجهد" in msg or "التوتر" in msg or "التوتر بسبب" in msg: profile["patient_segment"] = "adultes en situation de stress chronique"

    # Âge précis uniquement (pas les fourchettes)
    age_match = re.search(r'(?<!\d)(\d{1,3})\s*(?:ans|an|mois|years?|yrs?|year)(?!\s*(?:et|à|-|to)\s*\d)', msg)
    if age_match:
        extracted_age = int(age_match.group(1))
        profile["patient_age"] = extracted_age
        # ✅ NOUVEAU: Si l'âge extrait est >= 12, c'est un adulte
        if extracted_age >= 12:
            profile["patient_is_adult"] = True
        else:
            profile["patient_is_adult"] = False

    if   "nuit" in msg or "nocturne" in msg: profile["patient_symptom"] = "nocturne"
    elif "jour" in msg:                       profile["patient_symptom"] = "diurne"
    return profile

def detect_language(message: str, profile: dict) -> dict:
    msg = message.lower()

    if "lang_locked" not in profile:
        profile["lang_locked"] = False

    # ✅ FIXED: Check Arabic FIRST (more specific), then English, then French
    # Arabic characters are a strong signature - check first to avoid false EN detection
    if any('\u0600' <= c <= '\u06FF' for c in message):
        detected_lang = "AR"
    else:
        # ✅ ENHANCED: More comprehensive EN keyword detection (only if NOT Arabic)
        en_keywords = ["the", "hello", "okay", "ok", "yes", "no", "not", "and", "or", "is", "am", "are", "be", 
                       "have", "has", "do", "does", "can", "could", "would", "will", "by", "for", "this", "that",
                       "convinced", "believe", "think", "product", "patients", "doctor", "medicine", "work", "about"]
        
        if any(w in msg for w in en_keywords):
            detected_lang = "EN"
        else:
            detected_lang = "FR"

    if not profile["lang_locked"]:
        profile["language"] = detected_lang
        profile["lang_locked"] = True

    return profile

def detect_sentiment(message: str) -> float:
    msg      = message.lower()
    positive = ["oui", "d'accord", "ok", "parfait", "bon", "bien", "merci", "exact", "correct", "intéressant", "pourquoi pas",
                "نعم", "موافق", "حسناً", "ممتاز", "جيد", "شكراً", "صحيح", "مثير للاهتمام"]
    negative = ["non", "pas", "problème", "cher", "trop", "doute", "sceptique", "jamais",
                "لا", "مشكلة", "غالي", "كثير جداً", "شك", "مشكوك", "أبداً"]
    pos   = sum(1 for w in positive if w in msg)
    neg   = sum(1 for w in negative if w in msg)
    total = pos + neg
    return (pos - neg) / total if total > 0 else 0

def detect_time_pressure(message: str, profile: dict) -> dict:
    if any(w in message.lower() for w in ["pas le temps", "vite", "rapidement", "2 minutes", "pressé", "court"]):
        profile["time_pressure"] = True
    return profile


# ========================
# Adaptation au style SONCAS
# ========================

def adapt_response_to_style(response: str, style: str, language: str, stage: str = "argumentation") -> str:
    """
    ✅ ADAPTATION SONCAS — Modifie la réponse selon le profil psychologique du médecin
    
    Styles :
    - Analysant 🔵  : Veut les preuves, la logique, les détails
    - Facilitant 🟢 : Veut la simplicité, le confort
    - Contrôlant 🟡 : Veut le contrôle, le prix, l'efficacité
    - Promouvant 🔴 : Veut la nouveauté, être leader
    
    Stratégie : Remplacer les termes génériques par des termes adaptés au style
    """
    if not response or style == "inconnu":
        return response
    
    response_lower = response.lower()
    adapted = response
    
    # ════════════════════════════════════════════════════════════════
    # 🔵 ANALYSANT — Logique, preuves, détails, scientifique
    # ════════════════════════════════════════════════════════════════
    if style == "Analysant":
        if language == "FR":
            # Remplacements de termes génériques → termes scientifiques
            adapted = adapted.replace("peut être pertinent", "agit via un mécanisme documenté")
            adapted = adapted.replace("action ciblée", "action via un mécanisme physiologique")
            adapted = adapted.replace("bonne tolérance", "profil de tolérance cliniquement démontré")
            adapted = adapted.replace("bien tolérée", "bien tolérée cliniquement")
            adapted = adapted.replace("formule bien tolérée", "formule documentée cliniquement")
            adapted = adapted.replace("efficace", "efficacité démontrée")
            adapted = adapted.replace("simple intake", "prise simple avec absorption optimisée")
            adapted = adapted.replace("il est pertinent", "les données montrent")
            adapted = adapted.replace("on peut considérer", "les études suggèrent")
            adapted = adapted.replace("le rapport usage/résultat tend à être favorable", 
                                     "l'analyse des données cliniques démontre une efficacité")
            adapted = adapted.replace("ça marche", "l'efficacité est démontrée par les études")
            
            # Enrichir avec vocabulaire scientifique
            if "besoin documenté" not in adapted and stage == "argumentation":
                adapted = adapted.replace(
                    "peut être pertinent en support",
                    "présente un profil scientifiquement justifié en support"
                )
        elif language == "EN":
            adapted = adapted.replace("can be relevant", "acts through a documented mechanism")
            adapted = adapted.replace("targeted action", "action via a physiological mechanism")
            adapted = adapted.replace("good tolerability", "clinically demonstrated tolerability profile")
            adapted = adapted.replace("simple intake", "simple intake with optimized absorption")
            adapted = adapted.replace("works", "demonstrated efficacy")
            adapted = adapted.replace("the value-in-use is favorable", 
                                     "clinical data analysis demonstrates efficacy")
        elif language == "AR":
            adapted = adapted.replace("قد يكون مناسباً", "يعمل من خلال آلية موثقة")
            adapted = adapted.replace("تأثير موثق", "تأثير من خلال آلية فسيولوجية")
            adapted = adapted.replace("تحمل جيد", "ملف تحمل موثق سريرياً")
            adapted = adapted.replace("فعال", "فعالية موثقة")
    
    # ════════════════════════════════════════════════════════════════
    # 🟢 FACILITANT — Simplicité, confort, observance
    # ════════════════════════════════════════════════════════════════
    elif style == "Facilitant":
        if language == "FR":
            adapted = adapted.replace("peut être pertinent", "est simple à intégrer dans la pratique")
            adapted = adapted.replace("action ciblée", "action directe et accessible")
            adapted = adapted.replace("bonne tolérance", "excellente observance")
            adapted = adapted.replace("bien tolérée", "bien tolérée, ce qui améliore l'observance")
            adapted = adapted.replace("formule bien tolérée", "formule facile à utiliser pour vos patients")
            adapted = adapted.replace("efficace", "efficace et pratique au quotidien")
            adapted = adapted.replace("la prise est simple", "la prise est très simple et quotidienne")
            adapted = adapted.replace("rapport usage/résultat", "facilité d'usage et bonne observance")
            adapted = adapted.replace("ça marche", "c'est facile à mettre en place")
            adapted = adapted.replace("profils ciblés", "profils patients pour qui c'est pratique")
            
            # Ajouter vocabulaire confort
            if "confort" not in adapted and stage == "argumentation":
                adapted = adapted.replace(
                    "prise simple",
                    "prise simple au quotidien, sans charge pour le patient"
                )
        elif language == "EN":
            adapted = adapted.replace("can be relevant", "is simple to integrate into practice")
            adapted = adapted.replace("targeted action", "straightforward and accessible action")
            adapted = adapted.replace("good tolerability", "excellent adherence")
            adapted = adapted.replace("simple intake", "simple daily intake that patients appreciate")
            adapted = adapted.replace("works", "works easily in daily practice")
        elif language == "AR":
            adapted = adapted.replace("قد يكون مناسباً", "من السهل دمجه في الممارسة")
            adapted = adapted.replace("تحمل جيد", "التزام أفضل من المرضى")
            adapted = adapted.replace("فعال", "فعال وعملي يومياً")
    
    # ════════════════════════════════════════════════════════════════
    # 🟡 CONTRÔLANT — Efficacité, ciblage, rapport qualité-prix
    # ════════════════════════════════════════════════════════════════
    elif style == "Contrôlant":
        if language == "FR":
            adapted = adapted.replace("peut être pertinent", "est pertinent sur des profils ciblés")
            adapted = adapted.replace("action ciblée", "action ciblée et mesurable")
            adapted = adapted.replace("bonne tolérance", "bon rapport tolérance/efficacité")
            adapted = adapted.replace("bien tolérée", "bien tolérée avec efficacité démontrée")
            adapted = adapted.replace("formule bien tolérée", "formule avec bon ROI (résultats/observance)")
            adapted = adapted.replace("efficace", "efficace et rentable")
            adapted = adapted.replace("le rapport usage/résultat tend à être favorable", 
                                     "le rapport efficacité/coût est démontré")
            adapted = adapted.replace("ça marche", "c'est rentable cliniquement")
            adapted = adapted.replace("profils patients", "profils patients ciblés avec ROI optimisé")
            adapted = adapted.replace("solution adaptée", "solution pertinente au meilleur rapport qualité")
            
            # Ajouter vocabulaire contrôle
            if "ciblage" not in adapted and stage == "argumentation":
                adapted = adapted.replace(
                    "pour ce profil",
                    "spécifiquement pour ce profil ciblé"
                )
        elif language == "EN":
            adapted = adapted.replace("can be relevant", "is relevant on targeted profiles")
            adapted = adapted.replace("targeted action", "targeted and measurable action")
            adapted = adapted.replace("good tolerability", "good tolerability/efficacy ratio")
            adapted = adapted.replace("works", "works with demonstrated ROI")
            adapted = adapted.replace("value-in-use", "efficacy-to-cost ratio")
        elif language == "AR":
            adapted = adapted.replace("قد يكون مناسباً", "مناسب على ملفات شخصية محددة")
            adapted = adapted.replace("تحمل جيد", "نسبة تحمل/فعالية جيدة")
            adapted = adapted.replace("فعال", "فعال وموثق بالنتائج")
    
    # ════════════════════════════════════════════════════════════════
    # 🔴 PROMOUVANT — Innovation, référence, leader
    # ════════════════════════════════════════════════════════════════
    elif style == "Promouvant":
        if language == "FR":
            adapted = adapted.replace("peut être pertinent", "s'inscrit comme une solution de référence")
            adapted = adapted.replace("action ciblée", "action innovante et de premier plan")
            adapted = adapted.replace("bonne tolérance", "profil de leader en tolérance")
            adapted = adapted.replace("bien tolérée", "bien tolérée comme les meilleures solutions")
            adapted = adapted.replace("formule bien tolérée", "formule innovante et référencée")
            adapted = adapted.replace("efficace", "efficace comme les innovations du secteur")
            adapted = adapted.replace("le rapport usage/résultat", "une solution qui positionnera votre pratique")
            adapted = adapted.replace("ça marche", "c'est une innovation reconnue")
            adapted = adapted.replace("profils patients", "profils patients qui valorisent votre offre")
            adapted = adapted.replace("solution adaptée", "solution de référence dans votre champ")
            
            # Ajouter vocabulaire innovation
            if "innovation" not in adapted and "référence" not in adapted and stage == "argumentation":
                adapted = adapted.replace(
                    "peut être pertinent en support",
                    "s'inscrit comme une solution de référence en support innovant"
                )
        elif language == "EN":
            adapted = adapted.replace("can be relevant", "is a benchmark solution")
            adapted = adapted.replace("targeted action", "innovative, leading-edge action")
            adapted = adapted.replace("good tolerability", "leader in tolerability profile")
            adapted = adapted.replace("works", "is a recognized innovation")
            adapted = adapted.replace("value-in-use", "solution that positions your practice as leader")
        elif language == "AR":
            adapted = adapted.replace("قد يكون مناسباً", "حل مرجعي")
            adapted = adapted.replace("تحمل جيد", "ملف تحمل رائد")
            adapted = adapted.replace("فعال", "ابتكار معترف به")
    
    return adapted


# ========================
# Fonctions de détection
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

def _localize_need(need: str, language: str) -> str:
    if not need:
        return {
            "FR": "un besoin de santé",
            "EN": "a health need",
            "AR": "احتياج صحي",
        }.get(language, "un besoin de santé")

    if language == "FR":
        return need

    need_map_en = {
        "toux sèche": "dry cough",
        "toux grasse": "wet cough",
        "toux": "cough",
        "carence en fer": "iron deficiency",
        "fatigue": "fatigue",
        "fatigue chronique": "chronic fatigue",
        "stress": "stress",
        "stress chronique": "chronic stress",
        "immunité": "immunity",
        "troubles du sommeil": "sleep disorders",
        "douleurs articulaires": "joint pain",
    }
    need_map_ar = {
        "toux sèche": "سعال جاف",
        "toux grasse": "سعال رطب",
        "toux": "سعال",
        "carence en fer": "نقص الحديد",
        "fatigue": "إرهاق",
        "fatigue chronique": "إرهاق مزمن",
        "stress": "توتر",
        "stress chronique": "توتر مزمن",
        "immunité": "المناعة",
        "troubles du sommeil": "اضطرابات النوم",
        "douleurs articulaires": "آلام المفاصل",
    }
    if language == "EN":
        return need_map_en.get(need, need)
    if language == "AR":
        return need_map_ar.get(need, need)
    return need


def get_patient_segment_label(profile: dict, language: str = "FR") -> str:
    seg      = profile.get("patient_segment")
    if seg:
        segment = seg
    else:
        is_adult = profile.get("patient_is_adult", False)
        age      = profile.get("patient_age")
        need     = profile.get("detected_need", "")
        if age and str(age).isdigit():
            segment = f"{'adultes' if is_adult else 'enfants'} de {age} ans"
        elif is_adult:
            if "stress"  in need:
                segment = "adultes en surcharge professionnelle"
            elif "fatigue" in need:
                segment = "adultes présentant une fatigue fonctionnelle"
            elif "toux"    in need:
                segment = "adultes présentant des symptômes respiratoires"
            else:
                segment = "patients adultes"
        else:
            segment = "profil pédiatrique"

    if language == "EN":
        en_map = {
            "adultes en surcharge professionnelle": "adults under heavy workload",
            "adultes présentant une fatigue fonctionnelle": "adults with functional fatigue",
            "adultes présentant des symptômes respiratoires": "adults with respiratory symptoms",
            "patients adultes": "adult patients",
            "profil pédiatrique": "pediatric profile",
            "patients seniors": "senior patients",
            "patients sportifs": "athletic patients",
            "enfants": "children",
            "femmes en post-partum": "postpartum women",
            "adultes en situation de stress chronique": "adults with chronic stress",
        }
        if segment in en_map:
            return en_map[segment]
        segment = re.sub(r"adultes de (\d{1,3}) ans", r"adults aged \1", segment)
        segment = re.sub(r"enfants de (\d{1,3}) ans", r"children aged \1", segment)
        return segment

    if language == "AR":
        ar_map = {
            "adultes en surcharge professionnelle": "بالغون تحت ضغط مهني مرتفع",
            "adultes présentant une fatigue fonctionnelle": "بالغون يعانون من إرهاق وظيفي",
            "adultes présentant des symptômes respiratoires": "بالغون لديهم أعراض تنفسية",
            "patients adultes": "مرضى بالغون",
            "profil pédiatrique": "حالة أطفال",
            "patients seniors": "مرضى كبار السن",
            "patients sportifs": "مرضى رياضيون",
            "enfants": "أطفال",
            "femmes en post-partum": "نساء بعد الولادة",
            "adultes en situation de stress chronique": "بالغون في حالة توتر مزمن",
        }
        if segment in ar_map:
            return ar_map[segment]
        segment = re.sub(r"adultes de (\d{1,3}) ans", r"بالغون بعمر \1", segment)
        segment = re.sub(r"enfants de (\d{1,3}) ans", r"أطفال بعمر \1", segment)
        return segment

    return segment


# ========================
# Templates fallback (uniquement si LLM indisponible)
# ========================

def build_argumentation_template(profile: dict, product_info: dict) -> str:
    """
    ✅ STRUCTURE OFFICIELLE RESPECTÉE : Besoin → Avantages → Preuve → Usage
    
    1. BESOIN : Ce que le médecin cherche / problème patient
    2. AVANTAGES : Ce que le produit apporte  
    3. PREUVE : Justification crédible (formule conçue, positionnement établi, composition, usage connu)
    4. USAGE : Comment utiliser concrètement (posologie, timing, pratique)
    """
    language = profile.get("language", "FR")
    need    = _localize_need(profile.get("detected_need"), language)
    segment = get_patient_segment_label(profile, language)
    
    # ✅ Récupérer les informations du produit
    if language == "EN":
        product = product_info.get("product", "our VITAL product") if product_info else "our VITAL product"
        bene    = product_info.get("benefices", "targeted action and good tolerance") if product_info else "targeted action"
        proof   = product_info.get("proof", "formulated for this profile") if product_info else "formulated for this profile"
        pos     = product_info.get("posologie", "one daily intake during meals for optimal adherence") if product_info else "one daily intake"
    elif language == "AR":
        product = product_info.get("product", "منتجاتنا من VITAL") if product_info else "منتجاتنا من VITAL"
        bene    = product_info.get("benefices", "تأثير مستهدف وتحمل جيد") if product_info else "تأثير مستهدف"
        proof   = product_info.get("proof", "صيغة مصممة لهذا الملف") if product_info else "صيغة مصممة لهذا الملف"
        pos     = product_info.get("posologie", "تناول يومي واحد مع الوجبات") if product_info else "سهل الاستخدام"
    else:
        product = product_info.get("product", "notre gamme VITAL") if product_info else "notre gamme VITAL"
        bene    = product_info.get("benefices", "action ciblée et bonne tolérance") if product_info else "action ciblée"
        proof   = product_info.get("proof", "formule conçue pour ce profil") if product_info else "formule conçue pour ce profil"
        pos     = product_info.get("posologie", "une prise quotidienne au cours du repas favorise une meilleure observance") if product_info else "une prise quotidienne"
    
    # ✅ STRUCTURE : Besoin → Avantages → Preuve → Usage
    if language == "EN":
        return (
            f"For your {segment} presenting {need}, {product} can be relevant as supportive care. "  # BESOIN
            f"First benefit: {bene}. "  # AVANTAGES
            f"Second benefit: excellent tolerability. "
            f"The {proof}, ensuring both efficacy and safety for this profile. "  # PREUVE
            f"In practice: {pos}. "  # USAGE
            f"Does this match what you see in daily practice?"
        )
    elif language == "AR":
        return (
            f"بالنسبة لمرضاك من فئة {segment} الذين لديهم {need}، يمكن أن يكون {product} داعماً مناسباً. "  # BESOIN
            f"الميزة الأولى: {bene}. "  # AVANTAGES
            f"الميزة الثانية: تحمل ممتاز. "
            f"المنتج {proof}، مما يضمن الفعالية والأمان لهذا الملف. "  # PREUVE
            f"عملياً: {pos}. "  # USAGE
            f"هل هذا يتوافق مع ما تلاحظينه في الممارسة؟"
        )
    else:
        return (
            f"Sur vos {segment} présentant {need}, {product} peut être pertinent en support. "  # BESOIN
            f"Premier avantage : {bene}. "  # AVANTAGES
            f"Deuxième avantage : excellent profil de tolérance. "
            f"La {proof}, assurant efficacité et sécurité pour ce profil. "  # PREUVE
            f"En pratique : {pos}. "  # USAGE
            f"Est-ce que ça correspond à ce que vous rencontrez ?"
        )

def build_acrv_template(objection_type: str, profile: dict, product_info: dict) -> str:
    """
    ✅ NOUVELLE VERSION — ACRV STRICTE (4 étapes obligatoires) :
    1. Accueillir (A)    : "Je comprends..."
    2. Clarifier (C)     : Poser des questions / reformuler
    3. Répondre (R)      : Proposer une solution
    4. Valider (V)       : "Est-ce que ça répond à votre point ?" ⭐ OBLIGATOIRE
    """
    language = profile.get("language", "FR")
    # ✅ CORRECTION: Use language-appropriate default product name
    if language == "EN":
        product = product_info.get("product", "this product") if product_info else "this product"
    elif language == "AR":
        product = product_info.get("product", "هذا المنتج") if product_info else "هذا المنتج"
    else:
        product = product_info.get("product", "ce produit") if product_info else "ce produit"
    
    segment = get_patient_segment_label(profile, language)
    
    # ✅ TEMPLATES FRANÇAIS (avec ACRV strict + validation finale)
    templates_fr = {
        "price": (
            f"Je comprends, le coût est un point de vigilance légitime. "  # A: Accueillir
            f"Sur quels profils cela représente-t-il le frein principal — "  # C: Clarifier
            f"tous vos patients, ou uniquement certains segments ? "
            f"Pour {segment} avec un besoin documenté, le rapport usage/résultat tend à être favorable. "  # R: Répondre
            f"Un test sur 2 à 3 patients permettrait de le vérifier concrètement. "
            f"Est-ce que ça répond à votre point ?"  # V: Valider ⭐
        ),
        "doubt": (
            f"Je comprends votre prudence. "  # A: Accueillir
            f"Sur quels critères précis auriez-vous besoin de plus d'éléments ? "  # C: Clarifier
            f"{product} est positionné en support sur un besoin fonctionnel spécifique, "  # R: Répondre
            f"avec une formule bien tolérée et une efficacité documentée. "
            f"Est-ce que ça répond à votre point ?"  # V: Valider ⭐
        ),
        "tolerance": (
            f"Je comprends votre attention prioritaire sur la tolérance. "  # A: Accueillir
            f"Avez-vous eu des retours spécifiques problématiques sur ce profil patient ? "  # C: Clarifier
            f"La formule de {product} est conçue spécifiquement pour minimiser les effets digestifs "  # R: Répondre
            f"tout en maximisant l'efficacité thérapeutique. Nous avons des données de tolérance robustes. "
            f"Est-ce que ça répond à votre point ?"  # V: Valider ⭐
        ),
        "habit": (
            f"Je comprends, vous avez un protocole en place et établi. "  # A: Accueillir
            f"Sur quel profil patient spécifique êtes-vous le moins satisfait actuellement ? "  # C: Clarifier
            f"{product} pourrait être pertinent en test complémentaire sur ce profil spécifique, "  # R: Répondre
            f"sans déranger votre protocole existant. "
            f"Ça vous semble faisable d'en tester sur ce segment précis ?"  # V: Valider ⭐
        ),
        "time": (
            f"Je comprends, le temps est précieux. "  # A: Accueillir
            f"Quel timing vous convient — maintenant ou à votre prochaine consultation ? "  # C: Clarifier
            f"Sur {segment}, le bénéfice principal de {product} est une prise simple avec excellente tolérance. "  # R: Répondre
            f"Je vous laisse une fiche-produit synthétique et repasserai pour votre retour. "
            f"Ça vous convient ?"  # V: Valider ⭐
        ),
        "efficacy": (
            f"Je comprends que vous vouliez des preuves solides. "  # A: Accueillir
            f"Quel type de données vous serait le plus pertinent — études cliniques, retours terrain, données CRM ? "  # C: Clarifier
            f"{product} bénéficie d'une efficacité documentée sur {segment}. "  # R: Répondre
            f"Un test-terrain sur 2 à 3 patients vous permettrait de valider sur votre propre expérience. "
            f"Est-ce que ça répond à votre point ?"  # V: Valider ⭐
        ),
        "safety": (
            f"Je comprends que la sécurité est votre priorité absolue. "  # A: Accueillir
            f"Avez-vous des contre-indications spécifiques pour ce profil, ou c'est une vigilance générale ? "  # C: Clarifier
            f"{product} est formulé pour une sécurité maximale, avec profil adverse minimal documenté. "  # R: Répondre
            f"Nous pouvons commencer sur 1 patient en pilote pour vous rassurer. "
            f"Est-ce que ça répond à votre point ?"  # V: Valider ⭐
        ),
    }
    
    # ✅ TEMPLATES ANGLAIS (ACRV strict)
    templates_en = {
        "price": (
            f"I understand, cost is a legitimate concern. "  # A: Welcome
            f"On which specific profiles does this represent the main barrier — all or just certain segments? "  # C: Clarify
            f"For {segment} with a documented need, the value-in-use tends to be favorable. "  # R: Respond
            f"A trial on 2 to 3 patients could validate this concretely. "
            f"Does this answer your point?"  # V: Validate ⭐
        ),
        "doubt": (
            f"I understand your caution. "  # A: Welcome
            f"On which specific criteria would you need more clarity? "  # C: Clarify
            f"{product} is positioned as support for a specific functional need, "  # R: Respond
            f"with a well-tolerated formula and documented efficacy. "
            f"Does this answer your point?"  # V: Validate ⭐
        ),
        "tolerance": (
            f"I understand tolerability is your priority. "  # A: Welcome
            f"Have you had specific problematic feedback on this patient profile? "  # C: Clarify
            f"{product} is specifically designed to minimize gastrointestinal side effects "  # R: Respond
            f"while maximizing therapeutic effectiveness. We have robust tolerability data. "
            f"Does this answer your point?"  # V: Validate ⭐
        ),
        "habit": (
            f"I understand you have an established protocol. "  # A: Welcome
            f"On which patient profile are you currently least satisfied? "  # C: Clarify
            f"{product} could be relevant as a complementary test on that specific profile, "  # R: Respond
            f"without disrupting your existing protocol. "
            f"Would testing this on that specific segment be feasible?"  # V: Validate ⭐
        ),
        "time": (
            f"I understand time is precious. "  # A: Welcome
            f"What timing works best for you — now or at your next consultation? "  # C: Clarify
            f"For {segment}, the key benefit of {product} is simple intake with excellent tolerability. "  # R: Respond
            f"I'll leave you a concise product sheet and come back for your feedback. "
            f"Does that work?"  # V: Validate ⭐
        ),
        "efficacy": (
            f"I understand you need solid proof. "  # A: Welcome
            f"What data format would be most relevant — clinical studies, field feedback, CRM data? "  # C: Clarify
            f"{product} has documented efficacy on {segment}. "  # R: Respond
            f"A field trial on 2 to 3 patients would let you validate on your own experience. "
            f"Does this answer your point?"  # V: Validate ⭐
        ),
        "safety": (
            f"I understand safety is your absolute priority. "  # A: Welcome
            f"Are there specific contraindications for this profile, or is this a general precaution? "  # C: Clarify
            f"{product} is formulated for maximum safety, with minimal documented adverse profile. "  # R: Respond
            f"We can start with 1 pilot patient to reassure you. "
            f"Does this answer your point?"  # V: Validate ⭐
        ),
    }
    
    # ✅ TEMPLATES ARABE (ACRV strict)
    templates_ar = {
        "price": (
            f"أفهم، التكلفة هي قلق مشروع. "  # A: الترحيب
            f"على أي الملفات الشخصية المحددة هذا يمثل الحاجز الرئيسي؟ "  # C: التوضيح
            f"بالنسبة لـ {segment} مع احتياج موثق، تميل القيمة المستخدمة إلى أن تكون إيجابية. "  # R: الاستجابة
            f"اختبار على مريضين إلى ثلاثة مرضى يمكنه التحقق من ذلك بشكل ملموس. "
            f"هل هذا يجيب على نقطتك؟"  # V: التحقق ⭐
        ),
        "doubt": (
            f"أفهم حذرك. "  # A: الترحيب
            f"على أي معايير محددة تحتاج إلى مزيد من الوضوح؟ "  # C: التوضيح
            f"{product} يتم وضعه كدعم لاحتياج وظيفي محدد، "  # R: الاستجابة
            f"مع صيغة جيدة التحمل وفعالية موثقة. "
            f"هل هذا يجيب على نقطتك؟"  # V: التحقق ⭐
        ),
        "tolerance": (
            f"أفهم أن تحمل الدواء هو أولويتك. "  # A: الترحيب
            f"هل حصلت على ملاحظات محددة إشكالية على هذا الملف الشخصي؟ "  # C: التوضيح
            f"{product} تم تصميمه خصيصاً لتقليل الآثار الجانبية المعدية "  # R: الاستجابة
            f"مع تعظيم الفعالية العلاجية. لدينا بيانات موثوقة للتحمل. "
            f"هل هذا يجيب على نقطتك؟"  # V: التحقق ⭐
        ),
        "habit": (
            f"أفهم أن لديك بروتوكول مثبت. "  # A: الترحيب
            f"على أي ملف شخصي للمريض أنت الأقل رضا حالياً؟ "  # C: التوضيح
            f"{product} يمكن أن يكون ذا صلة كاختبار تكميلي على هذا الملف المحدد، "  # R: الاستجابة
            f"دون الإخلال ببروتوكولك الحالي. "
            f"هل من الممكن اختبار هذا على هذا القطاع المحدد؟"  # V: التحقق ⭐
        ),
        "time": (
            f"أفهم أن الوقت ثمين. "  # A: الترحيب
            f"ما التوقيت الأفضل لك — الآن أم في استشارتك القادمة؟ "  # C: التوضيح
            f"بالنسبة لـ {segment}، الفائدة الرئيسية لـ {product} هي الاستخدام البسيط مع قابلية عالية للتحمل. "  # R: الاستجابة
            f"سأترك لك ورقة منتج موجزة وسأعود للحصول على ملاحظاتك. "
            f"هل هذا يناسبك؟"  # V: التحقق ⭐
        ),
        "efficacy": (
            f"أفهم أنك تحتاج إلى إثبات قوي. "  # A: الترحيب
            f"ما صيغة البيانات الأكثر صلة — الدراسات السريرية أو ملاحظات الميدان أو بيانات CRM؟ "  # C: التوضيح
            f"{product} لديها فعالية موثقة على {segment}. "  # R: الاستجابة
            f"اختبار ميداني على مريضين إلى ثلاثة سيسمح لك بالتحقق من خبرتك الخاصة. "
            f"هل هذا يجيب على نقطتك؟"  # V: التحقق ⭐
        ),
        "safety": (
            f"أفهم أن السلامة هي أولويتك المطلقة. "  # A: الترحيب
            f"هل هناك موانع محددة لهذا الملف الشخصي أو هذا احتياط عام؟ "  # C: التوضيح
            f"{product} تم تصميمه لأقصى سلامة، مع الحد الأدنى من الآثار الجانبية الموثقة. "  # R: الاستجابة
            f"يمكننا البدء مع مريض واحد للتجربة لطمأنتك. "
            f"هل هذا يجيب على نقطتك؟"  # V: التحقق ⭐
        ),
    }
    
    # ✅ Retourner le template approprié
    if language == "AR":
        return templates_ar.get(objection_type, templates_ar["doubt"])
    elif language == "EN":
        return templates_en.get(objection_type, templates_en["doubt"])
    else:  # FR par défaut
        return templates_fr.get(objection_type, templates_fr["doubt"])


def validate_acrv_objection(response: str, objection_type: str, language: str = "FR") -> dict:
    """
    ✅ VALIDATION STRICTE ACRV — Analyse une réponse pour s'assurer qu'elle respecte les 4 étapes :
    1. Accueillir (A)    : Reconnaître le point du médecin
    2. Clarifier (C)     : Poser des questions / reformuler pour bien comprendre
    3. Répondre (R)      : Proposer une solution concrète
    4. Valider (V)       : Vérifier l'acceptation avec "Est-ce que ça répond..." ⭐
    
    Retourne un dictionnaire avec :
    - "valid": bool
    - "acrv_steps": dict with each step's status
    - "missing_validation": bool
    - "score": float (0-1)
    - "recommendation": str
    """
    response_lower = response.lower()
    
    # Mots-clés pour chaque étape
    accueillir_keywords = {
        "FR": ["comprends", "comprend", "entends", "comprendre", "je sais", "c'est", "vrai", "légitime", "normal", "logique"],
        "EN": ["understand", "understand", "i see", "makes sense", "i get it", "valid", "legitimate", "normal"],
        "AR": ["أفهم", "أفهمك", "صحيح", "مشروع", "منطقي", "طبيعي", "صحيح"],
    }
    
    clarifier_keywords = {
        "FR": ["sur quels", "pouvez-vous", "avez-vous", "quel", "quels", "comment", "quoi", "précis", "spécif"],
        "EN": ["which", "what", "how", "could you", "have you", "specific", "specific"],
        "AR": ["أي", "ما", "كيف", "هل", "محدد", "مخصص"],
    }
    
    repondre_keywords = {
        "FR": ["peut être", "pourrait", "est", "solution", "test", "essayer", "données", "formule", "profil", "efficac", "formul"],
        "EN": ["can be", "could", "is", "solution", "test", "try", "data", "formula", "profile", "efficacy"],
        "AR": ["يمكن", "حل", "اختبار", "بيانات", "صيغة", "ملف", "فعالية"],
    }
    
    valider_keywords = {
        "FR": ["est-ce que", "vous convient", "faisable", "vous semble", "d'accord", "?", "répon", "point", "concern"],
        "EN": ["does this", "does that", "would that", "would this", "agree", "?", "answer", "point", "concern"],
        "AR": ["هل", "يناسب", "ممكن", "يجيب", "نقط", "؟"],
    }
    
    # Déterminer la langue à utiliser pour les keywords
    lang_code = "EN" if language == "EN" else ("AR" if language == "AR" else "FR")
    
    # Évaluer chaque étape
    has_accueillir = any(kw in response_lower for kw in accueillir_keywords[lang_code])
    has_clarifier = any(kw in response_lower for kw in clarifier_keywords[lang_code])
    has_repondre = any(kw in response_lower for kw in repondre_keywords[lang_code])
    has_valider = any(kw in response_lower for kw in valider_keywords[lang_code])
    
    # La validation est OBLIGATOIRE
    # Vérifier spécifiquement la présence de la question de validation
    validation_questions = {
        "FR": ["est-ce que ça répond", "est-ce que ça", "ça vous", "ça vous convient", "ça vous semble"],
        "EN": ["does this answer", "does that answer", "would that work", "does that work"],
        "AR": ["هل هذا يجيب", "هل يناسب", "هل هذا يناسب"],
    }
    
    has_explicit_validation = any(vq in response_lower for vq in validation_questions[lang_code])
    
    acrv_steps = {
        "Accueillir": has_accueillir,
        "Clarifier": has_clarifier,
        "Répondre": has_repondre,
        "Valider": has_valider,
        "Validation_explicite": has_explicit_validation,
    }
    
    steps_completed = sum([has_accueillir, has_clarifier, has_repondre, has_valider])
    score = steps_completed / 4.0
    
    # La réponse est valide SI toutes les 4 étapes sont présentes
    is_valid = all([has_accueillir, has_clarifier, has_repondre, has_explicit_validation])
    
    # Générer une recommandation
    missing_steps = []
    if not has_accueillir:
        missing_steps.append("Accueillir" if language != "EN" else "Welcome")
    if not has_clarifier:
        missing_steps.append("Clarifier" if language != "EN" else "Clarify")
    if not has_repondre:
        missing_steps.append("Répondre" if language != "EN" else "Respond")
    if not has_explicit_validation:
        missing_steps.append("Validation explicite" if language != "EN" else "Explicit Validation")
    
    recommendation = ""
    if missing_steps:
        if language == "EN":
            recommendation = f"❌ ACRV incomplete. Missing: {', '.join(missing_steps)}. Always add: 'Does this answer your point?'"
        elif language == "AR":
            recommendation = f"❌ ACRV غير مكتمل. ناقص: {', '.join(missing_steps)}. أضف دائماً: 'هل هذا يجيب على نقطتك؟'"
        else:
            recommendation = f"❌ ACRV incomplet. Manque : {', '.join(missing_steps)}. Ajouter toujours : 'Est-ce que ça répond à votre point ?'"
    else:
        if language == "EN":
            recommendation = "✅ ACRV validated! All 4 steps present with explicit validation."
        elif language == "AR":
            recommendation = "✅ ACRV مصرح! جميع 4 خطوات موجودة مع التحقق الصريح."
        else:
            recommendation = "✅ ACRV validé ! Les 4 étapes sont présentes avec validation explicite."
    
    return {
        "valid": is_valid,
        "acrv_steps": acrv_steps,
        "steps_completed": steps_completed,
        "missing_validation": not has_explicit_validation,
        "score": round(score, 2),
        "recommendation": recommendation,
    }

def build_conclusion_template(profile: dict, product_info: dict) -> str:
    language = profile.get("language", "FR")
    need    = _localize_need(profile.get("detected_need"), language)
    segment = get_patient_segment_label(profile, language)
    # ✅ CORRECTION: Use language-appropriate default product name
    if language == "EN":
        product = product_info.get("product", "this product") if product_info else "this product"
    elif language == "AR":
        product = product_info.get("product", "هذا المنتج") if product_info else "هذا المنتج"
    else:
        product = product_info.get("product", "notre solution") if product_info else "notre solution"
    
    if language == "EN":
        return (
            f"To summarize: for your {segment} presenting {need}, {product} can be relevant as supportive care "
            f"with simple intake that supports adherence. "
            f"Would you agree to test it on 2 to 3 matching patients? "
            f"I can come back in two weeks for your feedback."
        )
    if language == "AR":
        return (
            f"باختصار: لدى مرضاك من فئة {segment} الذين لديهم {need}، يمكن أن يكون {product} داعماً مناسباً "
            f"مع استخدام بسيط يساعد على الالتزام. "
            f"هل توافقين على تجربته لدى 2 إلى 3 مرضى مناسبين؟ "
            f"أعود خلال أسبوعين لأخذ ملاحظاتك."
        )
    return (
        f"Pour récapituler : sur vos {segment} présentant {need}, {product} peut être pertinent en support "
        f"avec une prise simple qui favorise l'observance. "
        f"Seriez-vous d'accord pour le tester sur 2 à 3 patients correspondant à ce profil ? "
        f"Je repasse pour votre retour."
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
    groq_available: bool   = False,
    api_key: str           = None,
) -> tuple:
    """Priorité : LLM Groq → training → templates. Templates = fallback uniquement."""
    language = profile.get("language", "FR")
    print(f"🌍 LANGUE DÉTECTÉE: {language}")

    def clean_french_from_english(text: str) -> str:
        if language != "EN":
            return text
        replacements = {
            r'\baction naturelle\b': 'natural relaxing action',
            r'\bnaturelle\b': 'natural',
            r'\befficacité\b': 'effectiveness',
            r'\bbien tolérée\b': 'well-tolerated',
            r'\bformule bien tolérée\b': 'well-tolerated formula',
            r'\baction relaxante\b': 'relaxing action',
            r'\bgestion du stress\b': 'stress management',
            r'\bbien-être\b': 'well-being',
            r'\btolérance\b': 'tolerance',
            r'\bobservance\b': 'adherence',
            r'\bsoutien\b': 'support',
        }
        result = text
        for pattern, replacement in replacements.items():
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
        return result

    def clean_english_from_arabic(text: str) -> str:
        if language != "AR":
            return text
        replacements = {
            r'\bstress\b': 'الإجهاد',
            r'\bfatigue\b': 'الإرهاق',
            r'\bcost concern\b': 'قلق التكلفة',
            r'\black of proof\b': 'نقص الأدلة',
            r'\befficacy\b': 'الفعالية',
            r'\beffectiveness\b': 'الفعالية',
            r'\bproof\b': 'إثبات',
            r'\bevidence\b': 'دليل',
            r'\bdata\b': 'بيانات',
            r'\bproduct\b': 'المنتج',
            r'\bpatient\b': 'مريض',
            r'\bsupport\b': 'دعم',
            r'\btolerance\b': 'تحمل',
            r'\badherence\b': 'الامتثال',
            r'\bfor\b': '',
            r'\bconcern\b': 'قلق',
            r'\bclarification\b': 'توضيح',
            r'\bquestion\b': 'سؤال',
            r'\boverall\b': '',
            r'\bprofile\b': 'الملف الشخصي',
            r'\bformula\b': 'الصيغة',
            r'\badults?\b': 'البالغون',
            r'\bchronic\b': 'المزمن',
            r'\bnatural\b': 'طبيعي',
            r'\baction\b': 'تأثير',
            r'\brelaxing\b': 'مريح',
            r'\bwell-tolerated\b': 'جيد التحمل',
            r'\bmanagement\b': 'إدارة',
            r'\bpractice\b': 'العملية',
            r'\blong-term\b': 'طويل الأجل',
            r'\blong term\b': 'طويل الأجل',
            r'\buse\b': 'استخدام',
            r'\btest\b': 'اختبار',
            r'\bfeedback\b': 'ملاحظات',
            r'\bweek\b': 'أسبوع',
            r'\bweeks\b': 'أسابيع',
            r'\bfollow[- ]?up\b': 'متابعة',
            r'\bexperience\b': 'تجربة',
            r'\b\[اسم المنتج\]\b': 'Oligovit المغنيسيوم',
            r'\bfrom\b': 'من',
            r'\bto\b': 'إلى',
            r'\bwith\b': 'مع',
            r'\bcan\b': 'يمكن',
            r'\bmight\b': 'قد',
            r'\bshould\b': 'يجب',
            r'\bmay\b': 'قد',
            r'\bmain\b': 'رئيسي',
            r'\bkey\b': 'أساسي',
            r'\bimportant\b': 'مهم',
            r'\bneed\b': 'احتياج',
            r'\bsee\b': 'نرى',
            r'\bfeel\b': 'نشعر',
            r'\bfinding\b': 'النتيجة',
            r'\bweekly\b': 'أسبوعي',
            r'\bmonthly\b': 'شهري',
            r'\badded\b': 'إضافي',
            r'\bclinical\b': 'سريري',
            r'\bbenefits\b': 'فوائد',
            r'\breal-world\b': 'الواقعي',
            r'\bpractical\b': 'عملي',
            r'\bpositioning\b': 'التوضيع',
        }
        result = text
        for pattern, replacement in replacements.items():
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
        return result

    def remove_duplicate_sentences_arabic(text: str) -> str:
        if language != "AR":
            return text
        sentences = re.split(r'([؟\.]+)', text)
        seen = set()
        result = []
        for part in sentences:
            if part in ['؟', '.', ''] or part.isspace():
                result.append(part)
            elif part.strip() not in seen:
                seen.add(part.strip())
                result.append(part)
        return ''.join(result).strip()

    # ══════════════════════════════════════════════════════════════════
    # GUARD 1: Hors contexte RAG — stages argumentation/conclusion
    # Exclut "objections" (géré par Guard 4)
    # → CLOSING INTELLIGENT au lieu de safe response froide
    # ══════════════════════════════════════════════════════════════════
    if (query
            and is_meaningful_query(query)
            and not objection_type
            and conversation_stage in AN_HALLUCINATION_ENABLED_STAGES
            and conversation_stage != "objections"
            and SENTENCE_TRANSFORMER_AVAILABLE):
        try:
            rag_docs_for_question = retrieve_rag_documents(query, None, db, k=5)
            if not rag_docs_for_question:
                print(f"  📄 0 documents RAG pour query: {query[:60]}...")
                print(f"  🚨 HORS CONTEXTE DÉTECTÉ → CLOSING INTELLIGENT")
                product_name = profile.get("detected_product")
                closing = get_closing_response(language, product_name, reason="hors_contexte")
                return closing, "closing_hors_contexte"
        except Exception as e:
            print(f"  ⚠️  Erreur check question (avant LLM): {str(e)[:60]}")

    # ══════════════════════════════════════════════════════════════════
    # GUARD 2: Skip LLM si besoin générique (introduction/sondage)
    # ══════════════════════════════════════════════════════════════════
    detected_need = profile.get("detected_need", "")
    is_generic_need = not detected_need or detected_need in [
        "un besoin de santé", "a health need", "احتياج صحي"
    ]
    skip_llm_for_hallucination = (
        conversation_stage in ["sondage", "introduction"] and is_generic_need
    )

    if skip_llm_for_hallucination:
        print(f"  ⚠️  {conversation_stage.upper()} avec besoin générique → template (anti-hallucination)")

    # ══════════════════════════════════════════════════════════════════
    # GUARD 3: Vérification pro-active pertinence — stage argumentation
    # ══════════════════════════════════════════════════════════════════
    if (query
            and is_meaningful_query(query)
            and not objection_type
            and groq_available
            and LLM_ENGINE_AVAILABLE
            and conversation_stage == "argumentation"):
        print(f"  🔍 Vérification pro-active de la pertinence de la question...")
        try:
            if db is not None and SENTENCE_TRANSFORMER_AVAILABLE:
                print(f"  ✅ BD RAG + Sentence Transformers disponibles")
                rag_docs = retrieve_rag_documents(query, None, db, k=5)
                print(f"  📄 {len(rag_docs)} documents RAG récupérés")

                if not rag_docs:
                    print(f"  🚨 HORS CONTEXTE (0 docs) → CLOSING INTELLIGENT")
                    product_name = profile.get("detected_product")
                    closing = get_closing_response(language, product_name, reason="hors_contexte")
                    return closing, "closing_hors_contexte"

                model = get_sentence_model()
                if model is not None:
                    question_embedding = model.encode(query, convert_to_tensor=True)
                    max_similarity = 0.0
                    for doc in rag_docs:
                        if doc and isinstance(doc, str):
                            doc_embedding = model.encode(doc, convert_to_tensor=True)
                            similarity = util.pytorch_cos_sim(
                                question_embedding, doc_embedding
                            ).item()
                            max_similarity = max(max_similarity, similarity)

                    print(f"  📊 Score pertinence: {max_similarity:.3f} (seuil: {ANTI_HALLUCINATION_THRESHOLD})")

                    if max_similarity < ANTI_HALLUCINATION_THRESHOLD:
                        print(f"  🚨 HORS CONTEXTE → CLOSING INTELLIGENT")
                        product_name = profile.get("detected_product")
                        closing = get_closing_response(language, product_name, reason="hors_contexte")
                        return closing, "closing_hors_contexte"
                    else:
                        print(f"  ✅ Question pertinente → appel LLM autorisé")
            else:
                print(f"  ⚠️  BD={db is not None}, ST={SENTENCE_TRANSFORMER_AVAILABLE}")
        except Exception as e:
            print(f"  ⚠️  Erreur vérification pertinence: {str(e)[:80]}")
    else:
        if query:
            print(f"  ℹ️  Check pré-LLM non applicable: groq={groq_available}, llm={LLM_ENGINE_AVAILABLE}, stage={conversation_stage}")

    # ══════════════════════════════════════════════════════════════════
    # GUARD 4: Questions hors contexte au stage OBJECTIONS
    # S'active UNIQUEMENT si pas de vraie objection (objection_type=None)
    # → CLOSING INTELLIGENT si hors contexte médical
    # ══════════════════════════════════════════════════════════════════
    if (query
            and is_meaningful_query(query)
            and conversation_stage == "objections"
            and not objection_type
            and SENTENCE_TRANSFORMER_AVAILABLE
            and db is not None):
        try:
            rag_docs = retrieve_rag_documents(query, None, db, k=5)
            if not rag_docs:
                print(f"  🚫 HORS CONTEXTE objections (0 docs) → CLOSING INTELLIGENT")
                product_name = profile.get("detected_product")
                closing = get_closing_response(language, product_name, reason="hors_contexte")
                return closing, "closing_hors_contexte"

            model = get_sentence_model()
            if model is not None:
                q_emb = model.encode(query, convert_to_tensor=True)
                max_sim = 0.0
                for doc in rag_docs:
                    if doc and isinstance(doc, str):
                        d_emb = model.encode(doc, convert_to_tensor=True)
                        sim = util.pytorch_cos_sim(q_emb, d_emb).item()
                        max_sim = max(max_sim, sim)

                print(f"  📊 Score pertinence objections: {max_sim:.3f} (seuil: {ANTI_HALLUCINATION_THRESHOLD})")

                if max_sim < ANTI_HALLUCINATION_THRESHOLD:
                    print(f"  🚫 HORS CONTEXTE objections (score={max_sim:.3f}) → CLOSING INTELLIGENT")
                    product_name = profile.get("detected_product")
                    closing = get_closing_response(language, product_name, reason="hors_contexte")
                    return closing, "closing_hors_contexte"
                else:
                    print(f"  ✅ Question pertinente objections → appel LLM autorisé")
        except Exception as e:
            print(f"  ⚠️  Erreur guard objections: {str(e)[:60]}")

    # ══════════════════════════════════════════════════════════════════
    # 1. LLM Groq (PRIORITAIRE)
    # ══════════════════════════════════════════════════════════════════
    if groq_available and LLM_ENGINE_AVAILABLE and not skip_llm_for_hallucination:
        print(f"  📨 Appel LLM avec langue: {language}")
        llm_reply = generate_llm_response(
            stage                = conversation_stage,
            profile              = profile,
            product_info         = product_info,
            conversation_history = conversation_history,
            objection_type       = objection_type,
            language             = profile.get("language", "FR"),
            api_key              = api_key,
        )
        if llm_reply:
            llm_reply = clean_french_from_english(llm_reply)
            llm_reply = clean_english_from_arabic(llm_reply)
            llm_reply = remove_duplicate_sentences_arabic(llm_reply)

            style = profile.get("style", "inconnu")
            if style != "inconnu":
                llm_reply = adapt_response_to_style(
                    llm_reply, style, language, conversation_stage
                )

            # ══════════════════════════════════════════════════════════
            # GUARD 5: Validation post-LLM (argumentation/conclusion)
            # Exclut "objections" — les vraies objections ne matchent
            # pas sémantiquement les docs produits, c'est normal
            # ══════════════════════════════════════════════════════════
            if (conversation_stage in AN_HALLUCINATION_ENABLED_STAGES
                    and conversation_stage != "objections"
                    and SENTENCE_TRANSFORMER_AVAILABLE):
                try:
                    rag_query = query or profile.get("detected_need", "")
                    if is_meaningful_query(rag_query):
                        rag_docs = retrieve_rag_documents(rag_query, None, db, k=5)

                        if not rag_docs:
                            print(f"  🚫 HALLUCINATION POST-LLM: 0 docs RAG → CLOSING")
                            product_name = profile.get("detected_product")
                            closing = get_closing_response(
                                language, product_name, reason="hors_contexte"
                            )
                            return closing, "closing_hors_contexte"

                        is_valid, similarity_score = validate_response_with_rag(
                            llm_reply, rag_docs, rag_query
                        )
                        if not is_valid:
                            print(f"  🚫 HALLUCINATION POST-LLM (score={similarity_score:.3f}) → CLOSING")
                            product_name = profile.get("detected_product")
                            closing = get_closing_response(
                                language, product_name, reason="hors_contexte"
                            )
                            return closing, "closing_hors_contexte"
                except Exception as e:
                    print(f"  ⚠️  Erreur validation anti-hallucination: {str(e)[:80]}")

            return llm_reply, "llm"
        print("  ⚠️  LLM réponse vide — fallback template")

    # ══════════════════════════════════════════════════════════════════
    # 2. Training dataset
    # ══════════════════════════════════════════════════════════════════
    if query and conversation_stage in ["argumentation", "sondage"] and language == "FR":
        training_reply = get_training_response(query)
        if training_reply:
            return training_reply, "training"

    # ══════════════════════════════════════════════════════════════════
    # 3. Templates terrain (fallback final)
    # ══════════════════════════════════════════════════════════════════
    need    = _localize_need(profile.get("detected_need"), language)
    segment = get_patient_segment_label(profile, language)

    if conversation_stage == "introduction":
        if language == "EN":
            reply = (
                f"Hello Doctor, AVA for VITAL LABORATORY. I'll be very brief. "
                f"I'd like to share a practical point about {need}. "
                f"Is this a good time?"
            )
        elif language == "AR":
            reply = (
                f"مرحباً دكتورة، أنا AVA من VITAL LABORATOIRE. سأكون مختصرة جداً. "
                f"أود مشاركة نقطة عملية حول {need}. "
                f"هل هذا وقت مناسب؟"
            )
        else:
            reply = (
                f"Bonjour Docteur, AVA pour VITAL LABORATOIRE. Je serai très brève. "
                f"Je souhaitais vous partager un point pratique sur {need}. "
                f"Est-ce le bon moment ?"
            )

    elif conversation_stage == "sondage":
        if language == "EN":
            reply = (
                f"In your practice, among patients presenting {need}, "
                f"which profile is the most frequent: age, context, clinical situation?"
            )
        elif language == "AR":
            reply = (
                f"في ممارستك، لدى المرضى الذين لديهم {need}، "
                f"ما هو النمط الأكثر شيوعاً: العمر، السياق، والحالة السريرية؟"
            )
        else:
            reply = (
                f"Dans votre pratique, chez ces patients présentant {need}, "
                f"quel est le profil le plus fréquent — âge, contexte, situation clinique ?"
            )

    elif conversation_stage == "synthese":
        if language == "EN":
            reply = (
                f"So you are seeing {segment} presenting {need}, "
                f"for whom you are looking for an appropriate support. "
                f"Is that the right profile?"
            )
        elif language == "AR":
            reply = (
                f"إذن أنتِ تتابعين مرضى من فئة {segment} لديهم {need}، "
                f"وتبحثين لهم عن دعم مناسب. "
                f"هل هذا هو النمط الصحيح؟"
            )
        else:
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

    elif conversation_stage == "engagement_validated":
        language = profile.get("language", "FR")
        if language == "EN":
            reply = "Great, thank you Doctor. I'll follow up in two weeks for your feedback."
        elif language == "AR":
            reply = "شكراً دكتور، سأتابع معك خلال أسبوعين للحصول على ملاحظاتك."
        else:
            reply = "Parfait Docteur, merci. Je repasserai pour votre retour."

    else:
        reply = "Merci Docteur pour votre temps. Je repasserai pour votre retour d'expérience."

    style = profile.get("style", "inconnu")
    language = profile.get("language", "FR")
    if conversation_stage in ["argumentation", "objections", "conclusion"] and style != "inconnu":
        reply = adapt_response_to_style(reply, style, language, conversation_stage)

    return reply, "template"

# ========================
# Détection de l'étape
# ========================

VALIDATION_WORDS = ["oui", "d'accord", "ok", "exact", "c'est ça", "correct",
                    "effectivement", "tout à fait", "absolument", "allez-y", "pourquoi pas",
                    "نعم", "موافق", "تمام", "صحيح", "حسناً", "بالتأكيد", "حسنا"]

# Dans main_dynamic.py, corrigez detect_conversation_stage :

def detect_conversation_stage(conversation_history: list, current_stage: str, sondage_turn: int) -> str:
    if not conversation_history:
        return "introduction"

    last_user_msg = ""
    for msg in reversed(conversation_history):
        if msg["role"] == "user":
            last_user_msg = msg["content"].lower().strip()
            break

    validation_words = [
        "oui", "d'accord", "ok", "exact", "c'est ça", "correct",
        "effectivement", "tout à fait", "absolument", "allez-y",
        "pourquoi pas", "oui docteur", "bien", "je vous écoute",
        "yes", "okay", "ok", "sounds good", "that is right", "correct", "go ahead", "alright",
        "نعم", "موافق", "تمام", "صحيح", "حسناً", "بالتأكيد", "حسنا", "اتفق"
    ]
    
    if current_stage == "introduction":
        # ✅ FIX: NO objection detection during introduction - only check for agreement
        # Then check for validation/agreement
        if any(w in last_user_msg for w in validation_words):
            return "sondage"

    elif current_stage == "sondage":
        word_count = len(last_user_msg.split())
        # Si le médecin donne des infos cliniques
        # ✅ FIX: Ajouter formes arabes plurielles/grammaticales complètes
        if any(word in last_user_msg for word in [
            # Français
            "patient", "patients", "adulte", "enfant", "fatigue", "stress", "toux", "profil", "an", "ans",
            # Anglais
            "adult", "child", "children", "cough", "immunity", "sleep", "joint", "years", "year",
            # Arabe - Formes COMPLÈTES (singulier, pluriel nom., acc., gén.)
            "مريض", "مرضى", "بالغ", "بالغون", "بالغين", "بالغات",  # adultes (toutes formes)
            "طفل", "أطفال", "سعال", "توتر", "التوتر", "مناعة", "نوم"
        ]):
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
        # ✅ RÈGLE: Si accord → aller directement à CONCLUSION (pas de post_objection)
        if any(w in last_user_msg for w in validation_words):
            return "conclusion"
        # ✅ Nouvelle objection → rester à objections
        objection = detect_objection(last_user_msg)
        if objection["detected"]:
            return "objections"

    elif current_stage == "conclusion":
        # ✅ CORRECTION: Après conclusion, si validation → passage à engagement_validated
        if any(w in last_user_msg for w in validation_words):
            return "engagement_validated"

    return current_stage



# ========================
# Évaluation
# ========================

def evaluate_simulation(conversation_history, profile, engagement_obtained, product_info):
    stages_completed = set()
    acrv_validation_count = 0
    acrv_valid_count = 0
    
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
                # ✅ Compter les validations ACRV
                acrv_validation_count += 1
                # Vérifier si la validation explicite est présente
                if "est-ce que ça répond" in c or "est-ce que ça" in c or "does this answer" in c or "does that" in c:
                    acrv_valid_count += 1
            if "2 à 3 patients" in c or "je repasse" in c or "2 to 3 patients" in c:
                stages_completed.add("conclusion")
            # ✅ Détection engagement_validated
            if ("parfait docteur" in c or "great, thank you" in c or "شكراً دكتور" in c):
                stages_completed.add("engagement_validated")

    structure_score  = len(stages_completed) * 1.5
    engagement_score = 3 if engagement_obtained else 0
    objections_score = min(2, profile.get("objections_handled", 0))
    product_score    = 3 if product_info and product_info.get("found") else 0
    sentiment_bonus  = max(0, profile.get("sentiment_score", 0) * 1.5)
    
    # ✅ BONUS ACRV STRICT : +1 point si 100% des validations sont complètes
    acrv_bonus = 0.5 if acrv_validation_count > 0 and acrv_valid_count == acrv_validation_count else 0
    
    score = min(10, max(0, structure_score + engagement_score + objections_score + product_score + sentiment_bonus + acrv_bonus))

    return {
        "score":               round(score, 1),
        "stages_completed":    list(stages_completed),
        "engagement_obtained": engagement_obtained,
        "objections_handled":  profile.get("objections_handled", 0),
        "product_proposed":    product_info.get("product") if product_info and product_info.get("found") else None,
        "sentiment":           profile.get("sentiment_score", 0),
        "patient_segment":     get_patient_segment_label(profile, profile.get("language", "FR")),
        # ✅ ACRV metrics
        "acrv_validations": acrv_validation_count,
        "acrv_valid": acrv_valid_count,
        "acrv_compliance": round((acrv_valid_count / acrv_validation_count * 100) if acrv_validation_count > 0 else 0, 1),
        "acrv_bonus": acrv_bonus,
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
        "segment_patient":   get_patient_segment_label(profile, profile.get("language", "FR")),
        "produit_propose":   eval_result.get("product_proposed", "non proposé"),
        "objections":        objections,
        "engagement_obtenu": eval_result.get("engagement_obtained", False),
        "score_visite":      eval_result.get("score", 0),
        "etapes_completees": eval_result.get("stages_completed", []),
        # ✅ ACRV compliance
        "acrv_validations":  eval_result.get("acrv_validations", 0),
        "acrv_conformite":   f"{eval_result.get('acrv_compliance', 0):.0f}%" if eval_result.get("acrv_validations", 0) > 0 else "N/A",
        "next_action":       (
            "Repasser pour retour d'expérience"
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
    # ✅ Afficher la conformité ACRV
    if crm['acrv_validations'] > 0:
        acrv_icon = "✅" if crm['acrv_conformite'] == "100%" else "⚠️"
        print(f"   {acrv_icon} Conformité ACRV: {crm['acrv_conformite']} ({crm['acrv_validations']} objections traitées)")
    print(f"   Engagement      : {'✅ OUI' if crm['engagement_obtenu'] else '❌ NON'}")
    print(f"   Score visite    : {crm['score_visite']:.1f}/10")
    print(f"   Étapes OK       : {' → '.join(crm['etapes_completees']) if crm['etapes_completees'] else 'aucune'}")
    print(f"   Next action     : {crm['next_action']}")
    print(f"{'─'*60}\n")


# ========================
# Affichage profil
# ========================

def print_profile(profile: dict, groq_available: bool = False):
    lang          = {"FR": "🇫🇷", "EN": "🇬🇧", "AR": "🇸🇦"}.get(profile.get("language", "FR"), "🇫🇷")
    time_icon     = "⚡" if profile.get("time_pressure") else "🕐"
    style         = profile.get("style", "à détecter")
    
    # ✅ ICÔNES DES STYLES SONCAS
    style_icons   = {
        "Analysant": "🔵",
        "Facilitant": "🟢",
        "Contrôlant": "🟡",
        "Promouvant": "🔴",
    }
    style_icon = style_icons.get(style, "⚪")
    style_display = f"{style_icon} {style}"
    
    sent          = profile.get("sentiment_score", 0)
    sent_icon     = "😊" if sent > 0.2 else ("😐" if sent > -0.2 else "😟")
    llm_tag       = "🤖 LLM actif" if groq_available else "📝 fallback"

    print(f"  ┌─ Médecin: {profile.get('specialty','inconnu'):<18} | Style: {style_display:<20} | {lang} {time_icon} {sent_icon} | {llm_tag}")
    if profile.get("soncas"):
        print(f"  ├─ SONCAS: {', '.join(profile['soncas'])} (motivation clé du médecin)")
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
    groq_api_key = os.getenv("GROQ_API_KEY")
    groq_available = check_groq_available() if LLM_ENGINE_AVAILABLE else False

    print(f"\n{'='*60}")
    print(f"💊 ALIA v2 — Visite Médicale VITAL SA (BO2 terrain)")
    print(f"   🔥 Training : {len(TRAINING_DATA)} exemples | CRM : {len(CRM_DATA)} visites")
    print(f"   🤖 LLM      : {'✅ actif (Groq)' if groq_available else '❌ fallback templates terrain'}")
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

        # 1. DÉTECTION AUTOMATIQUE COMPLÈTE du type médecin
        profile = detect_language(query, profile)
        profile = auto_detect_doctor_type_comprehensive(query, profile)
        profile = enrich_profile_from_specialty(profile)  # ✅ NOUVEAU: Enrichir les infos patient
        profile = detect_time_pressure(query, profile)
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

        # ✅ CRITIQUE: DÉPLACER engagement AVANT stage change (sinon stage aura changé à la détection!)
        # Engagement doit être détecté avant transition pour vérifier le stage actuel
        if conversation_stage == "conclusion" and not engagement_obtained:
            # Check for agreement in all supported languages (FR, EN, AR)
            agreement_words = [
                # French
                "essayer", "test", "d'accord", "ok", "oui", "pourquoi pas", "allez-y",
                # English
                "yes", "agree", "ok", "alright", "sounds good", "let's try", "absolutely", "agreed",
                # Arabic
                "نعم", "موافق", "حسناً", "بالتأكيد", "تمام", "صحيح", "حسنا", "اتفق",
            ]
            if any(w in query.lower() for w in agreement_words):
                engagement_obtained = True
                profile["engagement_count"] = profile.get("engagement_count", 0) + 1
                print(f"  └─ 🎯 Engagement obtenu !")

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

        # 3. Detekt objection BEFORE generating response
        objection      = detect_objection(query)
        objection_type = None
        # ✅ FIX: Objections only during ARGUMENTATION/OBJECTIONS, NOT during SYNTHESE/INTRODUCTION
        if objection["detected"] and conversation_stage in ["argumentation", "objections"]:
            objections_encountered.append(objection["type"])
            objection_type = objection["type"]
            profile["objections_handled"] = profile.get("objections_handled", 0) + 1
            old_stage = conversation_stage
            conversation_stage = "objections"
            print(f"  └─ 🔄 {old_stage.upper()} → OBJECTIONS")

        # 4. RAG produit
        if conversation_stage == "argumentation" and product_info is None:
            need      = profile.get("detected_need", "")
            specialty = profile.get("specialty", "")
            is_adult  = profile.get("patient_is_adult", False)
            language  = profile.get("language", "FR")
            
            # ✅ FIX: Pour l'arabe, utiliser FALLBACK_PRODUCTS au lieu du RAG
            # (RAG dynamique ne fonctionne pas bien avec l'arabe)
            if language == "AR":
                pname, bene = get_fallback_product(need, is_adult)
                product_info = {"found": True, "product": pname, "benefices": bene, "posologie": "selon recommandation"}
            else:
                # Pour FR/EN, essayer le RAG d'abord
                product_info = retrieve_product_dynamic(need, specialty, profile)
                if not (product_info and product_info.get("found")):
                    pname, bene = get_fallback_product(need, is_adult)
                    product_info = {"found": True, "product": pname, "benefices": bene, "posologie": "selon recommandation"}
            
            profile["detected_product"] = product_info["product"]
            print(f"  └─ 🎯 Produit RAG : {product_info['product']}")

        # ✅ 4b. Translate product_info to match language BEFORE sending to LLM
        language = profile.get("language", "FR")
        if language == "EN" and product_info:
            # Translate product name and benefits to English
            product_info_for_llm = dict(product_info)  # Copy to avoid modifying original
            product_info_for_llm["product"] = (product_info["product"]
                .replace("Magnésium", "Magnesium")
                .replace("Oligovit", "Oligovit")
                .replace("Vitamine", "Vitamin")
            )
            product_info_for_llm["benefices"] = (product_info.get("benefices", "")
                .replace("action relaxante", "relaxing action")
                .replace("gestion du stress", "stress management")
                .replace("bien-être", "well-being")
                .replace("tolérance", "tolerance")
                .replace("observance", "adherence")
                .replace("soutien", "support")
                .replace("bonne tolérance", "good tolerance")
                .replace("formule bien tolérée", "well-tolerated formula")
                .replace("facilité de prise", "easy to take")
                .replace("efficacité clinique", "clinical effectiveness")
            )
        else:
            product_info_for_llm = product_info

        # 6. Génération LLM → training → template
        pi_for_reply = product_info_for_llm if conversation_stage in ["argumentation", "objections", "conclusion"] else None
        reply, source = generate_response(
            conversation_history = conversation_history,
            profile              = profile,
            conversation_stage   = conversation_stage,
            product_info         = pi_for_reply,
            doctor_strategy      = doctor_strategy,
            query                = query,
            objection_type       = objection_type,
            groq_available       = groq_available,
            api_key              = groq_api_key,
        )

        # 7. Validation cohérence produit (CORRIGÉ : plus de double phrase)
        if conversation_stage in ["argumentation", "post_objection", "conclusion"] and product_info and product_info.get("product"):
            reply = validate_product_consistency(reply, product_info["product"], conversation_stage)
            # Supprimer le doublon si validate a quand même ajouté un préfixe
            reply = remove_duplicate_product_intro(reply, product_info["product"])

        response_sources.append(source)
        conversation_history.append({"role": "assistant", "content": reply})

        # ✅ CLOSING INTELLIGENT: transition vers conclusion pour permettre l'engagement
        if source in ["closing_hors_contexte", "closing_fin_visite"]:
            if conversation_stage != "conclusion":
                conversation_stage = "conclusion"
                print(f"  └─ 🔄 → CONCLUSION (closing intelligent — attente engagement)")

        # ✅ VALIDATION STRICTE ACRV POUR LES OBJECTIONS
        acrv_validation = None
        if conversation_stage == "objections":
            acrv_validation = validate_acrv_objection(reply, objection_type, profile.get("language", "FR"))
            # ⚠️ IMPORTANT: Afficher le statut ACRV
            print(f"  ⚠️  VALIDATION ACRV : {acrv_validation['recommendation']}")
            print(f"      Étapes validées : {acrv_validation['steps_completed']}/4 | Score : {acrv_validation['score']}")
            if acrv_validation["missing_validation"]:
                print(f"      🔴 PROBLÈME : Validation explicite manquante ! Doit demander : 'Est-ce que ça répond à votre point ?'")

        # 8. Affichage
        stage_icon = {
            "introduction": "👋", "sondage": "🔍", "synthese": "📋",
            "objections":   "⚡", "post_objection": "🔄", "argumentation": "💊", 
            "conclusion": "🎯", "engagement_validated": "✅",
        }.get(conversation_stage, "💬")

        print_profile(profile, groq_available)
        print(f"\n{stage_icon} ALIA [{conversation_stage}] {SOURCE_ICON.get(source,'📝')} : {reply}")
        print("─" * 60)

        # 9. Fin de visite — ✅ CORRIGÉ: vérifier engagement_validated (pas conclusion)
        if conversation_stage == "engagement_validated" and engagement_obtained:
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