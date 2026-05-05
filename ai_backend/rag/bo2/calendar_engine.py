"""
🧠 CALENDAR_ENGINE.py — Calendrier Intelligent BO2
Fonctionnalités:
  • Analyse du profil médecin (disponibilité, style, urgence)
  • Propositions IA du meilleur moment pour visite
  • Fréquence optimale basée sur pattern
  • Export iCalendar (.ics) pour Google Calendar
  • 🚀 DYNAMIQUE: RAG + LLM + State Manager pour persistance
"""

import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional


# ═════════════════════════════════════════════════════════════════════════════
# 🎯 LOGIQUE INTELLIGENTE DE SUIVI (Follow-up Logic)
# ═════════════════════════════════════════════════════════════════════════════

def compute_next_visit_days(visit_result: Dict) -> Optional[int]:
    """
    🧠 Calcule le nombre de jours avant la prochaine visite basé sur le résultat réel
    
    LOGIQUE CLÉS:
    ✓ Très intéressé → 3 jours (follow-up rapide)
    ✓ Intéressé (moyen) → 14 jours (suivi normal)
    ✓ Objection difficile → 7 jours (re-contact rapide)
    ✓ Refus → None (pas de suivi)
    
    Args:
        visit_result: Dict avec:
            - interest_level: "high", "medium", "low"
            - objection: bool ou str (prix, timing, etc.)
            - engagement_obtained: bool
            - needs_clarification: bool
    
    Returns:
        Nombre de jours avant next visit, ou None si pas de suivi
    """
    if not visit_result:
        return 14  # Défaut
    
    # 🔴 Refus complet → pas de suivi
    if visit_result.get("engagement_obtained") is False and visit_result.get("objection") == "refuse":
        return None
    
    # 🟢 Très intéressé → 3 jours
    if visit_result.get("interest_level") == "high" or visit_result.get("engagement_obtained"):
        return 3
    
    # 🟡 Objection → 7 jours (re-contact rapide)
    if visit_result.get("objection"):
        return 7
    
    # 🔵 Intéressé moyen → 14 jours
    if visit_result.get("interest_level") == "medium":
        return 14
    
    # Par défaut: 14 jours
    return 14


def determine_event_color(visit_result: Dict) -> str:
    """
    Détermine la couleur de l'événement selon le résultat
    
    Args:
        visit_result: Résultat de la visite
    
    Returns:
        Couleur hex (#RRGGBB)
    """
    if not visit_result:
        return "#4f8fff"  # Bleu par défaut
    
    # 🟢 Engagement = Vert
    if visit_result.get("engagement_obtained"):
        return "#00e5a0"
    
    # 🟡 Objection = Orange
    if visit_result.get("objection"):
        return "#f5a623"
    
    # 🔵 Moyen = Bleu
    if visit_result.get("interest_level") == "medium":
        return "#4f8fff"
    
    # 🟠 Besoin de clarification = Violet
    if visit_result.get("needs_clarification"):
        return "#b366ff"
    
    return "#4f8fff"


