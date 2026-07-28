from fastapi import FastAPI, Depends, status
from pydantic import BaseModel, EmailStr
from rate_limiter import check_rate_limit
from tasks import send_email_task

app = FastAPI(title="Distributed High-Throughput Notification Engine")

class NotificationRequest(BaseModel):
    user_id: str
    recipient: EmailStr
    subject: str
    body: str

@app.get("/")
def read_root():
    return {"status": "Notification Engine is online"}

@app.post("/v1/notify", status_code=status.HTTP_202_ACCEPTED)
async def trigger_notification(payload: NotificationRequest):
    # 1. Enforce distributed rate-limiting via Redis
    await check_rate_limit(payload.user_id, limit=5, window_seconds=60)
    
    # 2. Offload heavy processing to Celery Queue asynchronously
    task = send_email_task.delay(
        user_id=payload.user_id,
        recipient=payload.recipient,
        subject=payload.subject,
        body=payload.body
    )
    
    return {
        "message": "Notification queued successfully",
        "task_id": task.id,
        "user_id": payload.user_id
    }