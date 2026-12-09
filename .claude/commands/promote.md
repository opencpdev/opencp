---
description: Promote a backlog item into planned work (PRD index + task blocks + tracker)
argument-hint: "BL-xxx"
---
Promote $ARGUMENTS (only if the user asked for it):
1. Read the item in `build-docs/backlogs.md` and confirm with the user the milestone, lane and parent.
2. If it needs a new story or feature, add it to the PRD index (§16.3) with the next free ID in that feature/epic. Never renumber existing IDs.
3. Add the task block(s) to the right `build-docs/prd-tasks/EP-*.md` with the next free TK IDs of that epic's range, in the exact PRD §17 format, each with a full TDD block (RED, GREEN, REFACTOR). Update the story's "Tasks" row.
4. Run `python3 .claude/tools/docs.py sync`, then `python3 .claude/tools/docs.py check`; fix every problem.
5. Set the backlog row to `Status: Promoted` and `Promoted to: <new IDs>`.
