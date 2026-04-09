# llm_engine.py - Moteur LLM dynamique via Ollama/Mistral
# BO2-compliant — corrections : guillemets, hallucination, synthèse, double phrase
# VERSION EXPERTE — post-processing + validation métier + corrections avancées
#C’est le moteur de génération de réponses avec Ollama/Mistral.
# C’est le module d’apprentissage adaptatif.
# Il analyse les sessions réussies pour :

# améliorer les réponses aux objections,
# adapter le style selon le type de médecin,
# mémoriser les argumentaires efficaces.
# Donc ce fichier sert à faire en sorte qu’ALIA s’améliore avec l’expérience.
import re
import requests
from typing import Dict, List, Optional

OLLAMA_URL   = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "mistral"
TIMEOUT      = 45


# ========================
# Prompt système ALIA
# ========================

SYSTEM_PROMPT = """Tu es ALIA, déléguée médicale virtuelle pour VITAL SA (compléments alimentaires et parapharmacie).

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
R8 : Langue = FR par défaut.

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
Pour récapituler : sur vos [PROFIL], [BÉNÉFICE CLÉ RETENU]. Seriez-vous d'accord pour le tester sur 2 à 3 patients correspondant à ce profil ? Je repasse dans deux semaines pour votre retour.
"""


# ========================
# Construction des prompts par étape
# ========================

