"""Measure Blood kernels and NumPy on the same host. Writes all raw observations."""

import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import time

# Set before importing NumPy or spawning Blood. These are requests to the BLAS
# implementations. They do not prove how many worker threads actually ran.
THREADS = {k: "1" for k in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS",
                            "MKL_NUM_THREADS", "OMP_NUM_THREADS")}
os.environ.update(THREADS)
import numpy as np  # noqa: E402


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def metadata():
    machine = platform.machine()
    if platform.system() == "Darwin":
        cpu = command("sysctl", "-n", "machdep.cpu.brand_string")
        os_name = "macOS " + platform.mac_ver()[0]
        native = "Apple Accelerate"
    else:
        cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")), machine)
        os_name = platform.platform()
        native = "OpenBLAS"
    blas = np.__config__.CONFIG["Build Dependencies"]["blas"]
    return dict(cpu=cpu, machine=machine, system=os_name, python=platform.python_version(),
                numpy=np.__version__, numpy_blas=blas["name"], native=native, threads=THREADS,
                blood=command("blood", "--version"), clang=command(os.getenv("BLOOD_CC", "clang"),
                "--version").splitlines()[0], revision=command("git", "rev-parse", "HEAD"),
                dirty=bool(command("git", "status", "--porcelain", "--untracked-files=no")))


def numpy_samples(op, n, iterations, samples):
    index = np.arange(n * n, dtype=np.int64).reshape(n, n)
    a = ((index % 17) - 8) * 0.125
    b = ((index % 13) - 6) * 0.125
    out = np.empty_like(a)
    if op in ("sum", "sum_t"):
        x = a.T if op == "sum_t" else a

        def step():
            return np.sum(x)
        expected = sum(a.ravel().tolist())
    elif op == "copy_t":
        x = a.T

        def step():
            return x.copy(order="C")
        expected = np.swapaxes(a, 0, 1)
    elif op == "columns":
        def step():
            return a.sum(axis=0)
        expected = np.einsum("ij->j", a)
    elif op == "center":
        def step():
            return a - a.mean(axis=0, keepdims=True)
        expected = a - np.einsum("ij->j", a) / n
    elif op == "std":
        def step():
            return a.std(axis=0)
        expected = np.sqrt(np.einsum("ij,ij->j", a, a) / n - (np.einsum("ij->j", a) / n) ** 2)
    elif op in ("cov", "native_cov"):
        def step():
            return np.cov(a, rowvar=False, ddof=0)
        means = a.mean(axis=0)
        expected = np.einsum("ij,ik->jk", a, a) / n - np.outer(means, means)
    elif op == "exp":
        def step():
            return np.exp(a)
        expected = np.expm1(a) + 1
    elif op == "matmul":
        def step():
            return np.matmul(a, b, out=out)
        expected = np.einsum("ik,kj->ij", a, b, optimize=False)
    elif op == "allocate":
        def step():
            return a + b
        expected = np.subtract(a, -b)
    else:
        x = a[:, ::-1] if op == "reverse" else a
        y = b[0] if op == "row" else b

        def step():
            return np.add(x, y, out=out)
        expected = np.subtract(x, -y)

    if op in SCIENCE:
        np.testing.assert_allclose(step(), expected, rtol=1e-12, atol=1e-12, equal_nan=False)
    else:
        np.testing.assert_array_equal(step(), expected)
    for _ in range(3):
        step()
    times = []
    for _ in range(samples):
        start = time.perf_counter_ns()
        for _ in range(iterations):
            step()
        times.append(time.perf_counter_ns() - start)
    return times, None


def blood_samples(binary, op, n, iterations, samples):
    output = command(str(binary.resolve()), op, str(n), str(iterations), str(samples))
    rows = [list(map(int, line.split())) for line in output.splitlines()]
    if len(rows) != samples or not all(len(row) == 2 and row[0] > 0 for row in rows):
        raise ValueError(f"invalid benchmark output from {binary}: {output}")
    times, allocations = zip(*rows)
    return list(times), list(allocations)


SCIENCE = ("std", "cov", "native_cov", "exp")


def workloads():
    for op in ("add", "allocate", "row", "reverse", "sum"):
        for n, iterations in ((128, 128), (1024, 8)):
            yield op, n, iterations
    for op in ("columns", "center", "sum_t", "copy_t", "std", "exp"):
        for n, iterations in ((128, 32), (1024, 3)):
            yield op, n, iterations
    for n, iterations in ((32, 32), (128, 1)):
        yield "cov", n, iterations
        # One call is too short to time: v0.3 hid a 7% regression in the noise.
        yield "native_cov", n, 20 * iterations
    for n, iterations in ((128, 50), (512, 5)):
        yield "matmul", n, iterations
        yield "direct", n, iterations
        yield "reference", n, 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("build/measure"))
    parser.add_argument("--science-binary", type=Path, default=Path("build/measure-science"))
    parser.add_argument("--baseline", type=Path, help="interleave a previous build")
    parser.add_argument("--science-baseline", type=Path, help="previous build of the science programs")
    parser.add_argument("--samples", type=int, default=9)
    parser.add_argument("--only", nargs="+", help="restrict measurement to named workloads")
    parser.add_argument("--out", type=Path, default=Path("build/results.json"))
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    result = {"environment": metadata(), "samples": args.samples, "warmup": 3, "rows": []}
    if args.baseline == Path("build/measure-base"):
        from baseline import REVISION
        result["environment"]["baseline_revision"] = REVISION
    print(json.dumps(result["environment"]), flush=True)
    for op, n, iterations in workloads():
        if args.only and op not in args.only:
            continue
        variants = {"hematite": args.science_binary if op in SCIENCE else args.binary}
        if op == "direct":
            variants = {"cblas": args.binary}
        previous = args.science_baseline if op in SCIENCE else args.baseline
        if previous and op != "direct":
            variants["baseline"] = previous
        if op not in ("reference", "direct"):
            variants["numpy"] = None
        # Reverse execution order on alternate blocks. Setup and verification
        # are outside each timed interval and repeated for each block.
        chunks = [args.samples // 2, args.samples - args.samples // 2]
        rows = {k: dict(workload=op, n=n, implementation=k, iterations=iterations,
                        elapsed_ns=[], allocations=[] if v else None) for k, v in variants.items()}
        for block, samples in enumerate(chunks):
            if samples == 0:
                continue
            order = list(variants) if block == 0 else list(reversed(variants))
            for key in order:
                binary = variants[key]
                if binary is None:
                    times, counts = numpy_samples(op, n, iterations, samples)
                else:
                    times, counts = blood_samples(binary, op, n, iterations, samples)
                rows[key]["elapsed_ns"].extend(times)
                if counts is not None:
                    rows[key]["allocations"].extend(counts)
        for key, row in rows.items():
            us = [t / iterations / 1000 for t in row["elapsed_ns"]]
            med = statistics.median(us)
            q1, q3 = np.percentile(us, [25, 75])
            print(f"{op:10} {n:4} {key:10} {med:10.3f} us   IQR {q1:.3f}–{q3:.3f}", flush=True)
            result["rows"].append(row)
    if not result["rows"]:
        parser.error("no matching workloads")
    args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
