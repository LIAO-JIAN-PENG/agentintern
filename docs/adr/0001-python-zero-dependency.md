# ADR-0001: Python, zero runtime dependencies

**English** | [繁體中文](0001-python-zero-dependency.zh-TW.md)

- Status: accepted (v0.1)
- Context: target environments include air-gapped networks; the tool is called by hooks very often (once per tool
  call), so it must start fast and install simply.
- Decision: Python 3.11+, standard library only (tomllib, argparse, json, subprocess); the only external dependencies
  are git and the platform CLI (gh).
- Trade-offs: we give up the convenience of pydantic/typer; schema validation is hand-written (reports.py), which is
  acceptable at this scope. If hook latency becomes a problem, the hot path (pre-tool-use) can be rewritten as a
  single Go binary with the same interface.
