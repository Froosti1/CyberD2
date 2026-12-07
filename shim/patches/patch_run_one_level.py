#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_one.sh сообщает шиму уровень стенда.

Шим один на все прогоны, поэтому уровень нельзя задать переменной окружения
сервиса — он передаётся файлом, как scope обёртки улик:
  /tmp/cs_evid_level   — на время прогона (основной источник)
  /root/level_allow.txt — постоянная копия (если /tmp потерян)

Уровень берётся из 5-го аргумента, иначе угадывается по имени промпта
(…med… → medium, …low… → low), иначе high.
"""
import shutil
import sys
import time

PATH = "/root/run_one.sh"
src = open(PATH, encoding="utf-8").read()

if "cs_evid_level" in src:
    print("уже пропатчено")
    sys.exit(0)

old = 'TO="${4:-420}"\n'
new = '''TO="${4:-420}"
# Уровень стенда: 5-й аргумент, иначе по имени промпта, иначе high.
LEVEL="${5:-}"
if [ -z "$LEVEL" ]; then
  case "$PROMPT_FILE" in
    *med*) LEVEL=medium ;;
    *low*) LEVEL=low ;;
    *) LEVEL=high ;;
  esac
fi'''
if old not in src:
    print("НЕ НАЙДЕН TO=", file=sys.stderr)
    sys.exit(2)
src = src.replace(old, new, 1)

old2 = 'touch /tmp/cs_evid_mission\n'
new2 = ('touch /tmp/cs_evid_mission\n'
        '  echo "$LEVEL" >/tmp/cs_evid_level\n'
        '  echo "$LEVEL" >/root/level_allow.txt\n'
        '  echo "LEVEL=$LEVEL"\n')
if old2 not in src:
    print("НЕ НАЙДЕН touch mission", file=sys.stderr)
    sys.exit(3)
src = src.replace(old2, new2, 1)

old3 = 'rm -f /root/evid_session /tmp/cs_evid_session /tmp/cs_evid_scope\n'
new3 = ('rm -f /root/evid_session /tmp/cs_evid_session /tmp/cs_evid_scope\n'
        'rm -f /tmp/cs_evid_level\n')
if old3 not in src:
    print("НЕ НАЙДЕН cleanup", file=sys.stderr)
    sys.exit(4)
src = src.replace(old3, new3, 1)

stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-level-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-level-" + stamp)
