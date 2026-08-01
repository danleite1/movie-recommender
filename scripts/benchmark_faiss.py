"""Manual 100k-vector memory and latency benchmark for IndexFlatIP."""

from __future__ import annotations

import argparse
import statistics
import time

import faiss
import numpy as np


def main() -> None:
    """Build a synthetic index and report warm query percentiles."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--movies", type=int, default=100_000)
    parser.add_argument("--dimensions", type=int, default=500)
    parser.add_argument("--queries", type=int, default=100)
    args = parser.parse_args()

    random = np.random.default_rng(42)
    vectors = random.normal(size=(args.movies, args.dimensions)).astype("float32")
    faiss.normalize_L2(vectors)
    index = faiss.IndexFlatIP(args.dimensions)
    index.add(vectors)
    samples: list[float] = []
    for query in vectors[: args.queries]:
        started = time.perf_counter()
        index.search(query.reshape(1, -1), 50)
        samples.append((time.perf_counter() - started) * 1_000)
    samples.sort()
    p95 = samples[max(0, int(len(samples) * 0.95) - 1)]
    print(f"vectors={args.movies} dimensions={args.dimensions}")
    print(f"index_mb={args.movies * args.dimensions * 4 / 1_000_000:.1f}")
    print(f"median_ms={statistics.median(samples):.2f} p95_ms={p95:.2f}")


if __name__ == "__main__":
    main()
