from fastapi.testclient import TestClient

from app.main import app, get_payments_client


class FakePayments:
    async def charge(self, order_id: str, amount: float) -> dict:
        return {'status': 'charged', 'order_id': order_id, 'amount': amount}


class FailingPayments:
    async def charge(self, order_id: str, amount: float) -> dict:
        raise RuntimeError('payment unavailable')


client = TestClient(app)


def test_health() -> None:
    response = client.get('/healthz')
    assert response.status_code == 200
    assert response.json()['service'] == 'checkout'


def test_checkout_success() -> None:
    app.dependency_overrides[get_payments_client] = lambda: FakePayments()
    try:
        response = client.post('/api/checkout', json={'order_id': 'o-1', 'amount': 12.5})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()['status'] == 'confirmed'
    assert response.json()['payment']['status'] == 'charged'


def test_checkout_payment_failure_returns_503() -> None:
    app.dependency_overrides[get_payments_client] = lambda: FailingPayments()
    try:
        response = client.post('/api/checkout', json={'order_id': 'o-2', 'amount': 10})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503


def test_checkout_validation() -> None:
    assert client.post('/api/checkout', json={'order_id': '', 'amount': 10}).status_code == 422
    assert client.post('/api/checkout', json={'order_id': 'o-3', 'amount': 0}).status_code == 422


def test_metrics() -> None:
    response = client.get('/metrics')
    assert response.status_code == 200
    assert 'checkout_requests_total' in response.text
