import os

import aio_pika

QUEUE_NAME = os.environ["QUEUE_NAME"]
DLX_NAME = os.environ["DLX_NAME"]
DLQ_NAME = os.environ["DLQ_NAME"]


async def setup_queue(channel):

    dlx = await channel.declare_exchange(
        DLX_NAME, aio_pika.ExchangeType.DIRECT, durable=True
    )

    dlq = await channel.declare_queue(DLQ_NAME, durable=True)

    await dlq.bind(dlx, routing_key="report.failed")

    queue = await channel.declare_queue(
        QUEUE_NAME,
        durable=True,
        arguments={
            "x-dead-letter-exchange": DLX_NAME,
            "x-dead-letter-routing-key": "report.failed",
        },
    )

    return queue
