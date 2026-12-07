import re
import sys

sys.path.insert(0, "/root")
from dvwa_prescan import DVWA  # noqa: E402

d = DVWA("http://194.247.183.45:8081", "high")
print("login", d.login("admin", "password"))
for path in ("/vulnerabilities/exec/", "/vulnerabilities/sqli/"):
    p = d.req("GET", path)
    m = re.search(r"Security Level[^<]*<[^>]*>([^<]*)", p.text)
    print(path, p.status_code, "level_marker=", (m.group(1).strip() if m else "?"))
    idx = p.text.find("user_token")
    print(" token_idx", idx, repr(p.text[max(0, idx - 60):idx + 90]) if idx >= 0 else "NONE")
    print(" csrf", "csrf" in p.text.lower(), "include", "include.php" in p.text)
