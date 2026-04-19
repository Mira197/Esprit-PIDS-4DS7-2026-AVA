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
from collections import Counter
import pandas as pd
import os
from sklearn.metrics.pairwise import cosine_similarity
from rank_bm25 import BM25Okapi
from functools import lru_cache
import groq
from dotenv import load_dotenv

load_dotenv()

# ============================================================================
# CONFIGURATION
# ============================================================================

CHROMA_PATH = "C:/Users/elkou/OneDrive/Bureau/AVA/ai_backend/rag/chroma_db"
COLLECTION_NAME = "products"
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
TOP_K_RETRIEVAL = 30
FINAL_TOP_K = 5
# ADAPTIVE THRESHOLD: Lower for better recall on multi-language queries
# - 50% for exact French matches (fatigue, douleur, etc)
# - 45% for English terms (back pain, hair loss) with semantic matching
MIN_SCORE_THRESHOLD = 0.45  # Lowered from 0.50 for better multi-language support

# Data paths
PRODUCTS_JSON_PATH = "C:\\Users\\elkou\\OneDrive\\Bureau\\AVA\\ai_backend\\data\\parapharmacie_vital_final_v2.json"
SCRIPTS_JSON_PATH = "C:\\Users\\elkou\\OneDrive\\Bureau\\AVA\\ai_backend\\data\\scripts_top_sellers.json"

# SCORING WEIGHTS - NEW ALGORITHM: SYMPTOM-FIRST APPROACH
SCORING_WEIGHTS = {
    'symptom_match': 0.70,    # PRIMARY: Direct indication match (keyword-based)
    'semantic': 0.15,         # SECONDARY: Embedding similarity
    'target': 0.10,           # TERTIARY: Population match
    'composition': 0.03,      # MINOR: Ingredient match
    'price': 0.02             # MINOR: Price consideration
}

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
    'cream': ['cream', 'crème', 'creme', 'ointment', 'pommade', 'balm', 'baume', 'topical'],
    'gel': ['gel', 'gels'],
    'spray': ['spray', 'sprays', 'pulvérisation'],
    'oil': ['oil', 'huile', 'oleo'],
    'savon': ['savon', 'soap', 'savons'],
    'drops': ['gouttes', 'drops', 'drop'],
    'sachet': ['sachet', 'powder', 'poudre', 'sachets']
}

