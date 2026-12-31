import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import aio_pika

from app.broker import QUEUE_NAME
from app.dispatcher import dispatch_once


def test_dispatch_once_returns_false_when_outbox_empty():
    publish_mock = AsyncMock()
    channel = SimpleNamespace(default_exchange=SimpleNamespace(publish=publish_mock))

    with (
        patch(
            "app.dispatcher.get_pending_message",
            new_callable=AsyncMock,
            return_value=None,
        ),
        patch("app.dispatcher.mark_message_sent", new_callable=AsyncMock) as mark_mock,
    ):
        result = asyncio.run(dispatch_once(channel))

    assert result is False
    publish_mock.assert_not_awaited()
    mark_mock.assert_not_awaited()


def test_dispatch_once_publishes_and_marks_sent():
    job_id = uuid4()
    payload = {"id": str(job_id), "name": "Alice", "marks": [80, 90], "fail_until": 0}
    record = {"job_id": job_id, "payload": payload}

    publish_mock = AsyncMock()
    channel = SimpleNamespace(default_exchange=SimpleNamespace(publish=publish_mock))

    with (
        patch(
            "app.dispatcher.get_pending_message",
            new_callable=AsyncMock,
            return_value=record,
        ),
        patch("app.dispatcher.mark_message_sent", new_callable=AsyncMock) as mark_mock,
    ):
        result = asyncio.run(dispatch_once(channel))

    assert result is True
    publish_mock.assert_awaited_once()
    msg = publish_mock.await_args.args[0]
    assert json.loads(msg.body) == payload
    assert msg.message_id == str(job_id)
    assert msg.delivery_mode == aio_pika.DeliveryMode.PERSISTENT
    assert publish_mock.await_args.kwargs["routing_key"] == QUEUE_NAME
    assert publish_mock.await_args.kwargs["mandatory"] is True
    mark_mock.assert_awaited_once_with(job_id)
