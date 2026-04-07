"""
3_BO3_recommendation.py - Streamlit Interface for Intelligent Recommendations
Features: Doctor/Pharmacist Mode, Visual Scoring, Drill-down, Comparison, Export
"""

import streamlit as st
import pandas as pd
import chromadb
from sentence_transformers import SentenceTransformer
import plotly.graph_objects as go
import sys
import os
from datetime import datetime
import importlib

# ============================================================================
# SETUP IMPORTS
# ============================================================================

# Setup path to import from ai_backend
_current_dir = os.path.dirname(os.path.abspath(__file__))
_query_path = os.path.join(_current_dir, '..', '..', 'ai_backend', 'rag', 'query')
_query_path = os.path.abspath(_query_path)

print(f"[DEBUG] Streamlit importing from: {_query_path}")

if _query_path not in sys.path:
    sys.path.insert(0, _query_path)

# Import with error handling
get_engine = None
export_to_csv = None

try:
    # Use importlib for better import control
    spec = importlib.util.spec_from_file_location(
        "query_bo3_medical",
        os.path.join(_query_path, "query_bo3_medical.py")
    )
    if spec and spec.loader:
        qbm = importlib.util.module_from_spec(spec)
        sys.modules['query_bo3_medical'] = qbm
        spec.loader.exec_module(qbm)
        
        get_engine = getattr(qbm, 'get_engine', None)
        export_to_csv = getattr(qbm, 'export_to_csv', None)
        
        if not get_engine or not export_to_csv:
            raise AttributeError(f"Missing functions. get_engine={get_engine is not None}, export_to_csv={export_to_csv is not None}")
        
        print("[OK] Successfully loaded query_bo3_medical")
    else:
        raise ImportError(f"Could not create spec for query_bo3_medical.py")
        
except Exception as e:
    print(f"[ERROR] Failed to load query_bo3_medical: {type(e).__name__}: {e}")
    st.error(f"Failed to load recommendation engine: {e}")
    st.error(f"Tried loading from: {_query_path}")
    st.error("Check console for debug messages")
    st.stop()

# Streamlit cache for engine initialization
@st.cache_resource
def load_engine():
    """Load and cache the recommendation engine"""
    engine = get_engine()
    if not engine._initialized:
        st.error("Failed to initialize recommendation engine")
        return None
    return engine

# Load engine once
engine = load_engine()
if not engine:
    st.error("Error loading medical recommendation engine. Please refresh the page.")
    st.stop()

# ============================================================================
# PAGE CONFIGURATION
# ============================================================================

