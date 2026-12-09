---
description: Start a task - read its block, set In progress, begin with the RED test
argument-hint: "TK-xxxx"
---
Start task $ARGUMENTS:
1. Make sure you have read `build-docs/PRD.md` in full this turn (the PRD gate requires it).
2. Run `python3 .claude/tools/docs.py show $ARGUMENTS`. Read the whole block and its tracker row. Check that every item in "Depends on" is Done in `build-docs/tracker.md`; if not, stop and tell the user which ones are missing.
3. Read any backlog item in `build-docs/backlogs.md` linked to this task or its story.
4. Check you are in the right lane and worktree (`.claude/.lane`) and that the task's files are in your lane's folders (PRD 12.3).
5. Run `python3 .claude/tools/docs.py set $ARGUMENTS --status "In progress"`.
6. Resolve the task's VERIFY items first (run the real command; write each answer in `docs/decisions.md`).
7. TDD: write the RED test(s) exactly as the block says, run them, and confirm they FAIL for the expected reason. Show the failing output. Only then write the implementation (GREEN), then REFACTOR.
8. Keep the user informed in short plain-English lines.
