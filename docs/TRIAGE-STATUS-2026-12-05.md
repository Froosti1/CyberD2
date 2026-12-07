# Справочник статусов `triage_vulnerability`

Дата: 2026-12-05. Стенд: DVWA 1.10 `http://194.247.183.45:8081`, шим `/opt/llm-shim/llm_shim.py`.
Источник контракта: ответ рантайма CyberStrike на реальный вызов инструмента (не документация).

## 1. Назначение

`triage_vulnerability` переводит уже зарегистрированную находку (`vulnerability.id`) по
стадиям жизненного цикла. Это отдельный шаг **после** `report_vulnerability`: регистрация
создаёт запись в статусе `draft`, а triage меняет её статус.

Инструмент не создаёт находок и не меняет их содержимое — только `status` (и, для
дубликатов, ссылку `duplicate_of`).

## 2. Контракт вызова

```json
{"id": "vul_<id>", "status": "<один из шести>"}
```

Обязательные поля: `id`, `status`. `status` — строгий enum, регистрозависимый.

Подтверждение из рантайма (три вызова в истории с неверным значением):

```
Error: The triage_vulnerability tool was called with invalid arguments: [
  {
    "code": "invalid_value",
    "values": ["draft", "triaged", "pending_fix", "rejected", "duplicate", "fixed"],
    "path": ["status"],
    "message": "Invalid option: expected one of \"draft\"|\"triaged\"|\"pending_fix\"|\"rejected\"|\"duplicate\"|\"fixed\""
  }
].
```

Вызывалось с `{"id": "req_1fa12cf2f0016EJtCQtvFJGdC6", "status": "approved"}` — значение
`approved` в enum отсутствует, вызов отклонён до исполнения.

## 3. Статусы

| Статус | Смысл | Когда ставить | Что должно быть в находке |
|---|---|---|---|
| `draft` | Черновик, создан при регистрации | Автоматически при `report_vulnerability`; вручную — при возврате на доработку | Ничего дополнительно |
| `triaged` | Разобран, признан валидным, приоритет определён | После проверки улики и severity | `evidence_request_ids` с реальным `req_` id, воспроизводимый `poc` |
| `pending_fix` | Подтверждён, передан на исправление | После согласования с владельцем актива | Валидный `triaged` + ответственный/срок (в тексте) |
| `fixed` | Исправлен | Только после ретеста, показавшего отсутствие воздействия | Новый `req_` id ретеста как контрдоказательство |
| `rejected` | Ложное срабатывание | Когда улика не подтверждает уязвимость | Причина отклонения в тексте |
| `duplicate` | Дубликат другой находки | Когда тот же корень уже зарегистрирован | `duplicate_of` = id исходной находки |

Поле `duplicate_of` существует в таблице `vulnerability` и предназначено для статуса
`duplicate`; для остальных статусов остаётся пустым.

## 4. Жизненный цикл

```
report_vulnerability
        |
        v
      draft ──rejected (ложное срабатывание)
        |
        v
     triaged ──duplicate (есть исходная находка, duplicate_of)
        |
        v
   pending_fix
        |
        v
      fixed  (только после ретеста)
```

Обратные переходы допустимы: `pending_fix → triaged` при возврате, `fixed → triaged` при
регрессии. `draft` — единственный статус, в котором находка ещё не подтверждена.

## 5. Правила для агента (вставка в промпт миссии)

1. Не вызывай `triage_vulnerability` до `report_vulnerability`: нечего переводить.
2. `status` — только `draft`, `triaged`, `pending_fix`, `rejected`, `duplicate`, `fixed`.
   Значения `approved`, `confirmed`, `open`, `closed`, `new`, `in_progress` не существуют.
3. `triaged` — только при наличии реального `req_` id в `evidence_request_ids`.
4. `fixed` — только после ретеста с новым запросом; без ретеста это `pending_fix`.
5. `duplicate` — обязательно с `duplicate_of`.
6. `rejected` — с указанием, какая проверка опровергла находку.
7. На один цикл миссии достаточно одного triage на находку; повторные вызовы без смены
   состояния не нужны.

## 6. Наблюдаемый дефект

| Факт | Значение |
|---|---|
| Вызовов `triage_vulnerability` в базе | 3 |
| Успешных | 0 |
| Причина отказа | `status="approved"` (3/3) |
| Находок в базе | 128, все в `draft` |
| Описание инструмента в шиме | отсутствует, только имя в списке (строки 2957, 2981) |

Модель не знает enum и подставляет бытовое слово `approved`. Так как схема валидируется
рантаймом, вызов падает и статус не меняется — данные не портятся, но и triage не
происходит.

## 7. Рекомендация

Добавить в шим гейт `gate_triage_status` (по аналогии с `gate_evidence_fill`):

- перехватывать `tool_calls` с `function.name == "triage_vulnerability"`;
- если `status` не входит в шесть допустимых значений — маппить по смыслу:
  `approved|confirmed|open|new|valid` → `triaged`,
  `closed|resolved|done` → `fixed`,
  `false_positive|invalid|wontfix` → `rejected`,
  `dup` → `duplicate`;
- если `status == "duplicate"` и нет `duplicate_of` — понижать до `triaged`;
- если `status == "fixed"` и в находке нет улики ретеста — понижать до `pending_fix`;
- писать в лог `POLICY: [('triage_status', 'fixed=...')]`.

Без гейта достаточно промпт-правила из раздела 5: оно снимает основную причину отказа.

## 8. Проверка

```bash
# сколько вызовов и чем закончились
sqlite3 /root/.local/share/cyberstrike/cyberstrike.db \
 "select json_extract(data,'\$.state.status'), count(*) from part
  where json_extract(data,'\$.tool')='triage_vulnerability' group by 1;"

# распределение статусов находок
sqlite3 /root/.local/share/cyberstrike/cyberstrike.db \
 "select status, count(*) from vulnerability group by 1;"
```

Ожидаемо после внедрения правил: успешные вызовы появляются, распределение статусов
перестаёт быть 100% `draft`.
