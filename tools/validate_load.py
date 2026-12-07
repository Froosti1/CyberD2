from datasets import load_dataset

d = load_dataset("json", data_files="/root/datasets/sft27/train.jsonl")
print("loaded:", len(d["train"]), "records")
