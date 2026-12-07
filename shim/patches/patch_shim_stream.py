#!/usr/bin/env python3
"""Buffer streamed tool_call deltas and repair the complete call set once.

Ollama splits a tool call (and parallel calls) across SSE chunks: name in one
delta, arguments in pieces, one call per chunk. Per-chunk repairs therefore miss
required defaults and cannot see sibling calls, which is how duplicate reports
slipped through. Buffer per index, rebuild at finish_reason, then run defaults,
report repair and the duplicate guard on the consolidated list.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

MERGE = '''                            _tcs = _d.get("tool_calls")
                            if _tcs:
                                for _t in _tcs:
                                    _idx = _t.get("index", 0)
                                    _slot = self._tcbuf.setdefault(
                                        _idx, {"id": None, "type": "function",
                                               "function": {"name": "", "arguments": ""}})
                                    if _t.get("id"):
                                        _slot["id"] = _t["id"]
                                    _fn = _t.get("function") or {}
                                    if _fn.get("name"):
                                        _slot["function"]["name"] = _fn["name"]
                                    if _fn.get("arguments"):
                                        _slot["function"]["arguments"] += _fn["arguments"]
                                _d.pop("tool_calls", None)
                                self._tc_seen = True
                                if not _d.get("content") and not _ch.get("finish_reason"):
                                    continue
'''

CONSOLIDATE = '''                            if _ch.get("finish_reason") and self._tcbuf:
                                _tcs_all = [self._tcbuf[k] for k in sorted(self._tcbuf)]
                                for _i, _t in enumerate(_tcs_all):
                                    _t["index"] = _i
                                fill_tool_defaults(_tcs_all, self._tmap)
                                repair_report_args(_tcs_all, data)
                                guard_duplicate_report(_tcs_all, data, self._tmap)
                                _syn2 = {"id": "chatcmpl-shim", "object": "chat.completion.chunk",
                                         "created": 0, "model": obj.get("model", ""),
                                         "choices": [{"index": 0,
                                                      "delta": {"tool_calls": _tcs_all},
                                                      "finish_reason": None}]}
                                _s2 = ("data: " + json.dumps(_syn2, ensure_ascii=False) + "\\n\\n").encode("utf-8")
                                self.wfile.write(b"%x\\r\\n" % len(_s2) + _s2 + b"\\r\\n")
                                self.wfile.flush()
                                _ch["finish_reason"] = "tool_calls"
                                self._tcbuf = {}
'''

src = open(P, encoding="utf-8").read()

a0 = '        ctype = resp.getheader("Content-Type", "") or ""\n'
if a0 not in src:
    raise SystemExit("anchor ctype missing")
src = src.replace(a0, a0 + "        self._tcbuf = {}\n", 1)

a1 = ('                            fill_tool_defaults(_d.get("tool_calls"), self._tmap)\n'
      '                            repair_report_args(_d.get("tool_calls"), data)\n'
      '                            guard_duplicate_report(_d.get("tool_calls"), data, self._tmap)\n'
      '                            if _d.get("tool_calls"):\n'
      '                                self._tc_seen = True\n')
if a1 not in src:
    raise SystemExit("anchor merge missing")
src = src.replace(a1, MERGE, 1)

a2 = '                            if _ch.get("finish_reason") and not self._tc_seen:\n'
if a2 not in src:
    raise SystemExit("anchor finish missing")
src = src.replace(a2, CONSOLIDATE + a2, 1)

shutil.copy2(P, f"{P}.bak-stream-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile
py_compile.compile(P, doraise=True)
print("patched ok")
