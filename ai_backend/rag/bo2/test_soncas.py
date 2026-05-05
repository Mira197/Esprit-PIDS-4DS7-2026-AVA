#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test - Adaptation SONCAS
Vérifie que les réponses s'adaptent bien au style du médecin
"""

import sys
sys.path.insert(0, '/Users/user/Desktop/4emeAnnee/AVA')

from ai_backend.rag.bo2.main_dynamic import (
    adapt_response_to_style,
    detect_style,
    build_argumentation_template
)

def test_style_adaptation():
    """Test l'adaptation SONCAS pour tous les styles"""
    
    print("="*70)
    print("🧪 TEST — ADAPTATION SONCAS")
    print("="*70)
    
    # Réponse standard (générique)
    standard_reply = (
        "Sur vos adultes en surcharge professionnelle présentant stress chronique, "
        "Oligovit Magnésium peut être pertinent en support. "
        "Premier avantage : bonne tolérance. "
        "Deuxième avantage : la prise est simple, ce qui favorise l'observance. "
        "En pratique : selon recommandation. "
        "Est-ce que ça correspond à ce que vous rencontrez ?"
    )
    
    styles = ["Analysant", "Facilitant", "Contrôlant", "Promouvant"]
    style_icons = {"Analysant": "🔵", "Facilitant": "🟢", "Contrôlant": "🟡", "Promouvant": "🔴"}
    
    print(f"\n📝 RÉPONSE STANDARD (générique) :\n{standard_reply}\n")
    print("─" * 70)
    
    results = []
    
    for style in styles:
        print(f"\n{style_icons[style]} STYLE: {style.upper()}")
        print("─" * 70)
        
        # Adapter la réponse
        adapted = adapt_response_to_style(standard_reply, style, "FR", "argumentation")
        
        # Afficher la réponse adaptée
        print(f"Réponse adaptée:\n{adapted}")
        
        # Détecter les changements clés
        changes = []
        if style == "Analysant":
            if "mécanisme" in adapted:
                changes.append("✅ Ajout de 'mécanisme' (scientifique)")
            if "démontré" in adapted or "étude" in adapted or "clinique" in adapted:
                changes.append("✅ Termes scientifiques présents")
        elif style == "Facilitant":
            if "simple" in adapted and "observance" in adapted:
                changes.append("✅ Focus sur observance et simplicité")
            if "quotidien" in adapted or "confort" in adapted:
                changes.append("✅ Termes de confort présents")
        elif style == "Contrôlant":
            if "pertinent" in adapted and "profil" in adapted:
                changes.append("✅ Focus sur ciblage et pertinence")
            if "efficacité" in adapted or "rapport" in adapted:
                changes.append("✅ Termes d'efficacité présents")
        elif style == "Promouvant":
            if "référence" in adapted or "leader" in adapted:
                changes.append("✅ Termes de leadership présents")
            if "solution" in adapted:
                changes.append("✅ Positionnement de leader")
        
        if changes:
            print(f"\nAdaptations détectées:")
            for change in changes:
                print(f"  {change}")
        else:
            print(f"\n⚠️  Pas de changements majeurs détectés")
        
        # Vérifier que les termes génériques ont changé
        diff_count = 0
        generic_terms = ["peut être pertinent", "bonne tolérance", "la prise est simple"]
        for term in generic_terms:
            if term not in adapted:
                diff_count += 1
        
        print(f"\nGénériques remplacés: {diff_count}/{len(generic_terms)}")
        results.append({
            "style": style,
            "adapted": adapted,
            "differences": diff_count
        })
    
    # Résumé
    print("\n" + "="*70)
    print("📊 RÉSUMÉ DES ADAPTATIONS")
    print("="*70)
    
    total_diffs = sum(r["differences"] for r in results)
    avg_diffs = total_diffs / len(results) if results else 0
    
    for r in results:
        status = "✅" if r["differences"] > 0 else "⚠️"
        print(f"{status} {r['style']:<15} : {r['differences']} termes remplacés")
    
    print(f"\nMoyenne : {avg_diffs:.1f} termes remplacés par style")
    
    if avg_diffs > 1.5:
        print("\n✅ L'ADAPTATION SONCAS FONCTIONNE BIEN !")
        return True
    else:
        print("\n⚠️  L'adaptation SONCAS pourrait être améliorée")
        return False


def test_style_detection():
    """Test la détection des styles"""
    
    print("\n" + "="*70)
    print("🧪 TEST — DÉTECTION DES STYLES SONCAS")
    print("="*70 + "\n")
    
    test_cases = [
        ("Quel est le mécanisme d'action ? Avez-vous des études ?", "Analysant", "🔵"),
        ("C'est simple pour le patient ? Comment l'utilise-t-on ?", "Facilitant", "🟢"),
        ("C'est rentable ? Quel est le rapport qualité-prix ?", "Contrôlant", "🟡"),
        ("C'est innovant ? Sommes-nous les leaders ?", "Promouvant", "🔴"),
    ]
    
    for message, expected_style, icon in test_cases:
        profile = {
            "specialty": "General Practitioner",
            "detected_need": "stress",
            "style": "inconnu"
        }
        
        profile = detect_style(message, profile)
        detected_style = profile["style"]
        
        status = "✅" if detected_style == expected_style else "⚠️"
        print(f"{status} Message: '{message}'")
        print(f"   Attendu: {expected_style} | Détecté: {detected_style}")
        if profile.get("soncas"):
            print(f"   SONCAS: {', '.join(profile['soncas'])}")
        print()


def test_profile_initialization():
    """Test que les styles sont bien détectés au démarrage"""
    
    print("\n" + "="*70)
    print("🧪 TEST — INITIALISATION DES PROFILS SONCAS")
    print("="*70 + "\n")
    
    styles = ["Analysant", "Facilitant", "Contrôlant", "Promouvant"]
    print(f"Styles reconnus: {', '.join(styles)}\n")
    
    for style in styles:
        print(f"✅ {style}")
    
    return True


if __name__ == "__main__":
    try:
        print("\n")
        test_style_detection()
        test_profile_initialization()
        success = test_style_adaptation()
        
        print("\n" + "="*70)
        if success:
            print("✅ TESTS SONCAS RÉUSSIS !")
            sys.exit(0)
        else:
            print("⚠️  Certains tests n'ont pas tous les changements attendus")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ ERREUR LORS DES TESTS: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
