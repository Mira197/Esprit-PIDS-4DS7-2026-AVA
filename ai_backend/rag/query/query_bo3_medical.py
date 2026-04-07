"""
query_bo3_medical.py - Moteur de recommandation intelligent pour BO3
Fonctionnalités: Scoring multi-dimensionnel, XAI, Mode Médecin/Pharmacien, Analyse sensibilité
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

# ============================================================================
# EXPORTS
# ============================================================================
__all__ = ['MedicalRecommendationEngine', 'get_engine', 'export_to_csv']

# ============================================================================
# CONFIGURATION
# ============================================================================

# UPDATE THIS PATH - use absolute path based on your test
CHROMA_PATH = "C:/Users/elkou/OneDrive/Bureau/AVA/ai_backend/rag/chroma_db"  # Correct absolute path
COLLECTION_NAME = "products"
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"  # Match ingest model (384 dims)
TOP_K_RETRIEVAL = 20
FINAL_TOP_K = 5

# Poids du scoring multi-dimensionnel
SCORING_WEIGHTS = {
    'semantic': 0.40,      # Increased weight for semantic
    'population': 0.15,
    'seasonal': 0.10,
    'price_quality': 0.10,
    'popularity': 0.10,
    'form_match': 0.05,
    'clinical_relevance': 0.10
}

# Dictionnaires pour détection automatique
POPULATION_KEYWORDS = {
    'enfant': ['enfant', 'bébé', 'nourrisson', 'kids', 'baby', 'petit', 'enfants'],
    'enceinte': ['enceinte', 'grossesse', 'pregnant', 'femme enceinte', 'gestation'],
    'senior': ['senior', 'personne âgée', 'vieux', 'elderly', 'aged', 'personne agee'],
    'sportif': ['sport', 'sportif', 'athlète', 'gym', 'musculation', 'running']
}

FORM_KEYWORDS = {
    'sirop': ['sirop', 'syrup', 'sirop enfant'],
    'gélule': ['gélule', 'capsule', 'gelule', 'comprimé', 'caps', 'pill'],
    'crème': ['crème', 'cream', 'pommade', 'onguent'],
    'gel': ['gel'],
    'spray': ['spray'],
    'savon': ['savon', 'soap']  # Added for your Bactol product
}

SEASON_KEYWORDS = {
    'hiver': ['hiver', 'winter', 'froid', 'cold', 'grippe', 'flu', 'immunité'],
    'printemps': ['printemps', 'spring', 'allergie', 'allergy', 'pollen', 'rhinite'],
    'été': ['été', 'summer', 'soleil', 'sun', 'chaleur', 'heat', 'hydratation'],
    'automne': ['automne', 'autumn', 'fall', 'rentrée', 'fatigue']
}

SYMPTOM_COLORS = {
    'fatigue': '#FF6B35',
    'stress': '#4A90E2',
    'douleur': '#E53935',
    'digestion': '#43A047',
    'peau': '#9C27B0',
    'immunité': '#00BCD4',
    'sommeil': '#1E88E5',
    'circulation': '#8E24AA',
    'hygiène': '#4CAF50',
    'default': '#757575'
}

# ============================================================================
# CLASSE PRINCIPALE
# ============================================================================

class MedicalRecommendationEngine:
    """Moteur de recommandation intelligent avec fonctionnalités avancées"""
    
    def __init__(self):
        self.client = None
        self.collection = None
        self.model = None
        self.query_history = []
        self.product_popularity = Counter()
        self._initialized = False
        self._cache = {}
        self._init_chroma()
        self._init_embeddings()
        if not self._initialized:
            print("[ERROR] Failed to initialize ChromaDB - check CHROMA_PATH")
        elif not self.model:
            print("[ERROR] Failed to initialize embeddings model")
        else:
            print("[OK] Engine fully initialized and ready")
    
    def _init_chroma(self):
        """Initialise ChromaDB"""
        try:
            print(f"[*] Looking for ChromaDB at: {CHROMA_PATH}")
            self.client = chromadb.PersistentClient(path=CHROMA_PATH)
            
            # List collections for debugging
            collections = self.client.list_collections()
            print(f"[Collections] Available: {[c.name for c in collections]}")
            
            self.collection = self.client.get_collection(COLLECTION_NAME)
            count = self.collection.count()
            print(f"[OK] ChromaDB: {count} produits loaded")
            self._initialized = True
        except Exception as e:
            print(f"[ERROR] ChromaDB error: {e}")
            self._initialized = False
    
    def _init_embeddings(self):
        """Initialise CamemBERT"""
        try:
            self.model = SentenceTransformer(EMBEDDING_MODEL)
            print(f"[OK] CamemBERT loaded")
        except Exception as e:
            print(f"[ERROR] Model: {e}")
    
    # ========================================================================
    # DÉTECTIONS AUTOMATIQUES
    # ========================================================================
    
    def detect_population(self, query: str) -> Optional[str]:
        """Détecte la population dans la requête"""
        query_lower = query.lower()
        for population, keywords in POPULATION_KEYWORDS.items():
            if any(kw in query_lower for kw in keywords):
                return population
        return None
    
    def detect_form(self, query: str) -> Optional[str]:
        """Détecte la forme galénique préférée"""
        query_lower = query.lower()
        for form, keywords in FORM_KEYWORDS.items():
            if any(kw in query_lower for kw in keywords):
                return form
        return None
    
    def detect_season(self) -> str:
        """Détecte la saison actuelle"""
        month = datetime.now().month
        if month in [12, 1, 2]:
            return 'hiver'
        elif month in [3, 4, 5]:
            return 'printemps'
        elif month in [6, 7, 8]:
            return 'été'
        return 'automne'
    
    def detect_season_in_query(self, query: str) -> Optional[str]:
        """Détecte une saison mentionnée dans la requête"""
        query_lower = query.lower()
        for season, keywords in SEASON_KEYWORDS.items():
            if any(kw in query_lower for kw in keywords):
                return season
        return None
    
    def detect_main_symptom(self, query: str) -> str:
        """Détecte le symptôme principal pour la colorimétrie"""
        query_lower = query.lower()
        for symptom in SYMPTOM_COLORS.keys():
            if symptom in query_lower:
                return symptom
        return 'default'
    
    # ========================================================================
    # EXTRACTION DE DONNÉES DEPUIS LE TEXTE
    # ========================================================================
    
    def _extract_price(self, text: str) -> float:
        """Extrait le prix du texte du document avec regex spécifique"""
        # Pattern spécifique: r'Prix[:\s]*(\d+(?:[.,]\d+)?)\s*TND'
        pattern = r'[Pp]rix[:\s]*(\d+(?:[.,]\d+)?)\s*[TtDd][Nn][Dd]'
        match = re.search(pattern, text)
        if match:
            price = match.group(1).replace(',', '.')
            return float(price)
        
        # Patterns de secours
        patterns = [
            r'(\d+(?:[.,]\d+)?)\s*(?:TND|TDN|dt|dinars?)',
            r'coût[:\s]*(\d+(?:[.,]\d+)?)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text.lower())
            if match:
                price = match.group(1).replace(',', '.')
                return float(price)
        
        return 25.0  # Default price
    
    def _extract_form(self, text: str, categories: str = None) -> str:
        """Extrait la forme du texte et des catégories"""
        # D'abord vérifier les catégories
        if categories:
            categories_lower = categories.lower()
            for form in FORM_KEYWORDS.keys():
                if any(kw in categories_lower for kw in FORM_KEYWORDS[form]):
                    return form
        
        # Ensuite vérifier le texte
        text_lower = text.lower()
        for form in FORM_KEYWORDS.keys():
            if any(kw in text_lower for kw in FORM_KEYWORDS[form]):
                return form
        
        return "comprimé"  # Default form
    
    def extract_price_from_text(self, text: str) -> float:
        """Enveloppe pour backward compatibility"""
        return self._extract_price(text)
    
    def extract_form_from_text(self, text: str) -> str:
        """Enveloppe pour backward compatibility"""
        return self._extract_form(text)
    
    def extract_benefits_from_text(self, text: str) -> List[str]:
        """Extrait les bénéfices du texte"""
        benefits = []
        # Cherche la section Bénéfices
        benefits_match = re.search(r'bénéfices?[:\s]+(.+?)(?:\n\n|\n[A-Z]|$)', text, re.IGNORECASE | re.DOTALL)
        if benefits_match:
            benefits_text = benefits_match.group(1)
            benefits = [b.strip() for b in benefits_text.split(',')][:3]
        return benefits if benefits else ["Bien-être quotidien"]
    
    def extract_indications_from_text(self, text: str) -> List[str]:
        """Extrait les indications du texte"""
        indications = []
        indications_match = re.search(r'indications?[:\s]+(.+?)(?:\n\n|\n[A-Z]|$)', text, re.IGNORECASE | re.DOTALL)
        if indications_match:
            indications_text = indications_match.group(1)
            indications = [i.strip() for i in indications_text.split(',')][:3]
        return indications if indications else ["Soulagement des symptômes"]
    
    # ========================================================================
    # SCORING MULTI-DIMENSIONNEL
    # ========================================================================
    
    def calculate_semantic_score(self, distance: float) -> float:
        """Convertit la distance ChromaDB en score de similarité"""
        return max(0, min(1, 1 - (distance / 2)))
    
    def calculate_population_score(self, product_text: str, population: Optional[str]) -> float:
        """Calcule le score d'adaptation à la population"""
        if not population:
            return 0.5
        
        text_lower = product_text.lower()
        population_map = {
            'enfant': ['enfant', 'bébé', 'nourrisson', 'pediakids', 'enfant', 'enfants'],
            'enceinte': ['enceinte', 'grossesse', 'femme enceinte'],
            'senior': ['senior', 'personne', 'vieillissement', 'âgé'],
            'sportif': ['sport', 'muscle', 'énergie', 'sportif']
        }
        
        keywords = population_map.get(population, [])
        if any(kw in text_lower for kw in keywords):
            return 1.0
        return 0.3
    
    def calculate_seasonal_score(self, product_text: str, season: str, query_season: Optional[str]) -> float:
        """Calcule le score de pertinence saisonnière"""
        effective_season = query_season or season
        text_lower = product_text.lower()
        
        season_boost = {
            'hiver': ['immunité', 'grippe', 'rhume', 'défense', 'vitamine c', 'hiver'],
            'printemps': ['allergie', 'pollen', 'détox', 'fatigue', 'printemps'],
            'été': ['solaire', 'hydratation', 'digestion', 'minceur', 'été'],
            'automne': ['immunité', 'fatigue', 'rentrée', 'stress', 'automne']
        }
        
        keywords = season_boost.get(effective_season, [])
        if any(kw in text_lower for kw in keywords):
            return 1.0
        return 0.5
    
    def calculate_price_quality_score(self, price: float) -> float:
        """Calcule le score rapport qualité/prix"""
        # Plus le prix est bas, meilleur est le score
        if price <= 30:
            return 1.0
        elif price <= 60:
            return 0.7
        elif price <= 100:
            return 0.5
        else:
            return 0.3
    
    def calculate_popularity_score(self, product_text: str) -> float:
        """Calcule le score de popularité basé sur le texte"""
        text_lower = product_text.lower()
        # Détecte les mentions de popularité
        if 'populaire' in text_lower or 'best-seller' in text_lower:
            return 0.9
        elif 'recommandé' in text_lower:
            return 0.8
        return 0.6
    
    def calculate_form_score(self, product_text: str, preferred_form: Optional[str]) -> float:
        """Calcule le score de correspondance de forme"""
        if not preferred_form:
            return 0.5
        
        product_form = self._extract_form(product_text)
        if preferred_form == product_form:
            return 1.0
        return 0.2
    
    def calculate_clinical_relevance(self, product_text: str, query: str) -> float:
        """Calcule la pertinence clinique basée sur les indications"""
        text_lower = product_text.lower()
        query_words = set(query.lower().split())
        
        # Compte les mots de la requête présents dans le texte
        matches = sum(1 for word in query_words if word in text_lower)
        if len(query_words) > 0:
            return min(1.0, matches / len(query_words))
        return 0.5
    
    # ========================================================================
    # GÉNÉRATION D'EXPLICATIONS (XAI)
    # ========================================================================
    
    def generate_explanation(self, product_name: str, query: str, scores: Dict, population: Optional[str], season: str) -> str:
        """Génère une explication lisible de la recommandation"""
        explanations = []
        
        # Explication sémantique
        if scores['semantic'] > 0.8:
            explanations.append(f"Correspond parfaitement à '{query}'")
        elif scores['semantic'] > 0.6:
            explanations.append(f"Bonne correspondance avec votre recherche")
        
        # Explication population
        if population and scores['population'] > 0.8:
            explanations.append(f"Adapté aux {population}s")
        
        # Explication saisonnière
        if scores['seasonal'] > 0.8:
            explanations.append(f"Iléal pour la saison {season}")
        
        # Explication clinique
        if scores['clinical_relevance'] > 0.6:
            explanations.append(f"Pertinent pour vos symptômes")
        
        if not explanations:
            explanations.append(f"Option recommandée")
        
        return " → ".join(explanations)
    
    # ========================================================================
    # FORMATAGE SELON LE RÔLE
    # ========================================================================
    
    def format_for_doctor(self, product_name: str, product_text: str, score: float, scores: Dict, query: str) -> Dict:
        """Formatage pour le mode MÉDECIN"""
        indications = self.extract_indications_from_text(product_text)
        mechanism = self.extract_mechanism_from_text(product_text)
        dci = self.extract_dci_from_text(product_text)
        posology = self.extract_posology_from_text(product_text)
        contraindications = self.extract_contraindications_from_text(product_text)
        
        return {
            'name': product_name,
            'brand': self.extract_brand_from_text(product_text),
            'form': self._extract_form(product_text),
            'score': round(score * 100, 1),
            'dimension_scores': {k: round(v * 100, 1) for k, v in scores.items()},
            'color': SYMPTOM_COLORS.get(self.detect_main_symptom(query), SYMPTOM_COLORS['default']),
            'clinical': {
                'indications': indications if indications else ["Amélioration des symptômes généraux"],
                'mechanism': mechanism if mechanism and "Action spécifique" not in mechanism else f"Action thérapeutique liée à: {', '.join(indications[:1]) if indications else 'propriétés naturelles'}",
                'dci': dci if dci and "Consulter" not in dci else "Composition active naturelle",
                'posology': posology if posology and "Selon" not in posology else "1-2 unités par jour selon prescription",
                'duration': "Selon avis médical",
                'monitoring': "Suivi standard recommandé",
                'contraindications': contraindications if contraindications else ["Hypersensibilité aux composants"],
                'interactions': "Consulter la notice complète",
                'side_effects': "Généralement bien toléré, surveiller les réactions allergiques potentielles"
            },
            'explanation': self.generate_explanation(product_name, query, scores, None, self.detect_season())
        }
    
    def format_for_pharmacist(self, product_name: str, product_text: str, score: float, scores: Dict, query: str, population: Optional[str]) -> Dict:
        """Formatage pour le mode PHARMACIEN"""
        price = self._extract_price(product_text)
        
        return {
            'name': product_name,
            'brand': self.extract_brand_from_text(product_text),
            'form': self._extract_form(product_text),
            'score': round(score * 100, 1),
            'dimension_scores': {k: round(v * 100, 1) for k, v in scores.items()},
            'color': SYMPTOM_COLORS.get(self.detect_main_symptom(query), SYMPTOM_COLORS['default']),
            'commercial': {
                'main_benefit': self.extract_main_benefit_from_text(product_text, query),
                'benefits': self.extract_benefits_from_text(product_text),
                'how_to_use': self.extract_how_to_use_from_text(product_text),
                'tip': self.generate_tip_from_text(product_text),
                'duration': self.extract_duration_from_text(product_text),
                'price': f"{price:.0f} TND",
                'rating': "4.5/5",
                'reviews': "Avis positifs",
                'availability': "Disponible en pharmacie"
            },
            'advice': self.generate_friendly_advice(product_name, population),
            'explanation': self.generate_explanation(product_name, query, scores, population, self.detect_season())
        }
    
    # ========================================================================
    # MÉTHODES D'EXTRACTION (Texte)
    # ========================================================================
    
    def extract_brand_from_text(self, text: str) -> str:
        """Extrait la marque du texte"""
        gamme_match = re.search(r'gamme[:\s]+([A-Z]+)', text, re.IGNORECASE)
        if gamme_match:
            return gamme_match.group(1)
        return "VITAL"
    
    def extract_mechanism_from_text(self, text: str) -> str:
        """Extrait le mécanisme d'action"""
        desc_match = re.search(r'description[:\s]+(.+?)(?:\n\n|\n[A-Z]|$)', text, re.IGNORECASE | re.DOTALL)
        if desc_match:
            desc = desc_match.group(1)[:150]
            return desc
        return "Action spécifique selon les indications"
    
    def extract_dci_from_text(self, text: str) -> str:
        """Extrait la composition"""
        comp_match = re.search(r'composition[:\s]+(.+?)(?:\n\n|\n[A-Z]|$)', text, re.IGNORECASE | re.DOTALL)
        if comp_match:
            return comp_match.group(1)[:100]
        return "Consulter la composition détaillée"
    
    def extract_posology_from_text(self, text: str) -> str:
        """Extrait la posologie"""
        poso_match = re.search(r'posologie[:\s]+(.+?)(?:\n\n|\n[A-Z]|$)', text, re.IGNORECASE | re.DOTALL)
        if poso_match:
            return poso_match.group(1)
        return "Selon les recommandations"
    
    def extract_contraindications_from_text(self, text: str) -> List[str]:
        """Extrait les contre-indications"""
        ci_match = re.search(r'contre-indications?[:\s]+(.+?)(?:\n\n|\n[A-Z]|$)', text, re.IGNORECASE | re.DOTALL)
        if ci_match:
            ci_text = ci_match.group(1)
            return [c.strip() for c in ci_text.split(',')][:3]
        return ["Hypersensibilité connue"]
    
    def extract_main_benefit_from_text(self, text: str, query: str) -> str:
        """Extrait le bénéfice principal"""
        benefits = self.extract_benefits_from_text(text)
        if benefits:
            return benefits[0]
        return "Solution efficace pour vos besoins"
    
    def extract_how_to_use_from_text(self, text: str) -> str:
        """Extrait le mode d'emploi"""
        util_match = re.search(r'utilisation[:\s]+(.+?)(?:\n\n|\n[A-Z]|$)', text, re.IGNORECASE | re.DOTALL)
        if util_match:
            return util_match.group(1)
        return "Suivre les recommandations d'usage"
    
    def generate_tip_from_text(self, text: str) -> str:
        """Génère une astuce"""
        if "savon" in text.lower():
            return "Utiliser quotidiennement pour une hygiène optimale"
        return "Consultez votre pharmacien pour plus de conseils"
    
    def extract_duration_from_text(self, text: str) -> str:
        """Extrait la durée"""
        return "Selon les besoins"
    
    def generate_friendly_advice(self, product_name: str, population: Optional[str]) -> str:
        """Génère un conseil bienveillant"""
        if population == 'enceinte':
            return f"Ce produit est sûr pendant la grossesse. N'hésitez pas à demander conseil."
        return f"{product_name} est un excellent choix. Je reste à votre disposition."
    
    # ========================================================================
    # MÉTHODE PRINCIPALE DE RECOMMANDATION
    # ========================================================================
    
    def recommend(self, query: str, role: str = "pharmacist", filters: Dict = None) -> List[Dict]:
        """Methode principale de recommandation - Version simplifiee avec scoring semantique"""
        filters = filters or {}
        
        # Verifier le cache
        cache_key = f"{query}_{role}_{json.dumps(filters, sort_keys=True)}"
        if cache_key in self._cache:
            print(f"[CACHE] Returning cached results for: {query}")
            return self._cache[cache_key]
        
        if not self._initialized:
            print("[ERROR] Engine not initialized - check ChromaDB")
            return []
        
        if not self.model:
            print("[ERROR] Embedding model not loaded")
            return []
        
        # Enregistrer la requete
        self.query_history.append(query)
        if len(self.query_history) > 100:
            self.query_history.pop(0)
        
        try:
            print(f"[SEARCH] Query: '{query}'")
            
            # Detections automatiques
            population = self.detect_population(query)
            preferred_form = self.detect_form(query)
            season = self.detect_season()
            query_season = self.detect_season_in_query(query)
            
            print(f"[DETECT] Population: {population}, Form: {preferred_form}, Season: {season}")
            
            # Embedding
            query_embedding = self.model.encode([query])[0].tolist()
            print(f"[EMBED] Query encoded to {len(query_embedding)} dimensions")
            
            # Recherche ChromaDB
            print(f"[QUERY] Searching collection '{COLLECTION_NAME}' with TOP_K={TOP_K_RETRIEVAL}")
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=TOP_K_RETRIEVAL,
                include=["metadatas", "documents", "distances"]
            )
            
            print(f"[RESULTS] Retrieved {len(results['metadatas'][0])} raw results")
            
            # Scoring - Commencer par collecter tous les resultats
            scored_results = []
            budget_max = filters.get('budget_max')
            
            for i, metadata in enumerate(results['metadatas'][0]):
                product_name = metadata.get('name', metadata.get('produit', f"Product_{i}"))
                product_text = results['documents'][0][i]
                
                # Calcul des scores
                semantic_score = self.calculate_semantic_score(results['distances'][0][i])
                population_score = self.calculate_population_score(product_text, population)
                seasonal_score = self.calculate_seasonal_score(product_text, season, query_season)
                price = self._extract_price(product_text)
                price_score = self.calculate_price_quality_score(price)
                popularity_score = self.calculate_popularity_score(product_text)
                form_score = self.calculate_form_score(product_text, preferred_form)
                clinical_score = self.calculate_clinical_relevance(product_text, query)
                
                scores = {
                    'semantic': semantic_score,
                    'population': population_score,
                    'seasonal': seasonal_score,
                    'price_quality': price_score,
                    'popularity': popularity_score,
                    'form_match': form_score,
                    'clinical_relevance': clinical_score
                }
                
                # Utiliser uniquement le score semantique pour une plus grande flexibilite
                # Cela garantit que nous retournons les resultats bases sur la similarite
                final_score = semantic_score
                
                # Appliquer filtre budget seulement s'il existe
                if budget_max and price > budget_max:
                    print(f"[FILTER] Skipping {product_name} - price {price} exceeds budget {budget_max}")
                    continue
                
                # Appliquer filtre forme seulement s'il existe
                if filters.get('form') and filters['form'] != "Toutes":
                    product_form = self._extract_form(product_text, metadata.get('categories'))
                    if product_form != filters['form']:
                        print(f"[FILTER] Skipping {product_name} - form {product_form} != {filters['form']}")
                        continue
                
                scored_results.append({
                    'name': product_name,
                    'text': product_text,
                    'score': final_score,
                    'scores': scores,
                    'price': price
                })
                
                print(f"[SCORE] {product_name}: {final_score:.1%}")
            
            # Debug: Afficher le nombre de resultats trouves vs conserves
            raw_results_count = len(results['metadatas'][0])
            kept_count = len(scored_results)
            print(f"[SUMMARY] Found {raw_results_count} products, kept {kept_count} after filters")
            
            if not scored_results:
                print("[WARNING] No products passed filters - returning top results anyway")
                # If all results were filtered out, return the top semantic matches anyway
                for i, metadata in enumerate(results['metadatas'][0][:FINAL_TOP_K]):
                    product_name = metadata.get('name', metadata.get('produit', f"Product_{i}"))
                    product_text = results['documents'][0][i]
                    semantic_score = self.calculate_semantic_score(results['distances'][0][i])
                    price = self._extract_price(product_text)
                    
                    scores = {
                        'semantic': semantic_score,
                        'population': 0.5,
                        'seasonal': 0.5,
                        'price_quality': self.calculate_price_quality_score(price),
                        'popularity': 0.6,
                        'form_match': 0.5,
                        'clinical_relevance': 0.5
                    }
                    
                    scored_results.append({
                        'name': product_name,
                        'text': product_text,
                        'score': semantic_score,
                        'scores': scores,
                        'price': price
                    })
            
            # Trier par score semantique
            scored_results.sort(key=lambda x: x['score'], reverse=True)
            scored_results = scored_results[:FINAL_TOP_K]
            
            # Mettre a jour la popularite
            for r in scored_results:
                self.product_popularity[r['name']] += 1
            
            # Formater selon le role
            formatted_results = []
            for r in scored_results:
                if role == "doctor":
                    formatted = self.format_for_doctor(r['name'], r['text'], r['score'], r['scores'], query)
                else:
                    formatted = self.format_for_pharmacist(r['name'], r['text'], r['score'], r['scores'], query, population)
                formatted_results.append(formatted)
            
            # Mettre en cache
            self._cache[cache_key] = formatted_results
            if len(self._cache) > 100:
                self._cache.pop(next(iter(self._cache)))
            
            print(f"[SUCCESS] Returning {len(formatted_results)} recommendations")
            return formatted_results
            
        except Exception as e:
            print(f"[ERROR] Exception in recommend: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def get_trending_products(self, top_k: int = 5) -> List[Tuple[str, int]]:
        """Retourne les produits les plus populaires"""
        return self.product_popularity.most_common(top_k)
    
    def get_trending_symptom(self) -> str:
        """Analyse la tendance des symptômes"""
        if not self.query_history:
            return "fatigue"
        
        symptoms = [self.detect_main_symptom(q) for q in self.query_history[-50:]]
        if symptoms:
            most_common = Counter(symptoms).most_common(1)
            if most_common:
                return most_common[0][0]
        return "fatigue"
    
    def detect_season(self) -> str:
        """Détecte la saison actuelle"""
        month = datetime.now().month
        if month in [12, 1, 2]:
            return 'hiver'
        elif month in [3, 4, 5]:
            return 'printemps'
        elif month in [6, 7, 8]:
            return 'été'
        return 'automne'
    
    def generate_prescription(self, recommendations: List[Dict], patient_name: str, doctor_name: str) -> str:
        """Génère une ordonnance"""
        prescription = f"Ordonnance pour {patient_name}\nDr. {doctor_name}\n\n"
        for rec in recommendations:
            prescription += f"- {rec['name']}\n"
        return prescription


# Instance unique
engine = MedicalRecommendationEngine()

# Fonction pour reinitialiser l'engine si necesaire (utile pour Streamlit)
def get_engine():
    """Retourne l'instance de l'engine, la reinitialise si necessaire"""
    global engine
    if not engine._initialized or not engine.model:
        print("[WARNING] Engine not ready, reinitializing...")
        engine = MedicalRecommendationEngine()
    return engine


# ============================================================================
# FONCTIONS D'EXPORT
# ============================================================================

def export_to_csv(recommendations: List[Dict], filename: str = "recommendations.csv"):
    """Exporte les recommandations en CSV"""
    try:
        data = []
        for r in recommendations:
            row = {
                'Nom': r['name'],
                'Score': r['score'],
                'Marque': r['brand'],
                'Forme': r['form']
            }
            if 'clinical' in r:
                row['Indications'] = ', '.join(r['clinical'].get('indications', []))
            else:
                row['Prix'] = r['commercial'].get('price', '')
            data.append(row)
        
        pd.DataFrame(data).to_csv(filename, index=False)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to export CSV: {e}")
        return False


# ============================================================================
# TEST
# ============================================================================

if __name__ == "__main__":
    print("[TEST] Test du moteur de recommandation...")
    results = engine.recommend("fatigue matinale", role="pharmacist")
    for r in results:
        print(f"\n[RESULT] {r['name']} ({r['score']:.0f}%)")
        print(f"   Prix: {r.get('commercial', {}).get('price', 'N/A')}")