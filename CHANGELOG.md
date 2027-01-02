# Changelog

## Unreleased

- If you match every `hematite.Error`, add a case for `UnevenSplit`.
- Repeat values along an axis with `repeat`, repeat a whole array with `tile`, move values around the end of an axis with `roll` and divide an axis into equal views with `split`.
  By [@danyalyrn](https://github.com/danyalyrn).
- List where a mask is true with `flatnonzero` and `nonzero`. By [@Nitjsefnie](https://github.com/Nitjsefnie).

## v0.6.1 · Norms, triangular systems and faster math

Programs that work with v0.6.0 need no edits. The last digit of f32 `expm1`, `log1p` and `tan` can change.

### New

- Measure arrays with [`norm` and `norm_axis`](docs/API.md#norms): `.L1`, `.L2` or `.Max`. Values near 1e300 or 1e-300 do not overflow or vanish on the way. By [@danyalyrn](https://github.com/danyalyrn).
- Combine masks with `and`, `or`, `xor` and `not`, slice several axes in one call with `slices`, borrow a `diagonal` and add it up with `trace`.
  By [@danyalyrn](https://github.com/danyalyrn).
- Solve with a [triangular matrix](docs/API.md#triangular-systems), such as a factor from `cholesky`, without factoring it again: `solve_triangular`.
  By [@Nitjsefnie](https://github.com/Nitjsefnie).
- Read the values that `argmax_axis` and `argsort` point at with `take_along`, count labels with `bincount` and find places in a sorted vector with `searchsorted`.
  By [@Nitjsefnie](https://github.com/Nitjsefnie).

### Faster

- `Tensor.linspace` is 2.5 to 2.7 times as fast on an Apple M4 and about 4 times on an AMD EPYC server. f64 `log`, `exp` and `log1p` are about 1.2 times as fast on the EPYC. All of them keep their bits.
- f32 `expm1`, `log1p` and `tan` are 1.4 to 2.0 times as fast as before on an Apple M4, and 1.7 to 2.7 times on an AMD EPYC server.
- f32 `pow` with an exponent such as 3 or 0.7 is about 1.4 times as fast, and f64 `tan` 1.1 times, on an Apple M4 and an AMD EPYC server. The results keep their bits.
- Sums and means of the columns of a 1024 × 1024 matrix are 1.3 to 1.7 times as fast on two AMD processors. Means of ten columns that skip NaN are 1.5 to 1.7 times as fast on an AMD EPYC and 1.3 times on an Apple M4. All of them keep their bits.

### Fixed

- The determinant of a matrix whose values differ in size by more than about 1e100 could be 0, infinite or have the wrong sign.

## v0.6.0 · Faster than NumPy in most of our test programs

### Before you upgrade

- If you match every `hematite.Error`, add cases for `ZeroWeight`, `EinsumText`, `EinsumOutput`, `EinsumInputs`, `EinsumSize`, `TextNumber`, `TextColumns`, `TextSeparator`, `InvalidNpz`, `UnsupportedNpz` and `UnknownName`.
- Whole-array sums, means, variances and standard deviations can round differently. If positive and negative f32 values nearly cancel, [convert to f64 before summing](docs/API.md#reductions). Parallel sums and means can differ from serial ones even though changing the thread count gives the same bits.
- Check tolerances for `layer_norm`, `tan`, `log1p`, `pow` and f32 `exp`, `log`, `sin` and `cos`. The last digit can change.
- From 16 rows up, linear algebra results can change in the last digits. Eigenvectors and singular vectors can change sign. On extremely uneven scales a singular system can return large values instead of `Singular`.
- Six [matrix operations](docs/API.md#stacks-of-matrices) now accept extra leading axes. For one right-hand vector per matrix, pass `solve` a column per system, shaped `[batch, rows, 1]`.

### New

- Call array methods directly on tensors. In `a.add(b.view())?`, only the second tensor needs a view. Existing calls still work.
- Train with [batch normalization](docs/TRAINING.md#use-batch-normalization) and [attention](docs/TRAINING.md#use-attention). Save running statistics for prediction. Use causal masks for text. A fully masked query returns zeros.
- Use `einsum` on one or two arrays or graph nodes. Differentiate variance, standard deviation, cumulative sums and pairwise minima and maxima.
- Solve and factor stacks of matrices. Transform real or complex signals along any axis. Interpolate, convolve, correlate, take weighted means and integrate by the trapezoid rule.
- Read and write [text tables](docs/API.md#tables-as-text) and [NumPy archives](docs/API.md#several-arrays-in-one-file). The reader also accepts compressed archives.
- Sort an array along any axis, or get the positions that sort it, with `sort` and `argsort`. By [@Nitjsefnie](https://github.com/Nitjsefnie), who also added medians and quantiles.
- Read tables with empty fields: `missing` gives the value to put there. By [@Pragadhishnitt](https://github.com/Pragadhishnitt).
- Shuffle rows, sample with weights and draw integers, exponential, gamma, Poisson or binomial values.
- Count unique values, combine sets and build histograms. Skip NaNs in statistics, take products and reduce masks by axis. Masks and indices now have `len()`.
- [@CodewChinmay](https://github.com/CodewChinmay) added `allclose`, rounding, signs and `hypot` for arrays, plus hyperbolic and inverse trigonometric functions for arrays and graphs.

### Faster

- On an Apple M4, [twelve programs](benchmarks/programs/README.md) took 0.72 times NumPy's time at the median, down from 1.32. On an AMD EPYC server they took 0.57 times.
- On 1024 × 1024 f64 values on the M4, `compare` went from 4,461 to 161 µs, `where` from 4,192 to 236, `concatenate` from 4,507 to 339, `fill` from 1,440 to 113, the largest value from 932 to 105,
  `abs` from 1,044 to 139, sums of rows from 709 to 273 and their deviations from 4,491 to 1,099. `stack`, `assign`, `sqrt` and `clip` are faster too. All of them keep their bits.
- On the M4, 512-row `eigen_symmetric` takes a third of the time and `svd` two fifths. `solve`, `inverse` and `cholesky` take three fifths to three quarters. See [the measurements](benchmarks/README.md#equations-and-factorizations-against-numpy).
- `take` of columns, `argmax_axis` along rows, `expm1`, `pow`, `log1p`, `tan`, `hypot` and the f32 versions of `exp`, `log`, `sin` and `cos` are faster too. [The log](docs/ENGINEERING.md) has every number.
- Views with up to four axes store their shape and strides inline. Large [reductions](examples/reductions.blood) can use several threads.
- [@tedin7](https://github.com/tedin7) added direct paths for squares, copies and reciprocals in `pow`.

### Fixed

- Extreme values could cause false singularity errors, zeros or infinities in `solve`, `inverse`, `least_squares` and `determinant`. [Some badly scaled systems remain unreliable](docs/ENGINEERING.md#what-stays-wrong).
- Gamma draws with a large scale could round to zero before scaling.

## v0.5.2 · Works with newer Blood

Hematite v0.5.1 and older do not compile on Blood 0.0.29 and newer, which no longer accept `pub impl`. This version does.
It is tested on Blood 0.0.28 and 0.0.30. Nothing else changed: no public name and no result differs from v0.5.1.

## v0.5.1 · Faster math

No public name changed. Programs that work with v0.5.0 need no edits. Results of these functions can differ in the last digit.

- `sin` and `cos` now compute four values at a time within one unit in the last place, including in graphs.
- `log` and `Graph.log` compute four values at a time with an error limit of one unit in the last place.
- `log_softmax` and `cross_entropy` take about a third less time on wide rows, for arrays and graphs. The last digit of a result can change.
- `exp` takes about 8% less time.
- In f64 on an Apple M4, `exp`, `log`, `sin` and `cos` take less time than NumPy 2.6.0. In f32 only `exp` does.
  See [the measurements](benchmarks/README.md#exp-log-sin-and-cos).

## v0.5.0 · Neural networks

Hematite can now train small and medium networks on the CPU. A model is a list of named tensors. The graph, the optimizer and the file
all take the same list. Start with [a small complete program](README.md#train-a-network), then read [Train a network](docs/TRAINING.md).

**Training**

- `Adam`, and `GradientDescent` with optional momentum. One optimizer updates all weights of a model in place, with the same steps as
  `torch.optim`. A refused step, such as one with a NaN gradient, changes nothing.
- `NamedTensor`, a name and a tensor. `Graph.inputs` passes a list of them into a graph, and `Graph.values` passes the gradients out.
- `cross_entropy` and `log_softmax`, for arrays and graphs. Both are safe for large scores.
- `Graph.relu`, with slope zero at zero.
- `Tensor.he_normal` and `Tensor.xavier_uniform` draw starting weights with the usual size for a layer, dense or convolutional.

**Layers**

- `conv2d` for arrays and graphs: two-dimensional convolution with a stride and padding, and gradients for the images and the filters.
- `max_pool2d` and `mean_pool2d` for arrays and graphs: the largest or mean pixel of each square of an image, with a stride.
- `Graph.layer_norm` over the last axes, with the formula of PyTorch. Learned scales and shifts are ordinary weights.
- `Graph.dropout`, with a random generator that you pass in. Leave the call out to predict.
- Dense layers and embeddings need no new function. Use `matmul` and `add`, or `take`.

**Files**

- `to_safetensors` and `from_safetensors` write and read the weights of a model in f32 or f64. Python's `safetensors` package uses the
  same files.

**Arrays**

- `scale` and `shift` multiply an array by a plain number or add one to it, for arrays and graphs. Contributed by
  [Saksham576](https://github.com/Saksham576) in [#101](https://github.com/desboisGIT/hematite/pull/101).
- `Tensor.apply` updates an array in place, like `x += y` in NumPy. It adds, subtracts, multiplies or divides and allocates nothing.
- `exp` computes four values at a time and has a stated error limit of one unit in the last place.
  See [the method and the timings](docs/ENGINEERING.md#2026-12-31--four-exponentials-at-a-time-41).

**Examples and guides**

- [From NumPy to Hematite](docs/NUMPY.md), a table of 100 common NumPy functions. 72 have a tested call, and the others say what is planned.
- [Train a network](docs/TRAINING.md), a guide whose snippets come from a tested [next-letter model](examples/letters).
- A [convolutional digit reader](examples/images) that trains, saves, loads and predicts in Blood. Over five seeds it read 336 to 341 of 360
  unseen digits, 93.83% on average, the same as the same network in PyTorch. PyTorch was faster: 227 ms of training against 262 ms, at the
  median on one thread of an Apple M4 ([raw results](benchmarks/results/apple-m4-images.json)).
- A [small training program](examples/xor.blood), complete in 38 lines.

**Speed and memory**

- A [provider to copy](examples/threads.blood) runs large matrix products on several threads, with the same bits as `hematite.Portable`. Four threads
  multiplied two 1024 × 1024 f64 matrices in 13.4 ms instead of 44.6 ms on an Apple M4. The package itself never starts a thread.
- Slices of one graph node share one gradient array. For 2,000 rows of 100 f64 values, peak memory fell from 3.90 GB to 20.87 MB on an
  Apple M4. This matters when a program cuts one large array into many slices. Higher derivatives can round differently.

**Not included:** GPU support, batch normalization, and recurrent and attention layers. The state of an optimizer cannot be saved yet.

**Upgrading from v0.4.0**

- No function was renamed or removed, and no signature changed.
- If you `match` every variant of `hematite.Error`, add `InvalidSafetensors`, `UnsupportedSafetensors` and `WindowSize`. The last one is
  for a filter or pool that does not fit in its image.
- `exp` can differ from v0.4.0 in the last bit, for arrays and graphs. So can gradients of `exp` and `expm1`. Results that build on them can
  differ a little more. Update tests that compare such results bit for bit.
- We ran ten v0.4.0 example programs with both versions. Eight give the same results bit for bit. The exponential decay fit changes in the last
  digit of one value, and the Gaussian process fit around the 15th digit. Both use `exp`.

## v0.4.0 · Automatic differentiation

**Added**

- `Graph` and `Node`: record arithmetic, `pow`, reductions and matrix products, and get gradients of any order with `gradient`.
- Graph gradients for `exp`, `expm1`, `log`, `log1p`, `sqrt`, `sin`, `cos`, `tan`, `abs`, `clip` and `where` with a fixed mask.
- Graph gradients for `reshape`, `permute`, `transpose`, `broadcast_to`, `slice`, `take`, `concatenate` and `stack`.
- Graph gradients for `solve` and `cholesky`, for models such as Gaussian likelihoods and least squares fits.
- `check_gradient` compares the gradient of your own graph function with finite differences and shows where they disagree most.
- `maximum` and `minimum` compare two arrays value by value.
- `hematite.Error` has two new variants: `UnknownNode` and `NotOneValue`.
- The [f32 digit reader](examples/digits/README.md) trains with automatic gradients and checks them against the manual version.
- A [Gaussian process example](examples/gaussian.blood) fits its settings with gradients through `cholesky` and `solve`.

**Fixed**

- `cholesky` and `eigen_symmetric` ignore NaN and infinity above the diagonal. They refused such matrices, although both read
  the lower triangle only.

**Upgrading from v0.3.0**

- No function was renamed or removed. Seven v0.3.0 example programs print the same bytes.
- If you `match` every variant of `hematite.Error`, add `UnknownNode` and `NotOneValue`.

## v0.3.0 · Everyday arrays

**Added**

- `f32` arrays. `Tensor<T>` and `View<T>` hold f32 or f64 from one implementation, and `convert` copies between them.
- `hematite.Portable`, a pure Blood `blas.Blas` provider with fast f32 and f64 matrix products.
- Selection: `take`, `keep` and `select_where`. Writing into part of a tensor: `assign` and `fill`.
- Linear algebra: `solve`, `least_squares`, `inverse`, `determinant`, `qr`, `svd`, `eigen_symmetric` and `cholesky`, with the
  solvers of blood-numerics v0.3.2.
- f32 `.npy` files.
- A description for every public function and type, shown by `blood show` and enforced in CI.
- Two more example programs: linear regression from a CSV file, and a digit reader that trains in f32.

**Upgrading from v0.2.0** ([guide](docs/MIGRATION-v0.3.md), with a script that does most of it)

- Name the element type where you create an array: `Tensor.zeros(shape)` becomes `Tensor.zeros<f64>(shape)`.
- Name it in your own signatures: `hematite.View` becomes `hematite.View<f64>`.
- Method calls stay the same, and f64 results keep their bits.
- `hematite.Error` has seven new variants: `MaskShape`, `NotSquare`, `RightSide`, `NotFinite`, `Singular`, `NotPositiveDefinite`
  and `NotConverged`.
- Hematite now has a second dependency, the `linalg` package of blood-numerics. If your project uses that package too, pin the same
  version, v0.3.2.

## v0.2.0 · Scientific computing

**Added**

- Elementwise math: `abs`, `sqrt`, `exp`, `expm1`, `log`, `log1p`, `sin`, `cos`, `tan`, `pow` and `clip`.
- Masks: `compare`, `is_nan`, `is_finite`, `where`, `any`, `all` and `count_true`.
- Statistics: variance, standard deviation, covariance and correlation, with optional BLAS versions of the last two.
- Positions and scans: `argmin`, `argmax`, `diff` and `cumsum`.
- Creation: `arange`, `linspace`, `uniform`, `normal`, `zeros_like`, `ones_like` and `full_like`.
- Shape: `concatenate`, `stack`, `expand_dims` and `squeeze`.
- NumPy `.npy` files, version 1.0 with little-endian f64 values in C order.
- Three complete example programs and a tested recipe for most operations.

**Faster** (medians on an Apple M4 at 1024 × 1024, compared with v0.1.0)

- Column sums 3.0×, column centering 2.1×, sums of transposed arrays 2.4× and transposed copies 2.2×.
  Results keep the same bits.

**Upgrading from v0.1.0**

- Existing calls keep working. Change the tag and run `blood pkg lock`.
- `hematite.Error` has seven new variants. If you `match` on it without a catch-all arm, the compiler
  will ask you to handle `EmptyInput`, `JoinShape`, `NotSingleton`, `InvalidBounds`, `DegreesOfFreedom`, `InvalidNpy`
  and `UnsupportedNpy`.
- The agent skill moved from `SKILL.md` to `skills/hematite/SKILL.md`.

**Planned change:** v0.3 adds `f32`. `Tensor` and `View` will then name their element type, as in
`Tensor<f64>`. Method calls stay the same, but type names in your signatures will need the addition.

## v0.1.0 · Reliable arrays

Checked f64 arrays with borrowed strided views, slicing, broadcasting, SIMD arithmetic, compensated
reductions and batched matrix products through Blood's BLAS service.
