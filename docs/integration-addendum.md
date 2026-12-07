
---

## 8. Panel scans, reports and the mission pipeline (verified 2026-11-16)

The earlier note that "the Acunetix worker is not registered" is **refuted**.
The worker record `ffffffff-ffff-ffff-ffff-ffffffffffff` ("Main Installation")
is a synthetic placeholder; scans are executed by a local `wvsc` process that
`opsrv` spawns itself, so no worker registration is needed.

### 8.1 Scan starts and completes from the panel API

```
POST /api/v1/scans
{"target_id":"36edf1df-9506-4ffe-846e-21e969f949ca",
 "profile_id":"11111111-1111-1111-1111-111111111111",
 "schedule":{"disable":false,"start_date":"2026-11-16T18:10:40+00:00"}}

201 Created
Location: /api/v1/scans/<scan_id>
```

`scan_id` is returned **only in the Location header**, never in the body.
`POST /api/v1/targets/<id>/scans` does not exist in 13.x and answers 404 — that
was the reason the MCP `acunetix_scan_start` tool never started anything.

Observed end to end:

| scan_id | session | status | progress | engine process |
|---|---|---|---|---|
| `49a1e417-5382-4471-96e2-25253a771a41` | `70a3b4ef-…` | completed | 100 | `wvsc /scan … /profile Default` |
| `b28664d6-9502-458d-9332-b13b5745c18f` | `4ecc5b87-…` | completed | 100 | `wvsc /scan … /profile Default` |

Both ran as user `acunetix`, wrote `logfile.csv` (13–15 MB) into
`/home/acunetix/.acunetix/data/temp/<session>_*/`, and the temp directory was
removed by `opsrv` on completion.

Findings are ingested **while** the scan runs, with CVSS already attached, e.g.
`4031838443632854064` SQL injection `ReadNews.aspx` `id` `cvss 10.0`,
`4031838587614921788` IIS tilde `cvss 7.5`,
`4031838641025188939` XSS `ReadNews.aspx` `NewsAd` `cvss 5.3`.

`progress` stays `0` for most of the run because `wvsc` posts status to
`https://localhost:3443/status/v1/<session>/wvs`, which answers 404 in this
build; the counter jumps to 100 at completion. Cosmetic only.

### 8.2 PDF report works

The request body was recovered from the panel bundle
(`/home/acunetix/.acunetix/v_200217097/ui/scripts/app-bundle.js`):

```js
n.template_id = e; n.source.list_type = t.listType;
n.source.id_list = t.idList           // not list_id
```

Working request:

```json
{"template_id":"11111111-1111-1111-1111-111111111111",
 "source":{"list_type":"scans","id_list":["b28664d6-9502-458d-9332-b13b5745c18f"]}}
```

`201` + `Location: /api/v1/reports/<report_id>`; the job walks
`queued → processing → completed`, then `download` lists an `.html` and a `.pdf`
URL with per-report hashes. A report requested for a **running** scan stays in
`processing` and never finishes — generate only after the scan is `completed`.

Result: `/root/engagements/testaspnet.vulnweb.com/acunetix/acunetix-panel-report.pdf`,
318 223 bytes, header `%PDF-`.

Root cause of the earlier hang: the bundled Chromium (build from 2019) dies in
this container without `--no-sandbox` —
`FATAL:gpu_data_manager_impl_private.cc: The display compositor is frequently crashing`.
With `--no-sandbox` the same binary renders the page correctly. Fix applied:

```
chrome            -> shell wrapper
chrome.orig       -> original 157 MB binary
wrapper           -> exec chrome.orig --no-sandbox "$@"
```

No Acunetix file was patched, only wrapped; `chrome.orig` keeps the original binary.

### 8.3 MCP client repaired (`/opt/axmcp/server.py`)

Four defects were fixed in the MCP server that CyberStrike calls:

1. `ax_api` used `urllib.urlopen` without a cookie jar; the API binds a session
   to both `ui_session` and `X-Auth`, so every call after login returned 401.
   Now a shared `http.cookiejar.CookieJar` opener is used.
2. `ax_login` sent the plaintext password and read `token` from the body. The
   real contract is `sha256(password)` hex, `logout_previous:true`, and the token
   in the `X-Auth` **response header**.
3. `tool_scan_start` posted to `/api/v1/targets/<id>/scans` (404) and parsed
   `scan_id` from the body. Now `POST /api/v1/scans` with
   `target_id`+`profile_id`+`schedule`, `scan_id` from `Location`.
4. `tool_report` sent an extra `description` property (rejected as
   `extra_properties`) and guessed the download path. Now the exact
   `{template_id, source{list_type,id_list}}` body, polling until `completed`,
   then downloading the URL returned in `download[]`.

Backup: `/root/backup/server.py.<epoch>.bak`.

Verified tool calls after the patch:

```
acunetix_status      http 200, user/role/licence returned
acunetix_targets     1 target: 36edf1df-9506-4ffe-846e-21e969f949ca
acunetix_scan_status status completed, threat 3
acunetix_vulns       8 findings {high: 7, medium: 1}
acunetix_report      report saved ... .pdf (318223 bytes), 5.1 s
acunetix_scan_start  http 201, scan_id 1703085d-878c-4cd3-b644-4737aa1c7654,
                     status processing, threat 2 -> 3
tools/list           16 tools registered
```

### 8.4 Mission rule

`AGENTS.md` (all three copies: `/AGENTS.md`, `/root/AGENTS.md`,
`/root/.config/cyberstrike/AGENTS.md`) now carries rule 8: every mission starts
with the Acunetix pass — `acunetix_target_add` → `acunetix_scan_start` → poll
`acunetix_scan_status` until completed → `acunetix_import` + `acunetix_report` →
reproduce each high/critical finding with an own request → `exploit_save` →
`report_vulnerability`. If the instance is unreachable the report must say so.
