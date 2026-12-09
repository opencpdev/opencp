---
description: Add a new backlog item (idea, bug, tech-debt, question, risk)
argument-hint: "\"text\""
---
Add a backlog item for: $ARGUMENTS
1. Read `build-docs/backlogs.md` sections 1-3. Find the next free `BL-NNN` (never reuse an ID).
2. Choose the Type (`idea`, `bug`, `tech-debt`, `question`, `risk`), a one-line Title, Raised = who and today's date, Proposed parent (EP/FT/ST ID or `new epic`), MS and Priority as `-` unless the user said, Status `New`, Promoted to `-`.
3. Append exactly one table row to section 3 (10 columns, no `|` inside cells). Put any long detail in section 4 under `### BL-NNN`.
4. Run `python3 .claude/tools/docs.py check`. Show the user the new row.
Do not start working on it. Backlog items are not planned work until promoted.
