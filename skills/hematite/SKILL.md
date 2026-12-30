---
name: hematite
description: Add or use f64 arrays in Blood (.blood) code with the Hematite package, the closest thing to NumPy for Blood. Use when a Blood program needs arrays, matrix multiplication, broadcasting, elementwise math, masks, argmax, row or column sums and means, variance, covariance or correlation, random arrays, .npy files, strided slices or a replacement for hand-written f64 loops. Not for f32 or quantized model weights, GPU work, or 2D/3D geometry.
---

# Hematite

CPU f64 arrays for Blood. CI covers Blood 0.0.28. v0.2.0 also passed its tests
on macOS arm64 with 0.0.23, 0.0.25 and 0.0.26. Keep the project's `toolchain` pin.

## Add it to a project

```sh
blood pkg add github:desboisGIT/hematite@v0.2.0
blood pkg add blas   # only if you multiply matrices
```

`blood pkg search` lists first-party packages only and will not find Hematite.
Once it is added, read the installed API instead of guessing:
`blood map --sig 'hematite.*'` and `blood show hematite.View.reduce_axis`.

A complete program. Replace `demo` with your package name:

```blood
namespace demo

/// Predictions x * w + bias, for x of shape [rows, features] and w of shape [features].
fn predict(x: hematite.View, w: hematite.View, bias: f64) -> hematite.Tensor needs { blas.Blas } fails { hematite.Error, blas.Error } {
    x.matmul(w)?.view().add(hematite.Tensor.scalar(bias).view())?
}

pub fn main() fails { hematite.Error, blas.Error } {
    provide { blas.Ref } {
        let x = hematite.Tensor.from_vec([2, 3], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0])?
        let w: Vec<f64> = [0.5, -1.0, 2.0]
        let y = predict(x.view(), hematite.View.from_slice([3], w)?, 10.0)?
        assert y.shape() == [2]
        assert y.as_slice() == [14.5, 19.0]
    }
}
```

## When the compiler refuses

| Code | Usual cause | Fix |
|---|---|---|
| `undeclared_dep` on `blas.Error` | Only Hematite was added | `blood pkg add blas` |
| `dot_call` no method `.add` on `Tensor` | Arithmetic lives on views | `a.view().add(b.view())?` |
| `invalid_operator` on `a + b` | There are no operators | Use `add`, `sub`, `mul`, `div` or `matmul` |
| `service_wiring` needs `blas.Blas` | No BLAS provider in scope | Add `needs { blas.Blas }` to helpers and `provide { blas.Ref }` in `main` |
| `unhandled_failure` on `blas.Error` | `matmul` has two error types | `fails { hematite.Error, blas.Error }` |
| `untyped_literal` in `from_vec` | Nested list | Pass one flat row-major list and a shape |
| `use_after_move` on a view | A list literal such as `[x, y]` takes the views | Write `[a.view(), b.view()]` from the owners |
| `view_escapes` | Returning a view of a local | Return the `Tensor`, or `to_tensor()` |

Use another package for f32 tensors
([blood-tensor](https://github.com/0xZKnw/blood-tensor)), broader SciPy-style
routines ([blood-numerics](https://github.com/gamenerds/blood-numerics)) or
2D/3D geometry (`blood pkg add math`).

## Find the call

`x`, `y` and `limit` are views. Results are new tensors unless noted.

| Need | Call |
|---|---|
| Math on every value | `x.sqrt()`, `x.exp()`, `x.log()`, `x.pow(2.0)`, `x.abs()`, `x.clip(0.0, 1.0)?` |
| Column means that broadcast back | `x.reduce_axis(0, .Mean, .Keep)?` |
| Spread per column, sample estimate | `x.stddev_axis(0, 1)?`, `x.variance_axis(0, 1)?` |
| Column covariance or correlation | `x.covariance()?`, `x.correlation()?` |
| Position of the largest value | `x.argmax()?` gives u64, `x.argmax_axis(1)?` gives `Indices` |
| Condition, then choose | `x.compare(.Gt, limit)?.where(x, y)?` |
| Find or replace bad values | `x.is_finite().all()`, `x.is_finite().where(x, y)?` |
| Join or stack tensors `a`, `b` | `hematite.concatenate([a.view(), b.view()], 0)?`, `hematite.stack([a.view(), b.view()], 0)?` |
| Ranges and random values | `Tensor.arange(0, 10)?`, `Tensor.linspace(0.0, 1.0, 5)?`, `Tensor.normal([2, 3], mut rng)?` |
| NumPy file bytes | `Tensor.from_npy(bytes)?`, `x.to_npy()?` |

Math methods return a `Tensor`, so chain through `.view()`:
`x.abs().view().reduce(.Max)?`. Variance divides by n unless you pass
`1`. Covariance divides by n - 1.

## Not in v0.2.0

- No f32, sort, solvers, row selection by index or matrix printing. Loop
  over `tensor.as_slice()`, which is row-major.
- `Tensor.as_slice()` returns `[f64]`. `View.as_slice()` returns
  `Option<[f64]>`, because a view may not be contiguous.
- `covariance()` is accurate but slow for many columns. Use
  `covariance_blas()` with a native provider when that matters.

## Choose a representation

- Transfer a dense Vec with `hematite.Tensor.from_vec(shape, move values)?`
  or borrow the buffer with `hematite.View.from_slice(shape, values)?`.
  Save the owner before creating a view. Shapes are u64. Signed axes
  and coordinates are i64. A scalar has shape `[]`.
- Arithmetic and transforms are View methods. Use `a.view().mul(b.view())?`
  for elementwise multiplication and `matmul` for contraction. Use
  `reduce_axis(axis, .Mean, .Keep)?` for broadcastable means.
- A view owns metadata only. For independent values use `to_tensor()`.
  For reuse, prepare views outside the loop and pass a separate owner to
  `apply_into` or `matmul_into`. The output shape must match exactly.
- Read [the contracts](https://github.com/desboisGIT/hematite/blob/v0.2.0/docs/API.md) for negative slices, empty groups,
  reshape failures, signed zero and nonfinite inputs. Propagate typed errors.
- When replacing hand-written loops, use the tested translations in
  [the cookbook](https://github.com/desboisGIT/hematite/blob/main/docs/COOKBOOK.md) and check its list of cases to leave alone.
- Start with [blas.Ref](https://github.com/desboisGIT/hematite/blob/v0.2.0/examples/main.blood). Accelerate and OpenBLAS use
  [a trusted application root](https://github.com/desboisGIT/hematite/blob/v0.2.0/examples/native/main.blood). Preserve the
  consumer's FFI policy. Keep the library itself free of FFI.
