"""Generate Blood assertions from independent NumPy calls. Never evaluate Markdown."""
import csv
import inspect
from pathlib import Path
import re
import sys

import numpy as np

TESTS = Path("examples/numpy_tests.blood")


def references():
    values = [-2., 1.]
    a = np.array([[4., 1.], [1., 3.]])
    b = np.array([[2., 3.], [4., 5.]])
    x, y = np.array(values), np.array([2., 5.])
    c, s = x[:, None], np.array(3.)
    m = np.array([True, False])
    n = np.array([[True, False], [True, True]])
    z = np.array([np.nan, np.inf, 1.])
    return [
        np.array(values),
        np.asarray(values),
        np.zeros((2, 3)),
        np.arange(1, 6, 2),
        np.ones((2, 3)),
        np.eye(3),
        np.linspace(0., 1., 5),
        np.zeros_like(a),
        np.full((2, 3), 7.),
        np.random.randn(2, 3),
        np.random.normal(size=(2, 3)),
        np.ascontiguousarray(a),
        np.copy(a),
        np.ones_like(a),
        np.full_like(a, 7.),
        np.atleast_1d(s),
        np.squeeze(c),
        np.size(a),
        np.reshape(a, (4,)),
        np.atleast_2d(x),
        np.ravel(a),
        np.shape(a),
        np.transpose(b),
        np.ndim(a),
        np.concatenate([a, b]),
        np.column_stack([x, y]),
        np.hstack([a, b]),
        np.vstack([a, b]),
        np.repeat(x, 2),
        np.stack([a, b]),
        np.tile(x, 2),
        np.append(a, b, axis=0),
        np.sqrt(a),
        np.log(a),
        np.abs(x),
        np.exp(a),
        np.ceil(a),
        np.round(a),
        np.floor(a),
        np.sign(x),
        np.hypot(a, b),
        np.clip(a, 2., 3.),
        np.maximum(a, b),
        np.sin(a),
        np.power(a, 3.),
        np.cos(a),
        np.deg2rad(a),
        np.minimum(a, b),
        np.log10(a),
        np.divide(a, b),
        np.square(a),
        np.unique(x),
        np.any(m),
        np.isnan(z),
        np.all(m),
        np.where(m, x, y),
        np.argsort(x),
        np.sort(x),
        np.bincount([1, 1, 2]),
        np.flatnonzero(n),
        np.isfinite(z),
        np.nonzero(n),
        np.argmax(a),
        np.searchsorted(y, 3.),
        np.argmin(a),
        np.sum(a),
        np.max(a),
        np.mean(a),
        np.diff(b),
        np.cumsum(b, axis=-1),
        np.min(a),
        np.average(a),
        np.std(a),
        np.median(a),
        np.cov(b, rowvar=False),
        np.var(a),
        np.percentile(a, 25),
        np.dot(a, b),
        np.linalg.inv(a),
        np.linalg.solve(a, x),
        np.linalg.pinv(a),
        np.diag(a),
        np.outer(x, y),
        np.linalg.matrix_rank(a),
        np.linalg.svd(a, compute_uv=False),
        np.linalg.cholesky(a),
        np.linalg.det(a),
        np.linalg.norm(x),
        np.allclose(a, b),
    ]


