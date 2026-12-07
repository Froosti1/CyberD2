#!/bin/bash
set -eu
cat > /root/Modelfile.air73k <<'MF'
FROM glm-4.5-air:q4km
PARAMETER num_ctx 73728
PARAMETER temperature 0.2
MF
ollama create glm-4.5-air:q4km-73k -f /root/Modelfile.air73k
ollama show glm-4.5-air:q4km-73k --modelfile | grep -E "num_ctx|temperature|FROM"
python3 - <<'PY'
import json, re
p = '/root/.config/cyberstrike/cyberstrike.jsonc'
s = open(p).read()
if 'glm-4.5-air:q4km-73k' not in s:
    s = s.replace('"glm-4.5-air:q4km": {\n          "name": "GLM-4.5-Air Q4_K_M (72GB)"\n        }',
                  '"glm-4.5-air:q4km": {\n          "name": "GLM-4.5-Air Q4_K_M (72GB)"\n        },\n        "glm-4.5-air:q4km-73k": {\n          "name": "GLM-4.5-Air Q4_K_M 73k ctx"\n        }')
    open(p, 'w').write(s)
    print('config updated')
else:
    print('config already has it')
PY
grep -n "glm-4.5-air" /root/.config/cyberstrike/cyberstrike.jsonc
