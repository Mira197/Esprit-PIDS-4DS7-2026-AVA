import pandas as pd
import json
import random

# =========================
# LOAD DATA
# =========================
df = pd.read_csv("ai_backend/data/vital_bo6_dataset.csv")

# 🔥 supprimer duplicats
df = df.drop_duplicates(subset=["transcript", "main_objection_type"])

print("Total rows:", len(df))
print("Unique transcripts:", df["transcript"].nunique())

data = []
seen = set()

# =========================
# RESPONSES VARIÉES
# =========================
responses = {
    "PRICE_OBJECTION": [
        "Je comprends votre préoccupation concernant le prix. Cependant, ce produit offre un excellent rapport coût/efficacité.",
        "Effectivement, le prix peut sembler élevé, mais il est justifié par ses bénéfices cliniques.",
        "Permettez-moi de vous expliquer la valeur thérapeutique du produit."
    ],
    "ASK_SAFETY": [
        "Votre question sur la sécurité est essentielle. Les études montrent une excellente tolérance.",
        "Le profil de sécurité est très rassurant avec peu d'effets secondaires.",
        "Les données cliniques confirment une bonne tolérance."
    ],
    "ASK_EFFICACY": [
        "Les études cliniques montrent une efficacité significative.",
        "Ce produit améliore clairement les résultats patients.",
        "Les données démontrent une efficacité supérieure."
    ],
    "CNAM_REIMBURSEMENT": [
        "Le remboursement CNAM est en cours d’évaluation.",
        "Des démarches sont en cours pour faciliter la prise en charge.",
        "Nous travaillons activement sur le remboursement."
    ],
    "STOCK_AVAILABILITY": [
        "Le produit est disponible chez les grossistes.",
        "Nous assurons une disponibilité continue.",
        "Le stock est actuellement accessible."
    ],
    "COMPETITOR_COMPARISON": [
        "Ce produit offre un meilleur profil que les alternatives.",
        "Il se distingue clairement des concurrents.",
        "Il apporte une réelle valeur ajoutée."
    ]
}

# =========================
# BUILD DATASET
# =========================
for _, row in df.iterrows():
    transcript = str(row["transcript"]).strip()
    objection = str(row["main_objection_type"]).strip()

    key = (transcript, objection)

    if key in seen:
        continue
    seen.add(key)

    # INPUT
    input_text = f"""
Analyse cette visite médicale:

{transcript}

Objection détectée: {objection}
"""

    # OUTPUT VARIÉ
    output_text = random.choice(
        responses.get(
            objection,
            [f"Je comprends votre préoccupation concernant {objection.lower()}."]
        )
    )

    data.append({
        "input": input_text.strip(),
        "output": output_text.strip()
    })

# =========================
# SAVE
# =========================
with open("ai_backend/fine_tune_data.json", "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print(f"✅ Dataset PRO généré: {len(data)} exemples")