#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make LoRA dropout configurable in train_v6.py.

peft's ParamWrapper, which is what a fused MoE expert parameter becomes, refuses
lora_dropout != 0:

    ValueError: lora.ParamWrapper does not work with lora_dropout != 0.

The proven rounds (v24/v26) used dropout 0.05, so the default stays 0.05 and the
expert run has to pass LORA_DROPOUT=0 explicitly. Nothing else is touched.
"""
import os
import py_compile
import shutil
import sys

PATH = "/root/train_v6.py"
OLD = "lora_dropout=0.05,"
NEW = 'lora_dropout=float(os.environ.get("LORA_DROPOUT", "0.05")),'


def main():
    if not os.path.exists(PATH):
        print("нет файла", PATH)
        return 1
    src = open(PATH, encoding="utf-8").read()
    if NEW in src:
        print("уже патчено")
        return 0
    if src.count(OLD) != 1:
        print("ожидал ровно одно вхождение lora_dropout=0.05, нашёл", src.count(OLD))
        return 1
    if "import argparse, json, math, os, re, sys, time" not in src:
        print("проверь импорт os — строка импорта изменилась")
        return 1
    out = src.replace(OLD, NEW, 1)
    shutil.copy2(PATH, PATH + ".bak-dropout")
    open(PATH, "w", encoding="utf-8").write(out)
    py_compile.compile(PATH, doraise=True)
    print("готово: dropout берётся из LORA_DROPOUT (по умолчанию 0.05)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
