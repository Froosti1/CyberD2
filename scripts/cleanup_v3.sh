#!/bin/bash
for p in $(pgrep -f "train_qlora.py"); do kill "$p" 2>/dev/null; done
for p in $(pgrep -f "run_v3"); do kill "$p" 2>/dev/null; done
sleep 4
pgrep -af "train_qlora|run_v3" | head -5
nvidia-smi --query-gpu=memory.used --format=csv,noheader
