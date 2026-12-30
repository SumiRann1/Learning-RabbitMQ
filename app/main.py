import json
import os
from contextlib import asynccontextmanager
from uuid import uuid4

import aio_pika
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.broker import QUEUE_NAME, setup_queue
from app.db import get_job, save_job

AMQP_URL = os.getenv("AMQP_URL", "amqp://learning_rabbitmq:learning@localhost:5672/")


@asynccontextmanager
async def lifespan(app: FastAPI):
    connection = await aio_pika.connect_robust(AMQP_URL)

    async with connection:
        channel = await connection.channel(
            publisher_confirms=True, on_return_raises=True
        )

        await setup_queue(channel)

        app.state.channel = channel
        yield


app = FastAPI(lifespan=lifespan)


class ReportRequest(BaseModel):
    name: str
    marks: list[int] = Field(min_length=1)
    fail_until: int = Field(default=0, ge=0, le=3)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/reports", status_code=202)
async def generate_report(data: ReportRequest):

    job = {
        "id": str(uuid4()),
        "name": data.name,
        "marks": data.marks,
        "fail_until": data.fail_until,
    }

    await save_job(job)

    message = aio_pika.Message(
        body=json.dumps(job).encode(),
        message_id=job["id"],
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
    )

    await app.state.channel.default_exchange.publish(
        message, routing_key=QUEUE_NAME, mandatory=True, timeout=5
    )

    return {"job_id": job["id"], "status": "queued"}


@app.get("/reports/{job_id}")
async def report_status(job_id):
    job = await get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Report not found")

    return job
