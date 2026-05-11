import tempfile
import asyncio
"""
AVATAR - Intelligent Medical Recommendation Engine
Version PRO with Hybrid Search, 5D Scoring, Sales Scripts
"""

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import json
import re
import copy
from collections import Counter
import pandas as pd
import os
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT

def _reshape_arabic(text):
    """
    Robust Arabic reshaper.
    Joins letters and reverses ONLY Arabic blocks to keep brands/numbers LTR.
    """
    if not text or not any('\u0600' <= c <= '\u06FF' for c in text):
        return text

    try:
        import arabic_reshaper
        import unicodedata
        # Normalize to NFC
        text = unicodedata.normalize('NFC', text)
        # Join letters into presentation forms
        reshaped = arabic_reshaper.reshape(text)
        
        # Reverse only the Arabic sequences (Presentation forms + Arabic script)
        # This is the "Surgical Reversal" that worked for the Prescription
        import re
        def rv(m): return m.group(0)[::-1]
        return re.sub(r'[\u0600-\u06FF\uFE70-\uFEFF\uFB50-\uFDFF]+', rv, reshaped)
    except:
        return text

def _t_pdf(text, lang):
    """Simple HTML-aware translation."""
    if not text: return ""
    text = str(text)
    if lang == 'ar':
        # Pharmaceutical translations
        trans = {'gélule': 'كبسولة', 'Gélule': 'كبسولة', 'capsule': 'كبسولة', 'Capsules': 'كبسولات'}
        for fr, ar in trans.items(): text = text.replace(fr, ar)

        # Reshape content while protecting tags
        import re
        parts = re.split(r'(<[^>]+>)', text)
        processed = [part if (part.startswith('<') and part.endswith('>')) else _reshape_arabic(part) for part in parts]
        
        # WE DO NOT REVERSE THE PARTS HERE - The Paragraph alignment handles the side
        # and the _reshape_arabic handles the word joining.
        return "".join(processed)
    return text



from sklearn.metrics.pairwise import cosine_similarity
from rank_bm25 import BM25Okapi
from functools import lru_cache
import groq
import edge_tts
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(override=True)

# Import Smart Detector
try:
    from smart_medical_detection import get_detector
except ImportError:
    import sys
    sys.path.append(os.path.dirname(__file__))
    from smart_medical_detection import get_detector

# ============================================================================
# CONFIGURATION (module-relative, robust paths)
# ============================================================================

# Base directory: ai_backend (three levels up from this file: query -> rag -> ai_backend)
BASE_DIR = Path(__file__).resolve().parents[2]

CHROMA_PATH = os.getenv("CHROMA_PATH", str(BASE_DIR / "rag" / "chroma_db"))
COLLECTION_NAME = "products"
EMBEDDING_MODEL = "BAAI/bge-m3"
TOP_K_RETRIEVAL = 40  # Increased for better recall with BGE-M3
FINAL_TOP_K = 5
# ADAPTIVE THRESHOLD: Lower for better recall on multi-language queries
MIN_SCORE_THRESHOLD = 0.05  # Lowered significantly to guarantee products are returned even for weak matches

# Data paths
PRODUCTS_JSON_PATH = os.getenv("PRODUCTS_JSON_PATH", str(BASE_DIR / "data" / "parapharmacie_vital_final_v2.json"))
SCRIPTS_JSON_PATH = os.getenv("SCRIPTS_JSON_PATH", str(BASE_DIR / "data" / "scripts_top_sellers.json"))

# Print resolved data paths at import time for clearer diagnostics
print(f"[INFO] Resolved PRODUCTS_JSON_PATH = {PRODUCTS_JSON_PATH}")
print(f"[INFO] Resolved SCRIPTS_JSON_PATH  = {SCRIPTS_JSON_PATH}")
print(f"[INFO] Resolved CHROMA_PATH       = {CHROMA_PATH}")

# SCORING WEIGHTS - AI-FIRST OVERHAUL (100% Accuracy for Synonyms)
SCORING_WEIGHTS = {
    'symptom_match': 0.40,    # Keyword + LLM Intent (Reduced to prevent "0 products found")
    'semantic': 0.50,         # BGE-M3 Semantic Similarity (Dominates to recognize ALL synonyms natively)
    'target': 0.05,           # Population match
    'composition': 0.03,      # Ingredient match
    'price': 0.02             # Price consideration
}

# --- PERFORMANCE CACHE ---
# Caching search results and parameter extractions to avoid redundant LLM/DB hits
_recommendation_cache = {}
_extraction_cache = {}

# AVATAR Colors
AVATAR_COLORS = {
    'primary': '#0066CC',
    'primary_dark': '#004499',
    'success': '#27AE60',
    'warning': '#F39C12',
    'danger': '#E74C3C',
    'bg_doctor': '#F0F5FF',
    'bg_pharmacist': '#F0FFF4'
}

# Detection dictionaries
POPULATION_KEYWORDS = {
    'pregnant': ['pregnant', 'pregnancy', 'enceinte', 'grossesse', 'expecting', 'gestation'],
    'child': ['child', 'baby', 'infant', 'kids', 'pediatric', 'enfant', 'bébé', 'nourrisson'],
    'senior': ['senior', 'elderly', 'aged', 'older', 'personne âgée', 'vieux'],
    'athlete': ['sport', 'athlete', 'fitness', 'gym', 'sportif', 'athlète']
}

# FORM KEYWORDS - COMPREHENSIVE MAPPING WITH FRENCH/ENGLISH
FORM_KEYWORDS = {
    'syrup': ['syrup', 'sirop', 'suspension', 'solution', 'buvable', 'liquide', 'drink'],
    'capsule': ['capsule', 'gelule', 'gélule', 'pill', 'tablet', 'comprimé', 'capsules', 'gélules', 'pilule'],
    'cream': ['cream', 'crème', 'creme', 'ointment', 'pommade', 'balm', 'baume', 'topical', 'lait', 'gel'],
    'gel': ['gel', 'gels'],
    'spray': ['spray', 'sprays', 'pulvérisation'],
    'oil': ['oil', 'huile', 'oleo'],
    'savon': ['savon', 'soap', 'savons'],
    'drops': ['gouttes', 'drops', 'drop'],
    'sachet': ['sachet', 'powder', 'poudre', 'sachets']
}

SYMPTOM_KEYWORDS = {
    'fatigue': ['fatigue', 'tired', 'low energy', 'asthénie', 'épuisement', 'tiredness', 'exhaustion'],
    'nausea': ['nausea', 'vomissement', 'nausée', 'vomiting', 'mal au cœur'],
    'respiratory': ['rhume', 'grippe', 'toux', 'nez', 'gorge', 'bronches', 'refroidissement', 'زكام', 'سعال', 'انفلونزا', 'كريب', 'cold', 'flu', 'cough', 'nose', 'throat', 'sneezing', 'angine', 'congestion', 'maux de gorge', 'infection respiratoire', 'fever', 'fièvre'],
    'immunity_boost': ['immunité', 'protection', 'résistance', 'système immunitaire', 'booster', 'مناعة', 'immunity', 'immune', 'resistance'],
    'joint_muscle': ['muscle', 'articulation', 'joint', 'arthrose', 'arthrite', 'dos', 'back pain', 'tendinite', 'مفاصل', 'ظهر', 'عضلات'],
    'pain_general': ['pain', 'ache', 'douleur', 'mal', 'migraine', 'headache', 'ألم', 'وجع', 'sore'],
    'digestion': ['digestion', 'bloating', 'constipation', 'diarrhea', 'gas', 'ballonnement', 'stomach', 'digestive', 'transit', 'ventre'],
    'memory': ['memory', 'concentration', 'focus', 'brain fog', 'mémoire', 'cognitive', 'mental', 'remembering', 'recall', 'exam', 'étudiant', 'study'],
    'skin': ['skin', 'hair', 'nails', 'acne', 'peau', 'cheveux', 'ongles', 'chute', 'dermatology', 'pellicule'],
    'sleep': ['insomnia', 'insomnie', 'sommeil', 'sleep', 'sleeplessness', 'endormissement', 'trouble du sommeil', 'réveil nocturne', 'أرق', 'نوم', 'melatonin', 'mélatonine', 'calme', 'somnifère'],
    'stress_anxiety': ['stress', 'anxiety', 'anxiété', 'anxieux', 'angoisse', 'nervosité', 'nervous', 'قلق', 'توتر', 'burnout', 'surmenage'],
    'weight': ['poids', 'minceur', 'maigrir', 'surpoids', 'obésité', 'weight', 'slimming', 'amincissant'],
    'vitamin_deficiency': ['vitamine', 'carence', 'vitamin', 'deficiency', 'calcium', 'magnésium', 'magnesium', 'iron', 'fer', 'zinc', 'manque'],
    'gynecology': ['règles', 'menstruelle', 'dysménorrhée', 'ménopause', 'cycle', 'règle', 'menstruation', 'period', 'période', 'douleurs menstruelles'],
    'pregnancy': ['grossesse', 'enceinte', 'pregnant', 'pregnancy', 'gestation', 'maternelle', 'prénatal', 'trimestre', 'fœtus', 'fetus', 'maternel', 'femme enceinte', 'allaitement', 'conception'],
    'circulatory': ['jambes lourdes', 'circulation', 'hémorroïde', 'hemostop', 'veine', 'vaisseau', 'varice', 'hemorrhoid'],
    'prostate': ['prostate', 'prostatic', 'urinaire', 'urinary', 'miction', 'voies urinaires'],
    'metabolism': ['cholestérol', 'cholesterol', 'glycémie', 'glycemia', 'diabète', 'diabetes', 'lipides', 'triglycerides']
}

SPECIALITES_MEDICALES = ['GP', 'Gynecology', 'Pediatrics', 'ENT', 'Cardiology', 'Dermatology']


