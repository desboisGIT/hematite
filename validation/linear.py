"""Check linear algebra by residuals and against NumPy, up to condition number 1e12."""

import io
import subprocess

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
                solved, _, _ = out[7:]
                record("solve residual", a @ solved - b, size * max(1.0, np.abs(solved).max()))
                sym = a + a.T
                _, values, vectors = probe(sym, b)[7:]
                record("eigenvalues vs NumPy", values - np.linalg.eigvalsh(sym), size * 2)
                record("eigenvectors", sym @ vectors - vectors * values, size * 2)
            cases += 1
    stacks = check_stacks(rng, record)
    for name, value in worst.items():
        print(f"  {name}: {value:.2g}")
    print(f"linear algebra: {cases} matrices and {stacks} stacks, worst error {max(worst.values()):.2g} units, limit 10")
    assert max(worst.values()) <= 10


if __name__ == "__main__":
    main()
