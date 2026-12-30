import os
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://learning_rabbitmq:labpass123@localhost:5434/reportbox",
)


async def save_job(job):

    async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
        await conn.execute(
            """
            INSERT INTO jobs (id, name, marks)
            VALUES (%s, %s, %s)
        """,
            (UUID(job["id"]), job["name"], job["marks"]),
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
