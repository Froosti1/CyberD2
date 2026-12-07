# DVWA на 194.247.183.45:8081 — проверка и доступы

Дата проверки: 2026-12-04 11:57–12:05 UTC. Проверка выполнена с самого сервера (127.0.0.1)
и повторно снаружи (из облачной песочницы) — приложение отвечает по обоим маршрутам.

## Адрес

```
http://194.247.183.45:8081/login.php
```

Внешняя проверка: `HTTP 200`, `size=1523`, `Content-Type: text/html;charset=utf-8`,
`<title>Login :: Damn Vulnerable Web Application (DVWA) v1.10 *Development*</title>`.
Корень `/` отдаёт `302 → /login.php`.

## Учётные данные

Все пять учётных записей проверены реальным входом — каждая вернула
`You have logged in as '<user>'` на `/index.php`.

| Логин | Пароль | Роль | Проверка |
|---|---|---|---|
| `admin` | `password` | admin | ВХОД ПОДТВЕРЖДЁН |
| `gordonb` | `abc123` | user | ВХОД ПОДТВЕРЖДЁН |
| `1337` | `charley` | user | ВХОД ПОДТВЕРЖДЁН |
| `pablo` | `letmein` | user | ВХОД ПОДТВЕРЖДЁН |
| `smithy` | `password` | user | ВХОД ПОДТВЕРЖДЁН |

Никаких паролей не менялось и не сбрасывалось — использованы штатные значения образа
`vulnerables/web-dvwa`. Хеши в БД: `admin`/`smithy` = `5f4dcc3b...` (password),
`gordonb` = `e99a18c4...` (abc123), `1337` = `8d3533d7...` (charley),
`pablo` = `0d107d09...` (letmein).

Уровень безопасности по умолчанию — **low**, PHPIDS — **disabled**
(`$_DVWA['default_security_level'] = 'low'` в `config/config.inc.php`).

## Модули

Отвечают `200` (14):

```
brute  exec  csrf  fi  upload  captcha  sqli  sqli_blind
xss_d  xss_r  xss_s  csp  javascript  weak_id
```

`fi` отдаёт `302 → ?page=include.php` — это штатное поведение, параметр подставляется вручную.
`authbypass` и `open_redirect` — `404`: этих модулей в DVWA 1.10 нет, они появились в более
поздних сборках (1.10+/dev). Не считать их поломкой.

## Стек

- Контейнер: `intelligent_ardinghelli`, образ `vulnerables/web-dvwa`, `0.0.0.0:8081->80/tcp`
- PHP 7.0.30-0+deb9u1, MariaDB 10.1.26 (Debian 9 stretch, оба EOL)
- БД: `dvwa`, пользователь `app` / `vulnerables`, `db_server = 127.0.0.1`
- Схема уже создана: `setup.php` сообщает `already exists`
- Запущен: 2026-12-04T11:01:20Z

## Замечания по эксплуатации стенда

1. **`setup.php` доступен без авторизации** — `GET /setup.php` без cookie отдаёт `200`
   и форму `Create / Reset Database`. Любой, кто видит порт 8081, может сбросить базу
   и все изменения модулей. POST-сброс я намеренно не выполнял, чтобы не ломать стенд.
   Если стенд нужен надолго — закрыть 8081 файрволом по IP или спрятать за basic-auth.
2. **`restart=no`** — после перезагрузки сервера контейнер сам не поднимется. Чтобы стенд
   выживал ребут: `docker update --restart unless-stopped intelligent_ardinghelli`.
3. MariaDB 10.1 и PHP 7.0 — сняты с поддержки. Для лаборатории это нормально, но наружу
   больше одного порта отдавать не стоит: сам контейнер тоже является мишенью.

## Полезные команды (на сервере)

```bash
docker ps --filter name=intelligent_ardinghelli        # состояние
docker logs --tail 50 intelligent_ardinghelli          # логи apache/php
docker exec -it intelligent_ardinghelli bash           # внутрь
docker exec intelligent_ardinghelli mysql -uapp -pvulnerables -e "select user from dvwa.users;"
docker update --restart unless-stopped intelligent_ardinghelli
docker restart intelligent_ardinghelli
```
