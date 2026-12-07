import re
import sys

sys.path.insert(0, "/root")
from dvwa_prescan import DVWA  # noqa: E402

BASE = "http://194.247.183.45:8081"
d = DVWA(BASE, "high")
print("login", d.login("admin", "password"))
r = d.s.get(BASE + "/vulnerabilities/exec/", timeout=10)
html = r.text
print("status", r.status_code, "len", len(html), "token_any", "user_token" in html)
for m in re.finditer(r"<form[^>]*>", html):
    print("FORM", m.group(0))
idx = html.find("<form")
print(html[idx:idx + 700].replace("\n", " ")[:700])
print("session_token_len", len(d.s.cookies.get("PHPSESSID") or ""))
print("body_has_high", "high.php" in html, "low.php" in html)
