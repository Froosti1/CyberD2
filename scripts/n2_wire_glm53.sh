#!/bin/bash
set -u
echo "=== 1) @ai-sdk modules present?"
ls /root/.config/cyberstrike/node_modules/@ai-sdk/ 2>/dev/null
echo "=== 2) writing service unit"
cat > /etc/systemd/system/llama-glm53.service <<'UNIT'
[Unit]
Description=llama.cpp server - GLM-5.3-Flash IQ2_XXS on 4x RTX 4090
After=network.target

[Service]
Type=simple
Environment="LD_LIBRARY_PATH=/root/llama-src/build/bin"
ExecStart=/root/llama-src/build/bin/llama-server -m /root/models/glm53flash/GLM-5.3-Flash-UD-IQ2_XXS-00001-of-00004.gguf --host 127.0.0.1 --port 8090 -ngl 35 --tensor-split 1,1,1,1 -fa on -c 8192 -t 20 --parallel 1 --jinja --no-webui --alias glm-5.3-flash
Restart=on-failure
RestartSec=15
TimeoutStartSec=900

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable llama-ollama-ignore 2>/dev/null || true
systemctl enable llama-glm53.service
systemctl restart llama-glm53.service
echo "=== 3) waiting for health"
for i in $(seq 1 30); do
  sleep 10
  if curl -s -m 3 http://127.0.0.1:8090/health | grep -q '"ok"'; then echo "health ok after $((i*10))s"; break; fi
done
echo "=== 4) /v1/models"
curl -s -m 10 http://127.0.0.1:8090/v1/models
echo
echo "=== 5) patching provider config"
python3 - <<'PY'
import json, re, shutil, datetime, os
p = '/root/.config/cyberstrike/cyberstrike.jsonc'
raw = open(p).read()
shutil.copy2(p, p + '.bak-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
cfg = json.loads(raw)
prov = cfg.setdefault('provider', {})
prov['llama-local'] = {
    'npm': '@ai-sdk/openai-compatible',
    'name': 'llama.cpp (RTX 4090)',
    'options': {'baseURL': 'http://127.0.0.1:8090/v1'},
    'models': {
        'glm-5.3-flash': {'name': 'GLM-5.3-Flash (320B MoE, IQ2_XXS)'},
    },
}
cfg['provider'] = prov
open(p, 'w').write(cfg if False else __import__('json').dumps(cfg, indent=2, ensure_ascii=False) + '\n')
print('providers:', list(prov.keys()))
PY
echo "=== 6) restart panel"
systemctl restart cyberstrike.service
sleep 8
systemctl is-active cyberstrike.service
curl -s -o /dev/null -w "panel_http=%{http_code}\n" -m 10 http://127.0.0.1:4096/
echo "=== 7) model list from CLI"
/usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike models 2>&1 | tail -25
echo "=== WIRED $(date -Is)"
