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

def search_product_context(query: str, n_results: int = 3):
    results = collection.query(
        query_texts=[query],
        n_results=n_results
    )

    documents = results.get("documents", [[]])[0]

    # fusion en un seul texte
    context = "\n\n".join(documents)

    return context