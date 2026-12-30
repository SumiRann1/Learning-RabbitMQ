import aio_pika

QUEUE_NAME = "reports.v4"
DLX_NAME = "reports.dlx"
DLQ_NAME = "reports.dead.q"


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
