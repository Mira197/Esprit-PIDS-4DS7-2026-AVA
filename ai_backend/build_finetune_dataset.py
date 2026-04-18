import json
import random
import re
import pandas as pd

# =========================
# CONFIG
# =========================
INPUT_CSV = "ai_backend/data/vital_bo6_dataset.csv"
OUTPUT_JSON = "ai_backend/fine_tune_data.json"
MIN_TRANSCRIPT_LEN = 30
RANDOM_SEED = 42

random.seed(RANDOM_SEED)

# =========================
# HELPERS
# =========================
def clean_text(text: str) -> str:
    if pd.isna(text):
        return ""
    text = str(text)
    text = text.replace("\r", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text

def normalize_label(label: str) -> str:
    label = clean_text(label).upper()
    mapping = {
        "PRICE": "PRICE_OBJECTION",
        "COST": "PRICE_OBJECTION",
        "ASK_SAFETY": "ASK_SAFETY",
        "SAFETY": "ASK_SAFETY",
        "ASK_EFFICACY": "ASK_EFFICACY",
        "EFFICACY": "ASK_EFFICACY",
        "CNAM": "CNAM_REIMBURSEMENT",
        "REIMBURSEMENT": "CNAM_REIMBURSEMENT",
        "STOCK": "STOCK_AVAILABILITY",
        "STOCK_AVAILABILITY": "STOCK_AVAILABILITY",
        "COMPETITOR_COMPARISON": "COMPETITOR_COMPARISON",
    }
    return mapping.get(label, label)

def build_input(transcript: str, objection: str) -> str:
    return f"""Tu analyses une visite médicale entre un délégué médical et un médecin.

Transcript :
{transcript}

Type d'objection principal :
{objection}

Donne une réponse professionnelle du délégué médical, en français clair, concise et crédible.
"""

def build_output(objection: str) -> str:
    templates = {
        "PRICE_OBJECTION": [
            """Je comprends votre préoccupation concernant le prix, docteur.

Cependant, ce produit offre un bon rapport efficacité/coût grâce à ses bénéfices cliniques et à sa valeur thérapeutique. À long terme, il peut améliorer la prise en charge du patient et justifier son positionnement.""",
            """Je comprends votre remarque sur le prix.

Notre objectif n’est pas seulement de proposer un produit, mais une solution efficace avec une vraie valeur clinique pour vos patients. C’est cette efficacité et cette qualité de tolérance qui expliquent son positionnement.""",
            """C’est une objection tout à fait légitime.

Même si le prix peut sembler élevé au départ, il faut aussi considérer le bénéfice global pour le patient, la qualité du produit et la valeur ajoutée qu’il apporte dans votre pratique."""
        ],

        "ASK_SAFETY": [
            """Votre question sur la sécurité est essentielle, docteur.

Les données disponibles montrent un bon profil de tolérance, avec peu d’effets indésirables rapportés. Cela permet d’utiliser le produit avec davantage de confiance chez les patients adaptés.""",
            """Je comprends votre préoccupation concernant la sécurité.

Les études et le retour d’expérience mettent en avant une bonne tolérance générale. Le produit a été conçu pour apporter une efficacité intéressante tout en gardant un profil de sécurité rassurant.""",
            """C’est un point important.

Le produit présente un profil de sécurité satisfaisant, avec une tolérance bien documentée. Cela facilite son intégration dans une prise en charge raisonnée du patient."""
        ],

        "ASK_EFFICACY": [
            """Concernant l’efficacité, les résultats cliniques sont encourageants.

Le produit montre une amélioration pertinente dans cette indication, avec un bénéfice concret pour les patients. C’est justement cet aspect qui le différencie dans la pratique.""",
            """Votre question sur l’efficacité est tout à fait pertinente.

Les données disponibles soutiennent un réel intérêt thérapeutique, avec des résultats cliniques qui justifient son utilisation dans les cas appropriés.""",
            """Sur le plan de l’efficacité, le produit apporte une réponse solide.

Les études mettent en avant un bénéfice mesurable, ce qui permet d’envisager son utilisation avec plus de confiance dans votre pratique."""
        ],

        "CNAM_REIMBURSEMENT": [
            """Concernant la prise en charge CNAM, c’est un point important pour l’adhésion du patient.

Des démarches sont en cours pour améliorer l’accès et faciliter la prise en charge. En attendant, nous continuons à accompagner les professionnels avec les informations disponibles.""",
            """Je comprends votre question sur le remboursement CNAM.

La prise en charge reste un enjeu majeur, et des actions sont engagées pour améliorer l’accessibilité du produit. Nous suivons ce point de près.""",
            """Vous avez raison de soulever la question du remboursement.

C’est un facteur clé pour le patient, et nous travaillons sur ce sujet afin de favoriser une meilleure accessibilité au produit."""
        ],

        "STOCK_AVAILABILITY": [
            """Concernant la disponibilité, le produit est accessible via nos circuits habituels.

Nous faisons le nécessaire pour maintenir une continuité d’approvisionnement, afin d’éviter les ruptures et de sécuriser la prescription.""",
            """La disponibilité du produit est bien prise en compte.

Nous travaillons avec nos partenaires pour assurer un stock régulier et permettre un accès fluide pour vos patients.""",
            """Sur le plan du stock, nous veillons à maintenir une bonne disponibilité.

L’objectif est de garantir la continuité de la prise en charge et d’éviter les problèmes d’approvisionnement."""
        ],

        "COMPETITOR_COMPARISON": [
            """Par rapport aux alternatives, ce produit se distingue par son profil global.

Il associe un intérêt clinique, une bonne tolérance et une vraie valeur d’usage, ce qui peut représenter un avantage dans votre pratique.""",
            """La comparaison avec les concurrents est tout à fait légitime.

Ce produit apporte une valeur ajoutée grâce à son positionnement, ses bénéfices cliniques et son profil de tolérance, ce qui le rend pertinent dans certaines situations.""",
            """Face aux alternatives existantes, ce produit présente des arguments différenciants.

C’est surtout la combinaison entre efficacité, tolérance et bénéfice patient qui fait sa force."""
        ],
    }

    default_templates = [
        """Je comprends votre préoccupation, docteur.

Permettez-moi de vous apporter des éléments concrets et utiles pour votre pratique, en tenant compte du bénéfice patient et de la valeur clinique du produit.""",
        """Votre remarque est tout à fait pertinente.

L’objectif est de vous apporter une réponse claire, fondée sur les données disponibles et adaptée à la réalité du terrain."""
    ]

    return random.choice(templates.get(objection, default_templates))

# =========================
# LOAD DATA
# =========================
df = pd.read_csv(INPUT_CSV)

required_cols = ["transcript", "main_objection_type"]
for col in required_cols:
    if col not in df.columns:
        raise ValueError(f"Colonne manquante dans le CSV : {col}")

df["transcript"] = df["transcript"].apply(clean_text)
df["main_objection_type"] = df["main_objection_type"].apply(normalize_label)

# enlever lignes invalides
df = df[df["transcript"].str.len() >= MIN_TRANSCRIPT_LEN]
df = df[df["main_objection_type"].str.len() > 0]

# enlever doublons
df = df.drop_duplicates(subset=["transcript", "main_objection_type"]).reset_index(drop=True)

print("Total rows after cleaning:", len(df))
print("Unique transcripts:", df["transcript"].nunique())

# =========================
# BUILD DATASET
# =========================
data = []

for _, row in df.iterrows():
    transcript = row["transcript"]
    objection = row["main_objection_type"]

    input_text = build_input(transcript, objection)
    output_text = build_output(objection)

    data.append({
        "input": input_text,
        "output": output_text
    })

# =========================
# SAVE
# =========================
with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print(f"✅ Dataset fine-tuning généré: {len(data)} exemples")