#!/usr/bin/env python3
import sys
sys.path.insert(0, r'C:\Users\elkou\OneDrive\Bureau\AVA\ai_backend\rag\query')

# Test just the translation map
from query_bo3_medical import get_translated_terms, MEDICAL_TERM_TRANSLATIONS

print("Testing get_translated_terms function:")
print("=" * 70)

test_terms = [
    "menstrual pain",
    "menstrual",
    "pain",
    "douleurs menstruelles"
]

for term in test_terms:
    variants = get_translated_terms(term)
    print(f"\nTerm: '{term}'")
    print(f"  Variants: {variants}")

# Test matching
print("\n\n" + "=" * 70)
print("Testing against product medical text:")
print("=" * 70)

product_medical_text = "douleurs menstruelles crampes abdominales inconfort pendant les règles douleurs menstruelles anti-douleur confort féminin topique"

detected_symptom = "menstrual pain"
symptom_variants = get_translated_terms(detected_symptom)

print(f"\nProduct medical text: {product_medical_text}")
print(f"\nDetected symptom: '{detected_symptom}'")
print(f"Symptom variants: {symptom_variants}")

matches = [v for v in symptom_variants if v in product_medical_text]
print(f"\nMatches found: {matches}")
print(f"Match result: {bool(matches)}")
