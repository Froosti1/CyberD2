#!/usr/bin/env python3
"""Try to repair the corrupted OpenSSH private key and validate any candidate with ssh-keygen."""
import base64
import itertools
import os
import struct
import subprocess
import tempfile

SRC = "/home/user/aipaf.key"
TARGET_FP = "SHA256:IOPMlviCVSOe1PbihFmIr7CAIdp170QLskEFumjT0qYG"


def load_lines():
    raw = open(SRC, "rb").read().decode("utf-8", "replace").replace("\r", "")
    body = []
    inside = False
    for line in raw.splitlines():
        if line.startswith("-----BEGIN"):
            inside = True
            continue
        if line.startswith("-----END"):
            inside = False
            break
        if inside:
            body.append(line.strip())
    return body


def parse(blob):
    """Parse openssh-key-v1; return (ok, detail)."""
    if not blob.startswith(b"openssh-key-v1\x00"):
        return False, "bad magic"
    i = len(b"openssh-key-v1\x00")

    def rd_str():
        nonlocal i
        if i + 4 > len(blob):
            raise ValueError("truncated len")
        n = struct.unpack(">I", blob[i:i + 4])[0]
        i += 4
        if i + n > len(blob):
            raise ValueError("truncated data")
        v = blob[i:i + n]
        i += n
        return v

    try:
        cipher = rd_str()
        kdf = rd_str()
        kdfopt = rd_str()
        nkeys = struct.unpack(">I", blob[i:i + 4])[0]
        i += 4
        pub = rd_str()
        priv = rd_str()
    except Exception as exc:
        return False, "parse: %s" % exc
    return True, "cipher=%s kdf=%s nkeys=%d pub=%dB priv=%dB total=%dB" % (
        cipher.decode(errors="replace"), kdf.decode(errors="replace"), nkeys,
        len(pub), len(priv), len(blob))


def try_candidate(b64, label):
    try:
        blob = base64.b64decode(b64, validate=False)
    except Exception as exc:
        return False, "b64: %s" % exc
    ok, detail = parse(blob)
    if not ok:
        return False, detail

    pem = ("-----BEGIN OPENSSH PRIVATE KEY-----\n"
           + "\n".join(b64[i:i + 70] for i in range(0, len(b64), 70))
           + "\n-----END OPENSSH PRIVATE KEY-----\n")
    with tempfile.NamedTemporaryFile("w", suffix=".key", delete=False) as fh:
        fh.write(pem)
        path = fh.name
    os.chmod(path, 0o600)
    r = subprocess.run(["ssh-keygen", "-y", "-f", path], capture_output=True, text=True)
    if r.returncode == 0:
        fp = subprocess.run(["ssh-keygen", "-lf", "-"], input=r.stdout,
                            capture_output=True, text=True).stdout.strip()
        os.unlink(path)
        hit = TARGET_FP in fp
        return True, "%s | fp=%s | MATCH=%s" % (detail, fp.split()[1] if fp else "?", hit)
    os.unlink(path)
    return False, "%s | ssh-keygen: %s" % (detail, r.stderr.strip().splitlines()[0][:80] if r.stderr else "?")


lines = load_lines()
print("lines:", [len(x) for x in lines])
joined = "".join(lines)
print("joined len:", len(joined))

print("\n=== candidate 1: as-is")
print(try_candidate(joined, "as-is"))

# The corruption duplicated a chunk: try removing one copy of the repeated segment.
dupes = [
    "QyNTUxOQAAACBrfC84n3vkKehh",
    "2AAAAAtzc2gtZWQyNTUxOQ",
    "AAAEC6P6dNbBh6zW9ErP2LmPW9Mv5VqU8oKz31Um",
]
print("\n=== candidate 2: drop first duplicate occurrence")
for d in dupes:
    if joined.count(d) > 1:
        cand = joined.replace(d, "", 1)
        print(" dup %-32s -> %s" % (d[:30], try_candidate(cand, "dedupe")[1]))

print("\n=== candidate 3: drop individual lines")
for idx in range(len(lines)):
    cand = "".join(l for j, l in enumerate(lines) if j != idx)
    ok, det = try_candidate(cand, "drop%d" % idx)
    if ok:
        print(" drop line %d -> %s" % (idx + 1, det))

print("\n=== candidate 4: reorder adjacent lines")
for a, b in itertools.permutations(range(len(lines)), 2):
    if abs(a - b) != 1:
        continue
    order = list(range(len(lines)))
    order[a], order[b] = order[b], order[a]
    cand = "".join(lines[j] for j in order)
    ok, det = try_candidate(cand, "swap")
    if ok:
        print(" swap %d<->%d -> %s" % (a + 1, b + 1, det))

print("\ndone")
