"""Check linear algebra by residuals and against NumPy, up to condition number 1e12."""

import io
import subprocess
from fractions import Fraction

import numpy as np

EPS = np.finfo(float).eps


def npy(x):
    out = io.BytesIO()
    np.save(out, x)
    return out.getvalue()


def probe(a, b):
    left = npy(a)
    raw = subprocess.run(["build/linear"], check=True, capture_output=True,
                         input=len(left).to_bytes(8, "little") + left + npy(b)).stdout
    out = []
    while raw:
        size = int.from_bytes(raw[:8], "little")
        out.append(np.load(io.BytesIO(raw[8:8 + size])))
        raw = raw[8 + size:]
    return out


def probe_many(kind, systems):
    files = [npy(x) for pair in systems for x in pair]
    raw = subprocess.run(["build/linear"], check=True, capture_output=True,
                         input=kind.to_bytes(8, "little") + b"".join(len(x).to_bytes(8, "little") + x for x in files)).stdout
    out, at = [], 0
    while at < len(raw):
        size = int.from_bytes(raw[at:at + 8], "little")
        out.append(np.load(io.BytesIO(raw[at + 8:at + 8 + size])))
        at += 8 + size
    return out


def matrix(rng, m, n, condition):
    k = min(m, n)
    u = np.linalg.qr(rng.standard_normal((m, k)))[0]
    v = np.linalg.qr(rng.standard_normal((n, k)))[0]
    return (u * np.geomspace(1, 1 / condition, k)) @ v.T


def turned(x):
    return np.swapaxes(x, -1, -2)


def check_stacks(rng, record):
    """Stacks against the same calls of NumPy. Shapes must be equal, also for empty stacks and matrices."""
    cases = 0
    # Leading axes of the matrices and of the right sides. None is a right side with one axis.
    leads = [((7,), (7,)), ((7,), ()), ((), (7,)), ((7,), None), ((2, 3), (2, 3)), ((2, 1), (3,)), ((3,), (2, 1)),
             ((2, 1, 3), (4, 1)), ((1,), (5,)), ((0,), (0,)), ((0,), ()), ((), (0,)), ((2, 0), None), ((1,), (0,))]
    for n in (0, 1, 2, 3, 4, 8, 15, 16, 20, 33):
        for lead, sides in leads:
            x = rng.standard_normal((*lead, n, n))
            a = x @ turned(x) / max(n, 1) + np.eye(n)
            b = rng.standard_normal(n if sides is None else (*sides, n, 2))
            if a.ndim == 2 and b.ndim < 3:
                continue
            q, r, u, s, vt, solved, inverse, low, values, vectors = probe(a, b)
            cond = max(1.0, float(np.max(np.linalg.cond(a), initial=1.0))) if n else 1.0
            size = max(n, 1)
            scale = size * cond
            for name, ours, theirs, unit in (
                    ("stacks: solve vs NumPy", solved, np.linalg.solve(a, b), scale),
                    ("stacks: inverse vs NumPy", inverse, np.linalg.inv(a), scale),
                    ("stacks: Cholesky vs NumPy", low, np.linalg.cholesky(a), scale),
                    ("stacks: eigenvalues vs NumPy", values, np.linalg.eigh(a)[0], scale)):
                assert ours.shape == theirs.shape, (name, a.shape, b.shape, ours.shape, theirs.shape)
                record(name, ours - theirs, unit)
            assert vectors.shape == a.shape
            record("stacks: eigenvectors", a @ vectors - vectors * values[..., None, :], scale)
            check_factors(a, q, r, u, s, vt, record, scale)
            cases += 1
    for m, n in ((2, 5), (5, 2), (3, 0), (40, 34), (34, 40)):
        for lead in ((6,), (2, 3), (0,), (2, 0, 1)):
            a = rng.standard_normal((*lead, m, n))
            check_factors(a, *probe(a, np.zeros(1)), record, 10 * max(m, n))
            cases += 1
    return cases


