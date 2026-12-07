# Подключение по SSH к стенду 194.247.183.45

Ключ проверен 22.11.2026: вход по нему работает, ответ `AUTH_OK`.

## Файлы

| Файл | Что это |
|---|---|
| `n2.key` | приватный ключ ED25519, 411 байт. Права на сервере были `600` |
| `n2.key.pub` | публичная половина (для проверки, что ключ лёг куда надо) |

Отпечаток ключа: `SHA256:kDY76/sEA6INDRYR4IBev3QJqFIHH9sf0hAzsgNkBOg`

## Параметры

| Параметр | Значение |
|---|---|
| Хост | `194.247.183.45` |
| Порт | `22` |
| Пользователь | `root` |
| Аутентификация | только по ключу, пароль отключён (`PasswordAuthentication no`) |
| Hostname сервера | `61113.example.is` |

## Как подключиться

### Linux / macOS

```bash
# один раз: права только для владельца, иначе ssh откажется
chmod 600 n2.key

ssh -i n2.key root@194.247.183.45
```

### Windows (PowerShell, OpenSSH встроен в Windows 10/11)

```powershell
# ключ удобно положить в профиль пользователя
mkdir -Force "$env:USERPROFILE\.ssh"
Copy-Item .\n2.key "$env:USERPROFILE\.ssh\n2.key"
icacls "$env:USERPROFILE\.ssh\n2.key" /inheritance:r /grant:r "$env:USERNAME:(R)"

ssh -i "$env:USERPROFILE\.ssh\n2.key" root@194.247.183.45
```

### Windows (PuTTY / WinSCP)

Ключ в формате OpenSSH. Для PuTTY нужен `.ppk` — конвертировать через PuTTYgen:
`Conversions → Import key → Save private key`.
Для WinSCP: в настройках сайта указать файл ключа; WinSCP понимает OpenSSH-формат сам.

## Полезные варианты

```bash
# без предупреждения о неизвестном хосте (первый вход)
ssh -o StrictHostKeyChecking=accept-new -i n2.key root@194.247.183.45

# туннель к API панели (он слушает только localhost:4096)
ssh -N -L 4096:127.0.0.1:4096 -i n2.key root@194.247.183.45
# после этого локально: curl http://127.0.0.1:4096/config/providers

# копирование файла
scp -i n2.key файл.txt root@194.247.183.45:/root/

# чтобы не вводить -i каждый раз, добавьте в ~/.ssh/config
Host cs194
    HostName 194.247.183.45
    User root
    IdentityFile ~/.ssh/n2.key
    ServerAliveInterval 30
```

После этого достаточно `ssh cs194`.

## Если не пускает — что проверить

1. **Права на ключ.** `chmod 600` обязателен, иначе ssh молча игнорирует ключ.
   На Windows — `icacls` как выше.
2. **Формат файла.** Не открывать и не сохранять ключ в блокноте: он должен
   начинаться с `-----BEGIN OPENSSH PRIVATE KEY-----` и заканчиваться
   `-----END OPENSSH PRIVATE KEY-----`, без лишних пустых строк.
3. **Отпечаток.** `ssh-keygen -lf n2.key` должен дать
   `SHA256:kDY76/sEA6INDRYR4IBev3QJqFIHH9sf0hAzsgNkBOg`. Если другой — файл повреждён.
4. **Блокировка перебора.** На сервере `fail2ban` с jail `sshd` и `MaxAuthTries 3`:
   после трёх неудачных попыток адрес временно блокируется. Диагностика:
   ```bash
   ssh -v -i n2.key root@194.247.183.45
   ```
5. **Публичная половина на сервере.** В `/root/.ssh/authorized_keys` должен быть
   ключ с отпечатком выше. Если ключ не подошёл — войти другим рабочим ключом
   (`AIPAF.key`) и добавить:
   ```bash
   echo "$(cat n2.key.pub)" >> /root/.ssh/authorized_keys
   ```

## Что делать с ключом

Это рабочая учётная запись `root` на боевом стенде. Приватный ключ не пересылать
в мессенджерах и не вставлять в чаты с внешними моделями. Если он куда-то уходил —
сгенерировать новый, добавить в `authorized_keys`, старый удалить:

```bash
ssh-keygen -t ed25519 -f n2-new.key -C "root@194.247.183.45"
# затем с сервера: удалить старую строку из authorized_keys, добавить новую
```
