from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from app.db import get_job, save_job

app = FastAPI(title="ReportBox")


class ReportRequest(BaseModel):
    name: str
    marks: list[int] = Field(min_length=1)
    fail_until: int = Field(default=0, ge=0, le=3)


@app.post("/reports", status_code=202)
async def generate_report(data: ReportRequest, response: Response):

    job = {
        "id": str(uuid4()),
        "name": data.name,
        "marks": data.marks,
        "fail_until": data.fail_until,
    }

    await save_job(job)

    response.headers["Location"] = f"/reports/{job['id']}"

    return {"job_id": job["id"], "status": "pending"}


@app.get("/reports/{job_id}")
async def report_status(job_id: UUID):

    job = await get_job(job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Report not found")

    return job
