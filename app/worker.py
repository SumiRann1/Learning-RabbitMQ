import asyncio
import json
import os
from pathlib import Path
from uuid import UUID

import aio_pika

from app.broker import setup_queue
from app.db import get_job, update_status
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
        queue = await setup_queue(channel)
        print("Worker is ready...")

        async with queue.iterator() as messages:
            async for message in messages:
                try:
                    job = json.loads(message.body)
                    job_id = UUID(str(job["id"]))
                except (ValueError, KeyError, TypeError):
                    await message.reject(requeue=False)
                    continue

                existing_job = await get_job(job_id)
                if existing_job is None:
                    await message.reject(requeue=False)
                    continue
                if existing_job["status"] == "completed":
                    print("Duplicate completed job:", job_id)
                    await message.ack()
                    continue
                if existing_job["status"] == "failed":
                    await message.reject(requeue=False)
                    continue

                for attempt in range(1, MAX_ATTEMPTS + 1):
                    await update_status(job_id, "processing", attempt)
                    try:
                        path = await generate_report(job, attempt)
                    except TemporaryFailure as error:
                        if attempt == MAX_ATTEMPTS:
                            await update_status(job_id, "failed", attempt, str(error))
                            await message.reject(requeue=False)
                            print("Job dead-lettered:", job_id)
                            break

                        await update_status(job_id, "processing", attempt, str(error))
                        delay = 2**attempt
                        print(f"Retrying after {delay} seconds")
                        await asyncio.sleep(delay)
                    else:
                        await update_status(job_id, "completed", attempt)
                        print("Report saved:", path, flush=True)

                        await asyncio.sleep(float(os.getenv("ACK_DELAY", "0")))
                        await message.ack()
                        await notify_user(job_id, path)
                        print("Acknowledged:", job_id)

                        break


if __name__ == "__main__":
    asyncio.run(main())
