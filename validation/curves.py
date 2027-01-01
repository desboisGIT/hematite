"""Check pow, log1p, tan and expm1 in f64 against Decimal, and all fast f32 math functions against Blood's f64 functions.

Arguments: the number of f64 samples per function, and the step between the f32 bit patterns. A step of 1 tries all of them.
"""
from concurrent.futures import ThreadPoolExecutor
import math
from multiprocessing import Pool
import os
import subprocess
import sys
from decimal import Decimal, Overflow, getcontext

from sincos import reference, unpack

SINGLE = ("exp", "log", "sin", "cos", "tan", "log1p", "pow 3", "pow 0.7", "pow -1.3", "expm1")
DOUBLE = ("pow", "log1p", "tan", "expm1")


def exact(name, x, exponent):
    if name == "expm1":
        return Decimal(x).exp() - 1
    if name == "tan":
        s, c = reference(x)
        return s / c
    if name == "log1p":
        return (1 + Decimal(x)).ln()
    return (Decimal(exponent) * Decimal(x).ln()).exp()


def double(name, count):
    # Enough digits for 1 + x where the logarithm is not simply x.
    getcontext().prec = 120
    getcontext().traps[Overflow] = False
    worst = (0.0, None)
    rows = subprocess.check_output(["build/check-curves", str(DOUBLE.index(name) + 9), str(count)], text=True).splitlines()
    assert len(rows) == count
    for row in rows:
        x, exponent, y = map(unpack, row.split())
        if name in ("log1p", "expm1") and abs(x) < 1e-30:
            assert y == x, (x, y)
            continue
        want = exact(name, x, exponent)
        near = float(want)
        if math.isinf(near) or abs(near) < sys.float_info.min:
            # Blood's scalar function computes these.
            assert abs(Decimal(y) - want) <= Decimal(5e-324) if near < 1 else y == near, (x, exponent, y)
            continue
        worst = max(worst, (float(abs(Decimal(y) - want) / Decimal(math.ulp(near))), (x, exponent)))
    return f"{name} f64: {count} Decimal checks, max {worst[0]:.6f} ulp at {worst[1]}", worst[0]


def single(name, stride):
    row = subprocess.check_output(["build/check-curves", str(13 if name == "expm1" else SINGLE.index(name)), str(stride)], text=True).split()
    return f"{name} f32: every {stride}th value, max {float(row[0]):.6f} ulp at {row[1]}", float(row[0])


def main():
    count, stride = int(sys.argv[1]), int(sys.argv[2])
    with ThreadPoolExecutor(os.cpu_count()) as threads, Pool(3) as processes:
        jobs = [processes.apply_async(double, (name, count)) for name in DOUBLE]
        sweeps = [threads.submit(single, name, stride) for name in SINGLE]
        results = [j.result() for j in sweeps] + [j.get() for j in jobs]
    for text, _ in results:
        print(text)
    assert max(error for _, error in results) <= 1


if __name__ == "__main__":
    main()
