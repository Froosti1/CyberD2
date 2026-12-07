import re
import sys

sys.path.insert(0, "/root")
from dvwa_prescan import DVWA  # noqa: E402

d = DVWA("http://194.247.183.45:8081", "high")
print("login", d.login("admin", "password"))
r = d.req("GET", "/index.php")
print("index", r.status_code, "Logout" in r.text, "Damn Vulnerable" in r.text)
for path in ("/vulnerabilities/exec/", "/vulnerabilities/sqli/",
             "/vulnerabilities/brute/", "/vulnerabilities/upload/"):
    p = d.req("GET", path)
    tok = re.findall(r"name=['\"]user_token['\"]\s+value=['\"]([a-f0-9]+)", p.text)
    print(path, p.status_code, "token=%s" % (tok[:1] or "NONE"),
          "login_form=%s" % ("Login" in p.text and "password" in p.text))
