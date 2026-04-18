import json
import torch
from datasets import Dataset
from transformers import AutoTokenizer, AutoModelForCausalLM, TrainingArguments, Trainer
from peft import LoraConfig, get_peft_model

# =========================
# CONFIG
# =========================
MODEL_NAME = "asi/gpt-fr-cased-small"
DATA_PATH = "ai_backend/fine_tune_data.json"
OUTPUT_DIR = "ai_backend/fine_tuned_model"
MAX_LENGTH = 256

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"🚀 Using device: {device}")

# =========================
# TOKENIZER + MODEL
# =========================
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
tokenizer.pad_token = tokenizer.eos_token

model = AutoModelForCausalLM.from_pretrained(MODEL_NAME)

if device == "cuda":
    model = model.to(device)

# =========================
# LOAD DATA
# =========================
with open(DATA_PATH, "r", encoding="utf-8") as f:
    raw_data = json.load(f)

dataset = Dataset.from_list(raw_data)

# =========================
# FORMAT DATA
# =========================
def format_example(example):
    prompt = f"""### Instruction:
{example['input']}

### Réponse:
{example['output']}"""

    tokens = tokenizer(
        prompt,
        truncation=True,
        padding="max_length",
        max_length=MAX_LENGTH
    )
    tokens["labels"] = tokens["input_ids"].copy()
    return tokens

dataset = dataset.map(format_example)

# =========================
# LORA
# =========================
lora_config = LoraConfig(
    r=8,
    lora_alpha=16,
    target_modules=["c_attn"],
    lora_dropout=0.1,
    bias="none"
)

model = get_peft_model(model, lora_config)

# =========================
# TRAINING
# =========================
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    per_device_train_batch_size=1,
    gradient_accumulation_steps=2,
    num_train_epochs=3,
    learning_rate=2e-4,
    logging_steps=10,
    save_strategy="epoch",
    dataloader_pin_memory=False,
    fp16=(device == "cuda"),
    report_to="none"
)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=dataset
)

print("🔥 Starting training...")
trainer.train()

# =========================
# SAVE
# =========================
model.save_pretrained(OUTPUT_DIR)
tokenizer.save_pretrained(OUTPUT_DIR)

print("✅ Fine-tuning terminé avec succès !")