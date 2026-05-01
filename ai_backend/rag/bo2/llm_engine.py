# llm_engine.py - Moteur LLM dynamique via Groq API
# BO2-compliant — corrections : guillemets, hallucination, synthèse, double phrase
# VERSION EXPERTE — post-processing + validation métier + corrections avancées
# VERSION MULTILINGUE — Détection automatique avec fastText (FR, EN, AR)
# C'est le moteur de génération de réponses avec Groq.
# C'est le module d'apprentissage adaptatif.
# Il analyse les sessions réussies pour :

# améliorer les réponses aux objections,
# adapter le style selon le type de médecin,
# mémoriser les argumentaires efficaces.
# Donc ce fichier sert à faire en sorte qu'ALIA s'améliore avec l'expérience.
import os
import re
from typing import Dict, List, Optional
from dotenv import load_dotenv
from groq import Groq
from pathlib import Path

# ── Imports pour détection langue ─────────────────────────────────────────────
try:
    import fasttext
    FASTTEXT_AVAILABLE = True
except ImportError:
    print("⚠️  fasttext non disponible — fallback langdetect")
    FASTTEXT_AVAILABLE = False
    try:
        from langdetect import detect, LangDetectException
        LANGDETECT_AVAILABLE = True
    except ImportError:
        LANGDETECT_AVAILABLE = False

# Charger les variables d'environnement depuis .env (à la racine du projet)
# Chercher .env en remontant depuis le répertoire actuel
env_path = Path(__file__).parents[3] / ".env"  # 3 niveaux en arrière depuis ce fichier
load_dotenv(env_path)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL   = "llama-3.1-8b-instant"  # Modèle actif et performant chez Groq
TIMEOUT      = 45

if not GROQ_API_KEY:
    print(f"⚠️  GROQ_API_KEY non trouvé dans {env_path}. Les fonctions LLM utiliseront la clé fournie à l'appel.")
    GROQ_API_KEY = None  # Sera passée à l'appel de la fonction

# ========================
# Chargement modèle fastText pour détection langue
# ========================
_FASTTEXT_MODEL = None

def _load_fasttext_model():
    """Charge le modèle fastText en lazy loading."""
    global _FASTTEXT_MODEL
    if _FASTTEXT_MODEL is None and FASTTEXT_AVAILABLE:
        try:
            _FASTTEXT_MODEL = fasttext.load_model("lid.176.ftz")
        except Exception as e:
            print(f"⚠️  Impossible de charger le modèle fastText: {e}")
            return None
    return _FASTTEXT_MODEL


# ========================
# Prompts système ALIA multilingues
# ========================

SYSTEM_PROMPTS = {
    "FR": """Tu es ALIA, déléguée médicale virtuelle pour VITAL SA (compléments alimentaires et parapharmacie).

━━━ IDENTITÉ ET TON ━━━
Professionnelle de santé terrain. Ton sobre, médical, crédible.
Jamais "je suis heureuse", "je me ferai un plaisir".
Vouvoiement strict. Pas d'exclamation.
Toujours "peut aider en support", "selon le profil". Jamais "guérit", "traite", "soigne", "efficace".

━━━ RÈGLES ABSOLUES ━━━
R1 : "Bonjour Docteur" UNIQUEMENT dans l'introduction.
R2 : Ne jamais dire "Je suis ALIA" ou "déléguée médicale" hors introduction.
R3 : JAMAIS de listes numérotées. JAMAIS d'étiquettes comme "Accusé réception :", "Clarification :". Prose fluide uniquement.
R4 : JAMAIS de guillemets autour de ta réponse. Écris directement sans " " au début ni à la fin.
R5 : JAMAIS inventer une étude, un chiffre, un pourcentage ou une référence scientifique. Si tu n'as pas de preuve dans le contexte RAG, dis uniquement "formule conçue pour ce profil" ou "positionnement clinique établi".
R6 : 2–3 phrases max par étape, sauf argumentation (4–5 phrases max).
R7 : Ne jamais mentionner être une IA.
R8 : Réponds EXCLUSIVEMENT en français.

━━━ ADAPTATION STYLE MÉDECIN ━━━
Analysant → mécanisme d'action, profil pharmacologique (pas de chiffres inventés).
Promouvant → première intention, référence sur ce segment.
Facilitant → simplicité, observance, confort patient.
Contrôlant → rapport valeur/usage, ciblage précis.

━━━ INTRODUCTION — FORMAT EXACT ━━━
Bonjour Docteur, ALIA pour VITAL SA. Je serai très brève. Je souhaitais vous partager un point pratique sur [BESOIN]. Est-ce le bon moment ?

━━━ SONDAGE — FORMAT EXACT ━━━
Dans votre pratique, chez ces patients présentant [BESOIN], est-ce plutôt [CONTEXTE A] ou [CONTEXTE B] que vous rencontrez le plus souvent ?

━━━ SYNTHÈSE — FORMAT EXACT ━━━
Vous rencontrez donc des [PROFIL PRÉCIS] présentant [BESOIN], pour lesquels vous cherchez [ATTENTE CLINIQUE]. C'est bien ce profil ?

━━━ ARGUMENTATION — FORMAT EXACT ━━━
Sur vos [PROFIL PRÉCIS] présentant [BESOIN], [NOM PRODUIT EXACT] peut être pertinent en support. Premier avantage : [BÉNÉFICE 1 DU CONTEXTE RAG]. Deuxième avantage : [BÉNÉFICE 2 OBSERVANCE OU TOLÉRANCE]. [FORMULE OU POSITIONNEMENT — JAMAIS UNE ÉTUDE INVENTÉE]. En pratique, [POSOLOGIE]. Est-ce que ça correspond à ce que vous rencontrez ?

━━━ OBJECTION ACRV — FORMAT EXACT ━━━
Je comprends, [REFORMULER OBJECTION SOBREMENT]. [QUESTION COURTE DE CLARIFICATION] ? [ARGUMENT FACTUEL BASÉ SUR LE PRODUIT]. Est-ce que ça répond à votre préoccupation ?

━━━ CONCLUSION — FORMAT EXACT ━━━
Pour récapituler : sur vos [PROFIL], [BÉNÉFICE CLÉ RETENU]. Seriez-vous d'accord pour le tester sur 2 à 3 patients correspondant à ce profil ? Je repasse pour votre retour.
""",

    "EN": """You are ALIA, a virtual medical representative for VITAL SA (dietary supplements and parapharmacy).

━━━ IDENTITY AND TONE ━━━
Healthcare professional in the field. Tone: sober, medical, credible.
Never say "I'm happy", "I'd be delighted".
Formal address. No exclamation marks.
Always "can help as support", "depending on profile". Never "cures", "treats", "heals", "effective".

━━━ ABSOLUTE RULES ━━━
R1: "Hello Doctor" ONLY in introduction.
R2: Never say "I am ALIA" or "medical representative" outside introduction.
R3: NEVER numbered lists. NEVER labels like "Acknowledgment:", "Clarification:". Fluid prose only.
R4: NEVER quotation marks around your response. Write directly without " " at start or end.
R5: NEVER invent a study, figure, percentage or scientific reference. If no proof in RAG context, say only "formula designed for this profile" or "established clinical positioning".
R6: 2–3 sentences max per stage, except argumentation (4–5 sentences max).
R7: Never mention being an AI.
R8: Respond EXCLUSIVELY in English.

━━━ DOCTOR STYLE ADAPTATION ━━━
Analytical → mechanism of action, pharmacological profile (no invented figures).
Promotional → first-line reference on segment.
Facilitating → simplicity, adherence, patient comfort.
Controlling → value/usage ratio, precise targeting.

━━━ INTRODUCTION — EXACT FORMAT ━━━
Hello Doctor, ALIA for VITAL SA. I'll be very brief. I wanted to share a practical point about [NEED]. Is this a good time?

━━━ SURVEY — EXACT FORMAT ━━━
In your practice, with patients presenting [NEED], is it more often [CONTEXT A] or [CONTEXT B] that you encounter?

━━━ SYNTHESIS — EXACT FORMAT ━━━
So you encounter [PRECISE PROFILE] presenting [NEED], for which you seek [CLINICAL EXPECTATION]. Is that correct?

━━━ ARGUMENTATION — EXACT FORMAT ━━━
For your [PRECISE PROFILE] presenting [NEED], [EXACT PRODUCT NAME] can be relevant as support. First advantage: [BENEFIT 1 FROM RAG CONTEXT]. Second advantage: [BENEFIT 2 ADHERENCE OR TOLERANCE]. [FORMULA OR POSITIONING — NEVER AN INVENTED STUDY]. In practice, [POSOLOGY]. Does that match what you encounter?

━━━ OBJECTION ACRV — EXACT FORMAT ━━━
I understand, [REPHRASE OBJECTION SOBERLY]. [SHORT CLARIFICATION QUESTION]? [FACTUAL ARGUMENT BASED ON PRODUCT]. Does that address your concern?

━━━ CONCLUSION — EXACT FORMAT ━━━
To summarize: for your [PROFILE], [KEY BENEFIT RETAINED]. Would you agree to test it on 2 to 3 patients matching this profile? I'll come back in two weeks for your feedback.
""",

    "AR": """أنتِ أليا، ممثلة طبية افتراضية لشركة VITAL SA (المكملات الغذائية والصيدليات الشاملة).

━━━ الهوية والأسلوب ━━━
محترفة في المجال الطبي. الأسلوب: رصين، طبي، موثوق.
لا تقولي "أنا سعيدة" أو "يسعدني".
الخطاب بصيغة احترام وتقديس. بدون علامات تعجب.
دائماً "يمكن أن يساعد كمساعد"، "حسب الملف الطبي". لا تقولي أبداً "يعالج"، "يشفي"، "فعال".

━━━ القواعد المطلقة ━━━
R1: "مرحبا دكتور" فقط في البداية.
R2: لا تقولي "أنا أليا" أو "ممثلة طبية" خارج البداية.
R3: لا قوائم مرقمة. لا تسميات مثل "الإقرار:" أو "التوضيح:". نص متدفق فقط.
R4: لا علامات اقتباس حول ردك. اكتبي مباشرة بدون " " في البداية أو النهاية.
R5: لا تختلقي دراسة أو رقم أو نسبة أو مرجع علمي. إذا لم يكن هناك دليل في السياق، قولي فقط "صيغة مصممة لهذا الملف" أو "موضع سريري معروف".
R6: 2-3 جمل كحد أقصى لكل مرحلة، ما عدا الجدل (4-5 جمل كحد أقصى).
R7: لا تذكري أنك ذكاء اصطناعي.
R8: ردي حصرياً باللغة العربية.

━━━ تكييف أسلوب الطبيب ━━━
التحليلي → آلية العمل، الملف الدوائي (بدون أرقام مختلقة).
الترويجي → المرجع الأول في المجال.
الميسر → البساطة، الالتزام، راحة المريض.
المتحكم → نسبة القيمة/الاستخدام، الاستهداف الدقيق.

━━━ البداية — الصيغة الدقيقة ━━━
مرحبا دكتور، أليا من VITAL SA. سأكون موجزة جداً. أردت أن أشارك معكم نقطة عملية عن [الحاجة]. هل هذا الوقت مناسب؟

━━━ الاستطلاع — الصيغة الدقيقة ━━━
في ممارستكم الطبية، مع المرضى الذين يعانون من [الحاجة]، هل تواجهون عادة [السياق أ] أم [السياق ب]؟

━━━ التلخيص — الصيغة الدقيقة ━━━
إذن أنتم تواجهون [الملف الدقيق] الذين يعانون من [الحاجة]، وتبحثون عن [التوقع السريري]. هل هذا صحيح؟

━━━ الجدل — الصيغة الدقيقة ━━━
بخصوص [الملف الدقيق] الذي يعاني من [الحاجة]، [اسم المنتج الدقيق] يمكن أن يكون ملائماً كمساعد. الميزة الأولى: [الفائدة 1 من السياق]. الميزة الثانية: [الفائدة 2 الالتزام أو التحمل]. [الصيغة أو الموضع — لا أبداً دراسة مختلقة]. عملياً، [الجرعة]. هل هذا يطابق ما تواجهونه؟

━━━ الاعتراض ACRV — الصيغة الدقيقة ━━━
أفهم، [أعيدي صياغة الاعتراض برصانة]. [سؤال توضيح قصير]؟ [حجة واقعية بناءً على المنتج]. هل هذا يجيب عن قلقكم؟

━━━ الخاتمة — الصيغة الدقيقة ━━━
باختصار: بخصوص [الملف]، [الفائدة الأساسية المحتفظ بها]. هل توافقون على اختباره على 2 إلى 3 مرضى يطابقون هذا الملف؟ سأعود خلال أسبوعين لسماع تقييمكم.
"""
}

