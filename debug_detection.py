import json
import sys

# Test the smart medical detection
sys.path.insert(0, r'C:\Users\elkou\OneDrive\Bureau\AVA\ai_backend\rag\query')

try:
    from smart_medical_detection import get_detector
    
    detector = get_detector()
    query = "menstrual pain"
    
    print(f"Query: {query}")
    print("=" * 60)
    
    detection = detector.detect_medical_concepts(query)
    
    print("\nDETECTION RESULT:")
    for key, value in detection.items():
        print(f"  {key}: {value}")
    
    # Now check against product
    print("\n" + "=" * 60)
    print("PRODUCT MATCHING CHECK:")
    print("=" * 60)
    
    product_indications = ['Douleurs menstruelles', 'Crampes abdominales', 'Inconfort pendant les règles']
    product_type_medical = ['douleurs menstruelles', 'anti-douleur', 'confort féminin', 'topique']
    product_medical_text = ' '.join(str(s).lower() for s in (product_indications + product_type_medical) if s)
    
    print(f"\nProduct medical text (French): {product_medical_text}")
    
    detected_symptom = detection.get('symptom', 'unknown')
    print(f"\nDetected symptom: '{detected_symptom}'")
    print(f"Detected symptom lowercase: '{detected_symptom.lower()}'")
    
    # Test the exact_symptom strategy
    print(f"\nStrategy check: Is '{detected_symptom.lower()}' in product_medical_text?")
    result = detected_symptom.lower() in product_medical_text
    print(f"Result: {result}")
    
    # Check alternatives
    print(f"\nAlternative check: Is 'menstrual' in product_medical_text?")
    print(f"Result: {'menstrual' in product_medical_text}")
    
    print(f"\nAlternative check: Is 'douleur' in product_medical_text?")
    print(f"Result: {'douleur' in product_medical_text}")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
