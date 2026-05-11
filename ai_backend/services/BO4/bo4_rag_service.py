# services/BO4/bo4_rag_service.py
import re
import sys
import os
import chromadb
from chromadb.utils import embedding_functions

CHROMA_DIR = "ai_backend/rag/chroma_db"

EMBED_MODEL = "BAAI/bge-m3"
embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
client = chromadb.PersistentClient(path=CHROMA_DIR)

collection = client.get_or_create_collection(name="products")

# ── stderr logger safe pour Windows (pas d'emojis, encoding UTF-8 forcé) ─────
def _log(msg: str):
    """Écrit sur stderr uniquement — jamais sur stdout (lu par Express)."""
    try:
        print(f"[RAG] {msg}", file=sys.stderr, flush=True)
    except UnicodeEncodeError:
        # Windows cp1252 : retirer les caractères non-ASCII
        safe = msg.encode("ascii", errors="replace").decode("ascii")
        print(f"[RAG] {safe}", file=sys.stderr, flush=True)


def search_product_context(query: str, n_results: int = 3) -> str:
    query_embedding = embedding_function([query])[0]
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results
    )
    documents = results.get("documents", [[]])[0]
    return "\n\n".join(documents)


def _tokenize(text: str) -> set:
    STOPWORDS = {
        "ml", "mg", "g", "l", "le", "la", "les", "de", "du", "des",
        "un", "une", "et", "en", "vital", "sa", "the", "for",
        "sol", "solution", "spray", "creme", "cream", "lotion"
    }
    words = re.findall(r"[a-zA-Z\xc0-\xff0-9]+", text.lower())
    return {w for w in words if len(w) >= 3 and w not in STOPWORDS}


def product_exists_in_rag(product_name: str) -> bool:
    try:
        user_tokens = _tokenize(product_name)
        _log(f"LOOKUP: '{product_name}' | tokens={user_tokens}")

        all_docs = collection.get(include=["metadatas", "documents"])
        metadatas = all_docs.get("metadatas", [])
        documents  = all_docs.get("documents", [])

        _log(f"total docs in 'products' collection: {len(metadatas)}")

        # Strategy 1 : token match sur toutes les valeurs metadata
        for i, meta in enumerate(metadatas):
            if not meta:
                continue
            all_values = " ".join(str(v) for v in meta.values() if v)
            rag_tokens = _tokenize(all_values)
            common = user_tokens & rag_tokens
            if common:
                _log(f"Token match | meta={meta} | common={common}")
                return True

        # Strategy 2 : token match sur le texte brut du document
        for doc in documents:
            if not doc:
                continue
            doc_tokens = _tokenize(doc[:500])
            common = user_tokens & doc_tokens
            if common:
                _log(f"Doc-text match | common={common}")
                return True

        # Strategy 3 : fallback sémantique
        query_embedding = embedding_function([product_name])[0]
        semantic = collection.query(
            query_embeddings=[query_embedding],
            n_results=3,
            include=["distances", "metadatas"]
        )
        distances = semantic.get("distances", [[]])[0]
        metas     = semantic.get("metadatas", [[]])[0]

        for dist, meta in zip(distances, metas):
            _log(f"semantic: dist={dist:.4f} | meta={meta}")
            if dist < 0.5:
                _log("Semantic match found")
                return True

        _log(f"No match for '{product_name}'")
        return False

    except Exception as e:
        import traceback
        # Écrire l'erreur sur stderr — jamais sur stdout
        try:
            print(f"[RAG ERROR] {e}", file=sys.stderr, flush=True)
            traceback.print_exc(file=sys.stderr)
        except Exception:
            pass
        return False