set -u
BIN=/usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike
/usr/bin/python3 - "$BIN" <<'EOF'
import sys,re
d=open(sys.argv[1],'rb').read().decode('latin-1')
print("== experimental endpoints ==")
for m in sorted(set(re.findall(r'/experimental/[a-z0-9/_:{}.-]+', d)))[:40]:
    print(" ", m)
print("== mcp tool id construction ==")
for pat in [r'mcp:\$\{', r'`mcp:', r'mcp_server_name', r'category:"mcp"', r'category:\s*"mcp"']:
    ms=list(re.finditer(pat,d))
    print("--",pat,len(ms))
    for m in ms[:3]:
        print("   ", d[max(0,m.start()-260):m.start()+200].replace("\n"," ")[:460])
EOF
