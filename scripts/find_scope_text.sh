#!/bin/bash
echo '=== где живёт текст отказа («интеграционн», «письменное», «scope») ==='
grep -rln 'интеграционн\|письменн\|scope' /root/.config/cyberstrike/ 2>/dev/null
grep -n 'интеграционн\|письменн' /root/.config/cyberstrike/AGENTS.md | head -6
echo '=== panel system prompts in DB ==='
sqlite3 /root/.local/share/cyberstrike/cyberstrike.db "select distinct json_extract(data,'$.text') from part where json_extract(data,'$.type')='text' and json_extract(data,'$.text') like '%scope%' limit 3;" 2>/dev/null | head -c 600
echo
echo '=== mission prompt files scope lines ==='
grep -l 'scope' /root/m1_xss_lab.txt /root/m3_idor_lab.txt /root/m4_testaspnet.txt 2>/dev/null
grep -n 'Цель и scope' /root/m1_xss_lab.txt /root/m3_idor_lab.txt /root/m4_testaspnet.txt 2>/dev/null | head -4