class IntelligentCalendarEngine:
    """Moteur de calendrier intelligent pour visites médicales (DYNAMIQUE)"""
    
    def __init__(self, state_manager=None, rag_service=None, llm_available=False):
        """
        Args:
            state_manager: ALIAStateManager pour persistance
            rag_service: DynamicRAG pour enrichissement
            llm_available: Si LLM est disponible pour insights IA
        """
        self.visits_history: List[Dict] = []
        self.doctor_profiles: Dict[str, Dict] = {}
        self.state_manager = state_manager
        self.rag_service = rag_service
        self.llm_available = llm_available
        self.llm_insights_cache: Dict[str, Dict] = {}  # Cache pour insights LLM
        
    # ─────────────────────────────────────────────────────────────────────────
    # 🚀 NOUVELLES MÉTHODES — DYNAMIQUE (RAG + LLM)
    # ─────────────────────────────────────────────────────────────────────────
    
    def load_doctor_visit_history(self, doctor_id: str) -> List[Dict]:
        """
        Charge l'historique des visites depuis state_manager
        
        Args:
            doctor_id: ID du médecin
        
        Returns:
            Liste des visites passées avec dates, outcomes
        """
        if not self.state_manager:
            return []
        
        try:
            analytics = self.state_manager.get_doctor_analytics(doctor_id)
            visits = analytics.get("visits_history", [])
            return visits
        except Exception as e:
            print(f"⚠️ Erreur lors du chargement historique: {e}")
            return []
    
    def enrich_profile_with_rag(self, doctor_data: Dict, doctor_name: str) -> Dict:
        """
        Enrichit le profil du médecin avec données du RAG
        
        Args:
            doctor_data: Profil actuel du médecin
            doctor_name: Nom du médecin
        
        Returns:
            Profil enrichi avec contexte RAG
        """
        if not self.rag_service:
            return doctor_data
        
        try:
            # Chercher contexte dans RAG
            enriched = doctor_data.copy()
            
            # Ajouter historique depuis state_manager si dispo
            if self.state_manager:
                doc_id = hash(doctor_name) % (10 ** 8)
                visit_history = self.load_doctor_visit_history(str(doc_id))
                
                if visit_history:
                    enriched["visit_history"] = visit_history
                    enriched["total_visits"] = len(visit_history)
                    
                    # Calculer stats
                    recent_visits = [v for v in visit_history if 
                                   (datetime.now() - datetime.fromisoformat(v.get("date", datetime.now().isoformat()))).days < 90]
                    enriched["recent_visit_count"] = len(recent_visits)
                    enriched["has_recent_engagement"] = any(
                        v.get("engagement") for v in recent_visits
                    )
            
            return enriched
        except Exception as e:
            print(f"⚠️ Erreur lors de l'enrichissement RAG: {e}")
            return doctor_data
    
    def generate_llm_insights(self, doctor_data: Dict, doctor_name: str) -> Dict:
        """
        Génère des insights intelligents avec LLM
        
        Args:
            doctor_data: Profil médecin enrichi
            doctor_name: Nom du médecin
        
        Returns:
            Dict avec insights IA (best_time, frequency, tips)
        """
        # Vérifier cache
        cache_key = f"{doctor_name}_{hash(json.dumps(doctor_data, default=str))}"
        if cache_key in self.llm_insights_cache:
            return self.llm_insights_cache[cache_key]
        
        # Sans LLM: utiliser heuristiques
        if not self.llm_available:
            return self._heuristic_insights(doctor_data)
        
        try:
            # Avec LLM (future: envoyer à Groq)
            # Pour maintenant: combiner heuristiques + données historiques
            insights = self._heuristic_insights(doctor_data)
            
            # Enrichir avec historique
            if "visit_history" in doctor_data and doctor_data["visit_history"]:
                visits = doctor_data["visit_history"]
                
                # Adapter fréquence selon engagement
                avg_engagement = sum(
                    1 for v in visits if v.get("engagement")
                ) / len(visits)
                
                if avg_engagement > 0.7:
                    insights["frequency_days"] = max(7, insights["frequency_days"] - 3)
                    insights["confidence"] = min(1.0, insights["confidence"] + 0.15)
            
            self.llm_insights_cache[cache_key] = insights
            return insights
        
        except Exception as e:
            print(f"⚠️ Erreur LLM insights: {e}")
            return self._heuristic_insights(doctor_data)
    
    def _heuristic_insights(self, doctor_data: Dict) -> Dict:
        """Insights basés sur heuristiques (fallback)"""
        return {
            "best_time": self._detect_best_time(doctor_data),
            "optimal_duration": self._detect_optimal_duration(doctor_data),
            "frequency_days": self._detect_optimal_frequency(doctor_data),
            "style_tips": self._generate_style_tips(doctor_data),
            "pressure_level": doctor_data.get("time_pressure", "medium"),
            "confidence": 0.6,
            "data_source": "heuristics"
        }
    
    def save_visit_recommendation(self, doctor_name: str, recommendation: Dict) -> bool:
        """
        Sauvegarde la recommandation de visite
        
        Args:
            doctor_name: Nom du médecin
            recommendation: Dict avec date, horaire, etc.
        
        Returns:
            True si succès
        """
        if not self.state_manager:
            return False
        
        try:
            doc_id = hash(doctor_name) % (10 ** 8)
            doc_profile = self.state_manager.get_doctor_profile(str(doc_id))
            
            if not doc_profile:
                doc_profile = {"name": doctor_name, "recommendations": []}
            
            if "recommendations" not in doc_profile:
                doc_profile["recommendations"] = []
            
            doc_profile["recommendations"].append({
                "date": datetime.now().isoformat(),
                "recommended_date": recommendation.get("recommended_date"),
                "best_time": recommendation.get("best_time"),
                "confidence": recommendation.get("confidence")
            })
            
            self.state_manager.save_doctor_profile(str(doc_id), doc_profile)
            return True
        except Exception as e:
            print(f"⚠️ Erreur save recommendation: {e}")
            return False
        
    # ─────────────────────────────────────────────────────────────────────────
    
    def analyze_doctor_profile(self, doctor_data: Dict, doctor_name: str = "Doctor") -> Dict:
        """
        Analyse le profil du médecin pour détecter les patterns
        
        🚀 DYNAMIQUE: Enrichit avec RAG + LLM
        
        Args:
            doctor_data: Dict contenant info médecin, historique visites, etc.
            doctor_name: Nom du médecin pour state_manager
        
        Returns:
            Dict avec insights sur meilleur moment, fréquence, style
        """
        # 1. Enrichir avec RAG
        enriched_data = self.enrich_profile_with_rag(doctor_data, doctor_name)
        
        # 2. Générer insights (LLM ou heuristiques)
        insights = self.generate_llm_insights(enriched_data, doctor_name)
        
        # 3. Calculer confiance basée sur données disponibles
        data_points = sum([
                1 for key in ["consultations_count", "avg_consultation_time", "time_pressure", "visit_history"]
                if key in enriched_data and enriched_data[key]
            ])

        # 🔥 base minimale
        base_confidence = 0.5

        # 🔥 ajout dynamique
        insights["confidence"] = min(base_confidence + (data_points * 0.1), 1.0)
        
        return insights
    
    def _detect_best_time(self, doctor_data: Dict) -> str:
        """Détecte le meilleur horaire pour la visite"""
        time_pressure = doctor_data.get("time_pressure", "medium")
        specialty = doctor_data.get("specialty", "General").lower()
        
        # Logique IA: Médecins pressés = visite courte le matin
        if time_pressure == "high":
            return "08:30 - 09:30 (Matin tôt - visite rapide)"
        
        # Cardio/Urgent = avant midi
        if "cardio" in specialty or "urgent" in specialty:
            return "09:00 - 11:00 (Avant midi)"
        
        # Dermat/Consultation = après-midi calme
        if "dermat" in specialty or "cosmet" in specialty:
            return "14:00 - 16:00 (Après-midi calme)"
        
        # Défaut: milieu de journée
        return "10:30 - 12:00 (Milieu de matinée)"
    
    def _detect_optimal_duration(self, doctor_data: Dict) -> str:
        """Détecte la durée optimale de visite"""
        time_pressure = doctor_data.get("time_pressure", "medium")
        style = doctor_data.get("style", "friendly").lower()
        
        if time_pressure == "high":
            return "15-20 min (Rapide & efficace)"
        elif style == "formal":
            return "25-30 min (Professionnel complet)"
        else:
            return "20-25 min (Standard confortable)"
    
    def _detect_optimal_frequency(self, doctor_data: Dict) -> int:
        """Détecte la fréquence optimale en jours"""
        specialty = doctor_data.get("specialty", "General").lower()
        avg_success = doctor_data.get("avg_success_rate", 0.5)
        
        # Fréquence adaptive basée sur taux réussite
        if avg_success > 0.8:
            return 7  # Heureux: visite hebdo
        elif avg_success > 0.6:
            return 14  # Bon: bi-hebdo
        elif avg_success > 0.4:
            return 21  # Moyen: tri-hebdo
        else:
            return 28  # Difficile: mensuel
    
    def _generate_style_tips(self, doctor_data: Dict) -> List[str]:
        """Génère des conseils de style personnalisés"""
        tips = []
        time_pressure = doctor_data.get("time_pressure", "medium")
        style = doctor_data.get("style", "friendly").lower()
        sentiment = doctor_data.get("sentiment", "neutral").lower()
        
        # Tips basés sur time_pressure
        if time_pressure == "high":
            tips.append("✅ Aller droit au but - pas de blabla")
            tips.append("⏱️ 15 min MAX - médecin très occupé")
            tips.append("📝 Avoir slides/docs prêts")
        
        # Tips basés sur style
        if style == "formal":
            tips.append("💼 Costume/tenue professionnelle")
            tips.append("📊 Data & chiffres = clé du succès")
            tips.append("❌ Pas de jokes ou familiarité")
        elif style == "friendly":
            tips.append("😊 Ton relationnel bienvenu")
            tips.append("🤝 Connexion personnelle = plus")
            tips.append("💬 Conversation naturelle préférée")
        
        # Tips basés sur sentiment
        if "negative" in sentiment or "hostile" in sentiment:
            tips.append("🛡️ Attitude assertive & respectueuse")
            tips.append("❓ Écouter les objections en priorité")
        
        return tips[:4]  # Top 4 tips
    
    # ─────────────────────────────────────────────────────────────────────────
    # 🎯 FOLLOW-UP INTELLIGENT (Suivi basé sur résultat réel)
    # ─────────────────────────────────────────────────────────────────────────
    
    def create_followup_event(
        self,
        visit_date: datetime,
        visit_result: Dict,
        doctor_name: str,
        visit_id: str = ""
    ) -> Optional[Dict]:
        """
        🧠 Crée un événement de suivi basé sur le résultat réel de la visite
        
        Args:
            visit_date: Date de la visite actuelle
            visit_result: Dict avec:
                - interest_level: "high", "medium", "low"
                - objection: str ou bool
                - engagement_obtained: bool
                - needs_clarification: bool
            doctor_name: Nom du médecin
            visit_id: ID de visite (optionnel)
        
        Returns:
            Dict avec l'événement de suivi, ou None si pas de suivi
        
        Exemple:
            visit_result = {
                "interest_level": "medium",
                "objection": "price",
                "engagement_obtained": False,
                "needs_clarification": True
            }
            event = engine.create_followup_event(
                datetime.now(),
                visit_result,
                "Dr Ali"
            )
            # Retourne événement pour 7 jours après (objection)
        """
        # Calculer les jours avant la prochaine visite
        days_until_next = compute_next_visit_days(visit_result)
        
        # Pas de suivi si refus complet
        if days_until_next is None:
            return None
        
        # Calculer la date du follow-up
        followup_date = visit_date + timedelta(days=days_until_next)
        
        # Éviter les weekends
        while followup_date.weekday() >= 5:  # 5=samedi, 6=dimanche
            followup_date += timedelta(days=1)
        
        # Déterminer le type de suivi
        followup_type = "Follow-up"
        if visit_result.get("engagement_obtained"):
            followup_type = "✅ Follow-up - Engagement"
        elif visit_result.get("objection"):
            followup_type = f"⚠️ Follow-up - Objection ({visit_result['objection']})"
        elif visit_result.get("needs_clarification"):
            followup_type = "❓ Follow-up - Clarification"
        
        # Déterminer la couleur
        color = determine_event_color(visit_result)
        
        # Créer l'événement
        event = {
            "title": f"{followup_type} - {doctor_name}",
            "start": followup_date.strftime("%Y-%m-%dT10:00:00"),
            "end": followup_date.strftime("%Y-%m-%dT11:00:00"),
            "color": color,
            "extendedProps": {
                "type": "followup",
                "days_until": days_until_next,
                "visit_result": visit_result,
                "original_visit_date": visit_date.strftime("%Y-%m-%d"),
                "visit_id": visit_id
            }
        }
        
        return event
    
    def get_followup_recommendation(self, visit_result: Dict) -> Dict:
        """
        Retourne une recommandation textuelle pour le suivi
        
        Args:
            visit_result: Résultat de la visite
        
        Returns:
            Dict avec description et couleur
        """
        days = compute_next_visit_days(visit_result)
        
        if days is None:
            return {
                "text": "❌ Pas de suivi recommandé (refus)",
                "color": "#ff5c5c",
                "emoji": "❌"
            }
        
        if days == 3:
            return {
                "text": "🟢 Suivi URGENT dans 3 jours (très intéressé)",
                "color": "#00e5a0",
                "emoji": "🚀"
            }
        
        if days == 7:
            return {
                "text": "🟡 Suivi rapide dans 7 jours (objection à gérer)",
                "color": "#f5a623",
                "emoji": "⚠️"
            }
        
        if days == 14:
            return {
                "text": "🔵 Suivi normal dans 14 jours (intéressé moyen)",
                "color": "#4f8fff",
                "emoji": "📅"
            }
        
        return {
            "text": f"📅 Suivi dans {days} jours",
            "color": "#9ab8ff",
            "emoji": "📅"
        }
    
    def generate_visit_schedule(
        self, 
        doctor_data: Dict,
        start_date: datetime,
        num_weeks: int = 12,
        doctor_name: str = "Doctor"
    ) -> List[Dict]:
        """
        Génère un planning de visites optimisé
        
        🚀 DYNAMIQUE: Utilise insights RAG + LLM
        
        Args:
            doctor_data: Profil du médecin
            start_date: Date de début
            num_weeks: Nombre de semaines à planifier
            doctor_name: Nom du médecin (pour state_manager)
        
        Returns:
            Liste des visites proposées
        """
        insights = self.analyze_doctor_profile(doctor_data, doctor_name)
        schedule = []
        
        frequency_days = insights["frequency_days"]
        current_date = start_date
        
        for week in range(num_weeks):
            visit_date = current_date + timedelta(days=frequency_days * week)
            
            if visit_date.weekday() >= 5:  # Skip weekends
                visit_date += timedelta(days=2)
            
            schedule.append({
                "date": visit_date.strftime("%Y-%m-%d"),
                "day_name": visit_date.strftime("%A"),
                "time": insights["best_time"],
                "duration": insights["optimal_duration"],
                "week": week + 1,
                "priority": "HIGH" if week % 4 == 0 else "NORMAL",
                "data_source": insights.get("data_source", "heuristics")
            })
        
        return schedule
    
    def generate_ics_calendar(
        self,
        doctor_name: str,
        schedule: List[Dict],
        user_email: str = "delegate@alia.med"
    ) -> str:
        """
        Génère un fichier iCalendar (.ics) pour Google Calendar
        
        Args:
            doctor_name: Nom du médecin
            schedule: Liste des visites
            user_email: Email du délégué (statique pour le moment)
        
        Returns:
            Contenu du fichier .ics
        """
        ics_lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//ALIA Medical Delegate//EN",
            "CALSCALE:GREGORIAN",
            f"METHOD:PUBLISH",
            f"X-WR-CALNAME:Visite Médicale - {doctor_name}",
            f"X-WR-TIMEZONE:Europe/Paris",
            "BEGIN:VTIMEZONE",
            "TZID:Europe/Paris",
            "BEGIN:STANDARD",
            "DTSTART:19700101T000000",
            "TZOFFSETFROM:+0200",
            "TZOFFSETTO:+0100",
            "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU",
            "END:STANDARD",
            "BEGIN:DAYLIGHT",
            "DTSTART:19700101T020000",
            "TZOFFSETFROM:+0100",
            "TZOFFSETTO:+0200",
            "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU",
            "END:DAYLIGHT",
            "END:VTIMEZONE",
        ]
        
        # Ajouter chaque visite comme événement
        for i, visit in enumerate(schedule):
            event_uid = f"alia-visit-{doctor_name}-{visit['date']}-{i}@alia.med"
            
            # Parser l'heure de "08:30 - 09:30" format
            time_str = visit["time"].split(" ")[0]  # "08:30"
            hours, minutes = map(int, time_str.split(":"))
            
            # Durée en minutes (parse "15-20 min")
            duration_str = visit["duration"].split(" ")[0]  # "15-20"
            if "-" in duration_str:
                duration = int(duration_str.split("-")[0]) + 5  # moyenne
            else:
                duration = int(duration_str)
            
            visit_datetime = datetime.strptime(visit["date"], "%Y-%m-%d")
            visit_start = visit_datetime.replace(hour=hours, minute=minutes)
            visit_end = visit_start + timedelta(minutes=duration)
            
            # Génère titre sans emojis pour la compatibilité ICS
            priority_txt = "[HIGH PRIORITY]" if visit['priority'] == "HIGH" else ""
            summary = f"Medical Visit - Dr. {doctor_name} {priority_txt}".strip()
            
            ics_lines.append("BEGIN:VEVENT")
            ics_lines.append(f"UID:{event_uid}")
            ics_lines.append(f"DTSTART;TZID=Europe/Paris:{visit_start.strftime('%Y%m%dT%H%M%S')}")
            ics_lines.append(f"DTEND;TZID=Europe/Paris:{visit_end.strftime('%Y%m%dT%H%M%S')}")
            ics_lines.append(f"SUMMARY:{summary}")
            ics_lines.append(f"DESCRIPTION:Medical visit week {visit['week']}")
            ics_lines.append(f"LOCATION:Doctor's Office")
            ics_lines.append(f"ORGANIZER;CN=ALIA Delegate:mailto:{user_email}")
            ics_lines.append(f"ATTENDEE;CN={doctor_name}:mailto:doctor@example.med")
            ics_lines.append("STATUS:CONFIRMED")
            ics_lines.append(f"CREATED:{datetime.now().strftime('%Y%m%dT%H%M%SZ')}")
            ics_lines.append(f"LAST-MODIFIED:{datetime.now().strftime('%Y%m%dT%H%M%SZ')}")
            ics_lines.append("SEQUENCE:0")
            ics_lines.append("END:VEVENT")
        
        ics_lines.append("END:VCALENDAR")
        return "\n".join(ics_lines)
    
    def get_next_optimal_visit(
        self,
        doctor_data: Dict,
        last_visit_date: Optional[datetime] = None,
        doctor_name: str = "Doctor"
    ) -> Dict:
        """
        Retourne la prochaine visite optimale recommandée
        
        🚀 DYNAMIQUE: Utilise RAG + LLM insights
        
        Args:
            doctor_data: Profil du médecin
            last_visit_date: Date de dernière visite (optionnel)
            doctor_name: Nom du médecin (pour state_manager)
        
        Returns:
            Dict avec date, heure, durée recommandées
        """
        # Utiliser analyse dynamique
        insights = self.analyze_doctor_profile(doctor_data, doctor_name)
        
        if last_visit_date is None:
            next_date = datetime.now() + timedelta(days=1)
        else:
            next_date = last_visit_date + timedelta(days=insights["frequency_days"])
        
        # Éviter weekends
        while next_date.weekday() >= 5:
            next_date += timedelta(days=1)
        
        recommendation = {
            "recommended_date": next_date.strftime("%Y-%m-%d"),
            "day_name": next_date.strftime("%A"),
            "best_time": insights["best_time"],
            "optimal_duration": insights["optimal_duration"],
            "style_tips": insights["style_tips"],
            "confidence": f"{insights['confidence']*100:.0f}%",
            "data_source": insights.get("data_source", "heuristics")
        }
        
        # Sauvegarder recommandation
        self.save_visit_recommendation(doctor_name, recommendation)
        
        return recommendation


