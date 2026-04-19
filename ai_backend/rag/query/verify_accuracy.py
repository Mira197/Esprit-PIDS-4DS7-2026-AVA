import sys
import os
import json
import io

# Fix Windows terminal encoding for French characters
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Add project root to sys.path
sys.path.append(os.getcwd())

# Import engine
from query_bo3_medical import get_engine

def test_accuracy():
    print("--- STARTING SURGICAL ACCURACY TEST ---")
    try:
        engine = get_engine()
    except Exception as e:
        print(f"FAILED TO LOAD ENGINE: {e}")
        sys.exit(1)
    
    # Test cases: (Query, Expected Top Products, Disallowed Products)
    test_cases = [
        (
            "Je veux un produit pour rhume, mode normal.", 
            ['apigrip', 'apinez', 'zinc'], 
            ['micellaire', 'hemostop', 'fongiderm', 'arthroforce']
        ),
        (
            "I want a product for flu in urgent mode", 
            ['apigrip', 'plantex', 'vitonic'], 
            ['gel lavant', 'massage', 'moustik']
        ),
        (
            "أريد دواء للزكام", 
            ['apigrip', 'apinez', 'zinc'], 
            ['micellaire', 'hemostop', 'savon']
        )
    ]
    
    total_passed = 0
    
    for q, expected, disallowed in test_cases:
        try:
            print(f"\n[TEST] Query: '{q}'")
            results = engine.recommend(q, role="pharmacist", urgent_mode=False)
            
            if not results:
                print(f"FAILED: No results FOUND for '{q}'")
                continue
                
            top_3_names = [r['name'].lower() for r in results[:3]]
            top_1_name = results[0]['name'].lower()
            
            print(f"   Top 3 Results: {top_3_names}")
            
            # Check 1: Clinical Relevance (Must have an expected product in Top 1)
            relevance_passed = any(exp in top_1_name for exp in expected)
            
            # Check 2: Noise Pollution (Must NOT have disallowed in Top 3)
            noise_detected = [d for d in disallowed if any(d in name for name in top_3_names)]
            
            if relevance_passed and not noise_detected:
                print(f"   RESULT: PASSED (Match: {top_1_name})")
                total_passed += 1
            else:
                if not relevance_passed:
                    print(f"   RESULT: FAILED (Low relevance: {top_1_name} is not one of {expected})")
                if noise_detected:
                    print(f"   RESULT: FAILED (Noise detected: {noise_detected})")
        except Exception as e:
            print(f"   ERROR DURING TEST: {e}")

    print(f"\n--- FINAL REPORT: {total_passed}/{len(test_cases)} Passed ---")
    
    if total_passed == len(test_cases):
        print("SUCCESS: SYSTEM RECOVERY COMPLETE. PERFECT STATUS RESTORED.")
        sys.exit(0)
    else:
        print("FAILURE: SYSTEM ACCURACY STILL BELOW 100%.")
        sys.exit(1)

if __name__ == "__main__":
    test_accuracy()
