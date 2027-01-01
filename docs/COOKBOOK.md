# From loops to Hematite

> This page describes `main`, which becomes v0.6. `blood pkg add` gives you v0.5.2, so read [the page for v0.5.2](https://github.com/desboisGIT/hematite/blob/v0.5.2/docs/COOKBOOK.md).

Common f64 loops and the call that replaces each one. Every row has a
passing test with the same name in
[cookbook_tests.blood](../examples/cookbook_tests.blood). In the table `a`,
`b` and `x` are views, from `tensor.view()` or
`hematite.View.from_slice<f64>(shape, values)?`.

| The loop computes | Use | Test |
|---|---|---|
| `c[i][j] += a[i][l] * b[l][j]` | `a.matmul(b)?` | matrix product |
| `y[i] += a[i][j] * x[j]` | `a.matmul(x)?` | matrix times vector |
| `y[i] = x[i] * s` | `x.scale(s)?` | scale every value |
| `y[i][j] = x[i][j] - mean[j]` | `x.sub(x.reduce_axis(0, .Mean, .Keep)?.view())?` | subtract column means |
| a column gathered into a new Vec | `x.select(1, j)?` | one column without copying |
| `d[i] = x[i + 1] - x[i]` | `x.diff()?` | differences between neighbours |
| the same operation into one buffer | `a.apply_into(.Add, b, mut out)?` | reuse one output |
| `x[i][j] += y[j]` in an array that you own | `t.apply(.Add, y)?` for the tensor `t`, also `.Sub`, `.Mul` and `.Div` | update an array in place |
| `y[i] = x[i].sqrt()` | `x.sqrt()`, `exp()`, `log()`, `pow(2.0)`... | apply a function to every value |
| `z[i][j] = (x[i][j] - mean[j]) / sd[j]` | subtract the means, then divide by `x.stddev_axis(0, 1, .Keep)?` | standardize columns |
| the index of the largest value per row | `x.argmax_axis(1)?` | largest position in each row |
| `if !x[i].is_finite() { 0.0 } else { x[i] }` | `x.is_finite().where(x, zero)?` | replace bad values |
| `if x[i] > 0.0 { x[i] } else { 0.0 }` | `x.maximum(zero)?` | replace negative values with zero |
| `if x[i] > limit { n += 1 }` | `x.compare(.Gt, limit)?.count_true()` | count values above a limit |
| `if x[i] > low && x[i] < high { n += 1 }` | `x.compare(.Gt, low)?.and(x.compare(.Lt, high)?)?.count_true()` | count values inside a range |
| `total += x[i]; t[i] = total` | `x.cumsum()?` | running total |
| `total += w[i] * x[i]; weight += w[i]`, then `total / weight` | `x.average(w)?`, or `x.average_axis(1, w)?` for each row of a table | weighted average |
| `area += (t[i + 1] - t[i]) * (x[i] + x[i + 1]) / 2.0` | `x.trapezoid_axis_at(0, t)?`, or `x.trapezoid_axis(0, step)?` for equal steps | area under measured points |
| a search for the two known points around `x[i]`, and a line between them | `x.interp(positions, values)?` | read between known points |
| `y[i] += x[i - j] * f[j]` over the places of a filter | `x.convolve(f, .Same)?`, or `x.correlate(f)?` without reversing `f` | smooth a signal |
| pairwise column covariances | `x.covariance()?`, or `covariance_blas()?` for speed | covariance of columns |
| rows of several arrays pushed into one | `hematite.concatenate([t.view(), u.view()])?` for tensors `t` and `u` | join rows |
| parsing or writing `.npy` bytes | `Tensor.from_npy(bytes)?`, `x.to_npy()?` | exchange a NumPy file |
| unpacking an `.npz` file of several arrays | `Tensor.from_npz(bytes, "x")?` for one, `hematite.from_npz(bytes)?` for all, `hematite.to_npz(arrays)?` | exchange several arrays in one NumPy file |
| `re[k] += x[j] * cos(2.0 * PI * j * k / n)`, and the same with `sin` | `x.rfft()?`, then `z.re.hypot(z.im.view())?` for the strength of each frequency | strongest frequency in a signal |
| smoothing a signal by removing its fast changes | `x.rfft()?`, `z.re.fill([high], 0.0)?` and the same for `z.im`, then `z.irfft(n)?` | remove high frequencies |
| splitting lines of a CSV file and parsing each number | `Tensor.from_text<f64>(text, ',', 1)?` skips one header line, `x.to_text()?` writes | read and write a table as text |
| a median or percentile that skips NaN | `x.nan_median()?`, `x.nan_quantile(0.9)?`. For each column, `x.nan_quantile_axis(0, 0.5)?` | median without missing values |
| softmax over each row | `x.log_softmax()?.exp()`. For a loss use `x.cross_entropy(classes)?`, not the logarithm of a softmax | row probabilities |
| attention: `s[i][j] += q[i][d] * k[j][d]`, a softmax of each row, then `y[i][d] += p[i][j] * v[j][d]`, with slopes | in a graph, `g.attention(q, k, v)?`, which also divides the scores by the root of the width. Without that: `g.einsum("qd,kd->qk", [q, k])?`, `g.exp(g.log_softmax(s)?)?` and `g.einsum("qk,kd->qd", [p, v])?` | attention with gradients |
| a running mean and variance beside batch normalization | in a graph, `g.batch_norm(x, [0])?` while training and `g.batch_norm_saved(x, mean, variance)?` afterwards. [Guide](TRAINING.md#use-batch-normalization) | batch normalization while training and afterwards |
| slopes for a normalized input `(x[i][j] - mean[j]) / sd[j]` | in a graph, `g.div(g.sub(x, mean)?, g.stddev_axis(x, 0)?)?` | gradient of standardized columns |
| filling an array from a random generator | `Tensor.normal(shape, mut rng)?` | repeatable random start |
| a shuffled list of row numbers, cut into batches | `order = hematite.permutation(rows, mut rng)?`, then `x.take(0, order[at..end])?`. [Example](#shuffled-batches) | shuffled batches for training |
| rows picked at random, some more often than others | `x.take(0, hematite.weighted_choice(w, count, .Allow, mut rng)?)?`, or `hematite.choice(rows, count, .Never, mut rng)?` for equal chances | random rows by weight |

## Shuffled batches

Each round of training sees every row once, in a new order. The last batch can be smaller. `x` and `y` are tensors with one row for each sample.

```blood
for _ in 0..rounds {
    let order = hematite.permutation(rows, mut rng)?
    let at: u64 = 0
    while at < rows {
        let batch = order[at..std.num.min(at + size, rows)]
        let inputs = x.take(0, batch)?
        let targets = y.take(0, batch)?
        // Train on inputs and targets here.
        at += size
    }
}
```

## Larger examples

For a complete training loop with convolution, pooling and automatic gradients, see the
[convolutional digit reader](../examples/images). It saves both weight tensors in one safetensors file.
[Train a network](TRAINING.md) explains each step with a small text model.

For distances between two sets of points, see the complete
[nearest-type example](../examples/nearest.blood). Run it with
`blood run --release examples.nearest.main`.

## Before you replace a loop

- **Results can change in the last digits.** `.Sum` and `.Mean` compensate
  for rounding, and BLAS may reorder additions. If your tests compare exact
  bits with a plain left-to-right loop, keep the loop or agree on a tolerance.
- **Small fixed sizes rarely benefit.** Each view allocates its shape and
  strides, so a 3 x 3 product in an inner loop is better as a fixed array.
  The first-party `math` package covers small geometry types.
- **`blas.Ref` is a reference, not a fast path.** It suits small products
  and tests. For large ones use `hematite.Portable`, or a native provider if
  the application allows FFI. See [Choosing a backend](../README.md#choosing-a-backend).
- **Broadcasting stores the intermediate.** Pairwise distances between n
  and k points in d dimensions allocate n * k * d values, twice. For
  large inputs, process the points in batches.
- **Only f32 and f64 are supported.** Look at another library for integers or
  quantized model weights.
- **Check the compiler.** CI covers Blood 0.0.30.
