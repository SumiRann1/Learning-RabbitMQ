import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.broker import QUEUE_NAME
from app.main import ReportRequest, app, generate_report, health, report_status


def test_health_returns_ok():
    result = asyncio.run(health())
    assert result == {"status": "ok"}


def test_report_request_validates_non_empty_marks():
    req = ReportRequest(name="Alice", marks=[80, 90, 100])
    assert req.name == "Alice"
    assert req.marks == [80, 90, 100]
    assert req.fail_until == 0

    with pytest.raises(ValidationError):
        ReportRequest(name="Alice", marks=[])


@pytest.mark.parametrize("fail_until", [-1, 4])
def test_report_request_rejects_out_of_range_fail_until(fail_until):
    with pytest.raises(ValidationError):
        ReportRequest(name="Alice", marks=[90], fail_until=fail_until)


def test_generate_report_saves_and_publishes():
    publish_mock = AsyncMock()
    app.state.channel = SimpleNamespace(
        default_exchange=SimpleNamespace(publish=publish_mock)
    )

    with patch("app.main.save_job", new_callable=AsyncMock) as save_job_mock:
        result = asyncio.run(
            generate_report(ReportRequest(name="Bob", marks=[70, 85], fail_until=2))
        )

    assert result["status"] == "queued"
    job_id = result["job_id"]
    UUID(job_id)

    save_job_mock.assert_awaited_once()
    saved_job = save_job_mock.await_args.args[0]
    assert saved_job == {
        "id": job_id,
        "name": "Bob",
        "marks": [70, 85],
        "fail_until": 2,
    }

    publish_mock.assert_awaited_once()
    published_msg = publish_mock.await_args.args[0]
    assert json.loads(published_msg.body) == saved_job
    assert published_msg.message_id == job_id
    assert publish_mock.await_args.kwargs["routing_key"] == QUEUE_NAME
    assert publish_mock.await_args.kwargs["mandatory"] is True


def test_report_status_found():
    expected = {"id": "1234", "name": "Alice", "marks": [95], "status": "completed"}

    with patch("app.main.get_job", new_callable=AsyncMock, return_value=expected):
        result = asyncio.run(report_status("1234"))

    assert result == expected


def test_report_status_not_found():
    with (
        patch("app.main.get_job", new_callable=AsyncMock, return_value=None),
        pytest.raises(HTTPException) as exc_info,
    ):
        asyncio.run(report_status("missing-id"))

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Report not found"