def operators():
    a = np.array([[4., 1.], [1., 3.]])
    b = np.array([[2., 3.], [4., 5.]])
    x, y = np.array([-2., 1.]), np.array([2., 5.])
    m = np.array([True, False])
    w = np.array([2., np.nan, 5.])
    n = np.array([[True, False], [True, True]])
    return {
        "np.nansum(w)": np.nansum(w),
        "np.nanmean(w)": np.nanmean(w),
        "np.nanmin(w)": np.nanmin(w),
        "np.nanmax(w)": np.nanmax(w),
        "np.nanvar(w)": np.nanvar(w),
        "np.nanstd(w)": np.nanstd(w),
        "np.nanmedian(w)": np.nanmedian(w),
        "np.nanquantile(w, 0.25)": np.nanquantile(w, 0.25),
        "np.prod(a)": np.prod(a),
        "np.prod(a, axis=0)": np.prod(a, axis=0),
        "np.any(n, axis=0)": np.any(n, axis=0),
        "np.all(n, axis=0)": np.all(n, axis=0),
        "np.count_nonzero(n, axis=0)": np.count_nonzero(n, axis=0),
        "np.random.permutation(a)": np.random.permutation(a),
        "np.random.choice(x, 5)": np.random.choice(x, 5),
        "np.random.choice(x, 5, p=y / y.sum())": np.random.choice(x, 5, p=y / y.sum()),
        "np.random.randint(0, 9, (2, 3))": np.random.randint(0, 9, (2, 3)),
        "np.random.exponential(2., (2, 3))": np.random.exponential(2., (2, 3)),
        "np.random.gamma(3., 2., (2, 3))": np.random.gamma(3., 2., (2, 3)),
        "np.random.poisson(4., (2, 3))": np.random.poisson(4., (2, 3)),
        "np.random.binomial(9, 0.5, (2, 3))": np.random.binomial(9, 0.5, (2, 3)),
        "np.fft.rfft(a).real": np.fft.rfft(a).real,
        "np.fft.irfft(np.fft.rfft(a), 2)": np.fft.irfft(np.fft.rfft(a), 2),
        "np.fft.fft(a + 1j * b).imag": np.fft.fft(a + 1j * b).imag,
        "np.fft.rfftfreq(8, 0.5)": np.fft.rfftfreq(8, 0.5),
        "np.roll(x, 3)": np.roll(x, 3),
        "np.split(a, 2)[1]": np.split(a, 2)[1],
        "a + b": a + b,
        "np.trace(a)": np.trace(a),
        "np.linalg.norm(a, 1, axis=0)": np.linalg.norm(a, 1, axis=0),
        "np.isin(x, y)": np.isin(x, y),
        "np.intersect1d(x, y)": np.intersect1d(x, y),
        "np.union1d(x, y)": np.union1d(x, y),
        "np.setdiff1d(x, y)": np.setdiff1d(x, y),
        "np.histogram(a, 3)[1]": np.histogram(a, 3)[1],
        "np.average(a, weights=b)": np.average(a, weights=b),
        "np.average(a, 0, y)": np.average(a, 0, y),
        "np.trapezoid(a, dx=0.5, axis=0)": np.trapezoid(a, dx=0.5, axis=0),
        "np.trapezoid(a, y, axis=0)": np.trapezoid(a, y, axis=0),
        "np.interp(y, x, x)": np.interp(y, x, x),
        "np.convolve(x, y)": np.convolve(x, y),
        "np.correlate(x, y)": np.correlate(x, y),
        "a * 2.": a * 2.,
        "a + 2.": a + 2.,
        "-a": -a,
        "a ** 2.": a ** 2.,
        "a @ b": a @ b,
        'np.einsum("ij,jk->ik", a, b)': np.einsum("ij,jk->ik", a, b),
        "a > 2.": a > 2.,
        "b.T": b.T,
        "a[1, 0]": a[1, 0],
        "a[1]": a[1],
        "a[:, 1]": a[:, 1],
        "x[::-1]": x[::-1],
        "grid[1:-1, 2:]": np.arange(12.).reshape(3, 4)[1:-1, 2:],
        "a[[1, 0]]": a[[1, 0]],
        "a[m]": a[m],
        "np.take_along_axis(a, np.argsort(a, axis=0), axis=0)": np.take_along_axis(a, np.argsort(a, axis=0), axis=0),
    }


# Include only the bindings needed by each recipe.
BINDINGS = {
    "t": "hematite.Tensor.from_vec<f64>([2, 2], [4.0, 1.0, 1.0, 3.0])?",
    "u": "hematite.Tensor.from_vec<f64>([2, 2], [2.0, 3.0, 4.0, 5.0])?",
    "p": "hematite.Tensor.from_vec<f64>([2], [-2.0, 1.0])?",
    "q": "hematite.Tensor.from_vec<f64>([2], [2.0, 5.0])?",
    "scalar": "hematite.Tensor.scalar<f64>(3.0)",
    "special": "hematite.Tensor.from_vec<f64>([3], [std.f64.NAN, std.f64.INFINITY, 1.0])?",
    "a": "t.view()", "b": "u.view()", "x": "p.view()", "y": "q.view()",
    "c": "p.expand_dims(1)?", "s": "scalar.view()", "z": "special.view()",
    "m": "hematite.Mask.from_vec([2], [true, false])?",
    "gaps": "hematite.Tensor.from_vec<f64>([3], [2.0, std.f64.NAN, 5.0])?", "w": "gaps.view()",
    "n": "hematite.Mask.from_vec([2, 2], [true, false, true, true])?",
    "grid": "hematite.Tensor.iota<f64>([3, 4])?",
    "values": "[-2.0f64, 1.0f64]",
    "rng": "std.rand.seeded(7)",
}
VIEWS = {"asarray", "diag", "atleast_1d", "atleast_2d", "squeeze", "reshape", "ravel", "transpose", "b.T", "a[1]", "a[:, 1]", "x[::-1]", "grid[1:-1, 2:]", "np.split(a, 2)[1]"}


