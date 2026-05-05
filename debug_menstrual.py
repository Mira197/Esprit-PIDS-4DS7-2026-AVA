import json

# Load products
with open(r'C:\Users\elkou\OneDrive\Bureau\AVA\ai_backend\data\parapharmacie_vital_final_v2.json', 'r', encoding='utf-8') as f:
    products = json.load(f)

# Find Vital Dymea Confort Menstruel
target_product = None
for p in products:
    if 'Vital Dymea Crème Confort Menstruel' in p.get('name', ''):
        target_product = p
        break

if target_product:
    print("✅ Found: Vital Dymea Crème Confort Menstruel 45 g")
    print(f"\nCategories: {target_product.get('categories', [])}")
    print(f"Type Medical: {target_product.get('type_medical', [])}")
    print(f"Indications: {target_product.get('indications', [])}")
    print(f"Target: {target_product.get('target', [])}")
    print(f"Price: {target_product.get('prix_original', 'N/A')}")
    
    # Now search for menstrual-related products
    print("\n\n" + "="*60)
    print("MENSTRUAL-RELATED PRODUCTS IN DATABASE:")
    print("="*60 + "\n")
    
    menstrual_products = []
    for p in products:
        indications = str(p.get('indications', '')).lower()
        type_medical = str(p.get('type_medical', '')).lower()
        categories = str(p.get('categories', '')).lower()
        name = str(p.get('name', '')).lower()
        
        combined = indications + ' ' + type_medical + ' ' + categories + ' ' + name
        
        if any(term in combined for term in ['menstruel', 'menstruation', 'menstrual', 'cycle', 'crampe', 'cramp', 'dymea']):
            menstrual_products.append(p)
    
    print(f"Found {len(menstrual_products)} menstrual-related products:\n")
    for i, p in enumerate(menstrual_products, 1):
        print(f"{i}. {p.get('name', 'N/A')}")
        print(f"   Indications: {p.get('indications', 'N/A')}")
        print(f"   Type Medical: {p.get('type_medical', 'N/A')}")
        print()
else:
    print("❌ Product not found!")
