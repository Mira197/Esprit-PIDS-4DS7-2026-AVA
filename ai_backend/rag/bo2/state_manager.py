# state_manager.py - Gestion d'état persistante pour ALIA
#gère la mémoire persistante du système
import json
import os
import pickle
from datetime import datetime
from typing import Dict, List, Optional
import hashlib

class ALIAStateManager:
    """Gestionnaire d'état persistant pour ALIA"""
    
    def __init__(self, state_dir="alia_state"):
        self.state_dir = state_dir
        self.doctor_states_dir = os.path.join(state_dir, "doctors")
        self.sessions_dir = os.path.join(state_dir, "sessions")
        self.analytics_dir = os.path.join(state_dir, "analytics")
        
        # Créer les répertoires
        for dir_path in [state_dir, self.doctor_states_dir, self.sessions_dir, self.analytics_dir]:
            os.makedirs(dir_path, exist_ok=True)
        
        self.global_state = self._load_global_state()
    
    def _load_global_state(self) -> Dict:
        """Charge l'état global"""
        path = os.path.join(self.state_dir, "global.json")
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            "total_sessions": 0,
            "total_doctors": 0,
            "avg_score": 0,
            "top_products": {},
            "common_objections": {},
            "alia_level": {
                "current": "Debutant",
                "score_global": 0,
                "simulations": [],
                "xp": 0,
                "level_up_at": 100
            },
            "last_updated": datetime.now().isoformat()
        }
    
    def _save_global_state(self):
        """Sauvegarde l'état global"""
        path = os.path.join(self.state_dir, "global.json")
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.global_state, f, indent=2, ensure_ascii=False)
    
    def get_doctor_profile(self, doctor_id: str) -> Dict:
        """Récupère le profil d'un médecin"""
        path = os.path.join(self.doctor_states_dir, f"{doctor_id}.json")
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
    
    def save_doctor_profile(self, doctor_id: str, profile: Dict):
        """Sauvegarde le profil d'un médecin"""
        path = os.path.join(self.doctor_states_dir, f"{doctor_id}.json")
        
        # Ajouter des métadonnées
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                existing = json.load(f)
            existing["last_visit"] = datetime.now().isoformat()
            existing["visit_count"] = existing.get("visit_count", 0) + 1
            existing["profile"] = profile
        else:
            existing = {
                "doctor_id": doctor_id,
                "first_visit": datetime.now().isoformat(),
                "last_visit": datetime.now().isoformat(),
                "visit_count": 1,
                "profile": profile,
                "history": []
            }
        
        # Ajouter à l'historique
        if "history" not in existing:
            existing["history"] = []
        existing["history"].append({
            "timestamp": datetime.now().isoformat(),
            "profile_snapshot": profile
        })
        
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)
    
    def save_session(self, session_data: Dict):
        """Sauvegarde une session de visite"""
        session_id = hashlib.md5(
            f"{session_data['doctor_id']}_{datetime.now().isoformat()}".encode()
        ).hexdigest()[:8]
        
        session_data.update({
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        })
        
        path = os.path.join(self.sessions_dir, f"{session_id}.json")
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)
        
        # Mettre à jour l'état global
        self.global_state["total_sessions"] += 1
        self._update_global_stats(session_data)
        self._save_global_state()
    
    def _update_global_stats(self, session_data: Dict):
        """Met à jour les statistiques globales"""
        # Score moyen
        total = self.global_state["avg_score"] * (self.global_state["total_sessions"] - 1)
        total += session_data.get("score", 0)
        self.global_state["avg_score"] = total / self.global_state["total_sessions"]
        
        # Produits les plus proposés
        product = session_data.get("product_proposed")
        if product:
            self.global_state["top_products"][product] = \
                self.global_state["top_products"].get(product, 0) + 1
        
        # Objections courantes
        for obj in session_data.get("objections", []):
            self.global_state["common_objections"][obj] = \
                self.global_state["common_objections"].get(obj, 0) + 1
        
        # Mise à jour niveau ALIA
        self._update_alia_level(session_data.get("score", 0))
    
    def _update_alia_level(self, session_score: int):
        """Met à jour le niveau ALIA avec XP"""
        xp_gain = session_score * 10
        self.global_state["alia_level"]["xp"] += xp_gain
        self.global_state["alia_level"]["simulations"].append(session_score)
        
        # Calculer score moyen
        scores = self.global_state["alia_level"]["simulations"]
        self.global_state["alia_level"]["score_global"] = sum(scores) / len(scores)
        
        # Logique de montée de niveau
        xp = self.global_state["alia_level"]["xp"]
        current = self.global_state["alia_level"]["current"]
        
        if current == "Debutant" and xp >= 100:
            self.global_state["alia_level"]["current"] = "Junior"
        elif current == "Junior" and xp >= 300:
            self.global_state["alia_level"]["current"] = "Confirme"
        elif current == "Confirme" and xp >= 800:
            self.global_state["alia_level"]["current"] = "Expert"
        elif current == "Expert" and xp >= 1500:
            self.global_state["alia_level"]["current"] = "Maitre"
    
    def get_doctor_analytics(self, doctor_id: str) -> Dict:
        """Récupère les analytics d'un médecin"""
        doctor = self.get_doctor_profile(doctor_id)
        if not doctor:
            return {}
        
        sessions = []
        for session_file in os.listdir(self.sessions_dir):
            if session_file.endswith('.json'):
                with open(os.path.join(self.sessions_dir, session_file), 'r') as f:
                    session = json.load(f)
                    if session.get("doctor_id") == doctor_id:
                        sessions.append(session)
        
        # Calculer des métriques
        scores = [s.get("score", 0) for s in sessions]
        avg_score = sum(scores) / len(scores) if scores else 0
        
        products = {}
        objections = {}
        for session in sessions:
            product = session.get("product_proposed")
            if product:
                products[product] = products.get(product, 0) + 1
            
            for obj in session.get("objections", []):
                objections[obj] = objections.get(obj, 0) + 1
        
        return {
            "doctor_id": doctor_id,
            "visit_count": doctor.get("visit_count", 0),
            "avg_score": avg_score,
            "best_score": max(scores) if scores else 0,
            "products_interested": products,
            "objections_pattern": objections,
            "preferred_language": doctor.get("profile", {}).get("language", "FR"),
            "persona": doctor.get("profile", {}).get("style", "inconnu")
        }
    
    def get_global_analytics(self) -> Dict:
        """Récupère les analytics globaux"""
        return {
            "total_sessions": self.global_state["total_sessions"],
            "total_doctors": len(os.listdir(self.doctor_states_dir)),
            "avg_score": self.global_state["avg_score"],
            "alia_level": self.global_state["alia_level"],
            "top_products": sorted(
                self.global_state["top_products"].items(),
                key=lambda x: x[1],
                reverse=True
            )[:5],
            "common_objections": sorted(
                self.global_state["common_objections"].items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
        }
    
    def export_training_data(self) -> List[Dict]:
        """Exporte toutes les sessions pour entraînement"""
        training_data = []
        
        for session_file in os.listdir(self.sessions_dir):
            if session_file.endswith('.json'):
                with open(os.path.join(self.sessions_dir, session_file), 'r') as f:
                    session = json.load(f)
                    training_data.append({
                        "conversation": session.get("conversation", []),
                        "doctor_profile": session.get("profile", {}),
                        "score": session.get("score", 0),
                        "product_proposed": session.get("product_proposed"),
                        "objections": session.get("objections", []),
                        "success": session.get("engagement_obtained", False)
                    })
        
        return training_data