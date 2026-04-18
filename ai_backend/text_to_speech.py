import pyttsx3

engine = pyttsx3.init()

# config voix
engine.setProperty("rate", 160)
engine.setProperty("volume", 1.0)

def speak(text):
    print("🔊 Réponse vocale...")
    engine.say(text)
    engine.runAndWait()