import importlib.util

for m in ("curl_cffi", "requests", "httpx", "urllib3"):
    print(m, bool(importlib.util.find_spec(m)))
