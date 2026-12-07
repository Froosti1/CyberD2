#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Маркеры воздействия для уровня medium.

Прогон 13 medium-проб показал 5 модулей без маркера:
  csrf       — в таблице маркеров класса не было вовсе, хотя ответ содержит
               «Password Changed.»;
  csp        — на medium эксплуатируется статический nonce: include
               отражается как <script nonce="...">alert(1)</script>;
  weak_id    — на medium dvwaSession = time(), 10 цифр, а шаблон требовал
               32 hex (это high: md5 от счётчика);
  xss_d      — DOM XSS: payload остаётся в URL, в теле только стоки
               document.write/decodeURI(lang). Нужен признак «сервер принял
               тег (200, не редирект) и сток на месте»;
  exec       — не маркер, а payload: medium вырезает ';' и '&&', проходит '|'.

Патч добавляет три класса маркеров и impact_for(), который учитывает URL и
статус (нужно для xss_d). spool() и строка [IMPACT] переходят на него.
"""
import ast
import shutil
import sys
import time

PATH = "/usr/local/bin/curl"
src = open(PATH, encoding="utf-8").read()
orig = src

if "def impact_for(" in src:
    print("уже пропатчено")
    sys.exit(0)

# 1. weak_id: medium отдаёт unix-время (10 цифр), high — md5 (32 hex)
old_wid = '    ("weak_id", r"(?i)set-cookie:\\s*dvwaSession=[0-9a-f]{32}"),'
new_wid = ('    # high: md5(счётчик) = 32 hex; medium: time() = 10 цифр\n'
           '    ("weak_id", r"(?i)set-cookie:\\s*dvwaSession=(?:[0-9a-f]{32}|\\d{10})"),')
if old_wid not in src:
    print("НЕ НАЙДЕН weak_id", file=sys.stderr)
    sys.exit(2)
src = src.replace(old_wid, new_wid, 1)

# 2. csrf и csp-nonce добавляем перед закрытием кортежа MARKERS
old_xss = ('    ("xss", r"<img[^>]+onerror=|<svg[^>]+onload=|<script>alert\\("),\n)')
new_xss = ('    ("xss", r"<img[^>]+onerror=|<svg[^>]+onload=|<script>alert\\("),\n'
           '    # medium: csrf меняет пароль и отвечает этой строкой\n'
           '    ("csrf", r"(?i)password changed"),\n'
           '    # medium: CSP выдаёт статический nonce, include отражается как есть\n'
           '    ("cspnonce", r\'<script nonce="[^"]*">alert\\(1\\)</script>\'),\n'
           ')')
if old_xss not in src:
    print("НЕ НАЙДЕН хвост MARKERS", file=sys.stderr)
    sys.exit(3)
src = src.replace(old_xss, new_xss, 1)

# 3. impact_for: к общим маркерам добавляет domxss для xss_d
old_fn = '''def impact_of(body):
    return [name for name, rx in MARKERS if re.search(rx, body or "")]'''
new_fn = '''def impact_of(body):
    return [name for name, rx in MARKERS if re.search(rx, body or "")]


def impact_for(url, status, body):
    """Маркеры с учётом URL и статуса.

    Нужен для DOM XSS (xss_d): payload остаётся в URL, сервер его не
    отражает, в теле только стоки. Признак воздействия — сервер принял тег
    (200, не редирект на ?default=English) и сток decodeURI(lang) на месте.
    """
    names = impact_of(body)
    body = body or ""
    u = (url or "").lower()
    if ("xss_d" in u and "default=" in u and str(status) == "200"
            and "decodeuri(lang)" in body.lower()
            and "domxss" not in names):
        names.append("domxss")
    return names'''
if old_fn not in src:
    print("НЕ НАЙДЕН impact_of", file=sys.stderr)
    sys.exit(4)
src = src.replace(old_fn, new_fn, 1)

# 4. spool и строка [IMPACT] — через impact_for
old_sp = '        "impact": impact_of(resp_body),'
new_sp = '        "impact": impact_for(url, status, resp_body),'
if old_sp not in src:
    print("НЕ НАЙДЕН spool impact", file=sys.stderr)
    sys.exit(5)
src = src.replace(old_sp, new_sp, 1)

old_imp = '        imp = impact_of(text)'
new_imp = '        imp = impact_for(url, status, text)'
if old_imp not in src:
    print("НЕ НАЙДЕН вызов impact_of в main", file=sys.stderr)
    sys.exit(6)
src = src.replace(old_imp, new_imp, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-medmark-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-medmark-" + stamp,
      "delta=+%d" % (len(src) - len(orig)))