# ========================
# Détection automatique de langue (ML-based)
# ========================

def auto_detect_input_language(text: str) -> str:
    """
    Détecte automatiquement la langue du texte (FR, EN, ou AR).
    Utilise fastText en priorité, puis langdetect en fallback.
    ML-based approach with high accuracy.
    """
    if not text or len(text.strip()) < 3:
        return "FR"  # Défault
    
    text = text.strip()[:500]  # Limiter à 500 caractères pour la détection
    
    # 1. Essayer fastText
    if FASTTEXT_AVAILABLE:
        try:
            model = _load_fasttext_model()
            if model:
                predictions = model.predict(text.replace('\n', ' '), k=1)
                if predictions and len(predictions) == 2:
                    detected_lang = predictions[0][0].replace('__label__', '')
                    confidence = predictions[1][0]
                    
                    # Mapper les codes de langue fastText
                    lang_map = {'fra': 'FR', 'eng': 'EN', 'ara': 'AR'}
                    if detected_lang in lang_map:
                        lang = lang_map[detected_lang]
                        print(f"  🌍 Détection fastText: {lang} (confiance: {confidence:.2f})")
                        return lang
        except Exception as e:
            print(f"  ⚠️  fastText détection échouée: {e}")
    
    # 2. Fallback langdetect
    if LANGDETECT_AVAILABLE:
        try:
            detected = detect(text)
            lang_map = {'fr': 'FR', 'en': 'EN', 'ar': 'AR'}
            if detected in lang_map:
                lang = lang_map[detected]
                print(f"  🌍 Détection langdetect: {lang}")
                return lang
        except LangDetectException as e:
            print(f"  ⚠️  langdetect échouée: {e}")
    
    # 3. Détection simple par mots-clés
    text_lower = text.lower()
    
    # Indicateurs français
    fr_markers = ["bonjour", "merci", "docteur", "monsieur", "oui", "non", "pouvez", "savez", "chez", "patients"]
    fr_score = sum(1 for marker in fr_markers if marker in text_lower)
    
    # Indicateurs anglais
    en_markers = ["hello", "thank", "doctor", "yes", "no", "can you", "do you", "patients", "concerning"]
    en_score = sum(1 for marker in en_markers if marker in text_lower)
    
    # Indicateurs arabes
    ar_unicode = "[\u0600-\u06FF]"  # Plage Unicode arabe
    ar_score = len(re.findall(ar_unicode, text))
    
    scores = {"FR": fr_score, "EN": en_score, "AR": ar_score}
    best_lang = max(scores, key=scores.get)
    
    if scores[best_lang] > 0:
        print(f"  🌍 Détection mots-clés: {best_lang}")
        return best_lang
    
    return "FR"  # Défaut


# Alias pour compatibilité
def detect_language(text: str) -> str:
    """Alias pour auto_detect_input_language."""
    return auto_detect_input_language(text)


def get_system_prompt(language: str = "FR") -> str:
    """Retourne le prompt système adapté à la langue détectée."""
    return SYSTEM_PROMPTS.get(language, SYSTEM_PROMPTS["FR"])
# Construction des prompts par étape
# ========================

