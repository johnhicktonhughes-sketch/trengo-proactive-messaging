from fastapi import FastAPI, BackgroundTasks

# Use package-relative import so app runs when loaded as backend.main
from .tasks import run_notification_job

app = FastAPI()

@app.post("/trigger/{strategy_id}")
async def trigger_job(strategy_id: str, background_tasks: BackgroundTasks):
    # Run in background so request doesn't timeout
    background_tasks.add_task(run_notification_job, strategy_id)
    return {"message": "Job started in background"}

@app.get("/")
def health_check():
    return {"status": "online"}
