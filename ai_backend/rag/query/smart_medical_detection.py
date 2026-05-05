"""
SMART MEDICAL DETECTION SYSTEM v2.0
=====================================
LLM-based intelligent medical concept detection
Works across 3 languages (EN/FR/AR) with ZERO hardcoded word maps
Uses Groq LLM for contextual understanding and accuracy
"""

import os
import json
import groq
from typing import Dict, List, Any
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()

# ============================================================================
# GROQ CLIENT INITIALIZATION
# ============================================================================
try:
    groq_client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
except Exception as e:
    print(f"[WARN] Groq initialization failed: {e}")
    groq_client = None


# ============================================================================
# CORE DETECTION MODULE
# ============================================================================

class SmartMedicalDetector:
    """
    Intelligent medical concept detector using LLM.
    Handles EN/FR/AR with contextual understanding.
    """
    
    def __init__(self):
        self.groq_client = groq_client
        self.detection_cache = {}
        self.language_cache = {}
    
    def detect_language(self, text: str) -> str:
        """
        Intelligent language detection with caching.
        Returns 'en', 'fr', or 'ar'
        """
        if text in self.language_cache:
            return self.language_cache[text]
        
        # Quick heuristic check first (fast)
        text_lower = text.lower()
        
        # Arabic Unicode ranges
        if any('\u0600' <= c <= '\u06FF' for c in text):
            lang = 'ar'
            self.language_cache[text] = lang
            return lang
        
        # French accents and common words
        french_indicators = ['ç', 'é', 'è', 'ê', 'à', 'œ']
        french_words = ['le', 'la', 'de', 'et', 'un', 'une', 'dans', 'pour', 'avec']
        
        if any(f in text_lower for f in french_indicators):
            lang = 'fr'
            self.language_cache[text] = lang
            return lang
        
        if sum(1 for w in french_words if f' {w} ' in f' {text_lower} ') >= 2:
            lang = 'fr'
            self.language_cache[text] = lang
            return lang
        
        # Default to English
        lang = 'en'
        self.language_cache[text] = lang
        return lang
    
    def detect_medical_concepts(self, query: str, language: str = None) -> Dict[str, Any]:
        """
        MAIN METHOD: Intelligently detect medical concepts using LLM.
        
        Returns Dict with:
        {
            'symptom': str,                    # Primary symptom/condition
            'symptom_category': str,           # Category: pain, digestion, immunity, etc
            'severity': str,                   # 'mild', 'moderate', 'severe', 'unknown'
            'population': str,                 # 'child', 'adult', 'pregnant', 'senior', 'general'
            'duration': str,                   # 'acute', 'chronic', 'unknown'
            'form_preference': str,            # 'syrup', 'capsule', 'cream', 'gel', 'spray', 'none'
            'urgency': str,                    # 'urgent', 'normal', 'preventive'
            'contraindications': List[str],    # Things to avoid
            'confidence': float,               # 0.0-1.0 confidence score
            'query_language': str              # 'en', 'fr', 'ar'
        }
        """
        
        # Auto-detect language if not provided
        if not language:
            language = self.detect_language(query)
        
        # Check cache
        cache_key = f"{query}_{language}"
        if cache_key in self.detection_cache:
            return self.detection_cache[cache_key]
        
        # No Groq? Return fallback
        if not self.groq_client:
            return self._fallback_detection(query, language)
        
        # Use LLM for intelligent detection
        try:
            detection_result = self._llm_detect(query, language)
            self.detection_cache[cache_key] = detection_result
            return detection_result
        except Exception as e:
            print(f"[WARN] LLM detection failed: {e}")
            return self._fallback_detection(query, language)
    
    def _llm_detect(self, query: str, language: str) -> Dict[str, Any]:
        """Use Groq LLM for intelligent medical detection"""
        
        system_prompt = """Tu es un expert médical spécialisé dans l'analyse de demandes.
Analyse la demande du utilisateur et extrais les CONCEPTS MÉDICAUX intelligemment.
IMPORTANT: Comprends le CONTEXTE, pas juste les mots. 
Par exemple:
- "j'ai du mal à dormir" → symptom: insomnia, severity: unknown
- "my child has a fever" → symptom: fever, population: child, severity: unknown
- "آلام في المفاصل" → symptom: joint pain, severity: unknown

Retourne TOUJOURS un JSON valide avec ces champs (string, sauf confidence qui est number):
{
    "symptom": "primary symptom or condition detected",
    "symptom_category": "pain|digestion|immunity|memory|skin|fatigue|nausea|respiratory|gynecology|prostate|circulatory|metabolic|other",
    "severity": "mild|moderate|severe|unknown",
    "population": "child|adult|pregnant|senior|general",
    "duration": "acute|chronic|unknown",
    "form_preference": "syrup|capsule|cream|gel|spray|oil|drops|powder|none",
    "urgency": "urgent|normal|preventive",
    "contraindications": ["list", "of", "conditions"],
    "confidence": 0.85
}

Règles strictes:
1. Sois INTELLIGENT et CONTEXTUEL, pas juste chercher des mots-clés
2. Si pas clair, mets "unknown" et baisse confidence
3. Retourne TOUJOURS du JSON valide, pas d'explications
4. Comprends les variantes et synonymes dans toutes les langues
5. Détecte la population même si pas explicite (ex: "bébé qui pleure" → child)
6. VÉRIFICATION CLINIQUE: Si la demande est impossible ou contradictoire (ex: "pregnant child", "menstruation in men", "prostate in women"), ajoute un champ "clinical_error": "description of the error".
"""
        
        user_prompt = f"Demande du utilisateur ({language.upper()}): {query}\n\nExtraits les concepts médicaux en JSON."
        
        try:
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,  # Low temp for consistent extraction
                max_tokens=300
            )
            
            response_text = completion.choices[0].message.content.strip()
            
            # Extract JSON from response
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()
            
            detection = json.loads(response_text)
            detection['query_language'] = language
            
            # Validate required fields
            required_fields = ['symptom', 'symptom_category', 'severity', 'population', 
                             'duration', 'form_preference', 'urgency', 'contraindications', 'confidence']
            for field in required_fields:
                if field not in detection:
                    detection[field] = self._get_field_default(field)
            
            return detection
            
        except json.JSONDecodeError:
            print(f"[WARN] Invalid JSON from LLM: {response_text[:100]}")
            return self._fallback_detection(query, language)
        except Exception as e:
            print(f"[WARN] LLM detection error: {e}")
            return self._fallback_detection(query, language)
    
    def _fallback_detection(self, query: str, language: str) -> Dict[str, Any]:
        """Fallback detection when LLM unavailable"""
        return {
            'symptom': query[:50],
            'symptom_category': 'other',
            'severity': 'unknown',
            'population': 'general',
            'duration': 'unknown',
            'form_preference': 'none',
            'urgency': 'normal',
            'contraindications': [],
            'confidence': 0.3,
            'query_language': language
        }
    
    def _get_field_default(self, field: str) -> Any:
        """Return default value for field"""
        defaults = {
            'symptom': 'unknown',
            'symptom_category': 'other',
            'severity': 'unknown',
            'population': 'general',
            'duration': 'unknown',
            'form_preference': 'none',
            'urgency': 'normal',
            'contraindications': [],
            'confidence': 0.5
        }
        return defaults.get(field, 'unknown')
    
    def translate_detection_concept(self, concept: str, from_lang: str, to_lang: str) -> str:
        """
        Translate medical concept between languages.
        Used to convert detected symptoms to database language (French).
        """
        if from_lang == to_lang or not concept:
            return concept
        
        if not self.groq_client:
            return concept
        
        try:
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "user", "content": f"Translate this medical term from {from_lang} to {to_lang}: {concept}\nReturn ONLY the translation, no explanation."}
                ],
                temperature=0.0,
                max_tokens=50
            )
            return completion.choices[0].message.content.strip()
        except Exception as e:
            print(f"[WARN] Translation failed: {e}")
            return concept
    
    def get_search_keywords_from_detection(self, detection: Dict) -> List[str]:
        """
        Generate optimized search keywords from detection result.
        These keywords will be used for BM25 search with BOOSTED WEIGHTS.
        """
        keywords = []
        
        # Primary symptom (highest priority)
        if detection.get('symptom') and detection['symptom'] != 'unknown':
            keywords.append(detection['symptom'])
        
        # Symptom category keywords
        category = detection.get('symptom_category', 'other')
        if category != 'other':
            keywords.append(category)
        
        # Population-specific keywords
        population = detection.get('population', 'general')
        if population != 'general':
            keywords.append(population)
        
        # Severity keywords (impacts search)
        severity = detection.get('severity', 'unknown')
        if severity == 'severe':
            keywords.append('urgent')
        
        # Form preference
        form = detection.get('form_preference', 'none')
        if form != 'none':
            keywords.append(form)
        
        # Duration
        duration = detection.get('duration', 'unknown')
        if duration != 'unknown':
            keywords.append(duration)
        
        return [k for k in keywords if k and k != 'unknown']


