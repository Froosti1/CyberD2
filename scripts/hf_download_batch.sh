#!/bin/bash
# Download candidate datasets for the glm53 platform-profile corpus.
set -u
mkdir -p /root/datasets/glm53ext/raw
cd /root/datasets/glm53ext/raw
export HF_HUB_ENABLE_HF_TRANSFER=1

dl() {
  local id="$1"
  echo "=== $id ==="
  hf download --repo-type dataset "$id" --local-dir "./$(echo $id | tr '/' '__')" 2>&1 | tail -2
}

dl PentesterFlow/OffsecCyber
dl 7h3-R3v3n4n7/pentest-agent-dataset-alpaca
dl NyxFoundation/vulnerability-reports
dl AnamayaVyas/nvd-security-instructions
dl preemware/pentesting-eval
dl autogenCTF/CTFAIA
echo ALL_DL_DONE
