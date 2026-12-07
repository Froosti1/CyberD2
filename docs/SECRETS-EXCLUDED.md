# What is deliberately NOT in this snapshot

- private SSH keys (`/root/.ssh/*` except the public half), `authorized_keys`
- `~/.ax.token`, `/root/.ax.env`, `/root/.ds.key`, `/root/.git-credentials`, `/root/.netrc`
- `/etc/nginx/.htpasswd_cyberstrike` (password hash)
- values of `/etc/cyberstrike.env` and `/etc/axmcp.env` - only variable names are kept
- the panel database `/root/.local/share/cyberstrike/cyberstrike.db` (sessions, messages)
- model weights (`/usr/share/ollama/.ollama/models/blobs`), `node_modules`, `__pycache__`
- third-party source trees (`/opt/cyberstrike-src`, `/root/AIPAF-main`) - they live in their own repos

Every copied file was passed through `sanitize.rules`: API keys, the panel password,
htpasswd hashes, bearer tokens, public keys and `password=`/`passwd=` values are replaced.
REMOVED (secret): root/scripts/sanitize.rules
REMOVED (secret): root/scripts/build_snapshot.sh
