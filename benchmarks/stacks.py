"""Compare benchmarks/stacks.blood with NumPy on one thread, for 1000 square matrices. Median ms of 15 samples, and of 5 for 32 rows.

    blood build --release --frozen benchmarks.stacks.main -o build/stacks
    python benchmarks/stacks.py [output.json] [older program]

The loop makes one call for each matrix and joins the results. With an older program, the loop of that version is shown.
"""

import json
import os
import subprocess
import sys
import time

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[name] = "1"

import numpy as np  # noqa: E402

JOBS = ["solve", "inverse", "cholesky", "eigen_symmetric", "svd", "qr"]
SIZES = [3, 4, 8, 32]


def program(path):
    out = {}
    for line in subprocess.run([path], check=True, capture_output=True, text=True).stdout.splitlines():
        way, job, n, size, best, median = map(int, line.split())
        out[way, job, n, size] = [best / 1e6, median / 1e6]
    return out


def sample(call, n):
    times = []
    for _ in range(6 if n == 32 else 16):
        start = time.perf_counter_ns()
        call()
        times.append((time.perf_counter_ns() - start) / 1e6)
    times = sorted(times[1:])
    return [times[0], times[len(times) // 2]]


def numpy_times():
    out = {}
    for size in (8, 4):
        for n in SIZES:
            rng = np.random.default_rng(5)
            wide = rng.standard_normal((1000, n, n))
            a, s = wide.astype(f"f{size}"), (np.swapaxes(wide, 1, 2) @ wide + np.eye(n)).astype(f"f{size}")
            b = rng.standard_normal((1000, n, 1)).astype(f"f{size}")
            calls = [lambda: np.linalg.solve(a, b), lambda: np.linalg.inv(a), lambda: np.linalg.cholesky(s),
                     lambda: np.linalg.eigh(s), lambda: np.linalg.svd(a, full_matrices=False), lambda: np.linalg.qr(a)]
            for job, call in enumerate(calls):
                out[job, n, size] = sample(call, n)
    return out


def main():
    ours = program("build/stacks")
    older = program(sys.argv[2]) if len(sys.argv) > 2 else ours
    reference = numpy_times()
    rows = []
    print("| Call | Rows | Type | Loop | Stack | NumPy | Stack / loop | Stack / NumPy |\n|---|---:|---|---:|---:|---:|---:|---:|")
    for job, n, size in sorted(reference, key=lambda k: (-k[2], k[0], k[1])):
        loop, stack, theirs = older[1, job, n, size], ours[0, job, n, size], reference[job, n, size]
        print(f"| {JOBS[job]} | {n} | f{8 * size} | {loop[1]:.3f} | {stack[1]:.3f} | {theirs[1]:.3f} "
              f"| {stack[1] / loop[1]:.2f} | {stack[1] / theirs[1]:.2f} |")
        rows.append({"call": JOBS[job], "rows": n, "bytes": size, "loop": loop, "same_version_loop": ours[1, job, n, size],
                     "stack": stack, "numpy": theirs})
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w") as f:
            json.dump({"numpy": np.__version__, "blas": np.show_config("dicts")["Build Dependencies"]["blas"]["name"],
                       "unit": "milliseconds for 1000 matrices, best and median", "rows": rows}, f, indent=1)
            f.write("\n")


if __name__ == "__main__":
    main()
