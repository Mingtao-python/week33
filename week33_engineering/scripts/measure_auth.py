"""Compare valid and invalid API-key request timings on the local test client."""

import json
import os
import statistics
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["W33_ENGINEERING_API_KEYS"] = json.dumps({
    "synthetic-reader-key": {"actor_id": "reader", "tenant_id": "north", "scopes": ["readings:read"]}
})

from fastapi.testclient import TestClient
from api_lab.app import app


def summarize(samples: list[float]) -> dict:
    ordered = sorted(samples)
    p95_index = min(len(ordered) - 1, int(0.95 * len(ordered)))
    median = statistics.median(samples)
    return {
        "count": len(samples),
        "median_ms": round(median, 4),
        "p95_ms": round(ordered[p95_index], 4),
        "min_ms": round(min(samples), 4),
        "max_ms": round(max(samples), 4),
        "median_absolute_deviation_ms": round(statistics.median(abs(x - median) for x in samples), 4),
    }


def measure(repetitions: int = 100) -> dict:
    client = TestClient(app)
    cases = {
        "valid_key": {"X-API-Key": "synthetic-reader-key"},
        "invalid_key": {"X-API-Key": "not-a-real-key"},
    }
    for name, request_headers in cases.items():
        expected = 200 if name == "valid_key" else 401
        for _ in range(10):
            assert client.get("/api/v1/readings/1", headers=request_headers).status_code == expected

    samples = {name: [] for name in cases}
    for index in range(repetitions):
        order = list(cases) if index % 2 == 0 else list(reversed(cases))
        for name in order:
            started = time.perf_counter()
            response = client.get("/api/v1/readings/1", headers=cases[name])
            samples[name].append((time.perf_counter() - started) * 1000)
            assert response.status_code == (200 if name == "valid_key" else 401)

    result = {
        "repetitions_per_case": repetitions,
        "route": "GET /api/v1/readings/1",
        "valid_key": summarize(samples["valid_key"]),
        "invalid_key": summarize(samples["invalid_key"]),
        "limitations": "Local in-process TestClient only; invalid auth exits early, so workloads differ. Timing is descriptive and not a production or general performance claim.",
    }
    path = ROOT / "artifacts" / "auth_timing.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