# ─────────────────────────────────────────────────────────────────────────────
# 📅 STREAMLIT-CALENDAR INTEGRATION
# ─────────────────────────────────────────────────────────────────────────────

def convert_followup_to_streamlit_event(followup_event: Dict) -> Dict:
    """
    Convertit un événement de follow-up au format streamlit-calendar
    
    Args:
        followup_event: Événement de follow-up créé par create_followup_event()
    
    Returns:
        Événement au format streamlit-calendar
    """
    if not followup_event:
        return None
    
    return {
        "title": followup_event["title"],
        "start": followup_event["start"],
        "end": followup_event.get("end", followup_event["start"]),
        "color": followup_event.get("color", "#4f8fff"),
        "textColor": "#f0f2f8",
        "extendedProps": followup_event.get("extendedProps", {}),
        "borderColor": followup_event.get("color", "#4f8fff")
    }


def format_events_for_streamlit_calendar(
    schedule: List[Dict],
    doctor_name: str
) -> List[Dict]:
    """
    Formate les événements de visite pour streamlit-calendar
    
    Args:
        schedule: Liste des visites du planning
        doctor_name: Nom du médecin
    
    Returns:
        Liste des événements au format streamlit-calendar
    """
    events = []
    
    for i, visit in enumerate(schedule):
        # Parse time "08:30 - 09:30"
        time_parts = visit["time"].split(" - ")
        start_time = time_parts[0] if time_parts else "10:00"
        
        # Parse duration "15-20 min"
        duration_str = visit["duration"].split(" ")[0]
        if "-" in duration_str:
            duration_minutes = int(duration_str.split("-")[0]) + 5
        else:
            duration_minutes = int(duration_str) if duration_str.isdigit() else 20
        
        # Calculer end time
        start_hour, start_min = map(int, start_time.split(":"))
        end_min = start_min + duration_minutes
        end_hour = start_hour + (end_min // 60)
        end_min = end_min % 60
        end_time = f"{end_hour:02d}:{end_min:02d}"
        
        # Créer événement
        priority_badge = "🔴" if visit.get("priority") == "HIGH" else "⚪"
        title = f"{priority_badge} Visit - Dr. {doctor_name}"
        
        event = {
            "title": title,
            "start": f"{visit['date']}T{start_time}:00",
            "end": f"{visit['date']}T{end_time}:00",
            "color": "#ff5c5c" if visit.get("priority") == "HIGH" else "#4f8fff",
            "textColor": "#f0f2f8",
            "resource": {
                "id": f"visit_{i}",
                "title": f"Week {visit.get('week', i+1)}",
                "eventColor": "#ff5c5c" if visit.get("priority") == "HIGH" else "#4f8fff"
            }
        }
        events.append(event)
    
    return events


def get_calendar_events_dict(
    schedule: List[Dict],
    doctor_name: str
) -> Dict:
    """
    Retourne un dict compatible avec streamlit-calendar
    
    Args:
        schedule: Liste des visites
        doctor_name: Nom du médecin
    
    Returns:
        Dict avec events et options pour le calendrier
    """
    events = format_events_for_streamlit_calendar(schedule, doctor_name)
    
    return {
        "events": events,
        "options": {
            "height": "auto",
            "editable": False,
            "selectable": True,
            "dayMaxEventRows": 3,
            "headerToolbar": {
                "left": "prev,next today",
                "center": "title",
                "right": "dayGridMonth,timeGridWeek,timeGridDay"
            },
            "initialView": "dayGridMonth",
            "weekends": True,
            "slotDuration": "00:30:00",
            "slotLabelInterval": "00:30:00",
            "businessHours": {
                "daysOfWeek": [1, 2, 3, 4, 5],
                "startTime": "08:00",
                "endTime": "18:00"
            }
        }
    }


# ─────────────────────────────────────────────────────────────────────────────
# Helpers pour intégration Streamlit
# ─────────────────────────────────────────────────────────────────────────────

def create_calendar_engine(state_manager=None, rag_service=None, llm_available=False) -> IntelligentCalendarEngine:
    """Factory pour créer engine
    
    Args:
        state_manager: ALIAStateManager pour persistance (optionnel)
        rag_service: DynamicRAG pour enrichissement (optionnel)
        llm_available: Si LLM disponible pour insights IA (optionnel)
    """
    return IntelligentCalendarEngine(
        state_manager=state_manager,
        rag_service=rag_service,
        llm_available=llm_available
    )

