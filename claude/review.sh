#!/usr/bin/env bash
# Manual editorial pass, using an intentionally isolated CLI configuration.
set -euo pipefail
if [[ $# != 1 || ! -f "$1" ]]; then echo "Usage: $0 sanitized-summary.txt" >&2; exit 2; fi
if [[ "$(wc -c < "$1")" -gt 12000 ]]; then echo "Summary too large" >&2; exit 2; fi
if [[ -z "${DEEPSEEK_API_KEY:-}" ]]; then echo "Set DEEPSEEK_API_KEY first" >&2; exit 2; fi
command -v claude >/dev/null || { echo "Install Claude Code first" >&2; exit 2; }
source_file="$(realpath "$1")"
echo "Only send a sanitized summary for which cloud sharing is authorized." >&2
read -r -p "Type SEND to confirm: " answer
[[ "$answer" == SEND ]] || exit 1
script_dir="$(cd "$(dirname "$0")" && pwd)"
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
cp "$script_dir/CLAUDE.md" "$temp/CLAUDE.md"
printf '{"mcpServers":{}}\n' > "$temp/mcp.json"
cd "$temp"
export ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic
export ANTHROPIC_AUTH_TOKEN="$DEEPSEEK_API_KEY"
export ANTHROPIC_MODEL="${DEEPSEEK_MODEL:-deepseek-v4-pro}"
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
unset ANTHROPIC_API_KEY
# No built-in or MCP tools. Fail closed if CLI flags are unsupported.
claude -p --tools "" --disallowedTools "mcp__*" --no-chrome --strict-mcp-config --mcp-config "$temp/mcp.json" --setting-sources "" --no-session-persistence --append-system-prompt "$(cat CLAUDE.md)" < "$source_file"
