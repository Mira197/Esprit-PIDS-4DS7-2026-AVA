"""
run_caption.py  —  ai_backend/services/BO4/run_caption.py
Usage: python run_caption.py <product> [language] [tone]

Pipeline : RAG (ChromaDB) -> Groq LLM -> stdout
stdout = caption text       (succès)
stdout = Product not found in database  (produit absent)
stderr = logs / erreurs     (jamais lu par Express comme output)
"""

import sys
import os

# ── Fix encoding Windows (cp1252 -> UTF-8) ───────────────────────────────────
# Sans ça, les emojis dans les captions Groq crashent sur Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# ── Résolution des chemins ───────────────────────────────────────────────────
script_dir   = os.path.dirname(os.path.abspath(__file__))
services_dir = os.path.dirname(script_dir)
ai_backend   = os.path.dirname(services_dir)
project_root = os.path.dirname(ai_backend)

from dotenv import load_dotenv
load_dotenv(os.path.join(project_root, ".env"))

for p in [project_root, ai_backend, services_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

def log(msg):
    """Log sur stderr uniquement — Express lit seulement stdout."""
    try:
        print(f"[run_caption] {msg}", file=sys.stderr, flush=True)
    except UnicodeEncodeError:
        safe = msg.encode("ascii", errors="replace").decode("ascii")
        print(f"[run_caption] {safe}", file=sys.stderr, flush=True)


def main():
    if len(sys.argv) < 2:
        print("Error: product name required", file=sys.stderr)
        sys.exit(1)

    product  = sys.argv[1].strip()
    language = sys.argv[2].strip() if len(sys.argv) > 2 else "français"
    tone     = sys.argv[3].strip() if len(sys.argv) > 3 else "Professionnel & inspirant"

    try:
        from BO4.bo4_rag_service import product_exists_in_rag, search_product_context

        log(f"Checking RAG for: '{product}'")
        exists = product_exists_in_rag(product)

        if not exists:
            log("Not found in RAG -> Product not found in database")
            print("Product not found in database", flush=True)
            sys.exit(0)

        context = search_product_context(product, n_results=3)
        log(f"RAG context retrieved ({len(context)} chars)")

        from BO4.BO4_caption_service import generate_instagram_caption

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            print("GROQ_API_KEY manquante dans .env", file=sys.stderr)
            sys.exit(1)

        result = generate_instagram_caption(
            product_name=product,
            api_key=api_key,
            tone=tone,
            langue=language,
            indication=context[:300] if context else "",
            benefice="Basé sur les données VITAL",
        )

        if result.get("success"):
            caption = result["caption"]
            log(f"Caption generated ({len(caption)} chars)")
            # Écrire sur stdout en UTF-8 (emojis inclus)
            sys.stdout.buffer.write((caption + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()
            sys.exit(0)
        else:
            log(f"LLM error: {result.get('error', 'unknown')}")
            sys.exit(1)

    except Exception as e:
        import traceback
        traceback.print_exc(file=sys.stderr)
        log(f"Exception: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()