"""Compare gradients with exact arithmetic and NumPy math functions.

For each operation the loss is sum(weights * op(a, b)). Its slopes are added up
here one output element at a time in exact fractions, so broadcasting and the
derivative rules are both independent of Hematite. Errors are relative to the
sum of the absolute terms.

A product, a sum and a mean are linear in each input. Their exact slope for one
element is therefore the loss with that element set to one and the others to
zero, which needs no derivative rule. Shape operations are linear in all their
inputs together, so the NumPy operation applied to a single one gives their slope.

For solve and cholesky each input element is moved on its own, and the change of the
result comes from the differentiated equation, a dx = db - da x or dl l^T + l dl^T = da.
The second is written out as a plain linear system for the elements of dl. The limit is
multiplied by the condition number.
"""

from fractions import Fraction as Q
import io
import itertools
import subprocess

import numpy as np

LIMIT = {np.dtype("f8"): 1e-12, np.dtype("f4"): 1e-5}
CASES = 20
PRODUCTS = 16
EQUATIONS = 32
REDUCTIONS = 72

# The slopes of each operation for a and for b.
RULES = [
    ("add", lambda a, b: (Q(1), Q(1))),
    ("sub", lambda a, b: (Q(1), Q(-1))),
    ("mul", lambda a, b: (b, a)),
    ("div", lambda a, b: (1 / b, -a / b**2)),
    ("-a + b^-2", lambda a, b: (Q(-1), -2 / b**3)),
    ("a^3 (a / b)", lambda a, b: (4 * a**3 / b, -a**4 / b**2)),
]

# The NumPy form of each shape operation in probe_shapes.
SHAPES = [
    ("reshape", lambda x, y: x.reshape(4, 6)),
    ("permute", lambda x, y: x.transpose(2, 0, 1)),
    ("transpose", lambda x, y: x.swapaxes(-1, -2)),
    ("broadcast_to", lambda x, y: np.broadcast_to(x, (2, 3, 4))),
    ("slice backwards", lambda x, y: x[..., ::-2]),
    ("slice", lambda x, y: x[:, 1:]),
    ("empty slice", lambda x, y: x[5:]),
    ("take repeated", lambda x, y: np.take(x, [1, -1, 0, 1], axis=0)),
    ("take", lambda x, y: np.take(x, [2, 0], axis=-2)),
    ("take last axis", lambda x, y: np.take(x, [3, 3, 1], axis=2)),
    ("concatenate", lambda x, y: np.concatenate([x, y, x], axis=1)),
    ("stack last", lambda x, y: np.stack([x, y, x], axis=-1)),
    ("stack", lambda x, y: np.stack([x, y])),
    ("concatenate empty", lambda x, y: np.concatenate([x, y], axis=-1)),
    ("joined, reshaped, taken", lambda x, y: np.concatenate([x, y], axis=-1).reshape(6, 8)[[5, 0, 5]]),
    ("stacked, transposed, sliced", lambda x, y: np.stack([y, x], axis=1).swapaxes(-1, -2)[:, :, ::-2]),
]


def arrays(raw):
    while raw:
        size = int.from_bytes(raw[:8], "little")
        yield np.load(io.BytesIO(raw[8:8 + size]))
        raw = raw[8 + size:]


def source(index, shape):
    """The position in an array of this shape that broadcasting reads for an output index."""
    return tuple(0 if n == 1 else i for i, n in zip(index[len(index) - len(shape):], shape))


def exact(x):
    return np.array([Q(float(v)) for v in x.flat] + [None], dtype=object)[:-1].reshape(x.shape)


def units(shape):
    """Every array of this shape that has a single one."""
    for at in np.ndindex(shape):
        e = np.full(shape, Q(0), dtype=object)
        e[at] = Q(1)
        yield at, e


def compare(got, at, want, size, worst, where):
    gap = abs(Q(float(got[at])) - want)
    # Nothing to add up, as for an empty result, must give exactly zero.
    error = float(gap / size) if size else (0.0 if gap == 0 else float("inf"))
    worst[got.dtype] = max(worst.get(got.dtype, 0), error)
    assert error <= LIMIT[got.dtype], (*where, got.dtype, at, error)


def total(x):
    return sum(np.asarray(x, dtype=object).flat, Q(0))


