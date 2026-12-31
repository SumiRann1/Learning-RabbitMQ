import os
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

DATABASE_URL = os.environ["DATABASE_URL"]


async def save_job(job):

    async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
        await conn.execute(
            """
            INSERT INTO jobs (id, name, marks)
            VALUES (%s, %s, %s)
        """,
            (UUID(job["id"]), job["name"], job["marks"]),
        )

        await conn.execute(
            """
            INSERT INTO outbox (job_id, payload)
            VALUES (%s, %s)
        """,
            (UUID(job["id"]), Jsonb(job)),
        )


async def get_job(job_id):

    async with await psycopg.AsyncConnection.connect(
        DATABASE_URL, row_factory=dict_row
    ) as conn:
        cursor = await conn.execute(
            """
            SELECT * FROM jobs
            WHERE id = %s
        """,
            (job_id,),
        )

        return await cursor.fetchone()


async def update_status(job_id, status, attempts, last_error=None):
    async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
        await conn.execute(
            """
            UPDATE jobs
            SET status = %s, attempts = %s, last_error = %s, updated_at = NOW()
            WHERE id = %s
        """,
            (status, attempts, last_error, job_id),
        )


async def get_pending_message():

    async with await psycopg.AsyncConnection.connect(
        DATABASE_URL, row_factory=dict_row
    ) as conn:
        cursor = await conn.execute("""
            SELECT job_id, payload
            FROM outbox
            WHERE sent_at IS NULL
            ORDER BY created_at, job_id
            LIMIT 1
        """)

        return await cursor.fetchone()


async def mark_message_sent(job_id):

    async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
        await conn.execute(
            """
            UPDATE outbox
            SET sent_at = NOW()
            WHERE job_id = %s
        """,
            (job_id,),
        )
