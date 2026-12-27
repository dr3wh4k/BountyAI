# BountyAI 3.1

**Local-first evidence and report assistant** for authorized bug bounty research on Kali Linux. A persistent Python/Docker queue runs 24/7, imports previously collected authorized evidence from a trusted inbox, prepares conservative drafts, and optionally performs DeepSeek and Claude Code editorial passes. A read-only HackerOne policy monitor and a separate CISA KEV advisory feed are optional.

[**Instalación completa en castellano**](docs/INSTALACION.md) · [Configuración de agentes](docs/AGENTES.md) · [Operación, migración y seguridad](docs/OPERACION.md) · [Recolectores automáticos](docs/RECOLECTOR.md)

## What it does

- Single-operator local dashboard, SQLite, evidence SHA-256 deduplication and human report approval.
- Automatic JSON inbox imports, scope checks, source provenance and import history.
- DeepSeek and Claude Code editorial agents, separately consented per evidence; provider attempt quotas and no automatic paid retries.
- Optional official HackerOne read-only policy/scope metadata for explicitly configured program handles. Changes, missing access or stale monitoring block the mapped program; re-enable only after manual policy review.
- Optional read-only archive of your own previously submitted HackerOne reports; no cloud sharing or new finding claims.
- Automated fixed loopback synthetic lab evidence collection with deduplication.
- Optional general defensive CISA KEV catalog (not matched to program assets).
- Telegram generic notifications, isolated synthetic lab, and a Docker healthcheck for the lab.
- No target scanning, automatic vulnerability exploitation, discovery of targets, autonomous testing of third parties, command execution from model output or automatic report submission.

## Quick start

```bash
git clone https://github.com/dr3wh4k/BountyAI.git
cd BountyAI
bash setup.sh
sudo docker compose up -d --build
```

Open http://127.0.0.1:8080 (admin; password in your local .env). Read the installation guide for AI setup, trusted inbox permissions and optional API accounts. Claude Code is opt-in at build time and uses DeepSeek's Anthropic-compatible interface. No cloud credentials are shipped.

## Run tests

```bash
python3 -m unittest discover -s tests -v
bash -n setup.sh claude/review.sh
python3 -m compileall -q bountyai
```

33 local tests; external API calls and Claude CLI subprocess are mocked in tests. Docker build and real credentials require validation on Kali. This is a prototype, not an audited multiuser platform. See [operational limitations](docs/OPERACION.md). Inspired by [BadYasser's article](https://medium.com/@yasser.tako/how-i-use-ai-as-a-bug-bounty-hunter-part-1-my-real-setup-4cf9039eb4bb).
