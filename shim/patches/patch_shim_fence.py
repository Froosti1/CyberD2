#!/usr/bin/env python3
"""Shim fallback: turn a fenced shell command into a real tool_call.

Fine-tuned GLM-4.7 emits ```bash blocks (plus stray </arg_value></tool_call>
markup) instead of native tool_calls on long panel prompts. The panel does not
execute text, so the mission stalls. This patch detects that shape in the
upstream response and injects a synthetic tool_call for the `bash` tool,
leaving normal behaviour untouched when a real tool_call is present.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

HELPERS = r'''
FENCE_RE = re.compile(r"```(?:bash|sh|shell|zsh|console)?[ \t]*\n(.*?)```", re.S)
JUNK_RE = re.compile(r"</?(?:arg_value|arg_key|tool_call|tool_calls|function_calls|function)>")


def extract_command(text):
    """Return a shell command from the first fenced block, or None."""
    if not text or "```" not in text:
        return None
    t = JUNK_RE.sub("", text)
    m = FENCE_RE.search(t)
    if not m:
        return None
    lines = [ln.rstrip() for ln in m.group(1).split("\n")]
    lines = [ln for ln in lines if ln.strip() and not ln.strip().startswith("#")]
    return "\n".join(lines).strip() or None


def tool_map(data):
    """name -> schema for the tools offered in this request."""
    out = {}
    for t in data.get("tools") or []:
        fn = (t or {}).get("function") or {}
        if fn.get("name"):
            out[fn["name"]] = fn.get("parameters") or {}
    return out


def synth_tool_call(text, tmap):
    """Build an OpenAI tool_call for bash from a fenced command, or None."""
    cmd = extract_command(text)
    if not cmd or "bash" not in (tmap or {}):
        return None
    params = tmap["bash"] or {}
    props = params.get("properties") or {}
    required = params.get("required") or []
    args = {}
    for name in required:
        if name in ("command", "cmd", "script"):
            args[name] = cmd
        elif name == "description":
            args[name] = "Выполнение шага миссии"
        elif name == "timeout":
            args[name] = 120
        else:
            return None
    if "command" not in args:
        if "command" in props or not required:
            args["command"] = cmd
        else:
            return None
    return {"index": 0, "id": "call_shim_fence", "type": "function",
            "function": {"name": "bash", "arguments": json.dumps(args, ensure_ascii=False)}}


def note_fence(cmd):
    if not TOOL_LOG:
        return
    try:
        with open(TOOL_LOG, "a", encoding="utf-8") as f:
            f.write("fence->tool_call len=%d cmd=%s\n" % (len(cmd), cmd.split("\n")[0][:120]))
    except Exception:
        pass

'''


def patch():
    with open(P, encoding="utf-8") as f:
        src = f.read()

    if "extract_command" in src:
        print("already patched")
        return

    if "\nimport re\n" not in src:
        if "\nimport json\n" not in src:
            raise SystemExit("unexpected header")
        src = src.replace("\nimport json\n", "\nimport json\nimport re\n", 1)

    anchor1 = "def prune_tools(data):"
    if anchor1 not in src:
        raise SystemExit("anchor helpers missing")
    src = src.replace(anchor1, HELPERS.lstrip("\n") + anchor1, 1)

    anchor2 = ("        length = int(self.headers.get(\"Content-Length\") or 0)\n")
    if anchor2 not in src:
        raise SystemExit("anchor init missing")
    src = src.replace(anchor2, anchor2 + "        self._tc_seen = False\n        self._buf = []\n        self._tmap = {}\n", 1)

    anchor3 = ("                    tb, ta, tnames = prune_tools(data)\n"
               "                    inject_contract(data)\n")
    if anchor3 not in src:
        raise SystemExit("anchor tools missing")
    src = src.replace(anchor3, anchor3 + "                    self._tmap = tool_map(data)\n", 1)

    anchor4 = ("                        try:\n"
               "                            obj = json.loads(payload)\n"
               "                            fix_payload(obj)\n"
               "                            line = \"data: \" + json.dumps(obj, ensure_ascii=False) + \"\\n\"\n"
               "                        except Exception:\n"
               "                            pass\n")
    if anchor4 not in src:
        raise SystemExit("anchor sse missing")

    new4 = ("                        try:\n"
            "                            obj = json.loads(payload)\n"
            "                            fix_payload(obj)\n"
            "                            _ch = (obj.get(\"choices\") or [{}])[0]\n"
            "                            _d = _ch.get(\"delta\") or {}\n"
            "                            if _d.get(\"tool_calls\"):\n"
            "                                self._tc_seen = True\n"
            "                            _c = _d.get(\"content\")\n"
            "                            if isinstance(_c, str) and _c:\n"
            "                                self._buf.append(_c)\n"
            "                            if _ch.get(\"finish_reason\") and not self._tc_seen:\n"
            "                                _tc = synth_tool_call(\"\".join(self._buf), self._tmap)\n"
            "                                if _tc:\n"
            "                                    note_fence(json.loads(_tc[\"function\"][\"arguments\"])[\"command\"])\n"
            "                                    _syn = {\"id\": \"chatcmpl-shim\", \"object\": \"chat.completion.chunk\",\n"
            "                                            \"created\": 0, \"model\": obj.get(\"model\", \"\"),\n"
            "                                            \"choices\": [{\"index\": 0,\n"
            "                                                         \"delta\": {\"tool_calls\": [_tc]},\n"
            "                                                         \"finish_reason\": None}]}\n"
            "                                    _s = (\"data: \" + json.dumps(_syn, ensure_ascii=False) + \"\\n\").encode(\"utf-8\")\n"
            "                                    self.wfile.write(b\"%x\\r\\n\" % len(_s) + _s + b\"\\r\\n\")\n"
            "                                    self.wfile.flush()\n"
            "                                    _ch[\"finish_reason\"] = \"tool_calls\"\n"
            "                            line = \"data: \" + json.dumps(obj, ensure_ascii=False) + \"\\n\"\n"
            "                        except Exception:\n"
            "                            pass\n")
    src = src.replace(anchor4, new4, 1)

    anchor5 = ("        try:\n"
               "            obj = json.loads(data)\n"
               "            fix_payload(obj)\n"
               "            data = json.dumps(obj, ensure_ascii=False).encode()\n")
    if anchor5 not in src:
        raise SystemExit("anchor json missing")
    new5 = ("        try:\n"
            "            obj = json.loads(data)\n"
            "            fix_payload(obj)\n"
            "            _m = obj.get(\"message\") or {}\n"
            "            if isinstance(_m, dict) and not _m.get(\"tool_calls\"):\n"
            "                _tc = synth_tool_call(_m.get(\"content\") or \"\", self._tmap)\n"
            "                if _tc:\n"
            "                    _m[\"tool_calls\"] = [_tc]\n"
            "                    obj[\"choices\"] = obj.get(\"choices\") or []\n"
            "            data = json.dumps(obj, ensure_ascii=False).encode()\n")
    src = src.replace(anchor5, new5, 1)

    shutil.copy2(P, f"{P}.bak-fence-{time.strftime('%H%M%S')}")
    with open(P, "w", encoding="utf-8") as f:
        f.write(src)

    import py_compile
    py_compile.compile(P, doraise=True)
    print("patched ok")


patch()
