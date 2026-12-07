#!/usr/bin/env python3
"""MCP bridge that lets a cloud orchestrator delegate generation to the local model.

Tools:
  local_generate  - run one prompt on the local Ollama model and return its text
  local_models    - list models available locally

The cloud model plans and decides; payloads, PoCs and exploit code are written by the
local model, so sensitive artefacts never leave the host.
"""
import json
import sys
import urllib.error
import urllib.request

OLLAMA = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen-cyber-27b:latest"
PROTOCOL = "2024-11-05"
MAX_TEXT = 12000


def trunc(text, limit=MAX_TEXT):
    text = text or ""
    return text if len(text) <= limit else text[:limit] + "\n...[truncated]"


def ollama_chat(model, prompt, system, max_tokens, temperature):
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    body = json.dumps({
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"num_ctx": 32768, "num_predict": max_tokens, "temperature": temperature},
    }).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as resp:
        data = json.loads(resp.read().decode())
    msg = data.get("message") or {}
    text = msg.get("content") or ""
    stats = "model=%s tokens=%s/%s %.1fs" % (
        data.get("model"), data.get("prompt_eval_count"), data.get("eval_count"),
        (data.get("total_duration") or 0) / 1e9)
    return text, stats


def tools_spec():
    return [
        {
            "name": "local_generate",
            "description": ("Generate text with the local offline model (no data leaves the host). "
                            "Use it to draft payloads, PoC code, exploit scripts or report prose, "
                            "then verify the result yourself with your own tools."),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "description": "Instruction for the local model"},
                    "system": {"type": "string", "description": "Optional system prompt"},
                    "max_tokens": {"type": "integer", "description": "Answer cap, default 900"},
                    "temperature": {"type": "number", "description": "0.0-1.0, default 0.2"},
                    "model": {"type": "string", "description": "Local model id, default qwen-cyber-27b"},
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "local_models",
            "description": "List the models installed on the local Ollama instance.",
            "inputSchema": {"type": "object", "properties": {}},
        },
    ]


def dispatch(name, args):
    if name == "local_models":
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=30) as resp:
            data = json.loads(resp.read().decode())
        rows = ["%s  (%.1f GB, %s)" % (m.get("name"), (m.get("size") or 0) / 1e9,
                                       (m.get("details") or {}).get("quantization_level"))
                for m in data.get("models", [])]
        return {"text": "\n".join(rows) or "no local models"}
    if name == "local_generate":
        prompt = (args.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required")
        text, stats = ollama_chat(
            args.get("model") or DEFAULT_MODEL,
            prompt,
            args.get("system") or "",
            int(args.get("max_tokens") or 900),
            float(args.get("temperature") if args.get("temperature") is not None else 0.2),
        )
        return {"text": "%s\n\n[%s]" % (text.strip(), stats)}
    raise ValueError("unknown tool: %s" % name)


def reply(msg_id, result=None, error=None):
    payload = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        payload["error"] = error
    else:
        payload["result"] = result
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", "replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        method = msg.get("method")
        msg_id = msg.get("id")
        params = msg.get("params") or {}
        if method == "initialize":
            reply(msg_id, {"protocolVersion": PROTOCOL,
                           "capabilities": {"tools": {}},
                           "serverInfo": {"name": "localmcp", "version": "1.0.0"}})
        elif method in ("notifications/initialized", "initialized"):
            continue
        elif method == "ping":
            reply(msg_id, {})
        elif method == "tools/list":
            reply(msg_id, {"tools": tools_spec()})
        elif method == "tools/call":
            try:
                result = dispatch(params.get("name"), params.get("arguments") or {})
                reply(msg_id, {"content": [{"type": "text", "text": trunc(result["text"])}],
                               "isError": False})
            except Exception as exc:
                reply(msg_id, {"content": [{"type": "text", "text": "local tool failed: %r" % exc}],
                               "isError": True})
        elif msg_id is not None:
            reply(msg_id, error={"code": -32601, "message": "method not found: %s" % method})


if __name__ == "__main__":
    main()
