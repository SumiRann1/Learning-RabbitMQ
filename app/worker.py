import asyncio
import json
import os
from pathlib import Path
from uuid import UUID

import aio_pika

from app.db import update_status
from app.notification_worker import notify_user

AMQP_URL = os.getenv("AMQP_URL", "amqp://learning_rabbitmq:learning@localhost:5672/")


async def main():
    connection = await aio_pika.connect_robust(AMQP_URL)

    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        queue = await channel.declare_queue("reports.v2", durable=True)
        print("Worker is ready...")

        async with queue.iterator() as messages:
            async for message in messages:
                job = json.loads(message.body)
                await update_status(job["id"], "processing")
                print("Processing:", job)
                await asyncio.sleep(5)
                average = sum(job["marks"]) / len(job["marks"])

                report = (
                    f"Student: {job['name']}\n"
                    f"Marks: {job['marks']}\n"
                    f"Average: {average:.2f}\n"
                )

                Path("reports").mkdir(exist_ok=True)
                job_id = UUID(job["id"])
                path = Path("reports") / f"{job_id}.txt"
                path.write_text(report, encoding="utf-8")

                await update_status(job_id, "completed")

                await notify_user(job_id)
                await message.ack()
                print("Report generated:", path)


asyncio.run(main())
