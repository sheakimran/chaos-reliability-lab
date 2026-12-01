import asyncio
import os
import random

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from app.metrics import PAYMENT_CHARGES

app = FastAPI(title="Chaos Lab Payments", version="1.0.0")


class Charge(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)
    amount: float = Field(gt=0, le=10000)


def failure_rate() -> float:
    return float(os.getenv("PAYMENT_FAILURE_RATE", "0"))


def delay_ms() -> int:
    return int(os.getenv("PAYMENT_DELAY_MS", "0"))


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok", "service": "payments"}


@app.get("/readyz")
def readyz() -> dict:
    return {"status": "ready", "service": "payments"}


@app.post("/charge")
async def charge(request: Charge) -> dict:
    if delay_ms() > 0:
        await asyncio.sleep(delay_ms() / 1000)
    if random.random() < failure_rate():
        PAYMENT_CHARGES.labels("error").inc()
        raise HTTPException(status_code=500, detail="payment processor error")
    PAYMENT_CHARGES.labels("success").inc()
    return {"status": "charged", "order_id": request.order_id, "amount": request.amount}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
