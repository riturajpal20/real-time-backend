from fastapi import FastAPI, WebSocket, Request
from fastapi.middleware.cors import CORSMiddleware
import asyncio

import config
from metrics import metrics

from event_generator import event_producer
from workers import start_workers
from websocket_manager import manager, metrics_stream
from config import WORKER_COUNT
from calculate_event_generation import calculate_event_rate

app = FastAPI()

worker_tasks = []

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "Real-time event processing server is running"}


@app.on_event("startup")
async def startup():

    asyncio.create_task(event_producer())

    global worker_tasks
    worker_tasks = await start_workers(WORKER_COUNT)

    asyncio.create_task(metrics_stream())
    asyncio.create_task(calculate_event_rate())


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):

    await manager.connect(websocket)

    try:
        while True:
            await websocket.receive_text()

    except:
        manager.disconnect(websocket)


@app.post("/config")
async def update_config(request: Request):

    global worker_tasks

    body = await request.json()

    if "event_rate" in body:
        config.EVENT_RATE = body["event_rate"]

    if "workers" in body:

        new_count = body["workers"]

        for task in worker_tasks:
            task.cancel()

        worker_tasks = await start_workers(new_count)

    return {
        "status": "updated",
        "event_rate": config.EVENT_RATE,
        "workers": body.get("workers", metrics.worker_count)
    }