# ============================================================================
# SINGLETON INSTANCE
# ============================================================================

detector_instance = None

def get_detector() -> SmartMedicalDetector:
    """Get or create singleton detector instance"""
    global detector_instance
    if detector_instance is None:
        detector_instance = SmartMedicalDetector()
    return detector_instance


# ============================================================================
# HELPER FUNCTIONS (No hardcoded maps, all intelligent)
# ============================================================================

def detect_language(text: str) -> str:
    """Helper: Detect language (en/fr/ar)"""
    return get_detector().detect_language(text)


def detect_medical_concepts(query: str) -> Dict[str, Any]:
    """Helper: Detect all medical concepts from query"""
    language = detect_language(query)
    return get_detector().detect_medical_concepts(query, language)


def extract_search_keywords(query: str) -> List[str]:
    """Helper: Extract optimized search keywords"""
    detection = detect_medical_concepts(query)
    return get_detector().get_search_keywords_from_detection(detection)


def translate_concept(concept: str, from_lang: str, to_lang: str) -> str:
    """Helper: Translate medical concept"""
    return get_detector().translate_detection_concept(concept, from_lang, to_lang)


def get_concept_in_french(query: str) -> str:
    """
    Helper: Given query in any language, return primary concept in French.
    Used for database searching.
    """
    detection = detect_medical_concepts(query)
    symptom = detection.get('symptom', '')
    query_lang = detection.get('query_language', 'en')
    
    if query_lang == 'fr':
        return symptom
    
    # Translate to French
    french_symptom = translate_concept(symptom, query_lang, 'fr')
    return french_symptom


# ============================================================================
# TESTING HELPER (for debugging)
# ============================================================================

def test_detection():
    """Test the detector with sample queries"""
    test_queries = [
        ("fever in children", "en"),
        ("fièvre chez les enfants", "fr"),
        ("حمى عند الأطفال", "ar"),
        ("back pain relief cream", "en"),
        ("crème pour douleurs articulaires", "fr"),
        ("my baby has nausea", "en"),
        ("nausées chez le bébé", "fr"),
    ]
    
    detector = get_detector()
    
    for query, expected_lang in test_queries:
        print(f"\n{'='*60}")
        print(f"Query: {query}")
        print(f"Expected Language: {expected_lang}")
        
        detected_lang = detector.detect_language(query)
        print(f"Detected Language: {detected_lang} ✓" if detected_lang == expected_lang else f"Detected Language: {detected_lang} ✗")
        
        concepts = detector.detect_medical_concepts(query, detected_lang)
        print(f"Detected Concepts:")
        print(json.dumps(concepts, indent=2, ensure_ascii=False))
        
        keywords = detector.get_search_keywords_from_detection(concepts)
        print(f"Search Keywords: {keywords}")


if __name__ == "__main__":
    test_detection()
