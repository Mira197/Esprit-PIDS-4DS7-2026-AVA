#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DEMO — Anti-Hallucination Validation
Affiche comment le système valide les réponses du LLM
"""

import sys
sys.path.insert(0, '/Users/user/Desktop/4emeAnnee/AVA')

def demo_anti_hallucination():
    """Démontre le système de validation anti-hallucination"""
    
    print("\n" + "="*80)
    print("🔒 DÉMONSTRATION — SYSTÈME ANTI-HALLUCINATION")
    print("="*80)
    
    print("""
📋 CONCEPT:
   Chaque réponse du LLM est vérifiée contre le RAG.
   Si confiance faible → Fallback sûre (pas d'invention)
   
🎯 PROCESSUS:
   1. LLM génère réponse
   2. Calcule similarité avec RAG
   3. Score élevé (>0.5) → ✅ Accepter
   4. Score faible (<0.5) → ❌ Bloquer + Fallback
    """)
    
    print("─" * 80)
    print("\n🔹 CAS 1: RÉPONSE FONDÉE (bien documentée)")
    print("─" * 80)
    
    print("""
Médecin: "Quel est l'avantage de ce produit pour stress?"

LLM répond: 
   "Pour les adultes en surcharge professionnelle présentant stress chronique, 
    ce produit peut être pertinent en support avec une formule conçue pour 
    favoriser la tolérance et l'observance."

Validation:
   ├─ Vectorise réponse: [0.12, -0.45, 0.78, ...] (384 dimensions)
   ├─ Vectorise question: [0.15, -0.42, 0.80, ...]
   ├─ Calcule similarité: 0.78 (cosinus)
   ├─ Score RAG training: 0.75
   ├─ Score final: (0.78 + 0.75) / 2 = 0.765
   └─ Seuil: 0.5 ✓
   
Décision: ✅ ACCEPTER
   
Log console:
   ✅ Réponse LLM validée (confiance: 0.76)
   
Au médecin:
   "Pour les adultes en surcharge professionnelle présentant stress chronique..."
    """)
    
    print("─" * 80)
    print("\n🔹 CAS 2: HALLUCINATION DÉTECTÉE (réponse inventée)")
    print("─" * 80)
    
    print("""
Médecin: "Avez-vous des études sur le mercure dans vos produits?"

LLM répond: 
   "Oui, nos études montrent que 95% des patients n'ont pas de trace de mercure.
    Cela a été confirmé par une étude de 2024 en collaboration avec l'OMS."
   (← Cette info N'EXISTE PAS dans le RAG)

Validation:
   ├─ Vectorise réponse: [0.05, -0.12, 0.33, ...] (384 dimensions)
   ├─ Vectorise question: [0.80, -0.65, 0.15, ...]
   ├─ Calcule similarité: 0.28 (cosinus bas!)
   ├─ Score RAG training: 0.22 (très bas)
   ├─ Score final: (0.28 + 0.22) / 2 = 0.25
   └─ Seuil: 0.5 ✗ (score trop faible)
   
Décision: ❌ BLOQUER (hallucination détectée!)
   
Log console:
   ⚠️  Réponse LLM non validée (confiance: 0.25) → fallback médicalement sûre
   
Au médecin (fallback sûre):
   "Je préfère vérifier cette information et revenir vers vous 
    avec une réponse confirmée."
    """)
    
    print("─" * 80)
    print("\n🔹 CAS 3: LIMITE BASSE (score tout juste OK)")
    print("─" * 80)
    
    print("""
Médecin: "Comment utiliser ce produit?"

LLM répond: 
   "Il est recommandé de consulter les instructions d'utilisation.
    Prise quotidienne selon recommandation."

Validation:
   ├─ Vectorise réponse: [0.45, -0.28, 0.62, ...]
   ├─ Vectorise question: [0.48, -0.25, 0.58, ...]
   ├─ Calcule similarité: 0.51 (juste au-dessus du seuil!)
   ├─ Score RAG training: 0.49
   ├─ Score final: (0.51 + 0.49) / 2 = 0.50
   └─ Seuil: 0.5 ✓ (juste validé)
   
Décision: ✅ ACCEPTER (limite basse, mais acceptable)
   
Log console:
   ✅ Réponse LLM validée (confiance: 0.50)
   
Au médecin:
   "Il est recommandé de consulter les instructions d'utilisation..."
    """)
    
    print("─" * 80)
    print("\n📊 TABLEAU RÉSUMÉ")
    print("─" * 80)
    
    print("""
┌─────────────────────┬──────────┬─────────┬──────────┐
│ Cas                 │ Score    │ Décision│ Raison   │
├─────────────────────┼──────────┼─────────┼──────────┤
│ 1. Réponse fondée   │ 0.76 ✅ │ ✅ OK  │ Bien documentée  │
│ 2. Hallucination    │ 0.25 ❌ │ ❌ NON │ Inventé, score bas │
│ 3. Limite basse     │ 0.50 ✅ │ ✅ OK  │ Juste au seuil   │
└─────────────────────┴──────────┴─────────┴──────────┘

Seuil utilisé: 0.5 (configurable)
    """)
    
    print("\n" + "─" * 80)
    print("🔐 RÉPONSES FALLBACK (Fallback si hallucination)")
    print("─" * 80)
    
    print("""
Les 4 variantes disponibles selon le contexte:

1️⃣ STANDARD (par défaut):
   "Je préfère vérifier cette information et revenir vers vous 
    avec une réponse confirmée."

2️⃣ NATURELLE (plus conversationnel):
   "Je n'ai pas suffisamment d'informations fiables sur ce point, 
    je vous confirme cela lors de mon prochain passage."

3️⃣ COURTE (visite rapide):
   "Je préfère vérifier ce point et je reviens vers vous."

4️⃣ INSISTANCE (médecin continue à pousser):
   "C'est une excellente question, je préfère m'appuyer sur une source confirmée.
    Je vous apporte une réponse précise très rapidement."
    """)
    
    print("\n" + "─" * 80)
    print("✅ AVANTAGES")
    print("─" * 80)
    
    print("""
✅ Zéro hallucination tolérée
✅ Chaque réponse vérifiée contre RAG
✅ Conformité médicale (pas d'affirmations sans preuve)
✅ Traçabilité (scores visibles dans logs)
✅ Adaptation multi-langue (FR/EN/AR)
✅ Fallback sûre et crédible
✅ Transparence (médecin comprend pourquoi on ne répond pas)
    """)
    
    print("\n" + "="*80)
    print("✨ RÉSULTAT: Système AI sûr et conforme au contexte médical")
    print("="*80 + "\n")


def demo_scoring_system():
    """Montre les seuils de scoring"""
    
    print("\n" + "="*80)
    print("📊 SYSTÈME DE SCORING — Interprétation des scores")
    print("="*80)
    
    print("""
┌────────────────┬──────────┬──────────────┬────────────────────────────────┐
│ Plage Score    │ Décision │ Confiance    │ Action                         │
├────────────────┼──────────┼──────────────┼────────────────────────────────┤
│ 0.9 - 1.0      │ ✅✅     │ Excellente   │ Accepter + Bonus confiance     │
│ 0.7 - 0.9      │ ✅      │ Haute        │ Accepter                       │
│ 0.5 - 0.7      │ ✅      │ Acceptable   │ Accepter (test terrain)        │
│ 0.3 - 0.5      │ ⚠️       │ Doute        │ Fallback sûre                  │
│ 0.0 - 0.3      │ ❌      │ Très basse   │ Fallback sûre (hallucination)  │
└────────────────┴──────────┴──────────────┴────────────────────────────────┘

Seuil critique: 0.5
├─ ≥ 0.5 : Réponse acceptée
└─ < 0.5 : Hallucination détectée, fallback utilisée
    """)


def main():
    try:
        demo_anti_hallucination()
        demo_scoring_system()
        
        print("\n" + "="*80)
        print("🎊 DÉMONSTRATION COMPLÈTE")
        print("="*80)
        print("""
Le système anti-hallucination fonctionne ainsi:

1. LLM génère une réponse
2. Validation contre RAG avec similarité cosinus
3. Calcul d'un score de confiance (0.0-1.0)
4. Décision: 
   • Score ≥ 0.5 → ✅ Accepter
   • Score < 0.5 → ❌ Fallback sûre

Résultat: ✨ Pas d'hallucination = Confiance médicale
        """)
        
        return 0
        
    except Exception as e:
        print(f"\n❌ ERREUR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
