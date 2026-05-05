# ai_backend/services/BO4/bo4_flux_service.py

import os

try:
    from gradio_client import Client, handle_file
    GRADIO_AVAILABLE = True
except ImportError:
    GRADIO_AVAILABLE = False


SPACE_ID = "multimodalart/stable-diffusion-img2img"


def get_client():
    if not GRADIO_AVAILABLE:
        raise ImportError("❌ gradio_client not installed. Run: pip install gradio_client")

    return Client(SPACE_ID)


def show_api():
    client = get_client()
    return client.view_api()


def generate_relooked_product_image(image_path, prompt):
    client = get_client()

    try:
        result = client.predict(
            prompt,
            handle_file(image_path),
            0.5,  # strength
            api_name="/predict"
        )

        return result

    except Exception as e:
        return f"❌ Flux Error: {str(e)}"