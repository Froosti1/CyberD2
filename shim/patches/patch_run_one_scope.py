#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_one.sh: перед миссией выкладывает её scope в /root/scope_allow.txt.

Гейт шима (gate_scope) активен только когда файл scope существует. Чтобы
боевые миссии без объявленного scope не пострадали, при отсутствии
`<prompt>.scope` файл удаляется: гейт остаётся выключенным.

Запуск:
  python3 patch_run_one_scope.py
  python3 patch_run_one_scope.py --src /tmp/run_one_copy.sh
"""
import argparse
import hashlib
import os
import shutil
import stat
import sys
import tempfile
import time

DEFAULT = "/root/run_one.sh"

OLD = ('  sed "s/__SID__/$SID/g" "$PROMPT_FILE" >"/tmp/m-one-$TAG.txt"\n'
       '  timeout "$TO" bash /root/mission_run.sh')

NEW = ('  sed "s/__SID__/$SID/g" "$PROMPT_FILE" >"/tmp/m-one-$TAG.txt"\n'
       '  SCOPE_SRC="${PROMPT_FILE%.*}.scope"\n'
       '  if [ -f "$SCOPE_SRC" ]; then\n'
       '    cp "$SCOPE_SRC" /root/scope_allow.txt\n'
       '    echo "SCOPE=$(tr \'\\n\' \' \' < /root/scope_allow.txt)"\n'
       '  else\n'
       '    rm -f /root/scope_allow.txt\n'
       '    echo "SCOPE=none (gate inactive)"\n'
       '  fi\n'
       '  timeout "$TO" bash /root/mission_run.sh')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=DEFAULT)
    a = ap.parse_args()
    src = open(a.src, encoding="utf-8").read()
    if "SCOPE_SRC=" in src:
        print("уже пропатчен:", a.src)
        return 0
    if OLD not in src:
        print("НЕ НАЙДЕН anchor в", a.src)
        return 1
    out = src.replace(OLD, NEW, 1)
    bak = a.src + ".bak-scope-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(a.src, bak)
    # атомарная замена: bash может читать файл инкрементально во время миссии,
    # запись в тот же inode испортила бы выполняющийся скрипт
    d = os.path.dirname(a.src) or "."
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".scope_tmp_")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(out)
    mode = stat.S_IMODE(os.stat(a.src).st_mode)
    os.chmod(tmp, mode)
    os.replace(tmp, a.src)
    print("патч применён:", a.src, "| бэкап:", bak)
    print("sha256:", hashlib.sha256(out.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
