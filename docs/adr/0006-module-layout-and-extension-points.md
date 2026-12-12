# ADR-0006: Module layout and extension points

**English** | [繁體中文](0006-module-layout-and-extension-points.zh-TW.md)

- Status: accepted (v0.1)
- Context: in the MVP, `cli.py` held business logic (label transitions for `report post` / `review` / `stuck`, the label
  color map, PR report extraction, the `audit --agent` call), marker strings were written in five modules, label
  transitions lived in both `cli.py` and `task.py`, and `get_alm` hard-coded providers. The roadmap adds
  `audit --evidence`, `eval`, and ADO / GitLab adapters, each of which would have had to edit those scattered places.
- Decision:
  - `markers.py` is the only place that writes or parses `<!-- agentintern:... -->` markers (the metrics contract).
  - `workflow.py` owns the label state machine; `cli/` and `task.py` call it instead of setting labels themselves.
  - `audit/` is a package: `model` (result types), `checks` (static `CHECKS` registry), `engine` (stage computation),
    `agent` (`--agent`). Evidence sources become new modules next to `checks`.
  - `alm.PROVIDERS` is a registry; a new ALM is one module plus one entry.
  - `cli/` is a package with one module per command group exposing `register(sub)`; `agentintern.cli:main` is unchanged.
  - `hooks.py`, `audit_log.py` and `pyproject.toml` are not moved (do-not-touch list).
  - `tests/test_layering.py` enforces the dependency rules so they do not erode.
- Consequences: the public import paths (`agentintern.audit.run`, `agentintern.alm.get_alm`, `agentintern.cli.main`,
  `agentintern.reports`) keep working; each roadmap item now has exactly one place to go.
