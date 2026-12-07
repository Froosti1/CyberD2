#!/bin/bash
# Run the same wondertech.ua XSS mission on each local model, one at a time,
# freeing VRAM between runs and recording comparable metrics.
set -u
export HOME=/root
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

LOG=/root/bench-models.log
MET=/root/bench-models.jsonl
BASE=/root/engagements/wondertech.ua/runs
CS=/usr/bin/cyberstrike

: > "$LOG"
: > "$MET"
mkdir -p "$BASE"

say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

vram() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | paste -sd+ | bc; }

free_gpu() {
  say "stopping backends"
  systemctl stop llama-glm53 2>/dev/null
  for m in $(ollama ps 2>/dev/null | awk 'NR>1{print $1}'); do ollama stop "$m" >/dev/null 2>&1; done
  # hard stop any leftover llama-server
  pkill -f 'llama-server.*gguf' 2>/dev/null
  for i in $(seq 1 30); do
    v=$(vram)
    say "vram=${v}MiB"
    [ "${v:-99999}" -lt 4000 ] && return 0
    sleep 3
  done
  say "WARN vram still ${v}MiB"
}

wait_ollama_model() {  # $1 = model
  local m=$1
  say "warming $m"
  for i in $(seq 1 40); do
    out=$(curl -s -m 300 http://127.0.0.1:11435/api/generate \
          -d "{\"model\":\"$m\",\"prompt\":\"ok\",\"stream\":false,\"think\":false,\"keep_alive\":\"15m\",\"options\":{\"num_predict\":4}}" 2>/dev/null)
    if echo "$out" | grep -q '"done":true'; then
      say "warm ok: $(ollama ps | awk 'NR>1{print $1, $3, $4, $5}')"
      return 0
    fi
    sleep 5
  done
  say "WARN warm-up failed for $m"
  return 1
}

run_model() {  # $1 tag  $2 provider/model  $3 backend(ollama|llama)
  local tag=$1 ref=$2 backend=$3
  local dir="$BASE/$tag"
  rm -rf "$dir"; mkdir -p "$dir"
  local jlog="/root/bench-$tag.json"
  : > "$jsonl_placeholder" 2>/dev/null

  say "=== RUN $tag ($ref, $backend)"
  free_gpu

  if [ "$backend" = "llama" ]; then
    say "starting llama-glm53"
    systemctl start llama-glm53
    for i in $(seq 1 90); do
      if curl -s -m 4 http://127.0.0.1:8091/health 2>/dev/null | grep -q '"ok"'; then
        say "llama health ok after $((i*10))s"; break
      fi
      sleep 10
    done
  else
    wait_ollama_model "${ref#ollama-local/}"
  fi

  local prompt
  prompt=$(cat /root/bench-prompt.txt)
  local t0 t1
  t0=$(date +%s)
  timeout 2400 "$CS" run -m "$ref" --format json "$prompt" > "$jlog" 2>&1
  local rc=$?
  t1=$(date +%s)
  local wall=$((t1 - t0))

  python3 - "$tag" "$ref" "$wall" "$rc" "$jlog" "$dir" >> "$MET" <<'PY'
import json, os, sys

tag, ref, wall, rc, jlog, outdir = sys.argv[1:7]
wall, rc = int(wall), int(rc)
tools, steps, out_tokens, in_tokens, texts, reasoning = {}, 0, 0, 0, [], 0
for line in open(jlog, encoding="utf-8", errors="replace"):
    line = line.strip()
    if not line.startswith("{"):
        continue
    try:
        o = json.loads(line)
    except Exception:
        continue
    t = o.get("type")
    part = o.get("part") or {}
    if t == "tool":
        n = part.get("tool") or "?"
        tools[n] = tools.get(n, 0) + 1
    elif t == "step-finish":
        steps += 1
        tk = part.get("tokens") or {}
        out_tokens += part.get("tokens", {}).get("output", 0) if isinstance(tk, dict) else 0
        in_tokens += tk.get("input", 0) if isinstance(tk, dict) else 0
        if part.get("reasoning"):
            reasoning += part.get("reasoning") or 0
    elif t == "text":
        txt = part.get("text") or ""
        if txt.strip():
            texts.append(txt)
    elif t == "reasoning":
        reasoning += 1

report = os.path.join(outdir, "report.md")
files = sorted(os.listdir(outdir)) if os.path.isdir(outdir) else []
answer = texts[-1] if texts else ""
rec = {
    "model": tag, "ref": ref, "wall_s": wall, "exit": rc,
    "bash_calls": tools.get("bash", 0), "tools_total": sum(tools.values()),
    "tools": tools, "steps": steps, "out_tokens": out_tokens, "in_tokens": in_tokens,
    "text_parts": len(texts), "answer_chars": len(answer),
    "report_exists": os.path.exists(report), "dir_files": files,
    "answer_head": answer[:600],
}
print(json.dumps(rec, ensure_ascii=False))
PY

  say "done $tag wall=${wall}s rc=$rc"
  cp -f "$jlog" "$dir/agent.json" 2>/dev/null
  tail -1 "$MET" >> "$LOG"
}

say "harness start"

run_model "glm-4.7-flash"  "ollama-local/glm-4.7-flash:latest" ollama
run_model "glm-4.5-air"    "ollama-local/glm-4.5-air:q4km"      ollama
run_model "glm-5.3-flash"  "llama-local/glm-5.3-flash"          llama

say "=== SUMMARY"
cat "$MET" | tee -a "$LOG"
say "harness done"
touch /root/bench-models.done