def check_products(out, worst):
    for _ in range(PRODUCTS):
        a, b, w, da, db = (next(out) for _ in range(5))
        qa, qb, qw = exact(a), exact(b), exact(w)
        assert w.shape == np.matmul(np.zeros(a.shape), np.zeros(b.shape)).shape
        assert (da.shape, db.shape) == (a.shape, b.shape) and da.dtype == db.dtype == a.dtype
        for at, e in units(a.shape):
            compare(da, at, total(np.matmul(e, qb) * qw), total(np.matmul(e, abs(qb)) * abs(qw)), worst, ("matmul a", a.shape, b.shape))
        for at, e in units(b.shape):
            compare(db, at, total(np.matmul(qa, e) * qw), total(np.matmul(abs(qa), e) * abs(qw)), worst, ("matmul b", a.shape, b.shape))
        # Summing the opposite gradient substitutes ones for that operand
        # by bilinearity. Evaluate each basis direction in exact arithmetic.
        weights = np.where(w > 0, qw, Q(0))
        for mixed in (False, True):
            ma, mb = next(out), next(out)
            assert (ma.shape, mb.shape) == (a.shape, b.shape) and ma.dtype == mb.dtype == a.dtype
            left = np.full(a.shape, Q(1), dtype=object) if mixed else qa
            right = np.full(b.shape, Q(1), dtype=object) if mixed else qb
            for at, e in units(a.shape):
                compare(ma, at, total(np.matmul(e, right) * weights),
                        total(np.matmul(e, abs(right)) * weights), worst, ("masked a", mixed, a.shape, b.shape))
            for at, e in units(b.shape):
                compare(mb, at, total(np.matmul(left, e) * weights),
                        total(np.matmul(abs(left), e) * weights), worst, ("masked b", mixed, a.shape, b.shape))


def check_math(out, worst):
    for case in range(CASES):
        a, b, w, inside = (next(out) for _ in range(4))
        assert a.dtype == b.dtype == w.dtype == inside.dtype == np.dtype("f8" if case % 2 == 0 else "f4")
        assert a.shape == b.shape == w.shape == inside.shape
        x = a.astype(np.float64)
        z = inside.astype(np.float64)
        rules = {
            "exp": np.exp(x), "expm1": np.exp(x), "log": 1 / x,
            "log1p": 1 / (1 + x), "sqrt": 0.5 / np.sqrt(x),
            "sin": np.cos(x), "cos": -np.sin(x), "tan": 1 / np.cos(x)**2,
            "abs": np.sign(b), "clip": np.abs(b) <= 0.5,
            "tanh": 1 - np.tanh(z)**2, "sinh": np.cosh(z), "cosh": np.sinh(z),
            "asin": 1 / np.sqrt(1 - z**2), "acos": -1 / np.sqrt(1 - z**2),
            "atan": 1 / (1 + z**2),
        }
        for name, slope in rules.items():
            got = next(out)
            assert got.shape == a.shape and got.dtype == a.dtype
            for at in np.ndindex(a.shape):
                want = Q(float(w[at])) * Q(float(slope[at]))
                compare(got, at, want, abs(want), worst, (name, case))
        other, weights, dx, dy = (next(out) for _ in range(4))
        assert weights.shape == np.broadcast_shapes(a.shape, other.shape)
        mask = np.broadcast_to(b > 0, weights.shape)
        for branch, got, v in [(True, dx, a), (False, dy, other)]:
            assert got.shape == v.shape and got.dtype == v.dtype == a.dtype
            terms = np.where(mask == branch, exact(weights), Q(0))
            for at, e in units(v.shape):
                part = terms * e
                compare(got, at, total(part), total(abs(part)), worst, ("where", case, branch))

    for dtype in (np.float64, np.float32):
        x = np.array([-0.0, 0.0, -1.0, 4.0, np.nan], dtype=dtype)
        with np.errstate(divide="ignore", invalid="ignore"):
            expected = np.where([True, False, True, False, True], np.sign(x), 0.5 / np.sqrt(x))
        got = next(out)
        assert got.dtype == x.dtype
        np.testing.assert_array_equal(got, expected)


def check_shapes(out, worst):
    for dtype in (np.float64, np.float32):
        for name, op in SHAPES:
            a, b, w = (next(out) for _ in range(3))
            slopes, second = [next(out), next(out)], [next(out), next(out)]
            assert a.dtype == b.dtype == w.dtype == dtype
            weights, value = exact(w), op(exact(a), exact(b))
            assert value.shape == w.shape, (name, value.shape, w.shape)
            # The gradient of sum(w z^3) summed over every input element is sum(3 w z^2 dz), where dz has
            # each input set to one. Its slope along e is therefore sum(6 w z dz op(e)).
            ones = op(np.full(a.shape, Q(1), dtype=object), np.full(b.shape, Q(1), dtype=object))
            bend = 6 * weights * value * ones
            for side, v in enumerate((a, b)):
                other = np.full((b, a)[side].shape, Q(0), dtype=object)
                for got in (slopes[side], second[side]):
                    assert got.shape == v.shape and got.dtype == dtype, (name, got.shape, got.dtype)
                for at, e in units(v.shape):
                    reach = op(e, other) if side == 0 else op(other, e)
                    for got, factor in ((slopes[side], weights), (second[side], bend)):
                        terms = reach * factor
                        compare(got, at, total(terms), total(abs(terms)), worst, (name, "ab"[side]))


def near(got, want, condition, worst, where):
    error = np.abs(got.astype(np.float64) - want).max(initial=0) / max(np.abs(want).max(initial=0), 1e-300) / condition
    key = f"{got.dtype} equations"
    worst[key] = max(worst.get(key, 0), float(error))
    assert error <= LIMIT[got.dtype], (*where, got.dtype, error)


