import httpx


class PaymentsClient:
    def __init__(self, base_url: str, timeout: float = 2.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def charge(self, order_id: str, amount: float) -> dict:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/charge",
                json={"order_id": order_id, "amount": amount},
            )
            response.raise_for_status()
            return response.json()
