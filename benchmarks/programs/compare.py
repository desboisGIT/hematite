"""Time the twelve programs with Hematite and NumPy, check that the results agree, and print a table.

    blood build --release --frozen benchmarks.programs.main -o build/run-programs
    python benchmarks/programs/compare.py [--program PATH] [--output FILE]

Both sides get the same generated inputs and one thread. They take turns, so that other work on the machine disturbs them alike.
"""

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).parents[1]))
from run import metadata  # noqa: E402  Sets one thread before NumPy is loaded.
import numpy as np  # noqa: E402

from programs import PROGRAMS  # noqa: E402

FOLDER = Path("build/programs")


def inputs():
    r = np.random.default_rng(715)
    n = r.standard_normal
    t = np.arange(16384) / 8000
    yield "spectrogram", [np.sin(2 * np.pi * (300 * t + 120 * t * t)) + 0.05 * n(t.size)]
    t = np.cumsum(r.uniform(0.8, 1.2, 12000))
    yield "resample", [t, np.sin(t / 30) + 0.3 * n(t.size), np.linspace(t[10], t[-11], 6000)]
    x = n((800, 3)) @ n((3, 10)) + 0.1 * n((800, 10))
    x[r.random(x.shape) < 0.08] = np.nan
    yield "components", [x]
    x = n((1024, 12))
    yield "logistic", [x, x @ n(12) + n(1024) > 0]
    a = np.where(r.random((48, 48)) < 0.45, 0, n((48, 48))) + 9 * np.eye(48)
    yield "eliminate", [np.column_stack([a, n(48)])]
    u, v = n((96, 5)), n((80, 5))
    yield "ratings", [u @ v.T + 3, r.random((96, 80)) < 0.4, 0.1 * n(u.shape), 0.1 * n(v.shape)]
    yield "options", [n(100_000), np.arange(80, 121, 10)]
    yield "edges", [r.random((258, 258))]
    yield "nearest", [n((64, 8)), n((1024, 8)), n(1024)]
    centers = 3 * n((6, 4))
    yield "clusters", [centers[r.integers(6, size=1200)] + n((1200, 4)), centers + n((6, 4))]
    yield "chain", [r.poisson(2, (48, 48)), r.random(48)]
    yield "kalman", [np.cumsum(n(512) * 0.1) + n(512) * 0.5]


def numpy_times(program, arrays, span):
    program(*arrays)
    times, begin = [], time.perf_counter_ns()
    while len(times) < 15 or time.perf_counter_ns() - begin < span:
        start = time.perf_counter_ns()
        program(*arrays)
        times.append(time.perf_counter_ns() - start)
    return times


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--program", default="build/run-programs")
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--output", type=Path, help="write the medians as JSON")
    args = parser.parse_args()
    FOLDER.mkdir(parents=True, exist_ok=True)
    rows = []
    for program, (name, arrays) in zip(PROGRAMS, inputs(), strict=True):
        assert program.__name__ == name
        arrays = [np.ascontiguousarray(a, dtype=np.float64) for a in arrays]
        for i, a in enumerate(arrays):
            np.save(FOLDER / f"{name}{i}.npy", a)
        ours, theirs, span = [], [], 200_000_000
        for _ in range(args.rounds):
            ours += map(int, subprocess.check_output([args.program, name, str(len(arrays)), str(span)], text=True).split())
            theirs += numpy_times(program, arrays, span)
        result, expected = np.load(FOLDER / f"{name}.npy"), program(*arrays)
        if result.shape != expected.shape or not np.allclose(result, expected, rtol=1e-10, atol=1e-10):
            sys.exit(f"{name}: the result differs from NumPy's")
        rows.append(dict(program=name, hematite_us=statistics.median(ours) / 1e3, numpy_us=statistics.median(theirs) / 1e3))
    print("| Program | Hematite, µs | NumPy, µs | Ratio |\n|---|---:|---:|---:|")
    for r in rows:
        r["ratio"] = r["hematite_us"] / r["numpy_us"]
        print(f"| {r['program']} | {r['hematite_us']:,.1f} | {r['numpy_us']:,.1f} | {r['ratio']:.2f} |")
    print(f"\nMedian ratio {statistics.median(r['ratio'] for r in rows):.2f}. All results agree.")
    if args.output:
        args.output.write_text(json.dumps(dict(environment=metadata(), load=os.getloadavg(), programs=rows), indent=1) + "\n")


if __name__ == "__main__":
    main()
