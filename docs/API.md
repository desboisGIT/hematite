# Working with Hematite

The package exports two kinds of array. `hematite.Tensor` owns dense
row-major values. `hematite.View` borrows values and owns the metadata
needed to address them.

Every `View` method that reads an array also works on `Tensor`.
For example, `phase.cos().scale(-0.5)?.shift(0.5)?` has the same bits and
errors as calling each method on an explicit view. The call borrows the
elements. It makes no extra copy. Other array arguments still take views,
as in `x.sub(means.view())?`. Both inputs remain available.

A slice, selection or transpose borrows the tensor. Save the tensor first
if you need to keep the view. You can use `phase.cos().select(0, 0)?.sum()`
in one expression. Keep these distinctions in mind:

- `Tensor.reshape` changes the owner. Use `x.view().reshape(shape)?` for a borrowed result.
- `Tensor.as_slice` always returns a slice. A view may be strided, so its result is optional.
- `Tensor.strides` returns a `Vec<i64>`. Only a view stores strides to borrow.
- `View.from_slice` constructs a view and has no receiver.

Run `blood map --sig 'hematite.*'` to see the signatures in the version
you installed. The [centered Gram matrix](../examples/main.blood),
[interleaved samples](../examples/views.blood) and
[batched predictions](../examples/native/main.blood) are executable programs.
The [cookbook](COOKBOOK.md) has a tested recipe for most operations here.
Coming from NumPy? [Look up 100 common calls](NUMPY.md).

## Element types

An array holds `f32` or `f64`, named in its type: `Tensor<f64>`, `View<f32>`.
Name it once where you create an array, as in `Tensor.zeros<f32>([2, 3])?`.
Methods infer it from there. Operands of one operation share a type.
`v.convert<f64, f32>()` copies to the other type, rounding to nearest.
Values beyond the f32 range become infinite.

Arithmetic and matrix products run in the element type, and so do `exp`, `log`,
`sin` and `cos`. Other math functions, reductions, scans and statistics compute in
f64 and round once at the end. An f32 mean over a million values therefore does not
drift. With f32, memory halves and arithmetic uses twice the SIMD lanes.

## Getting data in and out

