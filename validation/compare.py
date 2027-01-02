"""Independent differential tests. Requires NumPy and the release validation binary."""

import argparse
import collections
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path
import subprocess

import numpy as np

from oracles import case, operand
from science import scientific_cases


def corpus(seed, rounds):
    rng = np.random.default_rng(seed)

    def choose(n):
        return int(rng.integers(n))

    def shape(rank, limit=5):
        return [choose(limit) for _ in range(rank)]

    def arbitrary_view(dims, *, sliced=False):
        order = rng.permutation(len(dims)).tolist()
        original = [dims[i] for i in np.argsort(order)]
        span = None
        if dims and (sliced or choose(3) == 0):
            axis = choose(len(dims))
            if sliced:
                bounds = [None, -30, -4, -1, 0, 1, 4, 30, -(2**63), 2**63 - 1]
                span = dict(axis=axis - len(dims), start=bounds[choose(len(bounds))],
                            stop=bounds[choose(len(bounds))], step=[-3, -1, 1, 2][choose(4)])
            else:
                # Preserve the requested extent but force a negative or non-unit stride.
                step = [-2, 2, -1][choose(3)]
                original[order[axis]] *= abs(step)
                span = dict(axis=axis, start=None, stop=None, step=step)
        return operand(rng.standard_normal(original), order, span)

    def compatible(dims):
        tail = dims[choose(len(dims) + 1):]
        return [1 if choose(3) == 0 else d for d in tail]

    for _ in range(rounds):
        v = arbitrary_view(shape(1 + choose(5)), sliced=True)
        yield case("copy", v, v[1])
        dims = shape(choose(6))
        a = arbitrary_view(compatible(dims))
        b = arbitrary_view(compatible(dims))
        yield case("broadcast", a, np.broadcast_to(a[1], dims))
        for op, fn in (("add", np.add), ("sub", np.subtract),
                       ("mul", np.multiply), ("div", np.divide),
                       ("maximum", np.maximum), ("minimum", np.minimum)):
            yield case(op, a, fn(a[1], b[1]), b)
        for op, fn in (("logical_and", np.logical_and), ("logical_or", np.logical_or), ("logical_xor", np.logical_xor)):
            yield case(op, a, fn(a[1] > 0, b[1] > 0).astype(np.uint64), b, check="uint")
        yield case("logical_not", a, np.logical_not(a[1] > 0).astype(np.uint64), check="uint")

        dims = [1 + choose(5) for _ in range(1 + choose(4))]
        axis = choose(2 * len(dims)) - len(dims)
        keep = bool(choose(2))
        a = arbitrary_view(dims)
        yield case("total", a, np.sum(a[1]), check="close")
        for op, fn in (("sum", np.sum), ("mean", np.mean), ("min", np.min), ("max", np.max)):
            want = fn(a[1], axis=axis, keepdims=keep)
            yield case(op, a, want, axis=axis, keep=keep,
                       check="close" if op in ("sum", "mean") else "exact")

        # Cover vector-vector, vector-matrix, matrix-vector and stacked products.
        for left_vector, right_vector in ((True, True), (True, False), (False, True), (False, False)):
            batches = shape(choose(4), 4)
            m, n, k = shape(3, 10)
            x = [k] if left_vector else compatible(batches) + [m, k]
            y = [k] if right_vector else compatible(batches) + [k, n]
            a, b = arbitrary_view(x), arbitrary_view(y)
            yield case("matmul", a, np.matmul(a[1], b[1]), b, check="close")

    # Exact sign checks also cover subnormal arithmetic and propagation of infinity.
    a = operand([0.0, -0.0, 1.0, -1.0, 2.0**-1022, np.inf, np.nan, -np.inf, -0.0])
    b = operand([-0.0, 1.0, -0.0, 0.0, 2.0, np.inf, 2.0, -1.0, -3.0])
    with np.errstate(all="ignore"):
        for op, fn in (("add", np.add), ("sub", np.subtract),
                       ("mul", np.multiply), ("div", np.divide)):
            yield case(op, a, fn(a[1], b[1]), b)

    # Well-defined cancellation corpus. Surround a small vector of dyadic
    # fractions with opposite large powers of two. Exact sum remains representable.
    for i in range(max(128, rounds)):
        big = math.ldexp((-1.0)**i, 80 + choose(850))
        small = rng.integers(-10000, 10001, size=1 + choose(64)) / 4096.0
        data = np.concatenate(([big], small, [-big]))
        yield case("total", operand(data), math.fsum(data), check="fsum")

        # The same on up to 1,200 values, so that several values share a lane, in dense and strided views.
        m, n = 1 + choose(30), 1 + choose(40)
        data = rng.integers(-10000, 10001, size=(m, n)) / 4096.0
        big = math.ldexp(1.0, 80 + choose(850))
        for at in rng.permutation(m * n)[:m * n // 2 * 2].reshape(-1, 2)[:20]:
            data.flat[at[0]], data.flat[at[1]] = big, -big
        step = [-1, 1, -2, 2][choose(4)]
        wide = np.full((m, n * abs(step)), np.nan)
        wide[:, ::step][:, :n] = data
        span = dict(axis=1, start=None, stop=None, step=step)
        for x in (operand(wide, [0, 1], span), operand(wide.T, [1, 0], span)):
            yield case("total", x, math.fsum(data.flat), check="fsum")


def grid():
    """Finite boundary cases and larger contractions independent of the random seed."""
    shapes = [s for rank in range(4) for s in itertools.product(range(4), repeat=rank)]
    for left, right in itertools.product(shapes, repeat=2):
        try:
            np.broadcast_shapes(left, right)
        except ValueError:
            continue
        a = operand(np.arange(math.prod(left)).reshape(left))
        b = operand(np.arange(math.prod(right)).reshape(right) + 1)
        yield case("sub", a, a[1] - b[1], b)

    # Include i64 extrema and distinguish Python's omitted start and stop.
    bounds = [None, -(2**63), -10, -5, -2, -1, 0, 1, 2, 5, 10, 2**63 - 1]
    steps = [-(2**63), -5, -2, -1, 1, 2, 5, 2**63 - 1]
    for n, start, stop, step in itertools.product(range(10), bounds, bounds, steps):
        a = operand(np.arange(n), span=dict(axis=-1, start=start, stop=stop, step=step))
        yield case("copy", a, a[1])

    # All four-axis permutations combined with signed axis selection.
    for order in itertools.permutations(range(4)):
        for axis in range(-4, 4):
            a = operand(np.arange(120).reshape(2, 3, 4, 5), list(order),
                        dict(axis=axis, start=None, stop=None, step=-2))
            yield case("sum", a, a[1].sum(axis=axis), axis=axis)
            yield case("mean", a, a[1].mean(axis=axis, keepdims=True), axis=axis, keep=True)

    # Non-square matrix contractions with odd inner sizes and arbitrary strides.
    rng = np.random.default_rng(42)
    for m, n, k in [(17, 7, 31), (65, 33, 127), (1, 257, 129), (0, 0, 0)]:
        for tx, ty, step in itertools.product([True, False], [True, False], [-2, -1, 1, 2]):
            xx = (m, k * abs(step))
            yy = (k, n)
            x = operand(rng.random(xx[::-1] if tx else xx), [1, 0] if tx else [0, 1],
                        dict(axis=1, start=None, stop=None, step=step))
            y = operand(rng.random(yy[::-1] if ty else yy), [1, 0] if ty else [0, 1])
            yield case("matmul", x, np.matmul(x[1], y[1]), y, check="close")

    yield from precision_cases()


def precision_cases():
    """Exercise all binary64 exponent ranges and use a BLAS-independent dot oracle."""
    rng = np.random.default_rng(664120)
    for k in range(1, 258):
        # Alternating direction covers reversed SIMD loads as well as scalar tails.
        span = dict(axis=0, start=None, stop=None, step=-1 if k % 2 else 1)
        a = operand(np.frombuffer(rng.bytes(k * 8), dtype="<f8"), span=span)
        b = operand(np.frombuffer(rng.bytes(k * 8), dtype="<f8"))
        with np.errstate(all="ignore"):
            for op, fn in (("add", np.add), ("sub", np.subtract),
                           ("mul", np.multiply), ("div", np.divide),
                           ("maximum", np.maximum), ("minimum", np.minimum)):
                yield case(op, a, fn(a[1], b[1]), b)

    # NumPy's zero tie-breaking can depend on input order. Use the specified
    # ordering -0 < +0 and explicitly propagate NaNs in every position.
    special = [0., -0., np.inf, -np.inf, np.nan, 1., -1., 2.**-1074, -2.**-1074]
    rows = list(itertools.product(special, repeat=3))
    for op, fn in (("min", min), ("max", max)):
        want = [math.nan if any(map(math.isnan, row)) else
                fn(row, key=lambda x: (x, math.copysign(1., x))) for row in rows]
        yield case(op, operand(rows), want, axis=1)
        pairs = [[math.nan if math.isnan(x) or math.isnan(y) else
                  fn(x, y, key=lambda v: (v, math.copysign(1., v))) for y in special] for x in special]
        yield case(op + "imum", operand(np.array(special)[:, None]), pairs, operand(special))

    # NumPy may use the same BLAS provider. Accumulate exact binary rationals
    # in Python and round only the final result to the nearest binary64.
    lengths = [1, 3, 7, 9, 15, 16, 17, 31, 32, 33, 65, 127, 257, 511, 512]
    for i, k in enumerate(lengths * 24):
        a = rng.uniform(-1, 1, k)
        b = rng.uniform(-1, 1, k)
        if i % 4 == 0 and k > 1:
            # Opposite products with a one-ulp perturbation of the final factor.
            a[1::2] = -a[:k - 1:2]
            b[1::2] = b[:k - 1:2]
            b[-1] = np.nextafter(b[-1], 1.)
        want = sum(Fraction(float(x)) * Fraction(float(y)) for x, y in zip(a, b, strict=True))
        yield case("matmul", operand(a), float(want), operand(b), check="close")


def validate(got, expected, check):
    if tuple(got["shape"]) != expected.shape:
        raise AssertionError(f'wrong shape {got["shape"]}, expected {expected.shape}')
    bits = np.asarray(got["bits"], dtype=np.uint64).reshape(expected.shape)
    if check == "uint":
        np.testing.assert_array_equal(bits, expected, strict=True)
        return
    actual = bits.view(np.float64)
    if check == "close":
        if not np.all(np.isfinite(actual)):
            raise AssertionError("unexpected nonfinite output")
        np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12, equal_nan=False)
    elif check == "ulp2":
        np.testing.assert_array_equal(np.isfinite(actual), np.isfinite(expected))
        np.testing.assert_array_equal(np.isnan(actual), np.isnan(expected))
        finite = np.isfinite(expected)
        if np.any(finite):
            np.testing.assert_array_max_ulp(actual[finite], expected[finite], maxulp=2)
        zeros = expected == 0
        np.testing.assert_array_equal(actual[zeros].view(np.uint64), expected[zeros].view(np.uint64))
    elif check == "ieee":
        np.testing.assert_array_equal(np.isfinite(actual), np.isfinite(expected))
        np.testing.assert_array_equal(np.isnan(actual), np.isnan(expected))
        np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12, equal_nan=True)
        zeros = expected == 0
        np.testing.assert_array_equal(actual[zeros].view(np.uint64), expected[zeros].view(np.uint64))
    elif check == "moment":
        if not np.all(np.isfinite(actual)):
            raise AssertionError("unexpected nonfinite moment")
        np.testing.assert_array_max_ulp(actual, expected, maxulp=16)
    elif check == "fsum":
        if not math.isclose(actual.item(), expected.item(), rel_tol=0.0,
                            abs_tol=2 * math.ulp(expected.item())):
            raise AssertionError(f"sum {actual} differs from math.fsum {expected}")
    else:
        if check != "exact":
            raise ValueError(f"unknown comparison {check}")
        # NaN payloads are unspecified. Compare all remaining bits including signed zero.
        nan = np.isnan(expected)
        np.testing.assert_array_equal(np.isnan(actual), nan)
        np.testing.assert_array_equal(actual[~nan].view(np.uint64), expected[~nan].view(np.uint64))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("build/validate"))
    parser.add_argument("--seed", type=int, default=20261230)
    parser.add_argument("--rounds", type=int, default=128)
    kind = parser.add_mutually_exclusive_group()
    kind.add_argument("--science", action="store_true", help="run the v0.2 cases")
    kind.add_argument("--grid", action="store_true", help="run the fixed boundary sweep")
    parser.add_argument("--min-distinct", type=int, default=0, help="require unique serialized cases")
    parser.add_argument("--case", type=int, help="replay a single zero-based corpus index")
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive")
    generator = scientific_cases if args.science else corpus
    suite = grid() if args.grid else generator(args.seed, args.rounds)
    replay = "--grid" if args.grid else f"--seed {args.seed} --rounds {args.rounds}"
    if args.science:
        replay = "--science " + replay
    cases = enumerate(suite)
    if args.case is not None:
        if args.case < 0:
            parser.error("--case must be nonnegative")
        cases = itertools.islice(cases, args.case, args.case + 1)
    print(f"NumPy {np.__version__}, {replay}")
    distinct = set()
    counts = {"ref": collections.Counter(), "native": collections.Counter()}
    # Bound the amount of JSON held in both processes, even on long sweeps.
    for batch in itertools.batched(cases, 256):
        for provider, stats in counts.items():
            selected = [(i, s, w, c) for i, (s, w, c) in batch
                        if provider == "ref" or s["op"] in ("matmul", "cov_blas", "corr_blas")]
            if not selected:
                continue
            lines = [json.dumps(s, separators=(",", ":")) for _, s, _, _ in selected]
            if provider == "ref":
                # A collision can only undercount. Never count replays on native BLAS.
                distinct.update(map(hash, lines))
            payload = "\n".join(lines) + "\n"
            run = subprocess.run([args.binary.resolve(), provider], input=payload, text=True,
                                 stdout=subprocess.PIPE, timeout=120)
            rows = run.stdout.splitlines()
            if run.returncode or len(rows) != len(selected):
                index = selected[min(len(rows), len(selected) - 1)][0]
                raise RuntimeError(f"{provider} exit {run.returncode}, near {replay} --case {index}")
            for (i, spec, want, check), row in zip(selected, rows, strict=True):
                try:
                    validate(json.loads(row), want, check)
                except Exception as exc:
                    raise AssertionError(f"{provider} {spec['op']}, replay {replay} --case {i}") from exc
                stats[check] += 1
    if not counts["ref"]:
        parser.error("--case outside the corpus")
    print(f"Distinct input specifications: {len(distinct)}")
    if len(distinct) < args.min_distinct:
        raise AssertionError("too few distinct inputs for acceptance run")
    for provider, stats in counts.items():
        if stats:
            print(f"{provider}: {stats.total()} passed {dict(stats)}")


if __name__ == "__main__":
    main()
