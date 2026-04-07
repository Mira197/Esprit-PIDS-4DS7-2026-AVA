"""
ai_backend/rag/query/query_bo1_medical.py (retriever.py)
----------------
Module de récupération de contexte pertinent depuis ChromaDB.
Utilisé par app.py avant chaque appel LLM.
"""

import chromadb
from chromadb.utils import embedding_functions
from pathlib import Path

CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"
EMBED_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

_client = None
_emb_fn = None


def _get_client():
    global _client, _emb_fn
    if _client is None:
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        _emb_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=EMBED_MODEL
        )
    return _client, _emb_fn


def retrieve(query: str, collections: list[str] = None, n_results: int = 3) -> str:
    """
    Récupère les chunks les plus pertinents depuis ChromaDB.
    
    Args:
        query: La question/contexte de la conversation
        collections: Liste de collections à interroger (None = toutes)
        n_results: Nombre de résultats par collection
    
    Returns:
        Contexte formaté en string pour injection dans le prompt
    """
    client, emb_fn = _get_client()

    if collections is None:
        collections = ["products", "scripts", "methodology", "competence_levels"]

    results = []
    for col_name in collections:
        try:
            col = client.get_collection(name=col_name, embedding_function=emb_fn)
            res = col.query(query_texts=[query], n_results=n_results)
            for doc, meta in zip(res["documents"][0], res["metadatas"][0]):
                results.append({
                    "source": meta.get("source", col_name),
                    "type": meta.get("type", ""),
                    "content": doc,
                })
        except Exception as e:
            print(f"  ⚠️ Erreur collection '{col_name}': {e}")

    if not results:
        return ""

    # Formater le contexte
    context = "=== CONTEXTE PRODUITS & MÉTHODOLOGIE VITAL SA ===\n\n"
    for i, r in enumerate(results, 1):
        context += f"[Source: {r['source']} | Type: {r['type']}]\n"
        context += r["content"] + "\n\n"

    return context


def retrieve_product(product_name: str) -> str:
    """Récupère les infos d'un produit spécifique par son nom."""
    return retrieve(
        query=f"produit {product_name} indication bénéfice composition posologie",
        collections=["products", "scripts"],
        n_results=2,
    )


def retrieve_methodology(topic: str) -> str:
    """Récupère la méthodologie pertinente (objection, closing, etc.)."""
    return retrieve(
        query=topic,
        collections=["methodology", "competence_levels"],
        n_results=3,
    )
