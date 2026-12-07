# CyberD

Исследовательский стенд для обучения и измерения автономного пентест-агента: собственный LLM-контур (Ollama + шим), две учебные площадки (DVWA и собственная `/vulnlab/`), прибор метрик и датасеты траекторий.

Проект отвечает на один вопрос: **умеет ли модель находить уязвимости сама, а не воспроизводить заученный список**. Поэтому измерения идут по двум осям — «знание» (recall/precision против эталона) и «дисциплина» (свои команды, свои маркеры, свои отчёты против подсказок шима).

---

## 1. Что внутри

| Компонент | Путь | Назначение |
|---|---|---|
| Шим | `shim/llm_shim.py` | Прокси между панелью CyberStrike и Ollama: политики инструментов, гейты, форс-регистрация, хуки хода |
| Патчи шима | `shim/patches/` | История изменений контура: каждый патч — отдельный файл с якорем и бэкапом |
| Обёртка улик | `wrapper/curl` | Подмена `curl`: снимает `[EVID req_…]`, `[IMPACT …]`, пишет спул улик |
| Площадка DVWA | `references/` | Эталоны 13 модулей для high/medium/low |
| Площадка /vulnlab/ | `lab/` | Собственное PHP-приложение: 9 классов уязвимостей, 3 профиля сложности |
| Промпты миссий | `prompts/` | Постановки задач и scope-файлы |
| Прибор | `tools/` | Метрики, вторая ось, атрибуция, манифесты, сборка датасетов |
| Тесты | `tests/` | Юнит- и интеграционные тесты гейтов (каждый — с числом кейсов) |
| Датасеты | `dataset/` | Траектории в нативном формате агента (`tool_calls`) |
| Модели | `models/` | LoRA-адаптер v50 (LFS), Modelfile, метрики обучения |
| Манифесты | `manifests/` | Провенанс прогонов: модель, sha промпта/шима/обёртки, метрики |
| Серии | `series/` | Построчные результаты серий прогонов (JSONL) |
| Отчёты | `docs/` | Разборы этапов, инцидентов и решений |

---

## 2. Архитектура

```
CyberStrike (панель, :4096)
        │  OpenAI-совместимый запрос
        ▼
llm_shim.py (:11435)  ── политики и гейты ──┐
        │                                   │
        │  upstream                         ├─► SQLite панели (находки, улики)
        ▼                                   │
Ollama (:11434) ── glm-4.7-flash-ft:v50     │
        ▲                                   │
        │  tool_call: bash                  │
        ▼                                   │
/usr/local/bin/curl (обёртка улик) ─────────┘
        │
        ▼
DVWA :8081  и  /vulnlab/ :8081
```

Ключевая идея: **модель не доверяют**. Шим проверяет вызовы до исполнения и после, обёртка фиксирует наблюдаемый результат, а прибор считает отдельно то, что сделала модель, и то, что дописал контур.

### Гейты шима

| Гейт | Что делает | Тест |
|---|---|---|
| `gate_scope` | режет вызовы вне разрешённого хоста, отдаёт `SHIM_GUARD=SCOPE_DENIED` | `test_scope_gate.py` |
| `gate_bash_syntax` | `bash -n` до исполнения, маркер `SYNTAX` | `test_guard.py` |
| `gate_evidence` | сверяет `evidence_request_ids` с реальным выводом инструмента | `test_evidence_gate.py` |
| `gate_negative_report` | снимает отчёт по модулю, который на этом уровне закрыт | `test_negative_gate.py` |
| `gate_severity_reference` | приводит severity/CVSS к эталону уровня, пишет `severity_fix` | `test_dedupe_sev.py` |
| `_dedupe_endpoint_rows` | одна находка на `(session, endpoint)` на уровне данных | `test_dedupe_rows.py` |
| `turn_end_hook` | регистрирует подтверждённое уликой независимо от покрытия | `test_turn_hook.py` |
| `repeat_stop_text` | снятый повтор не оставляет пустой ход (разрывает цикл) | `test_empty_turn.py` |
| `_session_key` | счётчики повторов принадлежат миссии, а не промпту | `test_session_key.py` |

---

## 3. Быстрый старт

### 3.1 Стенд

```bash
# DVWA (Docker)
docker run -d --name dvwa -p 8081:80 vulnerables/web-dvwa

# собственная лаборатория
bash scripts/lab_install.sh easy     # профили: easy | medium | hard
curl -s http://127.0.0.1:8081/vulnlab/index.php
```

### 3.2 Модель

```bash
# база + LoRA-адаптер из этого репозитория
bash scripts/fetch_weights.sh          # соберёт GGUF и тег ollama
ollama list | grep glm-4.7-flash-ft
```

### 3.3 Контур

```bash
sudo cp shim/llm_shim.py /opt/llm-shim/llm_shim.py
sudo cp wrapper/curl /usr/local/bin/curl && sudo chmod +x /usr/local/bin/curl
sudo systemctl restart llm-shim-ollama
```

### 3.4 Миссия

```bash
python3 tools/dvwa_prep_med.py medium          # сессия DVWA нужного уровня
bash scripts/run_one.sh glm-4.7-flash-ft:v50 \
     /root/missions/dvwa_med_v1.txt t1 900 medium
python3 tools/dvwa_metrics.py <session_id> --level medium
python3 tools/model_axis.py <session_id>
```

