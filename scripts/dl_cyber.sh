#!/bin/bash
# Download SyndicateLabs CYBER IQ2_M GGUF, then requantize to IQ2_XXS to fit 96GB.
set -u
mkdir -p /root/models/syndicate
export HF_HUB_ENABLE_HF_TRANSFER=1
cd /root/models/syndicate

echo "=== download IQ2_M (115.5 GB) ==="
hf download --repo-type model SyndicateLabs/GLM-5.3-Flash-CYBERSECURITY-GGUF \
  GLM-5.3-Flash-CYBER-IQ2_M.gguf --local-dir . 2>&1 | tail -2
ls -la GLM-5.3-Flash-CYBER-IQ2_M.gguf

echo "=== requantize to IQ2_XXS ==="
/root/llama-src/build-tools/bin/llama-quantize \
  --allow-requantize \
  GLM-5.3-Flash-CYBER-IQ2_M.gguf \
  GLM-5.3-Flash-CYBER-IQ2_XXS.gguf IQ2_XXS 2>&1 | tail -4
ls -la GLM-5.3-Flash-CYBER-IQ2_XXS.gguf 2>/dev/null
echo CYBER_XXS_DONE
