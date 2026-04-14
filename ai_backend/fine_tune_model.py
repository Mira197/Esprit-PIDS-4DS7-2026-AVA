import json
import torch
from datasets import Dataset
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    Trainer
)
from peft import LoraConfig, get_peft_model

# =========================
# DEVICE
# =========================
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"🚀 Using device: {device}")

# =========================
# MODEL
# =========================
MODEL_NAME = "microsoft/phi-2"

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

# ⚠️ fix padding
tokenizer.pad_token = tokenizer.eos_token

model = AutoModelForCausalLM.from_pretrained(MODEL_NAME)

if device == "cuda":
    model = model.to(device)

# =========================
# LOAD DATASET
# =========================
with open("ai_backend/fine_tune_data.json", "r", encoding="utf-8") as f:
    data = json.load(f)

dataset = Dataset.from_list(data)

# =========================
# FORMAT DATA
# =========================
def format_example(example):
    prompt = f"""### ROLE:
Délégué médical expert

### CONTEXTE:
{example['input']}

### OBJECTIF:
Répondre à l'objection du médecin

### RÉPONSE:
{example['output']}"""

    tokens = tokenizer(
        prompt,
        truncation=True,
        padding="max_length",
        max_length=256
    )

    tokens["labels"] = tokens["input_ids"].copy()
    return tokens

dataset = dataset.map(format_example)

# =========================
# LORA CONFIG
# =========================
lora_config = LoraConfig(
    r=8,
    lora_alpha=16,
    target_modules=["q_proj", "v_proj"],
    lora_dropout=0.1,
    bias="none"
)

model = get_peft_model(model, lora_config)

# =========================
# TRAINING CONFIG
# =========================
training_args = TrainingArguments(
    output_dir="ai_backend/fine_tuned_model",

    per_device_train_batch_size=1,  # stable CPU
    num_train_epochs=1,             # test rapide

    logging_steps=10,
    dataloader_pin_memory=False,

    fp16=(device == "cuda"),
    gradient_accumulation_steps=2,

    learning_rate=2e-4,
    save_strategy="epoch",

    report_to="none"
)

# =========================
# TRAINER
# =========================
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=dataset
)

# =========================
# TRAIN
# =========================
print("🔥 Starting training...")
trainer.train()

# =========================
# SAVE MODEL
# =========================
model.save_pretrained("ai_backend/fine_tuned_model")
tokenizer.save_pretrained("ai_backend/fine_tuned_model")

print("✅ Fine-tuning terminé avec succès !")