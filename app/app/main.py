import os
import time

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from app.clients import PaymentsClient
from app.metrics import CHECKOUT_DURATION, CHECKOUT_REQUESTS

PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://localhost:8001")

app = FastAPI(title="Chaos Lab Checkout", version="1.0.0")


class Order(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)
    amount: float = Field(gt=0, le=10000)


def get_payments_client() -> PaymentsClient:
    return PaymentsClient(PAYMENTS_URL)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok", "service": "checkout"}


@app.get("/readyz")
def readyz() -> dict:
    return {"status": "ready", "service": "checkout"}


@app.post("/api/checkout")
async def checkout(
    order: Order,
    payments: PaymentsClient = Depends(get_payments_client),
) -> dict:
    start = time.perf_counter()
    try:
        payment = await payments.charge(order.order_id, order.amount)
    except Exception as exc:
        CHECKOUT_REQUESTS.labels("error").inc()
        raise HTTPException(status_code=503, detail="payment service unavailable") from exc
    finally:
        CHECKOUT_DURATION.observe(time.perf_counter() - start)

    CHECKOUT_REQUESTS.labels("success").inc()
    return {"order_id": order.order_id, "status": "confirmed", "payment": payment}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
