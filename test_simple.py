#!/usr/bin/env python3
# Minimal test - extract and test just the function without loading engine

MEDICAL_TERM_TRANSLATIONS = {
    'menstrual pain': 'douleurs menstruelles',
    'menstrual': 'menstruel',
    'period pain': 'douleurs menstruelles',
    'cramps': 'crampes',
    'pain': 'douleur',
}

def get_translated_terms(term: str) -> list:
    """Get list of related terms (original + translations) for matching"""
    term_lower = term.lower().strip()
    translations = [term_lower]
    
    # Add direct translation
    if term_lower in MEDICAL_TERM_TRANSLATIONS:
        translations.append(MEDICAL_TERM_TRANSLATIONS[term_lower])
    
    # Add substring matches
    for key, value in MEDICAL_TERM_TRANSLATIONS.items():
        if key in term_lower:
            translations.append(value)
    
    return list(set(translations))

print("Testing get_translated_terms function:")
print("=" * 70)

test_terms = [
    "menstrual pain",
    "menstrual",
    "pain",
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

print(f"\nProduct medical text: {product_medical_text[:80]}...")
print(f"\nDetected symptom: '{detected_symptom}'")
print(f"Symptom variants: {symptom_variants}")

matches = [v for v in symptom_variants if v in product_medical_text]
print(f"\n✅ Matches found: {matches}")
print(f"✅ Match result: {bool(matches)}")

if matches:
    print("\n🎉 SUCCESS! The product should now be matched!")
