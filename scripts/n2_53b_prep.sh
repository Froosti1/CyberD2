#!/bin/bash
set -eu
sed -i 's/ -c 73728 / -c 81920 /' /etc/systemd/system/llama-glm53.service
grep -n ExecStart /etc/systemd/system/llama-glm53.service
python3 - <<'PY'
p='/root/.config/cyberstrike/cyberstrike.jsonc'
s=open(p).read()
old='"glm-5.3-flash": {\n          "name": "GLM-5.3-Flash (320B MoE, IQ2_XXS)"\n        ,\n          "limit": { "context": 73728, "output": 2048 }\n        }'
new='"glm-5.3-flash": {\n          "name": "GLM-5.3-Flash (320B MoE, IQ2_XXS)"\n        ,\n          "limit": { "context": 81920, "output": 8192 }\n        }'
assert old in s, 'pattern not found'
open(p,'w').write(s.replace(old,new))
print('limit updated')
PY
systemctl daemon-reload
