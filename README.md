# Hematite

[![CI](https://github.com/desboisGIT/hematite/actions/workflows/ci.yml/badge.svg)](https://github.com/desboisGIT/hematite/actions/workflows/ci.yml)
[API](docs/API.md) · [Cookbook](docs/COOKBOOK.md) · [Examples](examples) · [Benchmarks](benchmarks/README.md) · [Agent skill](skills/hematite/SKILL.md) · [Engineering log](docs/ENGINEERING.md)

Hematite is a CPU tensor library for [Blood](https://github.com/anomalyco/blood).
Use it to work with double-precision arrays, take strided views of existing
data and handle invalid shapes as typed errors.

**[Try the demo](https://desboisgit.github.io/hematite/examples/digits/):** draw a digit and a small neural
network reads it in your browser. It was [trained and runs in Blood](examples/digits) with Hematite.

- Borrow a buffer or transfer ownership of a `Vec<f64>`. Slice, reverse,
  permute and broadcast without copying values.
- Use SIMD arithmetic, reuse dense outputs and reduce over signed axes.
  Sums use Neumaier compensation.
- Multiply vectors, matrices and broadcast batches through Blood's BLAS
  service. Choose portable Blood or native Accelerate / OpenBLAS in the app.

**v0.1 scope** · Blood 0.0.28 is pre-alpha. The library targets f64 CPU
arrays. GPU, automatic differentiation, other dtypes and NumPy file formats
are outside this release. For broader scientific routines see
[blood-numerics](https://github.com/gamenerds/blood-numerics). For FP32
tensor work see [blood-tensor](https://github.com/0xZKnw/blood-tensor).

## Install

Use [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28)
with its matching standard library and Clang 16+. In your Blood package, run

```sh
blood pkg add github:desboisGIT/hematite@v0.1.0
```

The core requires no host capabilities or FFI. For the matrix example below,
also run `blood pkg add blas` so your code can name the provider directly.
Commit the generated `package.lock`.

Using a coding agent? Give it the [Hematite skill](skills/hematite/SKILL.md) with
`npx skills add desboisGIT/hematite`. It covers installation, a complete
program and fixes for common compiler errors.

## Center a data matrix

Each column is a feature. Subtract the column means, then form the Gram
matrix of the centered columns. The singleton axis keeps the means
broadcastable. This is the complete [example](examples/main.blood).

```blood
namespace examples

pub fn main() fails { hematite.Error, blas.Error, std.sys.IoError } {
    provide { std.sys.Host, blas.Ref } {
        let x = hematite.Tensor.iota([3, 2])?
        let means = x.view().reduce_axis(0, .Mean, .Keep)?
        let centered = x.view().sub(means.view())?
        let gram = centered.view().transpose()?.matmul(centered.view())?
        assert gram.get([0, 1])? == 8.0
        std.sys.Stdio.write_out("Centered Gram matrix: ${gram.into_vec()}\n")?
    }
}
```

Save the program as `main.blood` in a project named `examples` or change the
namespace to match your application. Run `blood run --release`. It prints
`Centered Gram matrix: [8.0, 8.0, 8.0, 8.0]` in row-major order.

## Choosing a backend

The example uses `blas.Ref` and needs no system BLAS installation. For
large matrix products, use `blood pkg add blas.cblas --allow-ffi` in the
application and select the providers shown in
[batched predictions](examples/native/main.blood). This authorizes trusted
native code. macOS uses Accelerate. Linux requires LP64 OpenBLAS, available
as `libopenblas-dev` on Debian and Ubuntu. See
[the BLAS contract](docs/API.md#linear-algebra) for limits and error handling.

## Try the checkout

From a clone with the compiler on PATH, run the following programs.
The third requires the native libraries above.

```sh
blood pkg fetch
blood run --release examples.main
blood run --release examples.views.main
blood run --release native_example.main
```

To replace existing loops, start with the [cookbook](docs/COOKBOOK.md).

The [view example](examples/views.blood) reads two interleaved channels,
reverses time, subtracts a baseline and handles an incompatible shape.
All examples build and run in [CI](.github/workflows/ci.yml).

## Evidence and limits

The [test protocol](CONTRIBUTING.md) covers guarded native execution,
generated inputs, invalid borrows, a separate consumer and NumPy comparisons
using the original floating-point bits. Matrix results are checked with
tolerances because providers can round differently.

In the [published runs](benchmarks/README.md), 512×512 products with native
BLAS were within 10% of NumPy's median on three hosts. Compensated totals
took about 5–10× as long as NumPy's default sum. Those numbers describe
the measured cases. See the [raw samples](benchmarks/results) for sizes,
spread, allocation counts and machine details.

[Contributing](CONTRIBUTING.md) · [Release criteria](docs/ACCEPTANCE.md) ·
[MIT license](LICENSE)
