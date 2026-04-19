#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, r'C:\Users\elkou\OneDrive\Bureau\AVA\ai_backend')

# Suppress warnings
import warnings
warnings.filterwarnings('ignore')
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

import json

# Load products and find Vital Dymea
with open(r'C:\Users\elkou\OneDrive\Bureau\AVA\ai_backend\data\parapharmacie_vital_final_v2.json', 'r', encoding='utf-8') as f:
    products = json.load(f)

# Test directly with the new get_translated_terms function
from ai_backend.rag.query.query_bo3_medical import MEDICAL_TERM_TRANSLATIONS, get_translated_terms

print("\n" + "="*70)
print("TESTING CROSS-LANGUAGE MATCHING")
print("="*70)

# Test case 1: menstrual pain
query = "menstrual pain"
detected_symptom = "menstrual pain"

symptom_variants = get_translated_terms(detected_symptom.lower())
print(f"\nQuery: '{query}'")
print(f"Detected symptom: '{detected_symptom}'")
print(f"Symptom variants: {symptom_variants}")

# Find Vital Dymea product
vital_dymea = None
for p in products:
    if 'Vital Dymea Crème Confort Menstruel' in p.get('name', ''):
        vital_dymea = p
        break

if vital_dymea:
    product_indications = vital_dymea.get('indications', [])
    product_type_medical = vital_dymea.get('type_medical', [])
    product_medical_text = ' '.join(str(s).lower() for s in (product_indications + product_type_medical) if s)
    
    print(f"\nProduct: {vital_dymea.get('name', 'N/A')}")
    print(f"Medical text: {product_medical_text[:80]}...")
    
    # Check matching
    matches = [v for v in symptom_variants if v in product_medical_text]
    print(f"\nMatches found: {matches}")
    print(f"Should match?: {bool(matches)}")
    
    if matches:
        print("\n✅ SUCCESS! Product should be matched with high score (0.95)")
    else:
        print("\n❌ FAIL! No matches found")
else:
    print("\n❌ Vital Dymea product not found in database!")