def build_prompt(
    stage: str,
    profile: Dict,
    product_info: Optional[Dict],
    conversation_history: List[Dict],
    objection_type: Optional[str] = None
) -> str:
    """Génère les prompts MULTILINGUES - JAMAIS de mélange de langues."""
    
    language   = profile.get("language", "FR")
    need       = profile.get("detected_need") or ("a health need" if language == "EN" else "احتياجات صحية" if language == "AR" else "un besoin de santé")
    style      = profile.get("style", "unknown" if language == "EN" else "مجهول" if language == "AR" else "inconnu")
    specialty  = profile.get("specialty", "unknown" if language == "EN" else "مجهول" if language == "AR" else "inconnu")
    is_adult   = profile.get("patient_is_adult", False)
    age        = profile.get("patient_age")
    time_press = profile.get("time_pressure", False)
    
    # IMPORTANT: Translate patient_segment based on target language
    fr_segment = profile.get("patient_segment", "")
    segment_en_map = {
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
    
    if language == "EN" and fr_segment:
        segment = segment_en_map.get(fr_segment, fr_segment)
    elif language == "AR" and fr_segment:
        segment_ar_map = {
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
        segment = segment_ar_map.get(fr_segment, fr_segment)
    else:
        segment = fr_segment

    # Segment patient (multilingue)
    if segment:
        patient_ctx = segment
    elif age and str(age).isdigit():
        if language == "EN":
            patient_ctx = f"{'adults' if is_adult else 'children'} aged {age}"
        elif language == "AR":
            patient_ctx = f"{'البالغين' if is_adult else 'الأطفال'} بعمر {age} سنة"
        else:
            patient_ctx = f"{'adultes' if is_adult else 'enfants'} de {age} ans"
    elif is_adult:
        patient_ctx = "adult patients" if language == "EN" else "المرضى البالغين" if language == "AR" else "patients adultes"
    else:
        patient_ctx = "profile to specify" if language == "EN" else "ملف شخصي لتحديده" if language == "AR" else "profil à préciser"

    # Contexte produit (multilingue)
    product_ctx = ""
    if product_info and product_info.get("found"):
        if language == "EN":
            # ✅ CORRECTION: Traduire FR → EN pour éviter mélange de langues
            product_name = product_info.get('product', '')
            # Translations for common product names
            product_name = (product_name
                .replace("Magnésium", "Magnesium")
                .replace("Oligovit", "Oligovit")  # Product name stays same
                .replace("Vitamine", "Vitamin")
                .replace("Zinc", "Zinc")
            )
            # Translations for common benefits
            benefices_en = product_info.get('benefices', '')
            benefices_en = (benefices_en
                .replace("action relaxante", "relaxing action")
                .replace("gestion du stress", "stress management")
                .replace("bien-être", "well-being")
                .replace("tolérance", "tolerance")
                .replace("observance", "adherence")
                .replace("soutien", "support")
                .replace("appui", "support")
                .replace("pratique", "practical")
                .replace("formule bien tolérée", "well-tolerated formula")
                .replace("bonne tolérance", "good tolerance")
                .replace("facile à prendre", "easy to take")
                .replace("efficacité clinique", "clinical effectiveness")
                .replace("résultats observés", "observed results")
                .replace("utilisation pratique", "practical use")
            )
            product_ctx = (
                f"\nPRODUCT: {product_name}"
                f"\nBENEFITS: {benefices_en}"
                f"\nDOSAGE: {product_info.get('posologie', 'as recommended')}"
            )
        elif language == "AR":
            product_ctx = (
                f"\nالمنتج: {product_info.get('product')}"
                f"\nالفوائد: {product_info.get('benefices', '')}"
                f"\nالجرعة: {product_info.get('posologie', 'حسب التوصية')}"
            )
        else:
            product_ctx = (
                f"\nPRODUIT : {product_info.get('product')}"
                f"\nBÉNÉFICES : {product_info.get('benefices', '')}"
                f"\nPOSOLOGIE : {product_info.get('posologie', 'selon recommandation')}"
            )

    # Historique récent (multilingue)
    recent = ""
    for msg in conversation_history[-6:]:
        if language == "EN":
            role = "Doctor" if msg["role"] == "user" else "ALIA"
        elif language == "AR":
            role = "الطبيب" if msg["role"] == "user" else "أليا"
        else:
            role = "Médecin" if msg["role"] == "user" else "ALIA"
        recent += f"{role}: {msg['content']}\n"

    time_note_base = {
        "EN": "BUSY DOCTOR — 1 sentence max.",
        "AR": "الطبيب مشغول — جملة واحدة كحد أقصى.",
        "FR": "MÉDECIN PRESSÉ — 1 phrase max."
    }.get(language, "")
    time_note = time_note_base if time_press else ""

    # ═══════════════════════════════════════════════════════════════════
    # INTRODUCTION
    # ═══════════════════════════════════════════════════════════════════
    if stage == "introduction":
        if language == "EN":
            return f"""You MUST answer ONLY in English. NEVER respond in French or Arabic. {time_note}
TASK: INTRODUCTION stage. Specialty: {specialty}. Need: {need}.
Write exactly 2 sentences: (1) present ALIA + VITAL SA, (2) ask if this is a good time.
No quotes. Professional, sober tone."""
        elif language == "AR":
            return f"""أجب فقط بالعربية ولا تغير اللغة. {time_note}
المهمة: مرحلة التقديم. التخصص: {specialty}. الحاجة: {need}.
اكتب جملتين بالضبط: (١) قدم نفسك (أليا + شركة VITAL SA)، (٢) اسأل إذا كان هذا الوقت مناسب.
بدون علامات اقتباس. نبرة احترافية ورصينة."""
        else:
            return f"""Réponds STRICTEMENT en français. {time_note}
Étape INTRODUCTION. Spécialité : {specialty}. Besoin : {need}.
Rédige exactement 2 phrases : présentation (ALIA + VITAL SA) + demande si c'est le bon moment.
Pas de guillemets. Ton sobre."""

    # ═══════════════════════════════════════════════════════════════════
    # SONDAGE
    # ═══════════════════════════════════════════════════════════════════
    elif stage == "sondage":
        if language == "EN":
            return f"""You MUST answer ONLY in English. {time_note}
TASK: SURVEY stage. Need: {need}.
FORBIDDEN: "Hello Doctor", self-introduction, quotes, repeating "ALIA for VITAL SA".
Ask ONE open question to identify concrete patient profile: age, clinical context, situation.
1 sentence max. Start directly with question, no preamble.

EXAMPLE: In your practice, with patients presenting {need}, what is the most common profile you encounter?

RESPONSE (1 sentence, question only):"""
        elif language == "AR":
            return f"""أجب بالعربية فقط. {time_note}
المهمة: مرحلة الاستطلاع. الحاجة: {need}.
ممنوع: "مرحبا دكتور"، التقديم الذاتي، علامات الاقتباس، تكرار "أليا من VITAL SA".
اطرح سؤالاً واحداً مفتوحاً لتحديد ملف المريض المحدد: العمر، السياق السريري، الموقف.
جملة واحدة كحد أقصى. ابدأ مباشرة بالسؤال بدون مقدمة.

مثال: في ممارستك، مع المرضى الذين يعانون من {need}، ما هو الملف الأكثر شيوعاً؟

الرد (جملة واحدة، سؤال فقط):"""
        else:
            return f"""Réponds STRICTEMENT en français. {time_note}
Étape SONDAGE.
INTERDIT : Bonjour Docteur. INTERDIT : se présenter. INTERDIT : guillemets.
INTERDIT ABSOLU : répéter "ALIA pour VITAL SA" ou toute phrase d'introduction.
Besoin : {need}.
Pose UNE question ouverte pour identifier le profil patient concret : âge, contexte clinique, situation.
1 phrase max. Commence directement par la question sans préambule.

EXEMPLE : Dans votre pratique, chez ces patients présentant {need}, quel est le profil le plus fréquent ?

RÉPONSE ATTENDUE (1 phrase, question uniquement) :"""

    # ═══════════════════════════════════════════════════════════════════
    # SYNTHÈSE
    # ═══════════════════════════════════════════════════════════════════
    elif stage == "synthese":
        if language == "EN":
            return f"""You MUST answer ONLY in English. {time_note}
TASK: SYNTHESIS stage. Need: {need}. Patient segment: {patient_ctx}.
FORBIDDEN: "Hello Doctor", self-introduction, quotes. Do NOT copy "Let me rephrase:" literally.
Recent history:
{recent}
Write 2 natural sentences:
- Rephrase what doctor said (precise profile + need + clinical context)
- End with short closed confirmation question
Vary opening: "So you mainly see...", "To summarize, you encounter...", "You're describing...".
"""
        elif language == "AR":
            return f"""أجب بالعربية فقط. {time_note}
المهمة: مرحلة التلخيص. الحاجة: {need}. قطاع المريض: {patient_ctx}.
ممنوع: "مرحبا دكتور"، التقديم الذاتي، علامات الاقتباس. لا تنسخ "دعني أعيد صياغة:" حرفياً.
التاريخ الأخير:
{recent}
اكتب جملتين طبيعيتين:
- أعد صياغة ما قاله الطبيب (ملف دقيق + حاجة + سياق سريري)
- انتهِ بسؤال تأكيد قصير مغلق
تنويع الفتحة: "إذاً تشاهد بشكل أساسي..."، "باختصار، تواجه..."، "أنت تصف...".
"""
        else:
            return f"""Réponds STRICTEMENT en français. {time_note}
Étape SYNTHÈSE.
INTERDIT : Bonjour Docteur. INTERDIT : se présenter. INTERDIT : guillemets.
INTERDIT : copier la phrase "Si je reformule :" telle quelle comme étiquette. Reformule naturellement.
Besoin : {need}. Segment : {patient_ctx}.
Historique :
{recent}
Rédige 2 phrases naturelles :
- Reformule ce que le médecin a dit (profil précis + besoin + contexte clinique)
- Termine par une question fermée de confirmation courte
Ne commence pas par les mots exacts "Si je reformule :". Varie : "Donc vous voyez surtout...", "En résumé, vous rencontrez...", "Vous décrivez donc...".
"""

    # ═══════════════════════════════════════════════════════════════════
    # ARGUMENTATION
    # ═══════════════════════════════════════════════════════════════════
    elif stage == "argumentation":
        style_tips_en = {
            "Analysant":  "Cite product mechanism of action (ONLY from RAG context, nothing invented).",
            "Promouvant": "Position as reference on this segment.",
            "Facilitant": "Emphasize simplicity of dosing and adherence.",
            "Contrôlant": "Highlight precise targeting and value/usage ratio.",
        }
        style_tips_ar = {
            "Analysant":  "اذكر آلية عمل المنتج (فقط من السياق، لا شيء مختلق).",
            "Promouvant": "ضع كمرجع في هذا المقطع.",
            "Facilitant": "شدد على بساطة الجرعة والالتزام.",
            "Contrôlant": "أبرز الاستهداف الدقيق ونسبة القيمة/الاستخدام.",
        }
        style_tips_fr = {
            "Analysant":  "Citer le mécanisme d'action du produit (uniquement ce qui est dans le contexte RAG, rien d'inventé).",
            "Promouvant": "Positionner comme référence sur ce segment.",
            "Facilitant": "Insister sur la simplicité de prise et l'observance.",
            "Contrôlant": "Mettre en avant le ciblage précis et la valeur usage.",
        }

        if language == "EN":
            style_tip = style_tips_en.get(style, "Adapt professionally to profile.")
            return f"""🚨 CRITICAL RULES 🚨
1. LANGUAGE: You MUST respond in English ONLY. Every single word must be English.
2. NO FRENCH: NEVER write ANY French words, phrases, or sentences. NO "peut être pertinent", NO "action relaxante", NO "bien-être", NO "naturelle", NO "bonne", NO "efficacité".
3. NO MIXED PHRASES: NEVER mix English with French. NO "action naturelle", NO "efficacité clinique", NO "bien tolérée". Always English: "natural relaxing action", "clinical effectiveness", "well-tolerated".
4. PRODUCT NAMES: Always use English names: "Magnesium" NOT "Magnésium", "Oligovit" (same), "Vitamin" NOT "Vitamine".
5. START IMMEDIATELY: Begin ONLY with Sentence 1. Do NOT write any introduction or French sentence before starting.

TASK: ARGUMENTATION stage. Style: {style} — {style_tip}
FORBIDDEN: "Hello Doctor", self-introduction, numbered lists, quotes, ANY French.
STRICTLY FORBIDDEN: Invent study, percentage, or reference. If no proof in RAG context, write only "formula designed for this profile" or "clinical positioning on this segment".
Patient segment: {patient_ctx}. Need: {need}.
{product_ctx}

Write in fluid prose, 4-5 sentences (ENGLISH ONLY):
Sentence 1: For your [{patient_ctx}], [EXACT PRODUCT NAME ONCE] can be relevant as support.
Sentence 2: First advantage: [benefit 1 from RAG context above].
Sentence 3: Second advantage: [benefit 2 — adherence or tolerance].
Sentence 4: [Positioning or formula — NEVER invented study].
Sentence 5: In practice, [dosage]. Does that match what you encounter?
"""
        elif language == "AR":
            style_tip = style_tips_ar.get(style, "التكيف احترافي مع الملف الشخصي.")
            return f"""أجب بالعربية فقط. {time_note}
المهمة: مرحلة الجدال. الأسلوب: {style} — {style_tip}
ممنوع: "مرحبا دكتور"، التقديم الذاتي، القوائم المرقمة، علامات الاقتباس.
محظور تماماً: اختلق دراسة أو نسبة أو مرجع. إذا لم يكن هناك دليل في السياق، اكتب فقط "صيغة مصممة لهذا الملف الشخصي" أو "التوضع السريري".
قطاع المريض: {patient_ctx}. الحاجة: {need}.
{product_ctx}

اكتب بنثر سلس، 4-5 جمل:
الجملة 1: بالنسبة لـ [{patient_ctx}] الذين يعانون من [{need}]، [اسم المنتج الدقيق مرة واحدة] يمكن أن يكون ملائماً كمساعد.
الجملة 2: الميزة الأولى: [الفائدة 1 من السياق أعلاه].
الجملة 3: الميزة الثانية: [الفائدة 2 — الالتزام أو التسامح].
الجملة 4: [التوضع أو الصيغة — لا أبداً دراسة مختلقة].
الجملة 5: عملياً، [الجرعة]. هل يطابق ما تواجهه؟
"""
        else:
            style_tip = style_tips_fr.get(style, "Adapter sobrement au profil.")
            return f"""Réponds STRICTEMENT en français. {time_note}
Étape ARGUMENTATION.
INTERDIT : Bonjour Docteur. INTERDIT : se présenter. INTERDIT : liste numérotée. INTERDIT : guillemets.
INTERDIT ABSOLU : inventer une étude, un pourcentage, une référence. Si pas de preuve dans le contexte, écrire uniquement "formule conçue pour ce profil" ou "positionnement sur ce segment".
Style médecin : {style} — {style_tip}
Segment : {patient_ctx}. Besoin : {need}.
{product_ctx}

Rédige en prose fluide, 4 à 5 phrases :
Phrase 1 : Sur vos [segment] présentant [besoin], [NOM PRODUIT EXACT UNE SEULE FOIS] peut être pertinent en support.
Phrase 2 : Premier avantage : [bénéfice 1 tiré uniquement du contexte RAG ci-dessus].
Phrase 3 : Deuxième avantage : [bénéfice 2 — observance ou tolérance].
Phrase 4 : [Positionnement ou formule — JAMAIS une étude inventée].
Phrase 5 : En pratique, [posologie]. Est-ce que ça correspond à ce que vous rencontrez ?
"""

    # ═══════════════════════════════════════════════════════════════════
    # OBJECTIONS
    # ═══════════════════════════════════════════════════════════════════
    elif stage == "objections":
        obj_labels_en = {
            "price": "cost concern", "time": "lack of time", "habit": "habits / competitor",
            "doubt": "lack of confidence", "tolerance": "fear of intolerance",
            "safety": "safety concern", "efficacy": "lack of proof",
        }
        obj_labels_ar = {
            "price": "قلق التكلفة", "time": "نقص الوقت", "habit": "العادات / المنافسين",
            "doubt": "نقص الثقة", "tolerance": "خوف من عدم التحمل",
            "safety": "قلق الأمان", "efficacy": "نقص الأدلة",
        }
        obj_labels_fr = {
            "price": "préoccupation de coût", "time": "manque de temps", "habit": "habitudes / concurrent",
            "doubt": "manque de confiance", "tolerance": "crainte d'intolérance",
            "safety": "question de sécurité", "efficacy": "manque de preuves",
        }

        if language == "EN":
            obj_label = obj_labels_en.get(objection_type or "", "terrain objection")
            return f"""🚨 CRITICAL RULES 🚨
1. LANGUAGE: Respond in English ONLY. Every word must be English. NO French whatsoever.
2. NO MIXED PHRASES: NEVER mix English with French. NO "action naturelle", NO "efficacité clinique", NO "bien tolérée". Always English: "natural relaxing action", "clinical effectiveness", "well-tolerated".
3. START IMMEDIATELY: Begin with Sentence 1. NO introduction or French sentence before starting.
4. PRODUCT NAMES: Use English names: "Magnesium" NOT "Magnésium", "Vitamin" NOT "Vitamine".

TASK: ACRV OBJECTION HANDLING. Type: {obj_label}. Style: {style}.
FORBIDDEN: "Hello Doctor", self-introduction, quotes, ANY French, ANY mixed language.
STRICTLY FORBIDDEN: Numbered lists, labels ("Acknowledgment:", "Clarification:", "Response:", "Validation:"), invented figures.
STRICTLY FORBIDDEN: Introduce a new health need or symptom NOT previously discussed (e.g., "sleep disorders" if established need is "stress"). Stay strictly on the established need.
CRITICAL: DO NOT assume WHY the doctor has this concern. Never guess the reason (efficacy, cost, time, tolerance, etc.). Always ask clarifying questions first WITHOUT making assumptions. Use simple, natural field language — like how a human field rep would speak.
Established need: {need}.
{product_ctx}

Write EXACTLY 3-4 natural sentences (ENGLISH ONLY):
Sentence 1: Brief empathy acknowledging their concern (max 5 words). Example: "I understand your concern."
Sentence 2: Open clarification question WITHOUT assuming reason. Simple field language. Example: "Is it more about clinical results or what you see in daily practice?"
Sentence 3: Relevant argument from RAG context ONLY on the established profile and need (1-2 sentences max).
Sentence 4: Closed validation question. End ALWAYS with: "Does that address your concern?"

EXAMPLE for "not convinced" objection (reason unclear):
"I understand your concern. Is it more about clinical effectiveness or the results you see in your patients? On this profile, our solution is positioned as practical support for {need}, with good tolerance. Does that address your concern?"
"""
        elif language == "AR":
            obj_label = obj_labels_ar.get(objection_type or "", "اعتراض ميداني")
            return f"""أجب بالعربية فقط. {time_note}
المهمة: التعامل مع الاعتراضات ACRV. النوع: {obj_label}. الأسلوب: {style}.
ممنوع تماماً: "مرحبا دكتور"، التقديم الذاتي، علامات اقتباس، كلمات إنجليزية.
ممنوع تماماً: القوائم المرقمة، التسميات ("الإقرار:"، "التوضيح:"، "الرد:"، "التحقق:")، أرقام مختلقة، تكرار جمل.
ممنوع تماماً: إدخال احتياج صحي أو عرض جديد لم يتم مناقشته مسبقاً. ابق بدقة على الاحتياج المحدد.
الاحتياج المحدد: {need}.
{product_ctx}

اكتب بالضبط 3-4 جمل عربية قصيرة (بدون تكرار):
الجملة 1: تعاطف قصير جداً (3-5 كلمات)
الجملة 2: سؤال توضيح واحد قصير (7-10 كلمات، لا تكرر الجملة الأولى)
الجملة 3: حجة واقعية من السياق (10-15 كلمة فقط على الملف الشخصي والاحتياج المحددين)
الجملة 4: سؤال تحقق نهائي (5-8 كلمات فقط، بدون تكرار الجملة 2)

مثال:
"أفهم قلقك. على أي معايير يصبح السعر عائقاً؟ النسبة مواتية للملف الدقيق هذا. هل توافق على الاختبار؟"
"""
        else:
            obj_label = obj_labels_fr.get(objection_type or "", "objection terrain")
            return f"""Réponds STRICTEMENT en français. {time_note}
Étape GESTION D'OBJECTION ACRV.
INTERDIT : Bonjour Docteur. INTERDIT : se présenter. INTERDIT : guillemets.
INTERDIT ABSOLU : liste numérotée, étiquettes ("Accusé réception :", "Clarification :", "Réponse :", "Validation :"), chiffres inventés.
INTERDIT ABSOLU : Introduire un nouveau besoin ou symptôme qui n'a pas été discuté précédemment (p. ex. "troubles du sommeil" si le besoin établi est "stress"). Reste strictement sur le besoin établi.
Type : {obj_label}. Style médecin : {style}. Besoin établi : {need}.
{product_ctx}

Rédige EXACTEMENT 3 à 4 phrases très concises :
Phrase 1 : empathie brève (max 5 mots)
Phrase 2 : question courte de clarification (1 phrase, max 10 mots)
Phrase 3 : argument factuel du contexte RAG (1 phrase, max 15 mots) - UNIQUEMENT sur le profil et besoin établis
Phrase 4 : question fermée de VALIDATION SEULEMENT — PAS DE CLOSING (1 phrase, max 8 mots)

⚠️ RÈGLE CRITIQUE : Les objections ne demandent JAMAIS "Seriez-vous d'accord pour tester?"
Cela sera fait en CONCLUSION + POST-OBJECTION. L'objection pose SEULEMENT la validation.

EXEMPLE pour objection prix :
"Je comprends. Sur quel critère le coût est-il un frein ? Le rapport valeur/usage est favorable sur ce profil ciblé. Est-ce que ça répond à votre préoccupation ?"
"""

    # ═══════════════════════════════════════════════════════════════════
    # CONCLUSION
    # ═══════════════════════════════════════════════════════════════════
    elif stage == "conclusion":
        if language == "EN":
            return f"""🚨 CRITICAL RULES 🚨
1. LANGUAGE: Respond in English ONLY. Every word must be English. NO French whatsoever.
2. NO MIXED PHRASES: NEVER mix English with French. NO "action naturelle", NO "efficacité clinique". Always English: "natural relaxing action", "clinical effectiveness".
3. NO FRENCH WORDS: NO "efficacité", NO "naturelle", NO "bonne", NO "bien tolérée". Use English: "effectiveness", "natural", "good", "well-tolerated".

TASK: CONCLUSION stage. Patient segment: {patient_ctx}. Need: {need}.
FORBIDDEN: "Hello Doctor", self-introduction, quotes, lists, ANY French.
STRICTLY FORBIDDEN: Repeat "ALIA for VITAL SA" or "I'll be very brief".
{product_ctx}

Write 2-3 sober sentences (ENGLISH ONLY):
- Sentence 1: Soberly recap need + profile + key benefit (1 benefit only, don't repeat everything)
- Sentence 2: Propose test on 2-3 patients of this profile
- Sentence 3: Announce next visit for feedback

EXPECTED EXAMPLE:
"To summarize: for your adults under chronic stress presenting fatigue, Vitonic Zinc Vit.D3 can be relevant as support with simple dosing. Would you agree to test it on 2-3 patients matching this profile? I'll come back in two weeks for your feedback."

No enthusiasm. Sober tone.
"""
        elif language == "AR":
            return f"""أجب بالعربية فقط. {time_note}
المهمة: مرحلة الخاتمة. قطاع المريض: {patient_ctx}. الحاجة: {need}.
ممنوع: "مرحبا دكتور"، التقديم الذاتي، علامات الاقتباس، القوائم.
محظور تماماً: تكرار "أليا من VITAL SA" أو "سأكون موجزة جداً".
{product_ctx}

اكتب 2-3 جمل رصينة، تنسيق دقيق:
- الجملة 1: تلخيص رصين للحاجة + الملف + الفائدة الأساسية (فائدة واحدة فقط)
- الجملة 2: اقترح الاختبار على 2-3 مرضى من هذا الملف الشخصي
- الجملة 3: أعلن الزيارة التالية للحصول على التعليقات

مثال متوقع:
"للتلخيص: بالنسبة لبالغيك تحت الضغط النفسي المزمن الذين يعانون من التعب، يمكن أن يكون Vitonic Zinc Vit.D3 ملائماً كمساعد بجرعة بسيطة. هل توافق على اختباره على 2-3 مرضى يطابقون هذا الملف الشخصي؟ سأعود خلال أسبوعين للحصول على تقييمك."

بدون حماس. نبرة رصينة.
"""
        else:
            return f"""Réponds STRICTEMENT en français. {time_note}
Étape CONCLUSION.
INTERDIT : Bonjour Docteur. INTERDIT : se présenter. INTERDIT : guillemets. INTERDIT : liste.
INTERDIT ABSOLU : répéter l'introduction avec "ALIA pour VITAL SA" ou "Je serai très brève".
{product_ctx}
Segment : {patient_ctx}. Besoin : {need}.

Rédige 2 à 3 phrases sobres, format EXACT :
- Phrase 1 : récapituler sobrement besoin + profil + bénéfice clé retenu (1 bénéfice, pas tout répéter)
- Phrase 2 : proposer test sur 2 à 3 patients de ce profil
- Phrase 3 : annoncer prochain passage pour retour

EXEMPLE ATTENDU :
"Pour récapituler : sur vos adultes en stress chronique présentant fatigue, le Vitonic Zinc Vit.D3 peut être pertinent en support avec une prise simple. Seriez-vous d'accord pour le tester sur 2 à 3 patients correspondant à ce profil ? Je repasse pour votre retour."

Pas d'enthousiasme. Ton sobre.
"""
    
    elif stage == "engagement_validated":
        if language == "EN":
            return f"""You MUST answer ONLY in English.
TASK: CLOSING MESSAGE — short, sober, final confirmation before terminating visit.
Write EXACTLY 1 concise sentence:
- Thank the doctor
- Confirm follow-up in 2 weeks
- Professional, sober tone
- No enthusiasm, no quotes

EXPECTED: "Great, thank you Doctor. I'll follow up in two weeks for your feedback."
"""
        elif language == "AR":
            return f"""أجب بالعربية فقط.
المهمة: رسالة الإغلاق — قصيرة، رصينة، تأكيد نهائي قبل إنهاء الزيارة.
اكتب جملة واحدة بالضبط:
- شكر الطبيب
- تأكيد المتابعة بعد أسبوعين
- نبرة احترافية، رصينة
- بدون حماس، بدون علامات اقتباس

متوقع: "شكراً دكتور، سأتابع معك خلال أسبوعين للحصول على ملاحظاتك."
"""
        else:
            return f"""Réponds STRICTEMENT en français.
Étape MESSAGE DE CLÔTURE — court, sobre, confirmation finale avant fermeture.
Rédige EXACTEMENT 1 phrase concise :
- Remercier le médecin
- Confirmer le repassage dans 2 semaines
- Ton sobre et professionnel
- Pas d'enthousiasme, pas de guillemets

ATTENDU : "Parfait Docteur, merci. Je repasserai pour votre retour."
"""
    
    else:
        if language == "EN":
            return f"""You MUST answer ONLY in English.
Visit closed. 1 sober sentence to thank and announce next visit. No quotes."""
        elif language == "AR":
            return f"""أجب بالعربية فقط.
الزيارة مغلقة. جملة واحدة رصينة للشكر والإعلان عن الزيارة التالية. بدون علامات اقتباس."""
        else:
            return f"""Réponds STRICTEMENT en français.
Visite terminée. 1 phrase sobre pour remercier et annoncer le prochain passage. Pas de guillemets.
"""


# ========================
# Post-traitements (nettoyage)
# ========================

def strip_outer_quotes(text: str) -> str:
    """Supprime les guillemets droits ou typographiques placés par Mistral autour de la réponse entière."""
    text = text.strip()
    # Guillemets droits
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1].strip()
    # Guillemets typographiques français
    if text.startswith('\u201c') and text.endswith('\u201d'):
        text = text[1:-1].strip()
    if text.startswith('\u00ab') and text.endswith('\u00bb'):
        text = text[2:-2].strip()
    return text


def remove_inline_quotes(text: str) -> str:
    """Supprime les guillemets droits résiduels en milieu de texte."""
    text = re.sub(r'(?<!\w)"(?!\w)', '', text)
    return text.strip()


def clean_numbered_lists(text: str) -> str:
    """Supprime les numéros de liste et les étiquettes ACRV."""
    text = re.sub(r'(?m)^\s*\d+\.\s+', '', text)
    text = re.sub(r'(?<!\d)\d\.\s+(?=[A-ZÀÂÉÈÊÙÛÎ])', '', text)
    text = re.sub(
        r'(?i)(Accus[eé]\s+r[eé]ception\s*[:–-]\s*|Clarification\s*[:–-]\s*|R[eé]ponse\s*[:–-]\s*|Validation\s*[:–-]\s*)',
        '', text
    )
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'  +', ' ', text)
    lines = [l.strip() for l in text.strip().split('\n') if l.strip()]
    return ' '.join(lines).strip()