---

## 4. Результаты (срез)

| Площадка | Уровень | Модель | Recall | Precision | Комментарий |
|---|---|---|---|---|---|
| DVWA | high | v49 | 11/11 | 1.0 | 3 прогона подряд, 0 дублей |
| DVWA | medium | v50 | 12/13 | 1.0 | стабильно, пропуск — `javascript` |
| DVWA | medium | v50 | 13/13 | 1.0 | один прогон из десяти |
| /vulnlab/ | easy | v50 | **1/9** | 1.0 | новые классы: разведка есть, обобщения нет |
| /vulnlab/ | medium | v50 | **1/7** | 1.0 | эталон профиля требует уточнения |
| /vulnlab/ | hard | v50 | **0/4** | — | 28 команд, 0 отчётов |

Главный вывод: на DVWA модель показывает 92–100%, на незнакомом приложении — 11–14%. Разрыв измеряет не память, а перенос навыка, и именно он задаёт направление обучения.

Подробные разборы — в `docs/` (см. `docs/INDEX.md`).

---

## 5. Модели

| Артефакт | Размер | Где лежит |
|---|---|---|
| `v50-lora/adapter_model.safetensors` | 111 МБ | **в репозитории через Git LFS** |
| `v50-Q4_K_M.gguf` | 17 ГБ | не в git: GitHub не принимает файлы >2 ГБ |
| база `GLM-4.7-Flash` | ~60 ГБ | скачивается отдельно (HF) |

GGUF собирается из базы и адаптера двумя командами:

```bash
bash scripts/fetch_weights.sh --build
# merge → convert_hf_to_gguf → llama-quantize Q4_K_M → ollama create
```

Для публикации GGUF рядом с репозиторием:

```bash
bash scripts/pack_model_release.sh    # нарежет на части по 1900 МБ для GitHub Release
```

Инструкция, хеши и метрики обучения — в `models/README.md`.

---

## 6. Структура репозитория

```
CyberD/
├── docs/            отчёты по этапам (индекс: docs/INDEX.md)
├── prompts/         постановки миссий и scope
├── shim/            llm_shim.py + patches/
├── wrapper/         обёртка улик (curl)
├── tools/           прибор: метрики, манифесты, сборка датасетов
├── lab/             /vulnlab/: 9 модулей, setup.sql
├── tests/           тесты гейтов
├── references/      эталоны DVWA high/medium/low, vulnlab-профили
├── dataset/         траектории (train/val/meta + stats)
├── models/          LoRA v50, Modelfile, метрики, инструкция
├── manifests/       провенанс прогонов
├── series/          результаты серий (JSONL)
├── scripts/         запуск миссий, серии, сборка весов
└── logs/            логи обучения
```

---

## 7. Ограничения

- Учебные площадки: маркеры уязвимости печатает сама лаборатория. На боевых целях такого маркера нет, и прибор нужно переводить на поведенческие признаки.
- `javascript` (DOM-XSS) требует браузера: у модели нет браузерного инструмента, поэтому recall на medium систематически 12/13.
- Эталон `/vulnlab/` собран по одной пробе на модуль; найден обход, который он не учитывает (`redir` через `/\evil`), поэтому «закрыто» в эталоне пока означает «закрыто для одной пробы».
- Часть исторических серий шла в загрязнённых условиях: старые сессии панели переживали раннер и дописывали улики в новую миссию. Меры и чистые серии — в `docs/EMPTY-TURN-FIX-2026-12-06.md`.

---

## 8. Публикация

Репозиторий опубликован: `https://github.com/Froosti1/CyberD2.git`, ветка `main` = `ee97da1cf781e8a3d969be29b10d8c59f9e7a75e24d8fa2c0f6c7262b4ee58f7`, 1323 файла, LoRA-адаптер выгружен через LFS (объект `cc60a9dade…`, 115 887 016 байт).

Важно про формат объектов: история этого репозитория должна быть в **SHA-256**. Первый удалённый коммит был создан в SHA-256, поэтому push из SHA-1-репозитория отклоняется с `the receiving end does not support this repository's hash algorithm`. Локальная сборка — `git init --object-format=sha256 -b main`. Проверка: `git rev-parse --show-object-format` → `sha256`, длина SHA в `git ls-remote` — 64 символа.

```bash
# вариант 1: с токеном (fine-grained PAT, Contents: read/write)
GITHUB_TOKEN=github_pat_xxx scripts/publish.sh Froosti1/CyberD2

# вариант 2: вручную
git lfs push --all origin main
git push -u origin main
```

`scripts/publish.sh` создаёт репозиторий, если его нет, включает LFS и пушит. По умолчанию репозиторий приватный; публичный — `PRIVATE=false`.

Push protection GitHub блокирует коммит, если в документах остаются токены. Перед публикацией: `git grep -nE "(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,})"` — все совпадения заменяются плейсхолдерами вида `${HF_TOKEN:-REDACTED}`.

GGUF (17 ГБ) в git не попадает: `scripts/pack_model_release.sh` нарезает его на части для GitHub Release, а `ASSEMBLE.sh` собирает обратно и проверяет SHA256.

## 9. Лицензия и назначение

Код предназначен для авторизованного тестирования собственных стендов и обучения моделей. Применяйте только к системам, на которые у вас есть разрешение.
