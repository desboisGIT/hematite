# Working with Hematite

The package exports two kinds of array. `hematite.Tensor` owns dense
row-major f64 values. `hematite.View` borrows values and owns the metadata
needed to address them. Numerical operations are methods on a view. For
example, `x.view().sub(means.view())?` creates a new tensor. Both inputs
remain available.

Run `blood map --sig 'hematite.*'` to see the signatures in the version
you installed. The [centered Gram matrix](../examples/main.blood),
[interleaved samples](../examples/views.blood) and
[batched predictions](../examples/native/main.blood) are executable programs.
The [cookbook](COOKBOOK.md) has a tested recipe for most operations here.

## Getting data in and out

| Operation | Contract |
|---|---|
| `Tensor.from_vec(shape, move values)?` | Transfer a `Vec<f64>` without copying elements. The vector is consumed even on a length error. |
| `View.from_slice(shape, values)?` | Borrow an existing f64 buffer. Keep its owner in scope. |
| `Tensor.scalar(x)` | One value of shape `[]`. |
| `Tensor.zeros(shape)?`, `ones(shape)?`, `full(shape, value)?` | Allocate and fill a dense tensor. |
| `Tensor.eye(n)?`, `Tensor.iota(shape)?` | Identity matrix or zero-based linear indices in C order. Indices above 2⁵³ may round. |
| `v.zeros_like()`, `ones_like()`, `full_like(value)` | Dense tensor with the shape of a view. |
| `Tensor.arange(start, stop, step)?` | Integer half-open range stored as f64. The step defaults to 1. A step pointing away from the stop gives shape `[0]`. |
| `Tensor.linspace(start, stop, n, endpoint)?` | Evenly spaced values between finite bounds. The endpoint is included by default. One sample is the start. |
| `Tensor.uniform(shape, mut rng)?`, `normal(shape, mut rng)?` | Draw from [0, 1) or the standard normal using your own `std.rand` stream. The same seed gives the same values. |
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

## Views

A view addresses each element at the base offset plus the sum of
`index × stride` over all axes. Strides are signed element counts exposed
by `v.strides()`. The constructor and transforms maintain the bounds.
A view has no write API. Obtaining and transforming views costs O(rank)
metadata and copies no element data. Prepare views once for repeated work.

| Transform | Behavior |
|---|---|
| `v.slice(axis, spec)?` | Keep the axis. Interpret `hematite.Slice` with optional signed `start` and `stop`, and signed `step` defaulting to 1. |
| `v.select(axis, index)?` | Fix a coordinate and drop its axis. |
| `v.permute(order)?` | Output axis i is input axis order[i]. Include every axis exactly once. |
| `v.transpose()?` | Swap the last two axes. Requires rank at least two. |
| `v.broadcast_to(shape)?` | Expand singleton and missing leading axes using zero strides. |
| `v.reshape(shape)?` | View the same contiguous interval with a new shape of equal volume. |
| `t.reshape(shape)?` | Change an owner's shape in place, preserving order and contents. |
| `v.expand_dims(axis)?` | Insert a singleton axis. A negative axis counts from the end of the result. |
| `v.squeeze()`, `v.squeeze_axis(axis)?` | Drop every singleton axis, or one named axis that must be a singleton. |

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
- `x.apply_into(.Add, y, mut out)?` writes to existing, independent storage.
  The available operations are `.Add`, `.Sub`, `.Mul` and `.Div`.
  The output shape must match the broadcast result exactly. Validation
  happens before writes.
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

## Elementwise math

`abs`, `sqrt`, `exp`, `expm1`, `log`, `log1p`, `sin`, `cos`, `tan` and
`pow(exponent)` return a new tensor of the same shape and cannot fail.
They apply Blood's f64 function to each value. Invalid inputs follow IEEE
rules. The square root or logarithm of a negative number is NaN, and the
logarithm of zero is negative infinity. `pow` with an exponent of 0.5
maps negative infinity to positive infinity, while `sqrt` gives NaN.

`v.clip(low, high)?` limits values to an inclusive range and keeps NaNs.
NaN or reversed bounds return `.InvalidBounds`.

## Masks and selection

`x.compare(op, y)?` broadcasts two views and returns a `hematite.Mask`.
The operations are `.Eq`, `.Ne`, `.Lt`, `.Le`, `.Gt` and `.Ge`. NaN is
unequal to everything, including itself. `x.is_nan()` and `x.is_finite()`
classify values. Build a mask from your own booleans with
`Mask.from_vec(shape, move values)?`.

| Mask operation | Result |
|---|---|
| `m.where(yes, no)?` | A tensor that takes `yes` where the mask is true and `no` elsewhere. All three broadcast. The value not chosen has no effect, even if it is NaN. |
| `m.any()`, `m.all()`, `m.count_true()` | Summaries over all entries. For an empty mask `any` is false and `all` is true. |
| `m.shape()`, `m.get(indices)?`, `m.as_slice()` | Read the shape, one entry or all entries in row-major order. |

