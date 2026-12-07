import struct, sys

T = {0:'B',1:'b',2:'H',3:'h',4:'I',5:'i',6:'f',7:'?',10:'Q',11:'q',12:'d'}

def rd(f, fmt):
    s = struct.calcsize(fmt)
    return struct.unpack(fmt, f.read(s))[0]

def rstr(f):
    n = rd(f, '<Q')
    return f.read(n).decode('utf-8', 'replace')

def val(f, t):
    if t in T: return rd(f, '<'+T[t])
    if t == 8: return rstr(f)
    if t == 9:
        at = rd(f, '<I'); n = rd(f, '<Q')
        return [val(f, at) for _ in range(n)]
    raise ValueError(t)

def main(path):
    with open(path, 'rb') as f:
        assert f.read(4) == b'GGUF'
        ver = rd(f, '<I'); nt = rd(f, '<Q'); nkv = rd(f, '<Q')
        meta = {}
        for _ in range(nkv):
            k = rstr(f); t = rd(f, '<I'); meta[k] = val(f, t)
        for k, v in meta.items():
            if isinstance(v, list): continue
            print(f"{k} = {v}")

main(sys.argv[1])
