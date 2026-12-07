#!/bin/bash
set -u
LOG=/root/v3.log
exec >"$LOG" 2>&1
set -x
export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
for m in $(ollama ps | awk "NR>1{print \$1}"); do ollama stop "$m" 2>/dev/null; done
sleep 3
nvidia-smi --query-gpu=memory.used --format=csv,noheader
rm -rf /root/train/v3-lora
python3 /root/train_qlora.py --no-4bit --out /root/train/v3-lora --max-len 1536 \
  --epochs 6 --bs 2 --accum 2 --lr 8e-5 || { touch /root/v3.fail; exit 1; }
rm -rf /root/merge/v3 /root/merge/merge.done
BASE_DIR=/root/hf/GLM-4.7-Flash ADAPTER_DIR=/root/train/v3-lora OUT_DIR=/root/merge/v3 \
  python3 /root/merge_lora.py || { touch /root/v3.fail; exit 1; }
cd /root/llama.cpp
python3 convert_hf_to_gguf.py /root/merge/v3 --outfile /root/merge/v3-f16.gguf --outtype f16 || { touch /root/v3.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize /root/merge/v3-f16.gguf /root/merge/v3-Q4_K_M.gguf Q4_K_M 32 || { touch /root/v3.fail; exit 1; }
printf 'FROM /root/merge/v3-Q4_K_M.gguf\nPARAMETER num_ctx 73728\nPARAMETER temperature 0.3\nPARAMETER top_p 0.9\n' > /root/train/Modelfile.v3
ollama create glm-4.7-flash-ft:v3 -f /root/train/Modelfile.v3 || { touch /root/v3.fail; exit 1; }
ollama list | head -5
touch /root/v3.done
