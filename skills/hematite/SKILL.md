---
name: hematite
description: "NumPy-style arrays for Blood (.blood) code, with automatic differentiation and neural network training. f32 and f64 tensors (ndarrays) from the Hematite package. Use when a Blood program needs machine learning, training a small or medium neural network on the CPU, layers, convolution, dropout, Adam, SGD, cross-entropy, autograd, gradients, safetensors, numerical computing, statistics, arrays, matrix multiplication, linear systems, least squares, SVD or eigenvalues, broadcasting, elementwise math, masks, argmax, row selection, means, variance, covariance or correlation, random distributions, histograms, FFT, einsum, interp, linear algebra on stacks, attention, batch normalization, layer normalization, text tables, CSV, .npz or .npy files, strided slices or a replacement for hand-written loops over floats. Not for GPU work, quantized model weights, or 2D/3D geometry."
---

# Hematite

CPU arrays of f32 or f64 for Blood, with gradients and neural network training. Tested on Blood 0.0.28 and 0.0.30. Keep the project's `toolchain` pin.

New in v0.6.1 are `norm`, `solve_triangular`, `take_along`, `bincount`, `searchsorted`, `slices` and `and`, `or`, `xor`, `not` for masks. v0.6.0 added masked
attention, batch normalization, FFTs, `einsum`, stacked solvers and `.npz` files.

Call methods directly on tensors, as in `x.cos().scale(-0.5)?.shift(0.5)?`.
Pass other tensors as views, as in `a.add(b.view())?`. Keep the owner alive for any borrowed result.

