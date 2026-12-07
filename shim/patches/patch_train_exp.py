#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""train_exp.sh: остановка ollama на время обучения.

Причина: 03.12 загрузка v43 упала с torch.OutOfMemoryError на GPU 2 —
`glm-4.7-flash-cyber` был загружен с keep_alive 28 минут и держал 6.65 ГБ,
а MergeModulelist для experts.gate_up_proj требовал ещё 384 МБ.

Патч: после ожидания VRAM ollama останавливается (и снимаются llama-server),
перед шагом 5 (`ollama create`) поднимается обратно.
"""
import shutil
import sys
import time

SRC = "/root/train_exp.sh"
MARK = "=== 0b. stop ollama"

STOP = '''echo "=== 0b. stop ollama during training ===" | tee -a "$LOG"
for m in $(ollama ps 2>/dev/null | tail -n +2 | awk '{print $1}'); do
  ollama stop "$m" 2>/dev/null
done
systemctl stop ollama 2>/dev/null || true
pkill -f llama-server 2>/dev/null || true
sleep 10
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader | tee -a "$LOG"

'''

START = '''echo "=== 4b. start ollama ===" | tee -a "$LOG"
systemctl start ollama || fail "ollama start"
sleep 12
ollama list | head -2 | tee -a "$LOG"

'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if MARK in src:
        print("уже пропатчен")
        return 0
    a = 'echo "=== 1. train on $DS ===" | tee -a "$LOG"'
    b = 'echo "=== 5. tag with champion sampling ===" | tee -a "$LOG"'
    if a not in src or b not in src:
        print("НЕ НАЙДЕНЫ якоря")
        return 1
    src = src.replace(a, STOP + a, 1)
    src = src.replace(b, START + b, 1)
    bak = SRC + ".bak-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    return 0


if __name__ == "__main__":
    sys.exit(main())
