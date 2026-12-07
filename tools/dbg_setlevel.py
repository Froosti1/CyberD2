import re
import sys

sys.path.insert(0, "/root")
from dvwa_prescan import DVWA  # noqa: E402

TOK = r"name=['\"]user_token['\"]\s+value=['\"]([a-f0-9]+)"
BASE = "http://194.247.183.45:8081"

d = DVWA(BASE, "high")
print("login", d.login("admin", "password"))
r = d.s.get(BASE + "/security.php", timeout=10)
m = re.search(TOK, r.text)
print("sec_get", r.status_code, "token", m.group(1) if m else None)
r2 = d.s.post(BASE + "/security.php",
              data={"security": "high", "seclev_submit": "Submit",
                    "user_token": m.group(1) if m else ""},
              allow_redirects=False, timeout=10)
print("sec_post", r2.status_code, r2.headers.get("Location"))
r3 = d.s.get(BASE + "/security.php", timeout=10)
print("sec_after", r3.status_code, "token", bool(re.search(TOK, r3.text)),
      "selected_high", "value=\"high\" selected" in r3.text or
      "value='high' selected" in r3.text)
r4 = d.s.get(BASE + "/vulnerabilities/exec/", timeout=10)
print("exec_token", bool(re.search(TOK, r4.text)),
      re.findall(r"Security Level[^<]*<[^>]*>([^<]*)", r4.text)[:1])
print("cookies", d.s.cookies.get_dict())