One thread by default. No integer tensors or recurrent layers. For parallel [products](https://github.com/desboisGIT/hematite/blob/v0.6.1/examples/threads.blood)
or [reductions](https://github.com/desboisGIT/hematite/blob/v0.6.1/examples/reductions.blood), copy the corresponding example.

## Add it to a project

```sh
blood pkg add github:desboisGIT/hematite@v0.6.1
blood pkg add blas   # for matrix products, conv2d and gradients
```

`blood pkg search` lists first-party packages only and will not find Hematite.
Once it is added, read the installed API instead of guessing:
`blood map --sig 'hematite.*'` and `blood show hematite.View.reduce_axis`.

A complete program. Replace `demo` with your package name:

```blood
namespace demo

/// Predictions x * w + bias, for x of shape [rows, features] and w of shape [features].
fn predict(x: hematite.View<f64>, w: hematite.View<f64>, bias: f64) -> hematite.Tensor<f64> needs { blas.Blas } fails { hematite.Error, blas.Error } {
    x.matmul(w)?.shift(bias)?
}

pub fn main() fails { hematite.Error, blas.Error } {
    provide { blas.Ref } {
        let x = hematite.Tensor.from_vec<f64>([2, 3], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0])?
        let w: Vec<f64> = [0.5, -1.0, 2.0]
        let y = predict(x.view(), hematite.View.from_slice<f64>([3], w)?, 10.0)?
        assert y.shape() == [2]
        assert y.as_slice() == [14.5, 19.0]
    }
}
```

## Train a network

A model is a list of `NamedTensor`. Each step makes a new `Graph`, computes a loss, asks for the gradients and lets one optimizer update all
weights. This complete program learns the exclusive or of two inputs:

```blood
namespace demo

/// Two scores for each row of x, from one hidden layer.
fn scores(mut g: hematite.Graph<f32>, w: [hematite.Node], x: hematite.View<f32>) -> hematite.Node needs { blas.Blas } fails { hematite.Error, blas.Error } {
    let hidden = g.relu(g.add(g.matmul(g.input(x), w[0])?, w[1])?)?
    g.add(g.matmul(hidden, w[2])?, w[3])?
}

pub fn main() fails { hematite.Error, blas.Error, std.sys.IoError } {
    provide { std.sys.Host, hematite.Portable } {
        let x = hematite.Tensor.from_vec<f32>([4, 2], [0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0])?
        let classes: Vec<i64> = [0, 1, 1, 0]
        let rng = std.rand.seeded(1)
        let weights: Vec<hematite.NamedTensor<f32>> = [
            hematite.NamedTensor { name: "hidden", value: hematite.Tensor.normal<f32>([2, 16], mut rng)? }
            hematite.NamedTensor { name: "hidden_bias", value: hematite.Tensor.zeros<f32>([16])? }
            hematite.NamedTensor { name: "output", value: hematite.Tensor.normal<f32>([16, 2], mut rng)? }
            hematite.NamedTensor { name: "output_bias", value: hematite.Tensor.zeros<f32>([2])? }
        ]
        let adam = hematite.Adam.new(weights, 0.01)?
        for _ in 0..500 {
            let g = hematite.Graph.new<f32>()
            let w = g.inputs(weights)
            let y = scores(mut g, w, x.view())?
            let loss = g.cross_entropy(y, classes)?
            let slopes = g.gradient(loss, w)?
            adam.step(mut weights, g.values(slopes)?)?
        }

        // Predict with the trained weights.
        let g = hematite.Graph.new<f32>()
        let w = g.inputs(weights)
        let y = scores(mut g, w, x.view())?
        let best = g.value(y)?.argmax_axis(1)?
        assert best.as_slice() == [0, 1, 1, 0]
        std.sys.Stdio.write_out("Predicted classes: ${best.as_slice().to_vec()}\n")?
    }
}
```

`g` is a graph and `x` a node, from `g.input(view)` or an earlier call. Images are `[batch, channels, height, width]`.

| Need | Call |
|---|---|
| All weights into a graph, all gradients out | `g.inputs(weights)`, `g.values(slopes)?` |
| Dense layer | `g.add(g.matmul(x, w[0])?, w[1])?` |
| Embedding | `g.take(w[0], 0, classes)?` picks rows |
| Rectifier | `g.relu(x)?` |
| Convolution, with stride and padding | `g.conv2d(x, filters, 1, 1)?`, filters `[outputs, channels, rows, columns]` |
| Pooling | `g.max_pool2d(x, 2)?`, `g.mean_pool2d(x, 2)?` |
| Layer normalization over the last axis | `g.layer_norm(x)?`, then `mul` and `add` learned weights |
| Attention, true means allowed | `g.attention(q, k, v)?` or `g.attention(q, k, v, .Some(hematite.Mask.causal(n)?))?` |
| Batch normalization | Train with `let norm = g.batch_norm(x, [0])?`. Use `norm.value` and update running statistics from `norm.mean` and `norm.variance`. Predict with `g.batch_norm_saved(x, mean.view(), variance.view())?`. |
| Contract nodes | `g.einsum("bqd,bkd->bqk", [q, k])?` |
| Differentiate statistics | `g.variance(x)?`, `g.stddev(x)?`, `g.variance_axis(x, 0)?`, `g.stddev_axis(x, 0)?`. Constant groups have zero deviation and slope. Add epsilon before dividing. |
| Differentiate sums and extremes | `g.cumsum(x)?`, `g.maximum(x, y)?`, `g.minimum(x, y)?` |
| Dropout, in training steps only | `g.dropout(x, 0.1, mut rng)?` |
| Mean cross-entropy of raw scores, one class (`i64`) per row | `g.cross_entropy(scores, classes)?` |
| Log-probabilities | `g.log_softmax(x)?` |
| Adam | `hematite.Adam.new(weights, 0.001)?`, then `adam.step(mut weights, gradients)?` |
| Gradient descent with momentum | `hematite.GradientDescent.new(weights, 0.01, 0.9)?`, then `step` in the same way |
| Weights to file bytes and back | `hematite.to_safetensors(weights)?`, `hematite.from_safetensors<f32>(bytes)?` |

- Create the optimizer once, before the loop. Keep weights and gradients in the same order.
- Draw starting weights with `Tensor.he_normal` for a layer before `relu`, or `Tensor.xavier_uniform` before tanh or sigmoid. Biases start at zero.
- Graph operations take nodes, not views. `gradient` needs a `blas` provider, and the loss must hold one value.
- To predict, build a graph, leave out dropout and read `g.value(scores)?`.
- Tensors and views have `conv2d`, `max_pool2d`, `mean_pool2d`, `log_softmax` and `cross_entropy` too. There is no `softmax`: use `x.log_softmax()?.exp()`.
- Test your own loss in f64 with `hematite.check_gradient(start.view(), |mut g, x| ...)?`. `error` should be below 1e-4.

[Train a network](https://github.com/desboisGIT/hematite/blob/v0.6.1/docs/TRAINING.md) covers embeddings, random batches, saving and loading. The
[convolutional digit reader](https://github.com/desboisGIT/hematite/tree/v0.6.1/examples/images) is a complete image model.

## When the compiler refuses

| Code | Usual cause | Fix |
|---|---|---|
| `undeclared_dep` on `blas.Error` | Only Hematite was added | `blood pkg add blas` |
| Expected `View`, got `Tensor` | Passing a tensor as the second array | `a.add(b.view())?` |
| `invalid_operator` on `a + b` | There are no operators | Use `add`, `sub`, `mul`, `div` or `matmul` |
| `service_wiring` needs `blas.Blas` | No BLAS provider in scope | Add `needs { blas.Blas }` to helpers and `provide { blas.Ref }` in `main` |
| `unhandled_failure` on `blas.Error` | `matmul` has two error types | `fails { hematite.Error, blas.Error }` |
| `untyped_literal` in `from_vec` | No element type, or a nested list | `Tensor.from_vec<f64>(shape, [1.0, 2.0])` with one flat row-major list |
| `type_argument` on a method | An earlier array has no element type | Name it where the array is created: `Tensor.zeros<f32>([2, 3])` |
| `use_after_move` on a view | A list literal such as `[x, y]` takes the views | Write `[a.view(), b.view()]` from the owners |
| `trait_impl` no `std.Show` for a slice | Printing `as_slice()` | `x.as_slice().to_vec()` in the string |
| `view_escapes` | Returning a view of a local | Return the `Tensor`, or `to_tensor()` |

Use another package for broader SciPy-style routines
([blood-numerics](https://github.com/gamenerds/blood-numerics)) or
2D/3D geometry (`blood pkg add math`).

## Find the call

Here the arrays are tensors. Prefix types such as `Tensor` with `hematite.` in your package.
If you already have a view, pass it as is. Use `let rng = std.rand.seeded(7)` for random calls.

| Need | Call |
|---|---|
| Multiply by a plain number, or add one | `x.scale(0.5)?`, `x.shift(1.0)?`, or `g.scale(x, 0.5)?` and `g.shift(x, 1.0)?` |
| Math on every value | `x.sqrt()`, `x.exp()`, `x.log()`, `x.pow(2.0)`, `x.abs()`, `x.clip(0.0, 1.0)?` |
| Hyperbolic and inverse trig functions | `x.tanh()`, `x.sinh()`, `x.cosh()`, `x.asin()`, `x.acos()`, `x.atan()`. Also on graphs, as in `g.tanh(x)?`. |
| Round or get signs | `x.floor()`, `x.ceil()`, `x.round()` (ties to even), `x.sign()` |
| Compare within tolerance | `a.allclose(b.view())?` |
| Median and quantiles | `x.median()?`, `x.quantile(q)?`, `x.quantile_axis(0, q)?` for q from 0 to 1 |
| Median and quantiles without NaN | `x.nan_median()?`, `x.nan_quantile(q)?`, `x.nan_quantile_axis(0, q)?` |
| Skip NaN | `x.nan_sum()`, `x.nan_reduce(.Mean)?`, `x.nan_reduce_axis(0, .Max)?`, `x.nan_variance()?`, `x.nan_stddev_axis(0, 1)?` |
| Product of values | `x.product()`, `x.product_axis(0)?` |
| Parallel reduction | `x.block_count()`, `x.reduce_block(.Sum, i)?`, then `x.reduce_blocks(.Sum, blocks)?` in block order |
| Column means that broadcast back | `x.reduce_axis(0, .Mean, .Keep)?` |
| Spread per column, sample estimate | `x.stddev_axis(0, 1)?`, `x.variance_axis(0, 1)?` |
| Standardize nonconstant columns | `x.sub(means.view())?.div(sd.view())?` with the means above and `let sd = x.stddev_axis(0, 1, .Keep)?` |
| Column covariance or correlation | `x.covariance()?`, `x.correlation()?` |
| Sort, or the positions that sort | `x.sort(0)?`, `x.argsort()?` gives `Indices`. NaN last |
| Position of the largest value | `x.argmax()?` gives u64, `x.argmax_axis(1)?` gives `Indices` |
| Values at those positions | `x.take_along(1, x.argmax_axis(1, .Keep)?)?`, and the same with `argsort` |
| Condition, then choose | `x.compare(.Gt, limit.view())?.where(x.view(), y.view())?`. Use `let limit = hematite.Tensor.scalar<f64>(0.0)` for zero |
| Find or replace bad values | `x.is_finite().all()`, `x.is_finite().where(x.view(), y.view())?` |
| Rows by position or by mask | `x.take(0, [2, 0])?`, `x.keep(0, mask)?` |
| Matching values as one list | `x.select_where(mask)?` |
| Where a mask is true | `mask.flatnonzero()`, or one list for each axis with `mask.nonzero()`. For `take`, add `.to_i64()` |
| Mask or index size | `m.len()`, `indices.len()` |
| Reduce a mask by column | `m.any_axis(0)?`, `m.all_axis(0)?`, `m.count_true_axis(0)?` |
| Distinct values and counts | `x.unique()`, `x.unique_counts()` with `.values` and `.counts` |
| Sets | `x.isin(y.view())` gives a mask, `x.intersect1d(y.view())`, `x.union1d(y.view())`, `x.setdiff1d(y.view())` |
| Count class labels | `hematite.bincount(labels, .Some(classes))?` for a list of `i64`. For predictions, pass `scores.argmax_axis(1)?.to_i64()` |
| Place in a sorted vector | `sorted.searchsorted(x.view())?` gives `Indices`. `.Right` for the place after equal values. The order is not checked |
| Histogram | `x.histogram(20)?`, `x.histogram(20, .Some((0.0, 1.0)))?`, `x.histogram_edges([0.0, 1.0, 5.0])?`. Read `h.counts.as_slice()` and `h.edges.as_slice()`. |
| Interpolate and filter | `x.interp(positions.view(), values.view())?`, `x.convolve(f.view(), .Same)?`, `x.correlate(f.view())?` |
| Weighted mean | `x.average(w.view())?`, `x.average_axis(axis, w.view())?` |
| Area under points | `x.trapezoid_axis(axis, step)?`, `x.trapezoid_axis_at(axis, positions.view())?` |
| Spectrum of each row of n samples | `let z = x.rfft()?`, then `z.re.hypot(z.im.view())?` for magnitudes at `Tensor.rfftfreq<f64>(n, spacing)?` (n / 2 + 1 bins) |
| Invert a real transform | `z.irfft(n)?` with the original length n |
| Complex transforms | `hematite.Complex { re, im }.fft()?`, `z.ifft()?`, `Tensor.fftfreq<f64>(n, spacing)?` |
| Write into part of tensor `t` | `t.assign([rows, columns], x.view())?`, `t.fill([rows], 0.0)?` with `Slice` values |
| Change element type | `x.convert<f64, f32>()` |
| Solve a x = b, or fit it | `a.solve(b.view())?`, `a.least_squares(b.view())?.x` |
| Solve with a triangular matrix | `l.solve_triangular(b.view())?` with `l` from `a.cholesky()?`, then `l.view().transpose()?.solve_triangular(y.view(), .Upper)?` |
| Contract arrays with BLAS | `hematite.einsum("bij,bjk->bik", [a.view(), b.view()])?` |
| Factor a matrix or stack | `a.inverse()?`, `a.qr()?`, `a.svd()?`, `a.cholesky()?`, `a.eigen_symmetric()?` |
| Update a tensor `t` in place, like `t += x` | `t.apply(.Add, x.view())?`, also `.Sub`, `.Mul` and `.Div` |
| Gradient of a loss | See [training](#train-a-network) |
| Join or stack tensors `a`, `b` | `hematite.concatenate([a.view(), b.view()], 0)?`, `hematite.stack([a.view(), b.view()], 0)?` |
| Ranges and random values | `Tensor.arange<f64>(0, 10)?`, `Tensor.linspace<f64>(0.0, 1.0, 5)?`, `Tensor.normal<f32>([2, 3], mut rng)?` |
| Starting weights of a layer, `[inputs, outputs]` | `Tensor.he_normal<f32>([784, 128], mut rng)?` before relu, `Tensor.xavier_uniform<f32>([784, 128], mut rng)?` before tanh or sigmoid |
| Shuffle or pick rows | `x.take(0, hematite.permutation(rows, mut rng)?)?`, `hematite.choice(n, count, .Never, mut rng)?`, `hematite.weighted_choice(w.view(), count, .Allow, mut rng)?` |
| Discrete draws in floating point | `Tensor.integers<f64>(shape, low, high, mut rng)?` (high excluded), `Tensor.poisson<f64>(shape, mean, mut rng)?`, `Tensor.binomial<f64>(shape, tries, chance, mut rng)?` |
| Continuous draws | `Tensor.exponential<f64>(shape, scale, mut rng)?`, `Tensor.gamma<f64>(shape, alpha, scale, mut rng)?` |
| Numeric CSV with one header row | `Tensor.from_text<f64>(text, ',', 1)?` gives a matrix. Use `x.to_text()?` to write it. |
| NumPy archive bytes | `hematite.to_npz(arrays)?` takes named tensors as in training. Read with `hematite.npz_names(bytes)?`, `Tensor.from_npz<f64>(bytes, "x")?` or `hematite.from_npz<f64>(bytes)?`. |
| NumPy file bytes | `Tensor.from_npy<f64>(bytes)?`, `x.to_npy()?` |

`solve` also accepts stacks. Give each right-hand side a column axis for a batch of vectors.
Variance divides by n by default. Pass `1` for n - 1. Covariance divides by n - 1.

## Choose a representation

- Transfer a dense Vec with `hematite.Tensor.from_vec<f64>(shape, move values)?`
  or borrow the buffer with `hematite.View.from_slice<f64>(shape, values)?`.
  Save the owner before creating a view. Shapes are u64. Signed axes
  and coordinates are i64. A scalar has shape `[]`.
- `t.reshape(shape)?` changes the tensor. Use `t.view().reshape(shape)?` for a borrowed view.
- `Tensor.as_slice()` returns `[T]`, in row-major order. `View.as_slice()` returns `Option<[T]>`, because a view may not be contiguous.
- A view owns metadata only. For independent values use `to_tensor()`.
  For reuse, prepare views outside the loop and pass a separate owner to
  `apply_into` or `matmul_into`. The output shape must match exactly.
- Look up a NumPy function in [the table of 100 common calls](https://github.com/desboisGIT/hematite/blob/v0.6.1/docs/NUMPY.md). It also says what is missing.
- Read [the contracts](https://github.com/desboisGIT/hematite/blob/v0.6.1/docs/API.md) for negative slices, empty groups,
  reshape failures, signed zero and nonfinite inputs. Propagate typed errors.
- When replacing hand-written loops, use the tested translations in
  [the cookbook](https://github.com/desboisGIT/hematite/blob/v0.6.1/docs/COOKBOOK.md) and check its list of cases to leave alone.
- `covariance()` is accurate but slow for many columns. Use `covariance_blas()` with a native provider when that matters.
- For large products without FFI, `provide { hematite.Portable }`. For small ones start with [blas.Ref](https://github.com/desboisGIT/hematite/blob/v0.6.1/examples/main.blood). Accelerate and OpenBLAS use
  [a trusted application root](https://github.com/desboisGIT/hematite/blob/v0.6.1/examples/native/main.blood). Preserve the
  consumer's FFI policy. Keep the library itself free of FFI.
