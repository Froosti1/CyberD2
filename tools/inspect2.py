import pandas as pd
import json

print("=== Nyx vulnerability-reports ===")
df = pd.read_parquet("/root/datasets/glm53ext/raw/NyxFoundation_vulnerability-reports/defi/train.parquet")
print("cols:", list(df.columns))
print(df.head(2).to_string()[:800])

print()
print("=== ctibench ===")
for f in ("/root/hf-data/ctibench_r1.parquet", "/root/hf-data/ctibench_o1.parquet"):
    df = pd.read_parquet(f)
    print(f, "cols:", list(df.columns), "rows:", len(df))

print()
print("=== primus ===")
import glob
files = glob.glob("/root/datasets/ext2/primus/**/*.json*", recursive=True)[:5]
print(files)
for f in files[:2]:
    try:
        d = json.load(open(f, encoding="utf-8"))
        if isinstance(d, list):
            print(f, "list len", len(d), "first:", json.dumps(d[0], ensure_ascii=False)[:300])
        else:
            print(f, "keys:", list(d.keys())[:8])
    except Exception as e:
        print(f, "err", e)
