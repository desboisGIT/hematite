"""Differential cases for the scientific computing operations added in v0.2."""

from fractions import Fraction
import math

import numpy as np

from oracles import case, operand, ZERO


def offset_variance(rng, ddof, count):
    # The correctly rounded binary64 mean can be farther from the exact
    # mean than the distance between observations. Keep exact residuals.
    data = 1e16 + 2.0 * rng.integers(-40, 41, count)
    xs = [Fraction(float(x)) for x in data]
    mean = sum(xs) / len(xs)
    v = sum((x - mean) ** 2 for x in xs) / (len(xs) - ddof)
    yield case("variance", operand(data), float(v), params=[ddof], check="moment")
    yield case("std", operand(data), math.sqrt(float(v)), params=[ddof], check="moment")


def scientific_cases(seed, rounds):
    rng = np.random.default_rng(seed)

    def choose(n):
        return int(rng.integers(n))

    def view(shape):
        order = rng.permutation(len(shape)).tolist()
        original = [shape[i] for i in np.argsort(order)]
        span = None
        if shape:
            axis = choose(len(shape))
            step = [-2, -1, 1, 2][choose(4)]
            original[order[axis]] *= abs(step)
            span = dict(axis=axis, start=None, stop=None, step=step)
        return operand(rng.uniform(-1.25, 1.25, original), order, span)

    for i in range(rounds):
        shape = [choose(6) for _ in range(choose(5))]
        a = view(shape)
        x = a[1]
        with np.errstate(all="ignore"):
            for name in ("abs", "exp", "expm1", "sin", "cos", "tan", "tanh", "sinh", "cosh",
                         "asin", "acos", "atan", "sqrt", "log", "log1p"):
                ref_name = {"asin": "arcsin", "acos": "arccos", "atan": "arctan"}.get(name, name)
                check = "exact" if name == "abs" else "ulp2" if name in ("tanh", "sinh", "cosh", "asin", "acos", "atan") else "ieee"
                yield case(name, a, getattr(np, ref_name)(x), check=check)
            exponent = [-2.0, -0.5, 0.0, 0.5, 2.0, 3.5][choose(6)]
            yield case("pow", a, np.power(x, exponent), operand(exponent), check="ieee")

        yield case("zeros_like", a, np.zeros_like(x))
        yield case("ones_like", a, np.ones_like(x))
        yield case("full_like", a, np.full_like(x, -0.0), operand(-0.0))
        yield case("clip", a, np.clip(x, -0.5, 0.75))
        yield case("squeeze", a, np.squeeze(x))
        insert = choose(2 * len(shape) + 2) - len(shape) - 1
        yield case("expand", a, np.expand_dims(x, insert), axis=insert)
        b = view(shape)
        yield case("stack", a, np.stack((x, b[1]), axis=insert), b, axis=insert)
        if shape:
            axis = choose(2 * len(shape)) - len(shape)
            other = shape.copy()
            other[axis] = choose(7)
            b = view(other)
            yield case("concat", a, np.concatenate((x, b[1]), axis=axis), b, axis=axis)
            yield case("diff", a, np.diff(x, axis=axis), axis=axis)
            yield case("cumsum", a, x.cumsum(axis=axis), axis=axis, check="close")

        # Different broadcast axes, ties, NaNs, signed zeros and infinities.
        m, n = choose(7), choose(8)
        choices = [0., -0., -2., 4., np.inf, -np.inf, np.nan]
        a = operand(rng.choice(choices, size=(m, 1)))
        b = operand(rng.choice(choices, size=(n,)))
        x, y = a[1], b[1]
        for op, fn in (("eq", np.equal), ("ne", np.not_equal), ("lt", np.less),
                       ("le", np.less_equal), ("gt", np.greater), ("ge", np.greater_equal)):
            yield case(op, a, fn(x, y), b, check="uint")
        yield case("isfinite", a, np.isfinite(x), check="uint")
        yield case("isnan", a, np.isnan(x), check="uint")
        yield case("where", a, np.where(np.isfinite(x), x, y), b)

        params = [choose(200) - 100, choose(200) - 100, (-1 if i % 2 else 1) * (1 + choose(10))]
        yield case("arange", ZERO, np.arange(*params, dtype=np.float64), params=params)
        left, right = rng.uniform(-5, 5, size=2)
        n = choose(65)
        endpoint = bool(choose(2))
        yield case("linspace", operand(left), np.linspace(left, right, n, endpoint=endpoint),
                   operand(right), check="close", params=[n, int(endpoint)])

        # Nonempty real samples for statistics, including all signed axis positions.
        rank = 1 + choose(4)
        a = view([2 + choose(4) for _ in range(rank)])
        x = a[1]
        ddof = choose(2)
        axis, keep = choose(2 * rank) - rank, bool(choose(2))
        for name, fn in (("variance", np.var), ("std", np.std)):
            yield case(name, a, fn(x, ddof=ddof), params=[ddof], check="close")
            yield case(name + "_axis", a, fn(x, axis=axis, ddof=ddof, keepdims=keep),
                       axis=axis, keep=keep, params=[ddof], check="close")
        for name, fn in (("argmin", np.argmin), ("argmax", np.argmax)):
            yield case(name, a, fn(x, axis=axis, keepdims=keep), axis=axis, keep=keep, check="uint")
            yield case(name + "_all", a, fn(x), check="uint")

        a = view([2 + choose(15), 2 + choose(6)])
        cov = np.cov(a[1], rowvar=False, ddof=ddof)
        corr = np.corrcoef(a[1], rowvar=False)
        for suffix in ("", "_blas"):
            yield case("cov" + suffix, a, cov, params=[ddof], check="close")
            yield case("corr" + suffix, a, corr, check="close")
        # Whole arrays take another path from 64 values on.
        for count in (3 + choose(29), 64 + choose(200)):
            yield from offset_variance(rng, ddof, count)

    # Exercise singleton, constant and nonfinite columns on both products.
    with np.errstate(all="ignore"):
        for channel in ([3., 3., 3.], [0., np.inf, -1.], [2., np.nan, 0.]):
            a = operand(np.column_stack(([1., 2., 4.], channel, [4., 5., 8.])))
            for suffix in ("", "_blas"):
                yield case("cov" + suffix, a, np.cov(a[1], rowvar=False), params=[1], check="ieee")
                yield case("corr" + suffix, a, np.corrcoef(a[1], rowvar=False), check="ieee")

    special = operand([0., -0., 1., -1., np.inf, -np.inf, np.nan, 2.**-1074, -2.**-1074])
    with np.errstate(all="ignore"):
        for name in ("abs", "exp", "expm1", "sin", "cos", "tan", "tanh", "sinh", "cosh",
                     "asin", "acos", "atan", "sqrt", "log", "log1p"):
            ref_name = {"asin": "arcsin", "acos": "arccos", "atan": "arctan"}.get(name, name)
            check = "ulp2" if name in ("tanh", "sinh", "cosh", "asin", "acos", "atan") else "ieee"
            yield case(name, special, getattr(np, ref_name)(special[1]), check=check)
        for e in (-3., -0.5, 0., 0.5, 3.):
            # np.power(x, 0.5) can use sqrt, unlike the f64 pow operation.
            # Cross-check the exceptional input against Python's libm too.
            want = np.float_power(special[1], e)
            if want[5] != math.pow(-math.inf, e):
                raise AssertionError("independent power references disagree for -inf")
            yield case("pow", special, want, operand(e), check="ieee")

    # Random, tied and sorted groups. These cases come last, so that the ones above keep their random values.
    for i in range(rounds):
        rank = 1 + choose(3)
        a = view([1 + choose(9) for _ in range(rank)])
        axis, keep = choose(2 * rank) - rank, bool(choose(2))
        if i % 3 == 1:
            a = operand(rng.integers(1, 5, a[1].shape))
        elif i % 3 == 2:
            a = operand(np.sort(rng.normal(size=a[1].shape), axis=axis))
        x = a[1]
        for q in ([0., 0.25, 0.5, 1.][choose(4)], rng.uniform()):
            yield case("quantile", a, np.quantile(x, q), operand(q))
            yield case("quantile_axis", a, np.quantile(x, q, axis=axis, keepdims=keep), operand(q), axis=axis, keep=keep)
        yield case("median", a, np.median(x), check="close")

    # Different values, then many ties with NaN, infinities and both zeros.
    for _ in range(rounds):
        rank = 1 + choose(3)
        shape = [choose(20) for _ in range(rank)]
        axis = choose(2 * rank) - rank
        for a in (view(shape), operand(rng.choice(choices, size=shape), rng.permutation(rank).tolist())):
            yield case("sort", a, np.sort(a[1], axis=axis, kind="stable"), axis=axis)
            yield case("argsort", a, np.argsort(a[1], axis=axis, kind="stable"), axis=axis, check="uint")

    # Positions from another array with its own layout, then the positions of the largest values.
    for _ in range(rounds):
        rank = 1 + choose(3)
        shape = [1 + choose(6) for _ in range(rank)]
        axis = choose(2 * rank) - rank
        a, b = view(shape), view(shape)
        yield case("take_along", a, np.take_along_axis(a[1], np.argsort(b[1], axis=axis, kind="stable"), axis), b, axis=axis)
        yield case("take_largest", a, np.take_along_axis(a[1], np.argmax(a[1], axis=axis, keepdims=True), axis), axis=axis)

    # Both sides of equal values, NaN, infinities and both zeros, with few different values and then with many.
    for _ in range(rounds):
        shape = [choose(6) for _ in range(choose(4))]
        for a, b in ((operand(np.sort(rng.choice(choices, size=choose(20)))), operand(rng.choice(choices, size=shape))),
                     (operand(np.sort(rng.normal(size=choose(200)))), view(shape))):
            for right in (False, True):
                want = np.searchsorted(a[1], b[1], side="right" if right else "left")
                yield case("searchsorted", a, want, b, keep=right, check="uint")
        classes = 1 + choose(9)
        labels = rng.integers(classes, size=choose(30))
        for fixed in (False, True):
            want = np.bincount(labels, minlength=classes if fixed else 0)
            yield case("bincount", operand(labels.astype(float)), want, keep=fixed, check="uint", params=[classes])

    # Positions of the values above zero, flat and along each axis, for every layout, empty arrays and arrays without axes included.
    for _ in range(rounds):
        a = view([choose(6) for _ in range(choose(4))])
        yield case("flatnonzero", a, np.flatnonzero(a[1] > 0), check="uint")
        for axis in range(a[1].ndim):
            yield case("nonzero", a, np.nonzero(a[1] > 0)[axis], axis=axis, check="uint")
