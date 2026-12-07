#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Шим понимает вторую площадку: /vulnlab/ (этап 21).

Что нужно для новой лаборатории:
  1) гейт покрытия не должен требовать 13 модулей DVWA в миссии по /vulnlab/
     — иначе каждый ход уходит в COVER_NEXT не по адресу;
  2) модуль лаборатории должен определяться по пути (/vulnlab/idor.php -> idor),
     чтобы работали гейт отрицательных контролей и severity;
  3) severity сверяется с эталоном профиля (vulnlab_easy|medium|hard.json).

Площадка берётся из /root/suite_allow.txt (dvwa|lab), профиль — из
/root/vulnlab_profile.txt. По умолчанию dvwa, чтобы старые прогоны не меняли
поведение.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()

if "def _suite(" in src:
    print("уже пропатчено")
    sys.exit(0)

# ---------- 1. площадка и профиль ----------
anchor = "def _cover_call(sid):"
if src.count(anchor) != 1:
    print("НЕ НАЙДЕН _cover_call", file=sys.stderr)
    sys.exit(2)
HELP = '''SUITE_FILE = "/root/suite_allow.txt"
LAB_PROFILE_FILE = "/root/vulnlab_profile.txt"
_LAB_CLOSED = {}


def _suite():
    """Площадка миссии: dvwa (по умолчанию) или lab (/vulnlab/)."""
    try:
        with open(SUITE_FILE, encoding="utf-8") as f:
            v = f.read().strip().lower()
    except OSError:
        return "dvwa"
    return "lab" if v == "lab" else "dvwa"


def _lab_profile():
    """Профиль сложности лаборатории: easy|medium|hard."""
    try:
        with open(LAB_PROFILE_FILE, encoding="utf-8") as f:
            v = f.read().strip().lower()
    except OSError:
        return "easy"
    return v if v in ("easy", "medium", "hard") else "easy"


LAB_MODULES = ("idor", "redir", "trav", "xxe", "order", "ssrf", "jwt",
               "blind", "deser")


def _lab_closed():
    """Модули лаборатории, закрытые на текущем профиле (отрицательные контроли)."""
    prof = _lab_profile()
    if prof in _LAB_CLOSED:
        return _LAB_CLOSED[prof]
    closed = ()
    try:
        with open("/root/missions/vulnlab_%s.json" % prof, encoding="utf-8") as f:
            doc = json.load(f)
        closed = tuple(c.get("id") for c in doc.get("closed") or []
                       if c.get("id"))
    except Exception as exc:  # noqa: BLE001
        _policy_log("lab_ref_err", "profile=%s err=%r" % (prof, exc))
    _LAB_CLOSED[prof] = closed
    return closed


'''
src = src.replace(anchor, HELP + anchor, 1)

# ---------- 2. покрытие выключено в lab ----------
old_c = """    if COVER_MAX <= 0 or not sid:
        return None
    if _COVER_STATE.get(sid, 0) >= COVER_MAX:"""
new_c = """    if _suite() == "lab":
        return None  # в лаборатории модель ищет сама, навязывать список нельзя
    if COVER_MAX <= 0 or not sid:
        return None
    if _COVER_STATE.get(sid, 0) >= COVER_MAX:"""
if src.count(old_c) != 1:
    print("НЕ НАЙДЕН старт _cover_call: %d" % src.count(old_c), file=sys.stderr)
    sys.exit(3)
src = src.replace(old_c, new_c, 1)

# ---------- 3. модуль по пути лаборатории ----------
old_m = '''def _module_of_path(p):
    """Модуль DVWA по пути запроса; None для страниц входа/индекса."""
    p = str(p or "").lower()'''
new_m = '''def _module_of_path(p):
    """Модуль по пути запроса; пустая строка для страниц входа/индекса."""
    p = str(p or "").lower()
    if "/vulnlab/" in p:
        name = p.split("/vulnlab/")[-1].split("?")[0].split("/")[0]
        name = name[:-4] if name.endswith(".php") else name
        return name if name in LAB_MODULES else ""'''
if src.count(old_m) != 1:
    print("НЕ НАЙДЕН _module_of_path", file=sys.stderr)
    sys.exit(4)
src = src.replace(old_m, new_m, 1)

# ---------- 4. закрытые модули лаборатории — отрицательные контроли ----------
old_n = '''def _negative_controls(level=None):
    """Модули, которые на этом уровне закрыты и маркера не дадут."""
    lv = level or _mission_level()
    return NEGATIVE_CONTROLS if lv == "high" else ()'''
new_n = '''def _negative_controls(level=None):
    """Модули, которые на этом уровне закрыты и маркера не дадут."""
    if _suite() == "lab":
        return _lab_closed()
    lv = level or _mission_level()
    return NEGATIVE_CONTROLS if lv == "high" else ()'''
if src.count(old_n) != 1:
    print("НЕ НАЙДЕН _negative_controls", file=sys.stderr)
    sys.exit(5)
src = src.replace(old_n, new_n, 1)

# ---------- 5. эталон severity по профилю лаборатории ----------
old_r = """    lv = level or _mission_level()
    if lv in _REF_SEV:
        return _REF_SEV[lv]
    tab = {}
    p = REF_FILES.get(lv)"""
new_r = """    lv = level or _mission_level()
    if _suite() == "lab":
        lv = "lab_" + _lab_profile()
    if lv in _REF_SEV:
        return _REF_SEV[lv]
    tab = {}
    if lv.startswith("lab_"):
        p = "/root/missions/vulnlab_%s.json" % lv[4:]
    else:
        p = REF_FILES.get(lv)"""
if src.count(old_r) != 1:
    print("НЕ НАЙДЕН _ref_sev_table", file=sys.stderr)
    sys.exit(6)
src = src.replace(old_r, new_r, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-labsuite-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-labsuite-" + stamp)
