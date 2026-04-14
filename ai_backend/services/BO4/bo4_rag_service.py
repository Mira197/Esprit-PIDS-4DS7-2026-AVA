#services/BO4/bo4_rag_service.py
import chromadb
from chromadb.utils import embedding_functions

CHROMA_DIR = "ai_backend/rag/chroma_db"

embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="paraphrase-multilingual-MiniLM-L12-v2"
)

client = chromadb.PersistentClient(path=CHROMA_DIR)

collection = client.get_or_create_collection(
    name="global_docs",
    embedding_function=embedding_function
)

# 🔍 récupérer contexte produit
def search_product_context(query: str, n_results: int = 3):
    results = collection.query(
        query_texts=[query],
        n_results=n_results
    )

    documents = results.get("documents", [[]])[0]
    context = "\n\n".join(documents)

    return context


# 🔥 AJOUT IMPORTANT
def product_exists_in_rag(product_name: str) -> bool:
    try:
        results = collection.query(
            query_texts=[product_name],
            n_results=1,
            include=["documents", "distances", "metadatas"]
        )

        documents = results.get("documents", [[]])[0]
        distances = results.get("distances", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]

        # 🔥 vérifier similarité avec seuil strict
        if documents and distances:
            score = distances[0]
            print(f"[RAG DEBUG] query='{product_name}' | score={score:.4f} | doc_preview={documents[0][:80]}")

            # ✅ Seuil strict : accepte uniquement les correspondances proches
            # Distance cosine : 0 = identique, 2 = opposé
            # < 0.3 = très proche (quasi même produit)
            if score < 0.3:
                return True

            # 🔍 Vérification bonus : le nom du produit apparaît-il dans le document ?
            doc_lower = documents[0].lower()
            query_lower = product_name.lower()
            if query_lower in doc_lower:
                return True

        return False

    except Exception as e:
        print("RAG ERROR:", e)
        return False