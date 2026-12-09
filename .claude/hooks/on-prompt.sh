#!/usr/bin/env bash
# UserPromptSubmit: one script so the hook JSON on stdin is read once.
#  1. save the prompts.md turn count (Stop hook checks it grew)
#  2. reset the PRD read gate for this session
#  3. inject CLAUDE.md, the context card, and the PRD instruction
set -u
dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
export CLAUDE_PROJECT_DIR="$dir"
input="$(cat)"

HOOK_INPUT="$input" "$dir/.claude/hooks/check-prompts-log.sh" mark
# Background task notifications are not user prompts: keep the gate state as it is.
if ! printf '%s' "$input" | jq -r '.prompt // ""' 2>/dev/null | grep -qE '<task-notification>|\[SYSTEM NOTIFICATION'; then
  HOOK_INPUT="$input" "$dir/.claude/hooks/prd-gate.sh" reset
fi

echo "=== CLAUDE.md: re-injected on this prompt. Follow it strictly (prompts.md log, PRD gate, docs, TDD, diagrams). ==="
cat "$dir/CLAUDE.md"
echo
python3 "$dir/.claude/tools/docs.py" card 2>/dev/null || echo "(context card unavailable: run python3 .claude/tools/docs.py card)"
echo
echo "=== PRD GATE: before any edit or shell command this turn, Read build-docs/PRD.md in full: Read tool with allow_large: true (or chunks of at most 700 lines covering every line; a plain Read stops at ~25k tokens and does not count). Before working on a task, read its block (python3 .claude/tools/docs.py show TK-xxxx). ==="
exit 0
