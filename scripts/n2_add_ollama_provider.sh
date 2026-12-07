#!/bin/bash
set -u
echo "=== ollama status"
systemctl is-active ollama.service; curl -s -m 10 http://127.0.0.1:11434/api/tags | python3 -c 'import json,sys; d=json.load(sys.stdin); [print(m["name"], round(m["size"]/1e9,1),"GB") for m in d.get("models",[])]'

echo "=== add ollama provider"
python3 - <<'PY'
import json, shutil, datetime
p = '/root/.config/cyberstrike/cyberstrike.jsonc'
cfg = json.load(open(p))
shutil.copy2(p, p + '.bak2-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
cfg.setdefault('provider', {})['ollama-local'] = {
    'npm': '@ai-sdk/openai-compatible',
    'name': 'Ollama (RTX 4090)',
    'options': {'baseURL': 'http://127.0.0.1:11434/v1'},
    'models': {
        'glm-4.7-flash:latest': {'name': 'GLM-4.7-Flash (fast, 171 tok/s)'},
        'glm-4.5-air:q4km': {'name': 'GLM-4.5-Air Q4_K_M (72GB)'},
    },
}
json.dump(cfg, open(p, 'w'), indent=2, ensure_ascii=False)
open(p, 'a').write('\n')
print('providers:', list(cfg['provider']))
PY
systemctl restart cyberstrike.service; sleep 6
echo "=== models"
/usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike models 2>&1 | tail -12
echo "=== run help"
/usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike run --help 2>&1 | head -30
echo "=== ADDED $(date -Is)"
