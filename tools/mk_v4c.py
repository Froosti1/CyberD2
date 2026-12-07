import json
import urllib.request

BASE = "http://127.0.0.1:11434"


def call(path, body, timeout=600):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    return urllib.request.urlopen(req, timeout=timeout).read().decode()


body = {
    "model": "glm-4.7-flash-ft:v4c",
    "from": "glm-4.7-flash-ft:v4b",
    "parameters": {
        "temperature": 0.3,
        "top_p": 0.9,
        "min_p": 0.02,
        "repeat_penalty": 1.08,
    },
    "stream": False,
}
out = call("/api/create", body)
print("CREATE:", out[:300])

show = json.loads(call("/api/show", {"model": "glm-4.7-flash-ft:v4c"}, 120))
print("PARAMETERS:", str(show.get("parameters")).replace("\n", " | ")[:400])
print("TEMPLATE_HEAD:", str(show.get("template"))[:80].replace("\n", " "))
