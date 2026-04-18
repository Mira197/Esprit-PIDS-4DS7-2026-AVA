import whisper
import sounddevice as sd
from scipy.io.wavfile import write
import os

# 🔥 FORCER FFMPEG (IMPORTANT)
os.environ["PATH"] += os.pathsep + r"C:\ffmpeg\bin"

# charger modèle
model = whisper.load_model("base")

def record_audio(duration=5, filename="audio.wav"):
    fs = 44100
    print("🎤 Parle maintenant...")

    audio = sd.rec(int(duration * fs), samplerate=fs, channels=1)
    sd.wait()

    write(filename, fs, audio)
    return filename

def speech_to_text():
    file = record_audio()

    print("🧠 Transcription...")

    result = model.transcribe(file, language="fr")

    print("📝 Texte :", result["text"])
    return result["text"]