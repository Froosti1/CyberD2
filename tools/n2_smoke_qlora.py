#!/usr/bin/env python3
"""Prove the QLoRA path works on this box before downloading 62 GB of weights.

Uses a tiny real model: 4-bit load -> LoRA attach -> 8 training steps -> save adapter.
"""
import json
import os
import time

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import (AutoModelForCausalLM, AutoTokenizer,
                          BitsAndBytesConfig, DataCollatorForLanguageModeling,
                          Trainer, TrainingArguments)

MODEL = os.environ.get("SMOKE_MODEL", "Qwen/Qwen3-0.6B")
OUT = "/root/smoke-qlora"

print("torch", torch.__version__, "cuda", torch.cuda.is_available(),
      "gpus", torch.cuda.device_count(), flush=True)

tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
if tok.pad_token is None:
    tok.pad_token = tok.eos_token

bnb = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)

t0 = time.time()
model = AutoModelForCausalLM.from_pretrained(
    MODEL, quantization_config=bnb, device_map={"": 0},
    torch_dtype=torch.bfloat16, trust_remote_code=True,
)
print("loaded 4bit in %.1fs, mem=%.2f GiB"
      % (time.time() - t0, torch.cuda.memory_allocated() / 1024**3), flush=True)

model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
lora = LoraConfig(
    r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
)
model = get_peft_model(model, lora)
model.print_trainable_parameters()

rows = [
    {"text": "### Задача\nПроверь отражённый XSS в параметре min.\n### Ответ\nПодтверждено: payload отражён в атрибуте value, 9 вхождений против 0."},
    {"text": "### Задача\nПосчитай вхождения onmouseover в двух файлах.\n### Ответ\ngrep -c baseline.html ; grep -c exploit.html — раздельно, без &&."},
] * 64

ds = Dataset.from_list(rows)


def encode(batch):
    out = tok(batch["text"], truncation=True, max_length=512, padding="max_length")
    out["labels"] = [list(x) for x in out["input_ids"]]
    return out


ds = ds.map(encode, batched=True, remove_columns=["text"])
ds.set_format("torch")

args = TrainingArguments(
    output_dir=OUT + "/ckpt",
    per_device_train_batch_size=2,
    gradient_accumulation_steps=2,
    max_steps=8,
    logging_steps=1,
    learning_rate=2e-4,
    bf16=True,
    gradient_checkpointing=True,
    save_strategy="no",
    report_to=[],
    optim="paged_adamw_8bit",
)
trainer = Trainer(
    model=model, args=args, train_dataset=ds,
    data_collator=DataCollatorForLanguageModeling(tok, mlm=False),
)

t0 = time.time()
res = trainer.train()
dt = time.time() - t0

model.save_pretrained(OUT)
files = sorted(os.listdir(OUT))
size = sum(os.path.getsize(os.path.join(OUT, f)) for f in files if os.path.isfile(os.path.join(OUT, f)))

print(json.dumps({
    "smoke": "ok",
    "model": MODEL,
    "train_seconds": round(dt, 1),
    "final_loss": round(res.training_loss, 4),
    "peak_vram_gib": round(torch.cuda.max_memory_allocated() / 1024**3, 2),
    "adapter_dir": OUT,
    "adapter_bytes": size,
    "adapter_files": files[:6],
}, ensure_ascii=False, indent=1))
