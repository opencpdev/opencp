---
description: Finish a task - run its done checks, record RED/GREEN evidence, set In review
argument-hint: "TK-xxxx [PR link]"
---
Finish task $ARGUMENTS:
1. Run `python3 .claude/tools/docs.py show <TK-ID>` and go through every "Done when" item. Run each check for real; report each as pass or fail.
2. If any item fails, do NOT change the status. Tell the user what is missing.
3. If all pass, record the evidence in one line, without the `|` character: `RED: <command> -> <failure line>; GREEN: <command> -> <pass line>`.
4. Run `python3 .claude/tools/docs.py set <TK-ID> --status "In review" --evidence "<evidence>" --pr "<PR link or commit>"`. The user sets `Done` after merge (or tells you to: `--status Done`).
5. Run `python3 .claude/tools/docs.py check` and fix any problem.