def build_prompt(
    stage: str,
    profile: Dict,
    product_info: Optional[Dict],
    conversation_history: List[Dict],
    objection_type: Optional[str] = None
) -> str:

    need       = profile.get("detected_need", "un besoin de santé")
    style      = profile.get("style", "inconnu")
    specialty  = profile.get("specialty", "inconnu")
    language   = profile.get("language", "FR")
    is_adult   = profile.get("patient_is_adult", False)
    age        = profile.get("patient_age")
    time_press = profile.get("time_pressure", False)
    segment    = profile.get("patient_segment", "")

    # Segment patient précis
    if segment:
        patient_ctx = segment
    elif age and str(age).isdigit():
        patient_ctx = f"{'adultes' if is_adult else 'enfants'} de {age} ans"
    elif is_adult:
        patient_ctx = "patients adultes"
    else:
        patient_ctx = "profil à préciser"

    # Contexte produit (RAG)
    product_ctx = ""
    if product_info and product_info.get("found"):
        product_ctx = (
            f"\nPRODUIT : {product_info.get('product')}"
            f"\nBÉNÉFICES : {product_info.get('benefices', '')}"
            f"\nPOSOLOGIE : {product_info.get('posologie', 'selon recommandation')}"
        )

    # Historique récent
    recent = ""
    for msg in conversation_history[-6:]:
        role   = "Médecin" if msg["role"] == "user" else "ALIA"
        recent += f"{role}: {msg['content']}\n"

    time_note = "MÉDECIN PRESSÉ — 1 phrase max." if time_press else ""
    lang_note = {"AR": "Réponds en arabe dialectal tunisien.", "EN": "Respond in English.", "FR": ""}.get(language, "")

    # ─── INTRODUCTION ──────────────────────────────────────────────
    if stage == "introduction":
        return f"""{lang_note} {time_note}
Étape INTRODUCTION. Spécialité : {specialty}. Besoin : {need}.
Rédige exactement 2 phrases : présentation (ALIA + VITAL SA) + demande si c'est le bon moment.
Pas de guillemets. Ton sobre.
"""

    # ─── SONDAGE ───────────────────────────────────────────────────
    elif stage == "sondage":
        return f"""{lang_note} {time_note}
Étape SONDAGE.
INTERDIT : Bonjour Docteur. INTERDIT : se présenter. INTERDIT : guillemets.
INTERDIT ABSOLU : répéter "ALIA pour VITAL SA" ou toute phrase d'introduction.
Besoin : {need}.
Pose UNE question ouverte pour identifier le profil patient concret : âge, contexte clinique, situation.
1 phrase max. Commence directement par la question sans préambule.

EXEMPLE : Dans votre pratique, chez ces patients présentant {need}, quel est le profil le plus fréquent ?

RÉPONSE ATTENDUE (1 phrase, question uniquement) :
"""

    # ─── SYNTHÈSE ──────────────────────────────────────────────────
    elif stage == "synthese":
        return f"""{lang_note} {time_note}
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

    # ─── ARGUMENTATION ─────────────────────────────────────────────
    elif stage == "argumentation":
        style_tip = {
            "Analysant":  "Citer le mécanisme d'action du produit (uniquement ce qui est dans le contexte RAG, rien d'inventé).",
            "Promouvant": "Positionner comme référence sur ce segment.",
            "Facilitant": "Insister sur la simplicité de prise et l'observance.",
            "Contrôlant": "Mettre en avant le ciblage précis et la valeur usage.",
        }.get(style, "Adapter sobrement au profil.")

        return f"""{lang_note} {time_note}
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

    # ─── OBJECTIONS ────────────────────────────────────────────────
    elif stage == "objections":
        obj_labels = {
            "price":     "coût / prix",
            "time":      "manque de temps",
            "habit":     "habitudes / concurrent",
            "doubt":     "doute sur l'efficacité",
            "tolerance": "crainte d'intolérance",
            "safety":    "question de sécurité",
            "efficacy":  "manque de preuves",
        }
        obj_strategies = {
            "price":     "Repositionner sur valeur/usage. Proposer test 2–3 patients ciblés. Ne pas défendre le prix.",
            "doubt":     "Citer uniquement le positionnement clinique du contexte RAG. Pas d'étude inventée.",
            "tolerance": "Mettre en avant la tolérance digestive de la formule.",
            "habit":     "Identifier profil non couvert par solution actuelle. Proposer test ciblé.",
            "time":      "Ultra-bref : 1 bénéfice + laisser fiche + repasser.",
            "efficacy":  "Positionnement fonctionnel précis. En support uniquement, pas substitut.",
            "safety":    "Composition + absence CI connue + positionnement en support.",
        }
        obj_label    = obj_labels.get(objection_type or "", "objection terrain")
        obj_strategy = obj_strategies.get(objection_type or "", "Empathie + argument factuel du contexte RAG.")

        return f"""{lang_note} {time_note}
Étape GESTION D'OBJECTION ACRV.
INTERDIT : Bonjour Docteur. INTERDIT : se présenter. INTERDIT : guillemets.
INTERDIT ABSOLU : liste numérotée, étiquettes ("Accusé réception :", "Clarification :", "Réponse :", "Validation :"), chiffres inventés.
Type : {obj_label}. Stratégie : {obj_strategy}.
Style médecin : {style}.
{product_ctx}

Rédige EXACTEMENT 3 à 4 phrases très concises :
Phrase 1 : empathie brève (max 5 mots)
Phrase 2 : question courte de clarification (1 phrase, max 10 mots)
Phrase 3 : argument factuel du contexte RAG (1 phrase, max 15 mots)
Phrase 4 : question fermée de validation (1 phrase, max 8 mots)

EXEMPLE pour objection prix :
"Je comprends. Sur quel critère le coût est-il un frein ? Le rapport valeur/usage est favorable sur ce profil ciblé. Seriez-vous d'accord pour le tester ?"
"""

    # ─── CONCLUSION ────────────────────────────────────────────────
    elif stage == "conclusion":
        return f"""{lang_note} {time_note}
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
"Pour récapituler : sur vos adultes en stress chronique présentant fatigue, le Vitonic Zinc Vit.D3 peut être pertinent en support avec une prise simple. Seriez-vous d'accord pour le tester sur 2 à 3 patients correspondant à ce profil ? Je repasse dans deux semaines pour votre retour."

Pas d'enthousiasme. Ton sobre.
"""

    else:
        return f"""{lang_note}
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
            f"Je repasse dans deux semaines pour votre retour."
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

def stage_guard(text: str, stage: str) -> str:
    """
    Vérifie que la réponse correspond à l'étape attendue.
    Si incohérence majeure → fallback sécurisé.
    """
    text_lower = text.lower()
    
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
            text += " Je repasse dans deux semaines pour votre retour."
    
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
    objection_type: str = None
) -> str:
    """Chaîne complète des validateurs métier avec corrections avancées."""
    
    # 1. Règles de base par étape
    text = enforce_stage_rules(text, stage)
    
    # 2. Stage guard
    text = stage_guard(text, stage)
    
    # 3. Product guard
    if expected_product:
        text = product_guard(text, expected_product, stage)
    
    # 4. Claim guard
    text = claim_guard(text, stage)
    
    # 5. Corrections spécifiques par étape
    if stage == "argumentation" and need and segment:
        text = boost_argumentation(text, need, segment)
    
    if stage == "objections" and objection_type:
        text = force_acrv_objection(text, objection_type)
    
    if stage == "conclusion" and expected_product and segment and need:
        text = force_conclusion_structure(text, expected_product, segment, need)
    
    return text


# ========================
# Appel Ollama / Mistral
# ========================

def call_ollama(messages: List[Dict]) -> Optional[str]:
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model":    OLLAMA_MODEL,
                "messages": messages,
                "stream":   False,
                "options": {
                    "temperature": 0.25,
                    "top_p":       0.85,
                    "num_predict": 350,
                }
            },
            timeout=TIMEOUT
        )
        response.raise_for_status()
        data = response.json()
        return data.get("message", {}).get("content", "").strip()
    except requests.exceptions.ConnectionError:
        print("⚠️  Ollama non disponible. Vérifiez : `ollama serve`")
        return None
    except requests.exceptions.Timeout:
        print("⚠️  Ollama timeout.")
        return None
    except Exception as e:
        print(f"⚠️  Erreur Ollama : {e}")
        return None


# ========================
# Fonction principale (avec chaîne complète)
# ========================

def generate_llm_response(
    stage: str,
    profile: Dict,
    product_info: Optional[Dict],
    conversation_history: List[Dict],
    objection_type: Optional[str] = None
) -> Optional[str]:
    """
    Génère la réponse LLM et applique la chaîne complète :
    post-processing → validation métier → corrections avancées → nettoyage final
    """
    user_prompt = build_prompt(stage, profile, product_info, conversation_history, objection_type)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user",   "content": user_prompt},
    ]

    raw = call_ollama(messages)
    if not raw:
        return None

    # 1. POST-TRAITEMENT (nettoyage des artefacts)
    text = strip_outer_quotes(raw)
    text = clean_numbered_lists(text)
    text = clean_self_introduction(text, stage)
    text = clean_bonjour_docteur(text, stage)
    text = clean_synthese_literal(text)
    text = remove_hallucinated_studies(text)
    text = remove_inline_quotes(text)
    
    # 2. VALIDATION MÉTIER AVANCÉE
    expected_product = product_info.get("product") if product_info else None
    segment = profile.get("patient_segment") or profile.get("patient_ctx", "")
    need = profile.get("detected_need", "")
    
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
        objection_type=objection_type
    )
    
    # 3. NETTOYAGE FINAL
    if expected_product:
        text = remove_duplicate_product_intro(text, expected_product)
    text = remove_duplicate_sentences(text)
    text = limit_sentences(text, stage)
    text = text.strip()

    return text if text.strip() else None


# ========================
# Vérification Ollama
# ========================

def check_ollama_available() -> bool:
    try:
        r      = requests.get("http://localhost:11434/api/tags", timeout=3)
        models = [m["name"] for m in r.json().get("models", [])]
        if any(OLLAMA_MODEL in m for m in models):
            print(f"✅ Ollama disponible — modèle '{OLLAMA_MODEL}' chargé")
            return True
        print(f"⚠️  Ollama actif mais '{OLLAMA_MODEL}' absent. Lancez : `ollama pull {OLLAMA_MODEL}`")
        return False
    except Exception:
        print("⚠️  Ollama non disponible. Mode fallback activé.")
        print(f"   Pour activer : installez Ollama puis `ollama pull {OLLAMA_MODEL}`")
        return False