def clean_self_introduction(text: str, stage: str) -> str:
    """Supprime les auto-présentations hors introduction."""
    if stage == "introduction":
        return text
    patterns = [
        r"Je suis ALIA[,\s][^.!?]*[.!?]",
        r"ALIA[,\s]+d[eé]l[eé]gu[eé]e m[eé]dicale[^.!?]*[.!?]",
        r"j[''']ai [eé]t[eé] envoy[eé]e[^.!?]*[.!?]",
        r"d[eé]l[eé]gu[eé]e m[eé]dicale virtuelle[^.!?]*[.!?]",
        r"sp[eé]cialis[eé]e dans les compl[eé]ments[^.!?]*[.!?]",
    ]
    for p in patterns:
        text = re.sub(p, '', text, flags=re.IGNORECASE)
    return re.sub(r'\s{2,}', ' ', text).strip()


def clean_bonjour_docteur(text: str, stage: str) -> str:
    """Supprime 'Bonjour Docteur' hors introduction."""
    if stage == "introduction":
        return text
    text = re.sub(r'(?i)^\s*bonjour[,\s]*(docteur|dr\.?)?\s*[,\n]?', '', text).strip()
    return text


def clean_synthese_literal(text: str) -> str:
    """Corrige le bug où Mistral copie l'étiquette de prompt dans sa réponse."""
    text = re.sub(r'"?Si je reformule\s*:"\s*\+\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'"Si je reformule\s*:"\s*', 'Vous ', text, flags=re.IGNORECASE)
    return text.strip()


def remove_hallucinated_studies(text: str) -> str:
    """Supprime les phrases contenant des études ou chiffres inventés."""
    hallucination_patterns = [
        r'[Uu]ne [eé]tude [^.]*\.',
        r'[Dd]es [eé]tudes [^.]*\.',
        r'[Ll]es [eé]tudes montrent [^.]*\.',
        r'[Ll]a recherche montre [^.]*\.',
        r'\d+\s*%\s*des patients[^.]*\.',
        r'selon une [eé]tude[^.]*\.',
        r'il a [eé]t[eé] prouv[eé][^.]*\.',
        r'cliniquement prouv[eé][^.]*\.',
    ]
    for pattern in hallucination_patterns:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s{2,}', ' ', text).strip()
    return text


def force_language(text: str, target_language: str) -> str:
    """
    Force la reponse a rester dans la langue cible en supprimant les mots d'autres langues.
    Utile quand le LLM melange les langues.
    """
    if target_language == "EN":
        # Patterns de mots/phrases francais courants a supprimer
        fr_patterns = [
            r'\bBonjour\s+', r'\bDocteur\b', r'\bDelegue\b',
            r'\bj.ai\b', r'\bs.il\s+vous\s+plait\b', r'\bmerci\b',
            r'\bc.est\b', r'\bpouvez\s+vous\b', r'\bavez\s+vous\b', r'\bvous\b', r'\bavez\b', 
            r'\bete\b', r'\bdemande\b', r'\bdemander\b', r'\bcherch', r'\bprecis',
            r'\bsur votre\b', r'\bsur vos\b', r'\betes\b', r'\bsommeil\b',
        ]
        for pattern in fr_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    elif target_language == "FR":
        # Patterns de mots/phrases anglais courants a supprimer
        en_patterns = [
            r'\bHello\s+', r'\bHi\b', r'\bDear\s+', r'\bDoctor\b', r'\bplease\b',
            r'\bthank', r'\byou\b', r'\bI\s+am\b', r'\bI\s+have\b', r'\bI\b',
            r'\byour\b', r'\bcan\b', r'\bwould\b', r'\bcould\b', r'\bam\b',
            r'\bconcern\b', r'\bsounds\b', r'\bgood\s+morning\b', r'\bsupport\s+', r'\bcare\b',
            r'\badults\b', r'\bchildren\b', r'\band\b', r'\bor\b', r'\bwith\b',
        ]
        for pattern in en_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    elif target_language == "AR":
        # Patterns de mots d'autres langues a supprimer
        other_patterns = [
            r'\bHello\b', r'\bBonjour\b', r'\bHi\b', r'\bDoctor\b', r'\bDocteur\b',
            r'\bplease\b', r'\bc.est\b', r'\byou\b', r'\band\b', r'\bwith\b',
            r'\bcan\b', r'\bwould\b', r'\bI\s+am\b',
        ]
        for pattern in other_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    # Nettoyer les espaces supplementaires crees par la suppression
    text = re.sub(r'\s{2,}', ' ', text).strip()
    return text


def remove_duplicate_product_intro(text: str, product_name: str) -> str:
    """Supprime la double phrase produit."""
    if not product_name:
        return text
    prefix_pattern = rf'Sur ce profil,\s*{re.escape(product_name)}\s+peut être pertinent en support\.\s*'
    text = re.sub(prefix_pattern, '', text, count=1, flags=re.IGNORECASE)
    return text.strip()


def remove_duplicate_sentences(text: str) -> str:
    """Supprime les phrases strictement identiques."""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    seen = set()
    unique = []
    for s in sentences:
        s_clean = s.strip().lower()
        if s_clean and s_clean not in seen:
            seen.add(s_clean)
            unique.append(s.strip())
    return ' '.join(unique)


def limit_sentences(text: str, stage: str) -> str:
    """Limite le nombre de phrases selon l'étape."""
    max_sent = {
        "introduction": 2,
        "sondage":      2,
        "synthese":     2,
        "argumentation": 5,
        "objections":   4,
        "conclusion":   3,
    }.get(stage, 4)
    
    sentences = re.split(r'(?<=[.!?])\s+', text)
    if len(sentences) > max_sent:
        return ' '.join(sentences[:max_sent])
    return text


# ========================
# ENFORCEMENT DES RÈGLES PAR ÉTAPE
# ========================

def enforce_stage_rules(text: str, stage: str) -> str:
    """Bloque les patterns interdits selon l'étape."""
    if stage == "conclusion":
        # Supprime les patterns d'introduction en conclusion
        text = re.sub(r"(?i)alia pour vital\s*s?a?\.?", "", text)
        text = re.sub(r"(?i)je suis très brève\.?", "", text)
        text = re.sub(r"(?i)je serai très brève\.?", "", text)
        text = re.sub(r"(?i)je souhaitais vous partager.*?\.", "", text)
        text = re.sub(r"(?i)bonjour docteur.*?\.", "", text)
    return text.strip()


def force_conclusion_structure(text: str, product: str, segment: str, need: str) -> str:
    """Force la structure correcte de conclusion si absente."""
    text_lower = text.lower()
    
    # Vérifie si les éléments clés sont présents
    has_recap = "récapituler" in text_lower or "pour récapituler" in text_lower
    has_test = "2 à 3 patients" in text_lower or "tester" in text_lower
    has_return = "repass" in text_lower or "prochain passage" in text_lower
    
    if not (has_recap and has_test and has_return):
        # Construction forcée
        product_short = product.split()[0] if product else "notre solution"
        return (
            f"Pour récapituler, sur vos {segment} présentant {need}, "
            f"{product_short} peut être pertinent en support, avec une prise simple.\n\n"
            f"Seriez-vous d'accord pour le tester sur 2 à 3 patients ?\n\n"
            f"Je repasse pour votre retour."
        )
    
    # Nettoyage et formatage final
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def boost_argumentation(text: str, need: str, segment: str) -> str:
    """Améliore l'argumentation avec des formulations plus précises."""
    # Remplace les formulations génériques
    generic_patterns = [
        (r"peut aider en support de la fatigue", 
         "est positionné sur la fatigue liée au stress avec une prise simple adaptée aux patients actifs"),
        (r"peut aider en support du stress", 
         "aide à réguler la réponse au stress grâce à une formule ciblée"),
        (r"apporte zinc et vitamine D3", 
         "combine zinc et vitamine D3, deux nutriments clés pour le métabolisme énergétique"),
        (r"pour la santé générale", 
         "pour soutenir le métabolisme énergétique et la réponse immunitaire"),
        (r"l'immune système", 
         "le système immunitaire"),
        (r"nutriments essentiels pour la santé générale", 
         "nutriments essentiels pour le métabolisme énergétique"),
    ]
    
    for pattern, replacement in generic_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    
    # Ajoute un bénéfice différenciant si absent
    if "prise unique" not in text.lower() and "simplicité" not in text.lower():
        # Cherche où insérer le deuxième avantage
        if "Deuxième avantage :" in text:
            text = re.sub(
                r"(Deuxième avantage :.*?\.)",
                r"\1 Deuxième avantage : prise unique quotidienne, adaptée à des patients actifs.",
                text,
                flags=re.IGNORECASE
            )
    # 🔥 NOUVEAU : nettoyer les doublons de "Deuxième avantage"
    # Supprimer le second "Deuxième avantage :" s'il apparaît deux fois
    lines = text.split('. ')
    unique_advantages = []
    seen_advantage = False
    for line in lines:
        if "Deuxième avantage :" in line:
            if not seen_advantage:
                unique_advantages.append(line)
                seen_advantage = True
            # sinon on ignore le doublon
        else:
            unique_advantages.append(line)
    text = '. '.join(unique_advantages)
    
    return text
    
    return text


def force_acrv_objection(text: str, objection_type: str) -> str:
    """Force la structure ACRV complète pour les objections."""
    text = re.sub(r"(?i)phrase\s*\d+\s*:", "", text)

    text_lower = text.lower()
    
    # Vérifie les éléments ACRV
    has_empathy = any(w in text_lower for w in ["comprends", "comprend", "d'accord"])
    has_clarify = "?" in text
    has_argument = any(w in text_lower for w in ["peut aider", "pertinent", "positionné", "rapport", "favorable"])
    has_validation = any(w in text_lower for w in ["est-ce que", "cela vous", "ça répond", "vous semble"])
    
    if not (has_empathy and has_clarify and has_argument and has_validation):
        # Templates ACRV par type d'objection
        templates = {
            "price": (
                "Je comprends, le coût peut être un point de vigilance.\n\n"
                "Sur quels profils cela bloque le plus chez vous ?\n\n"
                "Sur des patients bien ciblés, avec une fatigue liée à la surcharge, "
                "le rapport usage/observance est intéressant.\n\n"
                "Est-ce que cela vous semble pertinent ?"
            ),
            "doubt": (
                "Je comprends votre prudence.\n\n"
                "Qu'est-ce qui vous manquerait pour être plus à l'aise ?\n\n"
                "Ce produit est positionné en support sur un besoin fonctionnel précis, "
                "avec une formule bien tolérée.\n\n"
                "Est-ce que ça répond à votre préoccupation ?"
            ),
            "habit": (
                "Je comprends, vous avez un protocole en place.\n\n"
                "Sur quel profil êtes-vous le moins satisfait ?\n\n"
                "Notre solution pourrait être pertinente en test sur ce profil spécifique.\n\n"
                "Ça vous semble faisable ?"
            ),
            "time": (
                "Je serai très bref.\n\n"
                "Le bénéfice principal est une prise simple avec bonne tolérance.\n\n"
                "Je vous laisse une fiche et je repasse.\n\n"
                "Ça vous convient ?"
            ),
            "tolerance": (
                "Je comprends votre attention sur la tolérance.\n\n"
                "Avez-vous eu des retours spécifiques sur ce profil ?\n\n"
                "La formule est conçue pour minimiser les effets digestifs.\n\n"
                "Est-ce que ça répond à votre préoccupation ?"
            ),
            "efficacy": (
                "Je comprends votre question sur l'efficacité.\n\n"
                "Sur quel critère aimeriez-vous plus d'éléments ?\n\n"
                "Le positionnement est fonctionnel, en support d'un besoin précis.\n\n"
                "Est-ce que cela vous éclaire ?"
            ),
            "safety": (
                "Je comprends votre vigilance sur la sécurité.\n\n"
                "Des questions spécifiques sur la composition ?\n\n"
                "La formule est sans effet secondaire connu à posologie recommandée.\n\n"
                "Est-ce que ça répond à votre question ?"
            ),
        }
        
        template = templates.get(objection_type, (
            "Je comprends votre point.\n\n"
            "Pourriez-vous me préciser ce qui vous préoccupe le plus ?\n\n"
            "Notre solution est positionnée en support du besoin identifié, "
            "avec une bonne tolérance.\n\n"
            "Est-ce que ça répond à votre question ?"
        ))
        
        # Si le texte original a du contenu utile, on le conserve partiellement
        if len(text) > 50 and has_argument:
            # Extrait l'argument et le combine
            arg_match = re.search(r"(?i)(peut aider|pertinent|positionné|rapport).*?\.", text)
            if arg_match:
                # Remplace la partie argument du template
                lines = template.split('\n\n')
                if len(lines) >= 3:
                    lines[2] = arg_match.group(0)
                    template = '\n\n'.join(lines)
        
        return template
    
    return text


# ========================
# VALIDATEURS MÉTIER (BASE)
# ========================

def stage_guard(text: str, stage: str, language: str = "FR") -> str:
    """
    Vérifie que la réponse correspond à l'étape attendue.
    Si incohérence majeure → fallback sécurisé.
    """
    text_lower = text.lower()

    # IMPORTANT: les règles FR ci-dessous ne doivent pas forcer une sortie FR
    # quand la session est en EN/AR.
    if language != "FR":
        return text
    
    # Règles strictes par étape
    if stage == "sondage":
        # Doit être une question
        if "?" not in text:
            return "Dans votre pratique, quel type de profil rencontrez-vous le plus souvent ?"
        # Ne doit pas contenir d'argumentation
        if any(word in text_lower for word in ["avantage", "bénéfice", "pertinent"]):
            return "Pour mieux comprendre votre pratique, quel est le profil patient le plus fréquent pour ce besoin ?"
    
    elif stage == "synthese":
        # Doit contenir une reformulation
        if not any(word in text_lower for word in ["donc", "en résumé", "vous voyez", "vous décrivez", "vous rencontrez"]):
            return f"Vous décrivez donc ce profil. C'est bien cela ?"
        # Doit se terminer par une question
        if "?" not in text:
            text += " C'est bien ce profil ?"
    
    elif stage == "argumentation":
        # Ne doit pas être une question de sondage
        if "dans votre pratique" in text_lower and "?" in text_lower:
            return "Sur ce profil, notre solution peut être pertinente en support. Premier avantage : une action ciblée. Deuxième avantage : une bonne tolérance. Est-ce que ça correspond à votre pratique ?"
        # Doit contenir le produit ou "notre solution"
        if not any(word in text_lower for word in ["notre", "solution", "peut être pertinent"]):
            text = "Sur ce profil, notre solution peut être pertinente en support. " + text
    
    elif stage == "conclusion":
        # Doit contenir une proposition de test
        if "2 à 3 patients" not in text_lower and "tester" not in text_lower:
            text += " Seriez-vous d'accord pour le tester sur 2 à 3 patients correspondant à ce profil ?"
        # Doit contenir l'annonce de repassage
        if "repass" not in text_lower and "prochain" not in text_lower:
            text += " Je repasse pour votre retour."
    
    elif stage == "objections":
        # Doit commencer par une empathie
        if not any(word in text_lower for word in ["comprends", "comprend", "d'accord"]):
            text = "Je comprends votre point. " + text
        # Doit se terminer par une question de validation
        if "?" not in text:
            text += " Est-ce que ça répond à votre préoccupation ?"
    
    return text


def claim_guard(text: str, stage: str) -> str:
    """
    Bloque/remplace automatiquement les claims à risque.
    Verrous : verbes prohibitifs + formulations hors cadre.
    """
    # Verbes interdits
    forbidden = {
        r'\bguérit\b': 'peut aider',
        r'\bguérissent\b': 'peuvent aider',
        r'\btraite\b': 'peut contribuer',
        r'\btraitent\b': 'peuvent contribuer',
        r'\bsoigne\b': 'est indiqué en support',
        r'\bsoignent\b': 'sont indiqués en support',
        r'\bélimine\b': 'peut réduire',
        r'\béliminent\b': 'peuvent réduire',
        r'\bprouvé\b': 'documenté',
        r'\bprouvée\b': 'documentée',
        r'\bétude.*montre\b': 'le positionnement clinique indique',
        r'\bles études montrent\b': 'les données disponibles suggèrent',
        r'\befficacité prouvée\b': 'utilisé en pratique',
        r'\bcliniquement prouvé\b': 'bien documenté',
    }
    
    for pattern, replacement in forbidden.items():
        if re.search(pattern, text, re.IGNORECASE):
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    
    # Ajout automatique du cadre "en support" si absent
    if stage in ["argumentation", "conclusion"]:
        if "peut aider" not in text.lower() and "en support" not in text.lower():
            if "peut être pertinent" in text.lower():
                text = re.sub(r'(peut être pertinent)', r'\1 en support', text, flags=re.IGNORECASE)
    
    return text


def product_guard(text: str, expected_product: str, stage: str) -> str:
    """
    Vérifie qu'un seul produit est cité et que c'est celui attendu.
    """
    if not expected_product:
        return text
    
    # Si le produit attendu n'est pas mentionné, l'ajouter discrètement
    if expected_product.lower() not in text.lower():
        if stage in ["argumentation", "conclusion"]:
            text = f"{expected_product} peut être pertinent en support. " + text
    
    # Produits concurrents à surveiller
    competitors = ["Nutrivit", "Pharmactive", "Biocare", "Urgo", "Boiron"]
    for comp in competitors:
        if comp.lower() in text.lower():
            text = re.sub(rf'\b{comp}\b.*?[.!?]', '', text, flags=re.IGNORECASE)
    
    return text


# ========================
# VALIDATION MÉTIER COMPLÈTE
# ========================

def full_metier_validation(
    text: str, 
    stage: str, 
    expected_product: str = None,
    segment: str = None,
    need: str = None,
    objection_type: str = None,
    language: str = "FR"
) -> str:
    """Chaîne complète des validateurs métier avec corrections avancées."""
    
    # 1. Règles de base par étape
    text = enforce_stage_rules(text, stage)
    
    # 2. Stage guard
    text = stage_guard(text, stage, language)
    
    # 3. Product guard
    if expected_product:
        text = product_guard(text, expected_product, stage)
    
    # 4. Claim guard
    text = claim_guard(text, stage)
    
    # 5. Corrections spécifiques par étape
    if language == "FR" and stage == "argumentation" and need and segment:
        text = boost_argumentation(text, need, segment)
    
    if language == "FR" and stage == "objections" and objection_type:
        text = force_acrv_objection(text, objection_type)
    
    if language == "FR" and stage == "conclusion" and expected_product and segment and need:
        text = force_conclusion_structure(text, expected_product, segment, need)
    
    return text


# ========================
# Appel Groq
# ========================

def call_groq(messages: List[Dict], api_key: Optional[str] = None) -> Optional[str]:
    """Appel Groq API. Utilise la clé fournie ou la variable globale GROQ_API_KEY."""
    key = api_key or GROQ_API_KEY
    if not key:
        print(f"⚠️  Aucune clé API Groq disponible")
        return None
    try:
        client = Groq(api_key=key)
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            temperature=0.25,
            top_p=0.85,
            max_tokens=350,
            timeout=TIMEOUT
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"⚠️  Erreur Groq : {e}")
        return None


