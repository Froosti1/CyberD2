import json,sys,urllib.request,os
tok=open('/home/user/.hf_token').read().strip()
def tree(repo,path=''):
    url=f"https://huggingface.co/api/datasets/trendmicro-ailab/{repo}/tree/main/{path}"
    req=urllib.request.Request(url,headers={'Authorization':f'Bearer {tok}'})
    return json.load(urllib.request.urlopen(req,timeout=60))
def walk(repo,path='',acc=None,depth=0):
    if acc is None: acc=[]
    for e in tree(repo,path):
        if e['type']=='directory':
            if depth<3: walk(repo,e['path'],acc,depth+1)
        else:
            acc.append((e['path'],e.get('size',0)))
    return acc
for r in ['Primus-Instruct','Primus-Seed']:
    a=walk(r)
    tot=sum(s for _,s in a)
    print(f"== {r}: {len(a)} files, {tot/1e6:.1f} MB")
    for p,s in sorted(a,key=lambda x:-x[1])[:12]:
        print(f"  {s/1e6:9.2f} MB  {p}")
