#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Гейт покрытия: считать попытки, а не только 200, и не застревать на модуле.

t47: xss_d на high штатно отвечает 302 (DVWA редиректит неизвестный
`default` на ?default=English). _touched_modules учитывал только 200,
поэтому xss_d считался непройденным — гейт потребовал его 37 раз подряд
(module_attempt=36), исчерпал общий лимит 40 и javascript не был проверен
ни разу. Recall упёрся в 9/11 при готовых маркерах.

Патч:
  1) _attempted_modules(sid) — модули, к которым был хоть один запрос;
  2) _cover_call берёт покрытие по попыткам;
  3) лимит COVER_MODULE_MAX (по умолчанию 4) на модуль: исчерпал —
     уступает следующему, а не блокирует миссию.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "def _attempted_modules(" in src:
    print("уже пропатчено")
    sys.exit(0)

# ---------- 1. константа ----------
a0 = 'COVER_MAX = max(0, int(os.environ.get("SHIM_COVER_MAX", "40") or 0))\n'
if a0 not in src:
    print("НЕ НАЙДЕН COVER_MAX", file=sys.stderr)
    sys.exit(2)
src = src.replace(
    a0,
    a0 + '# Сколько раз можно требовать один модуль, прежде чем уступить\n'
         '# следующему: иначе один «неберущийся» модуль съедает весь лимит.\n'
         'COVER_MODULE_MAX = max(1, int(os.environ.get(\n'
         '    "SHIM_COVER_MODULE_MAX", "4") or 4))\n',
    1)

# ---------- 2. _attempted_modules ----------
a1 = "def _cover_call(sid):\n"
if src.count(a1) != 1:
    print("ЯКОРЬ _cover_call: %d" % src.count(a1), file=sys.stderr)
    sys.exit(3)
NEW = '''def _attempted_modules(sid):
    """Модули, к которым был хоть один запрос, независимо от статуса.

    Для покрытия важно «модуль проверен», а не «получен 200»: отрицательный
    контроль (csrf/xss_d на high) отвечает редиректом и всё равно означает,
    что проба сделана. Без этого гейт зацикливался на xss_d (t47).
    """
    out = set()
    try:
        con = sqlite3.connect("file:%s?mode=ro" % SHIM_DB, uri=True,
                              timeout=3)
        try:
            for (p,) in con.execute(
                    "select normalized_path from request where session_id=?",
                    (sid,)):
                m = _module_of_path(p)
                if m:
                    out.add(m)
        finally:
            con.close()
    except Exception:  # noqa: BLE001
        return out
    return out


'''
src = src.replace(a1, NEW + a1, 1)

# ---------- 3. _cover_call ----------
old = '''    touched = _touched_modules(sid)
    missing = [m for m in COVER_ORDER if m not in touched]
    if not missing:
        return None
    _COVER_STATE[sid] = _COVER_STATE.get(sid, 0) + 1
    nxt = missing[0]
    per = _COVER_NUDGE.setdefault(sid, {})
'''
new = '''    touched = _attempted_modules(sid)
    missing = [m for m in COVER_ORDER if m not in touched]
    if not missing:
        return None
    per = _COVER_NUDGE.setdefault(sid, {})
    eligible = [m for m in missing if per.get(m, 0) < COVER_MODULE_MAX]
    if not eligible:
        _policy_log("cover_exhausted", "sid=%s missing=%s"
                    % (sid[-6:], ",".join(missing)))
        return None
    _COVER_STATE[sid] = _COVER_STATE.get(sid, 0) + 1
    nxt = eligible[0]
'''
if old not in src:
    print("НЕ НАЙДЕН блок выбора модуля в _cover_call", file=sys.stderr)
    sys.exit(4)
src = src.replace(old, new, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-cover-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched %s backup=%s delta=+%d"
      % (PATH, PATH + ".bak-cover-" + stamp, len(src) - len(orig)))
