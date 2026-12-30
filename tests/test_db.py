import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

from psycopg.rows import dict_row

from app.db import get_job, save_job, update_status


def _mock_connection(cursor=None):
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value=cursor)
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=conn)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return conn, ctx


def test_save_job_inserts_uuid_name_and_marks():
    job_id = str(uuid4())
    job = {"id": job_id, "name": "Alice", "marks": [85, 95]}
    conn, ctx = _mock_connection()

    with patch(
        "app.db.psycopg.AsyncConnection.connect",
        new_callable=AsyncMock,
        return_value=ctx,
    ):
        asyncio.run(save_job(job))

    conn.execute.assert_awaited_once()
    query, params = conn.execute.await_args.args
    assert "INSERT INTO jobs" in query
    assert params == (UUID(job_id), "Alice", [85, 95])


def test_get_job_uses_dict_row_and_returns_row():
    expected = {"id": "1234", "name": "Alice", "status": "completed"}
    cursor = AsyncMock()
    cursor.fetchone = AsyncMock(return_value=expected)
    conn, ctx = _mock_connection(cursor=cursor)

    with patch(
        "app.db.psycopg.AsyncConnection.connect",
        new_callable=AsyncMock,
        return_value=ctx,
    ) as connect_mock:
        result = asyncio.run(get_job("1234"))

    assert connect_mock.await_args.kwargs["row_factory"] is dict_row
    conn.execute.assert_awaited_once()
    assert result == expected


def test_update_status_sets_status_attempts_and_last_error():
    job_id = uuid4()
    conn, ctx = _mock_connection()

    with patch(
        "app.db.psycopg.AsyncConnection.connect",
        new_callable=AsyncMock,
        return_value=ctx,
    ):
        asyncio.run(update_status(job_id, "failed", 3, "boom"))

    conn.execute.assert_awaited_once()
    query, params = conn.execute.await_args.args
    assert "UPDATE jobs" in query
    assert params == ("failed", 3, "boom", job_id)
