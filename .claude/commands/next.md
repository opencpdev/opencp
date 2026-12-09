---
description: Pick the next startable task for a lane (A, B, U or S)
argument-hint: "[A|B|U|S]"
---
1. Run `python3 .claude/tools/docs.py card --lane $ARGUMENTS` (if no argument, use the lane in `.claude/.lane`).
2. Take the first task under "Next startable". Run `python3 .claude/tools/docs.py show <TK-ID>`.
3. Summarise it for the user in plain English: goal, files, the RED test to write first, the done checks, the estimate.
4. Ask whether to start it (`/start <TK-ID>`). Do not change any status yourself.
