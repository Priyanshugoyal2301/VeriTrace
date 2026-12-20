"""Measure retrieval latency on the seed corpus. Run: python scripts/benchmark.py"""

import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from veritrace.orchestrator import VeriTrace  # noqa: E402

QUERIES = [
    "What is the THDi limit for the UPS?",
    "generator start time requirement",
    "PDU branch circuit loading limit",
    "battery runtime Tier III",
    "CRAH supply air temperature ASHRAE",
    "fuel autonomy hours generator",
    "commissioning integrated systems testing sequence",
    "supplier disruption long-lead equipment risk",
]


def main(rounds: int = 200) -> None:
    app = VeriTrace()
    print("seed:", app.load_seed_data())
    samples_ms = []
    for _ in range(rounds):
        for query in QUERIES:
            start = time.perf_counter()
            app.index.search(query, top_k=3)
            samples_ms.append((time.perf_counter() - start) * 1000)
    samples_ms.sort()
    p95 = samples_ms[int(0.95 * len(samples_ms))]
    print(f"queries measured : {len(samples_ms)}")
    print(f"median latency   : {statistics.median(samples_ms):.3f} ms")
    print(f"p95 latency      : {p95:.3f} ms")
    print(f"max latency      : {samples_ms[-1]:.3f} ms")


if __name__ == "__main__":
    main()
