import io
import os
import time

ENG = "/root/engagements/testaspnet.vulnweb.com"
REPORT = os.path.join(ENG, "REPORT.md")
INDEX = os.path.join(ENG, "EXPLOIT-INDEX.md")

SECTION = """
## Authentication bypass in login.aspx (added 2026-11-16)

Severity: CVSS 9.1 critical (AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N)

### Endpoint

`POST /login.aspx`, parameter `tbUsername` (application/x-www-form-urlencoded,
ASP.NET WebForms with `__VIEWSTATE` / `__EVENTVALIDATION`).

### What happens

The login handler concatenates `tbUsername` into its T-SQL query and treats
"the query returned a row" as a successful login. A tautology therefore
authenticates with an arbitrary password and the application issues a
Forms-authentication ticket (`frmLogin`) for the first row of `users` (admin).

### Evidence

| Step | Result |
|---|---|
| Anonymous, 4 pages | `login signup`, no admin UI |
| Control login, unknown user + wrong password | `ASP.NET_SessionId` only, no `frmLogin` |
| Injected login, tautology + same wrong password | `frmLogin` issued (232 chars), page shows `logout admin post news` |
| Replay `frmLogin` alone in a clean session | all 4 pages render `logout admin` |
| Replay cookie jar from the failed login | back to `login signup` |

Payload behaviour on the same endpoint:

| `tbUsername` | Bytes | View |
|---|---|---|
| `notauser@example.com` | 13 434 | login form |
| `-1' OR 3*2*1=6 AND 000725=000725 -- ` | 14 315 | authenticated as admin |
| `-1' OR 3*2*0=6 AND 000725=000725 -- ` | 13 507 | login form |
| `-1'` | 0 | empty body |
| `-1' OR 1 --` | 0 | empty body |

The ticket is not bound to the session that created it, so one POST is enough to
hold administrative access.

### Correction of an earlier result

A first probe posted only `tbUsername` / `tbPassword` / `btnLogin`, without the
hidden viewstate fields. ASP.NET discarded the request during page load, every
payload returned an identical 13 484-byte error page, and the parameter was
recorded as not vulnerable. Supplying the real hidden fields changes the result:
the tautology authenticates.

### PoC

`exploits/login-authbypass/poc_login_auth_bypass_verify.py` runs the full chain
and prints a per-page verdict. Companion script
`poc_login_response_diff.py` isolates the true/false response difference.

### Remediation

Parameterise the login query; decide authentication by comparing the stored
hash for the specific account rather than by row count; validate the username;
bind the issued ticket to the authenticating session; keep request validation
and generic error pages enabled.
"""

body = io.open(REPORT, encoding="utf-8").read()
if "Authentication bypass in login.aspx" in body:
    print("section already present, nothing to do")
else:
    body = body.rstrip() + "\n" + SECTION
    io.open(REPORT, "w", encoding="utf-8").write(body)
    print("REPORT.md updated:", os.path.getsize(REPORT), "bytes")

line = ("- [login-authbypass](exploits/login-authbypass/poc_login_auth_bypass_verify.py) "
        "- auth bypass via SQLi in login.aspx gives an admin session (CVSS 9.1)\n")
try:
    body = io.open(INDEX, encoding="utf-8").read() if os.path.exists(INDEX) else "# Exploit index\n\n"
    if "login-authbypass" not in body:
        if not body.endswith("\n"):
            body += "\n"
        io.open(INDEX, "w", encoding="utf-8").write(body + line)
        print("EXPLOIT-INDEX.md updated")
    else:
        print("index already lists the exploit")
except Exception as exc:
    print("index update failed:", exc)

print("\n=== REPORT.md headings ===")
for line in io.open(REPORT, encoding="utf-8"):
    if line.startswith("#"):
        print(" ", line.rstrip())
