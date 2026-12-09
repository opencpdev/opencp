#!/usr/bin/env bash
# PRD read gate: Claude must Read build-docs/PRD.md in full after every prompt and after every
# session start / resume / clear / compaction, before it may change anything.
#
#   reset      (UserPromptSubmit, SessionStart)  clear this session's flag and read ranges
#   mark-read  (PostToolUse, matcher Read)       record the lines read; set the flag once every
#                                                line of PRD.md has been covered
#   check      (PreToolUse, Edit|Write|MultiEdit|NotebookEdit|Bash)  deny while the flag is missing
#
# The Read tool cuts a page at about 25k tokens, so a plain Read of a large file is NOT a full read.
# A read counts as full only with `allow_large: true`, or as chunks (offset/limit, at most
# CHUNK_MAX lines each) that together cover every line.
#
# Hook JSON arrives on stdin. If PRD.md does not exist, the gate allows everything.

set -u
dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
prd="$dir/build-docs/PRD.md"
state="$dir/.claude/.state"
mkdir -p "$state"
CHUNK_MAX=700

input="${HOOK_INPUT:-$(cat)}"
sid="$(printf '%s' "$input" | jq -r '.session_id // "nosession"' 2>/dev/null | tr -cd 'A-Za-z0-9_-')"
[ -n "$sid" ] || sid="nosession"
flag="$state/prd-read-$sid"
ranges="$state/prd-ranges-$sid"

case "${1:-}" in
  reset)
    rm -f "$flag" "$ranges"
    ;;
  mark-read)
    [ -f "$prd" ] || exit 0
    path="$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty')"
    [ -n "$path" ] || exit 0
    [ "$(realpath -m "$path")" = "$(realpath -m "$prd")" ] || exit 0
    lines="$(wc -l < "$prd")"
    offset="$(printf '%s' "$input" | jq -r '.tool_input.offset // 1')"
    limit="$(printf '%s' "$input" | jq -r '.tool_input.limit // empty')"
    large="$(printf '%s' "$input" | jq -r '.tool_input.allow_large // false')"
    [ "$offset" -ge 1 ] 2>/dev/null || offset=1
    if [ "$large" = "true" ] && [ -z "$limit" ]; then
      end="$lines"
    elif [ -n "$limit" ] && [ "$limit" -le "$CHUNK_MAX" ] 2>/dev/null; then
      end=$((offset + limit - 1))
    else
      exit 0   # a plain or oversized read may have been cut by the token cap: not counted
    fi
    echo "$offset $end" >> "$ranges"
    covered="$(sort -n "$ranges" | awk -v want="$lines" 'BEGIN{next_=1} { if ($1 <= next_ && $2 >= next_) next_ = $2 + 1 } END { print (next_ > want) ? "yes" : "no" }')"
    [ "$covered" = "yes" ] && touch "$flag"
    ;;
  check)
    [ -f "$prd" ] || exit 0
    [ -f "$flag" ] && exit 0
    reason="Read build-docs/PRD.md in full first: Read tool with allow_large: true (no limit), or in chunks of at most ${CHUNK_MAX} lines (offset/limit) that cover every line. A plain Read stops at about 25k tokens and does not count. CLAUDE.md Rule 4: the PRD must be read on every prompt and after every compaction before any edit or shell command."
    jq -n --arg r "$reason" '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $r}}'
    ;;
  *)
    echo "usage: $0 reset|mark-read|check" >&2
    exit 2
    ;;
esac
exit 0
