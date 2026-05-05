"""
ALIA v2 — Interface Streamlit — Simulation Visite Médicale Vocale
STT : Groq Whisper API (~1s, même clé que LLM, aucun téléchargement)
      Fallback : SpeechRecognition + Google STT (gratuit, léger)
TTS : gTTS (Google, léger)
LLM : Groq llama-3.1-8b-instant
"""

import streamlit as st
import os, json, re, base64, io
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

# ── Imports optionnels ────────────────────────────────────────────────────────
try:
    from groq import Groq
    GROQ_OK = True
except ImportError:
    GROQ_OK = False

try:
    from gtts import gTTS
    TTS_OK = True
except ImportError:
    TTS_OK = False

try:
    import speech_recognition as sr
    SR_OK = True
except ImportError:
    SR_OK = False

# ══════════════════════════════════════════════════════════════════════════════
# PAGE CONFIG
# ══════════════════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="ALIA — Visite Médicale",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;700&family=DM+Sans:wght@300;400;500&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }

.alia-logo {
    font-family: 'Syne', sans-serif; font-size: 26px; font-weight: 700;
    background: linear-gradient(135deg, #22c485, #3b6de8);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text;
}
.alia-sub { font-size: 12px; color: #888; margin-bottom: 16px; }

.stage-bar { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 16px; }
.stage-pill {
    padding: 4px 12px; border-radius: 20px; font-size: 11px; font-weight: 600;
    letter-spacing: 0.06em; text-transform: uppercase; border: 1px solid;
}
.stage-done   { background: rgba(26,155,107,0.15); color: #22c485; border-color: rgba(34,196,133,0.3); }
.stage-active { background: rgba(59,109,232,0.15); color: #5a85f0; border-color: rgba(90,133,240,0.3); }
.stage-future { background: rgba(255,255,255,0.04); color: #555; border-color: rgba(255,255,255,0.08); }

.msg-alia {
    background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
    border-radius: 12px; border-top-left-radius: 3px;
    padding: 14px 16px; margin: 6px 0; font-size: 14px; line-height: 1.65;
}
.msg-doctor {
    background: rgba(59,109,232,0.1); border: 1px solid rgba(90,133,240,0.2);
    border-radius: 12px; border-top-right-radius: 3px;
    padding: 14px 16px; margin: 6px 0 6px 40px;
    font-size: 14px; line-height: 1.65; text-align: right;
}
.msg-label { font-size: 10px; letter-spacing: 0.08em; text-transform: uppercase; color: #555; margin-bottom: 4px; font-weight: 600; }

.profile-card { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 10px; padding: 10px 12px; margin-bottom: 8px; }
.profile-label { font-size: 10px; color: #666; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 3px; }
.profile-value { font-size: 13px; font-weight: 500; color: #f0f0f5; }
.pv-green { color: #22c485; } .pv-blue { color: #5a85f0; }

.product-card { background: rgba(26,155,107,0.08); border: 1px solid rgba(34,196,133,0.2); border-radius: 10px; padding: 14px; margin: 8px 0; }
.product-name { font-family: 'Syne', sans-serif; font-size: 14px; font-weight: 700; color: #22c485; margin-bottom: 4px; }
.product-detail { font-size: 12px; color: #8b8fa8; line-height: 1.5; }

.score-big { font-family: 'Syne', sans-serif; font-size: 48px; font-weight: 700; text-align: center; line-height: 1; margin: 8px 0; }
.score-high { color: #22c485; } .score-med { color: #d4920f; } .score-low { color: #d44; }

.obj-tag { display: inline-block; padding: 3px 10px; border-radius: 20px; font-size: 11px; font-weight: 500; background: rgba(212,146,15,0.15); color: #d4920f; border: 1px solid rgba(212,146,15,0.3); margin: 2px; }

.stt-box { background: rgba(34,196,133,0.08); border: 1px solid rgba(34,196,133,0.2); border-radius: 10px; padding: 10px 14px; margin: 8px 0; font-size: 13px; color: #22c485; }

.crm-row { display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 13px; }
.crm-label { color: #666; } .crm-val { color: #f0f0f5; font-weight: 500; }

.sent-track { height: 5px; background: rgba(255,255,255,0.08); border-radius: 3px; overflow: hidden; margin-top: 4px; }
.sent-fill  { height: 100%; border-radius: 3px; }

#MainMenu, footer, header { visibility: hidden; }
.block-container { padding-top: 1rem !important; }
div[data-testid="stSidebarContent"] { background: #0e101a; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# SESSION STATE
# ══════════════════════════════════════════════════════════════════════════════

def init_state():
    defaults = {
        "stage": "introduction",
        "history": [],
        "profile": {
            "specialty": "inconnu", "style": "inconnu", "soncas": [],
            "language": "FR", "detected_need": None, "patient_segment": None,
            "patient_is_adult": False, "sentiment_score": 0.0,
            "objections_handled": 0, "time_pressure": False, "turn_count": 0,
        },
        "product": None,
        "objections": [],
        "stages_done": {"introduction"},
        "score": 0.0, "xp": 0,
        "engagement": False,
        "response_count": 0, "llm_count": 0,
        "tts_audio": None,
        "pending_text": "",
        "last_audio_key": None,   # évite de re-transcrire le même audio
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTES
# ══════════════════════════════════════════════════════════════════════════════

STAGES = ["introduction", "sondage", "synthese", "argumentation", "objections", "conclusion"]
STAGE_LABELS = {
    "introduction": "Introduction", "sondage": "Sondage", "synthese": "Synthèse",
    "argumentation": "Argument.", "objections": "Objections", "conclusion": "Conclusion",
}

FALLBACK_PRODUCTS = {
    "fatigue":             {"name": "Vitonic Zinc Vit.D3 30 Gél.",   "benefice": "Zinc + vitamine D3, support de la fatigue fonctionnelle."},
    "fatigue chronique":   {"name": "Vitonic Zinc Vit.D3 30 Gél.",   "benefice": "Zinc + D3, support de la fatigue persistante."},
    "carence en fer":      {"name": "FerBiotic Gélules",              "benefice": "Fer + probiotiques, excellente tolérance intestinale."},
    "stress":              {"name": "Oligovit Magnésium",              "benefice": "Magnésium + B6, action relaxante naturelle."},
    "stress chronique":    {"name": "Oligovit Magnésium",              "benefice": "Magnésium + B6, stress chronique professionnel."},
    "immunité":            {"name": "Vitonic Zinc Vit.D3 30 Gél.",   "benefice": "Zinc + D3, soutien immunitaire et antioxydant."},
    "toux sèche":          {"name": "Plantexil Toux Sèche Adulte SS", "benefice": "Formule végétale sans sucre, calme les voies respiratoires."},
    "toux grasse":         {"name": "Plantexil Toux Grasse Adulte",   "benefice": "Fluidifie les sécrétions bronchiques."},
    "toux":                {"name": "Plantexil Toux Sèche Adulte SS", "benefice": "Support voies respiratoires, sans sucre."},
    "troubles du sommeil": {"name": "LV Mélatonuit",                  "benefice": "Mélatonine naturelle, favorise l'endormissement."},
}

OBJECTION_LABELS = {
    "price": "💰 Prix", "doubt": "🤔 Doute", "tolerance": "⚠️ Tolérance",
    "habit": "🔄 Habitudes", "time": "⏱️ Temps", "efficacy": "📊 Preuves", "safety": "🛡️ Sécurité",
}

SONCAS_MAP = {
    "Analysant": ["Sécurité", "Confort"], "Promouvant": ["Orgueil", "Notoriété"],
    "Facilitant": ["Confort", "Sympathie"], "Contrôlant": ["Argent", "Orgueil"],
}

VALIDATION_WORDS = ["oui", "d'accord", "ok", "exact", "correct", "effectivement",
                    "tout à fait", "absolument", "pourquoi pas", "allez-y", "bien sûr"]


# ══════════════════════════════════════════════════════════════════════════════
# STT ─ Groq Whisper API  (≈1s)  +  Google fallback
# ══════════════════════════════════════════════════════════════════════════════

def stt_groq_whisper(audio_bytes: bytes, lang: str, api_key: str) -> tuple[str, str]:
    """
    Groq Whisper API — ultra-rapide, même clé que le LLM.
    Modèle : whisper-large-v3-turbo (~0.8s pour 10s d'audio).
    Aucun téléchargement local. Gratuit jusqu'à 2000 req/jour.
    """
    if not GROQ_OK or not api_key:
        return "", ""
    try:
        client = Groq(api_key=api_key)
        lang_map = {"FR": "fr", "EN": "en", "AR": "ar"}
        resp = client.audio.transcriptions.create(
            file=("audio.wav", audio_bytes),
            model="whisper-large-v3-turbo",
            language=lang_map.get(lang, "fr"),
            response_format="text",
        )
        text = resp.strip() if isinstance(resp, str) else getattr(resp, "text", "").strip()
        return text, "🚀 Groq Whisper"
    except Exception as e:
        return "", str(e)[:80]


def stt_google_fallback(audio_bytes: bytes, lang: str) -> tuple[str, str]:
    """Google STT via SpeechRecognition — gratuit, aucun téléchargement."""
    if not SR_OK:
        return "", "SpeechRecognition non installé"
    try:
        lang_map = {"FR": "fr-FR", "EN": "en-US", "AR": "ar-SA"}
        recognizer = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(audio_bytes)) as src:
            audio_data = recognizer.record(src)
        text = recognizer.recognize_google(audio_data, language=lang_map.get(lang, "fr-FR"))
        return text.strip(), "🌐 Google STT"
    except sr.UnknownValueError:
        return "", "Audio non reconnu"
    except Exception as e:
        return "", str(e)[:80]


def transcribe(audio_bytes: bytes, lang: str, api_key: str) -> tuple[str, str]:
    """Pipeline : Groq Whisper → Google → échec."""
    if api_key and GROQ_OK:
        text, method = stt_groq_whisper(audio_bytes, lang, api_key)
        if text:
            return text, method
    text, method = stt_google_fallback(audio_bytes, lang)
    if text:
        return text, method
    return "", f"❌ Échec — {method}"


# ══════════════════════════════════════════════════════════════════════════════
# TTS ─ gTTS (léger, aucun modèle local)
# ══════════════════════════════════════════════════════════════════════════════

def tts_generate(text: str, lang: str) -> bytes | None:
    if not TTS_OK or not text:
        return None
    try:
        lang_map = {"FR": "fr", "EN": "en", "AR": "ar"}
        tts = gTTS(text=text, lang=lang_map.get(lang, "fr"), slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except Exception:
        return None


def autoplay_audio(audio_bytes: bytes):
    b64 = base64.b64encode(audio_bytes).decode()
    st.markdown(
        f'<audio autoplay style="display:none"><source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>',
        unsafe_allow_html=True
    )


# ══════════════════════════════════════════════════════════════════════════════
# DÉTECTION profil
# ══════════════════════════════════════════════════════════════════════════════

def detect_lang_kw(text: str) -> str:
    if sum(1 for c in text if '\u0600' <= c <= '\u06FF') > 3:
        return "AR"
    en = ["the ", "what ", "how ", "i ", "you ", "doctor", "patients", "does", "my "]
    return "EN" if sum(1 for w in en if w in text.lower()) >= 2 else "FR"


def detect_profile(text: str) -> dict:
    p   = {**st.session_state.profile}
    msg = text.lower()
    p["language"] = detect_lang_kw(text)

    for spec, kws in {
        "Pediatrician": ["pédiatr", "bébé", "nourrisson", "enfant"],
        "Gynecologist":  ["grossesse", "enceinte", "allaitement", "gynéco"],
        "Cardiologist":  ["cœur", "coeur", "cardio", "tension"],
        "Pulmonologist": ["toux", "poumon", "bronchite", "asthme"],
        "Pharmacist":    ["pharmacie", "officine", "pharmacien"],
        "General Practitioner": ["généraliste", "médecin traitant", "cabinet"],
    }.items():
        if any(k in msg for k in kws):
            p["specialty"] = spec; break

    for sty, kws in {
        "Analysant":  ["étude", "preuve", "données", "clinique", "mécanisme"],
        "Promouvant": ["innovant", "premier", "meilleur", "référence"],
        "Facilitant": ["simple", "confort", "sécurité", "observance", "facile"],
        "Contrôlant": ["prix", "coût", "budget", "rapport", "résultat"],
    }.items():
        if any(k in msg for k in kws):
            p["style"] = sty; p["soncas"] = SONCAS_MAP.get(sty, []); break

    if not p["detected_need"]:
        for need, kws in [
            ("toux sèche",   ["toux sèche", "toux seche"]),
            ("toux grasse",  ["toux grasse"]),
            ("toux",         ["toux"]),
            ("carence en fer", ["fer", "anémie"]),
            ("fatigue chronique", ["fatigue chronique"]),
            ("fatigue",      ["fatigue"]),
            ("stress chronique", ["stress chronique"]),
            ("stress",       ["stress"]),
            ("immunité",     ["immunité", "immunite", "défenses"]),
            ("troubles du sommeil", ["sommeil", "insomnie"]),
        ]:
            if any(k in msg for k in kws):
                p["detected_need"] = need; break

    if not p["patient_segment"]:
        for seg, kws in [
            ("adultes en surcharge professionnelle", ["surcharge", "burnout"]),
            ("patients seniors",  ["senior", "âgé", "personnes âgées"]),
            ("patients sportifs", ["sportif", "sport"]),
            ("enfants",           ["enfant", "pédiatrique", "bébé"]),
            ("femmes en post-partum", ["post-partum", "allaitement"]),
            ("patients adultes",  ["adulte"]),
        ]:
            if any(k in msg for k in kws):
                p["patient_segment"] = seg; break

    if "adulte" in msg: p["patient_is_adult"] = True
    if any(w in msg for w in ["pas le temps", "pressé", "vite"]): p["time_pressure"] = True

    pos_w = ["oui", "d'accord", "ok", "parfait", "bon", "bien", "merci", "exact"]
    neg_w = ["non", "pas", "problème", "cher", "trop", "doute", "sceptique"]
    ps = sum(1 for w in pos_w if w in msg)
    ng = sum(1 for w in neg_w if w in msg)
    p["sentiment_score"] = (ps - ng) / (ps + ng) if (ps + ng) > 0 else 0.0
    p["turn_count"] = p.get("turn_count", 0) + 1
    return p


def detect_objection(text: str) -> str | None:
    msg = text.lower()
    if any(w in msg for w in ["cher", "prix", "cout", "coût", "remboursé"]): return "price"
    if any(w in msg for w in ["intolérance", "nausée", "digestion"]):         return "tolerance"
    if any(w in msg for w in ["pas convaincu", "sceptique", "doute"]):       return "doubt"
    if any(w in msg for w in ["habitudes", "déjà", "utilise", "concurrent"]): return "habit"
    if any(w in msg for w in ["pas le temps", "pressé", "vite"]):            return "time"
    if any(w in msg for w in ["efficacité", "marche", "preuve"]):            return "efficacy"
    if any(w in msg for w in ["effet secondaire", "danger", "risque"]):       return "safety"
    return None


def advance_stage(user_msg: str) -> str:
    msg     = user_msg.lower()
    is_val  = any(w in msg for w in VALIDATION_WORDS)
    has_obj = bool(detect_objection(user_msg))
    s       = st.session_state.stage

    if s == "introduction" and is_val: return "sondage"
    if s == "sondage":
        kws = ["patient", "adulte", "enfant", "fatigue", "stress", "toux", "profil", "an", "ans"]
        if any(w in msg for w in kws) or st.session_state.profile["turn_count"] > 1:
            return "synthese"
    if s == "synthese" and is_val:      return "argumentation"
    if s == "argumentation":
        if has_obj: return "objections"
        if is_val:  return "conclusion"
    if s == "objections":
        if has_obj: return "objections"
        if is_val:  return "conclusion"
    return s


# ══════════════════════════════════════════════════════════════════════════════
# LLM ─ Groq + templates fallback
# ══════════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPTS = {
    "FR": """Tu es ALIA, déléguée médicale virtuelle pour VITAL SA (compléments alimentaires).
Ton sobre, médical, crédible. Vouvoiement strict. Jamais "je suis heureuse". Jamais mention d'être une IA.
RÈGLES : "Bonjour Docteur" UNIQUEMENT en introduction. Jamais de listes. Jamais de guillemets.
Jamais inventer une étude ou chiffre. Toujours "peut aider en support". Jamais "guérit", "traite".
2-3 phrases max sauf argumentation (4-5). UNIQUEMENT en français.""",

    "EN": """You are ALIA, virtual medical rep for VITAL SA (dietary supplements).
Sober, medical tone. Formal. Never "I'm happy". Never mention AI.
RULES: "Hello Doctor" ONLY in intro. No lists. No quotes. Never invent studies.
Always "can help as support". Max 2-3 sentences except argumentation (4-5). ONLY English.""",

    "AR": """أنتِ أليا، ممثلة طبية افتراضية لشركة VITAL SA. أسلوب رصين طبي.
لا تقولي "أنا سعيدة". لا تذكري أنك ذكاء اصطناعي.
"مرحبا دكتور" فقط في البداية. لا قوائم. لا اقتباسات. لا تختلقي دراسة. ردي بالعربية فقط.""",
}


def _build_stage_prompt(p: dict, prod: dict | None, stage: str) -> str:
    need     = p.get("detected_need") or "un besoin de santé"
    seg      = p.get("patient_segment") or ("patients adultes" if p.get("patient_is_adult") else "profil à préciser")
    lang     = p.get("language", "FR")
    sty      = p.get("style", "standard")
    time_n   = "MÉDECIN PRESSÉ — 1 phrase max." if p.get("time_pressure") else ""
    prod_ctx = f"\nPRODUIT: {prod['name']}\nBÉNÉFICES: {prod['benefice']}" if prod else ""

    return {
        "introduction": f"INTRODUCTION {lang}. {time_n}\n2 phrases: présentation ALIA+VITAL SA + demander si c'est le bon moment. Pas de guillemets.",
        "sondage":      f"SONDAGE {lang}. {time_n}\nINTERDIT: Bonjour Docteur.\nUNE question ouverte sur profil patient (âge, contexte). 1 phrase max.",
        "synthese":     f"SYNTHÈSE {lang}. {time_n}\nBesoin: {need}. Segment: {seg}.\nReformule ce que le médecin vient de dire. 2 phrases. Termine par question de confirmation.",
        "argumentation":f"ARGUMENTATION {lang}. {time_n}\nStyle: {sty}. Segment: {seg}. Besoin: {need}.{prod_ctx}\nINTERDIT: guillemets, listes, études inventées.\nProse 4-5 phrases: produit pertinent → avantage 1 → avantage 2 → posologie → question.",
        "objections":   f"OBJECTION ACRV {lang}. {time_n}{prod_ctx}\nINTERDIT: listes, guillemets, chiffres inventés.\n3-4 phrases: empathie → clarification → argument → validation.",
        "conclusion":   f"CONCLUSION {lang}. {time_n}{prod_ctx}\nSegment: {seg}. Besoin: {need}.\nINTERDIT: répéter l'intro, guillemets.\n2-3 phrases: récap → test 2-3 patients → annoncer repassage.",
    }.get(stage, "")


def call_groq_llm(user_msg: str, api_key: str) -> str | None:
    if not GROQ_OK or not api_key:
        return None
    p     = st.session_state.profile
    stage = st.session_state.stage
    prod  = st.session_state.product
    lang  = p.get("language", "FR")
    prompt = _build_stage_prompt(p, prod, stage) + f'\n\nMessage du médecin: "{user_msg}"'
    try:
        client = Groq(api_key=api_key)
        resp = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPTS.get(lang, SYSTEM_PROMPTS["FR"])},
                {"role": "user",   "content": prompt},
            ],
            temperature=0.25, top_p=0.85, max_tokens=350, timeout=25,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        return None


def post_process(text: str) -> str:
    text = text.strip().strip('"«»""')
    text = re.sub(r'(?m)^\s*\d+\.\s+', '', text)
    for lbl in ["Accusé réception", "Clarification", "Réponse", "Validation"]:
        text = re.sub(rf'(?i){lbl}\s*:', '', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def get_fallback(stage: str) -> str:
    p   = st.session_state.profile
    n   = p["detected_need"] or "le besoin identifié"
    seg = p["patient_segment"] or "patients adultes"
    pn  = st.session_state.product["name"] if st.session_state.product else "notre solution VITAL"
    return {
        "introduction": f"Bonjour Docteur, ALIA pour VITAL SA. Je serai très brève — un point pratique sur {n}. Est-ce le bon moment ?",
        "sondage":      f"Dans votre pratique, chez ces patients présentant {n}, quel est le profil le plus fréquent — âge, contexte ?",
        "synthese":     f"Vous rencontrez donc des {seg} présentant {n}, pour lesquels vous cherchez un support adapté. C'est bien ce profil ?",
        "argumentation":f"Sur vos {seg} présentant {n}, {pn} peut être pertinent en support. Premier avantage : action ciblée. Deuxième avantage : prise simple favorisant l'observance. Est-ce que ça correspond ?",
        "objections":   f"Je comprends votre vigilance. Sur quel aspect précis avez-vous le plus de questions ? {pn} est positionné en support fonctionnel, avec bonne tolérance. Est-ce que ça répond ?",
        "conclusion":   f"Pour récapituler : sur vos {seg} présentant {n}, {pn} peut être pertinent en support avec prise simple. Test sur 2 à 3 patients ?Je repasse pour votre retour.",
    }.get(stage, "Merci Docteur. Je repasserai pour votre retour.")


def generate_alia_response(user_msg: str, api_key: str) -> tuple[str, str]:
    raw = call_groq_llm(user_msg, api_key)
    if raw:
        return post_process(raw), "🤖 Groq LLM"
    return get_fallback(st.session_state.stage), "📝 Template"


# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

def compute_score() -> float:
    s = len(st.session_state.stages_done) * 1.5
    s += 3 if st.session_state.engagement else 0
    s += min(2, len(st.session_state.objections))
    s += 2 if st.session_state.product else 0
    s += max(0, st.session_state.profile["sentiment_score"] * 1.5)
    return round(min(10.0, max(0.0, s)), 1)


def process_input(user_msg: str, api_key: str, tts_on: bool):
    try:
        if not user_msg.strip():
            return

        st.session_state.profile = detect_profile(user_msg)

        new_stage = advance_stage(user_msg)
        if new_stage != st.session_state.stage:
            st.session_state.stage = new_stage
            st.session_state.stages_done.add(new_stage)

        obj = detect_objection(user_msg)
        if obj and st.session_state.stage in ["argumentation", "synthese", "objections"]:
            if obj not in st.session_state.objections:
                st.session_state.objections.append(obj)
            st.session_state.stage = "objections"
            st.session_state.stages_done.add("objections")
            st.session_state.profile["objections_handled"] += 1

        if st.session_state.stage == "argumentation" and not st.session_state.product:
            need = st.session_state.profile["detected_need"]
            st.session_state.product = FALLBACK_PRODUCTS.get(
                need, {"name": "VITAL Gamme Adulte", "benefice": "Action ciblée, bonne tolérance."})

        if st.session_state.stage == "conclusion":
            if any(w in user_msg.lower() for w in ["essayer", "test", "d'accord", "ok", "oui", "pourquoi pas"]):
                st.session_state.engagement = True

        st.session_state.history.append({
            "role": "user", "content": user_msg,
            "stage": st.session_state.stage, "ts": datetime.now().strftime("%H:%M"),
        })

        reply, source = generate_alia_response(user_msg, api_key)
        st.session_state.response_count += 1
        if "LLM" in source:
            st.session_state.llm_count += 1

        st.session_state.history.append({
            "role": "assistant", "content": reply,
            "stage": st.session_state.stage, "source": source,
            "ts": datetime.now().strftime("%H:%M"),
        })

        if tts_on:
            lang = st.session_state.profile.get("language", "FR")
            st.session_state.tts_audio = tts_generate(reply, lang)

        st.session_state.score = compute_score()
    except Exception as e:
        st.error(f"❌ Erreur : {str(e)[:100]}")
        import traceback
        print(f"[ERROR] process_input: {traceback.format_exc()}")


def reset_session():
    old_xp = st.session_state.xp + int(st.session_state.score * 10)
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    init_state()
    st.session_state.xp = old_xp


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown("### ⚙️ Configuration")

    api_key = st.text_input(
        "🔑 Clé API Groq",
        type="password",
        value=os.getenv("GROQ_API_KEY", ""),
        help="console.groq.com — utilisée pour le LLM ET le STT Whisper (même clé)"
    )
    doctor_name = st.text_input("👨‍⚕️ Médecin simulé", value="Dr. Martin")
    lang_choice = st.selectbox("🌍 Langue", ["FR 🇫🇷", "EN 🇬🇧", "AR 🇸🇦"])
    lang_code   = lang_choice.split()[0]
    st.session_state.profile["language"] = lang_code

    tts_on = st.toggle("🔊 Voix ALIA (TTS)", value=True)

    st.divider()

    # Badges statut
    groq_ok = bool(api_key and GROQ_OK)
    stt_label = "🚀 Groq Whisper" if groq_ok else ("🌐 Google STT" if SR_OK else "🎤 STT off")
    for label, ok in [("🤖 LLM", groq_ok), (stt_label, groq_ok or SR_OK)]:
        color = "#22c485" if ok else "#555"
        bg    = "rgba(34,196,133,0.15)" if ok else "rgba(255,255,255,0.05)"
        bd    = "rgba(34,196,133,0.3)" if ok else "rgba(255,255,255,0.08)"
        st.markdown(
            f'<div style="display:inline-block;padding:4px 10px;border-radius:20px;font-size:11px;'
            f'font-weight:600;background:{bg};color:{color};border:1px solid {bd};margin-bottom:4px;">'
            f'{label}</div>',
            unsafe_allow_html=True
        )

    if not groq_ok:
        st.caption("Sans clé Groq : LLM = templates terrain, STT = Google (si installé)")

    st.divider()

    # Profil
    p = st.session_state.profile
    st.markdown("**🔍 Profil médecin**")
    c1, c2 = st.columns(2)
    for col, (lbl, val, css) in zip([c1, c2, c1, c2], [
        ("Spécialité", p["specialty"] if p["specialty"] != "inconnu" else "—", ""),
        ("Style",      p["style"]     if p["style"]     != "inconnu" else "—", "pv-blue"),
        ("Besoin",     p["detected_need"] or "—",  "pv-green"),
        ("Segment",    p["patient_segment"] or "—", ""),
    ]):
        with col:
            st.markdown(f'<div class="profile-card"><div class="profile-label">{lbl}</div>'
                        f'<div class="profile-value {css}">{val}</div></div>', unsafe_allow_html=True)

    sent = p["sentiment_score"]
    sent_pct   = int((sent + 1) / 2 * 100)
    sent_color = "#22c485" if sent > 0.2 else "#d44" if sent < -0.2 else "#d4920f"
    sent_lbl   = "😊 Positif" if sent > 0.2 else "😟 Négatif" if sent < -0.2 else "😐 Neutre"
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;font-size:10px;color:#666;'
        f'text-transform:uppercase;margin-top:8px;"><span>Sentiment</span><span>{sent_lbl}</span></div>'
        f'<div class="sent-track"><div class="sent-fill" style="width:{sent_pct}%;background:{sent_color};"></div></div>',
        unsafe_allow_html=True
    )

    if p["soncas"]:
        tags = " ".join(f'<span class="obj-tag" style="background:rgba(59,109,232,0.12);color:#5a85f0;'
                        f'border-color:rgba(90,133,240,0.25);">{s}</span>' for s in p["soncas"])
        st.markdown(f"<div style='margin-top:10px;'>{tags}</div>", unsafe_allow_html=True)

    st.divider()

    if st.session_state.product:
        prod = st.session_state.product
        st.markdown(f'<div class="product-card"><div class="product-name">💊 {prod["name"]}</div>'
                    f'<div class="product-detail">{prod["benefice"]}</div></div>', unsafe_allow_html=True)
    st.divider()

    sc     = st.session_state.score
    sc_cls = "score-high" if sc >= 7 else "score-med" if sc >= 4 else "score-low"
    st.markdown(f'<div class="score-big {sc_cls}">{sc:.1f}'
                f'<span style="font-size:18px;color:#555;">/10</span></div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.metric("Étapes",    f"{len(st.session_state.stages_done)}/6")
        st.metric("Objections", len(st.session_state.objections))
    with c2:
        st.metric("Engagement", "✅" if st.session_state.engagement else "—")
        xp  = st.session_state.xp + int(sc * 10)
        lvl = "Débutant" if xp < 100 else "Intermédiaire" if xp < 300 else "Avancé" if xp < 600 else "Expert"
        st.metric("Niveau", lvl)

    if st.session_state.objections:
        st.markdown("**⚡ Objections**")
        st.markdown(" ".join(f'<span class="obj-tag">{OBJECTION_LABELS.get(o,o)}</span>'
                             for o in st.session_state.objections), unsafe_allow_html=True)
        st.markdown("")

    st.divider()
    if st.button("🔄 Nouvelle visite", use_container_width=True):
        reset_session(); st.rerun()

    if st.session_state.history:
        with st.expander("📋 CRM Compte-rendu"):
            stages_s = " → ".join(st.session_state.stages_done) or "—"
            next_a   = "Repasser dans 2 sem." if st.session_state.engagement else "Relancer sur profil précis"
            rows = [
                ("Médecin",     f"{doctor_name} ({p['specialty']})"),
                ("Besoin",      p["detected_need"] or "—"),
                ("Produit",     st.session_state.product["name"] if st.session_state.product else "—"),
                ("Étapes",      stages_s),
                ("Engagement",  "✅ Oui" if st.session_state.engagement else "❌ Non"),
                ("Score",       f"{sc:.1f}/10"),
                ("Next action", next_a),
            ]
            st.markdown("".join(
                f'<div class="crm-row"><span class="crm-label">{l}</span><span class="crm-val">{v}</span></div>'
                for l, v in rows), unsafe_allow_html=True)

            crm_data = {
                "timestamp": datetime.now().isoformat(), "doctor": doctor_name,
                "specialty": p["specialty"], "style": p["style"],
                "need": p["detected_need"], "segment": p["patient_segment"],
                "product": st.session_state.product["name"] if st.session_state.product else None,
                "objections": st.session_state.objections, "engagement": st.session_state.engagement,
                "score": sc, "stages": list(st.session_state.stages_done),
            }
            st.download_button(
                "⬇️ Exporter JSON", json.dumps(crm_data, indent=2, ensure_ascii=False),
                file_name=f"crm_{doctor_name}_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
                mime="application/json", use_container_width=True
            )


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

st.markdown('<div class="alia-logo">💊 ALIA</div>', unsafe_allow_html=True)
st.markdown('<div class="alia-sub">VITAL SA · Simulation Visite Médicale · BO2 terrain</div>', unsafe_allow_html=True)

# Barre d'étapes
stage_idx = STAGES.index(st.session_state.stage)
pills = '<div class="stage-bar">'
for i, s in enumerate(STAGES):
    cls = ("stage-done"   if (s in st.session_state.stages_done and i < stage_idx) else
           "stage-active" if s == st.session_state.stage else "stage-future")
    pills += f'<span class="stage-pill {cls}">{STAGE_LABELS[s]}</span>'
st.markdown(pills + '</div>', unsafe_allow_html=True)

# ── Historique ────────────────────────────────────────────────────────────────
if not st.session_state.history:
    st.markdown("""
    <div style="text-align:center;padding:60px 20px;">
        <div style="font-size:48px;margin-bottom:12px;opacity:0.35;">🎙️</div>
        <div style="font-size:15px;line-height:1.9;color:#666;max-width:420px;margin:auto;">
            <strong style="color:#888;">Médecin parle → Groq Whisper (~1s) → ALIA répond en audio</strong><br>
            <span style="font-size:13px;">Enregistrez votre voix ou tapez en tant que médecin</span>
        </div>
    </div>""", unsafe_allow_html=True)
else:
    for msg in st.session_state.history:
        role = msg["role"]; content = msg["content"]
        ts   = msg.get("ts", ""); stage = msg.get("stage", ""); source = msg.get("source", "")
        if role == "user":
            st.markdown(
                f'<div class="msg-label" style="text-align:right;color:#5a85f0;">{doctor_name} · {ts}</div>'
                f'<div class="msg-doctor">{content}</div>', unsafe_allow_html=True)
        else:
            src_s = f' · <span style="color:#444;font-size:10px;">{source}</span>' if source else ""
            st.markdown(
                f'<div class="msg-label">ALIA · {STAGE_LABELS.get(stage,stage)} · {ts}{src_s}</div>'
                f'<div class="msg-alia">{content}</div>', unsafe_allow_html=True)

if st.session_state.tts_audio and tts_on:
    autoplay_audio(st.session_state.tts_audio)
    st.session_state.tts_audio = None

st.divider()

# ── Zone d'entrée ─────────────────────────────────────────────────────────────
st.markdown("**🩺 Le médecin répond**")

tab_voice, tab_text = st.tabs(["🎤 Voix (Groq Whisper)", "⌨️ Texte"])

# ─── TAB VOIX ─────────────────────────────────────────────────────────────────
with tab_voice:
    stt_info = ("🚀 **Groq Whisper** (~1s) — même clé que le LLM, aucun modèle local"
                if groq_ok else
                "🌐 **Google STT** (fallback) — `pip install SpeechRecognition` requis" if SR_OK
                else "⚠️ Ajoutez une clé Groq ou installez SpeechRecognition pour la voix")
    st.caption(stt_info)

    audio_data = st.audio_input("🎤 Enregistrer", label_visibility="collapsed", key="recorder")

    if audio_data is not None:
        # Lire les bytes de l'objet UploadedFile
        audio_bytes = audio_data.read()
        # Identifiant unique basé sur le contenu (évite de re-transcrire)
        audio_id = hash(audio_bytes)

        if audio_id != st.session_state.last_audio_key and len(audio_bytes) > 2000:
            st.session_state.last_audio_key = audio_id
            with st.spinner("🔄 Transcription en cours…"):
                transcribed, method = transcribe(audio_bytes, lang_code, api_key)

            if transcribed:
                st.markdown(
                    f'<div class="stt-box">🎤 <strong>Transcrit ({method}) :</strong><br>{transcribed}</div>',
                    unsafe_allow_html=True
                )
                # Affiche le texte et propose d'envoyer
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    corrected_text = st.text_input(
                        "Corriger si besoin", value=transcribed, key="stt_edit")
                with col_b:
                    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                    if st.button("▶️ Envoyer", type="primary", key="send_stt"):
                        if not api_key or not api_key.strip():
                            st.error("❌ Clé API Groq requise!")
                        elif corrected_text.strip():
                            process_input(corrected_text, api_key, tts_on)
                            st.rerun()
                        else:
                            st.warning("Message vide!")
            else:
                st.warning(f"Audio non reconnu ({method}). Parlez plus fort ou tapez le message.")
        elif len(audio_bytes) <= 2000:
            st.info("Enregistrement trop court — parlez au moins 1-2 secondes.")

# ─── TAB TEXTE ────────────────────────────────────────────────────────────────
with tab_text:
    user_input = st.text_area(
        "Message",
        value=st.session_state.get("pending_text", ""),
        height=90,
        placeholder="Tapez le message du médecin…",
        label_visibility="collapsed",
        key="text_input_main"
    )
    col_send, col_clear = st.columns([5, 1])
    with col_send:
        if st.button("▶️ Envoyer", type="primary", use_container_width=True, key="send_text"):
            if not api_key or not api_key.strip():
                st.error("❌ Clé API Groq requise!")
            else:
                txt = (user_input or "").strip()
                if txt:
                    process_input(txt, api_key, tts_on)
                    st.session_state.pending_text = ""
                    st.rerun()
                else:
                    st.warning("Tapez un message.")
    with col_clear:
        if st.button("🗑️", use_container_width=True, key="clear_text"):
            st.session_state.pending_text = ""; st.rerun()

# ─── Suggestions rapides ──────────────────────────────────────────────────────
st.markdown("**Suggestions rapides :**")
suggests = [
    ("✅ Oui allez-y",     "Oui, allez-y, je vous écoute."),
    ("😴 Fatigue adultes", "J'ai beaucoup de patients adultes qui se plaignent de fatigue chronique liée au stress professionnel."),
    ("💰 Trop cher",       "Le problème c'est que ces produits sont souvent trop chers pour mes patients."),
    ("🤔 Pas convaincu",   "Je ne suis pas vraiment convaincu de l'efficacité de ces compléments."),
    ("✅ OK je teste",     "D'accord, je vais essayer sur 2-3 patients qui correspondent à ce profil."),
]
cols = st.columns(len(suggests))
for i, (lbl, txt) in enumerate(suggests):
    with cols[i]:
        if st.button(lbl, use_container_width=True, key=f"sug_{i}"):
            if not api_key or not api_key.strip():
                st.error("❌ Clé API Groq requise!")
            else:
                process_input(txt, api_key, tts_on)
                st.session_state.pending_text = ""
                st.rerun()

# ── Aide installation ─────────────────────────────────────────────────────────
missing = []
if not GROQ_OK: missing.append("groq")
if not TTS_OK:  missing.append("gTTS")
if not SR_OK:   missing.append("SpeechRecognition")
if missing:
    st.caption(f"💡 Modules manquants : `pip install {' '.join(missing)}`")