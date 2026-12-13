#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

FOLDER = "zh-tw"
DOCS = ("README.md", "docs/*.md", "evals/README.md")
TRANSLATIONS = (f"{FOLDER}/*.md", f"docs/{FOLDER}/*.md", f"evals/{FOLDER}/*.md")
MISPLACED = ("*.zh-TW.md", "docs/**/*.zh-TW.md", "evals/*.zh-TW.md")
STAMP = re.compile(r"\n*<!-- translated-from: \S+ sha256:[0-9a-f]+ -->\n?")
FENCE = re.compile(r"(?ms)^```.*?^```")
HEADING = re.compile(r"(?m)^(#{1,6}) ")
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)\s]*)?\)")


def translation_of(source: Path) -> Path:
    return source.parent / FOLDER / source.name


def _source_of(target: Path) -> Path:
    return target.parent.parent / target.name


def _links(path: Path) -> list[str]:
    return [u for u in LINK.findall(FENCE.sub("", path.read_text(encoding="utf-8"))) if "://" not in u]


def _link_problems(path: Path, counterpart: Path) -> list[str]:
    name = path.relative_to(path.parents[1]).as_posix()
    switch = Path(os.path.relpath(counterpart, path.parent)).as_posix()
    links = _links(path)
    found = [] if switch in links else [f"{name}: no link to {switch}"]
    translated = path.parent.name == FOLDER
    for url in links:
        linked = Path(os.path.normpath(path.parent / url))
        if not linked.exists():
            found.append(f"{name}: broken link {url}")
        elif translated and url != switch and linked.suffix == ".md" and translation_of(linked).exists():
            found.append(f"{name}: links to the English {url}; link its translation instead")
    return found


def _stamp_line(source: Path) -> str:
    digest = hashlib.sha256(source.read_text(encoding="utf-8").encode()).hexdigest()[:16]
    return f"<!-- translated-from: {source.name} sha256:{digest} -->"


def _outline(path: Path) -> tuple[list[str], int]:
    text = path.read_text(encoding="utf-8")
    return HEADING.findall(FENCE.sub("", text)), len(FENCE.findall(text))


def _structure_problem(source: Path) -> str | None:
    if _outline(source) != _outline(translation_of(source)):
        return f"{FOLDER}/{source.name}: headings or code blocks differ from {source.name}"
    return None


def problems(root: Path) -> list[str]:
    found = []
    for source in sorted(p for g in DOCS for p in root.glob(g)):
        target = translation_of(source)
        shown = target.relative_to(root).as_posix()
        if source.name.endswith(".zh-TW.md"):
            continue
        if not target.exists():
            found.append(f"{shown}: missing translation of {source.relative_to(root).as_posix()}")
            continue
        if _stamp_line(source) not in target.read_text(encoding="utf-8"):
            found.append(f"{shown}: out of date; update it, then run "
                         f"scripts/docs_sync.py {source.relative_to(root).as_posix()}")
        elif structure := _structure_problem(source):
            found.append(structure)
        found += _link_problems(source, target) + _link_problems(target, source)
    for target in sorted(p for g in TRANSLATIONS for p in root.glob(g)):
        if not _source_of(target).exists():
            found.append(f"{target.relative_to(root).as_posix()}: no English source")
    for stray in sorted(p for g in MISPLACED for p in root.glob(g)):
        found.append(f"{stray.relative_to(root).as_posix()}: belongs in {FOLDER}/")
    return found


def stamp(source: Path) -> None:
    if structure := _structure_problem(source):
        raise ValueError(structure)
    target = translation_of(source)
    body = STAMP.sub("\n", target.read_text(encoding="utf-8")).rstrip("\n")
    target.write_text(f"{body}\n\n{_stamp_line(source)}\n", encoding="utf-8")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        stamp(Path(name).resolve())
    remaining = problems(Path(__file__).resolve().parents[1])
    print("\n".join(remaining) or "docs in sync")
    sys.exit(1 if remaining else 0)
