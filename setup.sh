#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [[ ! -e .env ]]; then
  python3 - <<'PY'
from pathlib import Path
import secrets
p=Path(".env")
with p.open("x") as f:
    f.write(Path(".env.example").read_text().replace("BOUNTY_PASSWORD=\n","BOUNTY_PASSWORD="+secrets.token_urlsafe(32)+"\n"))
PY
  echo "Created .env with a random password."
else
  echo ".env already exists; not overwriting."
fi
chmod 600 .env
echo "Edit .env if you want to configure AI or Telegram. See README.md."
