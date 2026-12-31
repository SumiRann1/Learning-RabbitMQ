import asyncio
import json
import os

import aio_pika
import psycopg

from app.broker import QUEUE_NAME, setup_queue
from app.db import get_pending_message, mark_message_sent

AMQP_URL = os.environ["AMQP_URL"]


async def dispatch_once(channel):
    record = await get_pending_message()

    if record is None:
        return False

    message = aio_pika.Message(
        body=json.dumps(record["payload"]).encode(),
        message_id=str(record["job_id"]),
        delivery_mode=(aio_pika.DeliveryMode.PERSISTENT),
    )

    await channel.default_exchange.publish(
        message, routing_key=QUEUE_NAME, mandatory=True, timeout=5
    )

    await mark_message_sent(record["job_id"])
    print("Published:", record["job_id"])
    return True


async def main():
    while True:
        try:
            connection = await aio_pika.connect_robust(AMQP_URL, timeout=5)
            async with connection:
                channel = await connection.channel(
                    publisher_confirms=True, on_return_raises=True
                )

                await setup_queue(channel)
                print("Dispatcher connected to RabbitMQ")

                while True:
                    published = await dispatch_once(channel)
                    if not published:
                        await asyncio.sleep(1)

        except (
            aio_pika.exceptions.AMQPError,
            psycopg.Error,
            OSError,
            TimeoutError,
        ) as error:
            print("Dispatcher error:", error)
            print("Reconnecting after 3 seconds...")
            await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
