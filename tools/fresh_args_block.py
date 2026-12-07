ARG_VALUE_RE = re.compile(
    r"(?:^|[?&;\"'\s])(user_token|dvwaSession|PHPSESSID)=([A-Za-z0-9]{8,64})")


def _all_tool_text(msgs):
    """Склеенный текст всех результатов инструментов (role=tool)."""
    out = []
    for m in msgs or []:
        if isinstance(m, dict) and m.get("role") == "tool":
            out.append(str(m.get("content") or ""))
    return "\n".join(out)


def gate_fresh_args(tool_calls, data):
    """Не даёт подставить токен, которого не было ни в одном выводе инструмента.

    Модели v47/v48 вместо реального user_token из HTML подставляли
    синтетический 32-hex. Здесь значение сверяется с фактическим выводом:
    если его там нет, вызов заменяется машинным маркером
    SHIM_GUARD=STALE_ARG:<имя>, чтобы модель сняла значение заново.
    """
    if not tool_calls:
        return tool_calls
    msgs = (data or {}).get("messages") or []
    if not _is_mission(msgs):
        return tool_calls
    blob = _all_tool_text(msgs)
    if not blob:
        return tool_calls
    low = blob.lower()
    for tc in tool_calls:
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") or {}
        raw = fn.get("arguments")
        try:
            d = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
        except Exception:
            continue
        cmd = d.get("command") if isinstance(d, dict) else None
        if not cmd or not isinstance(cmd, str):
            continue
        bad = None
        for m in ARG_VALUE_RE.finditer(cmd):
            name, val = m.group(1), m.group(2)
            if val.lower() in low:
                continue
            # Команда сама добывает токен (grep/sed/awk по ответу) — не мешаем.
            if re.search(r"(?:grep|sed|awk)[^|;&\n]{0,160}" + re.escape(name), cmd):
                continue
            bad = (name, val)
            break
        if not bad:
            continue
        fn["name"] = "bash"
        fn["arguments"] = json.dumps(
            {"command": _guard_cmd("STALE_ARG", bad[0]),
             "description": "shim:stale_arg"}, ensure_ascii=False)
        _policy_log("fresh_args",
                    "denied=%s value=%s... len=%d"
                    % (bad[0], bad[1][:8], len(bad[1])))
    return tool_calls


