"""Helper to load and split baseline PostgreSQL DDL files from scc-handoff/schema."""

from __future__ import annotations

import os
from pathlib import Path


def resolve_schema_file(filename: str) -> Path:
    handoff_raw = os.environ.get("HANDOFF_DIR")
    if handoff_raw:
        handoff_dir = Path(handoff_raw)
    else:
        handoff_dir = Path(__file__).resolve().parents[3] / "scc-handoff"
    path = (handoff_dir / "schema" / filename).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Baseline SQL file not found: {path}")
    return path


def split_sql_statements(sql_text: str) -> list[str]:
    """Split PostgreSQL script into individual statements outside quotes and comments."""
    statements: list[str] = []
    buf: list[str] = []
    in_single = False
    i = 0
    n = len(sql_text)
    while i < n:
        ch = sql_text[i]
        nxt = sql_text[i + 1] if i + 1 < n else ""
        if not in_single and ch == "-" and nxt == "-":
            while i < n and sql_text[i] != "\n":
                i += 1
            continue
        if ch == "'":
            buf.append(ch)
            if in_single and nxt == "'":
                buf.append(nxt)
                i += 2
                continue
            in_single = not in_single
            i += 1
            continue
        if not in_single and ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    trailing = "".join(buf).strip()
    if trailing:
        statements.append(trailing)
    return statements
