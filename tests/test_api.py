import asyncio
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, Response
from pydantic import ValidationError

from app.main import ReportRequest, generate_report, report_status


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


def test_generate_report_saves_job_and_sets_location_header():
    response = Response()

    with patch("app.main.save_job", new_callable=AsyncMock) as save_job_mock:
        result = asyncio.run(
            generate_report(
                ReportRequest(name="Bob", marks=[70, 85], fail_until=2), response
            )
        )

    assert result["status"] == "pending"
    job_id = result["job_id"]
    UUID(job_id)
    assert response.headers["Location"] == f"/reports/{job_id}"

    save_job_mock.assert_awaited_once()
    saved_job = save_job_mock.await_args.args[0]
    assert saved_job == {
        "id": job_id,
        "name": "Bob",
        "marks": [70, 85],
        "fail_until": 2,
    }


def test_report_status_found():
    job_id = uuid4()
    expected = {"id": job_id, "name": "Alice", "marks": [95], "status": "completed"}

    with patch("app.main.get_job", new_callable=AsyncMock, return_value=expected):
        result = asyncio.run(report_status(job_id))

    assert result == expected


def test_report_status_not_found():
    with (
        patch("app.main.get_job", new_callable=AsyncMock, return_value=None),
        pytest.raises(HTTPException) as exc_info,
    ):
        asyncio.run(report_status(uuid4()))

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Report not found"
