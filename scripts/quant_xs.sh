#!/bin/bash
set -u
cd /root/models/syndicate
echo "=== try IQ2_XS ==="
/root/llama-src/build-tools/bin/llama-quantize \
  --allow-requantize \
  GLM-5.3-Flash-CYBER-IQ2_M.gguf \
  GLM-5.3-Flash-CYBER-IQ2_XS.gguf IQ2_XS 2>&1 | tail -3
ls -la GLM-5.3-Flash-CYBER-IQ2_XS.gguf 2>/dev/null && echo XS_OK || echo XS_FAIL
