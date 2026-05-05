"""
🧠 CALENDRIER INTELLIGENT — Page Streamlit Dédiée
Vue complète du planning de visite avec IA
Planification, rappels, export Google Calendar
✅ DYNAMIQUE: Récupère données de BO2_reel2.py
"""

import streamlit as st
import sys
import os
import json
import requests
from datetime import datetime, timedelta
from pathlib import Path

# ── Import streamlit-calendar ──────────────────────────────────────────────────
try:
    from streamlit_calendar import calendar as st_calendar
    CALENDAR_AVAILABLE = True
except ImportError:
    CALENDAR_AVAILABLE = False

# ── Backend path ──────────────────────────────────────────────────────────────
backend_path = str(Path(__file__).parents[2] / "ai_backend")
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)

try:
    from rag.bo2.calendar_engine import IntelligentCalendarEngine, get_calendar_events_dict
    from rag.bo2.state_manager import ALIAStateManager
except Exception as e:
    print(f"⚠️ Import backend: {e}")
    IntelligentCalendarEngine = None
    ALIAStateManager = None
    get_calendar_events_dict = None

# ══════════════════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="🧠 Calendrier Intelligent",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
body { background: #080a10; color: #f0f2f8; font-family: 'Geist', sans-serif; }
.cal-header { 
    background: linear-gradient(135deg, #00e5a0, #4f8fff);
    padding: 24px;
    border-radius: 12px;
    color: white;
    margin-bottom: 24px;
}
.cal-header h1 { margin: 0; font-size: 28px; }
.cal-header p { margin: 4px 0 0 0; opacity: 0.9; font-size: 14px; }

.doctor-card {
    background: #0d1018;
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 8px;
    padding: 16px;
    margin-bottom: 16px;
}
.doctor-name {
    font-size: 18px;
    font-weight: 600;
    color: #00e5a0;
    margin-bottom: 8px;
}
.doctor-info {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    font-size: 12px;
    color: #5a6070;
}

.visit-item {
    background: #0a0c14;
    border-left: 3px solid #4f8fff;
    padding: 12px;
    margin-bottom: 8px;
    border-radius: 4px;
}
.visit-week { color: #00e5a0; font-weight: 600; }
.visit-date { color: #9ab8ff; }
.visit-priority { float: right; }

.tip-box {
    background: rgba(79, 143, 255, 0.1);
    border: 1px solid rgba(79, 143, 255, 0.2);
    border-radius: 8px;
    padding: 12px;
    margin-bottom: 8px;
    font-size: 13px;
}
.tip-icon { margin-right: 8px; }

.stats-box {
    background: #0d1018;
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 8px;
    padding: 16px;
    text-align: center;
}
.stats-number { font-size: 28px; font-weight: 600; color: #00e5a0; }
.stats-label { font-size: 12px; color: #5a6070; margin-top: 4px; }

.export-btn { width: 100%; }
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# SESSION STATE — Synchronisé avec BO2_reel2.py
# ══════════════════════════════════════════════════════════════════════════════
if "calendar_engine" not in st.session_state:
    try:
        state_manager = ALIAStateManager() if ALIAStateManager else None
        st.session_state.calendar_engine = IntelligentCalendarEngine(
            state_manager=state_manager,
            llm_available=True
        ) if IntelligentCalendarEngine else None
    except Exception as e:
        print(f"⚠️ Init calendar_engine: {e}")
        st.session_state.calendar_engine = None

# Récupère profil de BO2 si dispo
if "profile" not in st.session_state:
    st.session_state.profile = {}

if "doctor_name" not in st.session_state:
    st.session_state.doctor_name = "Visiteur"

# Données affichées (profil + prévisualisation)
doctor_profile = st.session_state.profile if st.session_state.profile else {
    "specialty": "Unknown",
    "time_pressure": "medium",
    "style": "friendly",
    "sentiment_score": 0,
}

# ══════════════════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="cal-header">
    <h1>🧠 Calendrier Intelligent — Planning de Visites</h1>
    <p>IA-powered scheduling optimisé pour chaque médecin · Export Google Calendar</p>
</div>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR — CONFIGURATION MÉDECIN
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.header("⚙️ Configuration")
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Version", "1.0 BO2")
    with col2:
        st.metric("Status", "🟢 Actif")
    
    st.divider()
    
    st.subheader("👨‍⚕️ Profil Médecin")
    
    # 🔄 Données dynamiques de BO2
    doctor_name = st.session_state.doctor_name
    st.text_input(
        "Nom du médecin",
        value=doctor_name,
        disabled=True,
        help="Vient de BO2_reel2.py"
    )
    
    # Source données
    if st.session_state.profile:
        st.success("✅ Données de BO2 détectées")
        
        # Affiche profil détecté
        col_a, col_b = st.columns(2)
        with col_a:
            specialty = st.session_state.profile.get("specialty", "Unknown")
            st.text_input("Spécialité détectée", value=specialty, disabled=True)
        with col_b:
            style = st.session_state.profile.get("style", "Unknown")
            st.text_input("Style détecté", value=style, disabled=True)
        
        col_c, col_d = st.columns(2)
        with col_c:
            time_pressure = st.session_state.profile.get("time_pressure", "medium")
            st.text_input("Urgence détectée", value=time_pressure, disabled=True)
        with col_d:
            sentiment = st.session_state.profile.get("sentiment_score", 0)
            sentiment_label = "😊 Positif" if sentiment > 0.2 else "😟 Négatif" if sentiment < -0.2 else "😐 Neutre"
            st.text_input("Sentiment", value=sentiment_label, disabled=True)
    else:
        st.info("ℹ️ Démarrez une simulation dans BO2 pour voir les données détectées")
        
        # Simulation manuelle si pas de données
        st.divider()
        st.caption("Ou prévisualisez avec des données statiques:")
        
        specialty = st.selectbox(
            "Spécialité (prévisualisation)",
            ["Cardiology", "Dermatology", "General", "Orthopedic", "Pediatrics"],
            key="dr_specialty"
        )
        
        time_pressure = st.select_slider(
            "Pression temps (prévisualisation)",
            options=["low", "medium", "high"],
            value="medium",
            key="dr_pressure"
        )
        
        style = st.selectbox(
            "Style (prévisualisation)",
            ["formal", "friendly", "direct"],
            index=1,
            key="dr_style"
        )
        
        # Construct preview data
        doctor_profile = {
            "specialty": specialty,
            "time_pressure": time_pressure,
            "style": style,
            "sentiment_score": 0,
        }

# ══════════════════════════════════════════════════════════════════════════════
# UTILS — Visites MongoDB
# ══════════════════════════════════════════════════════════════════════════════

def fetch_visits_from_mongo():
    """Récupère les visites sauvegardées dans MongoDB"""
    try:
        response = requests.get("http://localhost:5000/api/bo2-visits/all", timeout=5)
        if response.status_code == 200:
            return response.json()
        else:
            return []
    except:
        return []


def parse_iso_date(date_str):
    """Parse les dates ISO8601 avec ou sans 'Z' (UTC)"""
    if not date_str:
        return None
    try:
        # Remplace 'Z' par '+00:00' pour fromisoformat()
        date_str = str(date_str).replace('Z', '+00:00')
        dt = datetime.fromisoformat(date_str)
        # Retourne en timezone-aware ou naive selon le besoin
        return dt.replace(tzinfo=None) if dt.tzinfo else dt
    except Exception as e:
        return None


def create_calendar_events_from_mongo():
    """
    Récupère les visites MongoDB et crée les événements calendrier
    ✅ Chaque visite = 2 événements : visite + follow-up intelligent
    """
    events = []
    visits = fetch_visits_from_mongo()
    
    if not visits:
        return events
    
    for v in visits:
        # EVENT VISITE
        events.append({
            "title": f"Visit - {v['doctorName']}",
            "start": v["date"],
            "color": "red"
        })

        # ✅ EVENT FOLLOW-UP (+3 jours)
        visit_date = parse_iso_date(v["date"])
        
        if not visit_date:
            continue
        
        next_date = visit_date + timedelta(days=3)

        events.append({
            "title": f"Follow-up - {v['doctorName']}",
            "start": next_date.isoformat(),
            "color": "green"
        })
    
    return events


# ══════════════════════════════════════════════════════════════════════════════
# MAIN CONTENT
# ══════════════════════════════════════════════════════════════════════════════

if not st.session_state.calendar_engine:
    st.error("❌ Calendrier Engine non disponible. Vérifiez les imports.")
    st.stop()

engine = st.session_state.calendar_engine
doctor_name = st.session_state.doctor_name
doctor = doctor_profile.copy()
doctor["name"] = doctor_name

# 1. PROFIL MÉDECIN & INSIGHTS
col1, col2, col3 = st.columns(3)

with col1:
    st.markdown(f"""
    <div class="doctor-card">
        <div class="doctor-name">👨‍⚕️ {doctor['name']}</div>
        <div class="doctor-info">
            <span><strong>Spécialité:</strong></span>
            <span>{doctor.get('specialty', 'Unknown')}</span>
            <span><strong>Style:</strong></span>
            <span>{doctor.get('style', 'Unknown').capitalize()}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    try:
        insights = engine.analyze_doctor_profile(doctor, doctor_name)
        st.markdown(f"""
        <div class="stats-box">
            <div class="stats-number">{insights['frequency_days']}</div>
            <div class="stats-label">Jours entre visites</div>
        </div>
        """, unsafe_allow_html=True)
    except Exception as e:
        st.warning(f"Erreur analyse: {e}")

with col3:
    try:
        confidence = int(insights.get('confidence', 0) * 100)
        st.markdown(f"""
        <div class="stats-box">
            <div class="stats-number">{confidence}%</div>
            <div class="stats-label">Confiance IA</div>
        </div>
        """, unsafe_allow_html=True)
    except Exception as e:
        st.warning(f"Erreur confiance: {e}")

# 2. RECOMMANDATIONS IA
st.subheader("💡 Recommandations IA")

try:
    insights = engine.analyze_doctor_profile(doctor, doctor_name)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**📍 Meilleur moment pour visite:**")
        st.info(insights.get("best_time", "À déterminer"))
        
        st.markdown("**⏱️ Durée optimale:**")
        st.info(insights.get("optimal_duration", "À déterminer"))

    with col2:
        st.markdown("**💼 Conseils de style:**")
        tips = insights.get("style_tips", [])
        if tips:
            for tip in tips:
                st.markdown(f"""
                <div class="tip-box">
                    <span class="tip-icon">{tip.split()[0] if tip else '💡'}</span>
                    {tip}
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("Pas de conseils pour le moment")

except Exception as e:
    st.error(f"Erreur recommendations: {e}")

# 3. PROCHAINE VISITE
st.subheader("📅 Prochaine Visite Recommandée")

try:
    next_visit = engine.get_next_optimal_visit(doctor, doctor_name=doctor_name)

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("📍 Date", next_visit.get("recommended_date", "—"))

    with col2:
        st.metric("📌 Jour", next_visit.get("day_name", "—")[:3])

    with col3:
        best_time = next_visit.get("best_time", "—")
        time_short = best_time.split(" ")[0] if best_time != "—" else "—"
        st.metric("⏰ Horaire", time_short)

    with col4:
        st.metric("✅ Confiance", next_visit.get("confidence", "—"))

except Exception as e:
    st.error(f"Erreur prochaine visite: {e}")

# 4. PLANNING 12 SEMAINES & CALENDRIER VISUEL
st.subheader("📅 Calendrier Interactif & Planning")

try:
    schedule = engine.generate_visit_schedule(doctor, datetime.now(), num_weeks=12, doctor_name=doctor_name)

    # Onglets: Calendrier vs Tableau vs Visites Réelles
    tab_calendar, tab_list, tab_history = st.tabs(["📅 Calendrier Visuel", "📋 Vue Tableau", "🏥 Visites Réelles"])

    with tab_calendar:
        if CALENDAR_AVAILABLE and get_calendar_events_dict:
            try:
                # ═════ STREAMLIT-CALENDAR RÉEL ═════
                st.markdown("**🧠 Calendrier Intelligent Interactive**")
                
                calendar_data = get_calendar_events_dict(schedule, doctor_name)
                
                # ✅ FUSIONNER les visites MongoDB + follow-ups
                mongo_events = create_calendar_events_from_mongo()
                calendar_data["events"].extend(mongo_events)
                
                mode = st_calendar(
                    events=calendar_data["events"],
                    options=calendar_data["options"],
                    custom_css="""
                        .fc {
                            font-family: 'Geist', sans-serif !important;
                            background-color: #0a0c14 !important;
                            color: #f0f2f8 !important;
                        }
                        .fc .fc-button-primary {
                            background-color: #4f8fff !important;
                            border-color: #4f8fff !important;
                        }
                        .fc .fc-button-primary:hover {
                            background-color: #3d6fcc !important;
                        }
                        .fc .fc-button-primary.fc-button-active {
                            background-color: #00e5a0 !important;
                            border-color: #00e5a0 !important;
                        }
                        .fc .fc-daygrid-day {
                            background-color: #080a10 !important;
                            border-color: rgba(255,255,255,0.07) !important;
                        }
                        .fc .fc-col-header-cell {
                            background-color: #0a0c14 !important;
                            color: #4f8fff !important;
                            border-color: rgba(255,255,255,0.07) !important;
                        }
                        .fc-event {
                            border: 1px solid rgba(255,255,255,0.1) !important;
                            border-radius: 6px !important;
                            font-size: 11px !important;
                        }
                        .fc .fc-daygrid-day.fc-day-today {
                            background-color: rgba(79,143,255,0.1) !important;
                        }
                        .fc .fc-daygrid-day-number {
                            color: #9ab8ff !important;
                        }
                        .fc .fc-timegrid-slot {
                            height: 2em;
                        }
                        .fc .fc-col-header-cell {
                            font-weight: 600;
                        }
                    """
                )
                st.caption("💡 Cliquez sur les événements pour plus de détails · Utilisez les boutons de navigation")
            except Exception as e:
                st.warning(f"⚠️ Erreur calendrier: {e}")
                # Fallback: afficher tableau
                st.info("📌 Affichage en mode tableau")
                col1, col2 = st.columns([3, 1])
                with col1:
                    for visit in schedule[:12]:
                        priority_icon = "🔴" if visit.get("priority") == "HIGH" else "⚪"
                        st.markdown(f"""
                        <div class="visit-item">
                            <span class="visit-week">S{visit['week']:02d}</span>
                            <span class="visit-date">{visit['date']} ({visit['day_name'][:3]})</span>
                            <span class="visit-priority">{priority_icon}</span>
                            <br><small>⏰ {visit.get('time', '—')} · ⏱️ {visit.get('duration', '—')}</small>
                        </div>
                        """, unsafe_allow_html=True)
                with col2:
                    st.markdown("""
                    <div style="padding: 8px; background: rgba(255,255,255,0.02); border-radius: 6px; text-align: center;">
                        <strong>Légende</strong><br>
                        🔴 Haute priorité<br>
                        ⚪ Normale
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.info("📌 Tableau de planning (streamlit-calendar non disponible)")
            col1, col2 = st.columns([3, 1])
            with col1:
                for visit in schedule[:12]:
                    priority_icon = "🔴" if visit.get("priority") == "HIGH" else "⚪"
                    st.markdown(f"""
                    <div class="visit-item">
                        <span class="visit-week">S{visit['week']:02d}</span>
                        <span class="visit-date">{visit['date']} ({visit['day_name'][:3]})</span>
                        <span class="visit-priority">{priority_icon}</span>
                        <br><small>⏰ {visit.get('time', '—')} · ⏱️ {visit.get('duration', '—')}</small>
                    </div>
                    """, unsafe_allow_html=True)
            with col2:
                st.markdown("""
                <div style="padding: 8px; background: rgba(255,255,255,0.02); border-radius: 6px; text-align: center;">
                    <strong>Légende</strong><br>
                    🔴 Haute priorité<br>
                    ⚪ Normale
                </div>
                """, unsafe_allow_html=True)

    with tab_list:
        st.markdown("**📋 Liste complète des visites programmées**")
        
        # Affichage dataframe
        schedule_data = []
        for v in schedule[:12]:
            icon = "🔴" if v["priority"] == "HIGH" else "⚪"
            schedule_data.append({
                "Sem": f"S{v['week']:02d}",
                "Date": v["date"],
                "Jour": v["day_name"],
                "Horaire": v["time"].split(" ")[0],
                "Durée": v["duration"],
                "Priorité": icon
            })
        
        st.dataframe(
            schedule_data,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Sem": st.column_config.TextColumn("Semaine", width="small"),
                "Date": st.column_config.TextColumn("Date", width="medium"),
                "Jour": st.column_config.TextColumn("Jour", width="small"),
                "Horaire": st.column_config.TextColumn("Horaire", width="small"),
                "Durée": st.column_config.TextColumn("Durée", width="small"),
                "Priorité": st.column_config.TextColumn("", width="small"),
            }
        )

    # ✨ NOUVEAU : Onglet Visites Réelles depuis MongoDB
    with tab_history:
        st.markdown("**🏥 Historique des Visites Réelles + Follow-ups Intelligents**")
        
        visits = fetch_visits_from_mongo()
        
        if visits:
            st.success(f"✅ {len(visits)} visite(s) trouvée(s) dans MongoDB")
            
            for i, v in enumerate(visits, 1):
                try:
                    visit_date = parse_iso_date(v.get("date", ""))
                    
                    if not visit_date:
                        continue
                    
                    priority = v.get("priority", "MEDIUM")
                    
                    # Calcul du follow-up intelligent
                    if priority == "HIGH":
                        follow_up_days = 3
                        follow_up_emoji = "🟢"
                        color_class = "color_green"
                    elif priority == "MEDIUM":
                        follow_up_days = 7
                        follow_up_emoji = "🔵"
                        color_class = "color_blue"
                    else:
                        follow_up_days = 14
                        follow_up_emoji = "⚪"
                        color_class = "color_gray"
                    
                    follow_up_date = visit_date + timedelta(days=follow_up_days)
                    
                    # Affichage carte visite
                    st.markdown(f"""
                    <div class="doctor-card">
                        <div class="doctor-name">#{i} · {v.get('doctorName', 'Unknown')}</div>
                        <div class="doctor-info">
                            <span><strong>Spécialité:</strong></span>
                            <span>{v.get('specialty', 'N/A')}</span>
                            <span><strong>Priorité:</strong></span>
                            <span>{priority}</span>
                        </div>
                        <div style="margin-top: 12px; padding-top: 12px; border-top: 1px solid rgba(255,255,255,0.1);">
                            <div style="margin-bottom: 8px;">
                                <strong>🏥 Visite:</strong> {visit_date.strftime('%d/%m/%Y à %H:%M')}
                            </div>
                            <div>
                                <strong>{follow_up_emoji} Follow-up:</strong> {follow_up_date.strftime('%d/%m/%Y')} 
                                <span style="color: #00e5a0; font-weight: 600;">+{follow_up_days} jours</span>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                except Exception as e:
                    st.warning(f"Erreur affichage visite: {e}")
                    continue
        else:
            st.info("📭 Aucune visite enregistrée pour le moment")
            st.markdown("""
            💡 Les visites apparaîtront ici après avoir complété une simulation dans BO2_reel2.py
            """)

except Exception as e:
    st.error(f"Erreur planning: {e}")

# 5. EXPORT GOOGLE CALENDAR
st.subheader("📥 Export Google Calendar")

try:
    ics_content = engine.generate_ics_calendar(doctor_name, schedule)
    
    col1, col2 = st.columns(2)

    with col1:
        st.download_button(
            label="⬇️ Télécharger Planning (.ics)",
            data=ics_content,
            file_name=f"visits_{doctor_name.replace(' ','_')}_{datetime.now().strftime('%Y%m%d')}.ics",
            mime="text/calendar",
            use_container_width=True
        )

    with col2:
        st.info("""
        **📌 Comment importer?**
        1. Télécharger le fichier .ics
        2. Ouvrir Google Calendar
        3. Paramètres → Importer & Exporter
        4. Sélectionner le fichier
        5. ✅ Prêt!
        """)

except Exception as e:
    st.error(f"Erreur export: {e}")

# 6. EXPORT JSON
st.subheader("📊 Export Données")

try:
    schedule_json = json.dumps(schedule, indent=2, ensure_ascii=False, default=str)

    st.download_button(
        label="⬇️ Planning JSON",
        data=schedule_json,
        file_name=f"schedule_{doctor_name.replace(' ','_')}_{datetime.now().strftime('%Y%m%d')}.json",
        mime="application/json",
        use_container_width=True
    )

except Exception as e:
    st.error(f"Erreur JSON: {e}")

# 7. STATISTIQUES
st.subheader("📈 Statistiques")

try:
    stat_col1, stat_col2, stat_col3, stat_col4 = st.columns(4)

    with stat_col1:
        st.metric("Total visites prévues", len(schedule))

    with stat_col2:
        high_priority = len([v for v in schedule if v.get("priority") == "HIGH"])
        st.metric("Haute priorité", high_priority)

    with stat_col3:
        freq = insights.get("frequency_days", "?")
        st.metric("Récurrence", f"Tous {freq} jours")

    with stat_col4:
        data_source = insights.get("data_source", "unknown")
        st.metric("Source données", data_source.capitalize())

except Exception as e:
    st.error(f"Erreur stats: {e}")

with stat_col4:
    st.metric("Période", "12 semaines")

# Footer
st.divider()
st.caption("""
🧠 **Calendrier Intelligent BO2** · Powered by AVA  
Planification IA-optimisée · Suggestions de timing · Export multi-plateformes  
v1.0 · © ALIA Medical Delegate
""")