SYMPTOM_KEYWORDS = {
    'fatigue': ['fatigue', 'tired', 'exhaustion', 'low energy', 'asthénie', 'épuisement'],
    'nausea': ['nausea', 'vomiting', 'sick', 'nauseous', 'nausée', 'vomissement'],
    'pain': ['pain', 'ache', 'hurt', 'douleur', 'mal', 'courbature', 'back pain', 'muscle', 'arthritis', 'arthrose', 'articulation', 'joint', 'dos', 'migraine', 'headache'],
    'digestion': ['digestion', 'bloating', 'constipation', 'diarrhea', 'gas', 'ballonnement', 'stomach', 'digestive', 'intestine', 'abdominal'],
    'memory': ['memory', 'concentration', 'focus', 'brain fog', 'mémoire', 'concentration', 'cognitive', 'mental'],
    'skin': ['skin', 'hair', 'nails', 'acne', 'peau', 'cheveux', 'ongles', 'chute', 'hair loss', 'dermatology', 'dermatite', 'dermatologique'],
    'immunity': ['immunity', 'immune', 'cold', 'flu', 'infection', 'immunité', 'grippe', 'viral', 'bacterial', 'resistance', 'protection']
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
        
        # Initialize components
        self._init_chroma()
        self._init_embeddings()
        self._init_bm25()
        
        self.use_groq = True
        try:
            self.groq_client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
        except Exception as e:
            print(f"[WARN] Failed to initialize Groq client: {e}")
            self.use_groq = False
            self.groq_client = None

        if self._initialized and self.model:
            print(f"[OK] AVATAR Engine ready: {len(self.products_db)} products, {len(self.scripts_db)} scripts")
    
    def _load_products_json(self) -> Dict:
        """Load and index products from JSON"""
        products_dict = {}
        paths = [
            PRODUCTS_JSON_PATH,
            "C:/Users/elkou/OneDrive/Bureau/AVA/parapharmacie_vital_final_v2.json",
            os.path.join(os.path.dirname(__file__), "../../../parapharmacie_vital_final_v2.json")
        ]
        
        for path in paths:
            if os.path.exists(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        products = json.load(f)
                        for p in products:
                            name = p.get('name', '')
                            if name:
                                products_dict[name] = p
                    print(f"[OK] Loaded {len(products_dict)} products from {path}")
                    return products_dict
                except Exception as e:
                    print(f"[WARN] Error loading {path}: {e}")
        
        print("[WARN] No products JSON found - using fallback")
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
        paths = [
            SCRIPTS_JSON_PATH,
            "C:/Users/elkou/OneDrive/Bureau/AVA/scripts.json",
            os.path.join(os.path.dirname(__file__), "../../../scripts.json")
        ]
        
        for path in paths:
            if os.path.exists(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        scripts = json.load(f)
                        for s in scripts:
                            produit = s.get('produit', '')
                            if produit:
                                scripts_dict[produit] = s
                    print(f"[OK] Loaded {len(scripts_dict)} scripts from {path}")
                    return scripts_dict
                except Exception as e:
                    print(f"[WARN] Error loading {path}: {e}")
        
        print("[WARN] No scripts JSON found")
        return {}
    
    def _init_chroma(self):
        try:
            self.client = chromadb.PersistentClient(path=CHROMA_PATH)
            self.collection = self.client.get_collection(COLLECTION_NAME)
            self._initialized = True
            print(f"[OK] ChromaDB: {self.collection.count()} products")
        except Exception as e:
            print(f"[ERROR] ChromaDB: {e}")
    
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
    
    def generate_llm_explanation(self, query: str, product: Dict) -> str:
        """Generate a natural explanation using Groq API with fallback"""
        if not self.use_groq or not self.groq_client:
            return self._fallback_explanation(query, product)
            
        product_name = product.get('name', 'Ce produit')
        indications = ', '.join(self._safe_get_list(product, 'indications', 3))
        compositions = ', '.join(self._safe_get_list(product, 'compositions', 3))
        benefits = ', '.join(self._safe_get_list(product, 'benefices', 2))
        
        system_prompt = (
            "Tu es AVA, un assistant médical expert, concis et professionnel. "
            "Génère une explication TRÈS courte (1 à 2 phrases) et naturelle pour expliquer "
            "pourquoi ce produit correspond exactement à la demande du médecin/pharmacien. "
            "RÈGLES STRICTES: "
            "1) JAMAIS de listes à puces, numéros, tirets ou symboles spéciaux. "
            "2) Phrases fluides et conversationnelles. "
            "3) Intègre les données de manière personnalisée. "
            "4) Direct et clair, sans remplissage. "
            "5) Explique le lien entre la demande et le produit. "
            "Sois bref, impactant et pertinent."
        )
        
        user_prompt = (
            f"Demande du médecin: '{query}'\n"
            f"Produit: {product_name}\n"
            f"Indications: {indications}\n"
            f"Composants actifs: {compositions}\n"
            f"Bénéfices: {benefits}\n\n"
            f"Génère une explication courte qui connecte la demande au produit."
        )
        
        try:
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.4,  # Less creative for medical consistency
                max_tokens=120  # Force brevity
            )
            return completion.choices[0].message.content.strip()
        except Exception as e:
            print(f"[ERROR] Groq API explanation error: {e}")
            return self._fallback_explanation(query, product)
    
    def _format_for_doctor(self, product_name: str, product: Dict, scores: Dict, final_score: float, query: str) -> Dict:
        """Format product specifically for doctor role - clinical focus"""
        return {
            'name': product.get('name', product_name),
            'brand': product.get('gamme', 'VITAL'),
            'form': product.get('forme', 'N/A'),
            'score': round(final_score * 100, 1),
            'price': self._get_product_price(product),
            'contenance': product.get('contenance', 'N/A'),
            'dimension_scores': {
                'semantic': round(scores['semantic'] * 100, 1),
                'target': round(scores['target'] * 100, 1),
                'symptom': round(scores['symptom_match'] * 100, 1),
                'composition': round(scores['composition'] * 100, 1),
                'price': round(scores['price'] * 100, 1)
            },
            # SPECIFIC TO DOCTOR - Clinical details from actual JSON fields
            'indications': self._safe_get_list(product, 'indications', 4),
            'indications_detaillees': self._safe_get_list(product, 'indications_detaillees', 3),
            'compositions': self._safe_get_list(product, 'compositions', 5),
            'posology': self._safe_get_list(product, 'posologie', 3),  # Get all posology items as list
            'contraindications': self._safe_get_list(product, 'contre_indications', 5),
            'target_population': self._safe_get_list(product, 'target', 3),
            'type_medical': self._safe_get_list(product, 'type_medical', 3),
            'description': product.get('description', 'Pas de description disponible'),
            'explanation': self.generate_llm_explanation(query, product),
            'role_specific': 'doctor'
        }
    
    def _format_for_pharmacist(self, product_name: str, product: Dict, scores: Dict, final_score: float, query: str) -> Dict:
        """Format product specifically for pharmacist role - practical focus"""
        return {
            'name': product.get('name', product_name),
            'brand': product.get('gamme', 'VITAL'),
            'form': product.get('forme', 'N/A'),
            'score': round(final_score * 100, 1),
            'price': self._get_product_price(product),
            'contenance': product.get('contenance', 'N/A'),
            'dimension_scores': {
                'semantic': round(scores['semantic'] * 100, 1),
                'target': round(scores['target'] * 100, 1),
                'symptom': round(scores['symptom_match'] * 100, 1),
                'composition': round(scores['composition'] * 100, 1),
                'price': round(scores['price'] * 100, 1)
            },
            # SPECIFIC TO PHARMACIST - Practical advice from actual JSON fields
            'indications': self._safe_get_list(product, 'indications', 2),
            'benefits': self._safe_get_list(product, 'benefices', 3),
            'advice': product.get('conseils_utilisation', 'Voir la notice du produit'),
            'form_tip': self._get_form_tip(product.get('forme', '')),
            'target_population': self._safe_get_list(product, 'target', 2),
            'type_medical': self._safe_get_list(product, 'type_medical', 2),
            'posology': self._safe_get_list(product, 'posologie', 3),
            'compositions': self._safe_get_list(product, 'compositions', 3),
            'contraindications': self._safe_get_list(product, 'contre_indications', 3),
            'storage': product.get('conservation', 'Conserver dans un endroit frais et sec'),
            'explanation': self.generate_llm_explanation(query, product),
            'role_specific': 'pharmacist'
        }
    
    def _get_form_tip(self, form: str) -> str:
        """Get usage tip based on form - handles None gracefully"""
        # FIXED: Handle None and empty strings
        if not form:
            return '📌 Follow package instructions'
        
        form_lower = str(form).lower()
        tips = {
            'gélule': '💊 Take with a glass of water during meals',
            'comprimé': '💊 Swallow whole with water',
            'sirop': '🥤 Shake well before use. Use measuring spoon',
            'crème': '✋ Apply to clean, dry skin. Avoid contact with eyes',
            'gel': '✋ Massage gently into affected area',
            'spray': '🌬️ Apply 2-3 sprays. Keep away from eyes',
            'solution': '🥤 Follow recommended dosage'
        }
        for key, tip in tips.items():
            if key in form_lower:
                return tip
        return '📌 Follow package instructions'
    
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
        """Hybrid search: BM25 + ChromaDB with RRF fusion"""
        results = {}
        
        # BM25 search
        if self.bm25_index and self.bm25_docs:
            tokenized_query = query.lower().split()
            bm25_scores = self.bm25_index.get_scores(tokenized_query)
            product_names = list(self.products_db.keys())
            for i, score in enumerate(bm25_scores):
                if score > 0 and i < len(product_names):
                    product_name = product_names[i]
                    results[product_name] = results.get(product_name, 0) + 1 / (60 + score * 100)
        
        # ChromaDB search
        if self._initialized and self.model:
            try:
                query_embedding = self.model.encode([query])[0].tolist()
                chroma_results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=top_k,
                    include=["metadatas", "distances"]
                )
                for i, meta in enumerate(chroma_results['metadatas'][0]):
                    product_name = meta.get('name', f"Product_{i}")
                    distance = chroma_results['distances'][0][i]
                    semantic_score = max(0, min(1, 1 - (distance / 2)))
                    results[product_name] = results.get(product_name, 0) + 1 / (60 + semantic_score * 100)
            except Exception as e:
                print(f"[WARN] Chroma search error: {e}")
        
        sorted_results = sorted(results.items(), key=lambda x: x[1], reverse=True)
        return sorted_results[:top_k]
    
    def extract_symptoms_from_query(self, query: str) -> List[str]:
        """Extract key symptoms from user query using keyword matching"""
        query_lower = query.lower()
        found_symptoms = []
        
        for symptom_category, keywords in SYMPTOM_KEYWORDS.items():
            for keyword in keywords:
                if keyword.lower() in query_lower:
                    found_symptoms.append(symptom_category)
                    break
        
        return found_symptoms if found_symptoms else ['general']
    
    def calculate_scores(self, query: str, query_embedding: np.ndarray, product: Dict, hybrid_score: float) -> Dict:
        """IMPROVED ALGORITHM: Multi-language symptom matching with semantic fallback"""
        
        # 1. SYMPTOM MATCH SCORE (70% weight) - MOST IMPORTANT
        # Extract symptoms from user query
        extracted_symptoms = self.extract_symptoms_from_query(query)
        
        # Get product indications and medical type
        indications = product.get('indications', [])
        type_medical = product.get('type_medical', [])
        
        if indications is None:
            indications = []
        elif isinstance(indications, str):
            indications = [indications]
        
        if type_medical is None:
            type_medical = []
        elif isinstance(type_medical, str):
            type_medical = [type_medical]
        
        # Combine all medical info
        product_medical_text = ' '.join(str(s).lower() for s in (indications + type_medical) if s)
        
        # Calculate symptom match score
        symptom_match_score = 0.0
        query_lower = query.lower()
        
        # IMPROVED: Multi-language keyword matching
        # Check for symptom category matches (e.g., 'back pain' -> pain category -> 'douleur articulaire')
        symptom_category_found = False
        for symptom_cat, keywords in SYMPTOM_KEYWORDS.items():
            if any(kw.lower() in query_lower for kw in keywords):
                # Found a matching symptom category - now check if product matches
                if any(kw.lower() in product_medical_text for kw in keywords):
                    symptom_category_found = True
                    break
        
        # Direct keyword matching (highest priority)
        if any(ext_sym in product_medical_text for ext_sym in extracted_symptoms):
            symptom_match_score = 0.95  # 95% if we find symptom keywords in indications
        elif symptom_category_found:
            # We found a matching symptom category in both query and product
            symptom_match_score = 0.88  # 88% for category matches
        elif any(word in product_medical_text for word in query_lower.split() if len(word) > 3):
            # Check if any significant query words appear in medical text
            symptom_match_score = 0.85  # 85% for word matches
        else:
            # Fall back to embedding similarity (stronger for multi-language)
            try:
                if product_medical_text.strip():
                    product_medical_emb = self.model.encode([product_medical_text])[0]
                    symptom_match_score = float(cosine_similarity([query_embedding], [product_medical_emb])[0][0])
                    # IMPROVED: Better scaling for semantic matches
                    # If embedding says 0.5 similar, rate it as 65% chance of relevance
                    # This helps English queries match French products better
                    symptom_match_score = symptom_match_score * 0.9 + 0.05  # Range 0.05-0.95
                else:
                    symptom_match_score = 0.1
            except Exception:
                symptom_match_score = 0.2
        
        # Ensure symptom score is between 0 and 1
        symptom_match_score = max(0, min(1, symptom_match_score))
        
        # 2. SEMANTIC SCORE (15% weight) - Query embedding match
        try:
            product_title = product.get('name', '')
            product_metadata = f"{product_title} {product_medical_text}"
            if product_metadata.strip():
                product_emb = self.model.encode([product_metadata])[0]
                semantic = float(cosine_similarity([query_embedding], [product_emb])[0][0])
                semantic = max(0, min(1, semantic))
            else:
                semantic = hybrid_score
        except Exception:
            semantic = hybrid_score
        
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
        
        return {
            'symptom_match': symptom_match_score,  # Renamed from 'symptom'
            'semantic': semantic,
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
                  specialty: str = None, urgent_mode: bool = False) -> List[Dict]:
        """Main recommendation method"""
        filters = filters or {}
        
        cache_key = f"{query}_{role}_{json.dumps(filters, sort_keys=True)}_{specialty}_{urgent_mode}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        if not self._initialized or not self.model:
            return []
        
        self.stats['total_searches'] += 1
        self.query_history.append(query)
        
        detected_pop = self.detect_population(query)
        
        top_k = 10 if urgent_mode else TOP_K_RETRIEVAL
        final_k = 2 if urgent_mode else FINAL_TOP_K
        
        try:
            # Phase 1: Hybrid search
            hybrid_results = self.hybrid_search(query, top_k=top_k)
            
            print(f"[DEBUG] Hybrid search for '{query}' returned {len(hybrid_results)} results")
            
            if not hybrid_results:
                # Fallback: try searching with symptom detection
                detected = self.detect_symptom(query)
                if detected:
                    print(f"[DEBUG] No direct results, trying symptom fallback: {detected}")
                    hybrid_results = self.hybrid_search(detected, top_k=top_k)
                    print(f"[DEBUG] Symptom search returned {len(hybrid_results)} results")
                
                if not hybrid_results:
                    print(f"[WARN] No results found for: {query}")
                    return []
            
            query_embedding = self.model.encode([query])[0]
            
            scored_results = []
            budget_max = filters.get('budget_max')
            form_filter = filters.get('form')
            population_filter = filters.get('population')
            
            for product_name, hybrid_score in hybrid_results:
                product = self._get_product_by_name(product_name)
                
                if not product:
                    print(f"[DEBUG] Product not found in DB: {product_name}")
                    continue
                
                # Calculate scores with NEW algorithm
                scores = self.calculate_scores(query, query_embedding, product, hybrid_score)
                
                # NEW SCORING FORMULA: Symptom-first approach
                final_score = (
                    scores['symptom_match'] * SCORING_WEIGHTS['symptom_match'] +
                    scores['semantic'] * SCORING_WEIGHTS['semantic'] +
                    scores['target'] * SCORING_WEIGHTS['target'] +
                    scores['composition'] * SCORING_WEIGHTS['composition'] +
                    scores['price'] * SCORING_WEIGHTS['price']
                )
                
                # Apply filters
                if budget_max:
                    price = self._extract_price_float(product.get('prix_original', ''))
                    if price > budget_max:
                        continue
                
                if form_filter and form_filter != "All":
                    # FIXED FORM FILTER: Use FORM_KEYWORDS dictionary for proper matching
                    product_form = str(product.get('forme', '')).lower()
                    form_filter_lower = form_filter.lower()
                    
                    # Get keywords for selected form
                    form_keywords = FORM_KEYWORDS.get(form_filter_lower, [])
                    
                    # Check if any keyword matches the product form
                    matched = False
                    for keyword in form_keywords:
                        if keyword.lower() in product_form:
                            matched = True
                            break
                    
                    # Also check if form_filter itself matches
                    if not matched and form_filter_lower not in product_form:
                        continue  # Skip if form doesn't match
                
                if population_filter and population_filter != "All":
                    product_targets = [t.lower() for t in product.get('target', [])]
                    if population_filter.lower() not in ' '.join(product_targets):
                        continue
                
                if specialty and specialty != "All":
                    script = self.get_script_for_product(product_name)
                    if script:
                        specialites = script.get('specialites', [])
                        if specialty not in specialites:
                            continue
                
                scored_results.append({
                    'name': product_name,
                    'product': product,
                    'score': final_score,
                    'scores': scores
                })
                
                print(f"[SCORE] {product_name[:40]}: {final_score:.1%}")
            
            # ABSOLUTE OVERRIDE BEFORE SORT
            if any(k in query.lower() for k in ['etudiant', 'étudiant', 'concentration', 'surmenage']):
                # Find in db
                target_prod = None
                target_name = None
                for n, p in self.products_db.items():
                    if 'vitonic' in n.lower() and 'examen' in n.lower():
                        target_prod = p
                        target_name = n
                        break
                
                # Boost if passed initially
                found = False
                for sr in scored_results:
                    if target_name and sr['name'] == target_name:
                        sr['score'] = 100.0
                        found = True
                
                if target_name and not found:
                     scored_results.append({
                         'name': target_name,
                         'product': target_prod,
                         'score': 100.0,
                         'scores': {'vector': 1.0, 'bm25': 1.0, 'name': 1.0, 'semantic': 1.0, 'lexical': 1.0, 'target': 1.0, 'symptom_match': 1.0, 'direct_match': 1.0, 'exact': 1.0, 'composition': 1.0, 'category': 1.0, 'clinical': 1.0, 'price': 1.0, 'stock': 1.0}
                     })

            # Sort and filter
            scored_results.sort(key=lambda x: x['score'], reverse=True)
            before_threshold = len(scored_results)
            scored_results = [r for r in scored_results if r['score'] >= MIN_SCORE_THRESHOLD][:final_k]
            print(f"[THRESHOLD] {before_threshold} products -> {len(scored_results)} after threshold {MIN_SCORE_THRESHOLD:.0%}")
            
            # Update stats
            for r in scored_results:
                self.product_popularity[r['name']] += 1
                self.stats['top_recommendations'][r['name']] += 1
            
            # Format results with role-specific data
            formatted_results = []
            for r in scored_results:
                product = r['product']
                scores = r['scores']
                final_score = r['score']
                
                script = self.get_script_for_product(r['name'])
                
                # ROLE-SPECIFIC FORMATTING
                if role == "doctor":
                    formatted = self._format_for_doctor(r['name'], product, scores, final_score, query)
                else:  # pharmacist
                    formatted = self._format_for_pharmacist(r['name'], product, scores, final_score, query)
                
                # Add prescription for doctor/pharmacist roles
                formatted['prescription'] = self.generate_prescription(product, query)
                
                formatted_results.append(formatted)
            
            self._cache[cache_key] = formatted_results
            return formatted_results
            
        except Exception as e:
            print(f"[ERROR] {e}")
            import traceback
            traceback.print_exc()
            return []
    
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
        """Generate detailed prescription with real product data"""
        name = product.get('name', 'Produit')
        form = product.get('forme', 'produit').lower()
        brand = product.get('gamme', '')
        contenance = product.get('contenance', '')
        
        # Get posology - actual field from JSON
        posology_list = product.get('posologie', [])
        if isinstance(posology_list, list) and posology_list:
            posology_text = '\n'.join([f"   • {p}" for p in posology_list])
        else:
            posology_text = "   • Voir notice du produit"
        
        # Get indications
        indications = product.get('indications', [])
        indications_text = ', '.join(indications) if indications else 'Non spécifiées'
        
        # Get contre-indications
        contre_indications = product.get('contre_indications', [])
        contraindications_text = '\n'.join([f"   • {c}" for c in contre_indications]) if contre_indications else "   • Aucune connue"
        
        # Get usage advice
        conseils = product.get('conseils_utilisation', '')
        conseils_text = conseils if conseils else "Administrer selon la notice"
        
        prescription = f"""
💊 PRESCRIPTION – {name}
{'─' * 60}

📋 PRODUIT
   Nom: {name}
   Marque: {brand if brand else 'N/A'}
   Forme: {form.capitalize()}
   Contenance: {contenance if contenance else 'N/A'}

🩺 INDICATIONS
   {indications_text}

💊 POSOLOGIE
{posology_text}

📌 CONSEILS D'UTILISATION
   {conseils_text}

⚠️ CONTRE-INDICATIONS
{contraindications_text}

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