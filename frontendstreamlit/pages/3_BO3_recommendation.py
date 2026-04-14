"""
AVATAR - Streamlit Interface
Single recommendation page with all features integrated
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import sys
import os
from datetime import datetime
import json
import re

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'ai_backend', 'rag', 'query'))
from query_bo3_medical import get_engine, export_to_csv, export_to_json, AVATAR_COLORS, SPECIALITES_MEDICALES

st.set_page_config(
    page_title="AVATAR - Clinical Assistant",
    page_icon="⚕️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    
    * {{ font-family: 'Inter', sans-serif; }}
    
    .main-header {{
        background: linear-gradient(135deg, {AVATAR_COLORS['primary']} 0%, {AVATAR_COLORS['primary_dark']} 100%);
        color: white;
        padding: 1.5rem 2rem;
        border-radius: 16px;
        margin-bottom: 2rem;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }}
    
    .main-header h1 {{ margin: 0; font-size: 1.8rem; }}
    .main-header p {{ margin: 0.5rem 0 0 0; opacity: 0.9; }}
    
    .product-card {{
        background: white;
        border-radius: 16px;
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
        transition: transform 0.2s, box-shadow 0.2s;
        border-left: 4px solid {AVATAR_COLORS['primary']};
    }}
    
    .product-card:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(0,0,0,0.1);
    }}
    
    .badge-excellent {{ background: {AVATAR_COLORS['success']}; color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }}
    .badge-good {{ background: {AVATAR_COLORS['warning']}; color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }}
    .badge-fair {{ background: {AVATAR_COLORS['danger']}; color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }}
    
    .doctor-card {{ background: {AVATAR_COLORS['bg_doctor']}; padding: 1rem; border-radius: 12px; border-left: 4px solid {AVATAR_COLORS['primary']}; margin: 0.5rem 0; }}
    .pharmacist-card {{ background: {AVATAR_COLORS['bg_pharmacist']}; padding: 1rem; border-radius: 12px; border-left: 4px solid {AVATAR_COLORS['success']}; margin: 0.5rem 0; }}
    
    .metric-card {{
        background: white;
        border-radius: 12px;
        padding: 1rem;
        text-align: center;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }}
    .metric-value {{ font-size: 1.8rem; font-weight: 700; color: {AVATAR_COLORS['primary']}; }}
    .metric-label {{ font-size: 0.75rem; color: #666; margin-top: 0.25rem; }}
    
    .xai-box {{
        background: #FEF9E7;
        padding: 0.75rem 1rem;
        border-radius: 10px;
        border-left: 4px solid {AVATAR_COLORS['warning']};
        margin: 0.75rem 0;
        font-style: italic;
        color: #333;
    }}
    
    .prescription-box {{
        background: #E8F5E9;
        padding: 1rem;
        border-radius: 12px;
        margin: 0.75rem 0;
        border-left: 4px solid {AVATAR_COLORS['success']};
        color: #1b5e20;
        font-family: monospace;
        font-size: 0.9rem;
    }}
    
    .seasonal-box {{
        background: linear-gradient(135deg, #FFE0B2 0%, #FFD54F 100%);
        padding: 1.5rem;
        border-radius: 12px;
        margin: 1.5rem 0;
        border-left: 4px solid #FF9800;
        color: #333;
    }}
    
    .script-box {{
        background: #F3E5F5;
        padding: 1rem;
        border-radius: 12px;
        margin: 0.75rem 0;
        border-left: 4px solid #9C27B0;
        color: #333;
    }}
    
    .stButton > button {{
        background-color: {AVATAR_COLORS['primary']};
        color: white;
        border-radius: 8px;
        border: none;
        padding: 0.5rem 1rem;
        font-weight: 500;
    }}
    
    .stButton > button:hover {{
        background-color: {AVATAR_COLORS['primary_dark']};
        color: white;
    }}
    
    hr {{ margin: 1.5rem 0; }}
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def load_engine():
    return get_engine()

engine = load_engine()

# Session state initialization
if 'history' not in st.session_state:
    st.session_state.history = []
if 'current_results' not in st.session_state:
    st.session_state.current_results = []
if 'compare_mode' not in st.session_state:
    st.session_state.compare_mode = False
if 'compare_selection' not in st.session_state:
    st.session_state.compare_selection = set()  # Store PRODUCT NAMES for persistence
if 'urgent_mode' not in st.session_state:
    st.session_state.urgent_mode = False
if 'preferences' not in st.session_state:
    st.session_state.preferences = {
        'role': 'Pharmacist',
        'specialty': 'All',
        'budget': 100,
        'form': 'All'
    }

# Initialize query_input if not exists
if 'query_input' not in st.session_state:
    st.session_state.query_input = ""

# ============================================================================
# HEADER
# ============================================================================

st.markdown(f"""
<div class="main-header">
    <h1>⚕️ AVATAR - Clinical Assistant</h1>
    <p>Advanced health product recommendation with 5D scoring, XAI, and sales scripts</p>
