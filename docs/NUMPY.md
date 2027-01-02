# From NumPy to Hematite

Find a function by name or jump to [operators and indexing](#operators-and-indexing), [creation](#create-arrays), [shapes](#inspect-and-reshape),
[joins](#join-and-repeat), [math](#math-on-each-element), [masks](#masks-positions-and-ordering),
[statistics](#summaries-and-statistics), [Fourier transforms](#fourier-transforms) or [linear algebra](#products-and-linear-algebra).

Each recipe covers the case shown. See the [API](API.md) for other axes and errors.
Arrays hold f32 or f64. These examples use f64. A view borrows its data and cannot write it.
A tensor owns its data. For tensors `t` and `u`, write `t.add(u.view())?`.
Use `t.view().reshape([4])?` for a borrowed view. `t.reshape([4])?` changes the tensor itself. The `?` passes a Blood error to the caller.

- `a` and `b` are views of matrices `t` and `u`. The tests use `[[4, 1], [1, 3]]` and `[[2, 3], [4, 5]]`.
- `x` and `y` are views of vectors `p` and `q`, with values `[-2, 1]` and `[2, 5]`. The flat buffer `values` holds the same numbers as `x`.
- `grid` is the matrix `np.arange(12.).reshape(3, 4)`.
- `s` is a scalar view, `c` a column view, `z` a view with nonfinite values and `m` a boolean mask.
  The tests supply a local random stream `rng` and the reference BLAS provider.

An issue number links to planned work.
**Left out** means the operation does not fit Blood or the array model, or that existing calls cover it.

## Operators and indexing

The ranks below count calls of the 100 most used functions, so these have none. Blood has no operators for arrays.

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| – | `a + b` | `a.add(b)?` | Also `sub`, `mul` and `div`. Shapes broadcast. |
| – | `a * 2.` | `a.scale(2.0)?` | A plain number. |
| – | `a + 2.` | `a.shift(2.0)?` | A plain number. |
| – | `-a` | `a.scale(-1.0)?` | A NaN can keep its sign. |
| – | `a ** 2.` | `a.pow(2.0)` | One scalar exponent for the array. |
| – | `a @ b` | `a.matmul(b)?` | Requires a BLAS provider. |
| – | `np.einsum("ij,jk->ik", a, b)` | `hematite.einsum("ij,jk->ik", [t.view(), u.view()])?` | One or two inputs. Always write `->`. No `...`. Requires a BLAS provider. |
| – | `a > 2.` | `a.compare(.Gt, hematite.Tensor.scalar<f64>(2.0).view())?` | Returns a Mask. Also `.Lt`, `.Ge`, `.Le`, `.Eq` and `.Ne`. |
| – | `b.T` | `b.transpose()?` | Swaps the last two axes. Borrows. |
| – | `a[1, 0]` | `a.get([1, 0])?` | One number. Negative positions count from the end. |
| – | `a[1]` | `a.select(0, 1)?` | A view without that axis. |
| – | `a[:, 1]` | `a.select(1, 1)?` | A view without that axis. |
| – | `x[::-1]` | `x.slice(0, hematite.Slice { step: -1 })?` | One axis for each call. Set `start` and `stop` with `.Some(1)`. Borrows. |
| – | `grid[1:-1, 2:]` | `grid.slices([hematite.Slice { start: .Some(1), stop: .Some(-1) }, hematite.Slice { start: .Some(2) }])?` | One `Slice` for each axis, from the first. Later axes stay whole. Borrows. |
| – | `a[[1, 0]]` | `a.take(0, [1, 0])?` | Copies the rows. |
| – | `a[m]` | `a.keep(0, m)?` | A mask of rows. Copies. |

To update an array in place, as `t += b` does, call `t.apply(.Add, b)?` on the tensor.

## Create arrays

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| 1 | `np.array(values)` | `hematite.Tensor.from_vec<f64>([2], move values)?` | Moves a flat vector. Give the shape and element type. |
| 3 | `np.asarray(values)` | `hematite.View.from_slice<f64>([2], values)?` | Borrows the buffer. Keep it alive. No dtype conversion. |
| 4 | `np.zeros((2, 3))` | `hematite.Tensor.zeros<f64>([2, 3])?` | Dense C order. |
| 6 | `np.arange(1, 6, 2)` | `hematite.Tensor.arange<f64>(1, 6, 2)?` | Integer arguments, floating result. Stop excluded. |
| 11 | `np.ones((2, 3))` | `hematite.Tensor.ones<f64>([2, 3])?` | Dense C order. |
| 12 | `np.empty((2, 3))` | Left out | New tensors always have initialized values. |
| 15 | `np.eye(3)` | `hematite.Tensor.eye<f64>(3)?` | Square identity only. |
| 18 | `np.linspace(0., 1., 5)` | `hematite.Tensor.linspace<f64>(0.0, 1.0, 5)?` | Includes the endpoint. Nonfinite bounds give an error. |
| 34 | `np.zeros_like(a)` | `a.zeros_like()` | Keeps shape and type. Always dense. |
| 41 | `np.full((2, 3), 7.)` | `hematite.Tensor.full<f64>([2, 3], 7.0)?` | Specify the type even for an integer fill. |
| 46 | `np.asanyarray(a)` | Left out | Blood has no ndarray subclass to preserve. |
| 57 | `np.random.randn(2, 3)` | `hematite.Tensor.normal<f64>([2, 3], mut rng)?` | Pass a shape and a local stream. Samples differ. |
| 58 | `np.random.normal(size=(2, 3))` | `hematite.Tensor.normal<f64>([2, 3], mut rng)?` | Standard normal only. Samples differ. |
| 59 | `np.empty_like(a)` | Left out | Use an initialized buffer for output reuse. |
| 64 | `np.ascontiguousarray(a)` | `a.to_tensor()` | Always copies. A scalar stays rank zero. |
| 68 | `np.copy(a)` | `a.to_tensor()` | Independent copy in logical C order. |
| 72 | `np.ones_like(a)` | `a.ones_like()` | Keeps shape and type. Always dense. |
| – | `np.random.permutation(a)` | `a.take(0, hematite.permutation(2, mut rng)?)?` | Rows in random order. `permutation` alone gives the positions. |
| – | `np.random.choice(x, 5)` | `x.take(0, hematite.choice(2, 5, .Allow, mut rng)?)?` | `.Never` for `replace=False`. |
| – | `np.random.choice(x, 5, p=y / y.sum())` | `x.take(0, hematite.weighted_choice(y, 5, .Allow, mut rng)?)?` | Weights need not add up to 1. |
| – | `np.random.randint(0, 9, (2, 3))` | `hematite.Tensor.integers<f64>([2, 3], 0, 9, mut rng)?` | Stored as f64 or f32. |
| – | `np.random.exponential(2., (2, 3))` | `hematite.Tensor.exponential<f64>([2, 3], 2.0, mut rng)?` | One scale for the array. |
| – | `np.random.gamma(3., 2., (2, 3))` | `hematite.Tensor.gamma<f64>([2, 3], 3.0, 2.0, mut rng)?` | One shape parameter and scale for the array. |
| – | `np.random.poisson(4., (2, 3))` | `hematite.Tensor.poisson<f64>([2, 3], 4.0, mut rng)?` | One mean for the array. |
| – | `np.random.binomial(9, 0.5, (2, 3))` | `hematite.Tensor.binomial<f64>([2, 3], 9, 0.5, mut rng)?` | One setting for the array. |
| 85 | `np.random.seed(7)` | Left out | Blood uses local random streams. No global seed. |
| 93 | `np.full_like(a, 7.)` | `a.full_like(7.0)` | Keeps the input type. Always dense. |

## Inspect and reshape

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| 24 | `np.atleast_1d(s)` | `s.expand_dims(0)?` | For a scalar only. Leave higher ranks alone. |
| 26 | `np.squeeze(c)` | `c.squeeze()` | Drops all singleton axes. Read-only view. |
| 40 | `np.size(a)` | `a.len()` | Total element count as u64. |
| 47 | `np.reshape(a, (4,))` | `a.reshape([4])?` | Borrows contiguous data. No inferred dimension or implicit copy. |
| 48 | `np.isscalar(s)` | Left out | Blood distinguishes a number from a tensor by type. |
| 51 | `np.iterable(a)` | Left out | Iteration depends on the Blood type. |
| 54 | `np.atleast_2d(x)` | `x.expand_dims(0)?` | For a vector. Borrows it as one row. |
| 60 | `np.issubdtype(a.dtype, float)` | Left out | The element type is a compile-time parameter. |
| 61 | `np.ravel(a)` | `a.reshape([a.len()])?` | Contiguous view only. NumPy can copy. |
| 62 | `np.shape(a)` | `a.shape()` | Borrows a slice of u64 extents. |
| 67 | `np.transpose(b)` | `b.transpose()?` | Swaps the last two axes. NumPy reverses all axes by default. |
| 94 | `np.ndim(a)` | `a.rank()` | Number of axes as u64. |

## Join and repeat

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| 13 | `np.concatenate([a, b])` | `hematite.concatenate([t.view(), u.view()])?` | Copies along axis 0 by default. Use fresh views. |
| 14 | `np.column_stack([x, y])` | `hematite.stack([p.view(), q.view()], 1)?` | For vectors. Matrices need concatenation along axis 1. |
| 30 | `np.hstack([a, b])` | `hematite.concatenate([t.view(), u.view()], 1)?` | For matrices. Vectors join on axis 0. |
| 33 | `np.vstack([a, b])` | `hematite.concatenate([t.view(), u.view()], 0)?` | For matrices. Stack vectors on a new axis. |
| 53 | `np.repeat(x, 2)` | `x.repeat(0, 2)?` | Always takes an axis. One count for every position. Copies. |
| 65 | `np.stack([a, b])` | `hematite.stack([t.view(), u.view()])?` | Copies equal shapes along a new axis. Default is 0. |
| 77 | `np.tile(x, 2)` | `x.tile([2])?` | One count per axis, lined up with the last axes. Copies. |
| 78 | `np.append(a, b, axis=0)` | `hematite.concatenate([t.view(), u.view()], 0)?` | Copies. NumPy flattens if you omit the axis. |
| 80 | `np.meshgrid(x, y)` | [#110](https://github.com/desboisGIT/hematite/issues/110) | No coordinate grid builder. |
| 81 | `np.ix_([0, 1], [1])` | Left out | Call `take` once for each axis. |
| 91 | `np.pad(a, 1)` | [#109](https://github.com/desboisGIT/hematite/issues/109) | No general border padding. |
| – | `np.roll(x, 3)` | `x.roll(0, 3)?` | Always takes one axis. Copies. |
| – | `np.split(a, 2)[1]` | `a.split(0, 2)?[1]` | Equal parts only. Borrows. For other cuts, use `slice`. |

## Math on each element

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| 5 | `np.sqrt(a)` | `a.sqrt()` | Negative inputs give NaN without a warning. |
| 7 | `np.log(a)` | `a.log()` | Natural log. Zero gives negative infinity without a warning. |
| 9 | `np.abs(x)` | `x.abs()` | Real values only. Negative zero becomes positive zero. |
| 10 | `np.exp(a)` | `a.exp()` | Overflow gives positive infinity without a warning. |
| 23 | `np.clip(a, 2., 3.)` | `a.clip(2.0, 3.0)?` | Keeps NaNs. Reversed or NaN bounds give an error. |
| 35 | `np.maximum(a, b)` | `a.maximum(b)?` | Propagates NaN. Prefers +0 over -0. |
| 39 | `np.sin(a)` | `a.sin()` | Radians. |
| 42 | `np.power(a, 3.)` | `a.pow(3.0)` | One scalar exponent for the array. |
| 50 | `np.cos(a)` | `a.cos()` | Radians. |
| 56 | `np.ceil(a)` | `a.ceil()` | Rounds toward positive infinity. |
| 73 | `np.round(a)` | `a.round()` | Halfway values round to even. |
| 74 | `np.floor(a)` | `a.floor()` | Rounds toward negative infinity. |
| 76 | `np.sign(x)` | `x.sign()` | Returns -1, 0 or 1; NaN stays NaN. |
| 79 | `np.deg2rad(a)` | `a.scale(std.f64.PI / 180.0)?` | Scale degrees by a scalar. Rounding can differ. |
| 84 | `np.minimum(a, b)` | `a.minimum(b)?` | Propagates NaN. Prefers -0 over +0. |
| 89 | `np.log10(a)` | `a.log().scale(1.0 / 10.0f64.ln())?` | Two passes. Rounding can differ. |
| 90 | `np.hypot(a, b)` | `a.hypot(b)?` | Shapes broadcast. Uses scaled computation to avoid intermediate overflow. |
| 97 | `np.divide(a, b)` | `a.div(b)?` | Same element type. Division by zero gives infinity or NaN without a warning. |
| 99 | `np.square(a)` | `a.mul(a)?` | Multiplies in the input type. |

## Masks, positions and ordering

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| 16 | `np.unique(x)` | `x.unique()` | Sorted. One NaN, at the end. Both zeros give +0. For counts, `x.unique_counts()`. |
| – | `np.isin(x, y)` | `x.isin(y)` | Returns a Mask. NaN is never found. |
| – | `np.intersect1d(x, y)` | `x.intersect1d(y)` | Sorted. Never holds NaN. |
| – | `np.union1d(x, y)` | `x.union1d(y)` | Sorted. At most one NaN. |
| – | `np.setdiff1d(x, y)` | `x.setdiff1d(y)` | Sorted. Keeps a NaN of `x`. |
| 17 | `np.any(m)` | `m.any()` | Whole mask. False when empty. |
| – | `np.any(n, axis=0)` | `n.any_axis(0)?` | Returns a Mask. False for an empty group. |
| – | `np.all(n, axis=0)` | `n.all_axis(0)?` | Returns a Mask. True for an empty group. |
| – | `np.count_nonzero(n, axis=0)` | `n.count_true_axis(0)?` | Masks only. Returns `Indices`, whole numbers. |
| 22 | `np.isnan(z)` | `z.is_nan()` | Returns a Mask. |
| 25 | `np.all(m)` | `m.all()` | Whole mask. True when empty. |
| 31 | `np.where(m, x, y)` | `m.where(x, y)?` | Three inputs only. All broadcast. |
| 32 | `np.argsort(x)` | `x.argsort()?` | Always stable. NaN last. Returns `Indices`, whole numbers. |
| – | `np.take_along_axis(a, np.argsort(a, axis=0), axis=0)` | `a.take_along(0, a.argsort(0)?)?` | Takes `Indices`, as `argmax_axis` with `.Keep` also returns. NumPy broadcasts here. Hematite wants matching shapes. |
| 37 | `np.sort(x)` | `x.sort()?` | Sorted copy along an axis, the last by default. NaN last. |
| 38 | `np.bincount([1, 1, 2])` | `hematite.bincount([1, 1, 2])?` | Returns `Indices`, whole numbers. No weights. For `minlength`, pass `.Some(classes)`. A larger label then gives an error. |
| 43 | `np.flatnonzero(n)` | `n.flatnonzero()` | Masks only. For numbers, `x.compare(.Ne, zero)?` comes first, and NaN counts as nonzero as in NumPy. Returns `Indices`, whole numbers. |
| 44 | `np.isfinite(z)` | `z.is_finite()` | Mask excludes NaN and both infinities. |
| 52 | `np.nonzero(n)` | `n.nonzero()` | Masks only. For numbers, `a.compare(.Ne, zero)?` comes first. A list with one `Indices` for each axis. Without axes the list is empty, where NumPy gives an error. |
| 63 | `np.argmax(a)` | `a.argmax()?` | Flat u64 index. First tie or first NaN wins. |
| 66 | `np.searchsorted(y, 3.)` | `y.searchsorted(s)?.get([])?` | Returns `Indices` in the shape of `s`. Pass `.Right` for the other side of equal values. NaN last. No `sorter`. |
| 70 | `np.allclose(a, b)` | `a.allclose(b)?` | Broadcasts inputs and compares with relative and absolute tolerances. `rtol` is relative to `b`. |
| 86 | `np.argmin(a)` | `a.argmin()?` | Flat u64 index. Empty input gives an error. |

## Summaries and statistics

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| 8 | `np.sum(a)` | `a.sum()` | Compensated in f64. f32 adds in f64. Empty sum is +0. |
| – | `np.prod(a)` | `a.product()` | In logical order, in f64. Only the result can overflow or underflow. Empty product is 1. |
| – | `np.prod(a, axis=0)` | `a.product_axis(0)?` | As `product`. |
| 20 | `np.max(a)` | `a.reduce(.Max)?` | NaN propagates. Prefers +0. Empty input gives an error. |
| 21 | `np.mean(a)` | `a.reduce(.Mean)?` | As `sum`. Empty input gives an error instead of a warning and NaN. |
| – | `np.histogram(a, 3)[1]` | `a.histogram(3)?.edges` | `.counts` holds the counts. With your own edges, `histogram_edges`. |
| 27 | `np.diff(b)` | `b.diff()?` | First differences along the last axis. |
| 29 | `np.cumsum(b, axis=-1)` | `b.cumsum()?` | Compensated. NumPy flattens by default. |
| 36 | `np.min(a)` | `a.reduce(.Min)?` | NaN propagates. Prefers -0. Empty input gives an error. |
| 71 | `np.average(a)` | `a.reduce(.Mean)?` | Without weights. Reduces all axes. |
| – | `np.average(a, weights=b)` | `a.average(b)?` | The weights have the shape of the values. Weights that add up to zero give an error. |
| – | `np.average(a, 0, y)` | `a.average_axis(0, y)?` | One weight for each place along the axis, or one for each value. |
| – | `np.trapezoid(a, dx=0.5, axis=0)` | `a.trapezoid_axis(0, 0.5)?` | The axis comes first and has no default. |
| – | `np.trapezoid(a, y, axis=0)` | `a.trapezoid_axis_at(0, y)?` | One position for each place along the axis, or one for each value. |
| – | `np.interp(y, x, x)` | `y.interp(x, x)?` | Positions that do not increase strictly give an error. There is no `left`, `right` or `period`. |
| – | `np.convolve(x, y)` | `x.convolve(y)?` | Vectors only. Pass `.Same` or `.Valid` for the other modes. |
| – | `np.correlate(x, y)` | `x.correlate(y)?` | Vectors only. `.Valid` by default, as in NumPy. |
| 75 | `np.std(a)` | `a.stddev()?` | Divides by n. Pass 1 for n minus one. Invalid divisor gives an error. |
| 83 | `np.median(a)` | `a.median()?` | Whole array. Use `quantile_axis(axis, 0.5)` for one axis. NaN propagates. Empty input gives an error. |
| 87 | `np.cov(b, rowvar=False)` | `b.covariance()?` | Variables are columns. NumPy defaults to rows. Both divide by n minus one. |
| 92 | `np.var(a)` | `a.variance()?` | Divides by n. Pass 1 for n minus one. NaNs propagate. |
| – | `np.nansum(w)` | `w.nan_sum()` | Only NaN gives +0. For one axis, `nan_reduce_axis(axis, .Sum)`. |
| – | `np.nanmean(w)` | `w.nan_reduce(.Mean)?` | Only NaN gives NaN, without a warning. Empty input gives an error. |
| – | `np.nanmin(w)` | `w.nan_reduce(.Min)?` | As `nanmean`. Prefers -0. |
| – | `np.nanmax(w)` | `w.nan_reduce(.Max)?` | As `nanmean`. Prefers +0. |
| – | `np.nanvar(w)` | `w.nan_variance()?` | Divides by the count of numbers. Pass 1 for one less. For one axis, `nan_variance_axis`. |
| – | `np.nanstd(w)` | `w.nan_stddev()?` | As `nanvar`. For one axis, `nan_stddev_axis`. |
| – | `np.nanmedian(w)` | `w.nan_median()?` | Only NaN gives NaN, without a warning. Empty input gives an error. For one axis, `nan_quantile_axis(axis, 0.5)`. |
| – | `np.nanquantile(w, 0.25)` | `w.nan_quantile(0.25)?` | As `nanmedian`. The default linear method only. For one axis, `nan_quantile_axis`. |
| 96 | `np.percentile(a, 25)` | `a.quantile(0.25)?` | Fractions from 0 to 1, as `np.quantile`. The default linear method only. |

## Fourier transforms

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| – | `np.fft.rfft(a).real` | `a.rfft()?.re` | Two arrays, `.re` and `.im`, because Blood has no complex numbers. The axis is the last by default. |
| – | `np.fft.irfft(np.fft.rfft(a), 2)` | `a.rfft()?.irfft(2)?` | Always give the length. It has to fit, so nothing is cut or filled up. |
| – | `np.fft.fft(a + 1j * b).imag` | `hematite.Complex { re: t, im: u }.fft()?.im` | Takes tensors. `ifft` divides by the length, as in NumPy. |
| – | `np.fft.rfftfreq(8, 0.5)` | `hematite.Tensor.rfftfreq<f64>(8, 0.5)?` | For `fft`, use `fftfreq`. |

## Products and linear algebra

| Rank | NumPy | Hematite | Differences and limits |
|---:|---|---|---|
| 2 | `np.dot(a, b)` | `a.matmul(b)?` | For matrices. Higher ranks broadcast batches. Requires a BLAS provider. |
| 19 | `np.diag(a)` | `a.diagonal()?` | The main diagonal of a matrix or a stack. Borrows. Does not build a matrix from a vector. |
| – | `np.trace(a)` | `a.trace()?` | One matrix. No batch axes. |
| 28 | `np.linalg.inv(a)` | `a.inverse()?` | One square matrix or a stack. An exact zero pivot gives an error. |
| 45 | `np.linalg.solve(a, x)` | `a.solve(x)?` | One square system or a stack, with the shape rules of NumPy 2. |
| 49 | `np.linalg.pinv(a)` | `a.least_squares(hematite.Tensor.eye<f64>(a.shape()[0])?.view())?.x` | Solve against the identity. Rank cutoffs may differ. |
| 55 | `np.outer(x, y)` | `x.expand_dims(1)?.mul(y)?` | Broadcast two vectors. NumPy flattens higher ranks. |
| 69 | `np.linalg.matrix_rank(a)` | `a.least_squares(x)?.rank` | Also solves a system. Supply a compatible right side. Cutoffs may differ. |
| 82 | `np.kron(a, b)` | [#110](https://github.com/desboisGIT/hematite/issues/110) | No Kronecker product. |
| 88 | `np.linalg.svd(a, compute_uv=False)` | `a.svd()?.values` | Also computes thin factors. Singular values descend. Takes stacks. |
| 95 | `np.linalg.cholesky(a)` | `a.cholesky()?` | Lower factor only. Ignores the upper triangle. Takes stacks. |
| 98 | `np.linalg.det(a)` | `a.determinant()?` | One square matrix. No batch axes. |
| 100 | `np.linalg.norm(x)` | `x.norm()` | Takes `.L1`, `.L2` or `.Max`. A matrix counts as one list of numbers, so there are no spectral norms. |
| – | `np.linalg.norm(a, 1, axis=0)` | `a.norm_axis(0, .L1)?` | One axis. |

## Where the ranks come from

On 31 December 2026 we counted calls in four PyPI source releases.
They cover plotting, machine learning, image processing and statistics.

- [Matplotlib 3.10.0](https://pypi.org/project/matplotlib/3.10.0/) under `lib/matplotlib`
- [scikit-learn 1.6.1](https://pypi.org/project/scikit-learn/1.6.1/) under `sklearn`
- [scikit-image 0.25.0](https://pypi.org/project/scikit-image/0.25.0/) under `skimage`
- [statsmodels 0.14.4](https://pypi.org/project/statsmodels/0.14.4/) under `statsmodels`

Run `python validation/numpy_rank.py` from the repository root with Python 3.15.2 and NumPy 2.6.0.
Compare stdout with [the counts](../validation/numpy_rank.csv).
The [script](../validation/numpy_rank.py) checks each archive's SHA-256 and parses Python source with
`ast`. It never installs or runs those projects. It skips directories named `tests` and files starting with `test_`.

Each call site counts once. We pool the counts and break ties by function name.
We count public callable exports other than classes in NumPy itself and its
`linalg`, `fft`, `ma` and `random` modules. Different public spellings count separately.
We resolve direct module-level imports, including aliases and named imports.
Local imports, star imports, indirect calls, array methods and operators are missed.
A local name can hide an import and cause a false match.
Large projects carry more weight. These ranks describe this sample, not runtime frequency or all NumPy users.

## How to check the recipes

`make check-docs` compares the rows and [Blood tests](../examples/numpy_tests.blood)
with [NumPy 2.6.0 results](../validation/numpy_recipes.py) and runs the tests.
The rows without a rank are checked in the same way.
The check uses small inputs. For random draws it checks shape and finiteness only.
It does not check every option or edge case in the notes.
