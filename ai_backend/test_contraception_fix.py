import sys
import os
sys.path.append(os.path.join(os.getcwd(), "ai_backend"))
sys.path.append(os.path.join(os.getcwd(), "ai_backend", "rag", "query"))

from query_bo3_medical import MedicalRecommendationEngine

def test_contraception_query():
    engine = MedicalRecommendationEngine()
    query = "medicine for contraception"
    print(f"\n[TEST] Testing query: '{query}'")
    results = engine.recommend(query)
    
    print(f"[TEST] Results found: {len(results)}")
    for r in results:
        print(f" - {r['name']} (Score: {r['score']}%)")
        print(f"   Explanation: {r['explanation']}")
    
    if not results:
        print("[TEST] SUCCESS: No products found for contraception (as expected from current DB).")
    else:
        print("[TEST] FAILURE: Irrelevant products found!")

if __name__ == "__main__":
    test_contraception_query()
