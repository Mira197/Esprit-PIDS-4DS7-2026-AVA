import json

# Load products
with open(r'C:\Users\elkou\OneDrive\Bureau\AVA\ai_backend\data\parapharmacie_vital_final_v2.json', 'r', encoding='utf-8') as f:
    products = json.load(f)

# Search for fever products
fever_products = []
for p in products:
    indications_text = str(p.get('indications', '')).lower()
    type_medical_text = str(p.get('type_medical', '')).lower()
    combined = indications_text + ' ' + type_medical_text
    
    if any(term in combined for term in ['fever', 'fièvre', 'temperature', 'antipyretic', 'anti-fever']):
        fever_products.append(p)

print(f'\n✅ Found {len(fever_products)} fever products in database:\n')
for i, p in enumerate(fever_products[:10], 1):
    print(f"{i}. {p.get('name', 'N/A')}")
    print(f"   Indications: {p.get('indications', 'N/A')}")
    print(f"   Type Medical: {p.get('type_medical', 'N/A')}\n")

if len(fever_products) == 0:
    print("❌ NO FEVER PRODUCTS FOUND IN DATABASE!")
    print("\nDatabase has {} products total".format(len(products)))
    print("\nFirst 5 products:")
    for p in products[:5]:
        print(f"  - {p.get('name', 'N/A')}")
        print(f"    Indications: {p.get('indications', 'N/A')[:80]}")
