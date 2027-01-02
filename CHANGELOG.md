# Changelog

## Unreleased

- Faster sums, means, variances and standard deviations along the last axis. Each row keeps the same result bit for bit.
- Faster `compare` and `where` on arrays and broadcast inputs. Selected values keep every bit, including NaN payloads.
- Faster `assign`, `fill`, `concatenate` and `stack` copy or fill whole rows when possible. All values keep their bits.
- Faster `abs`, `sqrt` and `clip` for f32 and f64. On an Apple M4, these ran 4 to 14 times faster on 1024 × 1024 values and kept the same bits.
- Faster `Min` and `Max` over arrays, rows and columns. On an Apple M4, finding the minimum of 1024 × 1024 f32 values went from 930 to 50 µs. Results keep their bits.
- Faster: `take` along the last axis, and `argmax_axis` and `argmin_axis` along rows. On an Apple M4 with 1024 × 1024 f64 values, taking columns went from 1053 to 275 µs and
  `argmax_axis` from 226 to 185 µs. On a Ryzen 7 7700X they went from 1068 to 455 µs and from 218 to 98 µs. Results are the same.
- Faster: `expm1` on arrays. On a Ryzen 7 7700X with 1024 × 1024 values, f64 went from 3.11 to 1.65 ms and f32 from 3.34 to 1.38 ms. About one f64 result in a hundred
  changes in its last digit, and the largest error is smaller. f32 results are the same.