def number(value):
    # Discard platform-dependent last digits from BLAS and libm.
    return repr(float(f"{value:.13g}"))


def assertions(name, expected):
    if name == "shape":
        return [f"assert got == {list(expected)}"]
    if isinstance(expected, tuple):
        return [f"assert got.len() == {len(expected)}",
                *(f"assert got[{i}].as_slice() == {x.tolist()}" for i, x in enumerate(expected))]
    if np.isscalar(expected):
        if isinstance(expected, np.floating):
            return [f"assert (got - {number(expected)}).abs() < 1.0e-11"]
        return [f"assert got == {str(expected).lower()}"]
    checks = [f"assert got.shape() == {list(expected.shape)}"]
    if name.startswith(("random.", "np.random.")):
        checks.append(f"assert got.is_finite().all() == {str(np.isfinite(expected).all()).lower()}")
    elif expected.dtype == bool or "count" in name or name in ("argsort", "flatnonzero"):
        checks.append(f"assert got.as_slice() == {str(expected.ravel().tolist()).lower()}")
    else:
        source = "got.to_tensor()" if name in VIEWS else "got"
        numbers = ", ".join(map(number, expected.flat))
        checks.append(f"close({source}.as_slice(), [{numbers}])")
    return checks


def recipe(name, call, expected):
    lines = [f"let got = {call}", *assertions(name, expected)]
    for key, value in reversed(BINDINGS.items()):
        if re.search(rf"(?<!\.)\b{key}\b", "\n".join(lines)):
            binding = "values: Vec<f64>" if key == "values" else key
            lines.insert(0, f"let {binding} = {value}")
    if name in ("dot", "a @ b") or "einsum" in name:
        lines = ["provide { blas.Ref } {", *["    " + line for line in lines], "}"]
    body = "\n".join("    " + line for line in lines)
    title = "einsum" if "einsum" in name else name
    return f'\ntest "numpy {title}" {{\n{body}\n}}\n'


def generate():
    with Path("validation/numpy_rank.csv").open() as source:
        ranks = {int(row["rank"]): row["function"] for row in csv.DictReader(source)}
    if set(ranks) != set(range(1, 101)):
        sys.exit("Expected ranks 1 to 100")
    # Match the exact Python expression in the table to its value above.
    labels = re.findall(r"^        (np\..*),$", inspect.getsource(references), re.M)
    results = dict(zip(labels, references(), strict=True))
    unranked = operators()
    output = """namespace examples.numpy_tests

// Generated by validation/numpy_recipes.py --write from docs/NUMPY.md and NumPy 2.6.0.
priv fn close(actual: [f64], expected: [f64]) {
    assert actual.len() == expected.len()
    for i in 0..actual.len() {
        assert (actual[i] - expected[i]).abs() < 1.0e-11
    }
}
"""
    for line in Path("docs/NUMPY.md").read_text().splitlines():
        if not re.match(r"^\| (\d+|–) ", line):
            continue
        _, rank, python, blood, note, _ = map(str.strip, line.split("|"))
        if rank == "–":
            key = python.strip("`")
            if key not in unranked:
                sys.exit(f"No reference for {python}")
            output += recipe(key, blood.strip("`"), unranked.pop(key))
            continue
        name = ranks.pop(int(rank))
        if not python.startswith(f"`np.{name}(") or not python.endswith(")`") or not note:
            sys.exit(f"Invalid row for {name}")
        if re.fullmatch(r"`[^`]+`", blood):
            output += recipe(name, blood[1:-1], results.pop(python[1:-1]))
        elif not re.fullmatch(r"Left out|\[(?:#\d+|Roadmap)\]\([^)]+\)", blood):
            sys.exit(f"Missing test or status for {name}")
    if ranks or results or unranked:
        sys.exit(f"Missing recipes for {ranks} {list(results)} {list(unranked)}")
    return output


if __name__ == "__main__":
    if np.__version__ != "2.6.0":
        sys.exit("Use NumPy 2.6.0")
    generated = generate()
    if sys.argv[1:] == ["--write"]:
        TESTS.write_text(generated)
    elif TESTS.read_text() != generated:
        sys.exit(f"{TESTS} differs from the table or NumPy. Run {__file__} --write and review the diff.")
