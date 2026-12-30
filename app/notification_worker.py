from app.db import get_job


async def notify_user(job_id, path):
    job = await get_job(job_id)
    if job is None:
        raise ValueError("Report not found")
    if job["status"] != "completed":
        raise ValueError("Report is not completed yet")

    print(f"Report for student {job['name']} is ready at {path}")
    return {"message": "Notification sent successfully"}
