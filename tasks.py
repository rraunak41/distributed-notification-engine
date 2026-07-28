from celery import Celery
import time
import logging

celery_app = Celery(
    "tasks",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/1"
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_acks_late=True,
    worker_prefetch_multiplier=4
)

@celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
def send_email_task(self, user_id: str, recipient: str, subject: str, body: str):
    try:
        logging.info(f"Dispatching email to {recipient}...")
        # Simulate network latency of sending email via external SMTP/SES
        time.sleep(0.5) 
        
        return {"recipient": recipient, "status": "DELIVERED"}

    except Exception as exc:
        retry_backoff = 5 * (2 ** self.request.retries)
        raise self.retry(exc=exc, countdown=retry_backoff)