- Faster Fourier transforms on groups of lines. On an Apple M4, `rfft` on 128 f64 rows of length 1000 went from 211 to 146 µs and at 1009 from 1816 to 1451 µs. Some single lines took up to 5.1% longer. See [the measurements](docs/ENGINEERING.md#fourier-transforms-with-mixed-factors).
- The speed survey now includes `shift`. On an Apple M4, [all functions in #193](docs/ENGINEERING.md#2027-01-01--everyday-functions-measured-again-193) took at most 1.84 times NumPy’s time by the median at both sizes.
- Faster: products with few columns, a matrix times a vector, arithmetic between an array and a row or a column, one number divided by an array, `hypot`, and `interp` with
  positions in order. Results keep their bits. [Twelve whole programs](benchmarks/programs/README.md) now take 0.77 times NumPy's time by the median on an Apple M4, and 1.32 before.
- Faster dense `assign` and `hypot` cut [spectrogram time](docs/ENGINEERING.md#2027-01-01--spectrogram-windows-and-magnitude) from 243 to 131 µs on an Apple M4. Results keep their bits.
- On an Apple M4, `rfft` on 128 rows of 256 f64 values went from 44.5 to 31.8 µs and `irfft` from 42.3 to 30.9 µs. See [the measurements](docs/ENGINEERING.md#short-real-fourier-transforms-191).
- New: array methods can be called on a tensor without `.view()`, as in `phase.cos().scale(-0.5)?.shift(0.5)?`.
  Other array arguments still take views. Existing calls keep their meaning.
- New: `solve`, `inverse`, `cholesky`, `qr`, `svd` and `eigen_symmetric` take stacks of matrices, with any number of leading axes, like NumPy 2. `solve` broadcasts
  them. Each result has the bits of a call with that matrix alone. On an Apple M4, 1000 systems of 3 × 3 take about two fifths of the time of a loop, and of NumPy's time.
  No stack we measured took more than twice NumPy's time. See [the API](docs/API.md#stacks-of-matrices). `cholesky` of one matrix is faster too, by about a quarter with 32 to 128 rows.
- New: `Graph.tanh`, `sinh`, `cosh`, `asin`, `acos` and `atan`, with gradients of any order. By [@CodewChinmay](https://github.com/CodewChinmay).
- `pow(2.0)`, `pow(1.0)` and `pow(-1.0)` compute `x * x`, a copy and `1 / x` directly. By [@tedin7](https://github.com/tedin7).
- Fixed: `solve`, `inverse`, `least_squares` and `determinant` with values near the limits of f64. Some gave infinity although the answer is an ordinary number,
  and some matrices with very large and very small values were called `Singular`. Other results keep their bits, and the speed is the same.
- Fixed: a matrix with values near 1e308 beside very small ones could give a wrong number without an error in `solve` and `inverse`, zeros in `least_squares`, and infinity in
  `determinant`. An answer that overflowed on the way is now computed again in a slower way that cannot overflow.
- Developed and tested on Blood 0.0.30.
- New: `Graph.attention`, scaled dot-product attention with an optional mask, for any number of heads, and `Mask.causal` for texts. A query that may attend to
  nothing gives zeros. [The guide](docs/TRAINING.md#use-attention) shows several heads, and [an example](examples/recall.blood) shows what attention changes.
- New: `Graph.batch_norm` for training, which also gives the mean and variance of the batch, and `Graph.batch_norm_saved` for use after training. See
  [the guide](docs/TRAINING.md#use-batch-normalization). Values, slopes and second derivatives of both layers are compared with saved results of PyTorch.
- `solve`, `inverse`, `determinant`, `cholesky`, `eigen_symmetric`, `svd` and `least_squares` are faster on larger matrices. On an Apple M4 with 512 rows,
  `eigen_symmetric` takes a third of the time and `svd` about two fifths. `solve`, `inverse` and `cholesky` take between three fifths and three quarters there, and between 45% and 61% with 128 rows.
  From 4 to 512 rows, all but `determinant` and `least_squares`, which we did not compare, take less than twice NumPy's time. See [the measurements](benchmarks/README.md#equations-and-factorizations-against-numpy).
  The last digits of results can change from 16 rows on, and so can the signs of singular vectors and eigenvectors. The errors are the same. `svd` and `eigen_symmetric` take the old time
  when some rows or columns are more than a thousand times smaller than others.
- `Graph.batch_norm` and `Graph.layer_norm` share one faster step. On an Apple M4, a training step with `layer_norm` on 1,024 rows of 256 values takes a third of the
  time in f64 and a quarter in f32. `batch_norm` takes less time than the same formula written with other graph operations. The last bits of `layer_norm` can differ
  from v0.5.1.
- New: `Graph.einsum`, `Graph.variance`, `Graph.stddev`, `Graph.variance_axis`, `Graph.stddev_axis`, `Graph.cumsum`, `Graph.maximum` and `Graph.minimum`,
  with gradients of any order and the same values as the array functions. The slope of a deviation is 0 where all elements are equal. Two equal elements of
  `maximum` or `minimum` share the slope. On an Apple M4, a training step of an attention layer takes about a fifth to a quarter less time with `einsum` than
  with `matmul` and `permute`. See [the API](docs/API.md#gradients).
- New: `hematite.permutation(n, mut rng)?` gives a random order for `take`, for example to shuffle the rows before each round of training. `hematite.choice` and
  `hematite.weighted_choice` pick positions at random, with or without repeats. `Tensor.integers`, `exponential`, `gamma`, `poisson` and `binomial` draw from more
  distributions. The same seed gives the same bits on every system. On an Apple M4, for 1,000,000 values, most take less time than NumPy, and none takes more than one and a half
  times as long. See [the API](docs/API.md#random-numbers).
- New: `x.interp(positions, values)?` reads values between known points, like `np.interp`. `a.convolve(v)?` and `a.correlate(v)?` slide one vector over another, with
  the modes `.Full`, `.Same` and `.Valid`. `average` and `average_axis` take weights, and `trapezoid_axis` and `trapezoid_axis_at` give the area under measured
  points. On an Apple M4 all of them take less than twice NumPy's time, and most take less than NumPy. See [the API](docs/API.md#interpolation-and-convolution).
  `hematite.Error` has a new variant, `ZeroWeight`.
- New: `len()` on `Indices` and `Mask`, as on tensors and views.
- New: `Tensor.from_text<f64>(text)?` reads a table of numbers such as a CSV file into a matrix, like `np.loadtxt`, and `v.to_text()?` writes one, like
  `np.savetxt`. You choose the separator and the number of lines to skip. Written numbers read back to the same bits. Errors name the line and the
  column. On an Apple M4, reading takes between a fifth and a third of NumPy's time. See [the API](docs/API.md#tables-as-text). `hematite.Error`
  has three new variants: `TextNumber`, `TextColumns` and `TextSeparator`.
- New: `.npz` files, NumPy's archive of several arrays. `to_npz` writes one that `np.load` opens. `from_npz` reads all arrays, `Tensor.from_npz` reads one by name, and
  `npz_names` lists them. Files from `np.savez` and `np.savez_compressed` can be read, in f32 and f64. See [the API](docs/API.md#several-arrays-in-one-file).
  `hematite.Error` has three new variants: `InvalidNpz`, `UnsupportedNpz` and `UnknownName`.
- New: `a.allclose(b)?` compares two arrays with a relative and an absolute tolerance, like `np.allclose`. By [@CodewChinmay](https://github.com/CodewChinmay).
- New: `floor`, `ceil`, `round` and `sign`, and `a.hypot(b)?` for pairs. `round` sends halfway values to the even number, like NumPy.
  By [@CodewChinmay](https://github.com/CodewChinmay).
- New: `tanh`, `sinh`, `cosh`, `asin`, `acos` and `atan`, within two units in the last place. By [@CodewChinmay](https://github.com/CodewChinmay).
- New: `median`, `quantile` and `quantile_axis`, like `np.median` and `np.quantile`. Infinities count as ordinary values.
  By [@Nitjsefnie](https://github.com/Nitjsefnie).
- New: `hematite.einsum("bij,bjk->bik", [x.view(), y.view()])?` names axes with letters, like `np.einsum`, for one or two arrays: products, batches of
  products, transposes, diagonals, traces and sums. [The API](docs/API.md#einsum) lists what is left out. `Error` has four new cases for it.
- `maximum`, `minimum`, `is_finite`, `is_nan`, `convert` and `count_true` take less time, with the same bits as before. On an Apple M4 with 1024 × 1024
  values, `maximum` takes about a quarter of the time or less, and `is_finite` about a fifth or less.
- `sum`, and `reduce` with `.Sum` or `.Mean`, add a whole array in several lanes. On an Apple M4 with 1024 × 1024 values they take about a third of the
  time in f64 and a tenth in f32. The last digit of a result can change. An f32 sum whose values cancel almost completely can be less accurate than
  before. [The API](docs/API.md#reductions) says when.
- `pow` and `log1p` now compute four values at a time, and so does `tan`. All three have an error limit of one unit in the last place. On an Apple M4
  they take between a sixth and three fifths of the time.
- `exp`, `log`, `sin` and `cos` compute f32 arrays in f32, eight values at a time, and take less than half the time. The limit of one unit in the last
  place stays. The results were almost always the nearest f32 value before. Now the last digit can differ.
- `variance` and `stddev` of a whole array use the lanes of `sum`. With 1024 × 1024 values they take about a thirteenth of the time in f32 and a fifth
  in f64. The last digit of a result can change.
- `scale`, `shift`, `convert`, and `add`, `sub`, `mul` and `div` of two dense arrays of the same shape write each result once, with the same bits as before.
  On an Apple M4 with 1024 × 1024 values, `scale` and `shift` take about two fifths of the time they took in v0.5.1.
- Views of up to four axes allocate nothing, so slicing and transposing take about a third of the time. On an Apple M4, `add` for two 8 × 8 arrays takes
  about two thirds of the time. Results did not change.
- `Tensor.normal` and `Tensor.he_normal` take about two fifths of the time. The same seed gives the same bits and leaves the generator in the same state.
- `take` of rows, and `to_tensor` of views that are not dense, copy whole blocks. On an Apple M4 with 1024 × 1024 values, taking rows and copying every
  second column take between a fifth and a half of the time. The bits did not change.
- Sums, means, variances and standard deviations of columns, such as `reduce_axis(0, .Sum)`, work on 16 columns at a time, and `argmin` and `argmax` on
  several values. On an Apple M4 with 1024 × 1024 values, column sums take about a third of the time in f32 and at most two thirds in f64, `stddev_axis(0)` a tenth and
  three fifths, and `argmax` about a seventh or less. Results did not change.
- New: large reductions on several threads, with [one file to copy](examples/reductions.blood). Hematite itself still starts no thread. Every number of
  threads gives the same bits. On an Apple M4 with 1024 × 1024 f64 values, four threads take about a third of the time for a sum. The last digit of a whole
  sum or mean can differ from `v.sum()`. The new functions `block_count`, `reduce_block` and `reduce_blocks` do the work. See [the API](docs/API.md#reductions-on-several-threads).
- New: `unique`, `unique_counts`, `intersect1d`, `union1d`, `setdiff1d` and `isin`, with the rules of NumPy for NaN. New: `histogram` with a number of bins and
  an optional range, and `histogram_edges` with your own edges. On an Apple M4 with 1,048,576 values they take less time than NumPy 2.6.0, except `isin` with ten
  values to find or fewer. See [the API](docs/API.md#unique-values-and-sets).
- New: `nan_sum`, `nan_reduce`, `nan_variance` and `nan_stddev` leave NaN out, like `np.nansum`, `np.nanmean`, `np.nanmin`, `np.nanmax`, `np.nanvar` and `np.nanstd`.
  The last three also work along an axis, as `nan_reduce_axis`, `nan_variance_axis` and `nan_stddev_axis`. Without NaN they give the bits of the functions
  without `nan_`. See [the API](docs/API.md#without-nan).
- New: `nan_median`, `nan_quantile` and `nan_quantile_axis`, like `np.nanmedian` and `np.nanquantile`. Infinities count as ordinary values.
- New: `product` and `product_axis`, like `np.prod`. Only the result can overflow or underflow, not a step before it.
  On an Apple M4, products of the columns of 1024 × 1024 values take at most twice NumPy's time.
- New: `any_axis`, `all_axis` and `count_true_axis` for masks.
- New: Fourier transforms of any length and along any axis, like `np.fft`. `x.rfft()?` takes real values and `z.irfft(n)?` returns them. `fft` and `ifft` take complex values,
  as a `hematite.Complex` with one tensor of real and one of imaginary parts. `Tensor.rfftfreq` and `Tensor.fftfreq` give the frequencies. On an Apple M4 most
  measured lengths take between three fifths and one and a half times NumPy's time. See [the API](docs/API.md#fourier-transforms).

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
