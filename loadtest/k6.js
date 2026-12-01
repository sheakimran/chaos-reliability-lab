import http from 'k6/http';
import { check, sleep } from 'k6';

const expectFailures = __ENV.EXPECT_FAILURES === 'true';
const baseUrl = __ENV.BASE_URL || 'http://localhost:30080';

export const options = {
  scenarios: {
    checkout: {
      executor: 'constant-vus',
      vus: Number(__ENV.VUS || 8),
      duration: __ENV.DURATION || '2m',
    },
  },
  thresholds: expectFailures ? {} : {
    http_req_failed: ['rate<0.05'],
    http_req_duration: ['p(95)<500'],
    checks: ['rate>0.95'],
  },
};

export default function () {
  const orderId = `order-${__VU}-${__ITER}-${Date.now()}`;
  const response = http.post(
    `${baseUrl}/api/checkout`,
    JSON.stringify({ order_id: orderId, amount: 19.99 }),
    { headers: { 'Content-Type': 'application/json' }, timeout: '3s' },
  );
  check(response, {
    'checkout accepted': (r) => r.status === 200,
    'order confirmed': (r) => r.status === 200 && r.json('status') === 'confirmed',
  });
  sleep(0.2);
}