</div>
""", unsafe_allow_html=True)

# ============================================================================
# SIDEBAR
# ============================================================================

with st.sidebar:
    st.markdown("### 👤 Configuration")
    
    role = st.radio(
        "Your Role",
        ["👨‍⚕️ Doctor", "💊 Pharmacist", "📋 Medical Visitor"],
        index=1,
        key="role_selector"
    )
    role_key = "doctor" if "Doctor" in role else "pharmacist" if "Pharmacist" in role else "visitor"
    st.session_state.preferences['role'] = role
    
    if "Doctor" in role or "Visitor" in role:
        specialty = st.selectbox(
            "🎯 Medical Specialty",
            ["All"] + SPECIALITES_MEDICALES,
            key="specialty_selector"
        )
        st.session_state.preferences['specialty'] = specialty
    else:
        specialty = "All"
    
    st.markdown("---")
    st.markdown("### 🎯 Advanced Filters")
    
    col1, col2 = st.columns(2)
    with col1:
        budget = st.number_input("💰 Max Budget (TND)", min_value=0, max_value=500, value=st.session_state.preferences['budget'], step=10)
        st.session_state.preferences['budget'] = budget
    with col2:
        form_filter = st.selectbox("📦 Form", ["All", "capsule", "syrup", "cream", "gel", "spray", "solution"], key="form_select", help="Filter by product form")
        st.session_state.preferences['form'] = form_filter
    
    population_filter = st.selectbox("👥 Target Population", ["All", "Pregnant", "Child", "Senior", "Athlete", "Adult"])
    min_rating = st.select_slider("⭐ Minimum Rating", options=["All", "4★", "4.5★", "5★"], value="All")
    
    st.markdown("---")
    
    st.markdown("### ⚡ Special Modes")
    st.session_state.urgent_mode = st.toggle("🚨 Urgent Mode", help="Quick consultation - 2 recommendations only")
    st.session_state.compare_mode = st.toggle("📊 Comparison Mode", help="Select multiple products to compare")
    
    st.markdown("---")
    
    st.markdown("### 📎 Export")
    export_format = st.selectbox("Format", ["CSV", "JSON"], key="export_format_select")
    
    if st.session_state.current_results:
        # Prepare export data
        export_data = []
        for r in st.session_state.current_results:
            export_data.append({
                'Name': r['name'],
                'Score': f"{r['score']}%",
                'Brand': r.get('brand', ''),
                'Form': r.get('form', ''),
                'Price': r.get('price', ''),
                'Indications': ', '.join(r.get('indications', [])[:2])
            })
        
        if export_format == "CSV":
            import io
            csv_buffer = io.StringIO()
            pd.DataFrame(export_data).to_csv(csv_buffer, index=False, encoding='utf-8-sig')
            st.download_button(
                label="📥 Download CSV",
                data=csv_buffer.getvalue(),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True,
                key="export_csv_btn"
            )
        else:  # JSON
            import json
            st.download_button(
                label="📥 Download JSON",
                data=json.dumps(export_data, ensure_ascii=False, indent=2),
                file_name=f"avatar_recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
                use_container_width=True,
                key="export_json_btn"
            )
    else:
        st.info("No results to export yet. Run a search first.", icon="ℹ️")
    
    st.markdown("---")
    st.markdown("### 📜 Search History")
    for i, q in enumerate(st.session_state.history[-5:]):
        if st.button(f"🔁 {q[:35]}...", key=f"hist_{i}"):
            st.session_state.query_input = q
            st.rerun()

# ============================================================================
# DASHBOARD METRICS
# ============================================================================

stats = engine.get_stats()

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['total_searches']}</div>
        <div class="metric-label">Searches</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['top_symptom'].capitalize()}</div>
        <div class="metric-label">Trending Symptom</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['top_population'].capitalize()}</div>
        <div class="metric-label">Target Population</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats['season']}</div>
        <div class="metric-label">Current Season</div>
    </div>
    """, unsafe_allow_html=True)

