"""Measure GET /transactions/{id} over loopback against a fresh Uvicorn process."""

import argparse
import math
import subprocess
import sys
from pathlib import Path
from time import perf_counter, sleep

import httpx

SAMPLE_TX = {
    "from_account": "ACCT-0001",
    "to_account": "ACCT-0002",
    "amount": "125.50",
    "currency": "EUR",
    "reference": "Benchmark lookup",
}


def benchmark(checkout: Path, port: int, count: int) -> list[float]:
    command = [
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
        subprocess.Popen(command, cwd=checkout) as server,
        httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client,
    ):
        try:
            deadline = perf_counter() + 10
            while True:
                if server.poll() is not None:
                    raise RuntimeError(f"Uvicorn exited with status {server.returncode}")
                try:
                    client.get("/health").raise_for_status()
                    break
                except httpx.ConnectError:
                    if perf_counter() >= deadline:
                        raise
                    sleep(0.02)

            created = client.post("/transactions", json=SAMPLE_TX)
            created.raise_for_status()
            path = f"/transactions/{created.json()['id']}"

            for _ in range(3030):
                client.get(path).raise_for_status()

            samples = []
            for _ in range(count):
                start = perf_counter()
                response = client.get(path)
                samples.append((perf_counter() - start) * 1000)
                response.raise_for_status()
            return sorted(samples)
        finally:
            if server.poll() is None:
                server.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--port", type=int, default=18789)
    parser.add_argument("--count", type=int, default=1000)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive")
    samples = benchmark(args.checkout, args.port, args.count)
    result = [f"p{p}={samples[math.ceil(p * len(samples) / 100) - 1]:.3f} ms" for p in (50, 95, 99)]
    print(f"{args.checkout} n={len(samples)} {' '.join(result)}")
