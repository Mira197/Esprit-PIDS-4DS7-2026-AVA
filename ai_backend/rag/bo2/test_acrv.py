#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test - Validation ACRV Stricte
Vérifie que les templates ACRV respectent les 4 étapes obligatoires
"""

import sys
sys.path.insert(0, '/Users/user/Desktop/4emeAnnee/AVA')

from ai_backend.rag.bo2.main_dynamic import (
    build_acrv_template,
    validate_acrv_objection,
    detect_objection
)

def test_acrv_validation():
    """Test des templates ACRV pour tous les types d'objections"""
    
    print("="*70)
    print("🧪 TEST — VALIDATION ACRV STRICTE")
    print("="*70)
    
    profile = {
        "language": "FR",
        "specialty": "General Practitioner",
        "patient_segment": "adultes en surcharge professionnelle",
        "detected_need": "stress chronique"
    }
    
    product_info = {
        "product": "Oligovit Magnésium",
        "benefices": "action relaxante naturelle",
        "posologie": "selon recommandation"
    }
    
    objection_types = ["price", "doubt", "tolerance", "habit", "time", "efficacy", "safety"]
    
    results = {
        "total": 0,
        "valid": 0,
        "invalid": 0,
        "details": []
    }
    
    for obj_type in objection_types:
        print(f"\n{'─'*70}")
        print(f"📌 Test: {obj_type.upper()}")
        print(f"{'─'*70}")
        
        # Générer la réponse ACRV
        response = build_acrv_template(obj_type, profile, product_info)
        print(f"Réponse:\n{response}\n")
        
        # Valider la réponse
        validation = validate_acrv_objection(response, obj_type, "FR")
        
        print(f"Validation ACRV:")
        print(f"  ✅ Accueillir    : {'OUI' if validation['acrv_steps']['Accueillir'] else 'NON'}")
        print(f"  ✅ Clarifier     : {'OUI' if validation['acrv_steps']['Clarifier'] else 'NON'}")
        print(f"  ✅ Répondre      : {'OUI' if validation['acrv_steps']['Répondre'] else 'NON'}")
        print(f"  ✅ Valider       : {'OUI' if validation['acrv_steps']['Valider'] else 'NON'}")
        print(f"  ⭐ Validation explicite : {'OUI' if validation['acrv_steps']['Validation_explicite'] else 'NON'}")
        print(f"\n  Score: {validation['score']}/1.0")
        print(f"  Statut: {validation['recommendation']}")
        
        results["total"] += 1
        if validation["valid"]:
            results["valid"] += 1
            print(f"\n  ✅ VALIDÉ")
        else:
            results["invalid"] += 1
            print(f"\n  ❌ INVALIDE")
        
        results["details"].append({
            "objection": obj_type,
            "valid": validation["valid"],
            "score": validation["score"]
        })
    
    # Résumé final
    print(f"\n{'='*70}")
    print(f"📊 RÉSUMÉ DES TESTS")
    print(f"{'='*70}")
    print(f"Total: {results['total']} | ✅ Valides: {results['valid']} | ❌ Invalides: {results['invalid']}")
    print(f"Taux de conformité: {(results['valid']/results['total']*100):.1f}%\n")
    
    if results["invalid"] == 0:
        print("🎉 TOUS LES TESTS SONT PASSÉS ! ✅")
    else:
        print("⚠️  Certains tests ont échoué. Voir détails ci-dessus.")
    
    return results["valid"] == results["total"]


def test_objection_detection():
    """Test la détection des objections"""
    
    print(f"\n{'='*70}")
    print(f"🧪 TEST — DÉTECTION DES OBJECTIONS")
    print(f"{'='*70}\n")
    
    test_cases = [
        ("Je n'ai pas le temps", "time"),
        ("Nous utilisons déjà un autre produit", "habit"),
        ("Je suis sceptique", "doubt"),
        ("C'est trop cher", "price"),
        ("J'ai peur des effets secondaires", "tolerance"),
        ("Vous avez des preuves ?", "efficacy"),
        ("Y a-t-il des risques ?", "safety"),
    ]
    
    for message, expected in test_cases:
        detection = detect_objection(message)
        status = "✅" if detection["type"] == expected else "❌"
        print(f"{status} '{message}'")
        print(f"   Détecté: {detection['type']} | Attendu: {expected}")
        if detection["all_types"]:
            print(f"   Tous les types: {detection['all_types']}")
        print()


def test_multi_language():
    """Test les templates en plusieurs langues"""
    
    print(f"\n{'='*70}")
    print(f"🧪 TEST — MULTI-LANGUE")
    print(f"{'='*70}\n")
    
    profile_fr = {"language": "FR", "specialty": "General Practitioner", "patient_segment": "adultes", "detected_need": "stress"}
    profile_en = {"language": "EN", "specialty": "General Practitioner", "patient_segment": "adults", "detected_need": "stress"}
    profile_ar = {"language": "AR", "specialty": "General Practitioner", "patient_segment": "بالغون", "detected_need": "توتر"}
    
    product = {"product": "Product", "benefices": "benefit", "posologie": "dosage"}
    
    print("🇫🇷 FRANÇAIS:")
    response_fr = build_acrv_template("price", profile_fr, product)
    val_fr = validate_acrv_objection(response_fr, "price", "FR")
    print(f"Score: {val_fr['score']} | {val_fr['recommendation']}\n")
    
    print("🇬🇧 ENGLISH:")
    response_en = build_acrv_template("price", profile_en, product)
    val_en = validate_acrv_objection(response_en, "price", "EN")
    print(f"Score: {val_en['score']} | {val_en['recommendation']}\n")
    
    print("🇸🇦 ARABIC:")
    response_ar = build_acrv_template("price", profile_ar, product)
    val_ar = validate_acrv_objection(response_ar, "price", "AR")
    print(f"Score: {val_ar['score']} | {val_ar['recommendation']}\n")


if __name__ == "__main__":
    try:
        print("\n")
        test_objection_detection()
        test_multi_language()
        all_passed = test_acrv_validation()
        
        print("\n" + "="*70)
        if all_passed:
            print("✅ TOUS LES TESTS SONT PASSÉS !")
            sys.exit(0)
        else:
            print("⚠️  Certains tests ont échoué.")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ ERREUR LORS DES TESTS: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
