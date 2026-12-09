# CLAUDE.md — rules for every Claude session in this repo

These rules apply to every prompt, every turn, and every command or skill run in this repo.
Hooks in `.claude/settings.json` re-inject this whole file into Claude's context on **every prompt** (UserPromptSubmit) and on every session start, resume, `/clear` and compaction (SessionStart). Do not rely on memory of these rules; use the copy injected with the current prompt.

## Rule 1 — Log every turn to `prompts.md`

- At the end of **every** turn, append the user's prompt and my **full response, verbatim**, to `prompts.md` in the repo root.
- Format:
  ```
  ---
  ## Turn N
  ### Prompt
  <the user's prompt, exactly>
  ### Response
  <my full response, exactly>
  ```
- Never skip a turn. Never rewrite earlier turns. Continue numbering from the last turn in the file.

## Rule 2 — How to respond

For every chat, follow these strictly:

- **Plain English.** Respond in simple, plain English, so it is easy to understand.
- **Precise.** Stick to the topic and context. No unnecessary extra information, unless the user needs to know something, missed something, or is brainstorming an idea.
- **Diagrams.** Use diagrams to make things easy to understand: mermaid (mindmap, flow, flowchart, tree, dependency, etc.) and ASCII diagrams. Only use diagrams that are relevant and meaningful for the topic. **Prefer ASCII diagrams**: mermaid renders too small in the user's VS Code and tmux.

## Rule 3 — Diagram colours

- Background: **dark grey**.
- Diagram components (nodes, boxes): **dark grey, dark orange, or dark brown**.
- Text: **always white**, so it is visible on the dark backgrounds.

Mermaid init block to use:

```
%%{init: {'theme':'base','themeVariables':{'background':'#2b2b2b','primaryColor':'#8a4b08','primaryTextColor':'#ffffff','primaryBorderColor':'#d98a3a','lineColor':'#d98a3a','secondaryColor':'#5c3317','tertiaryColor':'#333333','textColor':'#ffffff','clusterBkg':'#333333','clusterBorder':'#888888','titleColor':'#ffffff','edgeLabelBackground':'#2b2b2b'}}}%%
```

Class colours: `fill:#8a4b08` (dark orange), `fill:#5c3317` (dark brown), `fill:#4a4a4a` (dark grey), always with `color:#ffffff`.

## Rule 4 — Work from the docs in `build-docs/`

- **Read `build-docs/PRD.md` in full on every prompt and after every compaction**, before any edit or shell command. A hook denies Edit/Write/Bash until you have. Use the Read tool with `allow_large: true` (or chunks of at most 700 lines that cover every line). A plain Read stops at about 25k tokens and does not count.
- The files and their jobs:
  - `build-docs/PRD.md`: design, decisions, rules, and the index of every epic, feature and story. Never holds status.
  - `build-docs/prd-tasks/EP-*.md`: every atomic task block. Never holds status.
  - `build-docs/tracker.md`: the only place status lives.
  - `build-docs/backlogs.md`: new ideas, bugs, questions and risks that are not yet planned.
- Before working on a task, read its block (`python3 .claude/tools/docs.py show TK-xxxx`), its tracker row, and any linked backlog items.
- Update status with `python3 .claude/tools/docs.py set ...` (or `/start`, `/done`). Never edit Epic/Feature/Story statuses: they are computed.
- Never renumber or reuse an ID. A new idea goes to `backlogs.md` first (`/backlog`), not straight into work.
- After changing any file in `build-docs/`, run `python3 .claude/tools/docs.py sync` (if IDs changed) and `python3 .claude/tools/docs.py check`. The Stop hook blocks a turn that leaves the docs failing.
- Never edit `donotuse-fable-draft-docs/` or `/home/cpaladugu/opencp-dev-repos/chirus-poc/` (reference only). This covers every tool, shell commands included (no `rm`, `mv`, `cp` into, `sed -i`, redirects, `git checkout`/`reset`/`clean` there), and every subagent: when you start a subagent, put this rule in its prompt. Reading is allowed.
- If the PRD and reality disagree, stop and tell the user. Do not work around it.
- Stay in your lane's folders (PRD §12.3). The lane is in `.claude/.lane` (set with `/lane`).

## Rule 5 — Test-driven development, always

- **RED → GREEN → REFACTOR** for every task. Write the test first, run it, and show it **fails for the expected reason**. Only then write the code until it passes. Then tidy up with the tests still green.
- No production code before a failing test. Infra and cluster work too: write the check script first.
- Record both runs (command plus one result line each) as the task's evidence in `tracker.md`. A task without RED and GREEN evidence cannot be Done.
- Offline tests need no cluster and no network. The same input gives the same bytes.
