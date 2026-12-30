import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from app.notification_worker import notify_user


def test_notify_user_raises_when_job_not_found():
    with (
        patch(
            "app.notification_worker.get_job", new_callable=AsyncMock, return_value=None
        ),
        pytest.raises(ValueError, match="Report not found"),
    ):
        asyncio.run(notify_user("missing-id", "/tmp/report.txt"))


def test_notify_user_raises_when_job_not_completed():
    job = {"id": "1234", "name": "Alice", "status": "processing"}
    with (
        patch(
            "app.notification_worker.get_job", new_callable=AsyncMock, return_value=job
        ),
        pytest.raises(ValueError, match="Report is not completed yet"),
    ):
        asyncio.run(notify_user("1234", "/tmp/report.txt"))


def test_notify_user_succeeds_when_completed(capsys):
    job = {"id": "1234", "name": "Alice", "status": "completed"}
    report_path = "/app/reports/1234.txt"
    with patch(
        "app.notification_worker.get_job", new_callable=AsyncMock, return_value=job
    ):
        result = asyncio.run(notify_user("1234", report_path))

    assert result == {"message": "Notification sent successfully"}
    captured = capsys.readouterr()
    assert "Alice" in captured.out
    assert report_path in captured.out