| Operation | Contract |
|---|---|
| `Tensor.from_vec(shape, move values)?` | Transfer a `Vec<T>` without copying elements. The vector is consumed even on a length error. |
| `View.from_slice(shape, values)?` | Borrow an existing buffer. Keep its owner in scope. |
| `Tensor.scalar(x)` | One value of shape `[]`. |
| `Tensor.zeros(shape)?`, `ones(shape)?`, `full(shape, value)?` | Allocate and fill a dense tensor. |
| `Tensor.eye(n)?`, `Tensor.iota(shape)?` | Identity matrix or zero-based linear indices in C order. Indices above 2⁵³ (f64) or 2²⁴ (f32) may round. |
| `v.zeros_like()`, `ones_like()`, `full_like(value)` | Dense tensor with the shape of a view. |
| `Tensor.arange(start, stop, step)?` | Integer half-open range stored as floats. The step defaults to 1. A step pointing away from the stop gives shape `[0]`. |
| `Tensor.linspace(start, stop, n, endpoint)?` | Evenly spaced values between finite bounds. The endpoint is included by default. One sample is the start. |
| `Tensor.uniform(shape, mut rng)?`, `normal(shape, mut rng)?` | Draw from [0, 1) or the standard normal using your own `std.rand` stream. The same seed gives the same values. More are under [random numbers](#random-numbers). |
| `Tensor.he_normal(shape, mut rng)?` | Starting weights for a layer followed by `relu`: normal, with standard deviation sqrt(2 / inputs). Two axes are `[inputs, outputs]`, the reverse of PyTorch. More are filters, `[outputs, channels, rows, columns]`, where inputs are channels × rows × columns. `.Rank` for fewer than two axes. |
| `Tensor.xavier_uniform(shape, mut rng)?` | Starting weights for a layer followed by tanh or sigmoid: uniform between plus and minus sqrt(6 / (inputs + outputs)). Same axes, and the outputs of a filter are also multiplied by rows × columns. `.Rank` for fewer than two axes. |
| `t.shape()`, `rank()`, `len()`, `is_empty()` | Borrow the extents, count axes, count elements, or test whether any extent is zero. Also available on views. |
| `t.get(indices)?`, `t.set(indices, value)?` | Read or write one element using exactly one signed index per axis. Views support reads. |
| `t.as_slice()`, `t.as_slice_mut()` | Borrow the dense buffer. For a mutable slice, bind the result to a local before writing an element. |
| `t.into_vec()` | Consume a tensor and return its owned dense buffer. |
| `v.as_slice()` | Return `.Some(xs)` for a contiguous logical interval and `.None` otherwise. |
| `v.to_tensor()` | Copy in logical C order to independent dense storage. |

Shapes and permutation entries are `u64`. Axes and coordinates are `i64`.
Axis `-1` is the final axis. Coordinate `-1` is the final element on its
axis. A scalar has one element and takes the index `[]`. Shape `[0]` has
no elements. The product of **nonzero** extents must fit in
`floor(i64.MAX / 8)`, even for empty arrays. This keeps strides and
byte counts representable across transforms. There is no library rank cap.
Applications should still impose memory and work limits on untrusted sizes.
Representability does not guarantee that the host can allocate a buffer.

## Random numbers

Each call takes your own `std.rand` stream. The same seed gives the same bits on every system.

```blood
let rng = std.rand.seeded(7)
let order = hematite.permutation(rows, mut rng)?
let batch = x.take(0, order[0..32])?
```

Orders and picks are a `Vec<i64>` of positions, which `take` and `cross_entropy` read directly.

| Call | Result | Random numbers used |
|---|---|---|
| `hematite.permutation(n, mut rng)?` | The positions 0 to n - 1 in random order, with the bits of `rng.shuffle` | Those of `rng.shuffle` |
| `hematite.choice(n, count, repeats, mut rng)?` | `count` positions from 0 to n - 1, each equally likely. `repeats` is `.Allow` or `.Never` | About one for each pick |
| `hematite.weighted_choice(weights, count, repeats, mut rng)?` | Positions of a vector of weights. A weight of 2 is picked twice as often as a weight of 1, and a weight of 0 never | `.Allow`: one for each pick. `.Never`: one for each weight |
| `Tensor.integers(shape, low, high, mut rng)?` | Whole numbers from `low` up to, but not including, `high`, each equally likely | One for each value, and very rarely more |
| `Tensor.exponential(shape, scale, mut rng)?` | Waiting times with mean `scale` | One for each value |
| `Tensor.gamma(shape, alpha, scale, mut rng)?` | Gamma distribution with mean `alpha * scale` | Varies |
| `Tensor.poisson(shape, mean, mut rng)?` | How many events happen if `mean` are expected | One for each value if the mean is below 10. From 10 it varies |
| `Tensor.binomial(shape, tries, chance, mut rng)?` | How many of `tries` succeed | One for each value if fewer than 10 successes or fewer than 10 failures are expected. Otherwise it varies |

- **Without repeats** the order of the picks is random too. `weighted_choice` with `.Never` picks one after the other, each time by the weights that are left.
- **Weights** need not add up to 1. They may have any size.
- **Whole numbers** are stored as f32 or f64. `integers` refuses a range with numbers that the type cannot hold exactly: beyond 2²⁴ in f32 and 2⁵³ in f64.
  Larger Poisson and binomial results are rounded.
- **f32** gets the f64 values, rounded once. A shorter array is the start of a longer one from the same seed.
- **Zero** is allowed: a scale, `alpha`, mean, chance or number of tries of zero gives only zeros. A chance of 1 gives `tries`.
- A value too large for the type becomes infinite, and one too small becomes zero. With an `alpha` below 0.001 about half of the f64 values or more are that small.
- **Errors.** `.InvalidBounds`: a negative, NaN or infinite setting, a chance above 1, a negative weight, or `low` not below `high`. `.NotFinite`: a NaN or infinite weight.
  `.ZeroWeight`: all weights are zero. `.EmptyInput`: a pick from nothing. `.Length`: more picks without repeats than there are positions, or positive weights.
  `.Rank`: weights with another number of axes than one. A refused or empty call uses no random numbers.

Some distributions need no function of their own:

- Normal with another mean and spread: `Tensor.normal(shape, mut rng)?`, then `scale` and `shift`. Log-normal: then `exp()`.
- Chi-square with k degrees of freedom: `Tensor.gamma(shape, k / 2.0, 2.0, mut rng)?`.
- Beta: `x / (x + y)` for two gamma arrays with scale 1. Dirichlet: a gamma array divided by its sum.
- True or false with a given chance: compare `Tensor.uniform` with it, or draw `binomial` with one try.

These numbers are not for secrets.

## Views

A view addresses each element at the base offset plus the sum of
`index × stride` over all axes. Strides are signed element counts exposed
by `v.strides()`. The constructor and transforms maintain the bounds.
A view has no write API. Obtaining and transforming views costs O(rank)
metadata and copies no element data. Prepare views once for repeated work.

| Transform | Behavior |
|---|---|
| `v.slice(axis, spec)?` | Keep the axis. Interpret `hematite.Slice` with optional signed `start` and `stop`, and signed `step` defaulting to 1. |
| `v.slices(specs)?` | Slice several axes in one call, with one `Slice` per axis from the first. Later axes stay whole. More slices than axes return `.Rank`. |
| `v.select(axis, index)?` | Fix a coordinate and drop its axis. |
| `v.permute(order)?` | Output axis i is input axis order[i]. Include every axis exactly once. |
| `v.transpose()?` | Swap the last two axes. Requires rank at least two. |
| `v.diagonal()?` | The main diagonal of the last two axes, as the new last axis. Its stride is the sum of theirs, or 0 for at most one value. Requires rank at least two. |
| `v.broadcast_to(shape)?` | Expand singleton and missing leading axes using zero strides. |
| `v.reshape(shape)?` | View the same contiguous interval with a new shape of equal volume. |
| `t.reshape(shape)?` | Change an owner's shape in place, preserving order and contents. |
| `v.expand_dims(axis)?` | Insert a singleton axis. A negative axis counts from the end of the result. |
| `v.squeeze()`, `v.squeeze_axis(axis)?` | Drop every singleton axis, or one named axis that must be a singleton. |
| `v.split(axis, parts)?` | A `Vec` of `parts` views of equal size along the axis, in order. An axis that does not divide evenly, or 0 parts, returns `.UnevenSplit`. |

Slice bounds are half-open and clipped as in Python. Use
`hematite.Slice { start: .Some(1), stop: .Some(-1) }` to drop the two
ends. `hematite.Slice { step: -1 }` reverses an axis. A negative step
with an omitted stop proceeds through index zero. An explicit stop of
`.Some(-1)` means the last element and excludes it. A singleton slice may
have zero stride regardless of the requested step.

`is_contiguous()` ignores singleton strides and returns true for empty
views. For a noncontiguous reshape, first call `to_tensor()` and then
reshape the owner. Never retain a view past its buffer's lifetime. End
all uses of a view before mutating its owner.

## Arithmetic and broadcasting

Shapes align from the right. A missing dimension is one. For each pair
of extents, equal sizes match, and one expands to the other size, including
zero. Thus `[2, 1, 3]` with `[4, 3]` gives `[2, 4, 3]`, and `[0, 3]` with
`[1, 3]` gives `[0, 3]`. Check compatibility without allocating values
with `hematite.broadcast_shape(left, right)?`.

- `x.add(y)?`, `x.sub(y)?`, `x.mul(y)?` and `x.div(y)?` allocate results.
  Use a scalar view to apply one value to every element. Division follows
  IEEE floating-point rules, including signed infinities and NaN.
- `x.scale(by)?` multiplies every element by one plain number and
  `x.shift(by)?` adds one plain number to every element. Both allocate a
  result of the same shape, with the same bits as `mul` or `add` with a
  scalar tensor. For f32 the number is first rounded to the nearest f32,
  exactly as a scalar tensor would hold it, and the arithmetic then stays
  in f32.
- `x.maximum(y)?` and `x.minimum(y)?` take the larger or smaller value of each pair.
  NaN in either input gives NaN, and −0 counts as smaller than +0.
- `x.hypot(y)?` computes the elementwise hypotenuse, `sqrt(x*x + y*y)`,
  with broadcasting. It uses a scaled calculation to avoid intermediate
  overflow when the result is representable. `hypot(infinity, NaN)` is infinity.
- `x.apply_into(.Add, y, mut out)?` writes to existing, independent storage.
  The available operations are `.Add`, `.Sub`, `.Mul` and `.Div`.
  The output shape must match the broadcast result exactly. Validation
  happens before writes.
- `t.apply(.Add, y)?` updates the tensor `t` itself, like `t += y`, with the same four
  operations. `y` broadcasts to the shape of `t`, and the result has the same bits as
  `add`, `sub`, `mul` or `div`. If `t` would have to change its shape, the call returns
  `.OutputShape`. Shapes that don't fit at all return `.Broadcast`. A refused call changes
  nothing. It allocates nothing for any layout of `y`. The compiler refuses `t.apply(.Add, t.view())?`.
  When both values are NaN, which of the two NaNs you get is not specified, as for `add`.
- Equal-shape contiguous arithmetic with prepared views and a reused
  destination has a zero-allocation test. Broadcasting can allocate stride
  metadata. Unit, reversed and repeated values use four-lane SIMD where
  possible. Short tails and irregular strides use scalar indexing.

## Joining arrays

`hematite.concatenate([t.view(), u.view()], axis)?` joins tensors `t` and `u`
along an existing axis. All other axes must match. `hematite.stack`
takes the same arguments and joins equal shapes along a new axis. The axis
defaults to 0. Placing a named view in the list moves it, so take fresh
views from the owners as shown. Both copy their inputs
and need at least one. Check every input before allocating the result.

## Repeating and rolling

| Operation | Result |
|---|---|
| `v.repeat(axis, count)?` | Each position along the axis `count` times in a row, as `np.repeat` with one number. |
| `v.tile(counts)?` | The whole array `counts[i]` times along axis i. The counts line up with the last axes. Missing counts are 1, and extra counts add leading axes, as in `np.tile`. |
| `v.roll(axis, shift)?` | Every position moved by `shift`, toward the end if it is positive. What leaves one end comes in at the other. The shift may be negative or larger than the axis. |

All three copy, and axes may be negative. `repeat` and `roll` always take an axis, while NumPy works on the flattened
array if none is given. A count of 0 gives an empty axis. `repeat` and `tile` return `.ShapeOverflow`
before they allocate if the result is too large.

## Elementwise math

`abs`, `sqrt`, `exp`, `expm1`, `log`, `log1p`, `sin`, `cos`, `tan`, `tanh`,
`sinh`, `cosh`, `asin`, `acos`, `atan`,
`floor`, `ceil`, `round`, `sign` and `pow(exponent)` return a new tensor
of the same shape and cannot fail.

`floor` rounds toward negative infinity. `ceil` rounds toward positive
infinity. `round` rounds to the nearest integer, with halfway values
rounded to even. `sign` returns −1, 0 or 1 for negative, zero or positive
inputs, and NaN for NaN.

Invalid inputs follow IEEE rules. The square root or logarithm of a negative
number is NaN, and the logarithm of zero is negative infinity. `pow` with
an exponent of 0.5 maps negative infinity to positive infinity, while
`sqrt` gives NaN.

`exp`, `log`, `log1p`, `sin`, `cos`, `tan` and `pow` have an error limit of one
unit in the last place for finite results, also in graphs. The unit is the
spacing at the rounded exact result in the output type. The same input has the
same bits in a dense array, a strided view and a scalar tail. For f32,
`exp`, `expm1`, `log`, `log1p`, `sin`, `cos`, `tan`, and `pow` with exponents `2.0`, `1.0` and `-1.0`
compute in f32. The other math functions compute in f64 and round once.

`pow(2.0)`, `pow(1.0)` and `pow(-1.0)` take direct paths in the element type:
`x * x`, a copy of `x`, and `1 / x`. They match those operations bit for bit,
including NaN, infinities, signed zeros, subnormals and overflow. For `f64`,
`pow(2.0)` therefore gives the correctly rounded square, which can differ in
the last bit from `exp(2 log(x))`. Other exponents keep the `pow` curve path.

The SIMD kernels cover these inputs. Blood's scalar functions compute the
rest in f64, including infinities and NaNs.

| Function | f64 | f32 |
|---|---|---|
| `exp` | [-708, 708] | [-87, 87] |
| `expm1` | up to 709 | up to 88 |
| `log` | positive normal values | positive normal values |
| `sin`, `cos`, `tan` | [-8192, 8192] radians | [-8192, 8192] radians |
| `log1p` | above -1 | above -1 |
| `pow(y)` | all inputs for `2`, `1`, `-1`; normal x with abs(y log(abs(x))) up to 708 otherwise | the same, and subnormal x |

Overflow of `exp` gives positive infinity. Sine, tangent, `expm1` and `log1p` preserve the
sign of zero. Cosine of either zero is one.

`tanh`, `sinh`, `cosh`, `asin`, `acos` and `atan` are accurate within two
units in the last place and round once for f32. `asin` and `acos` return NaN
outside [-1, 1].

`v.clip(low, high)?` limits values to an inclusive range and keeps NaNs.
NaN or reversed bounds return `.InvalidBounds`.

## Scores and losses

`v.log_softmax(axis)?` is the logarithm of the softmax along an axis, by default the last. Large scores are safe: `[0, 1000]`
gives `[-1000, 0]`. `scores.cross_entropy(classes)?` takes one row of scores per sample and returns the mean over the rows of minus the
log-softmax at the class of that row.

```blood
let logs = scores.log_softmax()?
let loss = scores.cross_entropy([2, 0, -1])?
```

- Results close to zero keep their digits. Everything is computed in f64 and rounded once.
- The loss is finite whenever the exact mean fits the element type, even if the loss of one row does not.
- A NaN makes its own row NaN, and so does a largest score that is infinite. A score of negative infinity below a finite one stays
  negative infinity and has probability zero.
- Classes are column positions and may be negative, as in `take`. One outside the columns returns `.Index`.
- `cross_entropy` returns `.Rank` for anything but a matrix, `.Length` for a wrong number of classes and `.EmptyReduction` for no rows.

## Images

`x.conv2d(filters, stride, padding)?` slides filters over a batch of images. `stride` is 1 and `padding` is 0 unless you give them.

```blood
let y = x.conv2d(filters.view(), 1, 1)?
```

| Array | Shape |
|---|---|
| images | `[batch, channels, height, width]` |
| filters | `[outputs, channels, rows, columns]` |
| result | `[batch, outputs, down, across]`, with `down = (height + 2 * padding - rows) / stride + 1` rounded down, and the same for `across` |

- Filters are not flipped, as in PyTorch. There is no bias. Add one of shape `[outputs, 1, 1]` to the result.
- One `stride` and one `padding` count for both axes. Padding is zeros on all four sides. They take part in the sums, so zero padding
  times an infinite weight is NaN.
- When the stride leaves pixels over at the bottom or the right, they are not used.
- Any view works. An empty batch gives an empty result.
- It needs a `blas` provider, like a matrix product. The patches of one image at a time are copied into a matrix, which takes
  `channels * rows * columns * down * across` elements of memory.
- `.Rank`: an array without four axes. `.Contraction`: different numbers of channels. `.ZeroStep`: a zero stride.
  `.WindowSize`: a filter without rows or columns, or larger than the padded image. `.ShapeOverflow`: a result, padding or patch matrix that is too large.
- Products are added in the element type, as in `matmul`. The rounding error grows with the number of terms: at most about 6e-8 times that
  number in f32, relative to the sum of absolute terms. For a filter gradient, the terms also run over all places and images. Use f64 when that matters.

`x.max_pool2d(size, stride)?` replaces each square of `size` by `size` pixels with its largest pixel, and `x.mean_pool2d(size, stride)?`
with its mean. Without a stride the squares lie side by side.

```blood
let half = images.max_pool2d(2)?
let dense = images.mean_pool2d(3, .Some(1))?
```

- Images are `[batch, channels, height, width]`. The result is `[batch, channels, down, across]`, with `down = (height - size) / stride + 1`
  rounded down, and the same for `across`.
- Rows and columns left over at the bottom and the right are dropped. There is no padding.
- NaN in a square gives NaN. The maximum of -0 and +0 is +0. Means are compensated sums, rounded once. Both follow `reduce`.
- Any view works. An empty batch gives an empty result. No `blas` provider is needed.
- `.Rank`: an array without four axes. `.ZeroStep`: a stride of zero. `.WindowSize`: a size of zero, or larger than the image.

## Masks and selection

`x.compare(op, y)?` broadcasts two views and returns a `hematite.Mask`.
The operations are `.Eq`, `.Ne`, `.Lt`, `.Le`, `.Gt` and `.Ge`. NaN is
unequal to everything, including itself. `x.is_nan()` and `x.is_finite()`
classify values.

`a.allclose(b, rtol, atol, equal_nan)?` returns true when every broadcast
pair satisfies `|a - b| <= atol + rtol * |b|`. The defaults are
`rtol = 1.0e-5`, `atol = 1.0e-8` and `equal_nan = false`.
The relative tolerance is measured against `b`, so swapping the inputs
can change the result. Equal infinities are close; a finite value and
an infinity are not. NaNs compare false unless `equal_nan` is true.
Two empty arrays are close. If the difference is larger than the
largest f64, it counts as infinite, and so does such a tolerance, as in NumPy. Negative, NaN or infinite tolerances give
`.InvalidBounds`.

Build a mask from your own booleans with
`Mask.from_vec(shape, move values)?`.

| Mask operation | Result |
|---|---|
| `m.where(yes, no)?` | A tensor that takes `yes` where the mask is true and `no` elsewhere. All three broadcast. The value not chosen has no effect, even if it is NaN. |
| `a.and(b)?`, `a.or(b)?`, `a.xor(b)?` | A mask that is true where both, at least one or exactly one of two masks is true. Shapes broadcast. |
| `m.not()` | A mask that is true where `m` is false. |
| `m.any()`, `m.all()`, `m.count_true()`, `m.len()` | Summaries over all entries, and their number. For an empty mask `any` is false and `all` is true. |
| `m.any_axis(axis, dims)?`, `m.all_axis(axis, dims)?` | A mask with one entry per group. Pass `.Keep` to retain the axis. For an empty group `any_axis` is false and `all_axis` is true. |
| `m.count_true_axis(axis, dims)?` | The number of true entries in each group, as `Indices`. |
| `m.flatnonzero()` | The row-major positions of the true entries, in rising order, as `Indices` with one axis. |
| `m.nonzero()` | The same entries as positions along each axis: a list with one `Indices` for each axis. |
| `m.shape()`, `m.get(indices)?`, `m.as_slice()` | Read the shape, one entry or all entries in row-major order. |

`flatnonzero` and `nonzero` say where the values are that `select_where` copies, in the same order, like the NumPy functions of these names:

```blood
let x = hematite.Tensor.from_vec<f64>([2, 3], [5.0, 0.0, 7.0, 0.0, 0.0, 9.0])?
let m = x.compare(.Gt, hematite.Tensor.scalar<f64>(0.0).view())?
let flat = m.flatnonzero()   // 0, 2, 5
let along = m.nonzero()      // rows 0, 0, 1 and columns 0, 2, 2
let rows = x.take(0, along[0].to_i64())?
```

- The order is that of the array you compared, so a transposed or reversed view gives positions in that view.
- `take` reads `i64`, which `to_i64()` gives.
- A mask without a true entry, or without entries, gives positions of length 0. A mask without axes gives an empty list from `nonzero`, where NumPy gives an error.

## Selecting and writing

| Operation | Contract |
|---|---|
| `v.take(axis, positions)?` | Copy the listed positions in order. They may repeat and may be negative. |
| `v.take_along(axis, positions)?` | One value for each position of a `hematite.Indices`, each in its own group. See [Positions](#positions-differences-and-running-totals). |
| `v.keep(axis, mask)?` | Copy the positions where a one-dimensional mask is true. |
| `v.select_where(mask)?` | Every element whose mask value is true, in logical order, as one dimension. The mask has exactly the shape of the view. |
| `t.assign(slices, source)?` | Overwrite part of a tensor. Give one `Slice` per axis from the first. Later axes are taken whole. The source broadcasts to that shape. |
| `t.fill(slices, value)?` | Set the same kind of part to one value. |

All positions and shapes are checked before the first write, so a
refused call changes nothing.

## Reductions

`v.sum()` returns one element. `v.reduce(op)?` reduces all axes.
`v.reduce_axis(axis, op)?` drops one axis and returns a tensor. Pass
`.Keep` as the third argument to retain it as a singleton. For example,
the column means of a matrix `v` are `v.reduce_axis(0, .Mean, .Keep)?`.

| Operation | Empty group | Special values |
|---|---|---|
| `.Sum` | +0 | Compensated along an axis, and in lanes over a whole array (see below) |
| `.Mean` | `.EmptyReduction` | Compensated sum divided by group size |
| `.Min`, `.Max` | `.EmptyReduction` | NaN propagates. Min prefers −0 and max prefers +0. |

Reducing shape `[2, 0]` over axis 0 produces an empty vector because
there are zero groups. Over axis 1 there are two empty groups.
Compensation reduces lost low-order terms. It cannot guarantee correct
rounding, prevent overflow of an intermediate sum, or recover from it.
A finite mean can overflow if its numerator overflows. Opposite
infinities produce NaN. Only the functions whose names start with `nan_` leave NaN out.

`v.sum()`, `v.reduce(.Sum)?` and `v.reduce(.Mean)?` add the values in 16 separate lanes, which is much faster than one after the other.
With fewer than 64 values they add in order with compensation.

- **Same bits for every layout.** The lane of a value depends only on its position in the view. A transposed, reversed or sliced view gives
  the same bits as a dense copy of it. The last bit can differ from `reduce_axis` or `cumsum` over the same values, and from Hematite v0.5.1 or older.
- **f64.** Each lane is compensated, and so is the step that joins the lanes. If the result is not finite, the values are added again in
  order. So a sum overflows only if it also overflows in order. An array with NaN or infinities takes about a third longer than in v0.5.1, and a transposed one up to twice as long.
- **f32.** The lanes add in f64 without compensation and the result is rounded once. For n values the error before rounding is at most
  about n / 16 × 2^-53 times the sum of the absolute values. That is far below the last digit of an f32, unless the values cancel almost
  completely: with a million values, the absolute sum must be several thousand times the result before this error can reach half a unit in
  the last digit of an f32.
  For such data, use `v.convert<f32, f64>().sum()`, which is compensated.

### Norms

| Operation | Result |
|---|---|
| `v.norm(kind)` | One number for all values, whatever the shape. |
| `v.norm_axis(axis, kind, dims)?` | The norm of each group along one axis, as with `reduce_axis`. |

`kind` is `.L2` unless given: the square root of the sum of squares, for a matrix the Frobenius norm. `.L1` is the sum of the absolute values, and
`.Max` the largest absolute value.

- **No early overflow.** `.L2` adds plain squares first. If they overflow or are too small, it divides by the largest value and starts again. So values
  near 1e300 or 1e-300 give the right result if it fits. Only a result within rounding of the largest f64 can still become infinite.
- **Special values.** NaN gives NaN, also beside an infinity. Otherwise an infinity gives +infinity.
- **Empty groups** give 0, as in NumPy 2.6.
- **Same bits for every layout** in `norm`, as for `sum`. The last bit of `norm_axis` can differ between layouts.

### Without NaN

Put `nan_` before the name to leave NaN out. The arguments stay the same.

| Operation | As |
|---|---|
| `v.nan_sum()` | `sum` |
| `v.nan_reduce(op)?`, `v.nan_reduce_axis(axis, op, dims)?` | `reduce`, `reduce_axis` |
| `v.nan_variance(ddof)?`, `v.nan_stddev(ddof)?` | `variance`, `stddev` |
| `v.nan_variance_axis(axis, ddof, dims)?`, `v.nan_stddev_axis(axis, ddof, dims)?` | `variance_axis`, `stddev_axis` |
| `v.nan_median()?`, `v.nan_quantile(q)?` | `median`, `quantile` |
| `v.nan_quantile_axis(axis, q, dims)?` | `quantile_axis` |

- **Nothing but NaN.** A sum is +0. A mean, minimum, maximum, variance, standard deviation or quantile is NaN. This is not an error, so one empty column does not
  hide the results of the others. NumPy gives the same numbers, with a warning for all but the sum.
- **Empty groups** follow the function without `nan_`: a sum is +0, and the others return `.EmptyReduction`.
- **The divisor** is the count of numbers in the group minus `ddof`. If that is zero or less, the result is NaN. If `ddof` is not smaller than the group itself,
  NaN included, the call returns `.DegreesOfFreedom`, as `variance` does.
- **Infinities** are not left out. A variance with an infinity is NaN, and so is a sum of opposite infinities.
- **Bits.** Without a NaN in the array, every result has the bits of the function without `nan_`. With NaN, each group along an axis has the bits that
  `reduce_axis`, `variance_axis` or `stddev_axis` give for the numbers that remain, in both types. Over a whole array a NaN keeps its place in the lanes, so
  `nan_sum()` has the bits of `sum()` after each NaN became zero. This can differ in the last digit from `sum()` over the numbers that remain. The same
  holds for the whole mean, variance and standard deviation. A quantile always has the bits that `quantile` gives for the numbers that remain.

### Products

`v.product()` multiplies all values, and `v.product_axis(axis, dims)?` those of each group. An empty product is 1.

- **Order and rounding.** Values are multiplied one after the other in logical order, in f64 for both types, and an f32 result is rounded once at the end.
  Each step rounds once, so for n values the relative error is at most about n × 1.1e-16, plus the rounding to f32. Both functions give the same bits for the
  same values.
- **Range.** Only the finished product can overflow or underflow, not a step before it. The product of 1e200, 1e200 and 1e-300 is 1e100, where NumPy gives
  infinity. If no step leaves the range of f64, the result has the bits of a plain loop. A result too small for a normal f64, below 2.2e-308, is rounded once more
  and can differ from it in the last digit.
- **Special values.** NaN propagates, and zero times infinity is NaN. A zero makes any finite product zero, with the sign that the factors give it.

### Reductions on several threads

Hematite never starts a thread. To reduce large arrays on several threads, copy [one file](../examples/reductions.blood) into your program:

```blood
provide { std.tasks.PoolTasks } {
    let total = reduce(x.view(), .Sum, 4)?
    let means = reduce_axis(x.view(), 0, .Mean, 4)?
}
```

Your program needs the `.Scheduler` capability. The last argument is the largest number of threads, and it never changes a bit of the result.
Arrays with fewer than 262,144 values stay on the calling thread.

- **`reduce_axis`** gives the same bits as `v.reduce_axis`. Each thread takes some of the groups. An array with one axis has one group, so it stays on one thread.
- **`reduce` with `.Min` or `.Max`** gives the same value as `v.reduce`.
- **`reduce` with `.Sum` or `.Mean`** adds blocks of 32,768 values and then joins them in order. **With more than one block, the last digit can differ from
  `v.sum()` and `v.reduce(.Mean)?`**, for any number of threads. Every layout of the same values still gives the same bits.

The file uses three functions, which you can also call yourself:

| Call | Result |
|---|---|
| `v.block_count()` | Number of blocks: one for every 32,768 values in row-major order, and one for the rest |
| `v.reduce_block(op, index)?` | A `hematite.Block`, the result of one block before rounding |
| `v.reduce_blocks(op, blocks)?` | The result for the whole array. Pass all blocks of the same view in the order of their indices, made with the same `op`. |

A block adds like `sum()`, in 16 lanes. In f64 it keeps its correction, so the error has the same form as that of `sum()`: a value that one block loses to rounding still reaches
the result. In f32 the error before rounding is at most about 2,100 × 2^-53 times the sum of the absolute values.
A wrong index gives `.Index` and a wrong number of blocks `.Length`. An empty array has no blocks.
If a joined sum is not finite, `reduce_blocks` adds all values again in order on the calling thread. So a sum overflows only if it also overflows in order, but
threads do not help much for arrays with NaN or infinities.

## Statistics

Observations are rows and variables are columns.

| Operation | Result |
|---|---|
| `v.variance(ddof)?`, `v.stddev(ddof)?` | One value over all elements. |
| `v.variance_axis(axis, ddof, dims)?`, `v.stddev_axis(axis, ddof, dims)?` | One value per group. Pass `.Keep` to retain the axis. |
| `v.median()?`, `v.quantile(q)?` | One value over all elements. `q` goes from 0, the smallest value, to 1, the largest. |
| `v.quantile_axis(axis, q, dims)?` | One value per group. Pass `.Keep` to retain the axis. |
| `v.average(weights)?` | The weighted mean of all values. The weights have the shape of `v`. |
| `v.average_axis(axis, weights, dims)?` | One weighted mean per group. The weights have one value for each position along the axis, or the shape of `v`. |
| `v.covariance(ddof)?`, `v.correlation()?` | A symmetric matrix over the columns of a matrix. |
| `v.covariance_blas(ddof)?`, `v.correlation_blas()?` | The same, using your BLAS provider for the products. Much faster on large inputs with a native provider. |

**The divisor differs by default.** Variance and standard deviation divide by
n, as NumPy does. Pass 1 for the sample estimate. Covariance divides by
n − 1. At least one more sample than `ddof` is needed, otherwise the
call returns `.DegreesOfFreedom`. No samples at all is `.EmptyReduction`.

Values are shifted and scaled before squaring. Small spreads around a large
offset survive, and a standard deviation can be finite when the variance
overflows. A NaN or infinity affects only its own column. A constant
column has zero variance and NaN correlations. Default products are
compensated. The BLAS versions can differ in the last digits, but their
diagonal is identical.

`variance` and `stddev` over at least 64 values add in the lanes of `sum()`, for the mean and for the squared distances from it. Every
layout of the same values gives the same bits. In f64 the lanes are compensated. The last digits can differ from Hematite v0.5.1 or older,
and from `variance_axis` or `stddev_axis` over the same values. If the squares overflow or underflow, the values are scaled and added in order as before.

A quantile between two values is interpolated, with the default method of `np.quantile`. For n values, `q` stands for position
q × (n − 1) in sorted order. Groups are copied and sorted in f64, so the input never changes and an f32 result is rounded once. A group with a NaN gives
NaN, unless you use the functions [without NaN](#without-nan). Infinities are ordinary values: a point
between a number and an infinity gives that infinity, and one between −∞ and +∞ gives NaN. A `q` outside 0 to 1, or NaN, returns `.InvalidBounds`, and no
values at all is `.EmptyReduction`.

NumPy 2.6.0 differs in two cases. `np.quantile([1, 2, inf], 0.5)` is NaN, and here it is 2. Between two finite values so far apart that their difference
overflows, NumPy can give an infinity, and here the result is finite.

A weighted mean is the sum of value × weight divided by the sum of the weights.

- **Weights** need not add up to one, and may be negative. If they add up to zero, the call fails with `.ZeroWeight`. One such group is enough, as in NumPy.
  This is the sum after rounding: positive and negative weights that nearly cancel can round to zero or miss it.
- **NaN and infinity** act as in ordinary arithmetic. A weight of zero does not hide them, because 0 × NaN and 0 × infinity are NaN.
- **Empty.** A group without values gives `.EmptyReduction`. NumPy raises an error or gives NaN with a warning. No groups give an empty result.
- **Rounding.** `average` adds as `sum()` does, so with equal weights of 1 it has the bits of `reduce(.Mean)`. `average_axis` adds each group in order. f64 sums are
  compensated, and f32 values add in f64 without compensation and round once. Every layout of the same values gives the same bits.
- A wrong number of weights along the axis gives `.Length`, and another shape `.Rank` or `.Broadcast`.

## Interpolation and convolution

| Call | Result |
|---|---|
| `x.interp(positions, values)?` | The value at each point of `x`, on straight lines between the known points. The result has the shape of `x`. |
| `a.convolve(v, mode)?` | The sums of products while the reversed `v` slides over `a`. All places by default. |
| `a.correlate(v, mode)?` | The same without reversing `v`. Only places of complete overlap by default. |

```blood
let y = x.interp(positions.view(), values.view())?
let smooth = signal.convolve(filter.view(), .Same)?
```

**Interpolation.** `positions` and `values` are vectors of the same length.

- Before the first and after the last position the result is the first or last value. NaN in `x` gives NaN.
- The positions must increase strictly. Repeated, decreasing or NaN positions give `.InvalidBounds`, also when `x` is empty. NumPy does not check this and returns
  meaningless values. The first and last position may be infinite.
- No known points give `.EmptyInput`, and two different lengths `.Length`.
- Between finite points the result is always finite, also if their distance or the slope overflows. NumPy can give an infinity or a wrong value there.
- With a single known point NumPy 2.6.0 ignores a NaN in `x`. Here the result is NaN.
- `left`, `right` and `period` are left out. NumPy returns f64 for f32 arrays, and here the result is f32.

**Convolution and correlation.** Both inputs are vectors. For lengths m and n, `hematite.Overlap` names the places in the result:

| Mode | Places | Length |
|---|---|---|
| `.Full` | Wherever the two overlap | m + n − 1 |
| `.Same` | The middle of `.Full` | max(m, n) |
| `.Valid` | Where the shorter one lies completely inside the longer one | max(m, n) − min(m, n) + 1 |

- If there are two middles, `.Same` takes the one that NumPy takes.
- Products are added in f64 in the order of the shorter input, without compensation, and rounded once. If both have the same length, it is the order of `v`,
  so `a.convolve(v)?` and `v.convolve(a)?` can then differ in the last digit. The bits of a place do not depend on the mode or the
  layout. NumPy adds f32 values in f32.
- NaN and infinity reach every place that they overlap, and no other.
- An empty input gives `.EmptyInput`, more than one axis `.Rank`, and a result that is too long `.ShapeOverflow`.
- The time grows with m × n. There is no version with a Fourier transform. For images see [`conv2d`](#images).

## Area under measured points

`v.trapezoid_axis(axis, step, dims)?` joins neighbouring points along an axis with straight lines and returns the area under each group. The points are `step`
apart. `v.trapezoid_axis_at(axis, positions, dims)?` takes their positions: one for each place along the axis, or one for each value of `v`.

- Each interval adds distance × (left + right) / 2, in order. f64 sums are compensated, and f32 values add in f64 and round once. Every layout gives the same bits.
- Fewer than two points have the area 0, as in NumPy.
- Positions need not increase. An interval that goes back counts as negative.
- NaN and infinity act as in ordinary arithmetic and affect only their own group.
- A wrong number of positions gives `.Length`, and another shape `.Rank` or `.Broadcast`. NumPy broadcasts other shapes.

## Positions, differences and running totals

`v.argmin()?` and `v.argmax()?` return a flat row-major position as u64.
`argmin_axis(axis, dims)?` and `argmax_axis(axis, dims)?` return
`hematite.Indices`. Its values are `u64`. It has `shape()`, `len()`, `get(indices)?`, `as_slice()`, which gives
a `[u64]`, and `to_i64()`, which copies the values to a `Vec<i64>`.
Ties give the first position. If a group contains NaN, the first NaN wins.
An empty group returns `.EmptyReduction`.

`v.diff(axis)?` subtracts each value from the next. `v.cumsum(axis)?` gives
compensated running totals of the same shape. Both default to the last axis.

`v.sort(axis)?` returns a new array with each group along the axis in rising order, and `v.argsort(axis)?` the positions of those values in
their group, as `hematite.Indices` of the same shape. Both default to the last axis. The input does not change.

- **NaN** comes last, after +∞, as in NumPy. A NaN in the result of `sort` can have other bits than in the input.
- **Ties** keep their order, like `kind="stable"` in NumPy. -0 and +0 are equal, so they keep their order too.
- An empty axis gives an empty result. An array without axes gives `.Axis`.

`v.take_along(axis, positions)?` turns such positions into values, as `np.take_along_axis` does:
`x.take_along(1, x.argmax_axis(1, .Keep)?)?` gives the largest value of each row, and `x.take_along(1, x.argsort(1)?)?` the sorted rows.
The same positions pick from another array of that shape, so the order of one array can sort a second one.

- The result has the shape of `positions`. That is the shape of `v`, except along the axis, where any number of positions may stand.
- Another number of axes gives `.Rank`, another size `.Broadcast`, and a position outside the axis `.Index`. NumPy broadcasts other shapes.

To copy whole rows or columns instead, `take` reads `i64`: `x.take(1, best.to_i64())?` with `best` from `x.argmax_axis(1)?`.

`sorted.searchsorted(values, side)?` finds where values belong in a sorted vector, as `np.searchsorted` does. It returns `hematite.Indices` in the shape of
`values`. Each number says how many values of `sorted` stand in front of that place.

```blood
let edges = hematite.Tensor.from_vec<f64>([4], [0.0, 1.0, 1.0, 3.0])?
let x = hematite.Tensor.from_vec<f64>([3], [0.5, 1.0, 9.0])?
let first = edges.searchsorted(x.view())?          // 1, 1, 4
let after = edges.searchsorted(x.view(), .Right)?  // 1, 3, 4
```

- **Equal values.** `hematite.Side` says on which side of them the place is. `.Left`, the default, is before them and `.Right` after them. -0 and +0 are equal.
- **NaN** is larger than every number, which is where `sort` puts it, and equal to another NaN.
- **The order is not checked,** because that would take longer than the search. If `sorted` is not in rising order, the results lie between 0 and its length
  but mean nothing. Sort it first with `sort`.
- `.Rank`: `sorted` has more or fewer than one axis. For a single number, pass `hematite.Tensor.scalar<f64>(x).view()` and read the result with `get([])?`.

## Unique values and sets

These look at all values of an array, whatever its shape, and none of them can fail. Except for `isin`, the result has one axis, smallest value first.
The two arrays need not have the same shape.

| Call | Result |
|---|---|
| `v.unique()` | Each value once |
| `v.unique_counts()` | A `hematite.UniqueCounts` with `values`, as from `unique`, and `counts`, a `hematite.Indices` that says how often each occurs |
| `a.intersect1d(b)` | Each value that is in both |
| `a.union1d(b)` | Each value that is in at least one of them |
| `a.setdiff1d(b)` | Each value of `a` that is not in `b` |
| `a.isin(b)` | A `Mask` with the shape of `a`, true where the value is anywhere in `b` |

- **NaN.** Within one array all NaNs count as one value, which comes last. Between two arrays a NaN equals nothing: `intersect1d` never returns one,
  `isin` is false for it, and `setdiff1d` keeps the NaN of `a` even if `b` has one. `union1d` returns one NaN. These are the rules of NumPy.
- **Zeros.** -0 and +0 are one value. The result holds +0. NumPy may return either.
- Values must be exactly equal. Results of calculations can differ in the last digit, so in f64 `0.1 + 0.2` and `0.3` are two values.

## Counts of labels

`hematite.bincount(labels, classes)?` counts how often each whole number occurs in a list of `i64`, as `np.bincount` does. Number i of the returned
`hematite.Indices` is the count of label i.

```blood
let counts = hematite.bincount([1, 1, 2])?             // 0, 2, 1
let all = hematite.bincount([1, 1, 2], .Some(5))?      // 0, 2, 1, 0, 0
let wins = hematite.bincount(scores.argmax_axis(1)?.to_i64(), .Some(10))?
```

- Without `classes` the counts end with the largest label, and no labels give no counts. With it there are exactly that many, so classes without a label at
  the end count as zero.
- **Labels from outside.** Without `classes` a single large label decides how much memory the counts take. Pass `classes` for labels that you did not make yourself.
- `.Index`: a negative label, or one of `classes` or more. NumPy returns a longer result for the second. `.ShapeOverflow`: more counts than an array can have.

## Histograms

`v.histogram(bins, range)?` counts the values in bins of equal width, and `v.histogram_edges(edges)?` in bins that you choose. Both return a
`hematite.Histogram` with `counts`, a `hematite.Indices`, and `edges`, a tensor with one value more than there are bins.

```blood
let h = v.histogram(20)?
let fixed = v.histogram(4, .Some((0.0, 1.0)))?
let own = v.histogram_edges([0.0, 1.0, 10.0, 100.0])?
```

- `bins` is 10 unless you give it. Without a range the bins run from the smallest to the largest value.
- Bin i holds the values from edge i up to, but not including, edge i + 1. The last bin includes its right edge. The returned edges always decide,
  also for a value that lies exactly on an edge.
- Values outside the bins do not count. If the data contain NaN or infinity, give a range or your own edges.
  NaNs then do not count. Without a range or edges, Hematite cannot infer the bounds and returns `.NotFinite`.
- If the two ends are equal, they move by 0.5 to each side. Without a range, an empty array has bins from 0 to 1.
- Edges are computed in f64 and rounded once, so the last digits can differ from NumPy. A range may be wider than the largest number, which NumPy refuses.
- Your own edges may repeat and may be infinite.
- `.Length`: zero bins, or fewer than two edges. `.NotFinite`: no range, and NaN or infinity among the values. `.InvalidBounds`: a reversed or
  nonfinite range, edges that decrease or are NaN, or so many bins that two edges would be the same number.

## Fourier transforms

A Fourier transform says how much of each frequency a signal holds. For n values x[j], number k of the result is the sum of
x[j] × exp(-2πi j k / n). An inverse uses exp(+2πi j k / n) and divides by n. These are the default rules of `np.fft`.

Blood has no complex numbers, so they come as two tensors of the same shape in a `hematite.Complex`: `re` holds the real parts and `im` the imaginary parts.

```blood
let z = x.rfft()?
let strength = z.re.hypot(z.im.view())?
let hertz = Tensor.rfftfreq<f64>(n, 0.01)?
let back = z.irfft(n)?
```

| Call | Result |
|---|---|
| `x.rfft(axis)?` | The transform of real values, a `Complex`. The axis gets n / 2 + 1 numbers, rounded down. The others would only repeat these. |
| `z.irfft(n, axis)?` | Real values again, a tensor with n values along the axis |
| `z.fft(axis)?`, `z.ifft(axis)?` | The transform of complex values and its inverse, each a `Complex` of the same shape |
| `Tensor.rfftfreq(n, spacing)?` | The frequency of each number from `rfft`. With the seconds between two values as `spacing`, these are hertz. |
| `Tensor.fftfreq(n, spacing)?` | The same for `fft`. The second half holds the negative frequencies. |

- The axis is the last unless you give it. `spacing` is 1 unless you give it.
- **Your own complex values.** Write `Complex { re, im }` with two tensors. For a view, call `to_tensor()` first.
- **`irfft` needs n**, because the numbers for 8 and for 9 values have the same shape. The axis must have exactly n / 2 + 1 numbers. NumPy cuts off
  or fills up with zeros instead. The imaginary part of the first number, and for even n of the last, does not count, as in NumPy.
- **Several axes.** Call one after the other: `x.rfft(1)?.fft(0)?` is `np.fft.rfft2(x)` for a matrix, and `z.ifft(0)?.irfft(n, 1)?` goes back.
- **Any length** takes time proportional to n log n. Lengths with only small prime factors, such as 1000 or 1024, are the fastest. A prime factor above
  100 makes a transform several times slower.
- **Precision.** Everything is computed in f64 and rounded once, also for f32. In our tests, the error of each number of `fft` was at most (2 + log2(n)) × 2^-53 times
  the root of the summed squares of all n results in f64, and 2 × 2^-24 times that root in f32. NumPy's errors are about as large. Small numbers next to
  large ones therefore have fewer correct digits.
- **Layouts.** Every layout of the same values gives the same bits, and a line gives the same bits alone and among others.
- **NaN and infinity.** One of them makes every number of its own line NaN, and changes no other line. A line of one value is returned as it is.
  If the values are finite but a sum overflows, the result is infinite or NaN there. An inverse divides at the end, so its sums must fit too.
  Values below about 1e-300 lose digits.
- **Memory.** Besides the result, a call needs a few buffers of the length of a line, for up to four lines at once.
- `.EmptyInput`: no values along the axis, or n is 0. If another axis is empty, so is the result. `.Length`: `irfft` with a wrong number of numbers.
  `.Rank` or `.Broadcast`: `re` and `im` have different shapes. `.InvalidBounds`: a `spacing` that is 0, NaN or infinite. `.Axis` and `.ShapeOverflow` as elsewhere.

## NumPy files

`Tensor.from_npy(bytes)?` reads one array and `v.to_npy()?` writes one. The
library works on bytes, so your application decides about file access.
Only NPY version 1.0 with little-endian f32 or f64 values in C order, matching the type you ask for, is
supported. Anything else returns `.UnsupportedNpy`, and damaged input returns
`.InvalidNpy` before memory is allocated for values. Every bit is preserved,
including NaN payloads. No Python objects are ever decoded. From NumPy,
save with `np.save(path, np.ascontiguousarray(x, dtype="<f8"))`. This also works for
whole numbers and booleans, such as class labels. f64 holds whole numbers exactly up to 2⁵³.

### Several arrays in one file

An `.npz` file holds several arrays, each with a name. `np.savez` and `np.savez_compressed` write such files, and `np.load` opens them.

| Call | Result |
|---|---|
| `hematite.npz_names(bytes)?` | The names of all arrays, also of those with a type that Hematite does not support |
| `Tensor.from_npz<f64>(bytes, "x")?` | The array with this name. The others may have any type. |
| `hematite.from_npz<f64>(bytes)?` | All arrays, as a list of `NamedTensor`. All must have the type that you ask for. |
| `hematite.to_npz(arrays)?` | The bytes of a file with the tensors of this list |

- **Order.** Arrays are written in the order of the list and returned in the order of the file.
- **Arrays.** Each one follows the rules for `.npy` files above, so an array that is not supported gives `.UnsupportedNpy`. A name that the file does
  not have gives `.UnknownName`.
- **Writing.** Files are not compressed. All dates are 1980-01-01, so the same tensors always give the same bytes. Repeated names, names with a zero
  character, and a last name that looks like a zip record give `.InvalidNpz`. A file of 4 GiB or more, or with 65,535 arrays or more, gives `.UnsupportedNpz`.
- **Reading.** Stored and deflate-compressed files, also with zip64 records. Encryption, other kinds of compression, and names in an old character set
  give `.UnsupportedNpz`. Files in the archive whose names do not end in `.npy` are left out.
- **Damaged files.** The list of arrays at the end of the file, every name and the checksum of every array are checked, and no two arrays may share bytes. Like NumPy, Hematite does not read the second copy of the sizes beside each array. Otherwise you get `.InvalidNpz`.
- **Memory.** Compressed data can be about a thousand times smaller than its array, also in an honest file of zeros. A large array is unpacked only if
  its header fits the size in the archive. If strangers send you files, limit the size of the file.

## Tables as text

`Tensor.from_text` reads a table of numbers, such as a CSV file, like `np.loadtxt`. `to_text` writes one, like `np.savetxt`. Both work in memory, so your
application reads and writes the file.

In `main`, skip one header line and write the numbers to a new file.
Catch the error to see the line and column of a bad number.
`Fs.read` returns bytes. Convert the text back to bytes for `Fs.write`.

```blood
let raw = std.sys.Fs.read("stations.csv")?
let data = hematite.Tensor.from_text<f64>(raw, ',', 1) catch {
    e => { std.sys.Stdio.write_out("$e\n")?; return }
}
let text = data.to_text()?
std.sys.Fs.write("numbers.csv", std.bytes.of_str(text))?
```

Use `missing` to replace empty fields, including fields containing only spaces or tabs between explicit separators.
For example, `hematite.Tensor.from_text<f64>(raw, ',', 0, .Some(std.f64.NAN))?` reads blank CSV cells as NaN.
With a space separator, runs of spaces and tabs remain one separator, so they do not create missing fields.
Use `data.nan_reduce_axis(0, .Mean)?` to get each column's mean without the missing numbers.

| Call | Result |
|---|---|
| `Tensor.from_text<f64>(text, separator, skip_rows, missing)?` | A matrix `[rows, columns]`, also for one row or one column. `text` is a `str` or bytes. The separator is `','`, `skip_rows` is 0, and `missing` is `.None` by default. A supplied f64 replacement is narrowed to the tensor's element type. |
| `v.to_text(separator)?` | A `str` with one line for each row of a matrix, or one value on each line for a vector. The separator is `','` by default. |

- **Separator.** One ASCII byte such as `';'` or `'\t'`. A space stands for any run of spaces and tabs, so aligned columns work. Letters, digits and
  `+ - . # "` give `.TextSeparator`, and so do line ends and bytes from 128.
- **Numbers.** Decimal numbers, `nan`, `inf` and `infinity`, with a sign and in any case. Each one is rounded once to the nearest f32 or f64. NumPy rounds to f64
  first, so its f32 can differ in rare cases. Numbers that are too large become infinite. Spaces and tabs around a number are ignored.
- **Missing fields.** Empty fields use `missing` when supplied, after trimming surrounding spaces and tabs. Without it, an empty field gives `.TextNumber`. This applies to leading, middle and trailing empty fields.
- **Lines.** LF and CRLF, with or without one at the end. A UTF-8 byte order mark at the start is ignored.
- **Left out.** Blank lines, and everything from `#` to the end of a line, as in NumPy. `skip_rows` counts every line, also blank ones and comments.
- **No numbers.** An empty text, or one with only comments or skipped lines, gives the shape `[0, 0]`. NumPy warns and gives no rows too. Check `is_empty()` if you need data.
- **Writing.** Each number has the fewest digits that read back to the same bits. A NaN is written as `nan`, without its sign and payload. An array without values gives an empty text.
- **Not supported.** Quoted text and columns of other types. For those use the `csv` package, as
  [the sensors example](../examples/sensors.blood) does.

| Error | Meaning |
|---|---|
| `.TextNumber { line, column }` | The text there is no number. Without `skip_rows`, a header gives line 1 and column 1. |
| `.TextColumns { line, expected, actual }` | This line has another number of columns than the first one with numbers. |
| `.TextSeparator` | The separator could be part of a number, a comment, a quoted text or a line end. |
| `.Rank { expected, actual }` | `to_text` got an array that is no vector and no matrix. |

Lines and columns are counted from 1. Lines are those of the file, so skipped and blank ones count. Columns are fields, not characters.

## Safetensors files

`to_safetensors(weights)?` turns the weights of [a model](#training-a-model) into the bytes of one file, and
`from_safetensors<f32>(bytes)?` reads them back. Python's `safetensors` package reads and writes the same files. This saves a
model and loads it again:

```blood
namespace demo

pub fn main() fails { std.sys.IoError, hematite.Error } {
    provide { std.sys.Host } {
        let weights: Vec<hematite.NamedTensor<f32>> = [
            hematite.NamedTensor { name: "slope", value: hematite.Tensor.ones<f32>([2, 3])? }
            hematite.NamedTensor { name: "offset", value: hematite.Tensor.zeros<f32>([3])? }
        ]
        std.sys.Fs.write("model.safetensors", hematite.to_safetensors(weights)?)?
        let loaded = hematite.from_safetensors<f32>(std.sys.Fs.read("model.safetensors")?)?
        for w in loaded { std.sys.Stdio.write_out("${w.name}: ${w.value.len()} values\n")? }
    }
}
```

- **Order.** Tensors are written in the order of the list and returned in the order in which the header names them, so your own files keep
  their order. Python's package sorts tensors by name. Compare names before you give its files to a graph or an optimizer.
- **Element types.** f32 and f64. One tensor of another type gives `.UnsupportedSafetensors`, also when it is f64 and you asked for f32. Read the
  file in its own type and use `convert`.
- **Names.** Any text, but no name twice, and not `__metadata__`. Writing such a list gives `.InvalidSafetensors`.
- **Metadata.** `__metadata__` may hold text for people or other programs. It is checked and skipped, and never written.
- **Bits.** Every bit is preserved, including NaN payloads. Scalars and empty tensors are fine.
- **Damaged files.** The whole header is checked before memory is allocated for values. Every byte must belong to exactly one tensor, and every size must
  fit its shape. Otherwise you get `.InvalidSafetensors`, or `.ShapeOverflow` for an impossible shape.
- **Limits.** A header of up to 100 MB, like Python's package, and 64 axes. Beyond them you get `.UnsupportedSafetensors`.

## Matrix products

`x.matmul(y)?` allocates the result. `x.matmul_into(y, mut out)?`
overwrites an independent owner with the exact result shape. Both require
`needs { blas.Blas }` and can fail with `hematite.Error` or `blas.Error`.
Use `?` to propagate both failures. The provider is chosen in the calling
application, usually in `main`.

| Input shapes | Result |
|---|---|
| `[k]` and `[k]` | `[]` |
| `[m, k]` and `[k]` | `[m]` |
| `[k]` and `[k, n]` | `[n]` |
| `[..., m, k]` and `[..., k, n]` | Broadcast leading shapes, then append `[m, n]`. |

Scalar operands are invalid. An empty contraction writes zeros, including
when the destination previously contained NaNs. Each dense, row-padded or
transposed block can go directly to DGEMM. Other layouts pack into scratch
buffers reused across batches. BLAS kernels may reassociate sums, fuse
operations or differ on exceptional values. Use tolerances for finite
results. A provider failure may leave earlier batches written.

**Portable** — Add `blas` directly to an application that names the service.
Use `provide { hematite.Portable }`, or `provide { blas.Ref }` for small jobs as in
the [portable example](../examples/main.blood).

**Native** — Add `blas.cblas` with `--allow-ffi` only in a trusted root
application. Use `provide { blas.cblas.Sys, blas.cblas.Live }` at the
authorized root, as in the [native example](../examples/native/main.blood)
and its [manifest](../examples/native/package.blood). This links Accelerate
on macOS and LP64 OpenBLAS on Linux. Debian and Ubuntu provide the latter
in `libopenblas-dev`. Dimensions and leading dimensions passed to CBLAS
must fit signed 32-bit integers. Native code executes with the process's
privileges. There is no implicit provider switch or automatic fallback.

### Einsum

`hematite.einsum(text, views)?` names the axes of one or two arrays with letters, and those of the result after `->`. A letter missing from the
result is summed. A letter used twice in one input takes the diagonal.

```blood
let product = hematite.einsum("ij,jk->ik", [a.view(), b.view()])?
let batches = hematite.einsum("bij,bjk->bik", [x.view(), y.view()])?
let trace = hematite.einsum("ii->", [a.view()])?
```

- **Text.** Letters from `a` to `z` and `A` to `Z`, where case matters. Spaces are ignored. The result always comes after `->`, and may be empty for one
  number. Its letters must be in an input, each once. The list takes fresh views, as in `concatenate`.
- **Left out.** `...`, a result that is not written, three or more inputs, and an axis of size 1 that stands for a longer one. NumPy accepts these.
- **Provider.** It needs a `blas` provider, like `matmul`, even for a text without a matrix product. The text is only read when the program runs, so the
  compiler cannot know whether it needs one.
- **Empty arrays** follow NumPy. A sum over a letter of size zero is +0.

The text alone decides which of these rows applies, never the sizes or strides:

| Text | Sums |
|---|---|
| No letter is summed, as in `ij->ji` or `i,j->ij` | None. One input is copied with its bits. Two inputs have the bits of `mul`. |
| One input | Compensated, as `reduce_axis` for one summed letter and as `sum()` for several or for an empty result. |
| Two inputs, and a summed letter is in only one, as `i` in `ij,jk->k` | That input is first summed over it as above and rounded to the element type. Then the other rows apply. |
| Two inputs with the same letters, as in `i,i->` or `bi,bi->b` | Products in f64, added like `sum()`: compensated in f64, and rounded once in f32. |
| Any other text, as `ij,jk->ik` or `ij,j->i` | A matrix product by your provider in the element type, with the rounding of `matmul`. |

NaN and infinities follow the same steps. When a letter is summed first, zero times infinity can drop out: `i,j->j` for `[0, 1]` and `[inf]` gives infinity,
where NumPy gives NaN. The result is never finite in such a case. The first sum can also overflow.

Matrix products use the strides of the inputs when the letters of a group lie next to each other in memory, and a copy otherwise. A result whose letters are
in another order than batch, rows, columns is copied once more.

| Error | Meaning |
|---|---|
| `.EinsumText { at }` | The text breaks a rule at byte `at`, counted from 0. Without `->` this is its length. |
| `.EinsumOutput { at }` | The letter of the result at byte `at` is in no input, or appears twice. |
| `.EinsumInputs { expected, actual }` | The text names another number of inputs than the list has. |
| `.Rank { expected, actual }` | An input has another number of axes than letters. |
| `.EinsumSize { input, axis, expected, actual }` | This axis has another size than an earlier axis with the same letter. Both are counted from 0. |
| `.ShapeOverflow` | The result is too large. |

### Choosing a provider

| Provider | Use it for |
|---|---|
| `blas.Ref` | Small products, and a simple reference to compare with. |
| `hematite.Portable` | Larger products without FFI. Pure Blood with SIMD, one thread. It implements all of Blood's `blas.Blas`, so programs without Hematite arrays can use it too. |
| `blas.cblas.Live` | The fastest products, through Accelerate or OpenBLAS in a trusted application. |

Providers add in different orders, so results can differ in the last digits.

**Several threads.** Hematite never starts a thread. To use several for large products, copy
[one file](../examples/threads.blood) into your program. It gives the same bits as `Portable`:

```blood
provide { std.tasks.PoolTasks, Threads(4) } { x.matmul(y)? }
```

Your program needs the `.Scheduler` capability. On an Apple M4, four threads multiplied two 1024 × 1024 f64 matrices in 13.4 ms instead
of 44.6 ms ([all sizes](../benchmarks/README.md#products-on-several-threads)). Products with 64 rows or fewer stay on the calling thread.

## Gradients

A `Graph<T>` records operations as they run and gives the gradient of the result.

```blood
let g = hematite.Graph.new<f64>()
let x = g.input(point.view())
let loss = g.sum(g.mul(x, x)?)?
let number = g.value(loss)?.get([])?
let slopes = g.gradient(loss, [x])?
let slope = g.value(slopes[0])?
```

`input` copies an array into the graph and returns a `Node`, a small handle. `value` returns a borrowed `View`.
A scalar loss has no axes, so read it with `get([])?`. A view's `as_slice()` returns an option because the values may be far apart in memory.
`add`, `sub`, `mul`, `div`, `sum`, `reduce`, `reduce_axis` and `matmul` work like the array methods of the same name. Use `neg(x)` to change signs and `pow(x, exponent)` for a fixed exponent.
`scale(x, by)` and `shift(x, by)` multiply or add one plain number, as the array methods do; the number has no
gradient of its own, and for f32 it is first rounded to the nearest f32.

`exp`, `expm1`, `log`, `log1p`, `sqrt`, `sin`, `cos`, `tan`, `tanh`, `sinh`,
`cosh`, `asin`, `acos`, `atan` and `abs` each take one node and return a node
of the same shape. Angles are in radians. `asin` and `acos` return NaN outside
[-1, 1]; their slopes are infinite at either endpoint. `clip(x, low, high)`
takes fixed scalar bounds and rejects reversed or NaN bounds.
The six added smooth math methods differentiate through the graph, including
higher derivatives. For example, the slope of `tanh` is `1 - y * y`, where `y`
is its output.
`where(mask, yes, no)` copies a fixed `Mask` and broadcasts it with the two nodes. Only the selected branch receives
each slope. A singular derivative in an unselected branch contributes zero, even through nested operations.
The graph sums over broadcast axes to recover each input shape. For a masked matrix product it contracts each
batch first. A selected zero slope still multiplies its factor, including infinity or NaN. Unselected terms are
excluded even when that factor is nonfinite. The graph retains matrix-sized values and selection flags for
higher derivatives.

`log_softmax(x, axis)` and `cross_entropy(scores, classes)` give the same bits and errors as the array methods. `relu(x)` is the larger
of each element and zero. Its slope is zero at zero, and an element it switches off has gradient zero, even behind an infinite
or NaN slope. A NaN stays NaN and passes its slope through.

`conv2d(x, filters, stride, padding)` gives the same bits and errors as the array method, and has gradients for the images and the
filters. A pixel that no place uses has gradient zero, even behind an infinite or NaN slope. The gradient holds no copy of the patches.

`max_pool2d(x, size, stride)` and `mean_pool2d(x, size, stride)` give the same bits and errors as the array methods. The largest pixel of
a square gets its whole gradient. Of equal pixels the first in reading order gets it, as in `argmax`, but +0 counts as larger than -0. In a square with
NaN it goes to the first NaN. This differs from `reduce_axis`, where equal elements share the gradient. A mean gives each pixel an
equal part. Pixels that lost or were dropped have gradient zero, even behind an infinite or NaN slope.

`einsum(text, nodes)` gives the same bits and errors as [the function](#einsum), for one or two nodes. This is the core of attention:

```blood
let scores = g.scale(g.einsum("bqd,bkd->bqk", [q, k])?, 1.0 / width.sqrt())?
let mixed = g.einsum("bqk,bkd->bqd", [g.exp(g.log_softmax(scores)?)?, v])?
```

- The slope of each input is another `einsum`, so it uses the same matrix products.
- An element that no kept term uses has gradient zero, even behind an infinite or NaN slope. That holds for elements beside a diagonal, as in
  `ii->i`, and for all elements if a letter of size zero makes every sum empty.
- A term that a `where` leaves out does not count, even if its other factor is infinite or NaN. If a masked slope comes out infinite or NaN, its
  terms are added again one by one, which is slow.

`variance(x, ddof)`, `stddev(x, ddof)`, `variance_axis(x, axis, ddof, dims)` and `stddev_axis(x, axis, ddof, dims)` give the same bits and errors as
the array methods.

- The slopes use the distances from the mean, computed in f64 and rounded once. So a small spread around a large value keeps its digits, and a
  slope can be right even where the variance itself overflows.
- **Equal elements:** the slope of `stddev` at zero spread is 0, as in PyTorch. The mathematical slope does not exist there, and the formula alone gives NaN.
  Its second derivative is 0 there too. The slope of `variance` is 0 by its formula.
- These zeros are slopes of elements that take part. Behind an infinite slope they give NaN, as for `abs` at 0.
- **NaN and infinity:** a NaN makes all slopes of its group NaN. An infinity makes those of `stddev` NaN. For `variance` it gives an infinite slope to the finite
  elements of the group and NaN to itself. Other groups do not change.
- One kept result uses its whole group. A group without a kept result has gradient zero, even behind an infinite or NaN slope.

`cumsum(x, axis)` gives the same bits and errors as the array method. The slope of an element is the running total of the slopes from the end back to its
place. Elements after the last total that is kept have gradient zero, even behind an infinite or NaN slope.

`maximum(a, b)` and `minimum(a, b)` give the same bits and errors as the array methods, and broadcast.

- The element that wins gets the slope. The other one has gradient zero, even behind an infinite or NaN slope.
- Two equal elements get half of it each, as tied elements do in `reduce_axis`. Zeros of both signs are equal here.
- Where the result is NaN, both slopes are NaN, as in `reduce_axis`. A choice that leaves this result out makes them zero.
- `maximum` with zero gives a slope of one half at zero, where `relu` gives zero.

`layer_norm`, `batch_norm`, `batch_norm_saved`, `attention` and `dropout` are described in [layers for training](#layers-for-training).

`reshape(x, shape)`, `permute(x, order)`, `transpose(x)`, `broadcast_to(x, shape)`, `slice(x, axis, s)` and
`take(x, axis, positions)` work like the array methods, and `concatenate(nodes, axis)` and `stack(nodes, axis)` like the
functions. They return the same errors. Each one copies its result, so a strided input is never a problem.

```blood
let head = g.slice(x, 0, hematite.Slice { stop: .Some(2) })?
let both = g.concatenate([head, g.take(x, 0, [-1, -1])?])?
```

A position that `take` picks more than once, or a node that is joined more than once, adds up all its gradients. Elements
left out by `slice` or `take` have gradient zero, even where the slope of an earlier operation is infinite or NaN.
Slices of one node share a single gradient array. Overlapping slices add their slopes in reverse graph order.
Each addition rounds to the element type. In higher derivatives, contributions from separate branches can
reach a shared node in a different order than before, so rounding can differ. Near the largest finite
number, one order can overflow to infinity where another does not.

`solve(a, b)` and `cholesky(a)` accept one matrix, not a stack, and return the same errors as the array methods, including
`NotFinite`, `Singular` and `NotPositiveDefinite`. Neither gradient forms an inverse.

```blood
let l = g.cholesky(covariance)?
let white = g.solve(l, g.sub(y, mean)?)?
```

- `cholesky` reads the lower triangle only, so its gradient is zero above the diagonal. An element below the diagonal stands for
  both of its mirrored places and gets the slope of the two together. To spread the gradient evenly over a full symmetric
  matrix `k`, factor `(k + kᵀ) / 2`.
- An element of `solve` uses all of `a` and its whole column of `b`, but not the other columns. An element (i, j) of the
  factor uses the lower triangle of the first j + 1 rows and the first j + 1 elements of row i. Everything else has gradient
  zero, even behind an infinite or NaN slope.
- An infinite or NaN slope that reaches `solve` becomes NaN for its whole column of `b` and for all of `a`. In `cholesky` it can
  make the slope of any element that the selected ones use NaN.
- The gradient solves with aᵀ. For a matrix that is singular up to rounding, that can fail with `Singular` after `solve` itself succeeded.
- These rules hold for a gradient and for the second derivatives of a whole gradient. When you differentiate only some elements
  of a `cholesky` or `solve` gradient again, a triangular matrix inside the rule counts as used in full. An unused element
  behind an infinite or NaN slope can then get NaN instead of zero.

`gradient` needs a `blas` provider, such as `hematite.Portable`, even when the graph has no product. QR, SVD,
eigenvalues, products of elements, quantiles, covariances, weighted averages, Fourier transforms and the functions that skip NaN
have no gradient yet.

`gradient(loss, wanted)` needs a loss that holds one value. It returns one node per wanted node, with the same shape. The gradient is
zero where the loss does not depend on the node. Because gradients are nodes, you can take the gradient of a gradient.

- `abs` has slope zero at both signed zeros and NaN at NaN. `clip` passes the slope through at and between the bounds, even when they coincide. Its slope is zero outside the bounds and NaN for a NaN input.
- Elements tied for the smallest or largest of their group share its slope equally. The others have gradient zero, even behind an
  infinite or NaN slope.
- The slope of `x^0` is zero everywhere. Other slopes that are infinite or NaN are returned as they are, such as `x^0.5` at 0.
- A failed operation adds nothing to the graph.
- A node belongs to the graph that returned it. In another graph it is `UnknownNode` if that graph is smaller, and otherwise it
  silently means a different value.
- Every value stays in memory until the graph is dropped, so make a new graph for each training step.

### Checking a gradient

`check_gradient(x, f)` compares the gradient of your own function with finite differences. `f` gets an empty graph and the node of `x`,
and returns one value. It may use any graph operation, including `matmul`, `solve` and `cholesky`, and it may capture other arrays.

```blood
let report = hematite.check_gradient(weights.view(), |mut g, w| {
    let error = g.sub(g.matmul(g.input(inputs.view()), w)?, g.input(targets.view()))?
    g.reduce(g.mul(error, error)?, .Mean)?
})?
assert report.error < 1.0e-4
```

The result is a `GradientCheck`. It describes the element that disagrees most: its `index`, the slope from the graph in `gradient`,
the slope from finite differences in `measured`, and the `error` between them:

    error = |gradient - measured| / max(|gradient|, |measured|, c · max(1, |loss|) / max(1, |x|))

Here x is the element, and c is the cube root of the machine epsilon: 6.1e-6 in f64 and 4.9e-3 in f32. The last term keeps rounding
from failing a slope that is zero. A wrong sign gives an error of 2, and a missing factor of two gives 0.5.

- **Limit.** Use 1e-4 for f64 and 5e-2 for f32. An f32 check misses a factor that is wrong by less than about 5%, so check in f64 first.
- **Several inputs.** Check one at a time. Capture the others and add them with `g.input` inside the function.
- **Steps.** Each element moves by c · max(1, |x|) and by twice that, to both sides. The other elements stay as they are. The
  function works on copies, so your data does not change. A check runs the function 4n + 2 times for n elements, so use a small input.
- **Kinks.** Each side is compared alone. At a kink, such as `abs` at 0 or a tie in `max`, the sides differ and the error is large, even
  where Hematite documents a slope. A kink within two steps of an element can fail a correct gradient. Move the point away from it.
- **Infinity and NaN.** If a slope or a moved loss is infinite or NaN, `error` is infinite. If `x` or its loss already is, the check fails with `NotFinite`.
- **Other errors.** An empty `x` gives `EmptyInput`, since there is nothing to compare. A loss that is not one value gives `NotOneValue`.
  Errors of your function are returned as they are, also when they happen only at a moved point.
- **Second derivatives.** Call `gradient` inside the function and return a weighted sum of the slopes.

What it cannot see: slopes far below the last term of the formula count as zero. That happens with a tiny loss, so scale it up, and
with a large one, so leave out constant terms or check in f64. Rounding inside the function can fail a correct gradient when large
terms cancel or when the function changes quickly within a step. A kink that appears only when several elements move together is not
found. One passing point does not prove the rule for every input.

## Training a model

[Train a network](TRAINING.md) is a guide with a tested example. This section has the exact rules.

A model is a list of `NamedTensor<T>`, each with a `name` and a `value`. The graph takes the weights and the optimizer updates them.
This fits y = 2x + 1. `x` and `y` are tensors of shape `[4, 1]`.

```blood
let weights: Vec<hematite.NamedTensor<f32>> = [
    hematite.NamedTensor { name: "slope", value: hematite.Tensor.zeros<f32>([1, 1])? }
    hematite.NamedTensor { name: "offset", value: hematite.Tensor.zeros<f32>([1])? }
]
let adam = hematite.Adam.new(weights, 0.05)?
for _ in 0..1000 {
    let g = hematite.Graph.new<f32>()
    let w = g.inputs(weights)
    let error = g.sub(g.add(g.matmul(g.input(x.view()), w[0])?, w[1])?, g.input(y.view()))?
    let loss = g.reduce(g.mul(error, error)?, .Mean)?
    let slopes = g.gradient(loss, w)?
    adam.step(mut weights, g.values(slopes)?)?
}
```

`g.inputs(weights)` copies every weight into the graph and returns the nodes in the same order. `g.values(nodes)?` borrows the arrays
behind several nodes.

### Layers for training

A hidden layer with layer normalization, a learned scale and shift, and dropout. `scale` holds ones and `shift` zeros at the start, with
one value for each column of `h`.

```blood
let rng = std.rand.seeded(1)
// In each training step:
let h = g.matmul(g.input(x.view()), w[0])?
let level = g.add(g.mul(g.layer_norm(h)?, w[1])?, w[2])?
let kept = g.dropout(g.relu(level)?, 0.1, mut rng)?
```

`g.layer_norm(x, axes, epsilon)?` treats the last `axes` axes as one group, by default only the last. It subtracts the mean of the group and
divides by sqrt(variance + epsilon). This is `torch.nn.functional.layer_norm` over the same axes, with the population variance and the same
default epsilon of 1e-5.

- **Scale and shift** are ordinary weights. Use `mul` and `add`, as above.
- **Constant groups** become exactly zero, and so does a group of one element.
- **Large values are safe.** A group may span the whole range of its element type, and small differences between large values keep their digits.
- **NaN and infinity** make their whole group NaN and leave the others alone.
- **Refused:** `axes` of 0, and an epsilon that is not finite and above 0 in the element type, give `InvalidBounds`. More axes than `x` has give
  `Rank`. An empty `x` gives an empty result.

`g.dropout(x, rate, mut rng)?` sets each element to 0 with probability `rate` and divides the others by `1 - rate`, like PyTorch in training mode.

- **Predicting.** There is no training switch. Leave the call out.
- **Randomness.** Each element takes one number from your generator, in row-major order and also at rate 0. So the same seed gives
  the same choice in f32 and f64, and a changed rate does not move the random numbers that follow.
- **Dropped elements** have gradient zero, even when the element or the slope behind it is infinite or NaN.
- **Refused:** a rate below 0, a rate of 1 or more, and NaN give `InvalidBounds`. The generator then stays where it was.

To predict with the same bits as in training, use a graph for the prediction too and never call `gradient`. There is no array
version of `layer_norm`, `batch_norm` or `attention`.

### Batch normalization

`g.batch_norm(x, axes, epsilon)?` is for training. A group is everything along `axes`: `[0]` for rows of features, and `[0, 2, 3]` for images
of shape `[images, channels, rows, columns]`. It returns a `BatchNorm` with three fields:

| Field | Holds |
|---|---|
| `value` | The node of the normalized input: x minus the mean of its group, divided by sqrt(variance + epsilon). This variance divides by n. |
| `mean` | A tensor with the mean of each group. The axes of a group have length one, such as `[1, channels, 1, 1]`. |
| `variance` | A tensor of the same shape with the sample variance, which divides by n - 1. It is for your running values. |

`g.batch_norm_saved(x, mean, variance, epsilon)?` is for use after training. `mean` and `variance` are views that you kept, and they are
constants: x minus the mean, divided by sqrt(variance + epsilon). The variance is used as it is.

These are the rules of `torch.nn.BatchNorm1d` and `BatchNorm2d`, with the same default epsilon of 1e-5. PyTorch also normalizes with n and keeps the
variance with n - 1.

- **You keep the running values.** After each step, PyTorch moves them by a tenth: `running = 0.9 * running + 0.1 * batch`. It starts at mean 0 and
  variance 1. [The guide](TRAINING.md#use-batch-normalization) shows the code.
- **Weights from PyTorch** have shape `[channels]`. Reshape `weight`, `bias`, `running_mean` and `running_var` to `[1, channels]` or `[1, channels, 1, 1]`.
- **Scale and shift** are ordinary weights. Use `mul` and `add`.
- **The gradient** includes the mean and the variance of the batch. The tensors `mean` and `variance` are outside the graph.
- **Constant groups** become exactly zero and have variance zero. **NaN and infinity** make their whole group NaN, and also its mean or variance.
- **Large values** are safe in `value`, as in `layer_norm`. The variance itself can overflow.
- **Refused by `batch_norm`:** a group of fewer than two elements gives `DegreesOfFreedom`, as one row does. One image is enough if it has two pixels. An axis that
  occurs twice gives `Permutation`.
- **Refused by `batch_norm_saved`:** a mean or variance without exactly as many axes as `x` gives `Rank`, and one that does not broadcast to `x` gives `Broadcast`.
  A negative variance gives `InvalidBounds`.
- **Refused by both:** an epsilon that is not finite and above 0 in the element type gives `InvalidBounds`.

### Attention

`g.attention(queries, keys, values, mask)?` is scaled dot-product attention: softmax(queries keysᵀ / sqrt(width)) values. Each query gets a weighted mean of
the values, with large weights where its key fits. The mask is optional.

| Input | Shape |
|---|---|
| queries | `[..., places, width]` |
| keys | `[..., others, width]` |
| values | `[..., others, channels]` |
| mask | Broadcasts to `[..., places, others]`. **True means that the query may attend to the key.** |
| result | `[..., places, channels]` |

The axes before the last two, such as batch and heads, broadcast. The rules and the meaning of the mask are those of
`torch.nn.functional.scaled_dot_product_attention`. `torch.nn.MultiheadAttention` reads a mask the other way round.

```blood
let mask: Option<hematite.Mask> = .Some(hematite.Mask.causal(places)?)
let y = g.attention(q, k, v, mask)?
```

- **Causal mask.** `Mask.causal(n)?` has n rows and columns. Each place may attend to itself and to earlier places.
- **Padding.** For texts of different lengths, use a mask of shape `[batch, 1, 1, others]` that is true for the real places.
- **Heads** are a leading axis. [The guide](TRAINING.md#use-attention) makes them with `einsum`, and says how to move weights from PyTorch.
- **A query that may attend to nothing** gives zeros, and slope zero. So does a query without any keys.
- **Large scores** are safe. A score beyond the largest number of the element type is infinite, and an infinite largest score makes the row NaN, as in `log_softmax`.
- **Hidden keys** may hold NaN or infinity. Hidden values may not: zero times NaN is NaN. PyTorch does the same.
- **The weights themselves** come out if the values are the identity: `g.attention(q, k, g.input(hematite.Tensor.eye<f32>(others)?.view()))?`. To drop some of
  them while training, use `dropout` on this result and then `matmul` with the values.
- **Refused:** an input with fewer than two axes, or a mask with more axes than the scores, gives `Rank`. Widths of queries and keys, or numbers of keys and values, that differ give `Contraction`.
  Other axes that do not fit, also of the mask, give `Broadcast`.

A refused call of any layer adds nothing to the graph.

### Optimizers

| Optimizer | Same steps in PyTorch |
|---|---|
| `GradientDescent.new(weights, rate, momentum)?` | `torch.optim.SGD(weights, lr=rate, momentum=momentum)`. The momentum defaults to 0. |
| `Adam.new(weights, rate, beta1, beta2, epsilon)?` | `torch.optim.Adam(weights, lr=rate, betas=(beta1, beta2), eps=epsilon)`. The last three default to 0.9, 0.999 and 1e-8. |

All other PyTorch settings stay at their defaults: no dampening, Nesterov, weight decay, AMSGrad or `maximize`.
The rate must be finite and not negative, epsilon finite and above 0, and the momentum and both betas at least 0 and below 1.
Otherwise `new` returns `InvalidBounds`.

- **One optimizer for the whole model.** Keep it for all steps. It remembers the number and shapes of the weights, but not their names, so
  always pass weights and gradients in the same order.
- **In place.** `step(mut weights, gradients)?` changes the weights and allocates nothing. Gradients are views and may have any strides.
- **Refused steps change nothing.** A different number of weights or gradients gives `Length`, and a different shape gives `OutputShape`.
- **NaN and infinity.** A gradient with NaN or infinity gives `NotFinite`, and you still have the last good weights. PyTorch would write
  NaN into the weights. Adam also refuses an f64 gradient beyond 1e154, because its square could be infinite. The new weights are not checked. A rate that
  is far too large can make them infinite, and you will see that in the weights and the next loss.
- **Precision and memory.** The rules compute in f64 and round each new weight once. The state is f64 for both element types: 8 bytes for each
  weight element in gradient descent, also without momentum, and 16 in Adam.

## Equations and factorizations

These need no BLAS provider and fail only with `hematite.Error`.

| Operation | Result |
|---|---|
| `a.solve(b)?` | x with a x = b, for a square matrix. `b` is a vector or a matrix of columns, and the result has its shape. Both can be [stacks](#stacks-of-matrices). |
| `a.solve_triangular(b, half)?` | x with a x = b, for one lower or upper [triangular matrix](#triangular-systems). `b` is a vector or a matrix of columns. |
| `a.least_squares(b, tolerance)?` | `x` minimizing the error of a x = b, with the `rank` and `singular_values` of `a`. When many answers fit, `x` is the shortest. |
| `a.trace()?` | The sum of the main diagonal of one matrix, added as in `sum`. An empty matrix gives 0. Any rank other than two returns `Rank`. |
| `a.inverse()?`, `a.determinant()?` | For square matrices. Prefer `solve` to multiplying by an inverse. A determinant overflows or underflows only when the result itself is out of range. |
| `a.qr()?` | `q` with orthonormal columns and upper triangular `r`. |
| `a.svd()?` | `u`, `values` from largest to smallest, and `vt`, so that a = u · diag(values) · vt. |
| `a.eigen_symmetric()?` | `values` from smallest to largest and `vectors` as columns. |
| `a.cholesky()?` | Lower triangular L with a = L Lᵀ. |

Factorizations return the short form: for shape `[m, n]`, k is the smaller of the two.
Signs of vectors are not normalized and can differ from NumPy. Work happens in f64,
and f32 results are rounded once. Input with NaN or infinity is refused.
`cholesky` and `eigen_symmetric` read the lower triangle only, so nothing above the diagonal, NaN and
infinity included, affects them.
`Singular` means an exact zero pivot. Very small matrices are scaled inside, and this never makes a pivot zero. A nearly singular matrix returns a result with a
large error, so look at the singular values when that matters.
When elimination overflows in `solve`, `inverse` or `determinant`, the call runs it again with numbers that cannot overflow. So an overflow never gives an ordinary but wrong number.
`solve` and `inverse` also do this for values above 1e289 beside much smaller ones, and when rounding left a zero pivot in a matrix whose sizes differ by more than a factor of 1e100.
`determinant` does it when such a matrix has an inverse so large that rounding could lose the result.
This takes from 3 to more than 100 times as long. Rounding can still make the answer of a nearly singular matrix wrong.
Values below about 1e-292 are stored with fewer digits once they become smaller than 2.2e-308 on the way. Results that depend on them have a larger error.
Empty matrices are valid.

### Triangular systems

`a.solve_triangular(b, half)?` takes `hematite.Triangle.Lower`, the default, or `.Upper`. It never reads the other triangle, so you can pass a matrix that holds
something else there. After one `cholesky`, it solves for any number of right-hand sides without factoring again:

```blood
let l = a.cholesky()?
let y = l.solve_triangular(b.view())?
let x = l.view().transpose()?.solve_triangular(y.view(), .Upper)?  // as a.solve(b.view())?
```

- `.Singular`: an exact zero on the diagonal, also when `b` has no columns. A very small value there gives a result with a large error.
- `.NotFinite`: NaN or infinity in `b`, as in `solve`, or in the chosen triangle of `a`.
- `.Rank`: a stack of matrices or of right-hand sides. Call it once for each matrix.
- An infinity in the result means that the answer is too large for the element type. When only a sum on the way is too large, that column is solved again with
  numbers that cannot overflow, which takes longer.
- A product or quotient below 5e-324 on the way becomes zero, as in `solve`. When the sizes in a system differ by more than about 1e300, this can make an answer wrong.

### Stacks of matrices

`solve`, `inverse`, `qr`, `svd`, `eigen_symmetric` and `cholesky` also take many matrices in one call. The last two axes are the matrix, and any number of
leading axes may come before them. The results keep these axes: for shape `[1000, 3, 3]`, `svd` gives `values` of shape `[1000, 3]`. Each result has the same
bits as a call with that matrix alone. For small matrices, one call takes less time than a loop.

```text
let x = a.solve(b)?    // a: [1000, 3, 3], b: [1000, 3, 2], x: [1000, 3, 2]
```

- **Right sides.** The rules of `solve` are those of NumPy 2. A `b` with one axis is one vector for every matrix. Any other `b` holds matrices of columns. So
  for one vector per matrix, give `b` the shape `[1000, 3, 1]`. The shape `[1000, 3]` is one matrix with 1000 rows, and gives `RightSide` here.
- **Broadcasting.** In `solve`, the leading axes of `a` and `b` broadcast. Each matrix of `a` is factored once, however many right sides it has.
- **Errors.** One unsuitable matrix makes the whole call fail, with the error it gives alone. Nothing says which matrix it was. NumPy does the same.
- **Empty stacks.** A leading axis of size 0 gives an empty result of the right shape. NaN and infinity are still refused in `solve` when one
  input has values, but no matrix is called singular, because none is solved.
- **Memory.** `cholesky`, `eigen_symmetric`, and `solve` and `inverse` below 16 rows copy the whole stack to f64 first.

`determinant`, `least_squares`, `solve_triangular`, and `solve` and `cholesky` of a [graph](#gradients) take one matrix only and refuse a stack with `Rank`.

In `svd`, `eigen_symmetric` and `least_squares`, all values are right to about the precision of the largest one. When some rows or columns are more than a
thousand times smaller than others, `svd` and `eigen_symmetric` use a slower method that can keep more digits of small values.

`qr` and small matrices use [blood-numerics](https://github.com/gamenerds/blood-numerics) v0.3.2, which Hematite installs for you. Larger matrices use
Hematite's own code. The last digits and the signs of vectors can differ between the two, and from one version of Hematite to the next.
[Measurements](../benchmarks/README.md#equations-and-factorizations-against-numpy) compare the time with NumPy, also for [stacks](../benchmarks/README.md#stacks-of-matrices).
A project that also uses its `linalg` package directly must pick the same version.

## Recoverable errors

| `hematite.Error` variant | Check |
|---|---|
| `.ShapeOverflow` | Capacity of the requested shape, including nonzero dimensions of empty shapes |
| `.Length` | Expected and actual element counts for a shape, no bins or fewer than two edges for a histogram, numbers of weights or positions along an axis or of known points for `interp`, or numbers of weights or gradients for an optimizer; also more picks without repeats than positions or positive weights, or a number of frequencies that does not fit `irfft` |
| `.Rank` | Number of indices, minimum matrix rank, target broadcast rank, axes of `layer_norm`, inputs of `attention`, saved values of `batch_norm_saved`, or an input that must be a vector; also real and imaginary parts with different ranks |
| `.Axis`, `.Index` | Signed axis or coordinate outside its domain, or a label that `bincount` cannot count |
| `.Permutation`, `.ZeroStep` | Repeated, missing or invalid axis, also in `batch_norm`, a zero slice step, or a zero stride in `conv2d`, `max_pool2d` or `mean_pool2d` |
| `.NonContiguous` | A reshape would require an element copy |
| `.Broadcast` | Incompatible extents and their aligned output axis, also between values and their weights or positions; also real and imaginary parts with different shapes |
| `.OutputShape` | Incorrect reused destination, even when element counts match, or a weight or gradient whose shape the optimizer does not expect |
| `.EmptyReduction` | At least one empty group lacks an identity, or `cross_entropy` got no rows |
| `.ZeroWeight` | Weights of an average that add up to zero, or weights for `weighted_choice` that are all zero |
| `.Contraction` | Unequal inner matrix dimensions, or images and filters with different numbers of channels |
| `.WindowSize` | A filter without rows or columns, or larger than the padded image, or a pool of size zero or larger than the image, with the image axis and both sizes |
| `.MaskShape` | A mask whose shape differs from the view it selects from |
| `.NotSquare`, `.RightSide` | A matrix that must be square, or a right-hand side with the wrong number of rows |
| `.NotFinite` | NaN or infinity given to a solver, to `histogram` without a range, among the weights of `weighted_choice`, in the input or loss of `check_gradient`, or in a gradient given to an optimizer |
| `.Singular`, `.NotPositiveDefinite`, `.NotConverged` | No unique solution, an unsuitable Cholesky input, or an iteration that did not settle |
| `.UnknownNode`, `.NotOneValue` | A node that the graph does not have, or a loss that holds more or less than one value |
| `.EmptyInput`, `.JoinShape` | Joining no arrays, an empty input of `convolve` or `correlate`, no known points for `interp`, or checking a gradient at an empty input, or joining arrays whose other axes differ; also picks from nothing, or a Fourier transform of no values |
| `.NotSingleton` | Squeezing an axis whose size is not one |
| `.UnevenSplit` | `split` into 0 parts, or into parts that would not have the same size, with the axis, its size and the number of parts |
| `.InvalidBounds` | NaN or reversed bounds in `clip`, a nonfinite end in `linspace`, a range or edges that a histogram cannot use, positions for `interp` that do not increase, a negative or NaN tolerance, an optimizer setting outside its range, or a setting of `layer_norm`, `batch_norm` or `dropout` outside its range, or a negative saved variance; also a setting or range of a [random draw](#random-numbers), or a `spacing` of frequencies that is 0, NaN or infinite |
| `.DegreesOfFreedom` | Too few samples for the requested `ddof`, or a group of `batch_norm` with fewer than two elements |
| `.InvalidNpy`, `.UnsupportedNpy` | Damaged NumPy data, or a valid format this version does not read |
| `.TextNumber`, `.TextColumns`, `.TextSeparator` | A text that is no number, a line with another number of columns, or a separator that cannot be used in [a table](#tables-as-text) |
| `.InvalidNpz`, `.UnsupportedNpz` | A damaged NPZ archive or names that it cannot hold, or an archive with encryption, another compression or too many bytes |
| `.UnknownName` | A name that the NPZ file does not have |
| `.InvalidSafetensors`, `.UnsupportedSafetensors` | A damaged safetensors file or names that it cannot hold, or an element type, rank or header size that this version does not read |

The [views example](../examples/views.blood) handles a shape failure with
`try` and verifies that the output is intact. For BLAS argument errors,
consult `blood show blas.Error`. Blood itself is pre-alpha and its ownership
checker has known gaps. Keep normal code review and independent tests.
