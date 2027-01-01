# Contributing to Hematite

A useful issue includes the Blood version, OS, CPU architecture, provider,
input shapes, strides, a small reproducer and the expected and actual
result. For numerical differences, include the tolerance and reference
calculation. Remove private input data.

## Choosing and claiming work

Working with a coding agent? [JOIN.md](JOIN.md) has a prompt to copy and the steps it follows.

[The roadmap](docs/ROADMAP.md) lists the releases up to v1.0, and each open issue belongs to one of the
[milestones](https://github.com/desboisGIT/hematite/milestones).

- `good first issue` is small, and nothing waits for it.
- `help wanted` is independent work that we leave for contributors.
- `core path` is work the next release needs. We build it when we get there, unless you claim it first.

Comment on the issue before you start. It is then yours for seven days, or longer if you say you are still
on it. An issue with an assignee or a recent claim is taken. If a release is waiting for a claimed task, we ask on the
issue and wait two days before building it ourselves, and we credit work you have shared.
For anything larger than one function, describe the public signatures on the issue before you write the code.

## Local verification

Install Blood 0.0.30 with the bundled std-store and Clang 16+ (on ARM, Clang 18+ or Apple Clang 17+). To run
native examples and comparisons, use Accelerate on macOS or install LP64
OpenBLAS on Linux. For example, on Ubuntu install `libopenblas-dev`.
The oracle and benchmark driver use Python 3.13 or later with NumPy 2.6.0.
The library itself is written in Blood.

```sh
blood pkg fetch
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install numpy==2.6.0
make verify
```

| Command | Coverage |
|---|---|
| `blood test` | Development loop. The compiler can reuse cached tests. |
| `make check` | Frozen check, lint, development, release, guarded native and 256 seeds per generated property |
| `make check SEEDS=4096` | Extended property run. The separate seed pass selects seeded tests only. |
| `blood test --engine native --asan` | Additional native AddressSanitizer run |
| `make check-docs` | Every public function and type has a `///` description, and every public function is named in `docs/API.md`. Part of `make check`. |
| `make check-snippets` | The code in the README and the skill matches the example files. Part of `make examples`. |
| `make examples` | Check the code in the README and the skill against the source, then build and execute the example programs |
| `make consumer` | Install the local Git HEAD into an isolated consumer, run it and expect compiler rejection for a dangling view and for aliased output |
| `make compare` | Release build and deterministic differential checks against NumPy and math.fsum |
| `make benchmark` | Release timings with correctness checks. See [the methodology](benchmarks/README.md). |
| `python3 benchmarks/pull_request.py --base origin/main` | Compare the speed of your last commit with `main`. Each pull request that changes the library runs this too. See [how to read the table](benchmarks/README.md#speed-of-a-pull-request). |

The consumer target uses committed source. Rerun it after committing
your edits. The other targets examine your working tree. Keep the
library package free of native capability grants and executable entry
points. Test-only Python lives outside the library code. The native
programs opt in explicitly in separate manifests.

## Reproducing numerical failures

[The driver](validation/compare.py) constructs input buffers in NumPy,
sends original f64 bit patterns and transform descriptions to
[the Blood binary](validation/main.blood), and independently performs
the operations in NumPy. It compares all dimensions before values.
Exact cases compare non-NaN bits and NaN positions. Matrix and sum/mean
comparisons on bounded random inputs use an absolute and relative
tolerance of 1e-12 each. The cancellation corpus uses two ulps against
`math.fsum` and is limited to dyadic residuals surrounded by opposite
large powers of two. It is an empirical test of compensation.

The fixed sweep checks compatible shape pairs through rank three with
extents 0–3, clipped slices with signed integer extremes, permutations
and rectangular products. It also checks arithmetic on random binary64
bit patterns and extrema on all triples drawn from nine special values.
For 360 dot products, Python's `fractions.Fraction` computes the exact
products and sum before one final conversion to f64. This keeps the
reference independent even when NumPy and Blood use the same BLAS.
Both providers use the finite comparison tolerances above.
Run the sweep alone with
`python3 validation/compare.py --grid`. Append `--case N` to replay
one generated example.

The default random seed is 20261230. For a longer run use
`make compare ROUNDS=1024`. Replay with
`python3 validation/compare.py --seed 20261230 --rounds 128 --case 0`,
substituting the options printed on failure. For a Blood property use
`blood test --release --seed 17` or the replay token reported by a VM
test. Reduce the input and keep a regression in the sibling
`*_tests.blood` file.

## Changes and releases

1. Read the [release criteria](docs/ACCEPTANCE.md). Check `blood pkg search`
   and `blood map --sig` for existing functionality. Prefer small changes
   with a demonstrated use case. Keep helpers private and public errors
   recoverable.
2. Add tests for changed behavior. For kernel work, profile the actual
   operation, compare old and new builds on the same host and publish
   accuracy, timing and allocation evidence. Record tradeoffs and failed
   approaches in [the engineering log](docs/ENGINEERING.md).
3. Update public contracts and executable examples together. Run
   `make verify` and submit a focused pull request with the verification
   commands and platform. All three hosted systems must pass: Linux on x86-64, Linux on ARM and macOS on ARM.
   A change to documentation, pictures or the website only runs one short job, `docs`.
4. For a release, tag the exact verified commit, push that tag, then add
   the public tag in a fresh consumer with a separate package cache.
   Run the portable and native examples and confirm the locked commit.
