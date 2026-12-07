import re
import sys

sys.path.insert(0, "/root")
from dvwa_prescan import DVWA  # noqa: E402

BASE = "http://194.247.183.45:8081"
MODS = ["brute", "exec", "csrf", "fi", "upload", "sqli", "sqli_blind",
        "xss_r", "xss_s", "xss_d", "csp", "javascript", "weak_id"]
d = DVWA(BASE, "high")
print("login", d.login("admin", "password"))
for m in MODS:
    r = d.s.get("%s/vulnerabilities/%s/" % (BASE, m), timeout=10)
    html = r.text
    tok = re.findall(r"name=['\"]user_token['\"]\s+value=['\"]([a-f0-9]*)", html)
    forms = re.findall(r"<form[^>]*>", html)
    inputs = re.findall(r"<input[^>]*name=['\"]([^'\"]+)['\"]", html)
    print("%-11s %s token=%s forms=%d inputs=%s"
          % (m, r.status_code, (tok[0][:8] if tok and tok[0] else "none"),
             len(forms), ",".join(sorted(set(inputs)))[:80]))
