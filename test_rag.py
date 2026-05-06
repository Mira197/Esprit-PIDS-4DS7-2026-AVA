import sys
sys.path.insert(0, "D:/AVA")
from ai_backend.rag.query.query_bo1_medical import retrieve

result = retrieve("Fersang fer fatigue", n_results=2)
print(result if result else "❌ RAG vide ou erreur")