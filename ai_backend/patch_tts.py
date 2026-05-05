import sys
import asyncio
file_path = r'c:\Users\elkou\OneDrive\Bureau\AVA\ai_backend\rag\query\query_bo3_medical.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

old_code = """    def text_to_speech(self, text, lang="fr"):
        \"\"\"Synchronous wrapper for text to speech\"\"\"
        return asyncio.run(self._async_text_to_speech(text, lang))"""

new_code = """    def text_to_speech(self, text, lang="fr"):
        \"\"\"Synchronous wrapper for text to speech with loop safety\"\"\"
        try:
            # Try running in the current thread (works if no loop is running)
            return asyncio.run(self._async_text_to_speech(text, lang))
        except RuntimeError:
            # Fallback: Run in a separate thread to avoid 'loop already running' error
            import threading
            result = [None]
            def _run():
                try:
                    result[0] = asyncio.run(self._async_text_to_speech(text, lang))
                except Exception as e:
                    print(f"[ERROR] Threaded TTS failed: {e}")
            t = threading.Thread(target=_run)
            t.start()
            t.join()
            return result[0]"""

if old_code in content:
    content = content.replace(old_code, new_code)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Successfully patched text_to_speech")
else:
    print("Could not find old_code for patching")
