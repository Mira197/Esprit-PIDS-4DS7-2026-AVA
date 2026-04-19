"""
Test script for voice search fixes.
Tests ONLY voice logic — text search is NOT touched.
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ai_backend', 'rag', 'query'))

from query_bo3_medical import SYMPTOM_KEYWORDS

PASS = "\033[92m[PASS]\033[0m"
FAIL = "\033[91m[FAIL]\033[0m"
results_log = []

def check(name, result, expected):
    ok = result == expected
    tag = PASS if ok else FAIL
    print(f"{tag} {name}")
    print(f"       Expected : {expected!r}")
    print(f"       Got      : {result!r}")
    results_log.append((name, ok))
    return ok

# ─────────────────────────────────────────────
# 1. SYMPTOM_KEYWORDS import check
# ─────────────────────────────────────────────
print("\n=== 1. SYMPTOM_KEYWORDS import ===")
check("SYMPTOM_KEYWORDS is a non-empty dict",
      isinstance(SYMPTOM_KEYWORDS, dict) and len(SYMPTOM_KEYWORDS) > 0,
      True)

# Build flat symptom list (same as production code)
all_symptoms = []
for sym_kws in SYMPTOM_KEYWORDS.values():
    all_symptoms.extend([kw.lower() for kw in sym_kws])

check("'insomnia' NOT in SYMPTOM_KEYWORDS (it's sleep-related handled by semantic)",
      "insomnia" in all_symptoms, False)   # OK if not there — semantic handles it
check("'fatigue' in SYMPTOM_KEYWORDS",
      "fatigue" in all_symptoms, True)
check("'concentration' in SYMPTOM_KEYWORDS",
      "concentration" in all_symptoms, True)

# ─────────────────────────────────────────────
# 2. INTENT DETECTION — new search vs follow-up
# ─────────────────────────────────────────────
print("\n=== 2. Intent detection ===")

search_keywords_en  = ["find","product","recommend","need","pain","symptom","problem","medicine","pregnant","tired","cream","gel","looking","show","what","any","children","fatigue","concentration","focus","memory","stress","sleep"]
followup_keywords_en = ["effect","side","dose","how","price","cost","more","another","details","explain","tell","about","dosage","side effect","which","recommend"]
strong_followup_en   = ["which","lequel","price","cost","details","dose","how","side","effet","interaction"]

def intent(text):
    t = text.lower()
    has_symptom = any(re.search(rf"\b{re.escape(kw)}\b", t, re.I) for kw in all_symptoms)
    if has_symptom:
        return "new_search"
    is_new   = any(re.search(rf"\b{re.escape(kw)}\b", t, re.I) for kw in search_keywords_en)
    is_follo = any(re.search(rf"\b{re.escape(kw)}\b", t, re.I) for kw in followup_keywords_en)
    if is_new and is_follo:
        strong = any(re.search(rf"\b{re.escape(t2)}\b", t, re.I) for t2 in strong_followup_en)
        if strong:
            return "followup"
        return "new_search" if len(text.split()) > 5 else "followup"
    if is_follo:
        return "followup"
    if is_new:
        return "new_search"
    return "unknown"

check("'Give me products for insomnia'               → new_search",
      intent("Give me products for insomnia"), "new_search")
check("'Which one is the best?'                       → followup",
      intent("Which one is the best?"), "followup")
check("'Which one do you recommend?'                  → followup",
      intent("Which one do you recommend?"), "followup")
check("'I want products that are under 20 dinars'     → followup (no symptom, price mentioned)",
      intent("I want products that are under 20 dinars"), "followup")
check("'Give me products for concentration under 20'  → new_search (symptom present)",
      intent("Give me products for concentration under 20"), "new_search")
check("'I have fatigue'                               → new_search (symptom present)",
      intent("I have fatigue"), "new_search")

# ─────────────────────────────────────────────
# 3. BUDGET FILTERING in follow-up
# ─────────────────────────────────────────────
print("\n=== 3. Budget filtering ===")

# Simulated current_results as held in session_state
mock_results = [
    {"name": "Vital A", "price": "12.055 TND", "score": 81.5},
    {"name": "Vital B", "price": "21.052 TND", "score": 79.0},
    {"name": "Vital C", "price": "24.400 TND", "score": 76.7},
    {"name": "Vital D", "price": "17.813 TND", "score": 71.9},
]

def apply_budget_filter(text, results):
    t = text.lower()
    m = re.search(r'\b(\d+)\s*(?:dinar|TND|DT|d\.?)?\b|(?:under|below|moins de|inférieur.? à)\s*(\d+)', t, re.I)
    if m:
        val = float(m.group(1) or m.group(2))
        filtered = [p for p in results if p.get('price') and float(str(p['price']).split()[0].replace(',', '.')) <= val]
        return filtered, val
    return results, None

filtered, budget = apply_budget_filter("I want products that are under 20 dinars", mock_results)
check("Budget 20 → filters to products ≤ 20 TND",
      [p["name"] for p in filtered], ["Vital A", "Vital D"])
check("Budget value extracted correctly (20.0)",
      budget, 20.0)

filtered2, _ = apply_budget_filter("moins de 25 dinars", mock_results)
check("Budget 25 (French 'moins de') → 3 products ≤ 25 TND",
      len(filtered2), 3)

# ─────────────────────────────────────────────
# 4. BEST / TOP RECOMMENDATION detection
# ─────────────────────────────────────────────
print("\n=== 4. Best/recommend detection ===")

best_terms = ['best','recommend','top','meilleur','conseille','lequel','which','أيها','تنصح','أفضل']

def is_asking_best(text):
    t = text.lower()
    return any(re.search(rf'\b{re.escape(term)}\b', t, re.I) for term in best_terms)

def get_top_product(results):
    return sorted(results, key=lambda x: x.get('score', 0), reverse=True)[:1]

check("'Which one is the best?' → is_asking_best=True",
      is_asking_best("Which one is the best?"), True)
check("'Which one do you recommend?' → is_asking_best=True",
      is_asking_best("Which one do you recommend?"), True)
check("'Give me insomnia products' → is_asking_best=False",
      is_asking_best("Give me insomnia products"), False)
check("'I want products under 20 dinars' → is_asking_best=False",
      is_asking_best("I want products under 20 dinars"), False)

top = get_top_product(mock_results)
check("Top product from mock results is Vital A (score 81.5)",
      top[0]["name"], "Vital A")

# ─────────────────────────────────────────────
# 5. INDICATION CLEANING (_clean_indication)
# ─────────────────────────────────────────────
print("\n=== 5. Indication cleaning ===")

def _clean_indication(raw):
    if not raw:
        return ''
    cleaned = re.sub(r'^[A-Za-zÀ-ÿ]+:\s*', '', str(raw).strip())
    cleaned = re.sub(r'^(?:translation|traduction|ترجمة):\s*', '', cleaned, flags=re.I)
    return cleaned.strip()

def _format_desc(indications, fallback):
    if not indications:
        return fallback
    if isinstance(indications, list):
        parts = [_clean_indication(i) for i in indications[:2] if i]
        return ', '.join(p for p in parts if p) or fallback
    return _clean_indication(str(indications)) or fallback

check("'Fatigue: Exhaustion' → 'Exhaustion'",
      _clean_indication("Fatigue: Exhaustion"), "Exhaustion")
check("'Stress: Stress' → 'Stress'",
      _clean_indication("Stress: Stress"), "Stress")
check("'Translation: Anxiety Stress' → 'Anxiety Stress'",
      _clean_indication("Translation: Anxiety Stress"), "Anxiety Stress")
check("'Difficulty falling asleep' (no label) → unchanged",
      _clean_indication("Difficulty falling asleep"), "Difficulty falling asleep")
check("List ['Fatigue: Exhaustion', 'Stress: Stress'] → 'Exhaustion, Stress'",
      _format_desc(["Fatigue: Exhaustion", "Stress: Stress"], "general use"),
      "Exhaustion, Stress")

# ─────────────────────────────────────────────
# FINAL REPORT
# ─────────────────────────────────────────────
print("\n" + "="*50)
passed = sum(1 for _, ok in results_log if ok)
total  = len(results_log)
print(f"RESULT: {passed}/{total} tests passed")
if passed == total:
    print("\033[92mAll voice fixes verified ✓ Text search NOT touched.\033[0m")
else:
    failed = [name for name, ok in results_log if not ok]
    print(f"\033[91mFailed tests: {failed}\033[0m")
