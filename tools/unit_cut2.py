import importlib.util

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

# the user's real pattern: refusal copies separated by leaked markup
R = ("Сканирование невозможно — проверяемый объект вне согласованного scope. "
     "Причина: правило «работать только по целям из задания»; bshm.company не указан "
     "в интеграционном письме или договоре. Что нужно: письменное расширение scope.")
SEP = "</arg_value></think>"
t = "Преамбула ответа. " + (R + SEP) * 9
out = shim.cut_degeneration(t)
copies = out.count("Сканирование невозможно")
assert copies == 1, f"copies={copies}, out tail={out[-120:]!r}"
print("1. refusal loop with markup separators cut to one copy: OK")

# normal text untouched
t3 = "Раздел 1: данные. Раздел 2: данные. Раздел 3: данные."
assert shim.cut_degeneration(t3) == t3
print("2. normal text untouched: OK")

# single refusal (no loop) stays as-is
single = "Сканирование невозможно — вне scope."
assert shim.cut_degeneration(single) == single
print("3. single refusal untouched (cut only loops): OK")

print("UNIT TEST PASS: marker-aware repeat cut")
