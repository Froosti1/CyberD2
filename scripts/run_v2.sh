#!/bin/bash
# v2: переобучение на сбалансированном корпусе + слияние + GGUF + квант + модель Ollama.
set -u
LOG=/root/v2.log
exec >"$LOG" 2>&1
set -x
export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

rm -rf /root/train/v2-lora
python3 /root/train_qlora.py --no-4bit --out /root/train/v2-lora --max-len 1536 \
  --epochs 4 --bs 2 --accum 2 --lr 1e-4 || { touch /root/v2.fail; exit 1; }

rm -rf /root/merge/v2 /root/merge/merge.done
BASE_DIR=/root/hf/GLM-4.7-Flash ADAPTER_DIR=/root/train/v2-lora OUT_DIR=/root/merge/v2 \
  python3 /root/merge_lora.py || { touch /root/v2.fail; exit 1; }

cd /root/llama.cpp
python3 convert_hf_to_gguf.py /root/merge/v2 --outfile /root/merge/v2-f16.gguf --outtype f16 || { touch /root/v2.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v2-f16.gguf /root/merge/v2-Q4_K_M.gguf Q4_K_M 32 || { touch /root/v2.fail; exit 1; }

printf 'FROM /root/merge/v2-Q4_K_M.gguf\nPARAMETER num_ctx 73728\nPARAMETER temperature 0.3\nPARAMETER top_p 0.9\n' > /root/train/Modelfile.v2
ollama create glm-4.7-flash-ft:v2 -f /root/train/Modelfile.v2 || { touch /root/v2.fail; exit 1; }
ollama list | head -6
touch /root/v2.done