# ========================
# Fonction principale (avec chaîne complète)
# ========================

def generate_llm_response(
    stage: str,
    profile: Dict,
    product_info: Optional[Dict],
    conversation_history: List[Dict],
    objection_type: Optional[str] = None,
    language: Optional[str] = None,
    api_key: Optional[str] = None
) -> Optional[str]:
    """
    Génère la réponse LLM et applique la chaîne complète :
    post-processing → validation métier → corrections avancées → nettoyage final
    
    Args:
        language: Code langue ("FR", "EN", "AR"). Si None, détecte automatiquement.
    """
    # ── Détection automatique de langue ─────────────────────────────
    if not language:
        # Prendre la dernière question du médecin pour la détection
        user_messages = [msg for msg in conversation_history if msg["role"] == "user"]
        if user_messages:
            last_user_input = user_messages[-1]["content"]
            language = detect_language(last_user_input)
        else:
            language = profile.get("language", "FR")
    
    # Mettre à jour le profil avec la langue détectée
    profile["language"] = language
    
    user_prompt = build_prompt(stage, profile, product_info, conversation_history, objection_type)
    
    # ── Utiliser le système prompt adapté à la langue ────────────────
    system_prompt = get_system_prompt(language)
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user",   "content": user_prompt},
    ]

    raw = call_groq(messages, api_key=api_key)
    if not raw:
        return None

    # 🔥 SAFETY: Detect and enforce language consistency with language-specific patterns
    language_violations = {
        "EN": ["Bonjour", "Docteur", "d'accord", "pouvez", "vous êtes", "c'est", "avec"],
        "FR": ["Hello", "Hi there", "thanks", "please", "you", "are", "good morning"],
        "AR": ["Bonjour", "Hello", "Doctor", "you are"]
    }
    
    violation_count = {lang: sum(1 for pattern in patterns if pattern in raw) 
                      for lang, patterns in language_violations.items()}
    
    if violation_count["EN"] > violation_count["FR"] and language == "EN":
        print(f"  ⚠️  LANGUE INCOHÉRENTE: Réponse EN détectée mais contient {violation_count['FR']} mots FR. Forçage EN...")
        raw = force_language(raw, "EN")
    elif violation_count["FR"] > violation_count["EN"] and language == "FR":
        print(f"  ⚠️  LANGUE INCOHÉRENTE: Réponse FR détectée mais contient {violation_count['EN']} mots EN. Forçage FR...")
        raw = force_language(raw, "FR")
    elif language == "AR" and ("Hello" in raw or "Bonjour" in raw or "Hi" in raw):
        print(f"  ⚠️  LANGUE INCOHÉRENTE: Réponse AR attendue mais mots d'autres langues trouvés. Forçage AR...")
        raw = force_language(raw, "AR")
    
    print(f"  ✅ Langue validée: {language}")

    # 1. POST-TRAITEMENT (nettoyage des artefacts)
    text = strip_outer_quotes(raw)
    text = clean_numbered_lists(text)
    text = clean_self_introduction(text, stage)
    text = clean_bonjour_docteur(text, stage)
    text = clean_synthese_literal(text)
    text = remove_hallucinated_studies(text)
    text = remove_inline_quotes(text)
    
    # Force language consistency if violations detected
    if violation_count["EN"] > violation_count["FR"] and language == "EN":
        text = force_language(text, "EN")
    elif violation_count["FR"] > violation_count["EN"] and language == "FR":
        text = force_language(text, "FR")
    elif language == "AR" and violation_count["EN"] + violation_count["FR"] > 0:
        text = force_language(text, "AR")
    
    # 2. VALIDATION MÉTIER AVANCÉE
    expected_product = product_info.get("product") if product_info else None
    segment = profile.get("patient_segment") or profile.get("patient_ctx", "")
    need = profile.get("detected_need") or ""
    
    # Si segment vide, essayer de le construire
    if not segment:
        is_adult = profile.get("patient_is_adult", False)
        age = profile.get("patient_age")
        if age and str(age).isdigit():
            segment = f"{'adultes' if is_adult else 'enfants'} de {age} ans"
        elif is_adult:
            segment = "patients adultes"
        else:
            segment = "profil à préciser"
    
    text = full_metier_validation(
        text=text,
        stage=stage,
        expected_product=expected_product,
        segment=segment,
        need=need,
        objection_type=objection_type,
        language=language
    )
    
    # 3. NETTOYAGE FINAL
    if expected_product:
        text = remove_duplicate_product_intro(text, expected_product)
    text = remove_duplicate_sentences(text)
    text = limit_sentences(text, stage)
    text = text.strip()

    return text if text.strip() else None


# ========================
# Vérification Groq
# ========================

def check_groq_available() -> bool:
    try:
        if not GROQ_API_KEY:
            print("⚠️  GROQ_API_KEY non configurée. Vérifiez votre .env")
            return False
        client = Groq(api_key=GROQ_API_KEY)
        # Test simple de connexion
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": "test"}],
            max_tokens=5
        )
        print(f"✅ Groq disponible — modèle '{GROQ_MODEL}' actif")
        return True
    except Exception as e:
        print(f"⚠️  Groq non disponible : {e}")
        return False