#!/bin/bash
# Measure four models on the CLEAN bench, after v33 finishes.
#
# Why a separate run: bench_brain.TASKS turned out to overlap with the training
# corpus (10 of 20 tasks; S1/S2 identical strings), so the old numbers partly
# measured memorisation. The clean bench has verified maximum similarity 0.28
# against every corpus, i.e. no task is learnable from the data.
#
# Four points on one ruler:
#   glm-4.7-flash:latest        base model, never fine-tuned  -> the floor
#   glm-4.7-flash-cyber:latest  champion v26                 -> the bar to beat
#   glm-4.7-flash-ft:v32        control corpus (385 records)
#   glm-4.7-flash-ft:v33        knowledge corpus (6 385 records)
set -u
LOG=/root/chain_clean.log
: > "$LOG"
echo "chain_clean start $(date -u)" | tee -a "$LOG"

# wait for v33 (training + its own bench) to finish, bounded to ~3 h
for i in $(seq 1 360); do
  [ -f /root/v33.done ] && break
  [ -f /root/v33.fail ] && { echo "v33 FAILED - замер всё равно делаем" | tee -a "$LOG"; break; }
  sleep 30
done
echo "v33 marker: $(ls /root/v33.done 2>/dev/null || echo НЕТ) $(date -u)" | tee -a "$LOG"

# free the GPUs from whatever ollama kept warm
for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
sleep 10
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader | tee -a "$LOG"

cd /root || exit 1
python3 /root/bench_clean.py \
  --models glm-4.7-flash:latest glm-4.7-flash-cyber:latest \
           glm-4.7-flash-ft:v32 glm-4.7-flash-ft:v33 \
  --runs 2 --num-predict 512 --outdir /root/evidence/clean \
  >>"$LOG" 2>&1

touch /root/chain_clean.done
echo "chain_clean end $(date -u)" | tee -a "$LOG"
