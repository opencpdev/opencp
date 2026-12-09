---
description: Set or show this worktree's lane (A model, B build+flow, U you/platform, S start)
argument-hint: "[A|B|U|S]"
---
If an argument is given ($ARGUMENTS), write it (one letter, upper case) to `.claude/.lane` in this worktree. Then run `python3 .claude/tools/docs.py card` and show the output. Lanes: A = Model, B = Build + Flow, U = you (platform, cluster, Azure, GitHub org), S = start session. Lane ownership of folders is in PRD 12.3.