with col5:
    top_product = stats['top_product'][:20] if stats['top_product'] != 'None' else 'N/A'
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{top_product}</div>
        <div class="metric-label">Top Product</div>
    </div>
    """, unsafe_allow_html=True)

# ============================================================================
# SEARCH AREA
# ============================================================================

st.markdown("### 💬 Describe your needs in detail")

col1, col2 = st.columns([4, 1])
with col1:
    query = st.text_area(
        "",
        value=st.session_state.query_input,
        placeholder="Example: fatigue in pregnant women, morning nausea, concentration issues, joint pain...",
        height=80,
        key="search_input"
    )
with col2:
    st.write("")
    st.write("")
    search = st.button("🔍 Search", type="primary", use_container_width=True)

# Update query_input when search is clicked
if search and query:
    st.session_state.query_input = query
    st.session_state.query_history = st.session_state.query_history + [query] if 'query_history' in st.session_state else [query]

# ============================================================================
# SEARCH AND DISPLAY RESULTS
# ============================================================================

if search and query:
    with st.spinner("🔍 Analyzing your request..."):
        filters = {
            'budget_max': budget if budget > 0 else None,
            'form': form_filter if form_filter != "All" else None,
            'population': population_filter if population_filter != "All" else None,
            'min_rating': min_rating if min_rating != "All" else None
        }
        
        results = engine.recommend(
            query, 
            role=role_key, 
            filters=filters,
            specialty=specialty if specialty != "All" else None,
            urgent_mode=st.session_state.urgent_mode
        )
        
        if results:
            st.session_state.current_results = results
            if query not in st.session_state.history:
                st.session_state.history.append(query)
            
            st.success(f"✅ {len(results)} product(s) recommended")
            
            # Show seasonal recommendations with fallback
            try:
                seasonal_info = engine.get_seasonal_recommendations()
                if seasonal_info and seasonal_info.get('recommendation'):
                    st.markdown(f"""