def check_scales(rng, record):
    """Scales from 2^-1000 to 2^1000. A power of two changes no digit, so the answer is known from the matrix before scaling.
    NumPy must agree where its own answer is finite. Answers outside the range of f64 are left out."""
    cases = 0

    def compare(name, ours, exact, power, theirs, unit):
        """`exact` times 2^power is the answer. Each part is compared at the size it had before scaling."""
        nonlocal cases
        size = np.frexp(exact)[1] + power
        if exact.size == 0 or size.max() > 1020 or size.min() < -1000:
            return
        cases += 1
        record(f"scales: {name}", np.ldexp(ours, -power) - exact, unit)
        if np.isfinite(theirs).all():
            record(f"scales: {name} vs NumPy", np.ldexp(ours, -power) - np.ldexp(theirs, -power), unit)

    def powers(*shape):
        """Anywhere in the range, or all near one end of it."""
        middle = rng.choice([-950, 0, 950, rng.integers(-950, 951)])
        return np.clip(middle + rng.integers(-1000, 1001, shape) // rng.choice([1, 20]), -1000, 1000)

    for n in (1, 2, 3, 8, 15, 16, 20, 33, 40):
        for _ in range(24):
            a = rng.standard_normal((n, n)) + 2 * np.sqrt(n) * np.eye(n)
            b = rng.standard_normal((n, rng.choice([1, 5])))
            # A power for each column of the matrix and one for the right side. Neither changes the order of the rows.
            left, right = powers(n), int(powers())
            big, side = np.ldexp(a, left), np.ldexp(b, right)
            ours = probe(big, side)
            x, inverse = np.linalg.solve(a, b), np.linalg.inv(a)
            unit = n * np.linalg.cond(a)
            with np.errstate(all="ignore"):
                compare("solve", ours[7], x, (right - left)[:, None], np.linalg.solve(big, side), unit)
                compare("inverse", ours[10], inverse, -left[:, None], np.linalg.inv(big), unit)
                # NumPy takes the exponential of a sum of logarithms, whose error grows with the sum.
                det = np.linalg.det(a)
                compare("determinant", ours[11] / det, np.ones(()), int(left.sum() + np.frexp(det)[1]) - np.frexp(det)[1],
                        np.full((), np.nan), unit)
                # One power for the whole matrix, because others change the problem of least squares.
                m, scale = n + int(rng.integers(0, 9)), int(powers())
                tall = rng.standard_normal((m, n)) + 2 * np.sqrt(n) * np.eye(m, n)
                side = rng.standard_normal((m, 2))
                big, wide = np.ldexp(tall, scale), np.ldexp(side, right)
                ours = probe(big, wide)
                unit = m * np.linalg.cond(tall)
                compare("least squares", ours[0], np.linalg.lstsq(tall, side, rcond=None)[0], right - scale,
                        np.linalg.lstsq(big, wide, rcond=None)[0], unit)
                compare("singular values", ours[1], np.linalg.svd(tall, compute_uv=False), scale, np.linalg.svd(big, compute_uv=False), unit)
                # A stack with its own power for each matrix. Even ones, so that the Cholesky factor has a power of two as well.
                scale = powers(3) // 2 * 2
                s = np.stack([tall.T @ tall / m + np.eye(n)] * 3)
                both = scale[:, None, None]
                ours = probe(np.ldexp(s, both), np.ldexp(np.stack([b] * 3), right))
                big = np.ldexp(s, both)
                unit = n * np.linalg.cond(s[0]) * np.abs(s[0]).max()
                solved = np.linalg.solve(s[0], b)
                for i, k in enumerate(map(int, scale)):
                    compare("stacked solve", ours[5][i], solved, right - k, np.linalg.solve(big[i], np.ldexp(b, right)), unit)
                    compare("stacked inverse", ours[6][i], np.linalg.inv(s[0]), -k, np.linalg.inv(big[i]), unit)
                    compare("Cholesky", ours[7][i], np.linalg.cholesky(s[0]), k // 2, np.linalg.cholesky(big[i]), unit)
                    compare("eigenvalues", ours[8][i], np.linalg.eigvalsh(s[0]), k, np.linalg.eigvalsh(big[i]), unit)
    return cases


def exact_inverse(a):
    """The determinant and the inverse in fractions. The inverse is None for a singular matrix."""
    n = len(a)
    rows = [[Fraction(float(v)) for v in row] + [Fraction(int(i == j)) for j in range(n)] for i, row in enumerate(a)]
    det = Fraction(1)
    for j in range(n):
        best = max(range(j, n), key=lambda i: abs(rows[i][j]))
        if rows[best][j] == 0:
            return Fraction(0), None
        if best != j:
            rows[j], rows[best] = rows[best], rows[j]
            det = -det
        pivot = rows[j][j]
        det *= pivot
        rows[j] = [v / pivot for v in rows[j]]
        for i in range(n):
            by = rows[i][j]
            if i != j and by:
                rows[i] = [v - by * w for v, w in zip(rows[i], rows[j])]
    return det, [row[n:] for row in rows]


def nearly_singular(rows):
    """Whether f64 cannot tell the matrix from a singular one, also after its rows and columns get equal sizes."""
    for _ in range(12):
        rows = [[v / max(map(abs, row)) for v in row] for row in rows]
        rows = [list(row) for row in zip(*rows)]
    return np.linalg.cond(np.array([[float(v) for v in row] for row in rows])) > 1e15


TOP = Fraction(2) ** 1024
LOW = Fraction(2) ** -1074


def mixed_matrix(rng, n):
    """Values near the largest f64 beside values of any other size."""
    a = rng.uniform(0.5, 1, (n, n)) * rng.choice([-1, 1], (n, n))
    way = rng.integers(6)
    if way == 0:
        # A power for each row and column.
        power = rng.integers(-1000, 1001, n)[:, None] // 2 + rng.integers(-1000, 1001, n) // 2
    elif way == 1:
        power = np.where(rng.random((n, n)) < 0.7, 1024, rng.integers(-1060, 1025, (n, n)))
    elif way == 2:
        power = np.where(rng.random((n, n)) < 0.3, 1024, rng.integers(-300, 300, (n, n)))
    elif way == 5:
        # A large block beside a diagonal of small values, and a few more values of any of these sizes.
        sizes = rng.choice([1023, 1000, 965, 955, 0, -465, -930], 2)
        edge = np.arange(n) < rng.integers(1, n + 1)
        power = np.where(edge[:, None] & edge, sizes[0], np.where(np.eye(n) + (rng.random((n, n)) < 0.2) > 0, rng.choice([*sizes, 0], (n, n)), -3000))
    else:
        # Blocks on the diagonal, each of its own size.
        block = np.arange(n) // 2
        power = np.where(block[:, None] == block, rng.choice([1024, 1023, 0, -600, -1000], n)[block], -3000)
    a = np.ldexp(a, np.minimum(power, 1024))
    if way == 4:
        a[rng.random((n, n)) < 0.3] = 0
    return np.ascontiguousarray(a[rng.permutation(n)][:, rng.permutation(n)])


def check_mixed(rng, record):
    """No answer may be wrong because elimination overflowed. A finite answer must solve a system close to the given one, in exact
    arithmetic. An infinity or NaN needs an exact answer out of range, and a refusal a matrix that is singular in f64. Counts the
    refusals and wrong answers of such matrices."""
    systems, refused, wrong, cases = [], 0, 0, 0
    for _ in range(1500):
        n = int(rng.integers(1, 7))
        # Sides up to 2^1024, and some with very small values beside large ones.
        power = rng.choice([1024, 0, -900]) if rng.random() < 0.7 else rng.integers(-1060, 1025, (n, 2))
        systems.append((mixed_matrix(rng, n), np.ldexp(rng.uniform(0.5, 1, (n, 2)) * rng.choice([-1, 1], (n, 2)), power)))
    out = probe_many(0, systems)
    assert len(out) == 4 * len(systems)
    near = Fraction(EPS)
    for (a, b), solved, inverse, least, det in zip(systems, out[::4], out[1::4], out[2::4], out[3::4]):
        n = len(a)
        size, exact = exact_inverse(a)
        rows = [[Fraction(float(v)) for v in row] for row in a]
        largest = max(abs(v) for row in rows for v in row)

        def column(name, x, side):
            """One column of an answer."""
            nonlocal cases, wrong
            cases += 1
            side = [Fraction(float(v)) for v in side]
            if not np.isfinite(x).all():
                if name == "least squares" and (not exact or largest * max(sum(map(abs, row)) for row in exact) * near > Fraction(1, 10 ** 6)):
                    # It may count small singular values as zero, so the exact answer of the system says nothing.
                    return
                assert exact, (name, a, x)
                if nearly_singular(rows):
                    return
                true = [sum(v * w for v, w in zip(row, side)) for row in exact]
                # Rounding may decide close to the end, or when the matrix is nearly singular also after its rows and columns get equal sizes.
                tall = [max(map(abs, row)) for row in rows]
                wide = [max(abs(row[j]) / t for row, t in zip(rows, tall)) for j in range(n)]
                unit = max(w * abs(v) for w, v in zip(wide, true)) + max(abs(v) / t for v, t in zip(side, tall))
                assert max(abs(v) + 100 * n * near * unit * sum(abs(w) * t for w, t in zip(row, tall))
                           for v, row in zip(true, exact)) >= TOP, (name, a, side, x)
                return
            x = [Fraction(float(v)) for v in x]
            left = [sum(v * w for v, w in zip(row, x)) - s for row, s in zip(rows, side)]
            # Subnormal answers are rounded by more.
            unit = largest * (sum(map(abs, x)) + n * LOW / near) + max(map(abs, side))
            if name == "least squares":
                left = [sum(rows[i][j] * left[i] for i in range(n)) for j in range(n)]
                unit *= largest
            error = float(max(map(abs, left)) / unit) if unit else 0.0
            if name != "least squares" and error > 10 * EPS * n and nearly_singular(rows):
                wrong += 1
                return
            record(f"mixed sizes: {name}", np.array([error]), n)

        for name, x, sides in (("solve", solved, b), ("inverse", inverse, np.eye(n)), ("least squares", least, b)):
            if x.size == 0:
                refused += exact is not None
                assert exact is None or nearly_singular(rows), (name, a)
                continue
            for c in range(x.shape[1]):
                column(name, x[:, c], sides[:, c])
        cases += 1
        if det.size == 0:
            raise AssertionError(a)
        elif exact is None:
            # Rounding can leave a small pivot where the exact one is zero.
            assert np.isfinite(det)
        else:
            # Only where rounding of the matrix itself does not decide the result.
            bound = largest * max(sum(abs(v) for v in row) for row in exact)
            if bound * near < Fraction(1, 10 ** 6):
                if np.isfinite(det):
                    error = abs(Fraction(float(det)) - size) / max(abs(size), LOW / near)
                    record("mixed sizes: determinant", np.array([float(error / bound)]), n)
                else:
                    assert abs(size) * (1 + near * 100 * bound) >= TOP, (a, det)
    print(f"  mixed sizes: {cases} answers, nearly singular ones: {refused} refused and {wrong} wrong")
    return cases


def check_triangles(rng, record):
    """Triangles with NaN in the other half. Random ones have condition numbers that grow fast with their size, so only their residual is checked."""
    systems = []
    for n in range(1, 201):
        for well in (True, False) if n <= 60 else (True,):
            a = np.tril(rng.standard_normal((n, n)))
            if well:
                a = a / n + np.diag(np.copysign(1, np.diag(a)))
            a[np.triu_indices(n, 1)] = np.nan
            columns = int(rng.integers(0, 10))
            systems.append((well, a, rng.standard_normal((n, columns) if columns else n)))
    out = probe_many(1, [(a, b) for _, a, b in systems])
    assert len(out) == 4 * len(systems)
    for i, (well, a, b) in enumerate(systems):
        for k, (half, kind) in enumerate(((a, np.float64), (a, np.float32), (a.T, np.float64), (a.T, np.float32))):
            x, t, side = out[4 * i + k], np.nan_to_num(half).astype(kind).astype(float), b.astype(kind).astype(float)
            name = f"triangles: f{8 * kind().itemsize} "
            assert x.shape == b.shape and np.isfinite(x).all(), (name, a.shape)
            unit = len(a) * np.finfo(kind).eps / EPS
            record(name + "residual", t @ x - side, unit * np.abs(t).sum(1).max() * np.abs(x).max())
            if well:
                record(name + "vs NumPy", x - np.linalg.solve(t, side), unit * np.linalg.cond(t) * np.abs(x).max())
    return len(out)


def check_factors(a, q, r, u, s, vt, record, scale):
    eye = np.eye(min(a.shape[-2:]))
    assert (q.shape, r.shape) == tuple(x.shape for x in np.linalg.qr(a))
    if a.shape[-1]:
        theirs = np.linalg.svd(a, full_matrices=False)
        assert (u.shape, s.shape, vt.shape) == tuple(x.shape for x in theirs)
        record("stacks: singular values vs NumPy", s - theirs[1], scale)
    record("stacks: QR rebuilds", q @ r - a, scale)
    record("stacks: Q orthonormal", turned(q) @ q - eye, scale)
    record("stacks: SVD rebuilds", (u * s[..., None, :]) @ vt - a, scale)
    record("stacks: U orthonormal", turned(u) @ u - eye, scale)
    record("stacks: V orthonormal", vt @ turned(vt) - eye, scale)


def main():
    rng = np.random.default_rng(20261230)
    worst = {}

    # Errors are in units of machine precision times the longer side,
    # and times the condition number where the problem itself amplifies them.
    def record(name, error, scale):
        assert not np.isnan(error).any(), name
        worst[name] = max(worst.get(name, 0.0), float(np.max(np.abs(error), initial=0.0)) / (EPS * scale))

    cases = 0
    for condition in (1.0, 1e3, 1e8, 1e12):
        for m, n in ((1, 1), (2, 2), (5, 5), (33, 33), (70, 70), (130, 130), (9, 4), (120, 35), (4, 9), (35, 120)):
            a = matrix(rng, m, n, condition)
            truth = rng.standard_normal((n, 2))
            b = a @ truth
            out = probe(a, b)
            size, cond = max(m, n), np.linalg.cond(a)
            x, sv, q, r, u, s, vt = out[:7]
            eye = np.eye(min(m, n))
            reference = np.linalg.lstsq(a, b, rcond=None)[0]
            record("least squares vs NumPy", x - reference, size * cond * np.abs(reference).max())
            record("singular values vs NumPy", s - np.linalg.svd(a, compute_uv=False), size)
            assert np.array_equal(s, sv)
            record("QR rebuilds", q @ r - a, size)
            record("Q orthonormal", q.T @ q - eye, size)
            record("SVD rebuilds", (u * s) @ vt - a, size)
            record("U orthonormal", u.T @ u - eye, size)
            record("V orthonormal", vt @ vt.T - eye, size)
            if m == n:
                solved = out[7]
                record("solve residual", a @ solved - b, size * max(1.0, np.abs(solved).max()))
                sym = a + a.T
                values, vectors = probe(sym, b)[8:10]
                record("eigenvalues vs NumPy", values - np.linalg.eigvalsh(sym), size * 2)
                record("eigenvectors", sym @ vectors - vectors * values, size * 2)
            cases += 1
    stacks = check_stacks(rng, record)
    scales = check_scales(rng, record)
    mixed = check_mixed(rng, record)
    triangles = check_triangles(rng, record)
    for name, value in worst.items():
        print(f"  {name}: {value:.2g}")
    print(f"linear algebra: {cases} matrices, {stacks} stacks, {scales} answers at other scales, {mixed} of mixed sizes and {triangles} of triangles, worst error {max(worst.values()):.2g} units, limit 10")
    assert max(worst.values()) <= 10


if __name__ == "__main__":
    main()
