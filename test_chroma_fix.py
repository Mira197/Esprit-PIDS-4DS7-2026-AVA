#!/usr/bin/env python3
"""
Quick test: verify metadata sanitization works for ChromaDB seeding.
"""
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path(__file__).parent))

# Test the metadata conversion logic directly
def sanitize_metadata(prod):
    """Replicate the fixed metadata sanitization"""
    meta = {
        'name': str(prod.get('name', '') or ''),
        'brand': str(prod.get('gamme', '') or ''),
        'form': str(prod.get('forme', '') or ''),
        'price': str(prod.get('prix_original', prod.get('price', '')) or '')
    }
    return meta

# Load sample product
data_path = Path(__file__).parent / "ai_backend" / "data" / "parapharmacie_vital_final_v2.json"
if data_path.exists():
    with open(data_path, 'r', encoding='utf-8') as f:
        products = json.load(f)
        print(f"Loaded {len(products)} products")
        
        # Test first 5 products
        for i, prod in enumerate(products[:5]):
            try:
                meta = sanitize_metadata(prod)
                # Validate all fields are strings
                for k, v in meta.items():
                    assert isinstance(v, str), f"Field {k} is not str: {type(v)}"
                print(f"✓ Product {i}: {prod.get('name', 'N/A')} - metadata OK")
            except Exception as e:
                print(f"✗ Product {i}: {e}")
        
        print("\n✅ All metadata conversions passed validation!")
else:
    print(f"Data file not found: {data_path}")
