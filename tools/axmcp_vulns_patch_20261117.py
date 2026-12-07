#!/usr/bin/env python3
"""Fix Acunetix findings retrieval: cursor pagination plus target-based filtering."""
import shutil
import time

PATH = "/opt/axmcp/server.py"

HELPERS = '''def _scan_target_id(scan_id):
    """Resolve the target a scan belongs to (the vulnerabilities API ignores scan_id)."""
    try:
        _, data = ax_api("/api/v1/scans/%s" % scan_id)
        target = (data or {}).get("target_id") or ((data or {}).get("target") or {}).get("target_id")
        if target:
            return target
    except Exception:
        pass
    try:
        _, listing = ax_api("/api/v1/scans?l=50")
        for row in (listing.get("scans") or []):
            if row.get("scan_id") == scan_id:
                return row.get("target_id")
    except Exception:
        pass
    return None


def _collect_vulns(target_id=None, limit=2000):
    """Walk the whole vulnerabilities list with cursor pagination and keep one target."""
    rows, cursor = [], None
    while len(rows) < limit:
        params = {"l": "100"}
        if cursor:
            params["c"] = cursor
        _, data = ax_api("/api/v1/vulnerabilities?%s" % urllib.parse.urlencode(params), timeout=90)
        batch = (data or {}).get("vulnerabilities") or []
        rows.extend(batch)
        page = (data or {}).get("pagination") or {}
        cursors = page.get("cursors") or []
        nxt = data.get("next_cursor") or (cursors[1] if len(cursors) > 1 else None)
        if not batch or not nxt or nxt == cursor:
            break
        cursor = nxt
    if target_id:
        rows = [row for row in rows if row.get("target_id") == target_id]
    return rows


'''

OLD_VULNS_HEAD = '''    params = {"l": str(min(100, max(1, int(args.get("limit") or 100))))}
    if scan_id:
        params["scan_id"] = scan_id
    if target_id:
        params["target_id"] = target_id
    if args.get("severity"):
        params["severity"] = str(args["severity"])
    code, data = ax_api("/api/v1/vulnerabilities?%s" % urllib.parse.urlencode(params))
    vulns = data.get("vulnerabilities") or []
    # this API ignores scan_id/target_id server-side, so filter here
    if scan_id and not target_id:
        try:
            _, _scan = ax_api("/api/v1/scans/%s" % scan_id)
            target_id = _scan.get("target_id")
        except Exception:
            target_id = None
    if target_id:
        vulns = [v for v in vulns if v.get("target_id") == target_id]
'''

NEW_VULNS_HEAD = '''    if scan_id and not target_id:
        target_id = _scan_target_id(scan_id)
    code = 200
    vulns = _collect_vulns(target_id, limit=max(100, int(args.get("limit") or 2000)))
    if args.get("severity"):
        vulns = [v for v in vulns if str(v.get("severity")) == str(args["severity"])]
'''

OLD_CURSOR = '''        page = data.get("pagination") or {}
        cursor = data.get("next_cursor") or page.get("next_cursor")
        if not cursor or not batch:
            break
'''

NEW_CURSOR = '''        page = data.get("pagination") or {}
        cursors = page.get("cursors") or []
        nxt = data.get("next_cursor") or (cursors[1] if len(cursors) > 1 else None)
        if not batch or not nxt or nxt == cursor:
            break
        cursor = nxt
'''

OLD_TARGET = '''    code, scan_info = ax_api("/api/v1/scans/%s" % scan_id)
    scan_target = (scan_info or {}).get("target_id")
'''

NEW_TARGET = '''    scan_target = _scan_target_id(scan_id)
'''


def main():
    src = open(PATH, encoding="utf-8").read()
    assert "def tool_vulns(args):" in src
    assert OLD_VULNS_HEAD in src, "vulns head not found"
    assert OLD_CURSOR in src, "cursor block not found"
    assert OLD_TARGET in src, "target block not found"

    if "_collect_vulns" not in src:
        src = src.replace("def tool_vulns(args):", HELPERS + "def tool_vulns(args):", 1)
    src = src.replace(OLD_VULNS_HEAD, NEW_VULNS_HEAD, 1)
    src = src.replace(OLD_CURSOR, NEW_CURSOR, 1)
    src = src.replace(OLD_TARGET, NEW_TARGET, 1)

    backup = "%s.%d.bak" % (PATH, int(time.time()))
    shutil.copy2(PATH, backup)
    with open(PATH, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("backup:", backup)
    print("helpers:", "_collect_vulns" in src, "| cursor_v2:", "cursors[1]" in src)


if __name__ == "__main__":
    main()
