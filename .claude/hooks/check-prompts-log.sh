#!/usr/bin/env bash
# Enforces CLAUDE.md Rule 1: every turn must be appended to prompts.md.
#
#   mark   (UserPromptSubmit) save how many "## Turn N" headings prompts.md has now.
#   check  (Stop)             if no new heading was added since "mark", block the stop
#                             once and tell Claude to append the turn.
#
# Loop guard: if Claude Code says the Stop hook already blocked this turn
# (stop_hook_active = true), allow the stop, so Claude can never be trapped.

set -u
dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
log="$dir/prompts.md"
baseline="$dir/.claude/.prompts-log-baseline"

count_turns() {
  if [ -f "$log" ]; then grep -cE '^## Turn [0-9]+$' "$log"; else echo 0; fi
}

case "${1:-}" in
  mark)
    # Background task notifications also fire UserPromptSubmit; they are not user turns.
    input="${HOOK_INPUT:-}"
    if [ -z "$input" ] && [ ! -t 0 ]; then input="$(timeout 2 cat || true)"; fi
    if printf '%s' "$input" | jq -r '.prompt // ""' 2>/dev/null | grep -qE '<task-notification>|\[SYSTEM NOTIFICATION'; then
      exit 0
    fi
    count_turns > "$baseline"
    exit 0
    ;;
  check)
    input="$(cat)"
    active="$(printf '%s' "$input" | jq -r '.stop_hook_active // false' 2>/dev/null || echo false)"
    if [ "$active" = "true" ]; then
      exit 0   # already blocked once this turn; never loop
    fi
    [ -f "$baseline" ] || exit 0   # no baseline (hook added mid-turn); don't block
    before="$(cat "$baseline")"
    now="$(count_turns)"
    if [ "$now" -gt "$before" ]; then
      # Logged. Now: if the docs changed, they must still pass docs.py check.
      if [ -n "$(git -C "$dir" status --porcelain -- build-docs 2>/dev/null)" ] && [ -f "$dir/.claude/tools/docs.py" ]; then
        if ! out="$(CLAUDE_PROJECT_DIR="$dir" python3 "$dir/.claude/tools/docs.py" check --quiet 2>&1)"; then
          reason="build-docs changed and docs.py check fails. Fix these, run 'python3 .claude/tools/docs.py sync' if IDs changed, then finish (and log the fix in prompts.md if you change your response): $(printf '%s' "$out" | head -n 15)"
          jq -n --arg r "$reason" '{decision: "block", reason: $r}'
        fi
      fi
      exit 0
    fi
    next=$((before + 1))
    reason="prompts.md was not updated this turn (still ${now} turn headings). CLAUDE.md Rule 1: append '---', '## Turn ${next}', '### Prompt' (the user's prompt, exactly) and '### Response' (your full response, verbatim) to prompts.md now, then finish."
    jq -n --arg r "$reason" '{decision: "block", reason: $r}'
    exit 0
    ;;
  *)
    echo "usage: $0 mark|check" >&2
    exit 2
    ;;
esac