def check_equations(out, worst):
    for case in range(EQUATIONS):
        a, b, w, da, db, c, v, dc = (next(out) for _ in range(8))
        assert (da.shape, db.shape, dc.shape) == (a.shape, b.shape, c.shape)
        assert {x.dtype for x in (a, b, w, da, db, c, v, dc)} == {np.dtype("f8" if case % 2 == 0 else "f4")}
        n = len(a)
        if n == 0:
            continue
        a, b, w, v = (x.astype(np.float64) for x in (a, b, w, v))
        x = np.linalg.solve(a, b)
        want = [np.zeros(a.shape), np.zeros(b.shape), np.zeros(c.shape)]
        for at in np.ndindex(a.shape):
            e = np.zeros(a.shape)
            e[at] = 1
            want[0][at] = np.sum(w * np.linalg.solve(a, -e @ x))
        for at in np.ndindex(b.shape):
            e = np.zeros(b.shape)
            e[at] = 1
            want[1][at] = np.sum(w * np.linalg.solve(a, e))
        near(da, want[0], np.linalg.cond(a), worst, ("solve a", b.shape))
        near(db, want[1], np.linalg.cond(a), worst, ("solve b", b.shape))
        # One equation and one unknown for each place in the lower triangle.
        mirrored = np.tril(c).astype(np.float64)
        mirrored += np.tril(mirrored, -1).T
        l = np.linalg.cholesky(mirrored)
        places = list(zip(*np.tril_indices(n)))
        system = np.zeros((len(places), len(places)))
        for k, at in enumerate(places):
            e = np.zeros((n, n))
            e[at] = 1
            change = e @ l.T + l @ e.T
            system[:, k] = [change[p] for p in places]
        for k, at in enumerate(places):
            moved = np.linalg.solve(system, np.eye(len(places))[k])
            want[2][at] = sum(v[p] * m for p, m in zip(places, moved))
        assert not np.triu(dc, 1).any()
        near(dc, want[2], np.linalg.cond(mirrored), worst, ("cholesky", n))


def check_reductions(out, worst):
    seen = 0
    while (x := next(out, None)) is not None:
        for k in range(4 * (x.ndim + 1)):
            if k:
                assert np.array_equal(next(out), x)
            w, dx = exact(next(out)), next(out)
            op, axis = ("sum", "mean", "min", "max")[k // (x.ndim + 1)], k % (x.ndim + 1)
            axis = None if axis == x.ndim else axis
            assert dx.shape == x.shape and dx.dtype == x.dtype
            if op in ("sum", "mean"):
                count = x.size if axis is None else x.shape[axis]
                for at, e in units(x.shape):
                    want = total(np.sum(e, axis=axis) * w) / (count if op == "mean" else 1)
                    compare(dx, at, want, abs(want), worst, (op, x.shape, axis))
            else:
                # The documented choice: tied elements share the slope of their group.
                best = getattr(np, op)(x, axis=axis, keepdims=True)
                ties = np.sum(x == best, axis=axis, keepdims=True)
                spread = np.broadcast_to(w.reshape(best.shape), x.shape)
                for at in np.ndindex(x.shape):
                    share = Q(int(np.broadcast_to(ties, x.shape)[at]))
                    want = spread[at] / share if x[at] == np.broadcast_to(best, x.shape)[at] else Q(0)
                    compare(dx, at, want, abs(want), worst, (op, x.shape, axis))
            seen += 1
    assert seen == REDUCTIONS, seen


def main():
    out = arrays(subprocess.run(["build/gradients"], check=True, capture_output=True).stdout)
    worst = {}
    for _ in range(CASES):
        a = next(out)
        b, w = next(out), next(out)
        assert w.shape == np.broadcast_shapes(a.shape, b.shape)
        for name, rule in RULES:
            for side, x in enumerate((a, b)):
                got = next(out)
                assert got.dtype == x.dtype and got.shape == x.shape, (name, got.dtype, got.shape, x.shape)
                slope = np.full(x.shape, Q(0), dtype=object)
                size = np.full(x.shape, Q(0), dtype=object)
                for index in itertools.product(*map(range, w.shape)):
                    ai, bi = source(index, a.shape), source(index, b.shape)
                    term = Q(float(w[index])) * rule(Q(float(a[ai])), Q(float(b[bi])))[side]
                    at = (ai, bi)[side]
                    slope[at] += term
                    size[at] += abs(term)
                for at in np.ndindex(x.shape):
                    compare(got, at, slope[at], size[at], worst, (name, "ab"[side], a.shape, b.shape))
    check_products(out, worst)
    check_math(out, worst)
    check_shapes(out, worst)
    check_equations(out, worst)
    check_reductions(out, worst)
    print(f"gradients: {CASES} shape pairs with {len(RULES)} formulas, {PRODUCTS} products including masked and mixed derivatives, {len(SHAPES)} shape operations with second derivatives and {REDUCTIONS} reductions agree with exact fractions; "
          f"{CASES} math and choice cases and {EQUATIONS} solve and cholesky cases agree with NumPy; "
          + ", ".join(f"{d} error at most {e:.1e}" for d, e in worst.items())
          + " (limits 1e-12 in f64 and 1e-5 in f32, times the condition number for equations)")


if __name__ == "__main__":
    main()
