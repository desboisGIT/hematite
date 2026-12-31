# Roadmap to v1.0

Hematite aims to be the numerical foundation of Blood: what NumPy is to Python today, and in time what
PyTorch is. This page says what each release is for, when we aim to ship it, how we will know it is
done, and [where you can help](#who-does-what).

## Timeline

| Release | Theme | Target | Done when |
|---|---|---|---|
| **v0.1** | Reliable arrays: views, broadcasting, reductions, matrix products | Released | |
| **v0.2** | Scientific computing: math, masks, statistics, random numbers, NumPy files | Released | |
| **v0.3** | Everyday arrays: `f32`, indexing, fast portable products, linear algebra | Released | |
| **v0.4** | Automatic differentiation | Released | |
| **v0.5** | Neural networks | Mid-January 2027 | A small convolutional network trains, saves, loads and predicts, all in Blood |
| **v0.6** | Speed and memory | End of January 2027 | No everyday operation takes more than twice NumPy's time on the same machine, except where we document why |
| **v0.7** | More kinds of data | February 2027 | The 100 most used NumPy functions each have an equivalent, or a written reason why not |
| **v0.8** | GPU and other backends | March 2027, if Blood allows | The v0.5 network trains on a GPU by changing one line |
| **v0.9** | Freeze and harden | April 2027 | Every public name has been reviewed, and four weeks pass without a breaking change |
| **v1.0** | Stable | Not before May 2027 | At least three independent projects have used it through two releases |

These are targets, not promises. A release ships when it meets its criteria, even if that is late. The first three
releases were all published on 30 December 2026, and v0.4 on 31 December. Later ones will be slower: they are larger, and v1.0 depends on
other people using the library. Progress is on the [milestones](https://github.com/desboisGIT/hematite/milestones).

## What would make it hard to skip

1. **It covers the everyday work.** Most array code in a Blood program should need no second library.
2. **You can trust the numbers.** Every operation is compared with an independent reference, and
   the accuracy rules are written down.
3. **It is fast without native code.** Projects that refuse FFI should not pay for it with slow products.
4. **Other libraries can build on it.** Plain slices in and out, no capabilities, no surprises.
5. **Coding agents get it right first time.** Accurate signatures, a tested skill and clear errors.

## Goals of each release

### v0.4 Automatic differentiation

Write a calculation once and get its exact gradient, in `f32` or `f64`.

- A graph that records array operations and runs backwards through them.
- Gradients for arithmetic with broadcasting, math functions, sums and means, matrix products, reshaping and picking rows.
- Gradients through `solve` and `cholesky`, so that fitted models and statistics can be differentiated too.
- A public gradient checker that anyone can use on their own functions.
- Every rule is checked against finite differences in `f64`.
- The exact criteria are in [the v0.4 contract](ACCEPTANCE-v0.4.md).

[bloodspark](https://github.com/gl00mt1t4n/bloodspark), [hemera](https://github.com/aahmed-se/hemera) and
[blood-torch](https://github.com/tribaxat/blood-torch) already train neural networks in Blood. Look at them if that is
what you need today. Hematite's part is gradients for general arrays, statistics and linear algebra, in both element types.

### v0.5 Neural networks

- Layers: dense, convolution, pooling, layer normalization, dropout and embedding.
- Losses, weight initialization, and the SGD, momentum and Adam optimizers.
- Saving and loading weights as safetensors, so that they move to and from Python.
- Published accuracy and training time, compared with the same network in PyTorch.
- The exact criteria are in [the v0.5 contract](ACCEPTANCE-v0.5.md).

### v0.6 Speed and memory

- Products and large reductions on several threads, chosen by the program and never by surprise.
- SIMD versions of `exp`, `log`, `sin`, `cos` and `tan` with stated error limits.
- Arithmetic that writes into existing arrays, and fewer allocations for small ones.
- A benchmark history, so that a slowdown shows up in the pull request that causes it.

### v0.7 More kinds of data

- Integer and boolean arrays with [proposed rules for overflow and conversion](INTEGERS.md).
- Sorting, unique values, histograms, quantiles, set operations and `einsum`.
- `.npz` archives, more `.npy` types, and reading a CSV straight into an array.
- A page that lists each NumPy call beside its Hematite equivalent.

### v0.8 GPU and other backends

- One small interface that a backend implements. The CPU code becomes the first backend.
- One GPU backend, held to the same tests as the CPU with stated tolerances.
- This needs a stable way to reach a GPU from Blood. If there is none by then, v0.9 and v1.0 go ahead without it.

### v0.9 Freeze and harden

- Review every public name, argument and error. Rename now or keep it for good.
- Random and hostile input for every function that reads a file.
- Windows in CI, and the newest Blood release as well as the pinned one.
- A guide for each kind of user: from NumPy, from PyTorch, and for library authors.

### v1.0 Stable

- Code written for v1.0 keeps compiling through every 1.x release.
- A written policy for deprecations, supported Blood versions and security reports.
- More than one person can review and publish a release.

## Who does what

There is always something open that you or your coding agent can start today.

| Label | Meaning |
|---|---|
| [`good first issue`](https://github.com/desboisGIT/hematite/labels/good%20first%20issue) | Small and self-contained. Nothing else waits for it. |
| [`help wanted`](https://github.com/desboisGIT/hematite/labels/help%20wanted) | Useful and independent. We leave it for you and do not plan to build it ourselves. |
| [`core path`](https://github.com/desboisGIT/hematite/labels/core%20path) | The next release needs it. We will build it when we get there, unless you claim it first. |

- **Claim a task with a comment.** It is then yours for seven days, or longer if you say you are still on it.
- **We assign ourselves before we start.** An issue with an assignee or a claim is taken. Anything else is free.
- **We will not wait forever.** If a release needs a claimed task, we ask on the issue first. After two days without an answer we may
  build it, and we credit any work you shared.
- **We keep at least ten unclaimed tasks open**, in different sizes and areas.
- **Your own idea is welcome.** [Open an issue](https://github.com/desboisGIT/hematite/issues) with the program you are trying to
  write. That counts for more than any plan here.

[CONTRIBUTING.md](../CONTRIBUTING.md) explains the checks, and [AGENTS.md](../AGENTS.md) is for coding agents.

## What stays fixed

- Criteria are written before the code, and failed experiments are recorded in [the log](ENGINEERING.md).
- No speed-up may change results without saying so.
- Hematite needs no capabilities and no FFI, and neither may its dependencies.
- We reuse good Blood packages and credit them.