## Reductions

`v.sum()` returns an f64. `v.reduce(op)?` reduces all axes.
`v.reduce_axis(axis, op)?` drops one axis and returns a tensor. Pass
`.Keep` as the third argument to retain it as a singleton. For example,
the column means of a matrix `v` are `v.reduce_axis(0, .Mean, .Keep)?`.

| Operation | Empty group | Special values |
|---|---|---|
| `.Sum` | +0 | Neumaier compensation in logical order |
| `.Mean` | `.EmptyReduction` | Compensated sum divided by group size |
| `.Min`, `.Max` | `.EmptyReduction` | NaN propagates. Min prefers −0 and max prefers +0. |

Reducing shape `[2, 0]` over axis 0 produces an empty vector because
there are zero groups. Over axis 1 there are two empty groups.
Compensation reduces lost low-order terms. It cannot guarantee correct
rounding, prevent overflow of an intermediate sum, or recover from it.
A finite mean can overflow if its numerator overflows. Opposite
infinities produce NaN. No operation silently omits NaNs.

## Statistics

Observations are rows and variables are columns.

| Operation | Result |
|---|---|
| `v.variance(ddof)?`, `v.stddev(ddof)?` | One value over all elements. |
| `v.variance_axis(axis, ddof, dims)?`, `v.stddev_axis(axis, ddof, dims)?` | One value per group. Pass `.Keep` to retain the axis. |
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

## Positions, differences and running totals

`v.argmin()?` and `v.argmax()?` return a flat row-major position as u64.
`argmin_axis(axis, dims)?` and `argmax_axis(axis, dims)?` return
`hematite.Indices`, with `shape()`, `get(indices)?` and `as_slice()`.
Ties give the first position. If a group contains NaN, the first NaN wins.
An empty group returns `.EmptyReduction`.

`v.diff(axis)?` subtracts each value from the next. `v.cumsum(axis)?` gives
compensated running totals of the same shape. Both default to the last axis.

## NumPy files

`Tensor.from_npy(bytes)?` reads one array and `v.to_npy()?` writes one. The
library works on bytes, so your application decides about file access.
Only NPY version 1.0 with little-endian f64 values in C order is
supported. Anything else returns `.UnsupportedNpy`, and damaged input returns
`.InvalidNpy` before memory is allocated for values. Every bit is preserved,
including NaN payloads. No Python objects are ever decoded. From NumPy,
save with `np.save(path, np.ascontiguousarray(x, dtype="<f8"))`.

## Linear algebra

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
Use `provide { blas.Ref }` as in the [portable example](../examples/main.blood).
This provider is useful as a reference and for small jobs.

**Native** — Add `blas.cblas` with `--allow-ffi` only in a trusted root
application. Use `provide { blas.cblas.Sys, blas.cblas.Live }` at the
authorized root, as in the [native example](../examples/native/main.blood)
and its [manifest](../examples/native/package.blood). This links Accelerate
on macOS and LP64 OpenBLAS on Linux. Debian and Ubuntu provide the latter
in `libopenblas-dev`. Dimensions and leading dimensions passed to CBLAS
must fit signed 32-bit integers. Native code executes with the process's
privileges. There is no implicit provider switch or automatic fallback.

## Recoverable errors

| `hematite.Error` variant | Check |
|---|---|
| `.ShapeOverflow` | Capacity of the requested shape, including nonzero dimensions of empty shapes |
| `.Length` | Expected and actual element counts for a shape |
| `.Rank` | Number of indices, minimum matrix rank or target broadcast rank |
| `.Axis`, `.Index` | Signed axis or coordinate outside its domain |
| `.Permutation`, `.ZeroStep` | Repeated, missing or invalid axis, or a zero slice step |
| `.NonContiguous` | A reshape would require an element copy |
| `.Broadcast` | Incompatible extents and their aligned output axis |
| `.OutputShape` | Incorrect reused destination, even when element counts match |
| `.EmptyReduction` | At least one empty group lacks an identity |
| `.Contraction` | Unequal inner matrix dimensions |
| `.EmptyInput`, `.JoinShape` | Joining no arrays, or arrays whose other axes differ |
| `.NotSingleton` | Squeezing an axis whose size is not one |
| `.InvalidBounds` | NaN or reversed bounds in `clip`, or a nonfinite end in `linspace` |
| `.DegreesOfFreedom` | Too few samples for the requested `ddof` |
| `.InvalidNpy`, `.UnsupportedNpy` | Damaged NumPy data, or a valid format this version does not read |

The [views example](../examples/views.blood) handles a shape failure with
`try` and verifies that the output is intact. For BLAS argument errors,
consult `blood show blas.Error`. Blood itself is pre-alpha and its ownership
checker has known gaps. Keep normal code review and independent tests.
