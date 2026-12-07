#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QLoRA-дообучение GLM-4.7-Flash на корпусе собственных траекторий агента.

- 4-bit NF4 загрузка базовой модели (bitsandbytes)
- LoRA только на attention (q/k/v/o) + shared_experts, чтобы адаптер остался компактным
- loss только на токенах ответов ассистента (маскирование по char-offset)
- сохранение адаптера + токенизатора, лог метрик в JSONL
"""
import argparse, json, math, os, re, sys, time

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch
from datasets import load_dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
                          Trainer, TrainingArguments, set_seed)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def render_and_mask(tok, messages, max_len):
    """Возвращает input_ids и labels, где -100 всё, кроме ответов assistant."""
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    ids, offs = enc["input_ids"], enc["offset_mapping"]

    spans = []
    cursor = 0
    for m in messages:
        if m["role"] != "assistant":
            continue
        content = m.get("content") or ""
        if content:
            i = text.find(content, cursor)
            if i < 0:
                # шаблон мог изменить пробелы — ищем по первым 60 символам
                probe = content[:60]
                i = text.find(probe, cursor) if probe else -1
            if i >= 0:
                spans.append((i, i + len(content)))
                cursor = i + len(content)
        # tool_calls рендерятся шаблоном как <tool_call>name<arg_key>..</arg_key>
        # <arg_value>..</arg_value></tool_call>; строковые значения идут без
        # кавычек, поэтому блок восстанавливается точно и попадает в loss.
        # Блоки вызовов берём из отрендеренного текста как есть: шаблон
        # сериализует аргументы по-своему (JSON для списков/словарей), и
        # ручная сборка строки не совпадала — вызовы выпадали из loss.
        while True:
            j = text.find("<tool_call>", cursor)
            if j < 0:
                break
            k = text.find("</tool_call>", j)
            if k < 0:
                break
            k += len("</tool_call>")
            spans.append((j, k))
            cursor = k

    labels = []
    for (s, e), tid in zip(offs, ids):
        labels.append(tid if any(s >= a and e <= b and e > a for a, b in spans) else -100)

    ids, labels = ids[:max_len], labels[:max_len]
    if all(l == -100 for l in labels):
        return None
    return {"input_ids": ids, "labels": labels, "attention_mask": [1] * len(ids)}


class Collator:
    def __init__(self, pad_id):
        self.pad_id = pad_id

    def __call__(self, feats):
        n = max(len(f["input_ids"]) for f in feats)
        input_ids, labels, attn = [], [], []
        for f in feats:
            p = n - len(f["input_ids"])
            input_ids.append(f["input_ids"] + [self.pad_id] * p)
            labels.append(f["labels"] + [-100] * p)
            attn.append(f["attention_mask"] + [0] * p)
        return {"input_ids": torch.tensor(input_ids), "labels": torch.tensor(labels),
                "attention_mask": torch.tensor(attn)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="/root/hf/GLM-4.7-Flash")
    ap.add_argument("--train", default="/root/datasets/own/train.jsonl")
    ap.add_argument("--val", default="/root/datasets/own/val.jsonl")
    ap.add_argument("--out", default="/root/train/glm47flash-lora")
    ap.add_argument("--max-len", type=int, default=3072)
    ap.add_argument("--epochs", type=float, default=12.0)
    ap.add_argument("--lr", type=float, default=8e-5)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--accum", type=int, default=2)
    ap.add_argument("--lora-r", type=int, default=32)
    ap.add_argument("--lora-alpha", type=int, default=64)
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--no-4bit", action="store_true")
    ap.add_argument("--attn-only", action="store_true", default=True)
    ap.add_argument("--gpu", default="0")
    a = ap.parse_args()

    set_seed(42)
    log(f"CUDA_VISIBLE_DEVICES={a.gpu} torch={torch.__version__} cuda={torch.cuda.is_available()}")
    tok = AutoTokenizer.from_pretrained(a.model, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    ds = load_dataset("json", data_files={"train": a.train, "validation": a.val})
    log(f"dataset train={len(ds['train'])} val={len(ds['validation'])}")

    def prep(r):
        out = render_and_mask(tok, r["messages"], a.max_len)
        return out if out else {"input_ids": [], "labels": [], "attention_mask": []}

    ds = ds.map(prep, remove_columns=ds["train"].column_names, desc="tokenize")
    ds = ds.filter(lambda r: len(r["input_ids"]) > 8)
    log(f"after filter train={len(ds['train'])} val={len(ds['validation'])}")
    if len(ds["train"]) == 0:
        log("FATAL: пустой train после маскирования")
        sys.exit(2)

    import transformers as _tf
    _major = int(_tf.__version__.split(".")[0])
    n_gpu = torch.cuda.device_count()
    free_mib = {}
    for _i in range(n_gpu):
        try:
            _free = torch.cuda.mem_get_info(_i)[0] // (1024 ** 2)
        except Exception:  # noqa: BLE001
            _free = 21000
        free_mib[_i] = max(4096, int(_free) - 1200)
    log("max_memory MiB=%s" % free_mib)
    load_kw = {"trust_remote_code": False,
               "device_map": "auto" if n_gpu > 1 else {"": 0},
               "max_memory": {i: "%dMiB" % m for i, m in free_mib.items()}}
    load_kw["dtype" if _major >= 5 else "torch_dtype"] = torch.bfloat16
    if not a.no_4bit:
        load_kw["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_quant_storage=torch.uint8)
    log("loading model...")
    model = AutoModelForCausalLM.from_pretrained(a.model, **load_kw)
    torch.cuda.empty_cache()
    try:
        log(f"footprint={model.get_memory_footprint()/1024**3:.1f}GiB")
        for n, m in model.named_modules():
            if n.endswith("q_b_proj"):
                log(f"q_b_proj -> {type(m).__name__}")
                break
    except Exception as e:
        log(f"diag err {e}")
    model.config.use_cache = False
    if not a.no_4bit:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    model.enable_input_require_grads()
    torch.cuda.empty_cache()

    # GLM-4.7-Flash: MLA-внимание (q_a/q_b/kv_a/kv_b), обычных q_proj/k_proj нет
    targets = ["q_a_proj", "q_b_proj", "kv_a_proj_with_mqa", "kv_b_proj", "o_proj",
               "shared_experts.gate_proj", "shared_experts.up_proj", "shared_experts.down_proj"]
    found = sorted({n.split(".")[-1] for n, _ in model.named_modules()
                    if any(n.endswith(t) for t in targets)})
    log(f"lora targets resolved: {found}")
    if not found:
        log("FATAL: ни один target_module не найден")
        sys.exit(5)
    cfg = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=0.05,
                     bias="none", task_type="CAUSAL_LM", target_modules=targets)
    model = get_peft_model(model, cfg)
    model.print_trainable_parameters()
    torch.cuda.empty_cache()

    targs = TrainingArguments(
        output_dir=a.out, num_train_epochs=a.epochs, max_steps=a.max_steps,
        per_device_train_batch_size=a.bs, gradient_accumulation_steps=a.accum,
        per_device_eval_batch_size=1, learning_rate=a.lr, lr_scheduler_type="cosine",
        warmup_steps=20, logging_steps=1, save_strategy="epoch", eval_strategy="epoch",
        bf16=True, gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
        optim="paged_adamw_8bit", report_to=[], save_total_limit=2,
        load_best_model_at_end=True, metric_for_best_model="eval_loss", greater_is_better=False,
        dataloader_pin_memory=False, remove_unused_columns=False)

    trainer = Trainer(model=model, args=targs, train_dataset=ds["train"],
                      eval_dataset=ds["validation"], data_collator=Collator(tok.pad_token_id))
    log("train start")
    res = trainer.train()
    log(f"train done loss={res.training_loss:.4f} steps={res.global_step}")
    met = {k: v for k, v in res.metrics.items()}
    ev = trainer.evaluate()
    met.update({f"eval_{k}": v for k, v in ev.items()})
    model.save_pretrained(a.out)
    tok.save_pretrained(a.out)
    met.update({"lora_r": a.lora_r, "epochs": a.epochs, "max_len": a.max_len,
                "train_examples": len(ds["train"]), "val_examples": len(ds["validation"])})
    json.dump(met, open(os.path.join(a.out, "metrics.json"), "w"), indent=2)
    log("METRICS " + json.dumps(met))


if __name__ == "__main__":
    main()
