import asyncio
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.worker import TemporaryFailure, generate_report


def test_generate_report_writes_expected_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    job = {
        "id": str(uuid4()),
        "name": "Alice",
        "marks": [80, 90, 100],
        "fail_until": 0,
    }

    with patch("app.worker.asyncio.sleep", new_callable=AsyncMock):
        path = asyncio.run(generate_report(job, attempt=1))

    assert path == tmp_path.joinpath("reports", f"{job['id']}.txt").relative_to(
        tmp_path
    )
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert content == "Student: Alice\nMarks: [80, 90, 100]\nAverage: 90.00\n"


def test_generate_report_raises_temporary_failure_until_fail_until():
    job = {
        "id": str(uuid4()),
        "name": "Bob",
        "marks": [50, 60],
        "fail_until": 2,
    }

    with (
        patch("app.worker.asyncio.sleep", new_callable=AsyncMock),
        pytest.raises(TemporaryFailure, match="Simulated report generation failure"),
    ):
        asyncio.run(generate_report(job, attempt=2))


def test_generate_report_succeeds_after_fail_until(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    job = {
        "id": str(uuid4()),
        "name": "Bob",
        "marks": [50, 60],
        "fail_until": 2,
    }

    with patch("app.worker.asyncio.sleep", new_callable=AsyncMock):
        path = asyncio.run(generate_report(job, attempt=3))

    assert path.exists()
    assert "Average: 55.00" in path.read_text(encoding="utf-8")
