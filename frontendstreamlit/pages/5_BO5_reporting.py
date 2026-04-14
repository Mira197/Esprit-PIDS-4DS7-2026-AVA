# ========================================
# BO5 REPORTING avec RAG + GROQ
# ========================================
import streamlit as st
import pandas as pd
import sys
import os
from datetime import datetime

# ========================================
# FIX PATHS
# ========================================
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
BACKEND_DIR = os.path.join(BASE_DIR, "ai_backend")

# Ajouter la racine au début du path
sys.path.insert(0, BASE_DIR)
sys.path.insert(0, BACKEND_DIR)

# ========================================
# PAGE CONFIG
# ========================================
st.set_page_config(
    page_title="BO5 - Reporting",
    layout="wide",
    page_icon="📄"
)

st.title("📄 BO5 - Reporting avec IA")
st.write("Génération de rapports intelligents utilisant Groq LLM + Chroma")

# ========================================
# TABS FOR DIFFERENT FUNCTIONALITIES
# ========================================
tab1, tab2 = st.tabs(["📝 Analyse Conversation", "🎯 Fine-tuning Tests"])

with tab1:
    # ========================================
    # SIDEBAR FILTERS
    # ========================================
    
    rapport_type = st.sidebar.selectbox(
        "Type de rapport",
        ["Analyse Objections", "Synthèse Produits", "Recommandations", "Statistiques"]
    )
    
    st.sidebar.markdown("---")
    
    # Exemple de conversations
    exemples = {
    "📍 Cardiologie (défaut)": """DÉLÉGUÉ: Bonjour docteur, merci de m'accorder ce moment
MÉDECIN: Bien sûr, que me proposez-vous?
DÉLÉGUÉ: Nous avons lancé un nouveau produit pour la cardiologie
MÉDECIN: Intéressant! Quel est le prix?
DÉLÉGUÉ: 45 euros par boîte, pour un traitement mensuel
MÉDECIN: C'est assez cher, n'avez-vous pas quelque chose de moins onéreux?
DÉLÉGUÉ: Je comprends votre préoccupation. Cependant, les études cliniques montrent 35% d'efficacité supérieure
MÉDECIN: Vous avez les données cliniques?
DÉLÉGUÉ: Absolument, voici les résultats des essais phase 3
MÉDECIN: Et la sécurité? Y a-t-il des effets secondaires?
DÉLÉGUÉ: Le profil de sécurité est excellent, tolérance supérieure aux produits concurrents
MÉDECIN: Bon, et la disponibilité? Avez-vous du stock?
DÉLÉGUÉ: Oui, nous avons en stock chez notre grossiste
MÉDECIN: Et la couverture CNAM?
DÉLÉGUÉ: C'est en cours d'évaluation, mais je vous fournirai la documentation""",
    
    "🩺 Dermatologie": """DÉLÉGUÉ: Bonjour Dr Martin, comment allez-vous?
MÉDECIN: Bien, je suis occupé. Dites-moi rapidement.
DÉLÉGUÉ: Nous avons une nouvelle crème pour le traitement de l'acné
MÉDECIN: Une crème de plus... Qu'est-ce qui la rend spéciale?
DÉLÉGUÉ: Notre formule combine acide salicylique et probiotiques naturels
MÉDECIN: Les probiotiques dans une crème? C'est quoi, la preuve scientifique?
DÉLÉGUÉ: Nous avons des résultats d'essais sur 500 patients montrant 78% d'amélioration
MÉDECIN: Et les effets secondaires? L'irritation cutanée?
DÉLÉGUÉ: Non, elle est hypoallergénique et testée dermatologiquement
MÉDECIN: Quel est le prix comparé à Duac?
DÉLÉGUÉ: 28 euros par tube, moins cher de 30% mais plus efficace
MÉDECIN: Et l'assurance? Elle rembourse?
DÉLÉGUÉ: Oui, sur prescription médicale""",
    
    "💊 Antibiothérapie": """DÉLÉGUÉ: Docteur, pouvez-vous m'accorder 5 minutes?
MÉDECIN: D'accord, mais soyez rapide.
DÉLÉGUÉ: Nous commercialisons un nouvel antibiotique large spectre
MÉDECIN: Encore un! Nous en avons déjà assez. L'antibioresistance?
DÉLÉGUÉ: C'est justement pour cela. Notre molécule a montré efficacité contre les souches multirésistantes
MÉDECIN: Des souches vraiment multirésistantes? BLSE? Pseudomonas?
DÉLÉGUÉ: Oui, spécifiquement. Essai pédiatrique en cours d'évaluation
MÉDECIN: Pédiatrique? Les effets secondaires chez l'enfant?
DÉLÉGUÉ: Sécurité démontrée dans tous les groupes d'âge. Dosage pédiatrique disponible
MÉDECIN: Qu'en est-il de la pharmacocinétique? Interactions médicamenteuses?
DÉLÉGUÉ: Excellente pénétration tissulaire. Très peu d'interactions. Documentation complète disponible
MÉDECIN: OK, envoyez-moi les données d'essai""",
    
    "📈 Cas Simple": """DÉLÉGUÉ: Bonjour, voici le produit X
MÉDECIN: Pourquoi je devrais l'utiliser?
DÉLÉGUÉ: Meilleur que les concurrents
MÉDECIN: Comment? Données?
DÉLÉGUÉ: Nous avons des études
MÉDECIN: Quelles études?
DÉLÉGUÉ: Je vais vous les envoyer""",
    
    "🫧 Gastroentérologie": """DÉLÉGUÉ: Docteur, j'aimerais vous présenter notre nouveau complément probiotique
MÉDECIN: Je prescris déjà plusieurs marques. Quel est l'intérêt?
DÉLÉGUÉ: Notre formule contient 9 souches brevetées avec une viabilité de 95% jusqu'à l'intestin
MÉDECIN: Viabilité? Comment vous le prouvez?
DÉLÉGUÉ: Études indépendantes réalisées à l'Université de Lyon, publiées en 2025
MÉDECIN: Et les contre-indications? Je traite beaucoup d'immunodéprimés
DÉLÉGUÉ: Aucune contre-indication majeure. Déjà utilisé en milieu hospitalier
MÉDECIN: Quel est le coût par cure?
DÉLÉGUÉ: 32 euros pour 30 jours, moins cher que nos concurrents directs
MÉDECIN: C'est remboursé?
DÉLÉGUÉ: Actuellement en attente d'inscription ANSM, devrais être approuvé en Q3 2026""",
    
    "💉 Immunologie": """DÉLÉGUÉ: Dr Dubois, une visite rapide pour vous parler d'un nouveau produit de renforcement immunitaire
MÉDECIN: Renforcement immunitaire? C'est vague. Soyez précis.
DÉLÉGUÉ: Notre formule combine vitamine D3, zinc et extrait de sureau noir
MÉDECIN: Des preuves d'efficacité contre la grippe?
DÉLÉGUÉ: Oui, essai clinique randomisé montrant 40% de réduction des infections respiratoires
MÉDECIN: Sur combien de patients?
DÉLÉGUÉ: 1200 patients sur 12 mois, publié dans le Journal of Immunology 2025
MÉDECIN: Et les effets indésirables? Allergie possible?
DÉLÉGUÉ: Très bien toléré. Moins de 2% d'effets secondaires mineurs
MÉDECIN: Quelle est la posologie?
DÉLÉGUÉ: 1 gélule par jour pendant les mois d'hiver
MÉDECIN: Stock disponible?
DÉLÉGUÉ: Oui, livraison sous 48h. En stock chez nos partenaires""",
    
    "🦴 Rhumatologie": """DÉLÉGUÉ: Docteur, je viens vous parler d'une solution pour l'arthrose et les douleurs articulaires
MÉDECIN: J'en prescris déjà 3-4 marques différentes. Pourquoi celle-ci?
DÉLÉGUÉ: Notre formule combine curcuma 95% curcuminoïdes, bambou silicium et boswellia serrata
MÉDECIN: Curcuma encore? Le curcuma seul n'est pas très biodisponible
DÉLÉGUÉ: C'est pourquoi nous l'avons combiné avec de la pipérine pour augmenter l'absorption de 2000%
MÉDECIN: 2000%? C'est énorme. Des études?
DÉLÉGUÉ: Oui, essai comparatif contre glucosamine classique, notre formule 2x plus efficace
MÉDECIN: Et pour les patients sous anticoagulants? Je dois être prudent.
DÉLÉGUÉ: Aucune interaction connue avec warfarine ou autres anticoagulants
MÉDECIN: Prix compétitif?
DÉLÉGUÉ: 24 euros par boîte 60 gélules, parmi les moins chers du marché
MÉDECIN: Remboursement?
DÉLÉGUÉ: Complément alimentaire, non remboursé mais très abordable""",
    
    "😴 Sommeil & Stress": """DÉLÉGUÉ: Dr Sophie, vous êtes toujours débordée? J'ai quelque chose qui pourrait aider vos patients
MÉDECIN: Des problèmes de sommeil? Oui, 30% de mes patients se plaignent
DÉLÉGUÉ: Nous avons une formule avec mélatonine 1.9mg, L-théanine et passiflore
MÉDECIN: Mélatonine... elle crée une dépendance?
DÉLÉGUÉ: Aucune dépendance cliniquement prouvée. La mélatonine est naturelle, produite par le corps
MÉDECIN: Et les effets indésirables?
DÉLÉGUÉ: Très bien toléré, estudos montrent 5% d'effets secondaires légers (maux de tête occasionnels)
MÉDECIN: Pour quelle durée de traitement?
DÉLÉGUÉ: Recommandée 2-3 mois pour réinitialiser les cycles, sans dépendance après arrêt
MÉDECIN: Et le prix?
DÉLÉGUÉ: 19.90 euros pour 30 jours, vraiment accessible pour vos patients
MÉDECIN: Prescription obligatoire ou en libre accès?
DÉLÉGUÉ: Libre accès en pharmacie, ou sur prescription pour meilleure prise en charge""",
    
    "⚡ Fatigue & Vitalité": """DÉLÉGUÉ: Bonjour Dr Martin, vous voyez beaucoup de patients fatigués?
MÉDECIN: Oui, surtout après 50 ans. Burnout, fatigue chronique...
DÉLÉGUÉ: Nos patients rapportent une amélioration significative avec notre formule CoQ10 + ginseng
MÉDECIN: CoQ10 300mg? C'est élevé. Efficacité prouvée?
DÉLÉGUÉ: Oui, étude cardiologique montrant amélioration de 35% des niveaux d'énergie
MÉDECIN: Des risques? Je prescris des statines à beaucoup de patients
MÉDECIN: C'est bon, CoQ10 complète les statines qui les épuisent
MÉDECIN: Combinaison ginseng + CoQ10, pas d'interaction?
DÉLÉGUÉ: Aucune interaction connue. Les deux agissent de manière synergique
MÉDECIN: Combien de temps avant résultats?
DÉLÉGUÉ: 3-4 semaines généralement pour une amélioration notable
MÉDECIN: Stock? Prix?
DÉLÉGUÉ: En stock. 35 euros par boîte 30 gélules, très compétitif"""
}

    st.sidebar.subheader("🎯 Exemples de Conversations")
    choix = st.sidebar.selectbox("Sélectionnez un exemple:", list(exemples.keys()))

    top_k = st.sidebar.slider("Nombre de sources", 1, 10, 5)

    # ========================================
    # MAIN CONTENT
    # ========================================

    st.markdown("---")
    st.subheader("📞 Entrez la Discussion Délégué-Médecin")

    query_input = st.text_area(
        "Dialogue complet:",
        value=exemples[choix],
        height=250,
        key="dialogue_textarea"
    )

    col1, col2 = st.columns([3, 1])

    with col1:
        st.write("**Format attendu:** Alternez DÉLÉGUÉ: et MÉDECIN:")

    with col2:
        generate_btn = st.button("🚀 Générer Rapport avec IA", use_container_width=True)

    if generate_btn:
        if not query_input.strip():
            st.error("❌ Veuillez entrer la conversation")
        else:
            with st.spinner("⏳ Analyse de la discussion..."):
                try:
                    # Importer les services RAG
                    from rag.query.query_bo5_medical import analyze_conversation
                    
                    # Analyser la conversation complète
                    result = analyze_conversation(
                        dialogue=query_input,
                        rapport_type=rapport_type,
                        top_k=top_k
                    )
                    
                    # Enregistrer le transcript utilisé pour tests croisés
                    st.session_state.bo5_last_dialogue = query_input

                    # Display Response
                    st.success("✅ Rapport généré!")
                    
                    # Afficher analyse
                    col1, col2 = st.columns([2, 1])
                    
                    with col1:
                        st.markdown("### 📝 Analyse IA")
                        st.write(result["analysis"])
                    
                    with col2:
                        st.markdown("### 🎯 Points Clés")
                        for key, value in result.get("key_points", {}).items():
                            st.write(f"**{key}:** {value}")
                    
                    # Objections détectées
                    if result.get("objections"):
                        st.markdown("### 🚫 Objections Détectées")
                        for i, obj in enumerate(result["objections"], 1):
                            with st.expander(f"Objection {i}: {obj['type']}"):
                                st.write(f"**Énoncé:** {obj['text']}")
                                st.write(f"**Stratégie:** {obj['strategy']}")
                    
                    # Sources
                    st.markdown("### 📚 Sources Utilisées")
                    for i, source in enumerate(result["sources"], 1):
                        with st.expander(f"Source {i} (Score: {source['score']:.3f})"):
                            st.write(source["content"][:500] + "...")
                    
                    # Export
                    st.markdown("---")
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        if st.button("📥 Télécharger en PDF"):
                            st.info("PDF export coming soon...")
                    
                    with col2:
                        if st.button("📊 Exporter en JSON"):
                            st.download_button(
                                label="Télécharger JSON",
                                data=str(result),
                                file_name=f"rapport_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                            )
                    
                    with col3:
                        if st.button("💾 Sauvegarder"):
                            try:
                                from rag.query.query_bo5_medical import save_rapport
                                filepath = save_rapport(result)
                                st.success(f"✅ Rapport sauvegardé !\n📁 {filepath}")
                            except Exception as e:
                                st.error(f"❌ Erreur sauvegarde: {str(e)}")
                                import traceback
                                st.code(traceback.format_exc())
                    
                    # Afficher rapports existants
                    st.markdown("---")
                    st.subheader("📂 Rapports Sauvegardés")
                    
                    try:
                        from rag.query.query_bo5_medical import list_saved_rapports
                        saved = list_saved_rapports()
                        
                        if saved:
                            for i, rapport in enumerate(saved[:5], 1):
                                st.write(f"{i}. 📄 {rapport['filename']}")
                        else:
                            st.info("Aucun rapport sauvegardé pour le moment")
                    except ImportError as e:
                        st.warning(f"⚠️ Rechargez la page si les listes ne s'affichent pas: {str(e)}")
                
                except Exception as e:
                    st.error(f"❌ Erreur: {str(e)}")
                    import traceback
                    st.code(traceback.format_exc())
    else:
        st.write("💡 **Comment utiliser:**")
        st.write("1. Collez la conversation entre le délégué et le médecin")
        st.write("2. Sélectionnez le type de rapport")
        st.write("3. Cliquez sur \"Générer Rapport\"")
        st.write("4. L'IA analysera les objections et générera des stratégies")
        st.write("")
        st.write("**Exemple de format acceptable:**")
        st.code("""
DÉLÉGUÉ: Bonjour docteur...
MÉDECIN: Réponse...
DÉLÉGUÉ: Sujet suivant...
MÉDECIN: Réaction...
""")

with tab2:
    st.header("🎯 Fine-tuning Tests avec Datasets VITAL")
    st.write("Testez et améliorez les performances de BO5 en utilisant les datasets vital_bo6_dataset.csv et parapharmacie_vital_final_v2.json")
    
    # ========================================
    # DATASET SELECTION
    # ========================================
    st.subheader("📊 Sélection du Dataset")
    
    dataset_choice = st.selectbox(
        "Choisissez le dataset pour les tests:",
        ["vital_bo6_dataset.csv (Transcripts visites médicales)", "parapharmacie_vital_final_v2.json (Produits parapharmacie)"]
    )
    
    # ========================================
    # LOAD DATASET
    # ========================================
    if dataset_choice == "vital_bo6_dataset.csv (Transcripts visites médicales)":
        try:
            import pandas as pd
            df = pd.read_csv("ai_backend/data/vital_bo6_dataset.csv")
            st.success(f"✅ Dataset chargé: {len(df)} visites médicales")
            
            # Afficher aperçu
            st.subheader("👀 Aperçu du Dataset")
            st.dataframe(df.head(), use_container_width=True)
            
            # Statistiques
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Visites", len(df))
            with col2:
                st.metric("Objections Uniques", df['main_objection_type'].nunique())
            with col3:
                st.metric("Score Sentiment Moyen", f"{df['sentiment_score'].mean():.2f}")
            
            # ========================================
            # FINE-TUNING TESTS
            # ========================================
            st.subheader("🧪 Tests de Fine-tuning")

            def map_objection_label(label: str) -> str:
                mapping = {
                    "ASK_SAFETY": "Safety Concern",
                    "ASK_EFFICACY": "Efficacy Question",
                    "STOCK_AVAILABILITY": "Stock/Availability",
                    "CNAM_REIMBURSEMENT": "Reimbursement",
                    "PRICE_OBJECTION": "Price Objection",
                    "PRICE": "Price Objection",
                    "COST": "Price Objection"
                }
                return mapping.get(str(label).upper(), str(label))

            if "bo5_current_sample" not in st.session_state:
                st.session_state.bo5_current_sample = None
            if "bo5_current_result" not in st.session_state:
                st.session_state.bo5_current_result = None
            if "bo5_manual_transcript" not in st.session_state:
                st.session_state.bo5_manual_transcript = ""
            if "bo5_manual_result" not in st.session_state:
                st.session_state.bo5_manual_result = None

            if st.button("🎲 Tester avec une visite aléatoire", key="random_test"):
                selected = df.sample(1).iloc[0]
                st.session_state.bo5_current_sample = selected.to_dict()
                st.session_state.bo5_current_result = None
                st.session_state.bo5_manual_transcript = ""
                st.session_state.bo5_manual_result = None

            # Test du transcript courant ou collé par l'utilisateur
            last_dialogue = st.session_state.get("bo5_last_dialogue", "")
            transcript_to_test = st.text_area(
                "Transcript à tester (copie du dialogue actuel ou texte libre)",
                value=last_dialogue,
                height=220,
                key="same_conversation_text"
            )

            if st.button("🔎 Tester cette conversation", key="test_manual_transcript"):
                st.session_state.bo5_manual_transcript = transcript_to_test.strip()
                st.session_state.bo5_manual_result = None
                st.session_state.bo5_current_sample = None

            if st.session_state.bo5_manual_transcript:
                transcript = st.session_state.bo5_manual_transcript
                st.markdown("### 📝 Transcript Testé")
                st.text_area("Conversation:", transcript, height=150, disabled=True)

                if st.button("🔁 Retester le même transcript", key="retest_manual"):
                    st.session_state.bo5_manual_result = None

                with st.spinner("⏳ Analyse en cours..."):
                    try:
                        if st.session_state.bo5_manual_result is None:
                            from rag.query.query_bo5_medical import analyze_conversation
                            st.session_state.bo5_manual_result = analyze_conversation(transcript, "Analyse Objections", top_k=5)

                        result = st.session_state.bo5_manual_result
                        objections = result.get("objections", [])

                        st.markdown("### 🔍 Résultats")
                        st.markdown("**Prédiction IA**")
                        if objections:
                            st.write(f"**Objections détectées:** {len(objections)}")
                            for obj in objections[:3]:
                                st.write(f"- {obj['type']}")
                        else:
                            st.write("Aucune objection détectée")

                        st.markdown("**Prédictions de champs**")
                        st.write(f"- Sentiment prédit: {result.get('predicted_sentiment', 0):.2f}")
                        st.write(f"- Intérêt prédit: {result.get('predicted_interest', 0)} / 100")
                        st.write(f"- Objection principale prédite: {result.get('predicted_main_objection', 'N/A')} ({result.get('predicted_objection_score', 0):.2f})")

                        if result.get("analysis"):
                            with st.expander("📋 Analyse Complète"):
                                st.write(result["analysis"])

                    except Exception as e:
                        st.error(f"❌ Erreur analyse: {str(e)}")

            elif st.session_state.bo5_current_sample is not None:
                sample = st.session_state.bo5_current_sample
                transcript = sample['transcript']

                st.markdown("### 📝 Transcript Testé")
                st.text_area("Conversation:", transcript, height=150, disabled=True)

                if st.button("🔁 Retester la même visite", key="retest_same"):
                    st.session_state.bo5_current_result = None

                with st.spinner("⏳ Analyse en cours..."):
                    try:
                        if st.session_state.bo5_current_result is None:
                            from rag.query.query_bo5_medical import analyze_conversation
                            st.session_state.bo5_current_result = analyze_conversation(transcript, "Analyse Objections", top_k=5)

                        result = st.session_state.bo5_current_result
                        objections = result.get("objections", [])
                        mapped_ground_truth = map_objection_label(sample['main_objection_type'])

                        # Comparaison avec données ground truth
                        st.markdown("### 🔍 Comparaison Résultats")

                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown("**Ground Truth (Dataset)**")
                            st.write(f"**Objection principale:** {sample['main_objection_type']} → {mapped_ground_truth}")
                            st.write(f"**Score sentiment:** {sample['sentiment_score']:.2f}")
                            st.write(f"**Niveau intérêt:** {sample['interest_level']}")

                        with col2:
                            st.markdown("**Prédiction IA**")
                            if objections:
                                st.write(f"**Objections détectées:** {len(objections)}")
                                for obj in objections[:2]:
                                    st.write(f"- {obj['type']}")
                            else:
                                st.write("Aucune objection détectée")
                            st.write(f"**Sentiment prédit:** {result.get('predicted_sentiment', 0):.2f}")
                            st.write(f"**Intérêt prédit:** {result.get('predicted_interest', 0)}/100")
                            st.write(f"**Objection principale prédite:** {result.get('predicted_main_objection', 'N/A')} ({result.get('predicted_objection_score', 0):.2f})")

                        # Métriques de performance
                        st.markdown("### 📊 Métriques de Performance")

                        predicted_main = result.get('predicted_main_objection')
                        st.write(f"**Objection principale prédite (raw):** {predicted_main}")
                        if predicted_main == sample['main_objection_type']:
                            st.success("✅ Objection principale correctement détectée")
                        else:
                            st.warning(f"⚠️ Objection principale non détectée. Attendu: {sample['main_objection_type']} / {mapped_ground_truth}")

                        # Afficher analyse complète
                        with st.expander("📋 Analyse Complète"):
                            st.write(result["analysis"])

                    except Exception as e:
                        st.error(f"❌ Erreur analyse: {str(e)}")

            if st.button("🧠 Évaluer modèle fine-tuning local"):
                from rag.query.query_bo5_medical import evaluate_objection_classifier
                eval_report = evaluate_objection_classifier()
                st.success(f"✅ Précision de validation : {eval_report['validation_accuracy']:.1%} sur {eval_report['total']} transcripts")
                st.info(f"Précision d'entraînement : {eval_report['train_accuracy']:.1%}")

                if 'classification_report' in eval_report:
                    report_df = pd.DataFrame(eval_report['classification_report']).transpose()
                    st.markdown("**Rapport de classification (validation)**")
                    st.dataframe(report_df, use_container_width=True)

                st.markdown("**Exemples de prédictions (jeu de validation)**")
                st.dataframe(pd.DataFrame(eval_report['predictions']), use_container_width=True)

            # Test batch
            st.subheader("🔄 Test Batch (Échantillon)")
            batch_size = st.slider("Taille de l'échantillon", 5, 20, 10)
            
            if st.button(f"🚀 Tester {batch_size} visites"):
                from rag.query.query_bo5_medical import analyze_conversation

                sample_df = df.sample(min(batch_size, len(df)))
                
                results_summary = []
                
                progress_bar = st.progress(0)
                
                for i, (_, row) in enumerate(sample_df.iterrows()):
                    try:
                        result = analyze_conversation(row['transcript'], "Analyse Objections", top_k=3)
                        predicted_main = result.get('predicted_main_objection')
                        predicted_score = result.get('predicted_objection_score', 0)
                        ground_truth = row['main_objection_type']
                        ground_truth_mapped = map_objection_label(ground_truth)
                        
                        match = predicted_main == ground_truth
                        results_summary.append({
                            'visit_id': row['visit_id'],
                            'ground_truth': ground_truth,
                            'ground_truth_mapped': ground_truth_mapped,
                            'predicted_main_objection': predicted_main,
                            'predicted_score': round(predicted_score, 3),
                            'match': match,
                            'sentiment': row['sentiment_score']
                        })
                        
                    except Exception as e:
                        results_summary.append({
                            'visit_id': row['visit_id'],
                            'error': str(e)
                        })
                    
                    progress_bar.progress((i + 1) / len(sample_df))
                
                # Résultats batch
                st.subheader("📈 Résultats du Test Batch")
                
                successful_tests = [r for r in results_summary if 'error' not in r]
                accuracy = sum(1 for r in successful_tests if r['match']) / len(successful_tests) if successful_tests else 0
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Tests Réussis", len(successful_tests))
                with col2:
                    st.metric("Précision Détection", f"{accuracy:.1%}")
                with col3:
                    st.metric("Erreurs", len(results_summary) - len(successful_tests))
                
                # Détails
                st.dataframe(pd.DataFrame(results_summary), use_container_width=True)
                
        except Exception as e:
            st.error(f"❌ Erreur chargement dataset CSV: {str(e)}")
    
    elif dataset_choice == "parapharmacie_vital_final_v2.json (Produits parapharmacie)":
        try:
            import json
            with open("ai_backend/data/parapharmacie_vital_final_v2.json", "r", encoding="utf-8") as f:
                products = json.load(f)
            
            st.success(f"✅ Dataset chargé: {len(products)} produits parapharmacie")
            
            # Convertir en DataFrame pour affichage
            import pandas as pd
            df_products = pd.DataFrame(products)
            st.dataframe(df_products[['name', 'prix', 'gamme', 'forme', 'categories']].head(), use_container_width=True)
            
            # Statistiques
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Produits", len(products))
            with col2:
                st.metric("Gammes Uniques", len(set(p['gamme'] for p in products)))
            with col3:
                st.metric("Catégories", len(set(cat for p in products for cat in p.get('categories', []))))
            
            # ========================================
            # TESTS AVEC PRODUITS
            # ========================================
            st.subheader("🧪 Tests avec Contexte Produits")
            
            # Générer des conversations synthétiques basées sur les produits
            if st.button("🎭 Générer Conversation Synthétique"):
                import random
                product = random.choice(products)
                
                # Générer une conversation basée sur le produit
                indications = ', '.join(product.get('indications', [])[:2])
                highlights = ', '.join(product.get('highlights', [])[:2])
                conversation = f"DÉLÉGUÉ: Bonjour docteur, je viens vous présenter {product['name']} de la gamme {product['gamme']}\n"
                conversation += f"MÉDECIN: Quelles sont les indications de ce produit?\n"
                conversation += f"DÉLÉGUÉ: {product['name']} est indiqué pour {indications}. Prix: {product['prix']}\n"
                conversation += f"MÉDECIN: Et les effets secondaires?\n"
                conversation += f"DÉLÉGUÉ: Profil de sécurité excellent, {highlights}\n"
                conversation += f"MÉDECIN: Disponibilité?\n"
                conversation += f"DÉLÉGUÉ: En stock dans notre réseau de distribution"
                
                st.markdown("### 📝 Conversation Générée")
                st.text_area("Test conversation:", conversation, height=150)
                
                with st.spinner("⏳ Analyse avec contexte produit..."):
                    try:
                        from rag.query.query_bo5_medical import analyze_conversation
                        result = analyze_conversation(conversation, "Analyse Objections", top_k=5)
                        
                        st.markdown("### 🎯 Analyse IA")
                        st.write(result["analysis"])
                        
                        if result.get("objections"):
                            st.markdown("### 🚫 Objections Détectées")
                            for obj in result["objections"]:
                                st.write(f"**{obj['type']}:** {obj['text'][:100]}...")
                        
                        # Vérification cohérence avec produit
                        objections_types = [obj['type'] for obj in result.get("objections", [])]
                        expected_objections = ["Efficacy Question", "Safety Concern", "Stock/Availability"]
                        
                        coherence = len(set(objections_types) & set(expected_objections)) / len(expected_objections)
                        st.metric("Cohérence avec attentes", f"{coherence:.1%}")
                        
                    except Exception as e:
                        st.error(f"❌ Erreur analyse: {str(e)}")
            
            # Test enrichissement contexte
            st.subheader("🔍 Test Enrichissement Contexte")
            
            if st.button("🧠 Tester RAG avec produits"):
                # Rechercher des produits similaires dans la base
                from services.rag_service import retrieve_context
                
                query = "produits parapharmacie pour l'hygiène et la désinfection"
                context = retrieve_context(query, top_k=5)
                
                st.markdown("### 📚 Contexte Récupéré")
                for i, ctx in enumerate(context, 1):
                    st.write(f"**Source {i}** (Score: {ctx['score']:.3f})")
                    st.write(ctx['content'][:300] + "...")
                    st.markdown("---")
                
                # Test si les produits du dataset sont bien représentés
                context_text = " ".join([c['content'] for c in context])
                products_mentioned = sum(1 for p in products if p['name'].lower() in context_text.lower())
                
                st.metric("Produits du dataset retrouvés", f"{products_mentioned}/{len(products)}")
                
        except Exception as e:
            st.error(f"❌ Erreur chargement dataset JSON: {str(e)}")
    
    # ========================================
    # IMPROVEMENT SUGGESTIONS
    # ========================================
    st.markdown("---")
    st.subheader("💡 Suggestions d'Amélioration")
    
    with st.expander("🔧 Recommandations pour améliorer BO5"):
        st.write("**Basé sur les tests avec les datasets:**")
        st.write("1. **Détection d'objections:** Améliorer la reconnaissance des objections de prix et sécurité")
        st.write("2. **Enrichissement contexte:** Intégrer les données produits dans la base de connaissances")
        st.write("3. **Métriques de performance:** Implémenter le calcul automatique de précision/rappel")
        st.write("4. **Fine-tuning des prompts:** Adapter les prompts selon le type de produit/médicament")
    
    # Bouton pour relancer les tests
    if st.button("🔄 Relancer tous les tests"):
        st.rerun()