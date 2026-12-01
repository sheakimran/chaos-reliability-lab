from fastapi.testclient import TestClient

from app.payments import app

client = TestClient(app)


def test_health() -> None:
    response = client.get('/healthz')
    assert response.status_code == 200
    assert response.json()['service'] == 'payments'


def test_charge(monkeypatch) -> None:
    monkeypatch.setenv('PAYMENT_FAILURE_RATE', '0')
    response = client.post('/charge', json={'order_id': 'o-1', 'amount': 12.5})
    assert response.status_code == 200
    assert response.json()['status'] == 'charged'


def test_injected_failure(monkeypatch) -> None:
    monkeypatch.setenv('PAYMENT_FAILURE_RATE', '1')
    response = client.post('/charge', json={'order_id': 'o-2', 'amount': 10})
    assert response.status_code == 500


def test_validation() -> None:
    assert client.post('/charge', json={'order_id': 'o-3', 'amount': -1}).status_code == 422
