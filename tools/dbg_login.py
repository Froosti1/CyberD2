import re
import sys

sys.path.insert(0, "/root")
from dvwa_prescan import DVWA  # noqa: E402

d = DVWA("http://194.247.183.45:8081", "high")
print("login", d.login("admin", "password"))
r = d.req("GET", "/index.php")
print("index", r.status_code, r.url, len(r.text))
print("has_login_form", "Login" in r.text, "has_logged", "logged in" in r.text)
print(re.findall(r"logged in[^<]{0,50}", r.text)[:3])
print("cookies", d.s.cookies.get_dict())
r2 = d.req("GET", "/security.php")
print("security_page", r2.status_code, "high_selected" in r2.text,
      re.findall(r"name=['\"]user_token['\"]\s+value=['\"]([a-f0-9]+)", r2.text)[:1])
