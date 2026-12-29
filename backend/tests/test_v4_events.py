"""Phase C pytest verification for repeatable, clock-driven, idempotent v4 events & clock."""

from __future__ import annotations

import os
from pathlib import Path
import pytest
from sqlalchemy import create_engine

from app.v4.events import advance_v4_clock, execute_v4_event, list_v4_events


def _v4_engine():
    db_url = os.environ.get("TEST_V4_DB_URL")
    if not db_url:
        pytest.skip("TEST_V4_DB_URL not set")
    return create_engine(db_url)


def test_v4_events_list_execute_idempotent_and_clock(tmp_path: Path) -> None:
    engine = _v4_engine()
    listing = list_v4_events(engine)
    assert len(listing["events"]) == 10

    # Execute every event twice with the same idempotency_key — second call must skip idempotently!
    for ev in listing["events"]:
        key = ev["key"]
        ik = f"pytest-idem-{key}"
        r1 = execute_v4_event(engine, key, idempotency_key=ik, storage_root=tmp_path)
        r2 = execute_v4_event(engine, key, idempotency_key=ik, storage_root=tmp_path)
        assert r1["already_executed"] is False
        assert r2["already_executed"] is True
        assert r2["outcome"] == "skipped_idempotent"

    # Synthetic clock advance
    clk = advance_v4_clock(engine, "2026-08-01T12:00:00Z")
    assert clk["business_time"] == "2026-08-01T12:00:00Z"
    after = list_v4_events(engine)
    assert after["business_time"] == "2026-08-01T12:00:00Z"
    assert all(e["execution_count"] >= 1 for e in after["events"])