class MedicalRecommendationEngine:
    """AVATAR Recommendation Engine - PRO Version"""
    
    def __init__(self):
        self.client = None
        self.collection = None
        self.model = None
        self.query_history = []
        self.product_popularity = Counter()
        self._initialized = False
        self._cache = {}
        
        # Dashboard stats
        self.stats = {
            'total_searches': 0,
            'symptom_counts': Counter(),
            'population_counts': Counter(),
            'top_recommendations': Counter(),
            'feedback_scores': []
        }
        
        # Load data
        self.products_db = self._load_products_json()
        self.scripts_db = self._load_scripts_json()
        self.bm25_index = None
        self.bm25_docs = []
        
        # Initialize components (load embeddings model before seeding chroma)
        self._init_embeddings()
        self._init_chroma()
        self._init_bm25()
        
        self.use_groq = True
        try:
            self.groq_client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
        except Exception as e:
            print(f"[WARN] Failed to initialize Groq client: {e}")
            self.use_groq = False
            self.groq_client = None

        # Initialize Smart Detector
        self.detector = get_detector()

        if self._initialized and self.model:
            print(f"[OK] AVATAR Engine ready: {len(self.products_db)} products, {len(self.scripts_db)} scripts")
    



    
    def _load_products_json(self) -> Dict:
        """Load and index products from JSON"""
        products_dict = {}
        attempted = []
        paths = [
            PRODUCTS_JSON_PATH,
            str(BASE_DIR / "data" / "parapharmacie_vital_final_v2.json"),
            str(Path(__file__).resolve().parent.parent / "parapharmacie_vital_final_v2.json")
        ]

        for path in paths:
            if path in attempted:
                continue
            attempted.append(path)
            try:
                p = Path(path)
                if p.exists():
                    with p.open('r', encoding='utf-8') as f:
                        products = json.load(f)
                        for obj in products:
                            name = obj.get('name', '')
                            if name:
                                products_dict[name] = obj
                    print(f"[OK] Loaded {len(products_dict)} products from {p}")
                    return products_dict
            except Exception as e:
                print(f"[WARN] Error loading {path}: {e}")

        print(f"[WARN] No products JSON found - attempted paths: {attempted}")
        return self._create_fallback_products()
    
    def _create_fallback_products(self) -> Dict:
        """Create fallback products for testing"""
        fallback = {
            "Vitonic Grossesse 30 Gélules": {
                "name": "Vitonic Grossesse 30 Gélules",
                "gamme": "Vitonic",
                "forme": "gélule",
                "prix_original": "45.000 TND",
                "target": ["pregnant women", "adult"],
                "indications": ["Fatigue", "Iron deficiency", "Pregnancy support"],
                "compositions": ["Iron 14mg", "Folic acid 400µg", "Omega-3 150mg"],
                "benefices": ["Reduces fatigue", "Supports fetal development"],
                "type_medical": ["pregnancy", "fatigue", "carence"]
            },
            "Vital Fersang 60 Gélules": {
                "name": "Vital Fersang 60 Gélules",
                "gamme": "VITAL",
                "forme": "gélule",
                "prix_original": "32.747 TND",
                "target": ["adult", "pregnant women", "senior"],
                "indications": ["Iron deficiency", "Anemia", "Chronic fatigue"],
                "compositions": ["Iron bisglycinate 14mg", "Vitamin C 80mg"],
                "benefices": ["Better iron absorption", "Less digestive issues"],
                "type_medical": ["anemia", "fatigue", "iron deficiency"]
            }
        }
        return fallback
    
    def _load_scripts_json(self) -> Dict:
        """Load sales scripts from JSON"""
        scripts_dict = {}
        attempted = []
        paths = [
            SCRIPTS_JSON_PATH,
            str(BASE_DIR / "data" / "scripts_top_sellers.json"),
            str(Path(__file__).resolve().parent.parent / "scripts.json")
        ]

        for path in paths:
            if path in attempted:
                continue
            attempted.append(path)
            try:
                p = Path(path)
                if p.exists():
                    with p.open('r', encoding='utf-8') as f:
                        scripts = json.load(f)
                        for s in scripts:
                            produit = s.get('produit', '')
                            if produit:
                                scripts_dict[produit] = s
                    print(f"[OK] Loaded {len(scripts_dict)} scripts from {p}")
                    return scripts_dict
            except Exception as e:
                print(f"[WARN] Error loading {path}: {e}")

        print(f"[WARN] No scripts JSON found - attempted paths: {attempted}")
        return {}
    
    def _init_chroma(self):
        path_to_use = CHROMA_PATH
        try:
            # Ensure the directory exists and is writable
            os.makedirs(path_to_use, exist_ok=True)
            self.client = chromadb.PersistentClient(path=path_to_use)
            # Try to get existing collection, otherwise create it
            try:
                self.collection = self.client.get_collection(COLLECTION_NAME)
            except Exception:
                try:
                    self.collection = self.client.create_collection(name=COLLECTION_NAME)
                    print(f"[INFO] ChromaDB: created collection '{COLLECTION_NAME}' (path={path_to_use})")
                except Exception as ce:
                    print(f"[ERROR] ChromaDB: failed to create collection '{COLLECTION_NAME}': {ce}")
                    raise
            self._initialized = True
            try:
                count = self.collection.count()
            except Exception:
                count = 'unknown'

            # If collection is empty, seed it from products_db (if available)
            try:
                if (isinstance(count, int) and count == 0) and getattr(self, 'products_db', None):
                    prod_items = list(self.products_db.items())
                    total = len(prod_items)
                    print(f"[INFO] ChromaDB collection '{COLLECTION_NAME}' is empty — seeding {total} products...")
                    batch_size = 1000
                    imported = 0
                    for i in range(0, total, batch_size):
                        batch = prod_items[i:i+batch_size]
                        ids = []
                        metadatas = []
                        documents = []
                        for name, prod in batch:
                            ids.append(name)
                            # Minimal metadata allowed by Chroma: keep simple scalar fields
                            # Ensure all values are strings to satisfy ChromaDB's strict type validation
                            meta = {
                                'name': str(prod.get('name', name) or ''),
                                'brand': str(prod.get('gamme', '') or ''),
                                'form': str(prod.get('forme', '') or ''),
                                'price': str(prod.get('prix_original', prod.get('price', '')) or '')
                            }
                            metadatas.append(meta)
                            # Document text: name + indications + type_medical + compositions
                            doc_text = ' '.join(filter(None, [
                                str(prod.get('name', '')),
                                ' '.join(prod.get('indications', [])) if isinstance(prod.get('indications', []), list) else str(prod.get('indications', '')),
                                ' '.join(prod.get('type_medical', [])) if isinstance(prod.get('type_medical', []), list) else str(prod.get('type_medical', '')),
                                ' '.join(prod.get('compositions', [])) if isinstance(prod.get('compositions', []), list) else str(prod.get('compositions', ''))
                            ])).strip()
                            documents.append(doc_text)

                        # Compute embeddings for the batch if model is available
                        embeddings = None
                        if getattr(self, 'model', None):
                            try:
                                raw_emb = self.model.encode(documents, convert_to_numpy=True)
                                if hasattr(raw_emb, 'tolist'):
                                    embeddings = raw_emb.tolist()
                                else:
                                    embeddings = [
                                        emb.tolist() if hasattr(emb, 'tolist') else list(map(float, emb))
                                        for emb in raw_emb
                                    ]
                            except TypeError:
                                # Older sentence-transformers may not support convert_to_numpy
                                try:
                                    raw_emb = self.model.encode(documents)
                                    embeddings = [
                                        emb.tolist() if hasattr(emb, 'tolist') else list(map(float, emb))
                                        for emb in raw_emb
                                    ]
                                except Exception as e_emb:
                                    print(f"[WARN] Failed to compute embeddings for batch: {e_emb}")
                                    embeddings = None
                            except Exception as e:
                                print(f"[WARN] Embedding generation error: {e}")
                                embeddings = None

                        try:
                            if embeddings is not None:
                                self.collection.add(ids=ids, metadatas=metadatas, documents=documents, embeddings=embeddings)
                            else:
                                # As a last resort, try adding without embeddings (collection may have embedding_function configured)
                                self.collection.add(ids=ids, metadatas=metadatas, documents=documents)
                        except Exception as add_err:
                            print(f"[WARN] Chroma add failed for batch starting at {i}: {add_err}")
                        imported += len(ids)
                        print(f"[INFO] Seeded {imported}/{total} products into ChromaDB")

                    try:
                        count = self.collection.count()
                    except Exception:
                        count = 'unknown'
                    print(f"[OK] ChromaDB after seeding: {count} products (path={path_to_use})")
            except Exception as seed_err:
                print(f"[WARN] Failed to seed ChromaDB: {seed_err}")

            print(f"[OK] ChromaDB: {count} products (path={path_to_use})")
        except PermissionError as pe:
            # Try fallback to local ai_backend/rag/chroma_db under BASE_DIR
            fallback = str(BASE_DIR / "rag" / "chroma_db")
            try:
                print(f"[WARN] ChromaDB permission error for {path_to_use}: {pe}. Trying fallback {fallback}")
                os.makedirs(fallback, exist_ok=True)
                self.client = chromadb.PersistentClient(path=fallback)
                self.collection = self.client.get_collection(COLLECTION_NAME)
                self._initialized = True
                print(f"[OK] ChromaDB (fallback): {self.collection.count()} products (path={fallback})")
            except Exception as e2:
                print(f"[ERROR] ChromaDB fallback failed ({fallback}): {e2}")
        except Exception as e:
            print(f"[ERROR] ChromaDB: {e} (path attempted: {path_to_use})")
    
    def _init_embeddings(self):
        try:
            self.model = SentenceTransformer(EMBEDDING_MODEL)
            print(f"[OK] Embedding model loaded")
        except Exception as e:
            print(f"[ERROR] Model: {e}")
    
    def _init_bm25(self):
        """Initialize BM25 index for lexical search"""
        try:
            self.bm25_docs = []
            product_names = list(self.products_db.keys())
            for name in product_names:
                product = self.products_db.get(name, {})
                
                # Safe extraction: convert any field to list of strings
                def safe_to_text(value):
                    """Convert any value to joinable text"""
                    if isinstance(value, list):
                        return ' '.join(str(v) for v in value if v)
                    elif isinstance(value, dict):
                        # Extract all values from dict
                        return ' '.join(str(v) for v in value.values() if v)
                    elif isinstance(value, str):
                        return value
                    elif value is None:
                        return ''
                    else:
                        return str(value)
                
                doc_text = ' '.join([
                    name,
                    safe_to_text(product.get('indications', [])),
                    safe_to_text(product.get('type_medical', [])),
                    safe_to_text(product.get('compositions', []))
                ]).lower()
                self.bm25_docs.append(doc_text)
            
            if self.bm25_docs:
                tokenized_docs = [doc.split() for doc in self.bm25_docs]
                self.bm25_index = BM25Okapi(tokenized_docs)
                print(f"[OK] BM25 index built with {len(self.bm25_docs)} docs")
        except Exception as e:
            print(f"[WARN] BM25 init error: {e}")
    
    def _get_product_by_name(self, name: str) -> Dict:
        """Get product by name with flexible matching"""
        if not name:
            return {}
        
        if name in self.products_db:
            return self.products_db[name]
        
        # Partial match
        for key in self.products_db:
            if name.lower() in key.lower() or key.lower() in name.lower():
                return self.products_db[key]
        
        return {}
    
    def _extract_price_float(self, price_str: str) -> float:
        """Extract float from price string - improved with multiple field lookup"""
        if not price_str:
            return 0.0  # Return 0 instead of default 25 to indicate no price
        # Try to extract number from string
        match = re.search(r'(\d+(?:[.,]\d+)?)', str(price_str))
        if match:
            try:
                value = float(match.group(1).replace(',', '.'))
                return value if value > 0 else 0.0
            except:
                return 0.0
        return 0.0
    
    def _get_product_price(self, product: Dict) -> str:
        """Get properly formatted price from product"""
        # Try multiple price fields in priority order
        for field in ['prix_original', 'prix', 'price', 'p_rix', 'prix_final', 'tarif']:
            val = product.get(field, '')
            if val and str(val).strip():
                price_str = str(val).strip()
                # Validate it has a number
                if re.search(r'\d', price_str):
                    return price_str
        # Fallback with extraction attempt
        price_val = self._extract_price_float(product.get('prix_original', ''))
        if price_val > 0:
            return f"{price_val:.1f} TND"
        # Final fallback - check all fields again more carefully
        for field in product:
            if 'prix' in field.lower() or 'price' in field.lower() or 'tarif' in field.lower():
                val = product.get(field, '')
                if val and str(val).strip() and re.search(r'\d', str(val)):
                    return str(val).strip()
        return "Contact for price"
    
    def _safe_get_list(self, product: Dict, field: str, max_items: int = 3) -> List[str]:
        """Safely get list field from product with validation"""
        val = product.get(field, [])
        if not val:
            return []
        if isinstance(val, str):
            val = [val] if val.strip() else []
        elif not isinstance(val, list):
            val = [str(val)]
        # Filter empty strings and limit
        return [str(item).strip() for item in val if str(item).strip()][:max_items]
    
    def _fallback_explanation(self, query: str, product: Dict) -> str:
        """Simple fallback explanation when LLM is unavailable"""
        name = product.get('name', 'Ce produit')
        indications = self._safe_get_list(product, 'indications', 2)
        target = self._safe_get_list(product, 'target', 1)
        if indications:
            text = f"{name} est indiqué pour {', '.join(indications).lower()}"
            if target:
                text += f", adapté pour {target[0]}"
            return text + "."
        return f"{name} correspond à votre recherche."
    
    def generate_llm_explanation(self, query: str, product: Dict, lang: str = "en") -> str:
        """Generate a natural explanation using Groq API with fallback, aware of target language."""
        if not self.use_groq or not self.groq_client:
            return self._fallback_explanation(query, product)
            
        product_name = product.get('name', 'Ce produit')
        indications = ', '.join(self._safe_get_list(product, 'indications', 3))
        compositions = ', '.join(self._safe_get_list(product, 'compositions', 3))
        benefits = ', '.join(self._safe_get_list(product, 'benefices', 2))
        
        lang_name = {"ar": "Arabic", "fr": "French", "en": "English"}.get(lang, "English")
        
        system_prompt = (
            f"You are AVA, an expert medical clinical assistant. "
            f"Generate a VERY short (1-2 sentences) natural explanation in {lang_name} "
            f"explaining why this product matches the user's request. "
            f"RULES: "
            f"1) If the product is clinically inappropriate for the request, start with '[INCOMPATIBLE]'. "
            f"2) DO NOT use bullets or symbols. "
            f"3) Use a professional and caring clinical tone. "
            f"4) Respond EXCLUSIVELY in {lang_name}."
        )
        
        user_prompt = (
            f"Query: '{query}'\n"
            f"Product: {product_name}\n"
            f"Indications: {indications}\n"
            f"Composition: {compositions}\n"
            f"Benefits: {benefits}\n\n"
            f"Generate a short explanation in {lang_name} connecting the query to the product."
        )
        
        try:
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.0,  # CRITICAL: 0.0 for absolute medical consistency
                max_tokens=120
            )
            resp = completion.choices[0].message.content.strip()
            # Double check if LLM forgot the tag but the sentiment is a refusal
            refusals = ["pas adapté", "non adapté", "pas indiqué", "unrelated", "doesn't correspond", "aucune relation"]
            if any(r in resp.lower() for r in refusals) and "[INCOMPATIBLE]" not in resp:
                resp = "[INCOMPATIBLE] " + resp
            return resp
        except Exception as e:
            print(f"[ERROR] Groq API explanation error: {e}")
            return self._fallback_explanation(query, product)
    
    def _format_for_doctor(self, product_name: str, product: Dict, scores: Dict, final_score: float, query: str, lang: str = "en") -> Dict:
        """Format product specifically for doctor role - high-level clinical focus"""
        return {
            'name': product.get('name', product_name),
            'brand': product.get('gamme', 'VITAL'),
            'form': product.get('forme', 'N/A'),
            'score': round(final_score * 100, 1),
            'price': self._get_product_price(product),
            'contenance': product.get('contenance', 'N/A'),
            
            # MAIN CARD INFO FOR DOCTOR
            'indications': self._safe_get_list(product, 'indications', 4),
            'compositions': self._safe_get_list(product, 'compositions', 5),
            'contraindications': self._safe_get_list(product, 'contre_indications', 5),
            'target_population': self._safe_get_list(product, 'target', 3),
            
            # DETAILED INFO (for View Details)
            'posology': self._safe_get_list(product, 'posologie', 5),
            'type_medical': self._safe_get_list(product, 'type_medical', 3),
            'description': product.get('description', 'Pas de description disponible'),
            'indications_detaillees': self._safe_get_list(product, 'indications_detaillees', 5),
            'form_tip': self._get_form_tip(product.get('forme', ''), lang),
            
            'explanation': self.generate_llm_explanation(query, product, lang),
            'role_specific': 'doctor',
            # Add missing keys for schema parity
            'advice': '',
            'benefits': [],
            'storage': ''
        }
    
    def _format_for_pharmacist(self, product_name: str, product: Dict, scores: Dict, final_score: float, query: str, lang: str = "en") -> Dict:
        """Format product specifically for pharmacist role - practical counseling focus"""
        return {
            'name': product.get('name', product_name),
            'brand': product.get('gamme', 'VITAL'),
            'form': product.get('forme', 'N/A'),
            'score': round(final_score * 100, 1),
            'price': self._get_product_price(product),
            'contenance': product.get('contenance', 'N/A'),
            
            # MAIN CARD INFO FOR PHARMACIST (Counseling focused)
            'target_population': self._safe_get_list(product, 'target', 2), # For Whom
            'indications': self._safe_get_list(product, 'indications', 2),  # For What
            'benefits': self._safe_get_list(product, 'benefices', 3),       # Benefits
            'advice': " ".join(product.get('conseils_utilisation', [])) if isinstance(product.get('conseils_utilisation'), list) else str(product.get('conseils_utilisation', 'Voir la notice du produit')),
            'form_tip': self._get_form_tip(product.get('forme', ''), lang),
            
            # DETAILED INFO (for View Details)
            'posology': self._safe_get_list(product, 'posologie', 3),
            'compositions': self._safe_get_list(product, 'compositions', 5),
            'contraindications': self._safe_get_list(product, 'contre_indications', 5),
            'storage': product.get('conservation', 'Conserver dans un endroit frais et sec'),
            'type_medical': self._safe_get_list(product, 'type_medical', 3),
            
            'explanation': self.generate_llm_explanation(query, product, lang),
            'role_specific': 'pharmacist',
            # Add missing keys for schema parity
            'description': '',
            'indications_detaillees': []
        }
    
    def _get_form_tip(self, form: str, lang: str = "en") -> str:
        """Get localized usage tip based on form."""
        if not form:
            tips = {
                'fr': '📌 Suivre les instructions de la notice',
                'ar': '📌 اتبع تعليمات النشرة',
                'en': '📌 Follow package instructions'
            }
            return tips.get(lang, tips['en'])
        
        form_lower = str(form).lower()
        
        # Localized tips matrix
        tips_matrix = {
            'gélule': {
                'fr': '💊 À prendre avec un verre d\'eau pendant le repas',
                'ar': '💊 يؤخذ مع كوب ماء أثناء الوجبات',
                'en': '💊 Take with a glass of water during meals'
            },
            'comprimé': {
                'fr': '💊 À avaler entier avec de l\'eau',
                'ar': '💊 يبلع كاملاً مع الماء',
                'en': '💊 Swallow whole with water'
            },
            'sirop': {
                'fr': '🥤 Bien agiter avant emploi. Utiliser la cuillère mesure',
                'ar': '🥤 رج العبوة جيداً قبل الاستخدام. استخدم ملعقة القياس',
                'en': '🥤 Shake well before use. Use measuring spoon'
            },
            'crème': {
                'fr': '✋ Appliquer sur une peau propre et sèche',
                'ar': '✋ يوضع على بشرة نظيفة وجافة',
                'en': '✋ Apply to clean, dry skin'
            },
            'gel': {
                'fr': '✋ Masser doucement sur la zone concernée',
                'ar': '✋ يدلك بلطف على المنطقة المصابة',
                'en': '✋ Massage gently into affected area'
            },
            'spray': {
                'fr': '🌬️ 2 à 3 pulvérisations. Éviter les yeux',
                'ar': '🌬️ 2 إلى 3 بخات. تجنب العينين',
                'en': '🌬️ 2-3 sprays. Keep away from eyes'
            }
        }
        
        # Match group or fallback
        for key, t in tips_matrix.items():
            if key in form_lower:
                return t.get(lang, t['en'])
                
        fallback = {
            'fr': '📌 Suivre les instructions de la notice',
            'ar': '📌 اتبع تعليمات النشرة',
            'en': '📌 Follow package instructions'
        }
        return fallback.get(lang, fallback['en'])
    
    def detect_population(self, query: str) -> Optional[str]:
        query_lower = query.lower()
        for pop, keywords in POPULATION_KEYWORDS.items():
            if any(kw in query_lower for kw in keywords):
                self.stats['population_counts'][pop] += 1
                return pop
        return None
    
    def detect_form(self, query: str) -> Optional[str]:
        query_lower = query.lower()
        for form, keywords in FORM_KEYWORDS.items():
            if any(kw in query_lower for kw in keywords):
                return form
        return None
    
    def detect_symptom(self, query: str) -> Optional[str]:
        query_lower = query.lower()
        for sym, keywords in SYMPTOM_KEYWORDS.items():
            if any(kw in query_lower for kw in keywords):
                self.stats['symptom_counts'][sym] += 1
                return sym
        return None
    
    def detect_season(self) -> str:
        month = datetime.now().month
        if month in [12, 1, 2]:
            return '❄️ Winter'
        elif month in [3, 4, 5]:
            return '🌸 Spring'
        elif month in [6, 7, 8]:
            return '☀️ Summer'
        return '🍂 Autumn'
    
    def hybrid_search(self, query: str, top_k: int = 30) -> List[Tuple[str, float]]:
        """Hybrid search: BM25 + ChromaDB with proper RRF fusion"""
        bm25_ranks = {}
        semantic_ranks = {}
        
        # 1. BM25 search
        if self.bm25_index and self.bm25_docs:
            tokenized_query = query.lower().split()
            bm25_scores = self.bm25_index.get_scores(tokenized_query)
            product_names = list(self.products_db.keys())
            
            # Get sorted indices for BM25
            sorted_bm25_indices = np.argsort(bm25_scores)[::-1]
            for rank, idx in enumerate(sorted_bm25_indices[:100]): # Take top 100 for fusion
                if bm25_scores[idx] > 0:
                    bm25_ranks[product_names[idx]] = rank + 1
        
        # 2. ChromaDB search
        if self._initialized and self.model:
            try:
                query_embedding = self.model.encode([query])[0].tolist()
                chroma_results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=top_k * 2, # Fetch more for better fusion
                    include=["metadatas", "distances"]
                )
                for rank, meta in enumerate(chroma_results['metadatas'][0]):
                    product_name = meta.get('name')
                    if product_name:
                        semantic_ranks[product_name] = rank + 1
            except Exception as e:
                print(f"[WARN] Chroma search error: {e}")
        
        # 3. RRF Fusion
        # Score(d) = sum( 1 / (k + rank(d, r)) )
        k = 60
        rrf_scores = {}
        all_products = set(list(bm25_ranks.keys()) + list(semantic_ranks.keys()))
        
        for p in all_products:
            score = 0.0
            if p in bm25_ranks:
                score += 1.0 / (k + bm25_ranks[p])
            if p in semantic_ranks:
                score += 1.0 / (k + semantic_ranks[p])
            rrf_scores[p] = score
        
        sorted_results = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_results[:top_k]
    
    def expand_query(self, query: str) -> str:
        """Use LLM to expand query with clinical synonyms and related conditions"""
        if not self.use_groq or not self.groq_client:
            return query
            
        try:
            prompt = f"""Donne-moi 5 synonymes médicaux ou termes liés (français et anglais) pour cette recherche : '{query}'.
Retourne uniquement les mots séparés par des espaces. Pas d'explications."""
            
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=60
            )
            expansion = completion.choices[0].message.content.strip()
            return f"{query} {expansion}"
        except Exception:
            return query
    
    def extract_symptoms_from_query(self, query: str) -> List[str]:
        """Extract key symptoms from user query using keyword matching"""
        query_lower = query.lower()
        matched_keywords = []
        
        for symptom_category, keywords in SYMPTOM_KEYWORDS.items():
            for keyword in keywords:
                # Use flexible word matching
                if keyword.lower() in query_lower:
                    matched_keywords.append(keyword.lower())
        
        return matched_keywords
    
    def calculate_scores(self, query: str, query_embedding: np.ndarray, product: Dict, hybrid_score: float, clinical_concepts: Dict = None) -> Dict:
        """IMPROVED ALGORITHM: Multi-language symptom matching with LLM-boosted results"""
        
        clinical_concepts = clinical_concepts or {}
        detected_symptom = clinical_concepts.get('symptom', '').lower()
        detected_category = clinical_concepts.get('symptom_category', '').lower()
        
        # 1. SYMPTOM MATCH SCORE (70% weight) - 3-Tier Hierarchy
        # Extract direct keywords from user query
        matched_query_keywords = self.extract_symptoms_from_query(query)
        
        # Get metadata from product
        indications = product.get('indications', [])
        type_medical = product.get('type_medical', [])
        highlights = product.get('highlights', [])
        
        # Build normalized medical text
        def to_list(val):
            if val is None: return []
            return [val] if isinstance(val, str) else list(val)
            
        # 0. METADATA SANITIZATION: Clean text to avoid noise from storage/conservation instructions
        patterns_to_strip = [
            "conserver à l'abri", "à l'abri de la chaleur", "à l'abri du froid", "à l'abri de la lumière",
            "keep away from", "store in a cool", "lumière et de l'humidité", "chaleur et de l'humidité"
        ]
        
        def sanitize_med_text(text_list):
            cleaned = []
            for item in text_list:
                if not item: continue
                s = str(item).lower()
                for p in patterns_to_strip:
                    s = s.replace(p, " ")
                cleaned.append(s)
            return ' '.join(cleaned)

        product_medical_text = sanitize_med_text(to_list(indications) + to_list(type_medical) + to_list(highlights))
        
        # 0. METADATA SANITIZATION: Clean text to avoid noise from storage/conservation instructions
        patterns_to_strip = [
            "conserver à l'abri", "à l'abri de la chaleur", "à l'abri du froid", "à l'abri de la lumière",
            "keep away from", "store in a cool", "lumière et de l'humidité", "chaleur et de l'humidité",
            "conserver au froid", "conserver à température"
        ]
        
        def sanitize_med_text(text_list):
            cleaned = []
            for item in text_list:
                if not item: continue
                s = str(item).lower()
                for p in patterns_to_strip:
                    s = s.replace(p, " ")
                cleaned.append(s)
            return ' '.join(cleaned)

        product_medical_text = sanitize_med_text(to_list(indications) + to_list(type_medical) + to_list(highlights))
        
        # 0.5 LOCAL FALLBACK: If LLM failed, check for obvious respiratory keywords
        # This ensures the guardrail works even if Groq is rate-limited
        if detected_category == 'other' or not detected_category:
            respiratory_triggers = ['cold', 'rhume', 'grippe', 'toux', 'cough', 'fever', 'fièvre', 'gorge', 'throat', 'nez', 'nose']
            if any(t in query.lower() for t in respiratory_triggers):
                detected_category = 'respiratory'
                print(f"[FALLBACK] Local detection: query '{query}' -> respiratory")

        # 0.6 HARD CATEGORY BLOCKING (The Nuclear Option)
        # If detected symptom is Respiratory, but product is for Menopause, Slimming, or Face Care -> BLOCK ENTIRELY
        category_penalty = 1.0
        # FIX: Ensure categories is at least an empty list to avoid NoneType iteration error
        categories_list = product.get('categories') or []
        product_categories_str = ' '.join([str(c).lower() for c in categories_list])
        
        # --- CLINICAL EXCLUSION MATRIX (Universal Guardrails) ---
        # 1. SPECIALTY BLOCK: Joints/Muscles vs. Proctology/Hemorrhoids
        is_joint_query = any(k in query.lower() for k in ['articulation', 'joint', 'jointure', 'rhumatisme', 'arthrose', 'arthrite', 'm مفصل', 'مفاصل'])
        is_muscle_query = any(k in query.lower() for k in ['muscle', 'musculaire', 'عضلة', 'عضلات', 'تشنج'])
        is_procto_product = any(k in product_medical_text or k in product_categories_str for k in ['hémorroïde', 'hemorroïde', 'anale', 'rectal', 'hemostop', 'procto'])
        
        if (is_joint_query or is_muscle_query) and is_procto_product:
            category_penalty = 0.0
            print(f"[BLOCK] Hard blocked proctology product {product.get('name')} for joint/muscle query")
        
        if (is_joint_query or is_muscle_query):
            # STRICT BLOCK: Muscles/Joints vs. Slimming, Menstrual, or Pure Skin Care
            block_terms = ['minceur', 'slimming', 'drainage', 'brûleur', 'règle', 'menstruel', 'dysménorrhée', 'peau sèche', 'squameuse', 'anti-vergeture', 'acné', 'antirides']
            if any(t in product_medical_text or t in product_categories_str for t in block_terms):
                # Exception: unless it specifically mentions muscle/joint relief (unlikely for these)
                if not any(k in product_medical_text for k in ['muscle', 'articulation', 'rhumatisme']):
                    category_penalty = 0.0
                    print(f"[BLOCK] Hard blocked {product.get('name')} (Slimming/Skin product for Muscle/Joint query)")

        if detected_category == 'respiratory':
            # Strictly block products that should NEVER be recommended for a cold
            block_categories = ['ménopause', 'menopause', 'minceur', 'slimming', 'peau grasse', 'acné', 'antirides', 'visage', 'sun', 'soleil', 'contraception']
            if any(c in product_categories_str for c in block_categories):
                category_penalty = 0.0
                print(f"[BLOCK] Hard blocked {product.get('name')} for clinical incompatibility (Respiratory vs {product_categories_str})")
        
        elif any(k in query.lower() for k in ['contracep', 'pilule', 'contraception']):
            # STRICT BLOCK for CONTRACEPTION: No pregnancy-related products
            block_terms = ['prostate', 'adénome', 'prostatite', 'cheveux', 'calvitie', 'chute de cheveux', 'minceur', 'slimming', 'drainage', 'brûleur', 'rhume', 'toux', 'grossesse', 'pregnant', 'pregnancy', 'foetus', 'allaitement']
            if any(t in product_medical_text or t in product_categories_str or t in product_title for t in block_terms):
                category_penalty = 0.0
                print(f"[BLOCK] Hard blocked {product.get('name')} for clinical incompatibility (Contraception vs {product_medical_text[:30]})")

        elif detected_category == 'gynecology':
            # General gynecology: Block prostate or unrelated categories, but allow pregnancy terms (often in contraindications)
            block_terms = ['prostate', 'adénome', 'prostatite', 'cheveux', 'calvitie', 'chute de cheveux', 'minceur', 'slimming', 'drainage', 'brûleur', 'rhume', 'toux']
            if any(t in product_medical_text or t in product_categories_str for t in block_terms):
                category_penalty = 0.0
                print(f"[BLOCK] Hard blocked {product.get('name')} for clinical incompatibility (Gynecology vs {product_medical_text[:30]})")

            # NEW: SUB-CATEGORY BLOCKING (Period Pain vs Menopause)
            # If the user specifically mentions rules/period/menstrual, we nerf menopause products
            menstrual_keywords = ['règle', 'menstruel', 'period', 'dysménorrhée', 'crampe', 'doulour']
            menopause_keywords = ['ménopause', 'menopause', 'bouffée', 'chaleur', 'hormonal']
            
            is_menstrual_query = any(k in query.lower() for k in menstrual_keywords)
            is_menopause_product = any(k in product_medical_text or k in product_categories_str for k in menopause_keywords)
            
            # If it's a period pain query, don't show menopause products unless they also mention rules/cramps
            if is_menstrual_query and is_menopause_product:
                if not any(k in product_medical_text for k in ['règle', 'menstruel', 'crampe']):
                    category_penalty = 0.1 # Strong nerf
                    print(f"[BLOCK/NERF] Penalized {product.get('name')} (Menopause product for Period Pain query)")


        elif detected_category == 'prostate':
            # Block gynecology/menopause products
            block_terms = ['règles', 'menstruelle', 'ménopause', 'dysménorrhée', 'gynecology', 'femme']
            if any(t in product_medical_text or t in product_categories_str for t in block_terms):
                category_penalty = 0.0
                print(f"[BLOCK] Hard blocked {product.get('name')} for clinical incompatibility (Prostate vs Gynecology)")

        # --- NEW: SUB-CATEGORY GYNECOLOGY CROSS-BLOCKING ---
        is_pregnancy_query = any(k in query.lower() for k in ['grossesse', 'pregnant', 'pregnancy', 'enceinte', 'foetus', 'gestation'])
        is_menstrual_query = any(k in query.lower() for k in ['règle', 'menstruel', 'period', 'dysménorrhée', 'menstruation'])
        is_menopause_query = any(k in query.lower() for k in ['ménopause', 'menopause', 'bouffée', 'chaleur'])

        if is_pregnancy_query:
            # Block Menstrual, Menopause, and Hemorrhoid products during Pregnancy queries
            if any(k in product_medical_text or k in product_categories_str for k in ['règle', 'menstruel', 'dysménorrhée', 'ménopause', 'menopause', 'hémorroïde', 'hemostop']):
                if not any(k in product_medical_text for k in ['grossesse', 'pregnant', 'enceinte']):
                    category_penalty = 0.0
                    print(f"[BLOCK] Hard blocked {product.get('name')} (Incompatible for Pregnancy query)")
        
        elif is_menstrual_query:
            # Block Menopause and Pregnancy products during Menstrual queries
            if any(k in product_medical_text or k in product_categories_str for k in ['ménopause', 'menopause', 'grossesse', 'pregnant', 'enceinte']):
                 if not any(k in product_medical_text for k in ['règle', 'menstruel', 'period']):
                    category_penalty = 0.0
                    print(f"[BLOCK] Hard blocked {product.get('name')} (Meno/Pregnancy product for Menstrual query)")

        # --- BIOLOGICAL & POPULATION GUARDRAILS ---
        detected_pop = clinical_concepts.get('population', 'general').lower()
        # CRITICAL FIX: Use word boundaries to prevent 'women' from matching 'men'
        # and 'manage' from matching 'man', etc.
        is_man_query = any(re.search(rf'\b{k}\b', query.lower()) for k in ['homme', 'man', 'men', 'monsieur'])
        
        # 1. BIOLOGICAL IMPOSSIBILITY: Men cannot be pregnant/menopausal
        if is_man_query or detected_pop == 'man':
            # Strictly block pregnancy and menopause products for men
            if any(k in product_medical_text or k in product_categories_str for k in ['grossesse', 'pregnant', 'enceinte', 'ménopause', 'menopause', 'dysménorrhée', 'règles']):
                if not any(k in product_medical_text for k in ['fertilité masculine', 'prostate', 'virilité']):
                    category_penalty = 0.0
                    print(f"[BIOLOGICAL BLOCK] Blocked female-specific product {product.get('name')} for male query")

        # 3. MATERNAL VS BABY GUARDRAIL (Surgical Precision)
        if is_pregnancy_query:
            # A. Define direct maternal links
            direct_maternal_keywords = ['grossesse', 'pregnant', 'enceinte', 'vergeture', 'allaitement', 'conception', 'fer', 'acide folique', 'omega']
            has_direct_link = any(k in product_medical_text or k in product_categories_str for k in direct_maternal_keywords)
            
            # B. Identify Baby/Child products
            is_baby_brand = any(k in product.get('name', '').lower() for k in ['pediakids', 'pédiakids', 'baby'])
            is_baby_intent = any(k in product_medical_text or k in product_categories_str for k in ['nourrisson', 'bébé', 'enfant', 'change', 'érythème'])
            
            if (is_baby_brand or is_baby_intent) and not has_direct_link:
                category_penalty = 0.0
                print(f"[STRICT BLOCK] Blocked baby-only product {product.get('name')} for pregnancy query")
            
            # D. TOTAL DERMATOLOGY ISOLATION: No skin care/cosmetics for generic pregnancy queries
            # User requirement: "skin care shouldnt even show at all"
            is_skin_care = any(k in product_categories_str or k in product_medical_text for k in ['dermatologie', 'soin de la peau', 'skin care', 'cosmétique', 'hygiène', 'savon', 'crème visage', 'lait corps', 'vergeture'])
            if is_skin_care:
                # Block skin care entirely for generic pregnancy searches
                category_penalty = 0.0
                print(f"[STRICT BLOCK] Blocked Skin Care product {product.get('name')} for clinical pregnancy query")
            
            # C. Penalize Generic Hygiene (Safety catch)
            elif not has_direct_link:
                category_penalty *= 0.1
        if detected_pop == 'child':
            # Hard block: adult-specific conditions incompatible with children
            child_incompatible = [
                'règles', 'menstrual', 'dysménorrhée', 'ménopause', 'menopause',
                'bouffée de chaleur', 'prostate', 'andrology', 'fertilité', 'sexualité',
                # Pregnancy terms — CRITICAL: pregnancy products must never appear for children
                'grossesse', 'enceinte', 'maternel', 'maternité', 'allaitement',
                'conception', 'femme enceinte', 'prénatal', 'trimestre', 'gestation'
            ]
            if any(t in product_medical_text.lower() or t in product_categories_str.lower() for t in child_incompatible):
                category_penalty = 0.0
                print(f"[CLINICAL BLOCK] Blocked {product.get('name')} for children (pregnancy/adult product)")

        
        # EXTRACTED: Deep Semantic evaluation directly on medical text
        try:
            if product_medical_text.strip():
                product_medical_emb = self.model.encode([product_medical_text])[0]
                semantic_sim = float(cosine_similarity([query_embedding], [product_medical_emb])[0][0])
            else:
                semantic_sim = 0.05
        except:
            semantic_sim = 0.1
            
        symptom_match_score = 0.0
        query_lower = query.lower()

        # Use French symptom for product text matching (database is in French)
        # Prefer symptom_fr from new one-shot detector, fall back to legacy french_symptom
        if clinical_concepts.get('symptom_fr') and clinical_concepts.get('symptom_fr') not in ('unknown', 'none', ''):
            detected_symptom = clinical_concepts.get('symptom_fr').lower()
        elif clinical_concepts.get('french_symptom'):
            detected_symptom = clinical_concepts.get('french_symptom').lower()

        if detected_symptom:
            if detected_symptom in product_medical_text:
                symptom_match_score = 0.98  # Exact LLM Intent Match
            elif any(kw in detected_symptom for kw in product_medical_text.split()):
                symptom_match_score = 0.90

        # TIER 1.5: LLM Category Match (independent check)
        if symptom_match_score < 0.5:
            if detected_category != 'other' and detected_category in product_medical_text:
                symptom_match_score = max(symptom_match_score, 0.85)

        # TIER 1: DIRECT KEYWORD MATCH — always check, regardless of LLM result
        if symptom_match_score < 0.5:
            if matched_query_keywords:
                for kw in matched_query_keywords:
                    if kw in product_medical_text:
                        symptom_match_score = 0.95
                        break

        # TIER 2: CATEGORY-RELATED MATCH — always check if still low
        if symptom_match_score < 0.5:
            for cat, keywords in SYMPTOM_KEYWORDS.items():
                if any(kw.lower() in query_lower for kw in keywords):
                    if any(kw.lower() in product_medical_text for kw in keywords):
                        symptom_match_score = max(symptom_match_score, 0.85)
                        break

        # TIER 3: WORD MATCHING (Excluding stop-words)
        if symptom_match_score < 0.5:
            MEDICAL_STOP_WORDS = [
                'produit', 'produits', 'médicament', 'recommande', 'cherche', 'donne', 'urgent', 'mode', 'mood',
                'besoin', 'rechercher', 'trouve', 'avoir', 'product', 'recommend', 'search', 'find', 'need', 'give',
                'أريد', 'أبحث', 'أحتاج', 'دواء', 'منتج', 'اعطيني', 'عرض', 'normal', 'normale', 'flash', 'pharmacist'
            ]
            query_words = [w for w in query_lower.split() if len(w) > 3 and w not in MEDICAL_STOP_WORDS]
            if any(word in product_medical_text for word in query_words):
                symptom_match_score = max(symptom_match_score, 0.65)

        # Ensure symptom score is bounded (We NO LONGER nerf semantic similarity here!)
        symptom_match_score = max(0, min(1, symptom_match_score))
        
        # 2. SEMANTIC SCORE (Now dominates with 50% weight) - Query embedding match
        semantic = max(0, min(1, semantic_sim))
        
        # Title bump if they specifically look for a brand name
        product_title = product.get('name', '').lower()
        if any(w in product_title for w in query_lower.split() if len(w)>3):
            semantic = min(1.0, semantic + 0.05)
        
        # 3. TARGET SCORE (10% weight) - Population match
        target = product.get('target', [])
        target_score = 0.0
        if target is None:
            target = []
        elif isinstance(target, str):
            target = [target]
        
        if target:
            try:
                target_text = ' '.join(str(t).lower() for t in target)
                target_emb = self.model.encode([target_text])[0]
                target_score = float(cosine_similarity([query_embedding], [target_emb])[0][0])
                
                # HARD BOOST: Explicit population match (Normalized EN/FR/AR)
                pop_map = {
                    'adult': ['adulte', 'adult', 'grand', 'personne', 'homme', 'femme'],
                    'child': ['enfant', 'child', 'nourrisson', 'bébé', 'pédiatrique', 'pedia', 'junior'],
                    'pregnant': ['enceinte', 'pregnant', 'grossesse'],
                    'senior': ['senior', 'âgée', 'vieux', 'retraité']
                }
                detected_pop = clinical_concepts.get('population', 'general').lower()
                is_pop_match = False
                if detected_pop != 'general':
                    synonyms = pop_map.get(detected_pop, [detected_pop])
                    if any(s in target_text for s in synonyms):
                        is_pop_match = True
                
                if is_pop_match:
                    target_score = 1.0  # Force maximum target match if keyword present
                
                target_score = max(0, min(1, target_score))
            except Exception:
                target_score = 0.0
        
        # 4. COMPOSITION SCORE (3% weight)
        compositions = product.get('compositions', [])
        comp_score = 0.0
        if compositions is None:
            compositions = []
        elif isinstance(compositions, str):
            compositions = [compositions]
        
        if compositions:
            try:
                comp_text = ' '.join(str(c).lower() for c in compositions if c)
                if comp_text.strip():
                    comp_emb = self.model.encode([comp_text])[0]
                    comp_score = float(cosine_similarity([query_embedding], [comp_emb])[0][0])
                    comp_score = max(0, min(1, comp_score))
            except Exception:
                comp_score = 0.0
        
        # 5. PRICE SCORE (2% weight)
        price_str = product.get('prix_original', product.get('prix', '25 TND'))
        price = self._extract_price_float(price_str)
        if price <= 20:
            price_score = 1.0
        elif price <= 35:
            price_score = 0.9
        elif price <= 50:
            price_score = 0.8
        elif price <= 70:
            price_score = 0.6
        else:
            price_score = 0.4
        # 5. FINAL SCORE ASSEMBLY
        # Return raw 0-1 scores, but apply the category penalty here
        # Note: Weights will be applied in recommend() method
        return {
            'symptom_match': symptom_match_score * category_penalty,
            'semantic': semantic * category_penalty,
            'target': target_score,
            'composition': comp_score,
            'price': price_score
        }
    
    def get_script_for_product(self, product_name: str) -> Optional[Dict]:
        """Get sales script for a product"""
        for script_name, script in self.scripts_db.items():
            if script_name.lower() in product_name.lower() or product_name.lower() in script_name.lower():
                return script
        return None
    
    def recommend(self, query: str, role: str = "pharmacist", filters: Dict = None, 
                  urgent_mode: bool = False, lang: str = "en") -> List[Dict]:
        """Main recommendation method - Optimized with Two-Tier Caching"""
        filters = filters or {}
        
        # --- CACHE KEYS ---
        cache_version = "v24"
        # Tier 1: Search Cache (Raw clinical results, independent of language)
        search_key = f"search_{cache_version}_{query}_{role}_{json.dumps(filters, sort_keys=True)}_{urgent_mode}"
        # Tier 2: Localized Cache (Final output in specific language)
        local_key = f"final_{search_key}_{lang}"

        # 1. Check Tier 2: Instant fully localized hit
        if local_key in self._cache:
            print(f"[CACHE] Instant localized hit for '{query}' [{lang}]")
            return self._cache[local_key]

        if not self._initialized or not self.model:
            return []

        try:
            # 2. Check Tier 1: Cached Search (Skip heavy Hybrid Search & Scoring)
            formatted_results = self._cache.get(search_key)
            
            if not formatted_results:
                print(f"[SEARCH] Fresh search for '{query}'...")
                self.stats['total_searches'] += 1
                self.query_history.append(query)
                
                # Phase 0: Smart Clinical Detection (LLM-based)
                print(f"[SMART] Analyzing query: '{query}' [lang={lang}]")
                clinical_concepts = self.detector.detect_medical_concepts(query, language=lang)
                
                if clinical_concepts.get('clinical_error'):
                    print(f"[SMART] Clinical Error Detected: {clinical_concepts['clinical_error']}")
                    print(f"[SMART] Continuing anyway with fallback search for '{query}'")
                    # Don't return empty - proceed with search using original query
                    
                primary_symptom = clinical_concepts.get('symptom', '')
                search_query = query
                if clinical_concepts.get('symptom_fr') and clinical_concepts.get('symptom_fr') != 'unknown':
                     search_query = f"{query} {clinical_concepts['symptom_fr']}"
                
                if clinical_concepts.get('urgency') == 'urgent' or clinical_concepts.get('severity') == 'severe':
                    urgent_mode = True

                top_k = 10 if urgent_mode else TOP_K_RETRIEVAL
                final_k = 2 if urgent_mode else FINAL_TOP_K
                
                expanded_query = self.expand_query(search_query)
                hybrid_results = self.hybrid_search(expanded_query, top_k=top_k)
                
                # Relaxed fallback
                if len(hybrid_results) < 3:
                    if primary_symptom: hybrid_results = self.hybrid_search(primary_symptom, top_k=top_k)
                    if len(hybrid_results) < 2: hybrid_results = self.hybrid_search(query, top_k=50)
                
                query_embedding = self.model.encode([query])[0]
                scored_results = []
                
                for product_name, hybrid_score in hybrid_results:
                    product = self._get_product_by_name(product_name)
                    if not product: continue
                    
                    scores = self.calculate_scores(query, query_embedding, product, hybrid_score, clinical_concepts)
                    final_score = (
                        scores['symptom_match'] * SCORING_WEIGHTS['symptom_match'] +
                        scores['semantic'] * SCORING_WEIGHTS['semantic'] +
                        scores['target'] * SCORING_WEIGHTS['target'] +
                        scores['composition'] * SCORING_WEIGHTS['composition'] +
                        scores['price'] * SCORING_WEIGHTS['price']
                    )
                    scored_results.append({'name': product_name, 'product': product, 'score': final_score, 'scores': scores})

                scored_results.sort(key=lambda x: x['score'], reverse=True)
                final_list = [r for r in scored_results if r['score'] >= MIN_SCORE_THRESHOLD]
                
                if not final_list: return []
                    
                scored_results = final_list[:final_k]
                
                # Apply Filters
                filtered_results = []
                target_form = (filters.get('form') or '').lower()
                for r in scored_results:
                    # Budget
                    budget_max = filters.get('budget_max')
                    if budget_max and budget_max > 0:
                        price_val = self._extract_price_float(str(r['product'].get('prix') or r['product'].get('price') or r['product'].get('prix_original', '0')))
                        if price_val > budget_max: continue
                    
                    # Form
                    if target_form and target_form != 'all' and target_form != '':
                        prod_form = str(r['product'].get('forme', r['product'].get('form', ''))).lower()
                        form_groups = {'cream': ['crème', 'pommade', 'gel', 'lait', 'baume'], 'capsule': ['gélule', 'capsule', 'comprimé'], 'syrup': ['sirop', 'solution', 'buvable']}
                        valid_forms = form_groups.get(target_form, [target_form])
                        if not any(f in prod_form for f in valid_forms): continue
                    
                    filtered_results.append(r)
                
                # Final Formatting
                formatted_results = []
                for r in filtered_results:
                    product = r['product']
                    if role == "doctor":
                        formatted = self._format_for_doctor(r['name'], product, r['scores'], r['score'], query, lang)
                    else:
                        formatted = self._format_for_pharmacist(r['name'], product, r['scores'], r['score'], query, lang)
                    formatted['prescription'] = self.generate_prescription(product, query)
                    formatted_results.append(formatted)
                
                # Cache Search Results (FR/Raw version)
                self._cache[search_key] = formatted_results
                print(f"[SEARCH] Cached {len(formatted_results)} raw results for '{query}'")
            else:
                print(f"[CACHE] Tier 1 hit: Reusing search results for '{query}'")

            # 3. Localize the formatted results (Isolated via Deep Copy)
            if lang in ['en', 'ar'] and formatted_results:
                print(f"[SMART] Localizing {len(formatted_results)} results to {lang}...")
                # CRITICAL: Deep copy to prevent cache pollution
                localized_results = self._smart_batch_localize(copy.deepcopy(formatted_results), lang)
            else:
                localized_results = formatted_results

            # 4. Cache Tier 2 (Localized)
            self._cache[local_key] = localized_results
            return localized_results

        except Exception as e:
            print(f"[ERROR] {e}")
            import traceback
            traceback.print_exc()
            return []

    def _smart_batch_localize(self, results: List[Dict], lang: str) -> List[Dict]:
        """
        Translates all clinical fields in the results list using a single LLM pass.
        The most 'Smart' and professional way to handle multilingual product data.
        """
        if not self.use_groq or not self.groq_client:
            return results

        lang_name = {"ar": "Arabic", "en": "English"}.get(lang, "English")
        
        # Prepare the translatable payload (only fields that need translation)
        payload = []
        for i, p in enumerate(results):
            payload.append({
                "id": i,
                "name": p.get('name', ''),
                "brand": p.get('brand', ''),
                "indications": p.get('indications', []),
                "benefits": p.get('benefits', []),
                "target": p.get('target_population', []),
                "posology": p.get('posology', []),
                "contraindications": p.get('contraindications', []),
                "form": p.get('form', ''),
                "advice": p.get('advice', ''),
                "description": p.get('description', ''),
                "indications_detaillees": p.get('indications_detaillees', []),
                "compositions": p.get('compositions', []),
                "explanation": p.get('explanation', '')
            })

        prompt = (
            f"You are a medical data localizer for a professional AI assistant. "
            f"Translate the following JSON list of product data into {lang_name}. "
            f"CRITICAL RULES:\n"
            f"1. TOTAL LOCALIZATION: Every single field MUST be translated into {lang_name}. Do NOT leave any French or English text in 'indications', 'target', 'form', or 'explanation'.\n"
            f"2. BRAND PROTECTION: Keep the 'brand' name EXACTLY as it is (e.g., 'Vitonic' remains 'Vitonic', 'VITAL' remains 'VITAL'). Do not translate proper nouns of brands.\n"
            f"3. PRODUCT NAMES: Translate the descriptive words (e.g., 'Grossesse' -> 'Pregnancy' or 'حمل') but preserve the brand part.\n"
            f"4. OUTPUT: Return ONLY a valid JSON array of objects. Do NOT wrap it in a root object. No explanations.\n\n"
            f"DATA:\n{json.dumps(payload, ensure_ascii=False)}"
        )

        try:
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "system", "content": prompt}],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            
            # Extract and parse the response
            resp_content = completion.choices[0].message.content
            
            # --- Robust JSON Extraction ---
            try:
                # 1. Clean markdown if present
                if "```" in resp_content:
                    resp_content = re.sub(r'```(?:json)?\n?|\n?```', '', resp_content).strip()
                
                translated_data = json.loads(resp_content)
                
                # 2. Handle wrapped responses (some LLMs wrap in a key like 'data' or 'results')
                if isinstance(translated_data, dict):
                    # Find the first list value
                    for val in translated_data.values():
                        if isinstance(val, list):
                            translated_data = val
                            break
                    # If it's still a dict and no list found, it might be the list itself was the payload
                    # and it returned it as an object with indices. But usually it's a list.
                
                if not isinstance(translated_data, list):
                    print(f"[SMART] LLM did not return a list: {type(translated_data)}")
                    return results

            except Exception as parse_err:
                print(f"[SMART] JSON Parse error: {parse_err}")
                return results

            # Map back to original results
            for item in translated_data:
                idx = item.get('id')
                if idx is not None:
                    try:
                        # Handle string/float IDs from LLM
                        idx = int(float(idx))
                        if idx < len(results):
                            # Standardized safe update
                            def safe_update(field_name, target_key=None):
                                t_key = target_key or field_name
                                if field_name in item and t_key in results[idx]:
                                    results[idx][t_key] = item[field_name]

                            safe_update('name')
                            safe_update('indications')
                            safe_update('benefits')
                            safe_update('target', 'target_population')
                            safe_update('posology')
                            safe_update('contraindications')
                            safe_update('form')
                            safe_update('advice')
                            safe_update('description')
                            safe_update('indications_detaillees')
                            safe_update('compositions')
                            safe_update('explanation')
                            
                            # Protect Brand GAMME
                            original_brand = results[idx].get('brand', '')
                            if original_brand:
                                results[idx]['brand'] = original_brand
                    except (ValueError, TypeError):
                        continue

            return results
        except Exception as e:
            print(f"[SMART ERROR] Batch localization failed: {e}")
            return results
    
    def get_stats(self) -> Dict:
        """Get statistics with safe fallbacks"""
        try:
            print(f"[DEBUG] get_stats called - self.stats type: {type(self.stats)}")
            
            # Ensure stats is properly initialized
            if not isinstance(self.stats, dict):
                print(f"[WARN] self.stats not a dict, reinitializing...")
                self.stats = {
                    'total_searches': 0,
                    'symptom_counts': Counter(),
                    'population_counts': Counter(),
                    'top_recommendations': Counter(),
                    'feedback_scores': []
                }
            
            feedback_scores = self.stats.get('feedback_scores', [])
            print(f"[DEBUG] feedback_scores type: {type(feedback_scores)}, value: {feedback_scores}")
            
            return {
                'total_searches': self.stats.get('total_searches', 0),
                'top_symptom': self.stats.get('symptom_counts', Counter()).most_common(1)[0][0] if self.stats.get('symptom_counts') else 'None',
                'top_population': self.stats.get('population_counts', Counter()).most_common(1)[0][0] if self.stats.get('population_counts') else 'None',
                'top_product': self.stats.get('top_recommendations', Counter()).most_common(1)[0][0] if self.stats.get('top_recommendations') else 'None',
                'season': self.detect_season(),
                'avg_score': float(np.mean(feedback_scores)) if feedback_scores and len(feedback_scores) > 0 else 0
            }
        except Exception as e:
            print(f"[ERROR] get_stats error: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            return {
                'total_searches': 0,
                'top_symptom': 'None',
                'top_population': 'None',
                'top_product': 'None',
                'season': 'Unknown',
                'avg_score': 0
            }
    
    def add_feedback(self, product_name: str, is_helpful: bool):
        """Add feedback with safe initialization"""
        try:
            # Ensure stats is properly initialized
            if not isinstance(self.stats, dict):
                self.stats = {
                    'total_searches': 0,
                    'symptom_counts': Counter(),
                    'population_counts': Counter(),
                    'top_recommendations': Counter(),
                    'feedback_scores': []
                }
            
            if 'feedback_scores' not in self.stats:
                self.stats['feedback_scores'] = []
            
            self.stats['feedback_scores'].append(1 if is_helpful else 0)
            if is_helpful:
                self.product_popularity[product_name] += 2
        except Exception as e:
            print(f"[ERROR] add_feedback error: {e}")
    
    def get_trending_products(self, top_k: int = 5):
        return self.product_popularity.most_common(top_k)
    
    def get_trending_symptom(self):
        if self.stats['symptom_counts']:
            return self.stats['symptom_counts'].most_common(1)[0][0]
        return "fatigue"
    
    def generate_prescription(self, product: Dict, query: str) -> str:
        """Generate detailed prescription matching Streamlit parity"""
        name = product.get('name', 'Produit')
        form = product.get('forme', 'N/A')
        brand = product.get('gamme', 'VITAL')
        contenance = product.get('contenance', 'N/A')
        
        # Format Posology
        posology_list = product.get('posologie', [])
        posology_text = '\n'.join([f"• {p}" for p in posology_list]) if posology_list else "• Voir notice du produit"
        
        # Format Indications
        indications = product.get('indications', [])
        indications_text = ', '.join(indications) if indications else 'Non spécifiées'
        
        # Format Contraindications
        contraindications = product.get('contre_indications', [])
        contra_text = '\n'.join([f"• {c}" for c in contraindications]) if contraindications else "• Aucune connue"
        
        # Format Advice
        advice = product.get('conseils_utilisation', 'Administrer selon la notice')
        
        prescription = f"""
💊 PRESCRIPTION – {name}
────────────────────────────────────────────────────────────

📋 PRODUIT
Nom: {name}
Marque: {brand}
Forme: {form}
Contenance: {contenance}

🩺 INDICATIONS
{indications_text}

💊 POSOLOGIE
{posology_text}

📌 CONSEILS D'UTILISATION
{advice}

⚠️ CONTRE-INDICATIONS
{contra_text}

📝 NOTES
   • Prendre régulièrement pour de meilleurs résultats
   • Consulter le pharmacien si les symptômes persistent après 1 semaine
   • Tenir hors de portée des enfants
   • Respecter les conditions de conservation
"""
        return prescription.strip()
    
    def get_seasonal_recommendations(self) -> Dict:
        """Get recommendations based on current season"""
        season = self.detect_season()
        month = datetime.now().month
        
        seasonal_products = {
            '❄️ Winter': {
                'conditions': ['grippe', 'rhume', 'toux', 'immunite'],
                'recommendation': 'Boost your immunity with Vitamin C and Echinacea products'
            },
            '🌸 Spring': {
                'conditions': ['allergie', 'sinusite', 'energie'],
                'recommendation': 'Combat spring allergies and regain spring energy'
            },
            '☀️ Summer': {
                'conditions': ['digestion', 'hydratation', 'soleil'],
                'recommendation': 'Support your digestion and protect your skin during summer'
            },
            '🍂 Autumn': {
                'conditions': ['immunite', 'grippe', 'fatigue'],
                'recommendation': 'Prepare your body for cold season with immunity support'
            }
        }
        
        season_data = seasonal_products.get(season, {})
        return {
            'season': season,
            'conditions': season_data.get('conditions', []),
            'recommendation': season_data.get('recommendation', ''),
            'products_to_consider': self.recommend(' '.join(season_data.get('conditions', [])), role='pharmacist')[:3]
        }


