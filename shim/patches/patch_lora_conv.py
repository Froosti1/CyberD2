#!/usr/bin/env python3
"""Добавляет permute/_delta в LoraTorchTensor конвертера llama.cpp (MLA kv_b transpose)."""
import shutil, time

P = "/root/llama.cpp/convert_lora_to_gguf.py"
bak = P + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
src = open(P, encoding="utf-8").read()

anchor = "    def contiguous(self) -> LoraTorchTensor:"
if "def _delta(self)" in src:
    print("already patched")
    raise SystemExit(0)
if anchor not in src:
    print("ANCHOR NOT FOUND")
    raise SystemExit(2)

methods = '''    def _delta(self) -> Tensor:
        """Материализует дельту W = B @ A формы (..., out, in)."""
        return torch.matmul(self._lora_B.float(), self._lora_A.float())

    def permute(self, *dims: int) -> LoraTorchTensor:
        """Перестановка осей дельты с пересборкой LoRA через SVD (ранг сохраняется)."""
        d = self._delta().permute(*dims)
        r = self._rank
        lead = tuple(d.shape[:-2])
        out_dim, in_dim = int(d.shape[-2]), int(d.shape[-1])
        m = d.reshape(-1, in_dim)
        U, S, Vh = torch.linalg.svd(m, full_matrices=False)
        U, S, Vh = U[:, :r], S[:r], Vh[:r, :]
        B = (U * S.unsqueeze(0)).reshape(*lead, out_dim, r)
        A = Vh.reshape(*((1,) * len(lead)), r, in_dim).expand(*lead, r, in_dim)
        dt = self._lora_A.dtype
        return LoraTorchTensor(A.to(dt).contiguous(), B.to(dt).contiguous())

'''

shutil.copy2(P, bak)
src = src.replace(anchor, methods + anchor, 1)
open(P, "w", encoding="utf-8").write(src)
print("patched:", P, "backup:", bak)
