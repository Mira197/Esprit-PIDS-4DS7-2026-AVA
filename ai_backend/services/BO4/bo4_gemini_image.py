import google.generativeai as genai
from PIL import Image
import os

# 🔑 configure API
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

def generate_gemini_image(image_path, prompt):

    model = genai.GenerativeModel("gemini-1.5-pro")

    img = Image.open(image_path)

    response = model.generate_content(
        [prompt, img]
    )

    return response.text  # ⚠️ parfois texte ou lien selon modèle