st.set_page_config(
    page_title="BO3 - Intelligent Recommendation",
    page_icon="⚕️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for medical aesthetics
st.markdown("""
<style>
    /* Medical Color Scheme */
    .medical-header {
        background: linear-gradient(135deg, #0066cc 0%, #004499 100%);
        color: white;
        padding: 20px;
        border-radius: 10px;
        margin-bottom: 20px;
    }
    
    /* Doctor Mode Card */
    .doctor-mode {
        background: linear-gradient(135deg, #f0f5ff 0%, #e8f1ff 100%);
        padding: 16px;
        border-radius: 10px;
        border-left: 5px solid #0066cc;
        border: 2px solid #0066cc;
    }
    
    /* Pharmacist Mode Card */
    .pharmacist-mode {
        background: linear-gradient(135deg, #f0fff4 0%, #e8fff0 100%);
        padding: 16px;
        border-radius: 10px;
        border-left: 5px solid #27ae60;
        border: 2px solid #27ae60;
    }
    
    /* Product Card */
    .product-card {
        border: 2px solid #ecf0f1;
        border-radius: 12px;
        padding: 18px;
        margin: 12px 0;
        transition: all 0.3s ease;
        background: white;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    
    .product-card:hover {
        box-shadow: 0 6px 16px rgba(0,102,204,0.15);
        transform: translateY(-3px);
        border-color: #0066cc;
    }
    
    /* Score Progress Bar */
    .score-container {
        background: #f5f5f5;
        padding: 8px;
        border-radius: 6px;
        margin: 8px 0;
    }
    
    .score-value {
        font-weight: bold;
        color: #0066cc;
    }
    
    /* Info Boxes */
    .info-box {
        background: #f0f5ff;
        padding: 12px;
        border-left: 4px solid #0066cc;
        border-radius: 4px;
        margin: 8px 0;
        color: #333;
    }
    
    .info-box strong {
        color: #0066cc;
    }
    
    .success-box {
        background: #f0fff4;
        padding: 12px;
        border-left: 4px solid #27ae60;
        border-radius: 4px;
        color: #333;
    }
    
    .success-box strong {
        color: #27ae60;
    }
    
    .warning-box {
        background: #fff5f0;
        padding: 12px;
        border-left: 4px solid #e74c3c;
        border-radius: 4px;
        color: #333;
    }
    
    .warning-box strong {
        color: #e74c3c;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================

if "history" not in st.session_state:
    st.session_state.history = []
if "current_results" not in st.session_state:
    st.session_state.current_results = []
if "selected_products" not in st.session_state:
    st.session_state.selected_products = []
if "feedback" not in st.session_state:
    st.session_state.feedback = {}
if "compare_mode" not in st.session_state:
    st.session_state.compare_mode = False
if "drill_down" not in st.session_state:
    st.session_state.drill_down = {}

# ============================================================================
# SIDEBAR
# ============================================================================

with st.sidebar:
    st.markdown('<div class="medical-header"><h2>Medical Assistant</h2></div>', unsafe_allow_html=True)
    
    # Role Selection
    role = st.radio(
        "Your Role",
        options=["Pharmacist", "Doctor"],
        help="Doctor mode displays clinical information, Pharmacist mode provides practical advice"
    )
    role_key = "pharmacist" if "Pharmacist" in role else "doctor"
    
    st.markdown("---")
    
    # Filters Section
    st.subheader("Filters")
    
    col1, col2 = st.columns(2)
    with col1:
        budget = st.number_input("Max Budget (TND)", min_value=0, max_value=500, value=100, step=10)
    with col2:
        form_filter = st.selectbox("Product Form", ["All", "gélule", "sirop", "crème", "gel", "spray"])
    
    sort_by = st.selectbox("Sort By", ["Relevance", "Price (Low to High)", "Price (High to Low)", "Popularity"])
    
    st.markdown("---")
    
    # Scoring Customization
    st.subheader("Customize Scoring")
    weights = {
        'semantic': st.slider("Semantic Relevance", 0, 100, 80, key="w_semantic") / 100,
        'population': st.slider("Target Population", 0, 100, 70, key="w_population") / 100,
        'seasonal': st.slider("Seasonal Factor", 0, 100, 60, key="w_seasonal") / 100,
        'price_quality': st.slider("Value for Money", 0, 100, 50, key="w_price") / 100,
    }
    
    st.markdown("---")
    
    # Export
    st.subheader("Export")
    if st.button("Download CSV", use_container_width=True):
        if st.session_state.current_results:
            export_to_csv(st.session_state.current_results)
            st.success("Exported successfully!")
        else:
            st.warning("No results to export")
    
    # History
    st.subheader("Search History")
    for i, q in enumerate(st.session_state.history[-5:]):
        if st.button(f"Rerun: {q[:35]}...", key=f"hist_{i}"):
            st.session_state.query_input = q
            st.rerun()

# ============================================================================
# MAIN AREA
# ============================================================================

st.markdown('<div class="medical-header"><h1>BO3 - Intelligent Product Recommendation</h1><p>Advanced semantic search with multi-dimensional scoring</p></div>', unsafe_allow_html=True)

# Search Bar
col1, col2 = st.columns([4, 1])
with col1:
    query = st.text_area(
        "Describe your needs",
        placeholder="Examples: morning fatigue, nausea in pregnant women, winter joint pain, skin sensitivity...",
        height=80,
        key="query_input"
    )
with col2:
    st.write("")
    st.write("")
    search_button = st.button("Search", type="primary", use_container_width=True)

# ============================================================================
# SEARCH LOGIC
# ============================================================================

if search_button and query:
    with st.spinner("Analyzing request..."):
        filters = {'budget_max': budget if budget > 0 else None}
        if form_filter != "All":
            filters['form'] = form_filter
        
        results = engine.recommend(query, role=role_key, filters=filters)
        
        if results:
            st.session_state.current_results = results
            st.session_state.history.append(query)
            st.markdown(f'<div class="success-box"><strong>✓ Found {len(results)} relevant products</strong></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="warning-box"><strong>⚠ No products found - try different keywords</strong></div>', unsafe_allow_html=True)

# ============================================================================
# RESULTS DISPLAY
# ============================================================================

if st.session_state.current_results:
    results = st.session_state.current_results
    
    # Sorting
    if sort_by == "Price (Low to High)":
        results = sorted(results, key=lambda x: float(x.get('price', '0').split()[0]) if x.get('price') else 999)
    elif sort_by == "Price (High to Low)":
        results = sorted(results, key=lambda x: float(x.get('price', '0').split()[0]) if x.get('price') else 0, reverse=True)
    elif sort_by == "Popularity":
        results = sorted(results, key=lambda x: x.get('score', 0), reverse=True)
    
    # Comparison Mode Toggle
    col1, col2 = st.columns([3, 1])
    with col2:
        st.session_state.compare_mode = st.toggle("Comparison Mode", value=st.session_state.compare_mode)
    
    if st.session_state.compare_mode:
        cols = st.columns(min(len(results), 4))
        selected_for_compare = []
        for i, (col, product) in enumerate(zip(cols, results[:4])):
            with col:
                if st.checkbox(f"Select {product['name'][:25]}", key=f"cmp_{i}"):
                    selected_for_compare.append(product)
        
        if len(selected_for_compare) >= 2:
            st.subheader("Product Comparison")
            compare_data = []
            for p in selected_for_compare:
                row = {
                    "Product Name": p['name'],
                    "Score": f"{p['score']:.0f}%",
                    "Form": p.get('form', 'N/A')
                }
                if role_key == "doctor":
                    row["Indications"] = ', '.join(p.get('clinical', {}).get('indications', [])[:2])
                    row["Dosage"] = p.get('clinical', {}).get('posology', 'N/A')
                else:
                    row["Benefits"] = ', '.join(p.get('commercial', {}).get('benefits', [])[:2])
                    row["Price"] = p.get('commercial', {}).get('price', 'N/A')
                compare_data.append(row)
            st.dataframe(pd.DataFrame(compare_data), use_container_width=True)
    
    # Display Products
    for i, product in enumerate(results):
        color = product.get('color', '#0066cc')
        
        with st.container():
            st.markdown(f"""
            <div class="product-card" style="border-left: 5px solid {color};">
                <h3 style="margin: 0; color: {color};">#{i+1} {product['name']}</h3>
                <p style="margin: 8px 0; color: #333;">
                    Brand: <strong>{product['brand']}</strong> | 
                    Form: <strong>{product.get('form', 'N/A')}</strong> | 
                    Score: <span class="score-value">{product['score']:.0f}%</span>
                </p>
            </div>
            """, unsafe_allow_html=True)
            
            # Multi-dimensional Analysis
            if 'dimension_scores' in product:
                st.markdown("**Relevance Analysis**")
                dim_cols = st.columns(5)
                dims = [
                    ('Semantic', 'semantic'),
                    ('Population', 'population'),
                    ('Seasonal', 'seasonal'),
                    ('Value', 'price_quality'),
                    ('Popularity', 'popularity')
                ]
                for col, (label, key) in zip(dim_cols, dims):
                    score = product['dimension_scores'].get(key, 0)
                    with col:
                        st.markdown(f"""
                        <div class="score-container">
                            <strong>{label}</strong><br>
                            <progress value='{score}' max='100' style='width:100%;'></progress>
                            <div style='text-align: center; margin-top: 4px;'><small><strong>{score:.0f}%</strong></small></div>
                        </div>
                        """, unsafe_allow_html=True)
            
            # Display by Role
            if role_key == "doctor":
                clinical = product.get('clinical', {})
                indications = clinical.get('indications', [])
                if isinstance(indications, list):
                    indications_text = ', '.join(indications) if indications else 'N/A'
                else:
                    indications_text = str(indications) if indications else 'N/A'
                
                contraindications = clinical.get('contraindications', [])
                if isinstance(contraindications, list):
                    contraindications_text = ', '.join(contraindications) if contraindications else 'N/A'
                else:
                    contraindications_text = str(contraindications) if contraindications else 'N/A'
                
                st.markdown(f"""
                <div class="doctor-mode">
                    <h4 style="margin-top: 0; color: #0066cc;">Clinical Information</h4>
                    <strong style="color: #333;">Indications:</strong> <span style="color: #333;">{indications_text}</span><br><br>
                    <strong style="color: #0066cc;">Prescription Details:</strong><br>
                    <div style="color: #333; margin-left: 10px;">
                    • <strong>Active Substance:</strong> {clinical.get('dci', 'N/A')}<br>
                    • <strong>Dosage:</strong> {clinical.get('posology', 'N/A')}<br>
                    • <strong>Duration:</strong> {clinical.get('duration', 'N/A')}<br>
                    • <strong>Monitoring:</strong> {clinical.get('monitoring', 'N/A')}<br>
                    </div><br>
                    <strong style="color: #e74c3c;">Contraindications:</strong><br>
                    <div style="color: #333; margin-left: 10px;">{contraindications_text}</div><br>
                    <strong style="color: #333;">Interactions:</strong> <span style="color: #333;">{clinical.get('interactions', 'N/A')}</span><br>
                    <strong style="color: #333;">Side Effects:</strong> <span style="color: #333;">{clinical.get('side_effects', 'N/A')}</span>
                </div>
                """, unsafe_allow_html=True)
                
                if st.button(f"Generate Prescription", key=f"rx_{i}"):
                    prescription = engine.generate_prescription([product], "Patient", "Doctor")
                    st.download_button("Download Prescription", prescription, file_name=f"prescription_{product['name']}.txt")
            
            else:
                commercial = product.get('commercial', {})
                st.markdown(f"""
                <div class="pharmacist-mode">
                    <h4 style="margin-top: 0; color: #27ae60;">Commercial Information</h4>
                    <strong style="color: #333;">{commercial.get('main_benefit', 'Professional Recommendation')}</strong><br><br>
                    <strong style="color: #333;">How to Use:</strong> <span style="color: #333;">{commercial.get('how_to_use', 'As directed')}</span><br>
                    <strong style="color: #333;">Tip:</strong> <em style="color: #666;">{commercial.get('tip', 'Consult your pharmacist for more advice')}</em><br><br>
                    <strong style="color: #333;">Price:</strong> <span style="color: #27ae60; font-weight: bold;">{commercial.get('price', 'N/A')}</span> | 
                    <strong style="color: #333;">Rating:</strong> <span style="color: #333;">{commercial.get('rating', 'N/A')}</span> | 
                    <span style="color: #27ae60; font-weight: bold;">{commercial.get('availability', 'Available')}</span>
                </div>
                """, unsafe_allow_html=True)
            
            # Explanation (XAI)
            if product.get('explanation'):
                st.markdown(f'<div class="info-box"><strong>Why this product?</strong> {product["explanation"]}</div>', unsafe_allow_html=True)
            
            # Feedback
            col_fb1, col_fb2, col_fb3 = st.columns([1, 1, 4])
            with col_fb1:
                if st.button("Helpful", key=f"like_{i}", use_container_width=True):
                    st.session_state.feedback[product['name']] = "like"
                    st.toast("Thank you for your feedback!")
            with col_fb2:
                if st.button("Not Helpful", key=f"dislike_{i}", use_container_width=True):
                    st.session_state.feedback[product['name']] = "dislike"
                    st.toast("We will improve this recommendation")
            
            # Details Drill-down
            with st.expander(f"Details - {product['name']}"):
                if role_key == "doctor":
                    st.json({
                        "Composition": product.get('clinical', {}).get('dci', ''),
                        "Mechanism": product.get('clinical', {}).get('mechanism', ''),
                        "Side Effects": product.get('clinical', {}).get('side_effects', ''),
                        "Interactions": product.get('clinical', {}).get('interactions', '')
                    })
                else:
                    st.json({
                        "Benefits": product.get('commercial', {}).get('benefits', []),
                        "Advice": product.get('advice', ''),
                        "Treatment Duration": product.get('commercial', {}).get('duration', '')
                    })
            
            st.markdown("---")

# ============================================================================
# DASHBOARD - TRENDING
# ============================================================================

st.subheader("Trending Information")

col1, col2, col3 = st.columns(3)

with col1:
    trending_symptom = engine.get_trending_symptom()
    st.metric("Trending Symptom", trending_symptom.capitalize(), "+47%")

with col2:
    trending_products = engine.get_trending_products(3)
    if trending_products:
        top_product = trending_products[0][0]
        st.metric("Top Product", top_product[:25], "+32 searches")

with col3:
    season = engine.detect_season()
    season_names = {
        "hiver": "Winter",
        "printemps": "Spring",
        "été": "Summer",
        "automne": "Autumn"
    }
    st.metric("Current Season", season_names.get(season, season.capitalize()))

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
st.caption("Tip: Use comparison mode to select multiple products for detailed analysis")
