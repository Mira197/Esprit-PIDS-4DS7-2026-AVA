# ai_backend/services/BO4/run_improve_caption.py
import sys
import os

# UTF-8 fix Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

script_dir   = os.path.dirname(os.path.abspath(__file__))
services_dir = os.path.dirname(script_dir)
ai_backend   = os.path.dirname(services_dir)
project_root = os.path.dirname(ai_backend)

from dotenv import load_dotenv
load_dotenv(os.path.join(project_root, ".env"))

for p in [project_root, ai_backend, services_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)


def main():
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print("EMPTY_INPUT", flush=True)
        sys.exit(0)

    caption  = sys.argv[1].strip()
    language = sys.argv[2].strip() if len(sys.argv) > 2 else "français"

    try:
        from BO4.BO4_caption_service import improve_caption

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            print("NO_API_KEY", flush=True)
            sys.exit(0)

        result = improve_caption(text=caption, api_key=api_key, langue=language)

        if result.get("success"):
            corrected = result.get("caption", "").strip()
            sys.stdout.buffer.write((corrected + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()
            sys.exit(0)
        else:
            print(f"LLM_ERROR: {result.get('error','')}", file=sys.stderr)
            print("LLM_ERROR", flush=True)
            sys.exit(0)

    except Exception as e:
        import traceback
        traceback.print_exc(file=sys.stderr)
        print("PYTHON_ERROR", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()