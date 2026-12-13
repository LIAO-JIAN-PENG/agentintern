#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = Path("docs/zh-tw")
DOCS = ("README.md", "docs/*.md", "evals/README.md")
STRAYS = ("*.zh-TW.md", "docs/**/*.zh-TW.md", "evals/**/*.zh-TW.md", "zh-tw/**/*.md", "evals/zh-tw/**/*.md")
STAMP = re.compile(r"\n*<!-- translated-from: \S+ sha256:[0-9a-f]+ -->\n?")
FENCE = re.compile(r"(?ms)^```.*?^```")
HEADING = re.compile(r"(?m)^(#{1,6}) ")
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)\s]*)?\)")


def translation_of(root: Path, source: Path) -> Path:
    relative = source.relative_to(root)
    if relative.parts[0] == "docs":
        relative = relative.relative_to("docs")
    return root / FOLDER / relative


def _sources(root: Path) -> list[Path]:
    return sorted(p for g in DOCS for p in root.glob(g) if not p.name.endswith(".zh-TW.md"))


def _name(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _stamp_line(source: Path) -> str:
    digest = hashlib.sha256(source.read_text(encoding="utf-8").encode()).hexdigest()[:16]
    return f"<!-- translated-from: {source.name} sha256:{digest} -->"


def _outline(path: Path) -> tuple[list[str], int]:
    text = path.read_text(encoding="utf-8")
    return HEADING.findall(FENCE.sub("", text)), len(FENCE.findall(text))


def _structure_problem(root: Path, source: Path) -> str | None:
    target = translation_of(root, source)
    if _outline(source) != _outline(target):
        return f"{_name(root, target)}: headings or code blocks differ from {_name(root, source)}"
    return None


def _links(path: Path) -> list[str]:
    return [u for u in LINK.findall(FENCE.sub("", path.read_text(encoding="utf-8"))) if "://" not in u]


def _link_problems(root: Path, path: Path, counterpart: Path) -> list[str]:
    name = _name(root, path)
    switch = Path(os.path.relpath(counterpart, path.parent)).as_posix()
    links = _links(path)
    found = [] if switch in links else [f"{name}: no link to {switch}"]
    translated = path.is_relative_to(root / FOLDER)
    sources = set(_sources(root))
    for url in links:
        linked = Path(os.path.normpath(path.parent / url))
        if not linked.exists():
            found.append(f"{name}: broken link {url}")
        elif translated and url != switch and linked in sources:
            found.append(f"{name}: links to the English {url}; link its translation instead")
    return found


def problems(root: Path) -> list[str]:
    found = []
    targets = set()
    for source in _sources(root):
        target = translation_of(root, source)
        targets.add(target)
        if not target.exists():
            found.append(f"{_name(root, target)}: missing translation of {_name(root, source)}")
            continue
        if _stamp_line(source) not in target.read_text(encoding="utf-8"):
            found.append(f"{_name(root, target)}: out of date; update it, then run "
                         f"scripts/docs_sync.py {_name(root, source)}")
        elif structure := _structure_problem(root, source):
            found.append(structure)
        found += _link_problems(root, source, target) + _link_problems(root, target, source)
    for target in sorted((root / FOLDER).rglob("*.md")):
        if target not in targets:
            found.append(f"{_name(root, target)}: no English source")
    for stray in sorted({p for g in STRAYS for p in root.glob(g)}):
        found.append(f"{_name(root, stray)}: translations belong in {FOLDER.as_posix()}/")
    return found


def stamp(root: Path, source: Path) -> None:
    if structure := _structure_problem(root, source):
        raise ValueError(structure)
    target = translation_of(root, source)
    body = STAMP.sub("\n", target.read_text(encoding="utf-8")).rstrip("\n")
    target.write_text(f"{body}\n\n{_stamp_line(source)}\n", encoding="utf-8")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        stamp(ROOT, Path(name).resolve())
    remaining = problems(ROOT)
    print("\n".join(remaining) or "docs in sync")
    sys.exit(1 if remaining else 0)
