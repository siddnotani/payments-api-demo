"""Measure POST /transactions over loopback against a fresh server per run."""

import argparse
import math
import subprocess
import sys
from pathlib import Path
from time import perf_counter

import httpx

PAYLOAD = {
    "from_account": "account-from",
    "to_account": "account-to",
    "amount": "125.50",
    "currency": "EUR",
    "reference": "benchmark",
}


def benchmark(checkout: Path, port: int, count: int) -> list[float]:
    uvicorn = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--log-level",
        "error",
        "--no-access-log",
    ]
    with (
        subprocess.Popen(uvicorn, cwd=checkout) as server,
        httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client,
    ):
        try:
            deadline = perf_counter() + 10
            while True:
                try:
                    client.get("/health").raise_for_status()
                    break
                except httpx.ConnectError:
                    if server.poll() is not None or perf_counter() >= deadline:
                        raise

            for _ in range(3030):
                client.post("/transactions", json=PAYLOAD).raise_for_status()

            samples = []
            for _ in range(count):
                start = perf_counter()
                response = client.post("/transactions", json=PAYLOAD)
                samples.append((perf_counter() - start) * 1000)
                if response.status_code != 201:
                    raise RuntimeError(f"expected HTTP 201, got {response.status_code}")
            return sorted(samples)
        finally:
            if server.poll() is None:
                server.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--port", type=int, default=18789)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    for _ in range(args.repeats):
        samples = benchmark(args.checkout, args.port, args.count)
        result = [
            f"p{p}={samples[math.ceil(p * len(samples) / 100) - 1]:.3f} ms" for p in (50, 95, 99)
        ]
        print(f"{args.checkout} n={len(samples)} {' '.join(result)}", flush=True)
