#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_max_memory.py — динамический лимит VRAM в train_qlora.py.

Было жёстко max_memory={i: "21GiB"}. При работающих рядом сервисах
инференса на GPU уже занято 7 ГБ, и caching_allocator_warmup падал с OOM,
хотя суммарно памяти хватает. Теперь лимит = свободное минус 1.2 ГБ.
"""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/root/train_qlora.py"
OLD = '''    load_kw = {"trust_remote_code": False,
               "device_map": "auto" if n_gpu > 1 else {"": 0},
               "max_memory": {i: "21GiB" for i in range(n_gpu)}}'''
NEW = '''    free_mib = {}
    for _i in range(n_gpu):
        try:
            _free = torch.cuda.mem_get_info(_i)[0] // (1024 ** 2)
        except Exception:  # noqa: BLE001
            _free = 21000
        free_mib[_i] = max(4096, int(_free) - 1200)
    log("max_memory MiB=%s" % free_mib)
    load_kw = {"trust_remote_code": False,
               "device_map": "auto" if n_gpu > 1 else {"": 0},
               "max_memory": {i: "%dMiB" % m for i, m in free_mib.items()}}'''

src = open(P, encoding="utf-8").read()
if NEW in src:
    print("ALREADY_PATCHED")
    sys.exit(0)
if src.count(OLD) != 1:
    print("ANCHOR_COUNT", src.count(OLD))
    sys.exit(2)
stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-maxmem-" + stamp
shutil.copy2(P, bak)
new = src.replace(OLD, NEW, 1)
open(P, "w", encoding="utf-8").write(new)
py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s" % (bak, hashlib.sha256(new.encode()).hexdigest()[:12]))
