#!/usr/bin/env bash
# SessionStart (startup, resume, clear, compact): reset the PRD gate and re-inject the rules + card.
set -u
dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
export CLAUDE_PROJECT_DIR="$dir"
input="$(cat)"
HOOK_INPUT="$input" "$dir/.claude/hooks/prd-gate.sh" reset

echo "=== CLAUDE.md: re-injected at session start/resume/clear/compact. Follow it strictly. ==="
cat "$dir/CLAUDE.md"
echo
python3 "$dir/.claude/tools/docs.py" card 2>/dev/null || echo "(context card unavailable: run python3 .claude/tools/docs.py card)"
echo
echo "=== PRD GATE: the context was (re)started or compacted. Read build-docs/PRD.md in full now (Read tool with allow_large: true, or chunks of at most 700 lines covering every line), before any edit or shell command. ==="
exit 0
