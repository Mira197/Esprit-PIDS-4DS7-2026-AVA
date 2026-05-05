"""
reingest_bge_m3.py
------------------
Re-indexes the VITAL products collection using BAAI/bge-m3 for high precision.
"""

import json
import chromadb
from chromadb.utils import embedding_functions
from pathlib import Path
import os

# ── Config ───────────────────────────────────────────────────────────────────
DATA_DIR = Path(__file__).parent.parent.parent / "data"
CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"

# Perfect Embedding model
EMBED_MODEL = "BAAI/bge-m3"

print(f"Initializing Re-ingestion with {EMBED_MODEL}...")

# ── ChromaDB client ───────────────────────────────────────────────────────────
client = chromadb.PersistentClient(path=str(CHROMA_DIR))
emb_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name=EMBED_MODEL
)

def reingest():
    # Delete old collection to ensure clean start with new embeddings
    collection_name = "products"
    try:
        client.delete_collection(collection_name)
        print(f"Deleted old '{collection_name}' collection.")
    except Exception as e:
        print(f"Collection '{collection_name}' does not exist or could not be deleted: {e}")

    col = client.get_or_create_collection(
        name=collection_name,
        embedding_function=emb_fn,
        metadata={"hnsw:space": "cosine"}
    )

    products_path = DATA_DIR / "parapharmacie_vital_final_v2.json"
    if not products_path.exists():
        print(f"Product JSON not found at {products_path}")
        return

    with open(products_path, encoding="utf-8") as f:
        products = json.load(f)

    print(f"Processing {len(products)} products...")

    docs, ids, metas = [], [], []

    for i, p in enumerate(products):
        benefices = p.get("benefices", p.get("highlights", []))
        if isinstance(benefices, list):
            benefices_str = ", ".join([str(b) for b in benefices if b])
        else:
            benefices_str = str(benefices)

        def to_list_str(val) -> str:
            if isinstance(val, list):
                return ", ".join([str(v) for v in val if v])
            return str(val) if val else ""

        text = f"""Product: {p.get('name', '')}
Indications: {to_list_str(p.get('indications', []))}
Type: {to_list_str(p.get('type_medical', []))}
Benefits: {benefices_str}
Composition: {to_list_str(p.get('compositions', []))}
"""
        docs.append(text)
        ids.append(f"prod_{i}")
        # Safe metadata: ensure all values are strings for ChromaDB compatibility
        meta = {
            "name": str(p.get("name", f"product_{i}")),
            "produit": str(p.get("name", f"product_{i}")),
            "gamme": str(p.get("gamme", "")),
            "type": "product"
        }
        metas.append(meta)

    # Batch add to Chroma
    batch_size = 50
    for i in range(0, len(docs), batch_size):
        end = min(i + batch_size, len(docs))
        col.add(
            documents=docs[i:end],
            ids=ids[i:end],
            metadatas=metas[i:end]
        )
        print(f"  Added batch {i//batch_size + 1}/{(len(docs)-1)//batch_size + 1}")

    print(f"Re-ingestion complete! {len(docs)} products indexed in '{collection_name}'.")

if __name__ == "__main__":
    reingest()
