import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, call, patch
from uuid import UUID, uuid4

import pytest

from app.worker import MAX_ATTEMPTS, TemporaryFailure, generate_report, process_message


def _make_message(body: bytes):
    message = AsyncMock()
    message.body = body
    return message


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


@pytest.mark.parametrize(
    "body",
    [
        b"not-json",
        json.dumps({"name": "Alice"}).encode(),
        json.dumps({"id": "not-a-uuid"}).encode(),
    ],
)
def test_process_message_rejects_invalid_payload(body):
    message = _make_message(body)

    asyncio.run(process_message(message))

    message.reject.assert_awaited_once_with(requeue=False)
    message.ack.assert_not_awaited()


def test_process_message_rejects_missing_db_job():
    job_id = str(uuid4())
    message = _make_message(json.dumps({"id": job_id}).encode())

    with patch("app.worker.get_job", new_callable=AsyncMock, return_value=None):
        asyncio.run(process_message(message))

    message.reject.assert_awaited_once_with(requeue=False)
    message.ack.assert_not_awaited()


def test_process_message_acks_duplicate_completed_job():
    job_id = str(uuid4())
    message = _make_message(json.dumps({"id": job_id}).encode())

    with (
        patch(
            "app.worker.get_job",
            new_callable=AsyncMock,
            return_value={"status": "completed"},
        ),
        patch("app.worker.update_status", new_callable=AsyncMock) as update_mock,
    ):
        asyncio.run(process_message(message))

    message.ack.assert_awaited_once()
    message.reject.assert_not_awaited()
    update_mock.assert_not_awaited()


def test_process_message_rejects_already_failed_job():
    job_id = str(uuid4())
    message = _make_message(json.dumps({"id": job_id}).encode())

    with patch(
        "app.worker.get_job",
        new_callable=AsyncMock,
        return_value={"status": "failed"},
    ):
        asyncio.run(process_message(message))

    message.reject.assert_awaited_once_with(requeue=False)
    message.ack.assert_not_awaited()


def test_process_message_retries_then_completes_and_notifies():
    job_id = str(uuid4())
    job_uuid = UUID(job_id)
    job = {"id": job_id, "name": "Alice", "marks": [80, 90], "fail_until": 1}
    report_path = Path(f"reports/{job_id}.txt")
    message = _make_message(json.dumps(job).encode())

    with (
        patch(
            "app.worker.get_job",
            new_callable=AsyncMock,
            return_value={"status": "pending"},
        ),
        patch("app.worker.update_status", new_callable=AsyncMock) as update_mock,
        patch(
            "app.worker.generate_report",
            new_callable=AsyncMock,
            side_effect=[TemporaryFailure("boom"), report_path],
        ),
        patch("app.worker.notify_user", new_callable=AsyncMock) as notify_mock,
        patch("app.worker.asyncio.sleep", new_callable=AsyncMock) as sleep_mock,
    ):
        asyncio.run(process_message(message))

    assert update_mock.await_args_list == [
        call(job_uuid, "processing", 1),
        call(job_uuid, "processing", 1, "boom"),
        call(job_uuid, "processing", 2),
        call(job_uuid, "completed", 2),
    ]
    assert sleep_mock.await_args_list == [call(2), call(0.0)]
    message.ack.assert_awaited_once()
    message.reject.assert_not_awaited()
    notify_mock.assert_awaited_once_with(job_uuid, report_path)


def test_process_message_dead_letters_after_max_attempts():
    job_id = str(uuid4())
    job_uuid = UUID(job_id)
    job = {"id": job_id, "name": "Bob", "marks": [50], "fail_until": 3}
    message = _make_message(json.dumps(job).encode())

    with (
        patch(
            "app.worker.get_job",
            new_callable=AsyncMock,
            return_value={"status": "pending"},
        ),
        patch("app.worker.update_status", new_callable=AsyncMock) as update_mock,
        patch(
            "app.worker.generate_report",
            new_callable=AsyncMock,
            side_effect=TemporaryFailure("always fails"),
        ),
        patch("app.worker.notify_user", new_callable=AsyncMock) as notify_mock,
        patch("app.worker.asyncio.sleep", new_callable=AsyncMock),
    ):
        asyncio.run(process_message(message))

    assert update_mock.await_args_list[-1] == call(
        job_uuid, "failed", MAX_ATTEMPTS, "always fails"
    )
    message.reject.assert_awaited_once_with(requeue=False)
    message.ack.assert_not_awaited()
    notify_mock.assert_not_awaited()
