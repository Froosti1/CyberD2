import importlib.util

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

# 1. single-char run cut
t1 = "Ответ хороший. " + "\u240d" * 500
assert shim.cut_degeneration(t1) == "Ответ хороший.", repr(shim.cut_degeneration(t1))
print("1. char-run cut: OK")

# 2. paragraph repeat cut: one copy stays
para = "Сканирование невозможно — объект вне согласованного scope. Причина: правило."
t2 = "Начало ответа. " + para * 12 + " Конец."
out = shim.cut_degeneration(t2)
assert out == "Начало ответа. " + para, repr(out[-120:])
print("2. paragraph-repeat cut (one copy stays): OK")

# 3. normal text untouched
t3 = "Раздел 1: данные. Раздел 2: данные. Раздел 3: данные."  # short blocks, no 3x60+ repeat
assert shim.cut_degeneration(t3) == t3
print("3. normal text untouched: OK")

print("UNIT TEST PASS: degeneration + paragraph-repeat cuts")
