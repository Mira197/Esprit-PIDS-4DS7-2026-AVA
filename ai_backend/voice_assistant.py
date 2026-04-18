from speech_to_text import speech_to_text
from text_to_speech import speak
from services.rag_service import rag_query
def run_voice_assistant():
    # 🎤 input voix
    user_input = speech_to_text()

    # 🤖 IA
    response = generate_response(user_input)

    print("\n🧠 Réponse IA :\n", response)

    # 🔊 output voix
    speak(response)


if __name__ == "__main__":
    run_voice_assistant()