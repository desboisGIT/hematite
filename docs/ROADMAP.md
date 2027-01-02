# Roadmap to v1.0

Hematite aims to be the numerical foundation of Blood: NumPy-style arrays, with automatic differentiation
and neural network training. This page says what each release is for, when we aim to ship it, how we will know it is
done, and [where you can help](#who-does-what).

## Timeline

| Release | Theme | Target | Done when |
|---|---|---|---|
| **v0.1** | Reliable arrays: views, broadcasting, reductions, matrix products | Released | |
| **v0.2** | Scientific computing: math, masks, statistics, random numbers, NumPy files | Released | |
| **v0.3** | Everyday arrays: `f32`, indexing, fast portable products, linear algebra | Released | |
| **v0.4** | Automatic differentiation | Released | |
| **v0.5** | Neural networks | Released | |
| **v0.6** | [Speed and memory](#v06-speed-and-memory) | Released | |
| **v0.7** | More kinds of data | February 2027 | The 100 most used NumPy functions each have an equivalent, or a written reason why not |
| **v0.8** | GPU and other backends | March 2027, if Blood allows | The v0.5 network trains on a GPU by changing one line |
| **v0.9** | Freeze and harden | April 2027 | Every public name has been reviewed, and four weeks pass without a breaking change |
| **v1.0** | Stable | Not before May 2027 | At least three independent projects have used it through two releases |

These are targets, not promises. A release ships when it meets its criteria, even if that is late. The first four
releases were published on 30 and 31 December 2026, v0.5 came before its target of mid-January, and v0.6 before the end of January. Later ones will be slower: they are larger, and v1.0 depends on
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
[blood-torch](https://github.com/tribaxat/blood-torch) also train neural networks in Blood. Look at them too if that is
what you need. Hematite's part is gradients for general arrays, statistics and linear algebra, in both element types.

### v0.5 Neural networks

Train small and medium networks on the CPU. [The guide](TRAINING.md) shows how.

- Layers: dense, convolution, pooling, layer normalization, dropout and embedding.
- A cross-entropy loss, and the gradient descent, momentum and Adam optimizers.
- Saving and loading weights as safetensors, so that they move to and from Python.
- [Published accuracy and training time](../examples/images/README.md#five-seeds-on-apple-m4), compared with the same network in PyTorch. The accuracy
  is the same, 93.83% on average over five seeds. PyTorch was faster, with 227 ms against 262 ms ([raw results](../benchmarks/results/apple-m4-images.json)).
- Not included: batch normalization, and recurrent and attention layers.
- The exact criteria are in [the v0.5 contract](ACCEPTANCE-v0.5.md).

### v0.6 Speed and memory

The goal was that no everyday operation takes more than twice NumPy's time on the same machine, except where we say why. On an Apple M4,
[one of 56 functions](../benchmarks/README.md#everyday-functions-against-numpy) still does: f64 sums of rows, which correct rounding errors. On x86-64 processors with AVX-512 more
work is left.

- SIMD versions of `exp`, `log`, `sin` and `cos` with stated error limits, released in v0.5.1.
- Arithmetic that updates an array in place, with `Tensor.apply`.
- Sums and means over a whole array in several lanes.
- Gradients of many slices of one array, without a full copy for each slice.
- The full checks on Linux on ARM.
- Large matrix products on several threads, with [a provider to copy](../examples/threads.blood).
- Large reductions on several threads, with [a file to copy](../examples/reductions.blood). The program chooses the number of threads.
- SIMD versions of `tan`, `log1p` and `pow`, and f32 math in eight lanes.
- Views of up to four axes without an allocation, so small arrays are faster.
- [Tables of numbers as text](API.md#tables-as-text), such as CSV files, read straight into an array and written.
- Unique values with counts, set operations and histograms.
- Faster equations and factorizations on larger matrices, and [stacks of matrices](API.md#stacks-of-matrices) in one call.
- Interpolation, convolution and correlation of vectors, weighted averages and the trapezoid rule.
- Gradients of `einsum`, variances and standard deviations, running totals, and `maximum` and `minimum` of two arrays.
- [Attention](TRAINING.md#use-attention) with masks, and [batch normalization](TRAINING.md#use-batch-normalization) for training and afterwards.
- Reductions that skip NaN, products, and `any`, `all` and counts along one axis of a mask.
- [Slowdowns shown in the pull request](../benchmarks/README.md#speed-of-a-pull-request) that causes them.
- Faster `concatenate`, `stack`, `assign`, `compare`, `where`, extremes, `abs`, `sqrt`, `clip`, and sums and deviations of rows.
- `sort` and `argsort` along any axis.

### v0.7 More kinds of data

- Integer and boolean arrays with written rules for overflow and conversion.
- Sorting, unique values, set operations, histograms, quantiles and `einsum` are already in v0.6.
- More `.npy` types. `.npz` archives and tables as text are already in v0.6.
- Close the gaps in the [100 NumPy calls](NUMPY.md) or explain why we leave them out.

### v0.8 GPU and other backends

- One small interface that a backend implements. The CPU code becomes the first backend.
- One GPU backend, held to the same tests as the CPU with stated tolerances.
- This needs a stable way to reach a GPU from Blood. If there is none by then, v0.9 and v1.0 go ahead without it.
- [What works today](GPU.md): a matrix product and a training step ran on an Apple GPU. The advice is to wait for a stable route.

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
