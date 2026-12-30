# Hematite

[![CI](https://github.com/desboisGIT/hematite/actions/workflows/ci.yml/badge.svg)](https://github.com/desboisGIT/hematite/actions/workflows/ci.yml)
[API](docs/API.md) · [Cookbook](docs/COOKBOOK.md) · [Examples](examples) · [Benchmarks](benchmarks/README.md) · [Agent skill](skills/hematite/SKILL.md) · [Engineering log](docs/ENGINEERING.md)

**Hematite aims to be the numerical foundation of [Blood](https://github.com/anomalyco/blood):
what NumPy is to Python today, and in time what PyTorch is.**

Today it gives you reliable double-precision arrays: math, statistics, masks, random numbers,
NumPy files and matrix products, with invalid shapes returned as typed errors. `f32`, faster
portable products and linear algebra come next, then automatic differentiation and neural
networks. See [the roadmap](docs/ROADMAP.md).

**[Try the demo](https://desboisgit.github.io/hematite/examples/digits/):** draw a digit and a small neural
network reads it in your browser. It was [trained and runs in Blood](examples/digits) with Hematite.

- Borrow a buffer or transfer ownership of a `Vec<f64>`. Slice, reverse,
  permute and broadcast without copying values.
- Apply elementwise math, compare and select with masks, and find positions
  of extremes. Join arrays, take differences and running totals.
- Compute variance, covariance and correlation that stay accurate when small
  differences sit on large values.
- Draw repeatable random arrays and exchange `.npy` files with NumPy.
- Use SIMD arithmetic, reuse dense outputs and reduce over signed axes.
  Sums use Neumaier compensation.
- Multiply vectors, matrices and broadcast batches through Blood's BLAS
  service. Choose portable Blood or native Accelerate / OpenBLAS in the app.

**Scope of v0.2** · Blood 0.0.28 is pre-alpha. Arrays are f64 and live on the CPU.
`f32`, GPU and automatic differentiation are not here yet. For broader scientific
routines see [blood-numerics](https://github.com/gamenerds/blood-numerics). For FP32
tensors see [blood-tensor](https://github.com/0xZKnw/blood-tensor).

## Install

Use [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28)
with its matching standard library and Clang 16+. In your Blood package, run

```sh
blood pkg add github:desboisGIT/hematite@v0.2.0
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

Three complete programs show the library at work:

| Program | What it does |
|---|---|
| [Sensors](examples/sensors.blood) | Reads a CSV, skips bad rows, standardizes channels and correlates them |
| [Decay](examples/decay.blood) | Fits an exponential decay to noisy measurements and reports the error |
| [Heat](examples/heat.blood) | Simulates heat spreading over a two-dimensional plate |

```sh
blood run --release examples.sensors.main < examples/data/sensors.csv
```

## Evidence and limits

The [test protocol](CONTRIBUTING.md) covers guarded native execution,
generated inputs, invalid borrows, a separate consumer and NumPy comparisons
using the original floating-point bits. Matrix results are checked with
tolerances because providers can round differently.

In the [published runs](benchmarks/README.md), 512×512 products with native
BLAS were within 10% of NumPy's median on every host. Accuracy has a price.
On an Apple M4, compensated totals took about 5.6× as long as NumPy's default sum
and column statistics up to 2.6×. Default covariance took 21× as long at 128
columns, or 1.7× with `covariance_blas`. Those numbers describe the measured
cases. See the [raw samples](benchmarks/results) for sizes, spread and machine details.

## Help build it

Most of the work ahead is well suited to coding agents, and every change is checked against
independent references, so a good pull request is easy to recognize. Pick
[an open issue](https://github.com/desboisGIT/hematite/issues), comment on it, then point your agent at it with
[AGENTS.md](AGENTS.md).

[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Release criteria](docs/ACCEPTANCE-v0.2.md) ·
[MIT license](LICENSE)
