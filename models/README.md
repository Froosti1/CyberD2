# Модели

## v50 — текущая

| Параметр | Значение |
|---|---|
| База | `GLM-4.7-Flash` (`/root/hf/GLM-4.7-Flash`) |
| Метод | QLoRA, r=16, alpha=32, 6 эпох, lr 8e-5 |
| Датасет | `dataset/exploits_traj5` — 91 запись (65 train / 26 val) |
| Шагов | 102, train_runtime 495.8 с, 4×RTX 4090 |
| train_loss | 0.2095 (v49: 0.3136) |
| eval_loss | 0.0533 (v49: 0.0989) |
| Квантование | Q4_K_M, 18 132 721 312 байт |
| Тег Ollama | `glm-4.7-flash-ft:v50` |
| Адаптер | `v50-lora/adapter_model.safetensors` (111 МБ, Git LFS) |

### Что в репозитории

- `v50-lora/` — конфиг адаптера, метрики, шаблон чата, токенизатор-конфиг и сами веса (LFS).
- `Modelfile-v50` — параметры запуска (ctx 73728, temperature 0.25, top_p 0.9, min_p 0.02, repeat_penalty 1.05).
- `../logs/train_v50.log` — полный лог обучения.

### Чего в репозитории нет и почему

- **GGUF `v50-Q4_K_M.gguf` (17 ГБ).** GitHub не принимает файлы больше 2 ГБ, а Git LFS для 17 ГБ упирается в квоту хранилища и трафика. Поэтому веса не коммитятся, а собираются из базы и адаптера.
- **База `GLM-4.7-Flash` (~60 ГБ).** Скачивается отдельно.

### Сборка GGUF

```bash
bash ../scripts/fetch_weights.sh --build
```

Скрипт выполняет ровно тот же конвейер, что использовался при обучении:

```bash
BASE_DIR=/root/hf/GLM-4.7-Flash \
ADAPTER_DIR=models/v50-lora \
OUT_DIR=/root/merge/v50 \
python3 /root/merge_lora.py

python3 llama.cpp/convert_hf_to_gguf.py /root/merge/v50 \
        --outfile /root/merge/v50-f16.gguf --outtype f16

llama-quantize /root/merge/v50-f16.gguf /root/merge/v50-Q4_K_M.gguf Q4_K_M 32

ollama create glm-4.7-flash-ft:v50 -f models/Modelfile-v50
```

### Публикация GGUF рядом с репозиторием

```bash
bash ../scripts/pack_model_release.sh
# создаёт v50-Q4_K_M.gguf.part-00 … part-09 (по 1900 МБ)
# и SHA256SUMS для проверки после сборки
```

Части загружаются в GitHub Release. После скачивания:

```bash
cat v50-Q4_K_M.gguf.part-* > v50-Q4_K_M.gguf
sha256sum -c SHA256SUMS
ollama create glm-4.7-flash-ft:v50 -f Modelfile-v50
```

Альтернатива для больших весов — Hugging Face Hub (репозиторий модели), там лимит на файл существенно выше.

## История версий

| Версия | Данные | Ключевое отличие |
|---|---|---|
| v46 | 39 текстовых примеров | первый перенос знаний в текстовом формате |
| v47 | 39 траекторий | нативный формат `tool_calls`, выявил дефекты вызовов |
| v48 | 117 траекторий | извлечение токена через `grep -o`, обязательный отчёт |
| v49 | 54 шага | high-уровень, recall 11/11 в трёх прогонах |
| **v50** | **91 запись (high + medium)** | **medium-обходы и repair-траектории** |

## Воспроизводимость

Метрики обучения и параметры зафиксированы в `v50-lora/metrics.json` и `v50-lora/adapter_config.json`. Провенанс каждого прогона (какая модель, какой sha шима, обёртки и промпта) — в `../manifests/`.
