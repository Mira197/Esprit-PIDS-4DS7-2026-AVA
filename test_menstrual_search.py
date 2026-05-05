#!/usr/bin/env python3
import sys
sys.path.insert(0, r'C:\Users\elkou\OneDrive\Bureau\AVA\ai_backend')

from rag.query.query_bo3_medical import MedicalRecommendationEngine

engine = MedicalRecommendationEngine()
print('Testing search for: menstrual pain')
print('=' * 70)

try:
    result = engine.recommend('menstrual pain', role='pharmacist')
    
    print('\n🔍 TOP 5 RESULTS:')
    print('=' * 70)
    
    products = result.get('products', [])
    for i, product_info in enumerate(products[:5], 1):
        name = product_info.get('name', 'N/A')
        score = product_info.get('score', 0)
        print(f'\n#{i} {name}')
        print(f'    Score: {score:.1%}')
        
        # Highlight if it's the Vital Dymea product
        if 'Dymea' in name and 'Confort Menstruel' in name:
            print('    ✅ THIS IS THE CORRECT PRODUCT!')
    
    # Check if product is in results
    dymea_found = any('Dymea' in p.get('name', '') and 'Confort Menstruel' in p.get('name', '') for p in products)
    if not dymea_found:
        print('\n❌ ERROR: Vital Dymea product NOT found in top 5!')
            
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
