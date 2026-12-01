from prometheus_client import Counter, Histogram

CHECKOUT_REQUESTS = Counter(
    "checkout_requests_total",
    "Checkout requests by result",
    ["result"],
)

CHECKOUT_DURATION = Histogram(
    "checkout_duration_seconds",
    "Checkout handler duration in seconds",
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5],
)

PAYMENT_CHARGES = Counter(
    "payment_charges_total",
    "Payment charges by result",
    ["result"],
)
