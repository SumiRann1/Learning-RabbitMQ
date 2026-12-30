import asyncio
from unittest.mock import AsyncMock, call

import aio_pika

from app.broker import DLQ_NAME, DLX_NAME, QUEUE_NAME, setup_queue


def test_setup_queue_declares_dlx_dlq_and_main_queue():
    dlx = object()
    dlq = AsyncMock()
    main_queue = object()

    channel = AsyncMock()
    channel.declare_exchange.return_value = dlx
    channel.declare_queue.side_effect = [dlq, main_queue]

    result = asyncio.run(setup_queue(channel))

    assert result is main_queue
    channel.declare_exchange.assert_awaited_once_with(
        DLX_NAME, aio_pika.ExchangeType.DIRECT, durable=True
    )
    assert channel.declare_queue.await_args_list == [
        call(DLQ_NAME, durable=True),
        call(
            QUEUE_NAME,
            durable=True,
            arguments={
                "x-dead-letter-exchange": DLX_NAME,
                "x-dead-letter-routing-key": "report.failed",
            },
        ),
    ]
    dlq.bind.assert_awaited_once_with(dlx, routing_key="report.failed")
