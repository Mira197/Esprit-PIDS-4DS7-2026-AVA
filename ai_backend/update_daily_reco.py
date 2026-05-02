import requests
import json
import os
from datetime import datetime
import sys

# Add the current directory to sys.path to allow imports from rag.query
sys.path.append(os.path.join(os.path.dirname(__file__)))

try:
    from rag.query.query_bo3_medical import get_engine
except ImportError:
    # Try alternative path if structure is different
    sys.path.append(os.path.join(os.path.dirname(__file__), "rag", "query"))
    from query_bo3_medical import get_engine

# Configuration
LATITUDE = 36.8065
LONGITUDE = 10.1815
CITY = "Tunis"
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "daily_reco.json")

def fetch_pollen_data():
    """Fetch air quality and pollen data from Open-Meteo"""
    url = f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={LATITUDE}&longitude={LONGITUDE}&current=alder_pollen,birch_pollen,grass_pollen,mugwort_pollen,olive_pollen,ragweed_pollen"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        return data.get('current', {})
    except Exception as e:
        print(f"[ERROR] Failed to fetch pollen data: {e}")
        return None

def get_daily_recommendation():
    """Determine product and generate explanation based on pollen levels"""
    pollen_data = fetch_pollen_data()
    
    # Calculate max pollen level
    max_pollen = 0
    pollen_type = "None"
    
    if pollen_data:
        pollen_keys = ['alder_pollen', 'birch_pollen', 'grass_pollen', 'mugwort_pollen', 'olive_pollen', 'ragweed_pollen']
        for key in pollen_keys:
            val = pollen_data.get(key, 0)
            if val > max_pollen:
                max_pollen = val
                pollen_type = key.replace('_pollen', '').capitalize()

    # Mapping logic
    # Threshold 4 is a common index for 'moderate to high' risk in some scales
    if max_pollen >= 4:
        product_name = "Allergiplant 60 Gélules"
        context = f"Niveau de pollen ({pollen_type}) élevé détecté à {CITY} (Indice: {max_pollen})."
    else:
        product_name = "Vitonic Booster Vitalité 30 Gélules"
        context = f"Conditions climatiques stables à {CITY}. Un boost d'énergie est recommandé."

    try:
        engine = get_engine()
        # Find product in DB to get its full object
        product_obj = engine.products_db.get(product_name)
        
        if not product_obj:
            # Fallback if names changed slightly
            print(f"[WARN] Product '{product_name}' not found in DB. Using fallback string.")
            product_obj = {"name": product_name, "description": "Complément alimentaire VITAL."}

        # Generate a short natural explanation via Groq
        query = f"Génère une explication très courte (max 15 mots) pour recommander ce produit aujourd'hui sachant que {context}"
        explanation = engine.generate_llm_explanation(query, product_obj)
        
        # Clean up explanation if it's too long or has prefixes
        explanation = explanation.replace("AVA:", "").replace("Explication:", "").strip()
        if len(explanation.split()) > 20:
            explanation = " ".join(explanation.split()[:20]) + "..."

        reco = {
            "product_name": product_name,
            "explanation": explanation,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "pollen_level": max_pollen,
            "pollen_type": pollen_type,
            "city": CITY,
            "last_updated": datetime.now().strftime("%H:%M:%S")
        }
        
        return reco
    except Exception as e:
        print(f"[ERROR] Failed to generate recommendation: {e}")
        return None

def main():
    print(f"[INFO] Updating daily recommendation for {datetime.now().strftime('%Y-%m-%d')}...")
    
    # Keep old data if update fails
    old_data = None
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, 'r', encoding='utf-8') as f:
                old_data = json.load(f)
        except:
            pass

    new_reco = get_daily_recommendation()
    
    if new_reco:
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            json.dump(new_reco, f, ensure_ascii=False, indent=2)
        print(f"[SUCCESS] Daily recommendation updated: {new_reco['product_name']}")
    elif old_data:
        print("[INFO] Update failed, keeping existing recommendation data.")
    else:
        print("[ERROR] Failed to create daily recommendation and no cache found.")

if __name__ == "__main__":
    main()
