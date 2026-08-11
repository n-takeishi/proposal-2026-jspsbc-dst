#!/usr/bin/env python3
"""Generate lightweight LaTeX citation data from references.bib."""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


class BibError(ValueError):
    """Raised when the bibliography cannot be converted safely."""


@dataclass(frozen=True)
class BibEntry:
    entry_type: str
    key: str
    fields: dict[str, str]


class BibParser:
    """Small strict parser for the braced/quoted BibTeX used by this project."""

    def __init__(self, text: str, source: Path) -> None:
        self.text = text
        self.source = source
        self.pos = 0

    def parse(self) -> list[BibEntry]:
        entries: list[BibEntry] = []
        while True:
            self._skip_space_and_comments()
            if self.pos == len(self.text):
                return entries
            self._expect("@")
            entry_type = self._identifier().lower()
            self._skip_space_and_comments()
            opening = self._peek()
            if opening not in "{(":
                self._fail("expected '{' or '(' after entry type")
            self.pos += 1
            closing = "}" if opening == "{" else ")"
            if entry_type == "comment":
                self._skip_balanced(opening, closing)
                continue
            if entry_type in {"preamble", "string"}:
                self._fail(f"@{entry_type} entries are not supported")

            key_start = self.pos
            while self.pos < len(self.text) and self.text[self.pos] not in f",{closing}":
                self.pos += 1
            if self.pos == len(self.text) or self.text[self.pos] != ",":
                self._fail("expected a comma after the citation key")
            key = self.text[key_start : self.pos].strip()
            if not re.fullmatch(r"[A-Za-z0-9_.:+-]+", key):
                self._fail(f"unsupported citation key {key!r}")
            self.pos += 1

            fields: dict[str, str] = {}
            while True:
                self._skip_space_and_comments()
                if self._peek() == closing:
                    self.pos += 1
                    break
                name = self._identifier().lower()
                self._skip_space_and_comments()
                self._expect("=")
                self._skip_space_and_comments()
                if name in fields:
                    self._fail(f"duplicate field {name!r} in {key!r}")
                fields[name] = self._value()
                self._skip_space_and_comments()
                if self._peek() == ",":
                    self.pos += 1
                elif self._peek() != closing:
                    self._fail("expected ',' or the end of the entry")
            entries.append(BibEntry(entry_type, key, fields))

    def _skip_space_and_comments(self) -> None:
        while self.pos < len(self.text):
            if self.text[self.pos].isspace():
                self.pos += 1
            elif self.text[self.pos] == "%":
                newline = self.text.find("\n", self.pos)
                self.pos = len(self.text) if newline < 0 else newline + 1
            else:
                return

    def _identifier(self) -> str:
        start = self.pos
        while self.pos < len(self.text) and (
            self.text[self.pos].isalnum() or self.text[self.pos] in "_-"
        ):
            self.pos += 1
        if self.pos == start:
            self._fail("expected an identifier")
        return self.text[start : self.pos]

    def _value(self) -> str:
        if self._peek() == "{":
            return self._group("{", "}")
        if self._peek() == '"':
            return self._quoted()
        start = self.pos
        while self.pos < len(self.text) and self.text[self.pos] not in ",})#":
            self.pos += 1
        value = self.text[start : self.pos].strip()
        if not value:
            self._fail("empty field value")
        if self._peek() == "#":
            self._fail("concatenated BibTeX values are not supported")
        return value

    def _group(self, opening: str, closing: str) -> str:
        self._expect(opening)
        start = self.pos
        depth = 1
        while self.pos < len(self.text):
            character = self.text[self.pos]
            if character == "\\":
                self.pos += 2
                continue
            if character == opening:
                depth += 1
            elif character == closing:
                depth -= 1
                if depth == 0:
                    value = self.text[start : self.pos]
                    self.pos += 1
                    return value
            self.pos += 1
        self._fail(f"unterminated {opening!r} field value")

    def _quoted(self) -> str:
        self._expect('"')
        start = self.pos
        brace_depth = 0
        while self.pos < len(self.text):
            character = self.text[self.pos]
            if character == "\\":
                self.pos += 2
                continue
            if character == "{":
                brace_depth += 1
            elif character == "}":
                brace_depth -= 1
                if brace_depth < 0:
                    self._fail("unbalanced braces in quoted field value")
            elif character == '"' and brace_depth == 0:
                value = self.text[start : self.pos]
                self.pos += 1
                return value
            self.pos += 1
        self._fail("unterminated quoted field value")

    def _skip_balanced(self, opening: str, closing: str) -> None:
        depth = 1
        while self.pos < len(self.text):
            character = self.text[self.pos]
            if character == "\\":
                self.pos += 2
                continue
            if character == opening:
                depth += 1
            elif character == closing:
                depth -= 1
                if depth == 0:
                    self.pos += 1
                    return
            self.pos += 1
        self._fail(f"unterminated @{opening} entry")

    def _expect(self, expected: str) -> None:
        if not self.text.startswith(expected, self.pos):
            self._fail(f"expected {expected!r}")
        self.pos += len(expected)

    def _peek(self) -> str:
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def _fail(self, message: str) -> None:
        line = self.text.count("\n", 0, self.pos) + 1
        previous_newline = self.text.rfind("\n", 0, self.pos)
        column = self.pos - previous_newline
        raise BibError(f"{self.source}:{line}:{column}: {message}")


