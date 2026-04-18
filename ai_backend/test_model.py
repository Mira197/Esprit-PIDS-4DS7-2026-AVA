from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel
import torch

base_model_name = "asi/gpt-fr-cased-small"
model_path = "ai_backend/fine_tuned_model"

# tokenizer
tokenizer = AutoTokenizer.from_pretrained(base_model_name)

# base model
base_model = AutoModelForCausalLM.from_pretrained(base_model_name)

# 🔥 charger LoRA correctement
model = PeftModel.from_pretrained(base_model, model_path)

# mettre en eval
model.eval()

def test(text):
    prompt = f"""
Tu es un délégué médical expérimenté.

Un médecin dit :
{text}

Réponds en français professionnel avec :
- compréhension
- argument clinique
- bénéfice patient

Réponse :
"""

    inputs = tokenizer(prompt, return_tensors="pt")

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=120,
            do_sample=True,
            temperature=0.6,
            top_k=40,
            top_p=0.85,
            repetition_penalty=1.4,
            no_repeat_ngram_size=3
        )

    # ✅ CORRECT (fix bug response)
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # nettoyer sortie
    if "Réponse :" in response:
        response = response.split("Réponse :")[-1].strip()

    print("\n🧠 Réponse IA :\n")
    print(response)


# TEST
test("MÉDECIN: Le prix est trop élevé")