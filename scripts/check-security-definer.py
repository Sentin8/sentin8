#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright Logically Magic Inc. <hello@logicallymagic.com>
# SPDX-FileCopyrightText: Copyright Hamid Jahanzad <Hamid@Jahanzad.com>
# SPDX-License-Identifier: Apache-2.0
"""Guard: every SECURITY DEFINER function in platform SQL pins its search_path.

A SECURITY DEFINER function runs with the owner's privileges. Without a
pinned search_path an attacker who can create objects in a schema on the
caller's search_path can shadow a function or operator the body calls and
run code as the owner. Every declaration therefore carries
`SET search_path = ...` in the same `CREATE [OR REPLACE] FUNCTION` statement
(SECH-10, design/sentin8-security-hardening-design.md §3.10).

Declarations are matched by scanning the SQL text of the platform repos'
`sql/*.sql` files and the CLI's embedded migration files. Comments are
ignored. Exit code 1 on any finding.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sql_files() -> list[Path]:
    files: list[Path] = []
    for pattern in (
        "sentin8-*/sql/*.sql",
        "sentin8-cli/src/migrations/*.sql",
    ):
        files.extend(sorted(ROOT.glob(pattern)))
    return files


def strip_comments(sql: str) -> str:
    """Remove SQL line comments (outside single-quoted strings)."""
    out: list[str] = []
    i = 0
    in_str = False
    while i < len(sql):
        ch = sql[i]
        if in_str:
            out.append(ch)
            if ch == "'":
                if i + 1 < len(sql) and sql[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                in_str = False
            elif ch == "\\":
                if i + 1 < len(sql):
                    out.append(sql[i + 1])
                    i += 2
                    continue
            i += 1
            continue
        if ch == "'":
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "-" and i + 1 < len(sql) and sql[i + 1] == "-":
            while i < len(sql) and sql[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


FUNC_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+"
    r"(?P<name>[A-Za-z_][A-Za-z0-9_\"]*\.[A-Za-z_][A-Za-z0-9_\"]*)\s*\((?P<args>.*?)\)"
    r"(?P<rest>.*?)\$\$(?P<body>.*?)\$\$",
    re.S | re.I,
)


def check_file(path: Path) -> list[str]:
    findings: list[str] = []
    text = strip_comments(path.read_text())
    for m in FUNC_RE.finditer(text):
        rest = m.group("rest")
        if re.search(r"\bSECURITY\s+DEFINER\b", rest, re.I) is None:
            continue
        if re.search(r"\bSET\s+search_path\s*=", rest, re.I) is None:
            line = text[: m.start()].count("\n") + 1
            findings.append(
                f"{path.relative_to(ROOT)}:{line}: SECURITY DEFINER function "
                f"'{m.group('name')}' has no SET search_path"
            )
    return findings


def main() -> int:
    findings: list[str] = []
    for f in sql_files():
        findings.extend(check_file(f))
    if findings:
        print("check-security-definer: FAIL")
        for line in findings:
            print("  " + line)
        return 1
    print(f"check-security-definer: ok ({len(sql_files())} SQL files checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
