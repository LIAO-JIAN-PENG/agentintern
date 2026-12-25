# Glossary

**English** | [繁體中文](zh-tw/GLOSSARY.md)

Terms used across agentintern, in the order a task meets them. Label meanings match "State machine (labels)" in [ARCHITECTURE.md](ARCHITECTURE.md).

## Terms

- **classify**: pre-dispatch check of an issue. It decides routine or complex, the risk, the task type, and the stage the repo needs.
- **routine / complex**: the classify verdict. A routine issue has acceptance criteria that can be verified automatically and can be dispatched; a complex one needs a human to split or decide first.
- **risk**: `low`, `medium` or `high`, estimated by classify. Changes touching `risk.high_paths` are high.
- **dispatch**: handing a classified issue to an agent by labelling it `agent-ready`. **auto-dispatch** does this on a schedule for issues whose risk is in `dispatch.auto_risk`, within the WIP limit and skipping issues on hold.
- **verify report**: the agent's evidence that it finished: what changed, how it was checked, and the decisions made. Posted with `report post`.
- **blocked report**: the agent's explanation that it could not finish, with a `blocked:<category>` (`knowledge`, `environment`, `verification`, `permission`, `feedback`, `requirement`).
- **accept**: a human takes the delivered work (`review accept`).
- **rework**: the agent delivered, but the human did not accept it and sends it back (`review rework`).
- **blocked**: the agent could not deliver anything. `rework` is delivered but rejected; `blocked` is not delivered at all.
- **takeover**: a human pulls a task to do it locally (`task pull`), labelled `agent:human-takeover`.
- **handoff**: the note passed between human and agent when a task changes hands, for example when a takeover is handed back (`task done`).
- **WIP**: work in progress. At most `dispatch.wip_limit` issues may be `agent:in-progress` or `agent:human-takeover` at once.
- **gate**: a check that must pass before work moves on, such as the report gate on a PR or the `audit --min-stage` gate in CI.
- **do-not-touch**: files listed in CLAUDE.md that an agent must not change without human code review.
- **claim**: a per-item lock so parallel local operator sessions skip what another is already handling.
- **hole**: a gap in the process found while using it; it is filed as an issue rather than worked around.

## Labels

| Label | Meaning |
|---|---|
| `agent-ready` | passed classification, can be dispatched |
| `agent:in-progress` | agent working |
| `agent:review` | awaiting human acceptance |
| `agent:blocked` | agent could not finish |
| `blocked:<category>` | why it is blocked (prefix `blocked:` plus a category) |
| `agent:human-takeover` | taken over by a human |
| `agent:hold` | excluded from auto-dispatch only; manual `agent-ready` still works |
| `agent:rework` | sent back |
| `agent:accepted` | accepted |
| `risk:low` | classify estimated low risk (one risk label at a time) |
| `risk:medium` | classify estimated medium risk |
| `risk:high` | classify estimated high risk, needs human code review |