<div class="seasonal-box">
<h3>{seasonal_info.get('season', '')} Seasonal Tips</h3>
<p><strong>💡 {seasonal_info.get('recommendation', '')}</strong></p>
</div>
            """, unsafe_allow_html=True)
            except Exception as e:
                print(f"[WARN] Seasonal recommendations error: {e}")
            
            # Comparison mode - keep selections persistent using PRODUCT NAMES
            if st.session_state.compare_mode and len(results) >= 2:
                st.markdown("### 📊 Select products to compare")
                cols = st.columns(min(len(results), 4))
                for i, col in enumerate(cols):
                    with col:
                        product_name = results[i]['name']
                        is_selected = st.checkbox(
                            product_name[:25],
                            key=f"cmp_{product_name}",
                            value=(product_name in st.session_state.compare_selection)
                        )
                        if is_selected:
                            st.session_state.compare_selection.add(product_name)
                        elif product_name in st.session_state.compare_selection:
                            st.session_state.compare_selection.discard(product_name)
                
                if len(st.session_state.compare_selection) >= 2:
                    st.markdown("### 📋 Comparison Analysis")
                    selected_products = [p for p in results if p['name'] in st.session_state.compare_selection]
                    
                    # Find best overall and best value
                    best_overall = max(selected_products, key=lambda x: x['score'], default=None)
                    best_value = max(selected_products, key=lambda x: x.get('price', '∞'), default=None)
                    
                    col1, col2 = st.columns(2)
                    if best_overall:
                        with col1:
                            st.markdown(f"""
                            <div style="background: #E8F5E9; padding: 1rem; border-radius: 8px; border-left: 4px solid #27AE60;">
                                <strong>🏆 Best Overall Score</strong><br>
                                {best_overall['name']}<br>
                                <span style="font-size: 1.2em; color: #27AE60;">{best_overall['score']}%</span>
                            </div>
                            """, unsafe_allow_html=True)
                    if best_value:
                        with col2:
                            st.markdown(f"""
                            <div style="background: #E3F2FD; padding: 1rem; border-radius: 8px; border-left: 4px solid #0066CC;">
                                <strong>💰 Best Value</strong><br>
                                {best_value['name']}<br>
                                <span style="font-size: 1.2em; color: #0066CC;">{best_value['price']}</span>
                            </div>
                            """, unsafe_allow_html=True)
                    
                    # Comparison table
                    compare_df = pd.DataFrame([{
                        'Product': p['name'],
                        'Score': f"{p['score']}%",
                        'Price': p.get('price', 'N/A'),
                        'Form': p.get('form', 'N/A'),
                        'Indications': ', '.join(p.get('indications', [])[:2])
                    } for p in selected_products])
                    st.dataframe(compare_df, use_container_width=True)
            
            # Display products
            for i, product in enumerate(results):
                score = product['score']
                if score >= 85:
                    badge_class = "badge-excellent"
                    badge_text = "Excellent"
                elif score >= 70:
                    badge_class = "badge-good"
                    badge_text = "Good"
                else:
                    badge_class = "badge-fair"
                    badge_text = "Fair"
                
                st.markdown(f"""
                <div class="product-card">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <h3 style="margin: 0;">#{i+1} 🏷️ {product['name']}</h3>
                        <span class="{badge_class}">{badge_text} • {score}%</span>
                    </div>
                    <p style="margin: 8px 0 0 0; color: #666;">
                        🏢 {product['brand']} | 📦 {product['form']} | 💰 {product.get('price', 'N/A')}
                    </p>
                </div>
                """, unsafe_allow_html=True)
                
                # 5D Scores Plotly
                if 'dimension_scores' in product:
                    dims = ['semantic', 'target', 'symptom', 'composition', 'price']
                    labels = ['Semantic', 'Population', 'Symptom', 'Composition', 'Price']
                    values = [product['dimension_scores'].get(d, 0) for d in dims]
                    
                    fig = go.Figure(data=go.Bar(
                        x=labels,
                        y=values,
                        marker_color=[AVATAR_COLORS['primary'], AVATAR_COLORS['success'], 
                                     AVATAR_COLORS['warning'], '#9B59B6', AVATAR_COLORS['danger']],
                        text=[f"{v}%" for v in values],
                        textposition='auto',
                    ))
                    fig.update_layout(
                        height=300,
                        margin=dict(l=0, r=0, t=20, b=0),
                        showlegend=False,
                        plot_bgcolor='rgba(0,0,0,0)',
                        yaxis_title="Score (%)",
                        yaxis_range=[0, 100]
                    )
                    st.plotly_chart(fig, use_container_width=True)
                
                # Content by role
                if role_key == "doctor":
                    st.markdown(f"""
                    <div class="doctor-card">
                        <strong>📋 CLINICAL INFORMATION</strong><br><br>
                        <strong>🔬 Indications:</strong> {', '.join(product.get('indications', ['N/A'])[:2])}<br>
                        <strong>💊 Active Ingredients:</strong> {', '.join(product.get('compositions', ['N/A']))}<br>
                        <strong>🎯 Target Population:</strong> {', '.join(product.get('target_population', ['Adult']))}<br>
                        <strong>💉 Dosage:</strong> {product.get('posology', 'N/A')}<br>
                        <strong>⚠️ Contraindications:</strong> {', '.join(product.get('contraindications', ['None known']))}
                    </div>
                    """, unsafe_allow_html=True)
                
                elif role_key == "pharmacist":
                    st.markdown(f"""
                    <div class="pharmacist-card">
                        <strong>💊 PHARMACIST ADVICE</strong><br><br>
                        <strong>👤 For Whom?</strong> {', '.join(product.get('target_population', ['General use']))}<br>
                        <strong>🩺 For What?</strong> {', '.join(product.get('indications', ['General wellness'])[:2])}<br>
                        <strong>✨ Benefits:</strong> {', '.join(product.get('benefits', ['Daily wellness'])[:2])}<br>
                        <strong>💡 How to Use?</strong> {product.get('advice', 'Follow recommendations')}<br>
                        <strong>💰 Price:</strong> {product.get('price', 'N/A')}
                    </div>
                    """, unsafe_allow_html=True)
                
                elif role_key == "visitor" and product.get('script'):
                    script = product['script']
                    st.markdown(f"""
                    <div class="script-box">
                        <strong>📋 SALES SCRIPT</strong><br><br>
                        <strong>⚡ Flash (20 seconds):</strong><br>
                        <em>"{script.get('scripts', {}).get('flash', 'Not available')}"</em><br><br>
                        <strong>🎯 Core Message:</strong> {script.get('message_coeur', 'N/A')}<br>
                        <strong>🔍 Discovery Questions:</strong><br>
                        {chr(10).join([f'• {q}' for q in script.get('questions_decouverte', [])])}<br>
                        <strong>📈 CRM Follow-up:</strong> {script.get('suivi_crm', 'N/A')}
                    </div>
                    """, unsafe_allow_html=True)
                    
                    if product.get('objections'):
                        with st.expander("🎯 Common Objections & Responses"):
                            for obj in product['objections'][:3]:
                                st.markdown(f"""
                                **❌ "{obj.get('objection', '')}"**<br>
                                🔍 Clarify: {obj.get('clarifier', '')}<br>
                                ✅ Response: {obj.get('reponse', '')}<br>
                                ---
                                """)
                
                # XAI Explanation
                if product.get('explanation'):
                    st.markdown(f"""
                    <div class="xai-box">
                        <strong>💡 Why this product?</strong><br>
                        {product['explanation']}
                    </div>
                    """, unsafe_allow_html=True)
                
                # Argumentation
                if product.get('argumentation'):
                    with st.expander("🎯 Sales Argumentation"):
                        for arg in product['argumentation'][:3]:
                            st.markdown(f"• {arg}")
                
                # Prescription for Doctor/Pharmacist
                if product.get('prescription') and role_key in ["doctor", "pharmacist"]:
                    with st.expander("💊 Prescription Details"):
                        st.markdown(f"""
                    <div class="prescription-box">
                        {product['prescription'].replace(chr(10), '<br>')}
                    </div>
                        """, unsafe_allow_html=True)
                
                # Feedback
                col_fb1, col_fb2 = st.columns([1, 5])
                with col_fb1:
                    if st.button("👍 Helpful", key=f"like_{i}"):
                        engine.add_feedback(product['name'], True)
                        st.toast("Thank you for your feedback! 🙏")
                with col_fb2:
                    if st.button("👎 Not Helpful", key=f"dislike_{i}"):
                        engine.add_feedback(product['name'], False)
                        st.toast("We will improve this recommendation")
                
                # Expandable details
                with st.expander(f"📖 Full Details - {product['name']}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown("**Detailed Composition:**")
                        for comp in product.get('compositions', []):
                            st.markdown(f"- {comp}")
                    with col2:
                        st.markdown("**Benefits:**")
                        for ben in product.get('benefits', []):
                            st.markdown(f"- {ben}")
                    if product.get('contraindications'):
                        st.markdown("**⚠️ Contraindications:**")
                        for ci in product['contraindications'][:3]:
                            st.markdown(f"- {ci}")
                
                st.markdown("---")
            
            # ============================================================================
            # EXPORT & DOWNLOAD SECTION
            # ============================================================================
            st.markdown("### 📊 Export & Download Results")
            
            tab1, tab2 = st.tabs(["Recommendations", "Prescriptions"])
            
            with tab1:
                export_format = st.selectbox(
                    "📊 Select Format",
                    ["CSV", "JSON", "PDF (Printable)"],
                    key="export_format_select"
                )
                
                if results and st.session_state.current_results:
                    # Prepare data for export
                    export_data = []
                    for prod in st.session_state.current_results:
                        export_data.append({
                            'Product Name': prod['name'],
                            'Brand': prod['brand'],
                            'Form': prod['form'],
                            'Score': f"{prod['score']}%",
                            'Price': prod['price'],
                            'Indications': ' | '.join(prod.get('indications', [])),
                            'Benefits': ' | '.join(prod.get('benefits', [])),
                            'Target Population': ' | '.join(prod.get('target_population', [])),
                        })
                    
                    if export_format == "CSV":
                        csv_data = pd.DataFrame(export_data).to_csv(index=False, encoding='utf-8-sig')
                        st.download_button(
                            label="📥 Download CSV",
                            data=csv_data,
                            file_name=f"AVATAR_Recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                            mime="text/csv",
                            key="download_csv"
                        )
                    
                    elif export_format == "JSON":
                        json_data = json.dumps(export_data, ensure_ascii=False, indent=2).encode('utf-8')
                        st.download_button(
                            label="📥 Download JSON",
                            data=json_data,
                            file_name=f"AVATAR_Recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                            mime="application/json",
                            key="download_json"
                        )
                    
                    elif export_format == "PDF (Printable)":
                        st.markdown("""
                        ### 📄 PDF Export
                        Click the button below to generate an HTML file you can print as PDF from your browser:
                        """)
                        
                        html_content = f"""
                        <!DOCTYPE html>
                        <html>
                        <head>
                            <meta charset="utf-8">
                            <title>AVATAR - Medical Recommendations</title>
                            <style>
                                body {{ font-family: Arial, sans-serif; margin: 20px; color: #333; }}
                                h1 {{ color: #0066CC; border-bottom: 3px solid #0066CC; padding-bottom: 10px; }}
                                h2 {{ color: #0066CC; margin-top: 30px; }}
                                .product {{ border: 1px solid #ddd; padding: 15px; margin: 15px 0; border-radius: 8px; page-break-inside: avoid; }}
                                .score {{ font-size: 1.2em; font-weight: bold; color: #27AE60; }}
                                .metadata {{ color: #666; font-size: 0.9em; margin: 10px 0; }}
                                .section {{ margin: 10px 0; }}
                                .section-title {{ font-weight: bold; color: #0066CC; }}
                                @media print {{ body {{ margin: 0; }} .product {{ page-break-inside: avoid; }} }}
                            </style>
                        </head>
                        <body>
                            <h1>⚕️ AVATAR - Medical Product Recommendations</h1>
                            <p><strong>Query:</strong> {query}</p>
                            <p><strong>Date:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                            <p><strong>Role:</strong> {role}</p>
                            <hr>
                        """
                        
                        for i, prod in enumerate(st.session_state.current_results, 1):
                            html_content += f"""
                            <div class="product">
                                <h2>#{i} {prod['name']}</h2>
                                <div class="metadata">
                                    <strong>Brand:</strong> {prod['brand']} | 
                                    <strong>Form:</strong> {prod['form']} | 
                                    <strong>Price:</strong> {prod['price']}
                                </div>
                                <div class="score">Overall Score: {prod['score']}%</div>
                                <div class="section">
                                    <div class="section-title">Indications:</div>
                                    {' | '.join(prod.get('indications', []))}
                                </div>
                                <div class="section">
                                    <div class="section-title">Benefits:</div>
                                    {' | '.join(prod.get('benefits', []))}
                                </div>
                                <div class="section">
                                    <div class="section-title">Target Population:</div>
                                    {' | '.join(prod.get('target_population', []))}
                                </div>
                            </div>
                            """
                        
                        html_content += """
                        </body>
                        </html>
                        """
                        
                        st.download_button(
                            label="📄 Download as HTML (Open in Browser, Print as PDF)",
                            data=html_content.encode('utf-8'),
                            file_name=f"AVATAR_Recommendations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                            mime="text/html",
                            key="download_html"
                        )
                else:
                    st.info("ℹ️ No results to export yet. Run a search first.")
            
            with tab2:
                st.markdown("### 💊 Prescription Downloads")
                if results and st.session_state.current_results:
                    for prod in st.session_state.current_results:
                        st.markdown(f"**{prod['name']}**")
                        prescription_text = prod.get('prescription', 'No prescription available')
                        st.text_area(
                            "Prescription Details",
                            value=prescription_text,
                            height=100,
                            disabled=True,
                            key=f"rx_{prod['name']}"
                        )
                        st.download_button(
                            label=f"📥 Download {prod['name']} Prescription",
                            data=prescription_text,
                            file_name=f"Prescription_{prod['name']}_{datetime.now().strftime('%Y%m%d')}.txt",
                            mime="text/plain",
                            key=f"download_rx_{prod['name']}"
                        )
                else:
                    st.info("ℹ️ No prescriptions available. Run a search first.")
        
        else:
            st.warning("⚠️ No products found. Try different keywords or adjust filters.")

else:
    st.info("👈 Search for medical products to get started. Try searching for symptoms like 'fatigue', 'nausea', 'joint pain', etc.")
    
    # Example searches
    st.markdown("### 📝 Example Searches")
    examples = [
        "fatigue in pregnant women",
        "morning nausea pregnancy",
        "lack of concentration memory",
        "joint pain seniors",
        "iron deficiency anemia"
    ]
    
    cols = st.columns(len(examples))
    for col, ex in zip(cols, examples):
        with col:
            if st.button(f"🔍 {ex}", key=ex):
                st.session_state.query_input = ex
                st.rerun()

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
col1, col2 = st.columns(2)
with col1:
    st.caption(f"📅 Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
with col2:
    st.caption("💡 AVATAR - 5D Scoring: Semantic | Population | Symptom | Composition | Price")