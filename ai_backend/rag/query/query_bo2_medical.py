# dynamic_rag.py - RAG dynamique avec apprentissage
#query
import json
import os
from typing import Dict, List
import numpy as np
from datetime import datetime

class DynamicRAG:
    """RAG adaptatif qui apprend des interactions"""
    
    def __init__(self, db):
        self.db = db
        self.product_weights = self._load_product_weights()
        self.query_history = self._load_query_history()
    
    def _load_product_weights(self) -> Dict:
        """Charge les poids dynamiques des produits"""
        path = "learning/product_weights.json"
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _load_query_history(self) -> List:
        """Charge l'historique des requêtes"""
        path = "learning/query_history.json"
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return []
    
    def retrieve_products_dynamic(self, need: str, specialty: str, profile: Dict) -> List[Dict]:
        """Récupération dynamique avec pondération personnalisée"""
        query = f"{need} {specialty}"
        
        try:
            results = self.db.similarity_search_with_relevance_scores(query, k=10)
        except Exception:
            return []
        
        # Appliquer les poids dynamiques
        weighted_results = []
        for doc, score in results:
            product_name = doc.metadata.get("produit", "")
            weight = self.product_weights.get(product_name, {}).get("weight", 1.0)
            
            # Bonus selon le profil médecin
            if profile.get("style") == "Analysant" and "étude" in doc.page_content:
                weight *= 1.2
            elif profile.get("style") == "Promouvant" and "innovant" in doc.page_content:
                weight *= 1.2
            elif profile.get("style") == "Contrôlant" and "coût" in doc.page_content:
                weight *= 1.15
            
            weighted_score = score * weight
            weighted_results.append({
                "doc": doc,
                "original_score": score,
                "weight": weight,
                "weighted_score": weighted_score,
                "product": product_name
            })
        
        # Trier par score pondéré
        weighted_results.sort(key=lambda x: x["weighted_score"], reverse=True)
        
        # Sauvegarder l'historique
        self.query_history.append({
            "query": query,
            "need": need,
            "specialty": specialty,
            "timestamp": datetime.now().isoformat(),
            "results": [r["product"] for r in weighted_results[:3] if r["product"]]
        })
        
        # Garder seulement les 100 derniers
        self.query_history = self.query_history[-100:]
        self._save_query_history()
        
        return weighted_results
    
    def update_product_weight(self, product: str, success: bool, score: float):
        """Met à jour le poids d'un produit basé sur son succès"""
        if product not in self.product_weights:
            self.product_weights[product] = {
                "weight": 1.0,
                "successes": 0,
                "attempts": 0,
                "avg_score": 0
            }
        
        stats = self.product_weights[product]
        stats["attempts"] += 1
        
        if success:
            stats["successes"] += 1
        
        stats["avg_score"] = (stats["avg_score"] * (stats["attempts"] - 1) + score) / stats["attempts"]
        
        # Calculer nouveau poids
        success_rate = stats["successes"] / stats["attempts"] if stats["attempts"] > 0 else 0
        stats["weight"] = 0.5 + (success_rate * 0.5) + (stats["avg_score"] / 20)
        stats["weight"] = min(2.0, max(0.5, stats["weight"]))
        
        self._save_product_weights()
    
    def _save_product_weights(self):
        """Sauvegarde les poids des produits"""
        path = "learning/product_weights.json"
        os.makedirs("learning", exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.product_weights, f, indent=2, ensure_ascii=False)
    
    def _save_query_history(self):
        """Sauvegarde l'historique des requêtes"""
        path = "learning/query_history.json"
        os.makedirs("learning", exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.query_history, f, indent=2, ensure_ascii=False)
    
    def get_similar_queries(self, need: str) -> List[Dict]:
        """Trouve des requêtes similaires pour améliorer la pertinence"""
        similar = []
        for query in self.query_history:
            if need in query["need"] or need in query["query"]:
                similar.append(query)
        return similar[-5:]  # Dernières 5 requêtes similaires