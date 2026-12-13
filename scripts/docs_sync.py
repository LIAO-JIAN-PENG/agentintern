#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

SUFFIX = ".zh-TW.md"
DOCS = ("README.md", "docs/*.md", "evals/README.md")
TRANSLATIONS = ("README.zh-TW.md", "docs/*.zh-TW.md", "evals/README.zh-TW.md")
STAMP = re.compile(r"\n*<!-- translated-from: \S+ sha256:[0-9a-f]+ -->\n?")
FENCE = re.compile(r"(?ms)^```.*?^```")
HEADING = re.compile(r"(?m)^(#{1,6}) ")


def translation_of(source: Path) -> Path:
    return source.with_name(source.stem + SUFFIX)


def _stamp_line(source: Path) -> str:
    digest = hashlib.sha256(source.read_text(encoding="utf-8").encode()).hexdigest()[:16]
    return f"<!-- translated-from: {source.name} sha256:{digest} -->"


def _outline(path: Path) -> tuple[list[str], int]:
    text = path.read_text(encoding="utf-8")
    return HEADING.findall(FENCE.sub("", text)), len(FENCE.findall(text))


def _structure_problem(source: Path) -> str | None:
    if _outline(source) != _outline(translation_of(source)):
        return f"{translation_of(source).name}: headings or code blocks differ from {source.name}"
    return None


def problems(root: Path) -> list[str]:
    found = []
    for source in sorted(p for g in DOCS for p in root.glob(g) if not p.name.endswith(SUFFIX)):
        target = translation_of(source)
        if not target.exists():
            found.append(f"{target.name}: missing translation of {source.name}")
        elif _stamp_line(source) not in target.read_text(encoding="utf-8"):
            found.append(f"{target.name}: out of date; update the translation of {source.name}, then run "
                         f"scripts/docs_sync.py {source.relative_to(root)}")
        elif structure := _structure_problem(source):
            found.append(structure)
    for target in sorted(p for g in TRANSLATIONS for p in root.glob(g)):
        if not target.with_name(target.name.removesuffix(SUFFIX) + ".md").exists():
            found.append(f"{target.name}: no English source")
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