def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _strip_outer_group(value: str) -> str | None:
    if not value.startswith("{") or not value.endswith("}"):
        return None
    depth = 0
    for index, character in enumerate(value):
        if character == "\\":
            continue
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth == 0 and index != len(value) - 1:
                return None
    return value[1:-1] if depth == 0 else None


def _split_authors(value: str) -> list[str]:
    authors: list[str] = []
    start = 0
    depth = 0
    index = 0
    while index < len(value):
        character = value[index]
        if character == "\\":
            index += 2
            continue
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth < 0:
                raise BibError("unbalanced braces in author field")
        elif depth == 0 and value[index : index + 5].lower() == " and ":
            authors.append(value[start:index].strip())
            index += 5
            start = index
            continue
        index += 1
    if depth != 0:
        raise BibError("unbalanced braces in author field")
    authors.append(value[start:].strip())
    if any(not author for author in authors):
        raise BibError("empty author in author field")
    return authors


def _split_top_level_commas(value: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    for index, character in enumerate(value):
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
        elif character == "," and depth == 0:
            parts.append(value[start:index].strip())
            start = index + 1
    parts.append(value[start:].strip())
    return parts


def _family_name(author: str) -> str:
    literal = _strip_outer_group(author)
    if literal is not None:
        return _normalise(literal)
    comma_parts = _split_top_level_commas(author)
    if len(comma_parts) > 1:
        return _normalise(comma_parts[0])
    tokens = author.split()
    if not tokens:
        raise BibError("author name has no family name")
    return tokens[-1]


def _author_labels(author_field: str) -> tuple[str, str]:
    families = [_family_name(author) for author in _split_authors(author_field)]
    if len(families) == 1:
        return families[0], families[0]
    if len(families) == 2:
        joined = f"{families[0]} \\& {families[1]}"
        return joined, joined
    return f"{families[0]}\\mbox{{+}}", f"{families[0]} \\textit{{et al.}}"


def _venue(fields: dict[str, str]) -> str:
    if fields.get("booktitle"):
        return fields["booktitle"]
    if fields.get("journaltitle"):
        result = f"\\textit{{{fields['journaltitle']}}}"
        if fields.get("volume"):
            result += f" \\textbf{{{fields['volume']}}}"
        if fields.get("number"):
            result += f"({fields['number']})"
        if fields.get("pages"):
            result += f": {fields['pages']}"
        return result
    if fields.get("eprint"):
        return f"arXiv:{fields['eprint']}"
    return ""


def render(entries: list[BibEntry], source: Path) -> str:
    seen: set[str] = set()
    lines = [
        f"% Generated by tools/generate_references.py from {source.name}.",
        "% Do not edit this file; edit references.bib and run make instead.",
    ]
    for entry in entries:
        if entry.key in seen:
            raise BibError(f"duplicate citation key {entry.key!r}")
        seen.add(entry.key)
        fields = {name: _normalise(value) for name, value in entry.fields.items()}
        missing = [name for name in ("author", "title", "year") if not fields.get(name)]
        if missing:
            raise BibError(f"{entry.key!r} is missing required field(s): {', '.join(missing)}")
        cite_authors, reference_authors = _author_labels(fields["author"])
        citation = f"{cite_authors}~{fields['year']}"
        reference_parts = [reference_authors, fields["title"]]
        venue = _venue(fields)
        if venue:
            reference_parts.append(venue)
        reference = ", ".join(reference_parts) + f" ({fields['year']})"
        lines.extend(
            [
                f"\\expandafter\\def\\csname JSPSCite@{entry.key}\\endcsname{{{citation}}}",
                f"\\expandafter\\def\\csname JSPSReference@{entry.key}\\endcsname{{{reference}}}",
            ]
        )
    return "\n".join(lines) + "\n"


def _write_if_changed(path: Path, content: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        path.chmod(0o644)
        path.touch()
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as stream:
        temporary = Path(stream.name)
        stream.write(content)
    temporary.chmod(0o644)
    try:
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--check", action="store_true", help="fail instead of updating a stale output file"
    )
    args = parser.parse_args()
    try:
        entries = BibParser(args.input.read_text(encoding="utf-8"), args.input).parse()
        content = render(entries, args.input)
        if args.check:
            if not args.output.exists() or args.output.read_text(encoding="utf-8") != content:
                raise BibError(f"{args.output} is missing or out of date")
            print(f"Verified {args.output} ({len(entries)} entries)")
        else:
            changed = _write_if_changed(args.output, content)
            action = "Generated" if changed else "Up to date"
            print(f"{action}: {args.output} ({len(entries)} entries)")
    except (BibError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
