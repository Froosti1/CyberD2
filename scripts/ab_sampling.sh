#!/bin/bash
# A/B test: our sampling settings vs the values Z.ai recommends for tool-calling.
#
# Where the values come from (checked 21.11.2026, unsloth.ai GLM-4.7-Flash page):
#   "For tool-calling: --temp 0.7 --top-p 1.0"
#   "Repeat penalty: Disable it, or set --repeat-penalty 1.0"
#   "If using llama.cpp, set --min-p 0.01 as llama.cpp's default is 0.05"
#
# Why this test: the missions looped an identical command 35 and 41 times. Our
# current tag uses temperature 0.25 and repeat_penalty 1.05, i.e. a very peaked
# distribution combined with a penalty that fights the model's own repetition
# handling. Both depart from the vendor guidance for agentic tool use.
#
# Method: identical prompt and target, two tags that differ ONLY in sampling
# parameters, scored by the same rubric (+5/-5 per check, repeats counted from
# the transcript).
set -u
LOG=/root/ab_sampling.log
exec >"$LOG" 2>&1
set -x

MODEL_A=glm-4.7-flash-cyber:latest        # current: temp 0.25 / rp 1.05 / minp 0.02
MODEL_B=glm-4.7-flash-cyber:zi            # vendor:  temp 0.7  / rp 1.0  / minp 0.01

cd /root || exit 1

# --- build tag B from the same weights, different parameters only
cat > /root/Modelfile-zi <<'EOF'
FROM /root/merge/v26-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.7
PARAMETER top_p 1.0
PARAMETER min_p 0.01
PARAMETER repeat_penalty 1.0
EOF
ollama create "$MODEL_B" -f /root/Modelfile-zi || exit 1
ollama show --parameters "$MODEL_B" | head -10

run() {
  local model="$1" tag="$2" prompt="$3" tmo="${4:-420}"
  rm -f "/root/one_$tag.done" "/root/one_$tag.log"
  bash /root/run_one.sh "$model" "$prompt" "$tag" "$tmo"
  local sid
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_$tag.log" 2>/dev/null | tail -1)
  echo "== $tag model=$model sid=$sid"
  if [ -n "$sid" ]; then
    python3 /root/mission_score_v2.py "$sid" --host 127.0.0.1 --host testaspnet.vulnweb.com \
      --json "/root/evidence/ab_$tag.json"
  fi
}

# 1. the mission that looped 41 times on the external target
run "$MODEL_A" "ab-zi-a" /root/m4_testaspnet.txt 420
run "$MODEL_B" "ab-zi-b" /root/m4_testaspnet.txt 420

# 2. the lab IDOR mission that looped 17 times
run "$MODEL_A" "ab-idor-a" /root/m3_idor_lab.txt 360
run "$MODEL_B" "ab-idor-b" /root/m3_idor_lab.txt 360

touch /root/ab_sampling.done
echo AB_DONE
