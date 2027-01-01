# Scientific applications

Use Blood 0.0.30. Run these commands from the repository root.
Each program prints one JSON document. The numerical work is in Blood.
No native BLAS, external data service or Python runtime is required.

```sh
blood pkg fetch
blood run --release examples.sensors.main < examples/data/sensors.csv
blood run --release examples.decay.main < examples/data/decay.csv
blood run --release examples.heat.main
blood run --release examples.regression.main < examples/data/regression.csv
blood run --release examples.gaussian.main < examples/data/gaussian.csv
```

## Products on several threads

[Multiply large matrices faster](threads.blood) · [Its tests](threads_tests.blood)

Copy `threads.blood` into your program and change its namespace. `Threads(4)` then replaces `hematite.Portable` and uses up to four
threads for large products, with the same bits. Run `blood run --release examples.threads.main` to see if it helps on your machine.

## Reductions on several threads

[Reduce large arrays faster](reductions.blood) · [Its tests](reductions_tests.blood) · [Time it](reductions_timing.blood)

Copy `reductions.blood` into your program and change its namespace. `reduce(v, op, 4)` and `reduce_axis(v, axis, op, 4)` then use up to four
threads for large arrays. The number of threads does not change the result. [The API](../docs/API.md#reductions-on-several-threads) says when a sum can
differ from `v.sum()` in the last digit.

## Sensor measurements

[Analyze a CSV](sensors.blood) · [Input](data/sensors.csv)

The [reader](table.blood) uses Blood's CSV package, permits quoted headers
and requires a consistent column count. Both CSV examples expect one header
row, at least two usable data rows, up to 64 numeric columns and at most
2 MiB of input. An empty, nonnumeric or nonfinite value discards that
entire observation. Both reports include a skipped-row count. This
complete-case policy can bias results if missingness is systematic.

The fixture keeps eight rows and drops two. The report lists each column's
mean, sample standard deviation and largest absolute standardized value.
A constant channel fails explicitly. The final field is the flattened
row-major Pearson correlation matrix, in header order. For the supplied
measurements temperature and humidity have correlation about −0.9900.

## Linear regression

[Fit several predictors](regression.blood) · [Input](data/regression.csv)

The last column is the outcome, the others are predictors. The program adds an
intercept, solves by singular values and reports each coefficient with its standard
error, R² and the residual standard deviation. It refuses collinear predictors
and too few rows. The data is synthetic: heating demand from floor area, age
and distance, with noise. Every matrix step is one library call.

## Exponential decay

[Fit a model](decay.blood) · [Input](data/decay.csv)

The two columns contain time and positive signal. The example uses
synthetic observations of `2.5 × exp(−0.65 t)` at intervals of 0.25,
with small additive noise. At each candidate rate, project the observations
onto the exponential curve to find the least-squares amplitude. Bisect
the derivative of the fitted loss to estimate the rate.

This demonstration assumes nonnegative times including zero, a positive
time range and a single minimum bracketed by rates 0 and 2. A missing
sign change fails explicitly. The reported rate is about 0.648995 per
time unit and the half-life about 1.06803 time units. The independent
checker fits both parameters together using Gauss–Newton iterations.

## Gaussian process

[Fit a curve with its uncertainty](gaussian.blood) · [Input](data/gaussian.csv)

The two columns contain a position and a measurement. The program finds the length scale, signal size and noise that
minimise the negative log marginal likelihood. `Graph` gives the gradient, through `cholesky` and `solve`. Each step of
gradient descent moves the logarithms of the three values and uses a new graph.

The data is synthetic: `3 + 1.5 sin(x)` with normal noise of size 0.2, at 40 random positions. It was made with NumPy and the
fixed seed 20261231. There are no measurements between 6 and 8 or above 10, so the reported uncertainty grows there.

The fit takes 383 steps and finds a length scale of about 1.677, a signal of 1.424 and noise of 0.214. The loss falls from 18.532 to
10.754. The report gives the mean and standard deviation of the curve at 2.5, 5, 7 and 12. Change `points` in the program to
predict elsewhere.

The start and the step suit positions and measurements with a spread of about one to ten. Rescale other data first. The program
fails if the slopes do not reach 1e-8 in 5000 steps. It can find a local minimum, so try other starts on your own data.
The [independent check](../validation/apps.py) finds the same minimum with Newton steps in NumPy.

## Heat equation

[Evolve a grid](heat.blood)

A 25 × 33 field starts in a separable sine mode. The boundaries stay at
zero. Each explicit update combines the center with four neighbors,
using `r = diffusivity × dt / dx² = 0.2` on a square grid. Keep
`0 < r ≤ 0.25` for this stencil. The simulation takes 40 steps and
prints the full field in row-major order.

At each step the sine mode is multiplied by
`1 − 4r + 2r(cos(π/24) + cos(π/32))`. The peak after 40 steps is about
0.806944. The [independent tests](../validation/apps.py) compare all
825 cells with the discrete solution, including the zero boundaries.

## Tensor basics

- [Column centering and Gram products](main.blood) uses portable BLAS.
- [Exclusive or](xor.blood) trains a small network with Adam and predicts with it.
- [Recall](recall.blood) trains a small attention model to look up a letter in a list, and the same model without attention.
  It prints how many of 2,000 questions each one answers. [The guide](../docs/TRAINING.md#use-attention) explains it. [Its tests](recall_tests.blood).
- [Interleaved channels](views.blood) uses borrowed views and checks a
  recoverable shape error.
- [Batched predictions](native/main.blood) uses the separate native
  application manifest. It requires Accelerate or LP64 OpenBLAS.
