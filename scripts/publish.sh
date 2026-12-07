#!/bin/bash
# Публикация репозитория в GitHub.
#
#   GITHUB_TOKEN=... scripts/publish.sh [owner/repo]
#
# Что делает:
#   1. проверяет токен и права;
#   2. создаёт репозиторий, если его ещё нет (API, private по умолчанию);
#   3. git lfs push + git push -u origin main.
#
# Токен не печатается и не сохраняется в файлы.
set -euo pipefail

REPO_SLUG="${1:-Froosti1/CyberD2}"
BRANCH="${BRANCH:-main}"
: "${GITHUB_TOKEN:?нужен GITHUB_TOKEN (fine-grained PAT, Contents: read/write)}"

OWNER="${REPO_SLUG%%/*}"
NAME="${REPO_SLUG##*/}"
API="https://api.github.com"

say() { printf '%s\n' "$*"; }

say "== проверка токена =="
USER_JSON=$(curl -sS -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" "$API/user")
LOGIN=$(printf '%s' "$USER_JSON" | python3 -c 'import json,sys;print(json.load(sys.stdin).get("login",""))')
[ -n "$LOGIN" ] || { say "токен не принят: $USER_JSON"; exit 1; }
say "пользователь: $LOGIN"

say "== репозиторий $OWNER/$NAME =="
CODE=$(curl -sS -o /tmp/gh_repo.json -w '%{http_code}' \
  -H "Authorization: Bearer $GITHUB_TOKEN" "$API/repos/$OWNER/$NAME")
if [ "$CODE" = "404" ]; then
  say "создаю"
  curl -sS -X POST -H "Authorization: Bearer $GITHUB_TOKEN" \
    -H "Accept: application/vnd.github+json" "$API/user/repos" \
    -d "{\"name\":\"$NAME\",\"private\":${PRIVATE:-true},\"description\":\"CyberD: LLM pentest agent lab (DVWA + /vulnlab/), metrics and trajectories\"}" \
    >/dev/null
  say "создан"
elif [ "$CODE" = "200" ]; then
  say "уже существует"
else
  say "неожиданный ответ API: $CODE"; cat /tmp/gh_repo.json; exit 1
fi

cd "$(dirname "${BASH_SOURCE[0]}")/.."
git remote remove origin 2>/dev/null || true
git remote add origin "https://github.com/$REPO_SLUG.git"

say "== LFS =="
git lfs install --local
git lfs track "*.safetensors" "*.gguf" >/dev/null

say "== push =="
# Токен передаём через credential helper только на время команды
git -c "credential.helper=!f() { echo username=x-access-token; echo password=$GITHUB_TOKEN; }; f" \
    push -u origin "$BRANCH"

say "готово: https://github.com/$REPO_SLUG"
