import json, re, shutil
p = '/root/.config/cyberstrike/cyberstrike.jsonc'
s = open(p).read()
if '"limit"' not in s:
    shutil.copy2(p, p + '.bak-limits')
    for model in ['glm-4.7-flash:latest', 'glm-4.5-air:q4km', 'glm-4.5-air:q4km-73k', 'glm-5.3-flash']:
        pat = '"%s": {\n          "name": ' % model
        idx = s.find(pat)
        if idx < 0:
            print('not found:', model)
            continue
        end = s.find('}', idx)  # end of name string object
        # insert limit before closing brace of this model object
        s = s[:end] + ',\n          "limit": { "context": 73728, "output": 2048 }\n        ' + s[end:]
        print('limit added:', model)
    open(p, 'w').write(s)
else:
    print('limit already present')