engine = MedicalRecommendationEngine()

def get_engine():
    return engine

def export_to_csv(recommendations: List[Dict], filename: str = "recommendations.csv"):
    try:
        data = []
        for r in recommendations:
            row = {
                'Name': r['name'],
                'Score': r['score'],
                'Brand': r['brand'],
                'Form': r['form'],
                'Price': r.get('price', ''),
                'Indications': ', '.join(r.get('indications', [])[:2])
            }
            data.append(row)
        pd.DataFrame(data).to_csv(filename, index=False, encoding='utf-8-sig')
        return True
    except:
        return False

def export_to_json(recommendations: List[Dict], filename: str = "recommendations.json"):
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(recommendations, f, indent=2, ensure_ascii=False)
        return True
    except:
        return False

# --- PERFORMANCE CACHE ---
_response_cache = {}
_translation_cache = {}
_extraction_cache = {}

class VoiceAssistant:
    """AVA Voice Assistant - Conversation management with Groq LLM integration"""
    
    def __init__(self):
        """Initialize voice assistant with FFmpeg and Groq API"""
        import imageio_ffmpeg
        import shutil
        
        # Setup FFmpeg for audio processing
        try:
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            self._ffmpeg_dir = tempfile.mkdtemp()
            shutil.copyfile(ffmpeg_exe, os.path.join(self._ffmpeg_dir, "ffmpeg.exe"))
            if self._ffmpeg_dir not in os.environ["PATH"]:
                os.environ["PATH"] = self._ffmpeg_dir + os.pathsep + os.environ["PATH"]
        except Exception as e:
            print(f"[WARN] FFmpeg setup error: {e}")
            self._ffmpeg_dir = None
        
        # Initialize Groq LLM client
        self.groq_client = None
        try:
            api_key = os.environ.get("GROQ_API_KEY", "")
            if api_key:
                self.groq_client = groq.Groq(api_key=api_key)
                print("[OK] AVA Groq LLM client initialized")
        except Exception as e:
            print(f"[WARN] Groq client initialization failed: {e}")
    
    import functools
    @functools.lru_cache(maxsize=1)
    def _get_model(_self):
        """Load Whisper model (cached)"""
        return whisper.load_model("base")
    
    def detect_language(self, text):
        """Detect language: French, Arabic, or English - with improved accuracy
        
        This is a fallback method. Primary language detection comes from Whisper.
        Returns: language code ("en", "fr", "ar")
        """
        if not text or not isinstance(text, str):
            return "en"
        
        text_sample = text[:200].lower()  # Check first 200 chars
        
        # ===== ARABIC DETECTION =====
        # Arabic Unicode ranges: U+0600 to U+06FF (Arabic), U+0750 to U+077F (Arabic Supplement)
        arabic_count = len(re.findall(r'[\u0600-\u06FF\u0750-\u077F]', text))
        arabic_ratio = arabic_count / len(text_sample) if text_sample else 0
        
        if arabic_ratio > 0.15:  # If more than 15% of characters are Arabic
            return "ar"
        
        # ===== FRENCH DETECTION =====
        # French-specific accented characters
        french_chars = len(re.findall(r'[éèêàâçîïôûùü]', text_sample))
        
        # French-specific words and patterns
        french_words = [
            'bonjour', 'bonsoir', 'merci', 'oui', 'non', 'je', 'tu', 'il', 'elle', 'nous', 'vous',
            'et', 'ou', 'mais', 'donc', 'le', 'la', 'les', 'un', 'une', 'des', 'de', 'du', 'pour',
            'avec', 'sans', 'chez', 'où', 'quoi', 'que', 'qui', 'c\'est', 'ça', 's\'il', 'vous',
            'avant', 'après', 'durant', 'pendant', 'alors', 'aujourd', 'demain', 'hier',
            'produit', 'médicament', 'symptôme', 'douleur', 'fatigue', 'enceinte', 'enfant',
            'crème', 'gélule', 'comprimé', 'sirop', 'posologie', 'indication', 'contre'
        ]
        french_word_count = sum(1 for word in french_words if word in text_sample)
        
        # French contractions and structures
        french_structures = [
            r'\bc\'est\b', r'\bs\'il\b', r'\bl\'', r'\bd\'',  # Contractions
            r'qu\'', r'n\'', r'aujourd\'hui', r'c\'est'        # Common patterns
        ]
        french_structure_count = sum(len(re.findall(pattern, text_sample)) for pattern in french_structures)
        
        french_score = french_chars + (french_word_count * 2) + french_structure_count
        
        # ===== ENGLISH DETECTION =====
        # English-specific words
        english_words = [
            'the', 'a', 'is', 'are', 'am', 'be', 'have', 'has', 'do', 'does', 'will', 'would',
            'should', 'could', 'may', 'might', 'can', 'must', 'and', 'or', 'but', 'in', 'on',
            'at', 'to', 'for', 'with', 'from', 'by', 'as', 'of', 'about',
            'product', 'medicine', 'medication', 'symptom', 'pain', 'fatigue', 'pregnant', 'children',
            'cream', 'capsule', 'tablet', 'syrup', 'dosage', 'indication', 'side', 'effect'
        ]
        english_word_count = sum(1 for word in english_words if word in text_sample)
        
        # ===== DECISION LOGIC =====
        # High Arabic score → Arabic (very clear threshold)
        if arabic_ratio > 0.08:  # Lowered threshold for mixed-language queries like "وردو مكونات"
            return "ar"
        
        # Arabic keywords that indicate Arabic intent even in mixed-language queries
        # Only check first 300 chars for performance
        arabic_keywords = ['أريد', 'أبحث', 'أحتاج', 'أين', 'كيف', 'ماذا', 'متى', 'من', 'مكونات', 'تركيب', 'دواء', 'ألم', 'حبة', 'كبسولة', 'وردو']
        if any(keyword in text[:300] for keyword in arabic_keywords):
            return "ar"
        
        # Compare French vs English scores
        # French gets bonus if there are accented characters
        if french_score > english_word_count:
            return "fr"
        elif english_word_count > french_score:
            return "en"
        
        # Default: if no strong signals, check for presence of Arabic script one more time
        if arabic_count > 5:
            return "ar"
        
        # Default to English
        return "en"
    
    def clean_medical_query(self, text, lang="en"):
        """Remove conversation/intent filler words using regex for punctuation safety"""
        if not text:
            return ""
            
        # Words to remove (multilingual) - Expanded
        ignore_list = [
            'i', 'want', 'need', 'give', 'me', 'a', 'product', 'recommendation', 'for', 'mode', 'urgent', 'flash', 'normal', 'doctor', 'pharmacist', 'mood',
            'je', 'veux', 'un', 'produit', 'recommandation', 'pour', 'le', 'la', 'en', 'mode', 'urgent', 'flash', 'normal', 'normale', 'pharmacien', 'médecin', 'cherche',
            'أريد', 'أبحث', 'أحتاج', 'دواء', 'منتج', 'أدوية', 'إلى', 'الوضع', 'سريع', 'عادي', 'طبيب', 'صيدلي', 'search', 'find'
        ]
        
        # Create regex pattern: \b(word1|word2|...)\b
        # re is already imported globally
        ignore_pattern = '|'.join(map(re.escape, ignore_list))
        pattern = r'\b(' + ignore_pattern + r')\b'
        
        # Strip words
        cleaned = re.sub(pattern, "", text, flags=re.IGNORECASE)
        
        # Clean up double spaces and leading/trailing whitespace
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        
        # If we cleaned everything, return original for safety
        if not cleaned:
            return text
            
        return cleaned

    def extract_parameters_from_speech(self, text, user_lang="en"):
        """Extract medical and filter parameters from user speech using Groq LLM"""
        if not self.groq_client or not text:
            return {}
            
        # 1. CACHE CHECK: Instant response for repeated queries
        cache_key = f"{text.lower()}_{user_lang}"
        if cache_key in _extraction_cache:
            print(f"[CACHE] Hit for extraction: '{text[:20]}...'")
            return _extraction_cache[cache_key]

        try:
            # High-speed specialized prompt for parameter extraction
            extraction_prompt = f"""
            Extract medical search parameters from the user's text in {user_lang}.
            Categories and valid values:
            - budget: a number (max price). Ex: "20" or "price of 20"
            - form: ["All", "capsule", "syrup", "cream", "gel"]. Ex: "a capsule" -> "capsule"
            - population: ["All", "Pregnant", "Child", "Senior", "Adult"]. Ex: "for children" -> "Child"
            - rating: a number or string like "4★", "4.5★" (1 to 5). Ex: "4.5 rating" -> "4.5★"
            - mode: ["normal", "urgent", "flash"]
            - role: ["doctor", "pharmacist"]
            - specialty: Any medical specialty or "All"
            
            EXTREMLY IMPORTANT MAPPING RULES:
            1. If user says 'mood', contextually map it to 'mode' (if flash/urgent/normal) OR 'role' (if doctor/pharmacist).
            2. If user mentions "urgent", "flash", or "normal", set the 'mode' accordingly.
            3. If user mentions "doctor" or "pharmacist", set the 'role' accordingly.
            
            USER TEXT: "{text}"
            
            Return ONLY a valid JSON object with these keys. If a value is not mentioned, use null.
            Example: {{"budget": 20, "form": "capsule", "mode": "urgent", "role": "pharmacist", "population": null, "rating": "4.5★", "specialty": null}}
            """
            
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "system", "content": "You are a precise medical parameter extractor. Return ONLY JSON."},
                          {"role": "user", "content": extraction_prompt}],
                temperature=0.0,
                max_tokens=150,
                response_format={"type": "json_object"}
            )
            
            params = json.loads(completion.choices[0].message.content)
            print(f"[EXTRACT] Parameters found: {params}")
            
            # Store in cache
            _extraction_cache[cache_key] = params
            return params
        except Exception as e:
            print(f"[ERROR] Parameter extraction failed: {e}")
            return {}

    def translate_query_to_french(self, query, source_lang):
        """Translate query to French if needed (database is French-only)
        
        Since the product database contains only French product names and descriptions,
        we need to translate English/Arabic queries to French for the search.
        Returns the translated query or original if already French.
        """
        if source_lang == "fr" or not query:
            return query
        
        # Check if Groq client is available
        if not self.groq_client:
            print(f"[WARN] Groq client not available. Returning original query: '{query}'")
            return query
        
        try:
            print(f"[TRANSLATE] {source_lang.upper()} -> FR: '{query[:50]}'")
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "You are a medical translator. Translate the input query to clinical French. Output ONLY the translation. DO NOT provide lists, DO NOT provide multiple options, DO NOT explain. Just output the clinical French equivalent of the query."},
                    {"role": "user", "content": query}
                ],
                temperature=0.0,
                max_tokens=50
            )
            
            french_query = completion.choices[0].message.content.strip()
            # Safety: Strip common chatty prefixes
            french_query = re.sub(r'^(?:the translation is|la traduction est|voici|traduction|translation|french translation):\s*', '', french_query, flags=re.I)
            french_query = french_query.strip('"\'').strip()
            
            print(f"[TRANSLATE] Result: '{french_query}'")
            return french_query
            
        except Exception as e:
            print(f"[ERROR] Translation failed: {e}. Using original query: '{query}'")
            return query
    
    def translate_product_descriptions(self, results, target_lang):
        """Translate product details from French to target language (EN/AR) in batch"""
        target_lang = str(target_lang).lower()
        if target_lang == "fr" or not results or not self.groq_client:
            return results
        
        try:
            lang_name = {"en": "English", "ar": "Arabic"}.get(target_lang, target_lang)
            
            # Check cache for each product first
            translated_results = []
            products_to_translate = []
            
            for product in results:
                cache_key = f"{product.get('name')}_{target_lang}"
                if cache_key in _translation_cache:
                    translated_results.append(_translation_cache[cache_key])
                else:
                    products_to_translate.append(product)
            
            if not products_to_translate:
                return translated_results
                
            print(f"[PRODUCT_TRANSLATE] Translating {len(products_to_translate)} new products to {lang_name}")
            
            # Group products in batch of 5
            batch_size = 5
            for i in range(0, len(products_to_translate), batch_size):
                batch = products_to_translate[i:i+batch_size]
                items_to_llm = []
                
                for product in batch:
                    fields = {
                        # Only translate human-readable text fields
                        # 'compositions' is EXCLUDED — pharmaceutical terms are international and the LLM scrambles them
                        "indications": " ".join(product.get("indications", [])) if isinstance(product.get("indications"), list) else product.get("indications", ""),
                        "explanation": product.get("explanation", ""),
                        "benefits": " ".join(product.get("benefits", [])) if isinstance(product.get("benefits"), list) else product.get("benefits", ""),
                        "advice": product.get("advice", ""),
                        "posology": " ".join(product.get("posology", [])) if isinstance(product.get("posology"), list) else product.get("posology", ""),
                        "target_population": " ".join(product.get("target_population", [])) if isinstance(product.get("target_population"), list) else product.get("target_population", "")
                    }

                    items_to_llm.append({
                        "id": i + batch.index(product),
                        "fields": {k: v for k, v in fields.items() if v}
                    })

                if not items_to_llm:
                    translated_results.extend(batch)
                    continue

                try:
                    # Language-specific examples to avoid leakage
                    if target_lang == "ar":
                        lang_examples = (
                            f"   - For ARABIC: 'Grossesse' -> 'حمل', 'Fer' -> 'حديد', 'Capsules' -> 'كبسولة', 'Comprimés' -> 'حبات', 'Sirop' -> 'شراب'.\n"
                            f"   - Format Example: [Vitonic Trio حمل 30 كبسولة].\n"
                        )
                    else:  # English
                        lang_examples = (
                            f"   - For ENGLISH: 'Grossesse' -> 'Pregnancy', 'Fer' -> 'Iron', 'Capsules' -> 'Capsules', 'Comprimés' -> 'Tablets', 'Sirop' -> 'Syrup'.\n"
                            f"   - Format Example: [Vitonic Trio Pregnancy 30 Capsules].\n"
                        )

                    translation_prompt = (
                        f"You are a professional medical translator. Translate the following product details from French to {lang_name}.\n"
                        f"1. BRAND NAMES: Keep 'Vitonic', 'VITAL', 'Omevie', 'Fersang' EXACTLY as they are.\n"
                        f"2. PRODUCT NAMES: ALWAYS translate descriptive French words to {lang_name}. \n"
                        f"{lang_examples}"
                        f"3. FIELDS: Translate 'indications', 'explanation', 'benefits', 'advice', 'posology', 'target_population', 'compositions' into natural {lang_name}.\n"
                        f"4. NO LEAKAGE: Do NOT use any Arabic characters in English translations. Do NOT use any French words in the final output.\n"
                        f"5. CLINICAL ACCURACY: 'Grossesse' means 'Pregnancy' (حمل). It does NOT mean 'Contraception' (منع حمل).\n"
                        "Return ONLY a JSON object where 'products' is an array of objects, each having the same 'id' and translated 'fields'.\n\n"
                        f"{json.dumps({'products': items_to_llm}, ensure_ascii=False)}"
                    )



                    
                    completion = self.groq_client.chat.completions.create(
                        model="llama-3.1-8b-instant",
                        messages=[{"role": "user", "content": translation_prompt}],
                        temperature=0.0,
                        response_format={"type": "json_object"},
                        max_tokens=2048
                    )
                    
                    raw_data = json.loads(completion.choices[0].message.content)
                    translated_list = raw_data.get("products", [])
                    
                    # Map back to original products
                    for product in batch:
                        t_prod = product.copy()
                        product_id = i + batch.index(product)
                        match = next((item for item in translated_list if item.get('id') == product_id), None)
                        if match and 'fields' in match:
                            f = match['fields']
                            # PROTECTED FIELDS: Never overwrite name/brand from LLM — keep originals
                            protected_keys = {'name', 'brand', 'score', 'price', 'form', 'contenance', 'role_specific'}
                            for key, val in f.items():
                                if key in protected_keys:
                                    continue  # Preserve original
                                if key in ["indications", "benefits", "posology", "target_population", "compositions"] and isinstance(product.get(key), list):
                                    t_prod[key] = [val]
                                else:
                                    t_prod[key] = val

                            # Update cache
                            _translation_cache[f"{product.get('name')}_{target_lang}"] = t_prod
                            print(f"[PRODUCT_TRANSLATE] Success for {product.get('name')}")
                        else:
                            print(f"[PRODUCT_TRANSLATE] No match found for id {product_id} in LLM response")
                        translated_results.append(t_prod)

                except Exception as e:
                    print(f"[WARN] Batch translation failed for batch {i}: {e}")
                    translated_results.extend(batch)
            
            return translated_results
        except Exception as e:
            print(f"[WARN] Global translation failed: {e}")
            return results


    
    def detect_urgency(self, text):
        """Detect urgency level from text"""
        text_lower = text.lower()
        if "flash" in text_lower or "plus vite" in text_lower:
            return "flash"
        if "urgence" in text_lower or "pressé" in text_lower:
            return "urgence"
        return "normal"
    
    def detect_role_from_input(self, text):
        """SMART: Detect if speaker mentions they're doctor/pharmacist"""
        text_lower = text.lower()
        doctor_indicators = ['je suis médecin', 'i am doctor', "i'm a doctor", 'am doctor', 'je suis doctor', 'médecin speaking']
        pharmacist_indicators = ['je suis pharmacien', 'i am pharmacist', "i'm a pharmacist", 'am pharmacist', 'je suis pharmacist', 'pharmacien speaking']
        
        if any(ind in text_lower for ind in doctor_indicators):
            return "doctor"
        elif any(ind in text_lower for ind in pharmacist_indicators):
            return "pharmacist"
        return None
    
    def limit_by_mode(self, results, mode):
        """FIX_3: Limit results based on voice mode"""
        if mode == "flash":
            return results[:1]  # 1 product for flash
        elif mode == "urgent":
            return results[:2]  # 2 products for urgent
        else:
            return results[:5]  # Up to 5 for normal
    
    def get_language_filtered_history(self, conversation_history, target_lang):
        """FIX_5: Keep only messages in target language to avoid language confusion"""
        filtered = []
        for msg in conversation_history[-10:]:  # Last 10 messages
            msg_content = msg.get('content', '')
            if not msg_content:
                continue
            msg_lang = self.detect_language(msg_content)
            # Keep messages in same language or system messages
            if msg_lang == target_lang or msg.get('role') == 'system':
                filtered.append(msg)
        return filtered
    
    def speech_to_text(self, audio_bytes, source_name=None, mime_type=None):
        """Convert audio bytes to text using Groq Whisper (Primary) or Local Whisper (Fallback)
        Returns: tuple (transcribed_text, detected_language_code)
        """
        tmp_path = None
        try:
            # Infer container/codec extension to avoid decoding issues when frontend sends webm/ogg.
            ext = ".wav"
            src = (source_name or "").lower()
            mt = (mime_type or "").lower()
            if src.endswith(".webm") or "webm" in mt:
                ext = ".webm"
            elif src.endswith(".ogg") or "ogg" in mt:
                ext = ".ogg"
            elif src.endswith(".mp3") or "mpeg" in mt:
                ext = ".mp3"
            elif src.endswith(".m4a") or "mp4" in mt:
                ext = ".m4a"

            # Save audio to temp file with detected extension
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as fp:
                fp.write(audio_bytes)
                tmp_path = fp.name
            print(f"[VOICE] STT input format: ext={ext}, mime={mime_type}, source={source_name}")
            
            # 1. ENHANCED MEDICAL PROMPT
            # Includes brand names and common symptoms to guide Whisper towards correct spelling
            medical_prompt = (
                "VITAL, Vitonic, Omevie, Oligovit, Bactol, Phytothera, Pediakids, Laboratoires Vital, "
                "surmenage, concentration, examens, fatigue, stress, mémoire, gélules, sirop, crème, "
                "shampoing, pellicule, pénicule, pharmacie, ordonnance, dosage, posologie, "
                "دواء, فيتال, فيتونيك, تركيز, تعب, مكمل غذائي, صيدلية"
            )

            transcribed_text = ""
            detected_lang = "en"
            
            # 2. ATTEMPT GROQ CLOUD WHISPER (High Accuracy)
            if self.groq_client:
                try:
                    print(f"[VOICE] Attempting Groq Whisper-v3-Turbo...")
                    with open(tmp_path, "rb") as audio_file:
                        # We use whisper-large-v3-turbo for optimal speed/accuracy balance
                        transcription = self.groq_client.audio.transcriptions.create(
                            file=(tmp_path, audio_file.read()),
                            model="whisper-large-v3",
                            prompt=medical_prompt,
                            response_format="verbose_json",
                            temperature=0.0
                        )
                    
                    transcribed_text = transcription.text.strip()
                    whisper_lang = getattr(transcription, 'language', 'en')
                    print(f"[GROQ_WHISPER] Success! Accuracy Level: High")
                    
                    # Map language
                    lang_mapping = {"french": "fr", "arabic": "ar", "english": "en", "fr": "fr", "ar": "ar", "en": "en"}
                    detected_lang = lang_mapping.get(whisper_lang.lower(), self.detect_language(transcribed_text))
                    
                except Exception as groq_err:
                    print(f"[WARN] Groq Whisper failed, falling back to local: {groq_err}")
                    transcribed_text = "" # Reset to trigger fallback

            # 3. FALLBACK TO LOCAL WHISPER (Base Model)
            if not transcribed_text:
                print(f"[VOICE] Falling back to local Whisper 'base' model...")
                model = self._get_model()
                result = model.transcribe(tmp_path, initial_prompt=medical_prompt)
                transcribed_text = result["text"].strip()
                whisper_lang = result.get("language", "en")
                
                lang_mapping = {"en": "en", "fr": "fr", "ar": "ar"}
                detected_lang = lang_mapping.get(whisper_lang.lower(), "en")

            # Clean up
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)
            
            print(f"[WHISPER] Final Text: {transcribed_text[:60]}... | Lang: {detected_lang}")
            return transcribed_text, detected_lang
            
        except Exception as e:
            print(f"[ERROR] Global Speech to text failure: {e}")
            if tmp_path and os.path.exists(tmp_path):
                try: os.unlink(tmp_path)
                except: pass
            if "No space left on device" in str(e):
                return "__STT_STORAGE_ERROR__", "en"
            return "", "en"
    
    def _tts_elevenlabs(self, text, lang="en"):
        """Primary TTS: ElevenLabs multilingual API (AR/FR/EN)."""
        import requests
        api_key = os.environ.get("ELEVEN_LABS_API_KEY", "")
        if not api_key:
            print("[TTS] ❌ No ELEVEN_LABS_API_KEY found in environment")
            return None

        # Premade fallback voices (guaranteed to work on free/starter plans)
        defaults = {
            "en": "cgSgspJ2msm6clMCkdW9", # Jessica
            "fr": "XrExE9yKIg1WjnnlVkGX", # Matilda
            "ar": "Xb7hH8MSUJpSbSDYk0k2", # Alice
        }
        
        # Get from env or use working defaults
        voice_id = os.environ.get(f"ELEVEN_LABS_VOICE_{lang.upper()}")
        if not voice_id or len(voice_id) < 10:
            voice_id = defaults.get(lang, defaults["en"])

        print(f"[TTS] Calling ElevenLabs for text: '{text[:30]}...' | Lang: {lang} | Voice: {voice_id}")
        
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg"
        }
        payload = {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.45,
                "similarity_boost": 0.8,
                "style": 0.3,
                "use_speaker_boost": True
            }
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=25)
            if resp.status_code == 200 and resp.content:
                print(f"[TTS] ✅ ElevenLabs Success: {len(resp.content)} bytes")
                return resp.content
            
            print(f"[TTS] ❌ ElevenLabs Error {resp.status_code}: {resp.text[:200]}")
            return None
        except Exception as e:
            print(f"[TTS] ❌ ElevenLabs Request Exception: {e}")
            return None

    async def _async_edge_tts(self, text, lang="en"):
        """Fallback TTS: Microsoft Edge TTS"""
        try:
            edge_voices = {
                "fr": "fr-FR-DeniseNeural",
                "en": "en-GB-SoniaNeural",
                "ar": "ar-AE-FatimaNeural"
            }
            voice = edge_voices.get(lang, "en-GB-SoniaNeural")
            communicate = edge_tts.Communicate(text, voice)
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data if audio_data else None
        except Exception as e:
            print(f"[TTS] Edge TTS fallback failed: {e}")
            return None

    def text_to_speech(self, text, lang="fr"):
        """TTS: ElevenLabs (primary) → Edge TTS (fallback)"""
        if not text or not text.strip():
            return None

        # Level 1 – ElevenLabs
        print(f"[TTS] Attempting ElevenLabs ({lang})...")
        audio = self._tts_elevenlabs(text, lang)
        if audio:
            return audio

        # Level 2 – Edge TTS
        print(f"[TTS] Falling back to Edge TTS ({lang})...")
        try:
            return asyncio.run(self._async_edge_tts(text, lang))
        except RuntimeError:
            import threading
            result = [None]
            def _run():
                try:
                    result[0] = asyncio.run(self._async_edge_tts(text, lang))
                except Exception as e:
                    print(f"[TTS] Threaded Edge TTS failed: {e}")
            t = threading.Thread(target=_run)
            t.start()
            t.join()
            return result[0]
    
    def clean_for_tts(self, text: str) -> str:
        """Clean response text for TTS: strip [brackets] (read as 'astrix') and replace TND → dinars."""
        if not text:
            return text
        # Remove brackets but keep inner content: [Product Name] -> Product Name
        cleaned = re.sub(r'\[([^\]]+)\]', r'\1', text)
        # Replace TND with dinars for natural speech
        cleaned = re.sub(r'\bTND\b', 'dinars', cleaned, flags=re.IGNORECASE)
        # Strip any remaining markdown bold markers
        cleaned = cleaned.replace('**', '')
        return cleaned

    def _localize_product_name(self, product_name, lang="en"):
        """Localize product names by translating descriptive words while keeping brand names.
        Example: "Vitonic Pregnancy 30 Capsules" → [EN] "Vitonic Pregnancy 30 Capsules" / [AR] "Vitonic حمل 30 كبسولة"
        """
        if lang == "en" or not product_name:
            return product_name
        
        # Avoid complex localization - the product descriptions are already being translated by translate_product_descriptions()
        # Just return the original name; the descriptions in product context are already localized
        return product_name

    def _build_product_context(self, results, lang="en", user_role="pharmacist", mode="normal"):
        """Build role-aware product context — includes all data for follow-up Q&A."""
        if not results:
            return ""
        
        limit = 1 if mode == "flash" else 2 if mode == "urgent" else 5
        is_doctor = (user_role or '').lower() == 'doctor'
        lines = []
        
        for i, r in enumerate(results[:limit], 1):
            name = r.get('name', 'Product')
            ind = r.get('indications', [])
            comp = r.get('compositions', [])
            target = r.get('target_population', r.get('target', []))
            price = r.get('price', r.get('prix', 'N/A'))
            poso = r.get('posology', [])
            adv = r.get('advice', '')
            ben = r.get('benefits', [])
            expl = r.get('explanation', '')
            
            indications = ", ".join(ind) if isinstance(ind, list) else str(ind)
            composition = ", ".join(comp) if isinstance(comp, list) else str(comp)
            for_whom = ", ".join(target) if isinstance(target, list) else str(target)
            posology = ", ".join(poso) if isinstance(poso, list) else str(poso)
            benefits = ", ".join(ben) if isinstance(ben, list) else str(ben)
            
            entry = (
                f"{i}. [{name}]\n"
                f"   - Indications: {indications}\n"
                f"   - Composition: {composition}\n"
                f"   - For: {for_whom}\n"
                f"   - Posology: {posology}\n"
                f"   - Benefits: {benefits}\n"
                f"   - Advice: {adv}\n"
                f"   - Explanation: {expl}\n"
                f"   - Price: {price}"
            )
            
            if is_doctor:
                contra = r.get('contraindications', [])
                contra_str = ", ".join(contra) if isinstance(contra, list) and contra else "None known"
                entry += f"\n   - Contra-indications: {contra_str}"
            
            lines.append(entry)
            
        return "\n".join(lines)

    def _extract_budget_constraint(self, user_message: str) -> Tuple[Optional[float], Optional[str]]:
        """Extract a budget limit and direction from a user follow-up."""
        text = (user_message or "").lower()
        price_hint = any(
            keyword in text
            for keyword in [
                "under", "below", "less than", "moins", "moins de", "sous",
                "inférieur", "inferieur", "prix", "price", "cost", "coût",
                "dinar", "dinars", "tnd", "dt"
            ]
        )
        if not price_hint:
            return None, None

        patterns = [
            r'(?:under|below|less than)\s*(\d+(?:[.,]\d+)?)',
            r'(?:moins de|moins|sous|inf[ée]rieur(?:e)?(?: à| à)?|en dessous de)\s*(\d+(?:[.,]\d+)?)',
            r'(\d+(?:[.,]\d+)?)\s*(?:dinars?|tnd|dt)\b',
            r'(\d+(?:[.,]\d+)?)\s*(?:€|eur|euros?)\b'
        ]

        amount = None
        for pattern in patterns:
            match = re.search(pattern, text, re.I)
            if match:
                try:
                    amount = float(match.group(1).replace(',', '.'))
                    break
                except Exception:
                    continue

        if amount is None:
            return None, None

        is_under = any(
            keyword in text
            for keyword in ["under", "below", "less than", "moins", "moins de", "sous", "inférieur", "inferieur", "en dessous de"]
        )
        return amount, ("under" if is_under else "over")

    def _extract_followup_topic_terms(self, conversation_history) -> List[str]:
        """Infer topic keywords from the most recent assistant recommendation."""
        if not conversation_history:
            return []

        stopwords = {
            "the", "and", "for", "with", "from", "your", "this", "that", "de", "des",
            "du", "la", "le", "les", "et", "pour", "une", "un", "aux", "price", "prix",
            "dinars", "dinar", "tnd", "dt", "score", "product", "produit"
        }

        for message in reversed(conversation_history):
            if message.get("role") != "assistant":
                continue

            content = message.get("content", "")
            names = re.findall(r'\[(.*?)\]', content)
            if not names:
                continue

            terms = []
            for name in names:
                for token in re.findall(r"[A-Za-zÀ-ÿ]{4,}", name.lower()):
                    if token not in stopwords:
                        terms.append(token)

            if terms:
                return list(dict.fromkeys(terms))

        return []

    def _find_affordable_alternatives(self, budget_max: float, topic_terms: List[str], limit: int = 3) -> List[Dict]:
        """Search the full catalog for products that fit a budget follow-up."""
        candidates = []

        for product_name, product in self.products_db.items():
            price_text = self._get_product_price(product)
            price_value = self._extract_price_float(price_text)
            if price_value <= 0 or price_value > budget_max:
                continue

            searchable_text = " ".join(
                str(part)
                for part in [
                    product_name,
                    product.get("brand", ""),
                    product.get("description", ""),
                    product.get("indications", []),
                    product.get("benefits", []),
                    product.get("compositions", []),
                    product.get("target_population", product.get("target", [])),
                ]
            ).lower()

            match_score = 0
            for term in topic_terms:
                if term and term in searchable_text:
                    match_score += 1

            candidates.append((match_score, price_value, product_name, product, price_text))

        if not candidates:
            return []

        candidates.sort(key=lambda item: (-item[0], item[1], item[2].lower()))

        results = []
        for match_score, price_value, product_name, product, price_text in candidates[:limit]:
            results.append(
                {
                    "name": product_name,
                    "product": product,
                    "score": float(match_score),
                    "scores": {
                        "symptom_match": float(match_score),
                        "semantic": 0.0,
                        "target": 0.0,
                        "composition": 0.0,
                        "price": 0.0,
                    },
                    "price": price_text,
                    "budget_price": price_value,
                }
            )

        return results

    def _format_budget_followup_response(self, budget_max: float, topic_terms: List[str], lang: str = "en") -> Tuple[str, List[Dict]]:
        """Return a budget-aware shortlist for follow-up questions."""
        affordable = self._find_affordable_alternatives(budget_max, topic_terms)
        if not affordable:
            if lang == "fr":
                return f"Je n'ai pas trouvé de produit sous {budget_max:g} dinars dans ce contexte.", []
            if lang == "ar":
                return f"لم أجد أي منتج بسعر أقل من {budget_max:g} دينار في هذا السياق.", []
            return f"I couldn't find any products under {budget_max:g} dinars in this context.", []

        limit = len(affordable)
        if lang == "fr":
            intro = f"Voici des options sous {budget_max:g} dinars :\n\n"
            question = "Laquelle vous convient le mieux ?"
            lines = []
            for i, item in enumerate(affordable[:limit], 1):
                product = item.get("product", {})
                name = item.get("name", "Produit")
                desc = product.get("indications", ["Usage général"])
                desc_text = desc[0] if isinstance(desc, list) and desc else str(desc)
                lines.append(f"{i}. [{name}] — {desc_text}. Prix: {item.get('price', 'N/A')}.")
            return intro + "\n".join(lines) + "\n\n" + question, affordable[:limit]

        if lang == "ar":
            intro = f"إليك بعض الخيارات بسعر أقل من {budget_max:g} دينار:\n\n"
            question = "أيها يناسبك أكثر؟"
            lines = []
            for i, item in enumerate(affordable[:limit], 1):
                product = item.get("product", {})
                name = item.get("name", "منتج")
                desc = product.get("indications", ["استخدام عام"])
                desc_text = desc[0] if isinstance(desc, list) and desc else str(desc)
                lines.append(f"{i}. [{name}] — {desc_text}. السعر: {item.get('price', 'N/A')}.")
            return intro + "\n".join(lines) + "\n\n" + question, affordable[:limit]

        intro = f"Here are options under {budget_max:g} dinars:\n\n"
        question = "Which one fits you best?"
        lines = []
        for i, item in enumerate(affordable[:limit], 1):
            product = item.get("product", {})
            name = item.get("name", "Product")
            desc = product.get("indications", ["General use"])
            desc_text = desc[0] if isinstance(desc, list) and desc else str(desc)
            lines.append(f"{i}. [{name}] — {desc_text}. Price: {item.get('price', 'N/A')}.")
        return intro + "\n".join(lines) + "\n\n" + question, affordable[:limit]

    
    def generate_llm_response(self, user_message, conversation_history, results=None, mode="normal", force_lang=None, user_role=None, clinical_error=None, is_new_search=False):
        """Generate response adapted to user role (doctor/pharmacist) and mode (normal/urgent/flash)"""
        results = results or []
        detected = self.detect_language(user_message)
        user_msg_lower = user_message.lower()
        
        # STRICT LANGUAGE FILTER: Only allow ar, fr, en
        allowed = ["ar", "fr", "en"]
        lang = force_lang if force_lang in allowed else (detected if detected in allowed else "en")
        
        print(f"[DETECT_LANG] User message: '{user_message[:50]}...' → Detected: {detected} | Using: {lang}")
        # Products are pre-translated by the caller (app.py) — no translation here.
        # Translating again would cause hallucinated/scrambled names via double LLM calls.
        
        filtered_history = self.get_language_filtered_history(conversation_history, lang)
        product_context = self._build_product_context(results, lang, user_role or "pharmacist", mode) if results else ""
        
        print(f"[DEBUG] generate_llm_response: lang={lang}, force_lang={force_lang}, num_results={len(results)}, mode={mode}")
        print(f"[DEBUG] product_context preview: {product_context[:200] if product_context else 'EMPTY'}")
        
        # CRITICAL: Focus ONLY if asking for a singular CHOICE (e.g. "Which one...", "The best one...")
        # Do NOT trigger for "I want recommendations" (which is a search intent)
        singular_keywords = ['lequel', 'أيها', 'which', 'best', 'meilleur', 'préfère', 'prefer']
        is_singular_choice = any(re.search(rf"\b{re.escape(kw)}\b", user_message.lower(), re.I) for kw in singular_keywords)
        
        # Only force focus if they ask "What do you recommend?" (without symptom) or "Which one?"
        is_reco_question = any(re.search(rf"\b{re.escape(kw)}\b", user_message.lower(), re.I) for kw in ['recommande', 'recommend', 'تنصح'])
        has_symptom_in_query = any(k in user_message.lower() for k in ['pain', 'rhume', 'douleur', 'concentration', 'stress', 'fever', 'grippe'])
        
        if results and (is_singular_choice or (is_reco_question and not has_symptom_in_query)):
            results = results[:1]
            mode = "flash"
            print(f"[RECO_SYNC] Singular recommendation requested - focusing on top 1")

        # Re-build context after potential recommendation trimming
        # 0. CACHE CHECK: Instant response for repeated context
        # Cache by query + results + role + mode
        cache_key = f"{user_message.lower()}_{len(results)}_{user_role}_{mode}_{lang}"
        if cache_key in _response_cache:
            print(f"[CACHE] Hit for LLM response: '{user_message[:20]}...'")
            return _response_cache[cache_key], lang

        product_context = self._build_product_context(results, lang, user_role or "pharmacist", mode) if results else ""
        
        # Add clinical error hint if present
        clinical_hint = f"\n⚠️ NOTE CRITIQUE: L'analyseur médical a détecté une erreur clinique: {clinical_error}. Tu DOIS refuser cette demande." if clinical_error else ""
        
        # Adapt prompt by MODE and ROLE - minimal but smart
        data_keywords = ["composition", "ingredient", "indication", "contre", "side effect", "effet", "prix", "price", "cost", "dose", "posologie", "how to", "advice", "conseil", "detail", "who", "whom", "for", "destiné", "مكونات", "من", "كيف", "سعر"]
        mode_keywords = ["normal", "urgent", "flash", "mode", "mood"]
        
        is_data_query = any(kw in user_msg_lower for kw in data_keywords)
        is_mode_change = any(kw in user_msg_lower for kw in mode_keywords)
        
        # is_followup_query: True only when we know this is a follow-up (not a fresh search)
        is_followup_query = (
            not is_new_search
            and len(conversation_history) > 0
            and not is_mode_change
            and (is_data_query or not has_symptom_in_query)
        )

        budget_limit, budget_direction = self._extract_budget_constraint(user_message)
        is_prescription_followup = any(kw in user_msg_lower for kw in ["prescription", "ordonnance", "download", "télécharger"])
        if is_followup_query and not results and budget_limit is not None and budget_direction == "under":
            followup_topic_terms = self._extract_followup_topic_terms(conversation_history)
            budget_message, budget_results = self._format_budget_followup_response(
                budget_limit,
                followup_topic_terms,
                lang
            )
            if budget_results:
                print(f"[FOLLOWUP] Budget recovery produced {len(budget_results)} affordable alternatives under {budget_limit}")
                return budget_message, lang

        followup_terms = [
            "composition", "ingredient", "ingredients", "benefit", "benefits", "benefits", "benefice",
            "posology", "dose", "dosage", "how", "price", "cost", "prix", "effet", "effects",
            "side", "secondary", "children", "child", "men", "man", "women", "adult", "adults",
            "details", "detail", "more", "about", "which", "recommend", "best", "alternative",
            "alternative", "other", "another", "children", "kids", "baby", "bébé"
        ]
        mentions_followup_topic = any(term in user_msg_lower for term in followup_terms)
        mentions_previous_product = False
        if conversation_history:
            for message in reversed(conversation_history):
                if message.get("role") != "assistant":
                    continue
                product_names = re.findall(r'\[(.*?)\]', message.get("content", ""))
                if product_names and any(name.lower() in user_msg_lower for name in product_names):
                    mentions_previous_product = True
                    break

        if is_followup_query and not mentions_followup_topic and not mentions_previous_product and budget_limit is None and not is_prescription_followup:
            if lang == "fr":
                return (
                    "Cependant, je suis une assistante clinique pour les produits VITAL, et je suis ici pour vous fournir des informations sur nos produits. Si vous avez des questions sur les produits, je serai ravie de vous aider.\n\n"
                    "Souhaitez-vous en savoir plus sur la composition de [Omevie Omega 3 – 1000 30 Capsules] ?",
                    lang,
                )
            if lang == "ar":
                return (
                    "ومع ذلك، أنا مساعدة سريرية لمنتجات VITAL، وأنا هنا لأقدم لك معلومات عن منتجاتنا. إذا كانت لديك أي أسئلة حول المنتجات، فسأكون سعيدة بمساعدتك.\n\n"
                    "هل ترغب في معرفة المزيد عن التركيبة الخاصة بـ [Omevie Omega 3 – 1000 30 Capsules]؟",
                    lang,
                )
            return (
                "However, I'm a clinical assistant for VITAL products, and I'm here to provide you with information about our products. If you have any questions about the products, I'd be happy to help.\n\n"
                "Would you like to know more about the composition of [Omevie Omega 3 – 1000 30 Capsules]?",
                lang,
            )
        
        n_products = len(results)

        if is_prescription_followup and is_followup_query:
            normal_instruction = (
                "The user is asking to download a prescription. "
                "Tell them they can use the 'Download Prescription' button available on each product card in the results panel. "
                "Be brief and helpful. One sentence."
            )
        elif is_followup_query:
            normal_instruction = (
                "The user is asking a specific question about the products (like composition, posology, or who it is for). "
                "Answer using the detailed data provided in the context (Indications, Composition, For, Posology, etc.). "
                "Be precise and clinical. Answer ONLY the specific question. One paragraph maximum."
            )
        elif (user_role or '').lower() == 'doctor':
            normal_instruction = (
                f"You MUST list ALL {n_products} products above, numbered 1 to {n_products}. No omissions. "
                "Use EXACTLY this format per line:\n"
                "N. [Product Name] — [one sentence: what it treats]. Contre-indications: [from data or 'None known']. Price: [from data].\n"
                "NO score. NO composition. NO extra paragraphs. NO 'please note'. NO hallucinated products. "
                "Copy price and contre-indications exactly. Even weakly-matching products must be listed. "
                "END with a short, professional follow-up question (max 10 words)."
            )
        else:  # pharmacist
            normal_instruction = (
                f"You MUST list ALL {n_products} products above, numbered 1 to {n_products}. No omissions. "
                "Use EXACTLY this format per line:\n"
                "N. [Product Name] — [one sentence: what it does and its main benefit]. Price: [from data].\n"
                "NO score. NO composition. NO contre-indications. NO extra paragraphs. NO 'please note'. NO hallucinated products. "
                "Copy the price exactly. Even weakly-matching products must be listed. "
                "END with a short, engaging follow-up question (max 10 words)."
            )

        mode_instruction = {
            "flash": "RESPOND WITH EXCLUSIVELY THE #1 HIGHEST SCORING PRODUCT. Format: [EXACT_PRODUCT_NAME] - One-line benefit. Price: [from data]. Be ultra-brief. ONE PRODUCT ONLY.",
            "urgent": "RESPOND WITH A LIST OF EXACTLY 2 HIGHEST SCORING PRODUCTS. Format as a numbered list:\n1) [EXACT_PRODUCT_NAME] (benefit). Price: [from data].\n2) [EXACT_PRODUCT_NAME] (benefit). Price: [from data].\nUse the exact names. No conversational filler.",
            "normal": normal_instruction
        }

        role_instruction = {
            "doctor": "You are speaking to a MEDICAL PROFESSIONAL. Present clinical indication and contre-indications. Use a professional medical tone. Do NOT list composition in this initial response — the doctor can request it later.",
            "pharmacist": "You are speaking to a PHARMACIST. Present the product's primary benefits and what it is used for. Do NOT include composition or contre-indications in this initial response.",
            None: "You are speaking to a HEALTH PROFESSIONAL. Balance clinical accuracy with practical information."
        }
        lang_rules = {
            "fr": ("Bonjour, je suis AVA, votre assistante clinique experte des produits VITAL. Je suis là pour vous conseiller avec précision. ",
                   "⚠️ DIRECTIVES CLINIQUES :\n"
                   "- TONS HUMAIN : Ne sois pas robotique. Parle comme une assistante médicale attentionnée.\n"
                   "- BRAND INTEGRITY: Gardez les noms de marques (Vitonic, Omevie, VITAL, Fersang) EXACTEMENT comme ils sont. Ne traduisez pas 'Vitonic Grossesse' en 'Prénatal'.\n"
                   "- LISTES : Utilise EXCLUSIVEMENT des listes numérotées (1., 2., ...). JAMAIS de points (•) ou tirets.\n"
                   "- CONTEXTE : Si l'utilisateur pose une question sur un produit précédent (ex: 'pour enfant ?'), réponds spécifiquement pour ce produit.\n"),
            "ar": ("مرحباً، أنا AVA، مساعدتكم السريرية لمنتجات VITAL. أنا هنا لمساعدتكم بكل دقة. ",
                   "⚠️ القواعد الطبية:\n"
                   "- نبرة إنسانية: لا تكوني آلية. تحدثي كمساعدة طبية مهتمة.\n"
                   "- الحفاظ على العلامة التجارية: حافظي على أسماء الماركات (Vitonic, Omevie, VITAL) كما هي.\n"
                   "- تنسيق الاسم: يجب كتابة أسماء المنتجات كما هي بالإنجليزية مع ترجمة الوصف بجانبها (مثال: [Vitonic Trio حمل 30 كبسولة]).\n"
                   "- القوائم: استخدمي القوائم الرقمية حصرياً (1.، 2.، ...). لا تستخدمي النقط أو الشرطات.\n"
                   "- اللغة: تحدثي بالعربية الفصحى فقط. لا تستخدمي الإنجليزية أو الفرنسية في الشرح.\n"),
                 "en": ("", 
                   "⚠️ CLINICAL GUIDELINES:\n"
                     "- HUMAN TONE: Avoid robotic phrases like 'Here are some options'. Speak directly and concisely.\n"
                   "- BRAND INTEGRITY: Keep brand names (Vitonic, Omevie, VITAL, Fersang) EXACTLY as they are. Do NOT translate 'Vitonic Grossesse' to 'Prénatal'.\n"
                   "- PREGNANCY SAFETY: 'Grossesse' (French) means 'Pregnancy'. It is NOT 'Contraception'. Never suggest a pregnancy supplement prevents pregnancy.\n"
                   "- LISTS: Use EXCLUSIVELY numbered lists (1., 2., ...). Do NOT use bullet points or dashes for primary product listings.\n"
                   "- CONTEXT: If the user asks a follow-up about a previous product (e.g., 'for children?'), answer specifically about THAT product.\n")
        }


        intro, rules = lang_rules.get(lang, lang_rules["en"])
        
        # --- NEW: CROSS-CONTEXT CLINICAL GUARDRAIL ---
        # Detect if user is asking about a population that contradicts the results
        user_msg_lower = user_message.lower()
        if results:
            target_pop_in_results = []
            for p in results:
                target_pop_in_results.extend([t.lower() for t in p.get('target_population', [])])
                target_pop_in_results.extend([t.lower() for t in p.get('target', [])])
            
            # If current products are for pregnancy/women and user asks for men
            # Use regex for word boundaries to avoid 'women' matching 'men'
            is_pregnancy_context = any(re.search(rf"\b{word}\b", str(target_pop_in_results).lower()) for word in ['pregnant', 'grossesse', 'enceinte', 'femme', 'woman', 'women', 'maternelle'])
            is_men_query = any(re.search(rf"\b{word}\b", user_msg_lower) for word in ['men', 'homme', 'man', 'masculin'])
            is_child_query = any(re.search(rf"\b{word}\b", user_msg_lower) for word in ['child', 'children', 'kid', 'kids', 'enfant', 'bébé', 'nourrisson', 'طفل', 'أطفال'])
            
            if is_pregnancy_context and is_men_query and not any(re.search(rf"\b{word}\b", user_msg_lower) for word in ['women', 'femmes']):
                clinical_hint = "### CLINICAL WARNING: You are being asked to recommend pregnancy products for a MAN. You MUST refuse and explain these are for pregnant women only."
                print(f"[GUARDRAIL] Population mismatch detected: Pregnancy results vs Men query")
            
            if is_pregnancy_context and is_child_query:
                clinical_hint = "### CLINICAL WARNING: You are being asked if pregnancy products can be used for CHILDREN. You MUST answer NO and explain they are specifically formulated for pregnant women's nutritional needs and are not suitable for children."
                print(f"[GUARDRAIL] Population mismatch detected: Pregnancy results vs Child query")
            
            # Adult vs Child guardrail
            is_adult_only = any(re.search(rf"\b{word}\b", str(target_pop_in_results).lower()) for word in ['adulte', 'adult'])
            if is_adult_only and is_child_query and not any(re.search(rf"\b{word}\b", str(target_pop_in_results).lower()) for word in ['enfant', 'child', 'bébé']):
                clinical_hint = "### CLINICAL WARNING: You are being asked if an ADULT product can be used for a CHILD. You MUST check if the product also mentions children. If not, advise against it and recommend a pediatric alternative if available in context."
                print(f"[GUARDRAIL] Population mismatch detected: Adult results vs Child query")
                # IMPORTANT: We no longer clear results here so the LLM can reference them for the refusal explanation.

        # SPEED OPTIMIZATION: Put static instructions at the top to trigger Groq Prompt Caching
        # PERSONALITY FIX: Strictly forbid "Here are some options" and generic filler
        static_prefix = f"### CLINICAL SAFETY PROTOCOL\n{rules}\n{role_instruction.get(user_role, role_instruction[None])}\n"
        static_prefix += "CRITICAL RULES:\n"
        # LANGUAGE ENFORCEMENT: Ensure response language matches user language
        if lang == 'ar':
            static_prefix += "1. 🚨 LANGUAGE REQUIREMENT: أنتِ تتحدثين بالعربية الآن. يجب أن تكون جميع ردودكِ بالعربية الفصحى فقط. تجنبي اللغات الأخرى تماماً.\n"
            static_prefix += "2. MANDATORY: يجب أن تبدئي كل جملة باللغة العربية. لا تستخدمي الإنجليزية إطلاقاً في الرد.\n"
        elif lang == 'fr':
            static_prefix += "1. LANGUAGE REQUIREMENT: Vous répondez en français maintenant. Toutes les réponses DOIVENT être en français. Jamais d'anglais.\n"
            static_prefix += "2. MANDATORY: Commencez chaque phrase en français. N'utilisez JAMAIS l'anglais dans la réponse.\n"
        else:  # English
            static_prefix += "1. LANGUAGE: You MUST respond EXCLUSIVELY in English. Never use French, Arabic, or other languages.\n"
            static_prefix += "2. MANDATORY: Start every sentence in English. Never use other languages in your response.\n"
        
        static_prefix += "3. HUMAN INTERACTION: Be direct and concise. Do NOT introduce yourself or say you are a clinical assistant.\n"
        static_prefix += "4. INTERACTIVITY: End with one short follow-up question only when you have just provided product options. Do not add any unrelated text.\n"
        static_prefix += "5. CLINICAL SAFETY: If a product is for pregnant women/adults and user asks about children/men, you MUST EXPLICITLY REFUSE (say No) and explain the mismatch based on the data provided.\n"
        static_prefix += "6. CRITICAL: ANY PRODUCT NAME MUST BE WRITTEN INSIDE BRACKETS e.g. [Product Name].\n"
        static_prefix += "7. ZERO HALLUCINATION: DO NOT translate, modify, or combine product names. Use the EXACT name provided in the context, even if it is in French.\n"
        static_prefix += "8. NO OFF-TOPIC CONTENT: Do not mention geography, trivia, or facts unrelated to the product context.\n\n"
        
        # Products first, mandatory instruction LAST (recency bias enforces compliance)
        dynamic_context = (
            f"{intro}\n{clinical_hint}\n"
            f"Products:\n{product_context}\n\n"
            f"⚠️ MANDATORY OUTPUT RULE: {mode_instruction.get(mode, mode_instruction['normal'])}"
        )

        system_prompt = f"{static_prefix}{dynamic_context}"
        
        print(f"[DEBUG] system_prompt first 300 chars: {system_prompt[:300]}")
        
        try:
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add language-filtered conversation history (prevent multilingual confusion)
            for msg in filtered_history[-10:]:
                messages.append({"role": msg["role"], "content": msg["content"]})
            
            # Add current message
            messages.append({"role": "user", "content": user_message})
            
            print(f"[DEBUG] Sending {len(messages)} messages to LLM (1 system + {len(messages)-1} history/user)")
            
            # MODEL ROTATION: Try 8b-instant, then fallback to Mixtral if 429
            models_to_try = ["llama-3.1-8b-instant", "mixtral-8x7b-32768", "llama3-8b-8192"]
            completion = None
            last_error = ""

            for model_name in models_to_try:
                try:
                    print(f"[LLM] Attempting request with model: {model_name}")
                    completion = self.groq_client.chat.completions.create(
                        model=model_name,
                        messages=messages,
                        temperature=0.0,
                        max_tokens=2048
                    )
                    break # Success!
                except Exception as e:
                    last_error = str(e)
                    if "429" in last_error:
                        print(f"[WARN] Model {model_name} rate limited (429). Trying next...")
                        continue
                    else:
                        raise e # Re-raise if not a rate limit error
            
            if not completion:
                raise Exception(f"All models rate limited or failed. Last error: {last_error}")
            
            response = completion.choices[0].message.content.strip()
            print(f"[DEBUG] LLM raw response: {response[:200]}")
            
            # VALIDATION 1: BULLETPROOF WHITELIST CHECK
            valid_product_names = [p.get('name', '').lower() for p in results]
            
            # Detect products mentionned in brackets [PRODUCT]
            mentioned_products = re.findall(r'\[(.*?)\]', response)
            
            # 1. If LLM failed to use brackets but mentioned something that looks like a product
            if not mentioned_products and results:
                # Check for "Nom Produit :" or similar patterns
                patterns = [r'Nom Produit\s*:\s*([^,\.\n]+)', r'Product Name\s*:\s*([^,\.\n]+)', r'اسم المنتج\s*:\s*([^,\.\n]+)']
                for pattern in patterns:
                    matches = re.findall(pattern, response)
                    mentioned_products.extend(matches)
            
            # 2. Verify EVERY mentioned product
            for p_name in mentioned_products:
                p_name_clean = p_name.strip().lower()
                # Check if this exact name or a very close variant exists in our valid results
                found = False
                for valid_name in valid_product_names:
                    if p_name_clean in valid_name or valid_name in p_name_clean:
                        found = True
                        break
                if not found:
                    print(f"[BLOCK] Hallucinated product detected: '{p_name_clean}'")
                    return self._fallback_response(user_message, results, lang, mode)
            
            # 3. GLOBAL PROTECTION: Scan for forbidden meds
            response_lower = response.lower()
            forbidden_medical = ['aspirine', 'aspirin', 'ibuprofen', 'paracetamol', 'acetaminophen', 'tylenol', 'advil', 'valium', 'xanax', 'prozac', 'lexomil', 'doliprane', 'efferalgan', 'lexotanil', 'augmentin', 'amoxiciline']
            # NOTE: melatonin/mélatonine intentionally removed — they are active ingredients
            # in VITAL products (e.g. Vital Oligovit Mélatonine) and must not be blocked.
            
            for term in forbidden_medical:
                if re.search(rf"\b{re.escape(term)}\b", response_lower):
                    print(f"[BLOCK] Forbidden medical term detected: '{term}'")
                    return self._fallback_response(user_message, results, lang, mode)

            # 4. BRAND HALLUCINATION PROTECTION (Improved with word boundaries)
            # Scan for unauthorized "VITAL" inventions, ignoring "produit vital" or "gamme vital"
            unauthorized_markers = ['vitalis', 'vitalix', 'vitalic', 'vitalsen', 'vitalsept', 'vital energy', 'vital focus', 'vital study']
            for marker in unauthorized_markers:
                if re.search(rf"\b{re.escape(marker)}\b", response_lower):
                    # Only block if it's NOT in our actual search results
                    if not any(marker in valid_name for valid_name in valid_product_names):
                        print(f"[BLOCK] Brand hallucination detected: '{marker}'")
                        return self._fallback_response(user_message, results, lang, mode)
            
            # 5. FINAL CHECK: If no products found, the response MUST NOT use brackets
            if not results and "[" in response:
                print(f"[BLOCK] LLM used brackets while results were EMPTY")
                return self._fallback_response(user_message, results, lang, mode)
            
            # VALIDATION 2: Language check - RELAXED (product names are French regardless of user language)
            # We bypass this for clinical content or if products are present
            if results:
                print(f"[OK] LLM response approved (Clinical bypass)")
                _response_cache[cache_key] = response
                return response, lang
            
            response_lang = self.detect_language(response)
            # ... rest of validation logic for non-product cases ...
            return response, lang
        except Exception as e:
            print(f"[ERROR] Groq API error: {e}")
            return self._fallback_response(user_message, results, lang, mode)
    
    def _fallback_response(self, user_message, results, lang, mode):
        """Fallback response when LLM is unavailable - CONSISTENT FORMAT ACROSS ALL LANGUAGES"""
        if not results:
            if lang == "fr": return "Désolé, je n'ai pas trouvé de produit.", lang
            if lang == "ar": return "آسف، لم أجد أي منتج.", lang
            return "Sorry, I couldn't find any products.", lang
        
        limit = 1 if mode == "flash" else 2 if mode == "urgent" else 3
        
        if lang == "fr":
            intro = "Bonjour ! J'ai trouvé ces solutions pour vous :\n\n"
            lines = []
            for i, r in enumerate(results[:limit], 1):
                name = r.get('name', 'Produit')
                desc = r.get('indications', ['Usage général'])[0]
                price = str(r.get('price', 'N/A'))
                price_label = " dinars" if "TND" not in price.upper() and "DT" not in price.upper() else ""
                lines.append(f"{i}. [{name}] — {desc}. Prix: {price}{price_label}.")
            return intro + "\n".join(lines) + "\n\nLequel préférez-vous ?", lang
            
        elif lang == "ar":
            intro = "أهلاً بك! لقد وجدت لك هذه المنتجات المناسبة:\n\n"
            lines = []
            for i, r in enumerate(results[:limit], 1):
                name = r.get('name', 'منتج')
                desc = r.get('indications', ['استخدام عام'])[0]
                price = str(r.get('price', 'N/A'))
                price_label = " دينار" if "TND" not in price.upper() and "DT" not in price.upper() else ""
                lines.append(f"{i}. [{name}] — {desc}. السعر: {price}{price_label}.")
            return intro + "\n".join(lines) + "\n\nأي منها تفضل؟", lang
            
        else:
            intro = "Hello! Based on your request, I've found these relevant options:\n\n"
            lines = []
            for i, r in enumerate(results[:limit], 1):
                name = r.get('name', 'Product')
                desc = r.get('indications', ['General use'])[0]
                price = str(r.get('price', 'N/A'))
                price_label = " dinars" if "TND" not in price.upper() and "DT" not in price.upper() else ""
                lines.append(f"{i}. [{name}] — {desc}. Price: {price}{price_label}.")
            return intro + "\n".join(lines) + "\n\nWhich one would you like to know more about?", lang
    
    def handle_search_followup(self, user_message, current_results):
        """Handle follow-up questions about search results"""
        lang = self.detect_language(user_message)
        
        if not current_results:
            return "Je n'ai pas encore de résultats. Lancez d'abord une recherche." if lang == "fr" else "I don't have results yet. Start a search first.", lang
        
        first_product = current_results[0]
        text_lower = user_message.lower()
        
        # 1. BEST RECOMMENDATION
        if any(k in text_lower for k in ["best", "meilleur", "أفضل", "recommande", "recommend"]):
            if lang == "fr":
                return f"Je recommande particulièrement {first_product['name']} car c'est le plus adapté à votre demande avec un score de précision de {first_product['score']}%.", lang
            elif lang == "ar":
                return f"أنصحك بـ {first_product['name']} لأنه الأكثر ملاءمة لطلبك بنسبة دقة {first_product['score']}% .", lang
            else:
                return f"I highly recommend {first_product['name']} as it's the most suitable for your needs with a precision score of {first_product['score']}% .", lang

        # 2. PRICE FILTERING (Under/Over)
        price_match = re.search(r'(\d+)', text_lower)
        if price_match and any(k in text_lower for k in ["under", "over", "moins", "plus", "تحت", "أقل", "price", "prix", "سعر", "dinars", "dinar", "tnd", "dinners", "dinner"]):
            limit_price = float(price_match.group(1))
            is_under = any(k in text_lower for k in ["under", "moins", "أقل", "تحت", "cheaper", "moins cher", "less"])
            
            filtered = []
            for p in current_results:
                p_price = self._extract_price_float(p.get('price', '0'))
                if is_under and p_price <= limit_price:
                    filtered.append(p)
                elif not is_under and p_price >= limit_price:
                    filtered.append(p)
            
            if filtered:
                intro = f"Voici les produits à {limit_price} TND ou {'moins' if is_under else 'plus'} :" if lang == "fr" else f"Here are the products at {limit_price} TND or {'less' if is_under else 'more'} :"
                if lang == "ar": intro = f"إليك المنتجات التي سعرها {limit_price} دينار أو {'أقل' if is_under else 'أكثر'} :"
                
                lines = []
                for p in filtered:
                    lines.append(f"• {p['name']} ({p['price']})")
                return intro + "\n" + "\n".join(lines), lang
            else:
                return "Je n'ai pas de produits dans cette fourchette de prix parmi les résultats actuels." if lang == "fr" else "I don't have products in that price range among the current results.", lang

        # 3. POPULATION COMPATIBILITY
        if "homme" in text_lower or "man" in text_lower or "men" in text_lower or "papa" in text_lower:
            # Check if current results are pregnancy/female products
            is_female_only = any(k in first_product.get('name', '').lower() or k in str(first_product.get('indications', '')).lower() for k in ['grossesse', 'pregnant', 'enceinte', 'ménopause', 'menopause', 'règles'])
            if is_female_only:
                if lang == "fr":
                    return f"Non, le produit {first_product['name']} est spécifiquement conçu pour les femmes (grossesse/ménopause) et n'est pas adapté aux hommes.", lang
                elif lang == "ar":
                    return f"لا، منتج {first_product['name']} مصمم خصيصاً للنساء (للحمل أو سن الأمل) ولا يناسب الرجال.", lang
                else:
                    return f"No, {first_product['name']} is specifically designed for women (pregnancy/menopause) and is not suitable for men.", lang

        if "enfant" in text_lower or "child" in text_lower or "bébé" in text_lower or "kids" in text_lower:
            target = first_product.get('target', [])
            if isinstance(target, list) and not any(k in [t.lower() for t in target] for k in ['enfant', 'child', 'bébé', 'nourrisson', 'kids']):
                if lang == "fr":
                    return f"Le produit {first_product['name']} est destiné aux adultes. Pour les enfants, je vous recommande de consulter les produits de la gamme Pediakids.", lang
                elif lang == "ar":
                    return f"منتج {first_product['name']} مخصص للبالغين. بالنسبة للأطفال، أنصحكم بمنتجات مجموعة Pediakids.", lang
                else:
                    return f"{first_product['name']} is intended for adults. For children, I recommend looking at the Pediakids range.", lang

        if "effet" in text_lower or "secondaire" in text_lower or "contre" in text_lower:
            ci = first_product.get('contraindications', ['Aucune contre-indication spécifique relevée'])
            if isinstance(ci, list):
                ci = ", ".join(ci)
            return f"Concernant {first_product['name']}, les contre-indications sont : {ci}.", lang
        
        if "posologie" in text_lower or "prendre" in text_lower or "dose" in text_lower:
            poso = first_product.get('posology', 'Consultez la notice ou un professionnel.')
            if isinstance(poso, list):
                poso = " ".join(poso)
            return f"La posologie pour {first_product['name']} est : {poso}.", lang
        
        if "prix" in text_lower or "combien" in text_lower or "coût" in text_lower:
            price = first_product.get('price', 'Non spécifié')
            return f"Le prix de {first_product['name']} est d'environ {price}.", lang
        
        if "autre" in text_lower or "alternative" in text_lower or "deuxième" in text_lower:
            if len(current_results) > 1:
                second = current_results[1]
                return f"En alternative, je propose {second['name']}. Score: {second['score']}%.", lang
            return "Je n'ai pas d'autre option pour cette recherche.", lang
        
        if "détails" in text_lower or "explication" in text_lower:
            explanation = first_product.get('explanation', 'Produit conforme à votre demande.')
            return f"{first_product['name']}: {explanation}", lang
        
        # Default: call LLM
        return self.generate_llm_response(user_message, [], results=current_results, mode="normal")


