#services/BO4/bo4_rag_service.py
import re
import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

CHROMA_DIR = "ai_backend/rag/chroma_db"

embedding_function = DefaultEmbeddingFunction()

client = chromadb.PersistentClient(path=CHROMA_DIR)

# ✅ FIXED: use "products" collection (not "global_docs")
collection = client.get_or_create_collection(
    name="products",
    embedding_function=embedding_function
)


def search_product_context(query: str, n_results: int = 3) -> str:
    results = collection.query(
        query_texts=[query],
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
        print(f"\n[RAG] LOOKUP: '{product_name}' | tokens={user_tokens}")

        all_docs = collection.get(include=["metadatas", "documents"])
        metadatas = all_docs.get("metadatas", [])
        documents  = all_docs.get("documents", [])

        print(f"[RAG] total docs in 'products' collection: {len(metadatas)}")

        # Strategy 1: token match across ALL metadata values
        # Handles "produit", "name", "product", or any future key
        for i, meta in enumerate(metadatas):
            if not meta:
                continue
            all_values = " ".join(str(v) for v in meta.values() if v)
            rag_tokens = _tokenize(all_values)
            common = user_tokens & rag_tokens
            if common:
                print(f"[RAG] ✅ Token match | meta={meta} | common={common}")
                return True

        # Strategy 2: token match on raw document text
        for i, doc in enumerate(documents):
            if not doc:
                continue
            doc_tokens = _tokenize(doc[:500])
            common = user_tokens & doc_tokens
            if common:
                print(f"[RAG] ✅ Doc-text match | common={common}")
                return True

        # Strategy 3: semantic fallback
        semantic = collection.query(
            query_texts=[product_name],
            n_results=3,
            include=["distances", "metadatas"]
        )
        distances = semantic.get("distances", [[]])[0]
        metas     = semantic.get("metadatas", [[]])[0]

        for dist, meta in zip(distances, metas):
            print(f"[RAG] semantic: dist={dist:.4f} | meta={meta}")
            if dist < 0.5:
                print(f"[RAG] ✅ Semantic match")
                return True

        print(f"[RAG] ❌ No match for '{product_name}'")
        return False

    except Exception as e:
        import traceback
        print(f"[RAG ERROR] {e}")
        traceback.print_exc()
        return False