# learning_engine.py - Moteur d'apprentissage pour ALIA
import os
import json
from datetime import datetime
from typing import Dict, List

from ai_backend.reset_chroma import BASE_DIR

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LEARNING_DIR = os.path.join(BASE_DIR, "learning")
class ALIALearningEngine:
    """Moteur d'apprentissage adaptatif"""

    def __init__(self, state_manager):
        self.state_manager       = state_manager
        self.objection_responses = self._load_objection_responses()
        self.style_adaptations   = self._load_style_adaptations()

    def _load_objection_responses(self) -> Dict:
        base = {
            "time":      {"clarify": "Je comprends. 20 secondes ?",
                          "response": "1 bénéfice clé : ce produit soulage rapidement. Je laisse une fiche, je repasse. D'accord ?"},
            "habit":     {"clarify": "Sur quel profil patient êtes-vous le moins satisfait actuellement ?",
                          "response": "Je comprends vos habitudes. Testons sur ce profil spécifique."},
            "doubt":     {"clarify": "Qu'est-ce qui vous manquerait pour être plus à l'aise ?",
                          "response": "Je comprends votre doute. La formule est conçue pour ce profil précis avec une bonne tolérance."},
            "price":     {"clarify": "Quand vous parlez du coût, c'est surtout par rapport à l'accessibilité pour vos patients ?",
                          "response": "L'intérêt est d'avoir un produit simple, bien toléré, avec un bon rapport usage/observance."},
            "tolerance": {"clarify": "Avez-vous eu des retours spécifiques sur la tolérance ?",
                          "response": "La formule est conçue pour une excellente tolérance digestive sur ce profil."},
        }
        path = os.path.join(BASE_DIR, "learning", "objection_responses_adapted.json")
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    adaptations = json.load(f)
                for obj_type, data in adaptations.items():
                    if obj_type in base:
                        base[obj_type].update(data)
            except Exception:
                pass
        return base

    def _load_style_adaptations(self) -> Dict:
        mapping = {
            "Promouvant": {"keywords": ["innovant", "premier", "meilleur", "référence", "leader"],
                           "soncas": ["Orgueil", "Notoriété"], "strategy": "Mettre en avant l'innovation"},
            "Facilitant": {"keywords": ["simple", "facile", "confort", "sécurité"],
                           "soncas": ["Sécurité", "Confort", "Sympathie"], "strategy": "Souligner la simplicité"},
            "Contrôlant": {"keywords": ["prix", "coût", "contrôle", "maîtrise"],
                           "soncas": ["Argent", "Orgueil", "Sécurité"], "strategy": "Insister sur le rapport valeur/coût"},
            "Analysant":  {"keywords": ["étude", "preuve", "donnée", "chiffre", "mécanisme"],
                           "soncas": ["Sécurité", "Confort"], "strategy": "Fournir le profil pharmacologique"},
        }
        path = os.path.join(BASE_DIR, "learning", "style_adaptations.json")
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    mapping.update(json.load(f))
            except Exception:
                pass
        return mapping

    def adapt_to_doctor(self, doctor_id: str) -> Dict:
        analytics = self.state_manager.get_doctor_analytics(doctor_id)
        if not analytics or analytics.get("visit_count", 0) < 2:
            return {"strategy": "standard", "confidence": 0.5}
        persona    = analytics.get("persona", "inconnu")
        products   = analytics.get("products_interested", {})
        objections = analytics.get("objections_pattern", {})
        return {
            "persona":            persona,
            "preferred_products": [p for p, _ in sorted(products.items(),   key=lambda x: x[1], reverse=True)[:3]],
            "common_objections":  [o for o, _ in sorted(objections.items(), key=lambda x: x[1], reverse=True)[:3]],
            "strategy":           self.style_adaptations.get(persona, {}).get("strategy", "standard"),
            "confidence":         min(1.0, analytics.get("visit_count", 0) / 10),
            "language":           analytics.get("preferred_language", "FR"),
        }

    def learn_from_session(self, session_data: Dict):
        score        = session_data.get("score", 0)
        objections   = session_data.get("objections", [])
        product      = session_data.get("product_proposed")
        conversation = session_data.get("conversation", [])

        if score >= 7:
            for objection in objections:
                if objection in self.objection_responses:
                    if "success_rate" not in self.objection_responses[objection]:
                        self.objection_responses[objection]["success_rate"] = 0.0
                        self.objection_responses[objection]["count"]        = 0
                    # CORRIGÉ : count incrémenté après calcul
                    count = self.objection_responses[objection]["count"]
                    self.objection_responses[objection]["success_rate"] = (
                        (self.objection_responses[objection]["success_rate"] * count + 1) / (count + 1)
                    )
                    self.objection_responses[objection]["count"] += 1

        if score >= 8 and product:
            for msg in conversation:
                if msg.get("role") == "assistant" and "argumentation" in msg.get("stage", ""):
                    self._save_effective_argument(product, msg["content"])

        self._save_adaptations()

    def _save_effective_argument(self, product: str, argument: str):
        path = os.path.join(BASE_DIR, "learning", "effective_arguments.json")
        data = {}
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except Exception:
                pass
        if product not in data:
            data[product] = []
        data[product].append({
            "argument":  argument[:200],
            "timestamp": datetime.now().isoformat(),
            "score":     1,
        })
        data[product] = data[product][-10:]
        os.makedirs("learning", exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def _save_adaptations(self):
        os.makedirs(os.path.join(BASE_DIR, "learning"), exist_ok=True)
        with open("learning/objection_responses_adapted.json", 'w', encoding='utf-8') as f:
            json.dump(self.objection_responses, f, indent=2, ensure_ascii=False)

    def get_best_response_for_objection(self, objection_type: str, context: Dict = None) -> Dict:
        if objection_type not in self.objection_responses:
            return {"clarify": "Je comprends votre point.", "response": "Pouvez-vous m'en dire plus ?"}
        response = dict(self.objection_responses[objection_type])
        if context:
            if context.get("doctor_style") == "Analysant":
                response["response"] += " Je peux vous fournir le profil pharmacologique détaillé."
            elif context.get("doctor_style") == "Promouvant":
                response["response"] += " C'est le positionnement de référence sur ce segment."
        return response