ava = VoiceAssistant()

# ============================================================================
# PDF GENERATION FUNCTIONS
# ============================================================================

def generate_prescription_pdf(product, lang='fr'):
    """Generate professional medical prescription PDF with localization support"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    # Try to find a font that supports Arabic on Windows
    font_paths = [
        "C:\\Windows\\Fonts\\arial.ttf",
        "C:\\Windows\\Fonts\\tahoma.ttf",
        "C:\\Windows\\Fonts\\times.ttf",
        "C:\\Windows\\Fonts\\calibri.ttf"
    ]
    font_name = "Helvetica"
    font_name_bold = "Helvetica-Bold"
    
    selected_font_path = None
    for path in font_paths:
        if os.path.exists(path):
            selected_font_path = path
            break
            
    if lang == 'ar' and selected_font_path:
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            pdfmetrics.registerFont(TTFont('Arabic', selected_font_path))
            font_name = 'Arabic'
            font_name_bold = 'Arabic'
            print(f"[PDF] Using Arabic-capable font: {selected_font_path}")
        except Exception as e:
            print(f"[PDF] Font registration failed: {e}")


    # Simple localization dictionary
    PDF_TRANSLATIONS = {
        'fr': {
            'title': 'ORDONNANCE MÉDICALE AVATAR',
            'info': 'INFORMATIONS PRODUIT',
            'product': 'Produit',
            'brand': 'Marque',
            'form': 'Forme',
            'content': 'Contenance',
            'price': 'Prix Public',
            'indications': 'INDICATIONS',
            'composition': 'COMPOSITION',
            'posology': 'POSOLOGIE',
            'advice': "CONSEILS D'UTILISATION",
            'contra': 'CONTRE-INDICATIONS',
            'footer': "Ce document est une recommandation clinique générée par l'IA AVATAR. Vérifiez toujours la notice officielle avant administration."
        },
        'en': {
            'title': 'AVATAR MEDICAL PRESCRIPTION',
            'info': 'PRODUCT INFORMATION',
            'product': 'Product',
            'brand': 'Brand',
            'form': 'Form',
            'content': 'Content',
            'price': 'Public Price',
            'indications': 'INDICATIONS',
            'composition': 'COMPOSITION',
            'posology': 'POSOLOGY',
            'advice': 'USAGE ADVICE',
            'contra': 'CONTRAINDICATIONS',
            'footer': "This document is a clinical recommendation generated by AVATAR AI. Always check the official leaflet before administration."
        },
        'ar': {
            'title': 'وصفة طبية أفاتار',
            'info': 'معلومات المنتج',
            'product': 'المنتج',
            'brand': 'العلامة التجارية',
            'form': 'الشكل',
            'content': 'المحتوى',
            'price': 'السعر العام',
            'indications': 'دواعي الاستعمال',
            'composition': 'التركيبة',
            'posology': 'الجرعة',
            'advice': 'نصائح الاستخدام',
            'contra': 'موانع الاستعمال',
            'footer': "هذا المستند عبارة عن توصية سريرية تم إنشاؤها بواسطة AVATAR AI. تحقق دائماً من النشرة الرسمية قبل الاستخدام."
        }
    }
    
    # Default to French if language not supported
    t = PDF_TRANSLATIONS.get(lang, PDF_TRANSLATIONS['fr'])
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1a5490'),
        spaceAfter=15,
        alignment=TA_CENTER if lang != 'ar' else TA_RIGHT,
        fontName=font_name_bold
    )
    
    section_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontSize=13,
        textColor=colors.HexColor('#1a5490'),
        spaceAfter=10,
        spaceBefore=15,
        fontName=font_name_bold,
        alignment=TA_LEFT if lang != 'ar' else TA_RIGHT
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=11,
        alignment=TA_JUSTIFY if lang != 'ar' else TA_RIGHT,
        spaceAfter=8,
        leading=14,
        fontName=font_name
    )
    
    elements = []
    
    # 1. HEADER
    elements.append(Paragraph(_t_pdf(t['title'], lang), title_style))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a5490'), spaceAfter=15))
    
    # 2. PRODUCT INFO
    elements.append(Paragraph(_t_pdf(t['info'], lang), section_style))
    
    raw_product_data = [
        [t['product'], product.get('name', 'N/A')],
        [t['brand'], product.get('brand', 'VITAL')],
        [t['form'], product.get('form', 'N/A')],
        [t['content'], product.get('contenance', 'N/A')],
        [t['price'], product.get('price', 'N/A')]
    ]
    
    # Reshape all table data
    product_data = []
    for row in raw_product_data:
        product_data.append([_t_pdf(row[0], lang), _t_pdf(row[1], lang)])
    
    # RTL handling for table if needed
    col_widths = [1.5*inch, 4.5*inch]
    if lang == 'ar':
        # Swap columns for RTL feel in table
        product_data = [[row[1], row[0]] for row in product_data]
        col_widths = [4.5*inch, 1.5*inch]

    table = Table(product_data, colWidths=col_widths)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f4f8')) if lang != 'ar' else ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f0f4f8')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT' if lang != 'ar' else 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTNAME', (0, 0), (0, -1), font_name_bold) if lang != 'ar' else ('FONTNAME', (1, 0), (1, -1), font_name_bold),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(table)
    
    # 3. CLINICAL DATA
    elements.append(Paragraph(_t_pdf(t['indications'], lang), section_style))
    inds = product.get('indications', [])
    inds_text = ", ".join(inds) if isinstance(inds, list) else str(inds)
    elements.append(Paragraph(_t_pdf(inds_text or "N/A", lang), normal_style))
    
    elements.append(Paragraph(_t_pdf(t['composition'], lang), section_style))
    comps = product.get('compositions', [])
    comps_text = ", ".join(comps) if isinstance(comps, list) else str(comps)
    elements.append(Paragraph(_t_pdf(comps_text or "N/A", lang), normal_style))
    
    elements.append(Paragraph(_t_pdf(t['posology'], lang), section_style))
    posology = product.get('posology', [])
    if isinstance(posology, list):
        for p in posology:
            elements.append(Paragraph(f"- {_t_pdf(p, lang)}", normal_style))
    else:
        elements.append(Paragraph(_t_pdf(str(posology), lang), normal_style))
        
    elements.append(Paragraph(_t_pdf(t['advice'], lang), section_style))
    elements.append(Paragraph(_t_pdf(str(product.get('advice', 'N/A')), lang), normal_style))
    
    elements.append(Paragraph(_t_pdf(t['contra'], lang), section_style))
    contra = product.get('contraindications', [])
    contra_text = ", ".join(contra) if isinstance(contra, list) else str(contra)
    elements.append(Paragraph(f"<font color='red'><b>{_t_pdf(contra_text or 'None known', lang)}</b></font>", normal_style))



    
    # 4. NOTES & FOOTER
    elements.append(Spacer(1, 0.4*inch))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    elements.append(Paragraph(
        f"<font size=9 color='grey'>{t['footer']}</font>",
        ParagraphStyle('Footer', parent=styles['Normal'], alignment=TA_CENTER, spaceBefore=10, fontName=font_name)
    ))
    
    doc.build(elements)
    buffer.seek(0)
    return buffer

def generate_results_pdf(results, lang='fr'):
    """Generate PDF with all search results with localization support"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    # Try to find a font that supports Arabic on Windows
    font_paths = [
        "C:\\Windows\\Fonts\\arial.ttf",
        "C:\\Windows\\Fonts\\tahoma.ttf",
        "C:\\Windows\\Fonts\\times.ttf",
        "C:\\Windows\\Fonts\\calibri.ttf"
    ]
    font_name = "Helvetica"
    font_name_bold = "Helvetica-Bold"
    
    selected_font_path = None
    for path in font_paths:
        if os.path.exists(path):
            selected_font_path = path
            break
            
    if lang == 'ar' and selected_font_path:
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            pdfmetrics.registerFont(TTFont('Arabic', selected_font_path))
            font_name = 'Arabic'
            font_name_bold = 'Arabic'
            print(f"[PDF] Using Arabic-capable font: {selected_font_path}")
        except Exception as e:
            print(f"[PDF] Font registration failed: {e}")

    # Localization for results list
    TRANSLATIONS = {
        'fr': {
            'title': 'RÉSULTATS DE RECHERCHE AVATAR',
            'generated': 'Généré le',
            'score': 'Score',
            'price': 'Prix',
            'form': 'Forme',
            'indications': 'Indications',
            'components': 'Composants'
        },
        'en': {
            'title': 'AVATAR SEARCH RESULTS',
            'generated': 'Generated on',
            'score': 'Score',
            'price': 'Price',
            'form': 'Form',
            'indications': 'Indications',
            'components': 'Components'
        },
        'ar': {
            'title': 'نتائج بحث أفاتار',
            'generated': 'تم الإنشاء في',
            'score': 'النتيجة',
            'price': 'السعر',
            'form': 'الشكل',
            'indications': 'دواعي الاستعمال',
            'components': 'المكونات'
        }
    }
    
    t = TRANSLATIONS.get(lang, TRANSLATIONS['fr'])
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle', parent=styles['Heading1'], fontSize=16, textColor=colors.HexColor('#1a5490'),
        spaceAfter=12, alignment=TA_CENTER if lang != 'ar' else TA_RIGHT, fontName=font_name_bold
    )
    
    normal_style = ParagraphStyle(
        'Normal', parent=styles['Normal'], fontSize=10, 
        alignment=TA_LEFT if lang != 'ar' else TA_RIGHT, fontName=font_name
    )

    elements = []
    elements.append(Paragraph(_t_pdf(t['title'], lang), title_style))
    elements.append(Paragraph(_t_pdf(f"{t['generated']} {datetime.now().strftime('%d/%m/%Y')}", lang), 
                             ParagraphStyle('Subtitle', parent=styles['Normal'], fontSize=9, textColor=colors.grey, 
                             alignment=TA_CENTER if lang != 'ar' else TA_RIGHT, fontName=font_name)))
    elements.append(Spacer(1, 0.2*inch))
    
    for i, product in enumerate(results, 1):
        # Product header
        prod_data = product.get('product', product)
        name = product.get('name', prod_data.get('name', 'N/A'))
        score = product.get('score', 0)
        if score < 1: score = score * 100 # Handle decimal scores
        
        header_text = _t_pdf(f"<b>{i}. {name}</b> — {t['score']}: {score:.1f}%", lang)
        elements.append(Paragraph(header_text, 
                                 ParagraphStyle('ProductHeader', parent=styles['Heading2'], fontSize=11, 
                                 textColor=colors.HexColor('#1a5490'), fontName=font_name_bold,
                                 alignment=TA_LEFT if lang != 'ar' else TA_RIGHT)))
        
        # Details
        price = prod_data.get('price', 'N/A')
        form = prod_data.get('form', 'N/A')
        details_txt = _t_pdf(f"<b>{t['price']}:</b> {price} | <b>{t['form']}:</b> {form}", lang)
        elements.append(Paragraph(details_txt, normal_style))
        
        # Indications & Components
        inds = prod_data.get('indications', [])
        if inds:
            inds_txt = ', '.join(inds[:2]) if isinstance(inds, list) else inds
            elements.append(Paragraph(_t_pdf(f"<b>{t['indications']}:</b> {inds_txt}", lang), normal_style))
        
        comps = prod_data.get('compositions', []) or prod_data.get('benefits', [])
        if comps:
            comps_txt = ', '.join(comps[:2]) if isinstance(comps, list) else comps
            elements.append(Paragraph(_t_pdf(f"<b>{t['components']}:</b> {comps_txt}", lang), normal_style))
        
        elements.append(Spacer(1, 0.15*inch))
    
    doc.build(elements)
    buffer.seek(0)
    return buffer

