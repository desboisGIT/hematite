# Roadmap

Hematite aims to be the numerical foundation of Blood: what NumPy is to Python today,
and in time what PyTorch is. This page says how we plan to get there. Dates are
left out on purpose. A release ships when it passes its written criteria.

## What would make it hard to skip

1. **It covers the everyday work.** Most array code in a Blood program should need no second library.
2. **You can trust the numbers.** Every operation is compared with an independent reference, and
   the accuracy rules are written down.
3. **It is fast without native code.** Projects that refuse FFI should not pay for it with slow products.
4. **Other libraries can build on it.** Plain slices in and out, no capabilities, no surprises.
5. **Coding agents get it right first time.** Accurate signatures, a tested skill and clear errors.

## Releases

| Release | Theme | Done when |
|---|---|---|
| **v0.1** | Reliable arrays: views, broadcasting, reductions, matrix products | Released |
| **v0.2** | Scientific computing: math, masks, statistics, random numbers, NumPy files | Three complete applications pass independent checks |
| **v0.3** | Everyday arrays: `f32`, indexing, fast portable products, linear algebra | A regression from CSV and an `f32` network run with no FFI and no hand-written matrix loops |
| **v0.4** | Automatic differentiation | The digit reader trains with no hand-written gradients |
| **v0.5** | Neural networks: layers, optimizers, saving and loading weights | A small convolutional network trains from start to finish in Blood |
| **v0.6+** | GPU and other backends | Blood has a stable way to do it, and users ask for it |
| **v1.0** | Stable API | Independent projects have used it through at least two releases |

## v0.3 in detail

In this order, because each step makes the next one cheaper:

1. **`f32` and `f64` from one implementation.** `Tensor<f32>` and `Tensor<f64>` share code through a trait, with
   SIMD kernels for each. A prototype showed no slowdown for `f64`. This changes type names in
   signatures, so it comes before more people depend on them.
2. **A fast portable matrix product.** `blas.Ref` is written for clarity. A packed SIMD kernel in Blood would
   help every project that avoids FFI.
3. **Indexing.** Pick rows by position or by mask, and write through a slice.
4. **Linear algebra.** Solve, least squares, QR, SVD and eigenvalues with checked shapes and typed errors.
   [blood-numerics](https://github.com/gamenerds/blood-numerics) already has good solvers that take plain
   slices, so we plan to connect to them in a separate package instead of writing new ones.
5. **Contributor tasks.** Diagonal and trace, printing, norms and sorting are
   [open issues](https://github.com/desboisGIT/hematite/issues).

## What stays fixed

- Criteria are written before the code, and failed experiments are recorded in [the log](ENGINEERING.md).
- No speed-up may change results without saying so.
- The core package needs no capabilities and no FFI.
- We reuse good Blood packages and credit them.

Want something moved up? [Open an issue](https://github.com/desboisGIT/hematite/issues) with the program you
are trying to write. That counts for more than any plan here.
