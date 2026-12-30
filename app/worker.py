import asyncio
import json
import os
from pathlib import Path
from uuid import UUID

import aio_pika

from app.db import update_status
from app.notification_worker import notify_user

AMQP_URL = os.getenv("AMQP_URL", "amqp://learning_rabbitmq:learning@localhost:5672/")


class TemporaryFailure(Exception):
    pass


MAX_ATTEMPTS = 3


async def generate_report(job, attempt):
    await asyncio.sleep(2)
    if attempt <= job.get("fail_until", 0):
        raise TemporaryFailure("Simulated report generation failure")

    average = sum(job["marks"]) / len(job["marks"])

    report = f"Student: {job['name']}\nMarks: {job['marks']}\nAverage: {average:.2f}\n"

    Path("reports").mkdir(exist_ok=True)
    job_id = UUID(job["id"])
    path = Path("reports") / f"{job_id}.txt"
    path.write_text(report, encoding="utf-8")
    return path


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
                job_id = UUID(job["id"])
                for attempt in range(1, MAX_ATTEMPTS + 1):
                    await update_status(job_id, "processing", attempt)
                    try:
                        path = await generate_report(job, attempt)
                    except TemporaryFailure as error:
                        print(f"Attempt {attempt} failed: {error}")
                        if attempt == MAX_ATTEMPTS:
                            await update_status(job_id, "failed", attempt, str(error))
                            await message.ack()
                            break
                        await update_status(job_id, "processing", attempt, str(error))

                        delay = 2**attempt
                        print(f"Retrying after {delay} seconds")
                        await asyncio.sleep(delay)
                    else:
                        await update_status(job_id, "completed", attempt)
                        await message.ack()
                        await notify_user(job_id, str(path.resolve()))
                        print("Report generated:", path)
                        break


if __name__ == "__main__":
    asyncio.run(main())
