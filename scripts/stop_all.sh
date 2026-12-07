#!/bin/bash
# Stop every task-owned job on the stand, and nothing else.
#
# Why a script and not pkill -f: the pattern would appear in the caller's own
# command line, so pkill kills the shell that runs it. This happened twice
# earlier. Here the patterns live inside a file, so the caller's command line is
# only "bash /root/stop_all.sh" and cannot match itself.
#
# Stopped: training wrappers and trainers, merges, GGUF conversion, quantization,
# benchmarks, mission runners. Plus models unloaded from VRAM.
# NOT stopped: ollama, cyberstrike, llm-shim-ollama, llm-shim-llama, vulnlab,
# shim-watch.timer - these are the platform, not jobs.
set -u

PATTERNS='train_v5|merge_lora|convert_hf_to_gguf|llama-quantize|bench_frozen|bench_openai|bench_soft|bench53|run_one\.sh|run_missions|mission_run\.sh|verify_v29|run_sft1[0-9]|ollama create'

echo "== was running =="
ps -eo pid=,etime=,args= | awk -v p="$PATTERNS" '$0 ~ p' | cut -c1-120

for round in 1 2 3; do
  pids=$(ps -eo pid=,args= | awk -v p="$PATTERNS" '$0 ~ p {print $1}')
  [ -z "$pids" ] && break
  for pid in $pids; do
    kill -TERM "$pid" 2>/dev/null
  done
  sleep 3
  pids=$(ps -eo pid=,args= | awk -v p="$PATTERNS" '$0 ~ p {print $1}')
  [ -z "$pids" ] && break
  for pid in $pids; do
    kill -9 "$pid" 2>/dev/null
  done
  sleep 2
done

left=$(ps -eo pid=,args= | awk -v p="$PATTERNS" '$0 ~ p' | wc -l)
echo "LEFT=$left"

# free VRAM: unload whatever ollama is holding
for m in $(ollama ps 2>/dev/null | tail -n +2 | awk '{print $1}'); do
  ollama stop "$m" 2>/dev/null && echo "unloaded $m"
done

echo "== services kept (platform, not jobs) =="
for u in ollama cyberstrike llm-shim-ollama llm-shim-llama vulnlab llama-glm53 shim-watch.timer; do
  printf "%-22s %s\n" "$u" "$(systemctl is-active $u 2>/dev/null)"
done

echo "== gpu =="
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader 2>/dev/null
