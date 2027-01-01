# Twelve whole programs

Small programs that people write with arrays, once with [Hematite](programs.blood) and once with [NumPy](programs.py). Each one has at most 25 lines.
They show what a user gets, which a table of single functions can't.

Median time of one call on an Apple M4 with one thread. Hematite uses its pure Blood products, and NumPy 2.6.0 uses Apple's Accelerate.
Below 1.00, Hematite takes less time. The median of the twelve ratios is **0.77**.

| Program | Work | Hematite, µs | NumPy, µs | Ratio |
|---|---|---:|---:|---:|
| spectrogram | 127 windows of 256 samples | 233.5 | 114.6 | 2.04 |
| resample | 12,000 readings at 6,000 times | 66.9 | 145.5 | 0.46 |
| components | 800 × 10 values, 8% missing | 83.6 | 58.3 | 1.43 |
| logistic | 1,024 × 12 values, 60 steps | 335.0 | 869.9 | 0.39 |
| eliminate | 48 equations | 80.9 | 364.6 | 0.22 |
| ratings | 96 × 80 ratings, 35 steps | 563.0 | 554.0 | 1.02 |
| options | 100,000 prices for 5 options | 3,086.8 | 2,782.4 | 1.11 |
| edges | 258 × 258 pixels | 271.0 | 280.0 | 0.97 |
| nearest | 64 queries, 1,024 points | 93.1 | 98.0 | 0.95 |
| clusters | 1,200 points, 12 rounds | 876.0 | 1,511.9 | 0.58 |
| chain | 48 states | 8.6 | 26.8 | 0.32 |
| kalman | 512 readings, one at a time | 2.8 | 123.7 | 0.02 |

**NumPy is still faster in four of them.** In `ratings` the difference is about 2%. The others wait for known work:

- `spectrogram` copies the windows into an array one by one, and `assign` is slow ([#37](https://github.com/desboisGIT/hematite/issues/37)). With a plain loop for that copy, the ratio is 1.13.
- `components` fills the missing cells with `where` ([#36](https://github.com/desboisGIT/hematite/issues/36)).
- `options` takes the larger of each gain and zero ([#38](https://github.com/desboisGIT/hematite/issues/38)). Its ratio moved between 1.1 and 1.25 from run to run.

`kalman` shows Blood's own loops more than Hematite, because Python is slow at single numbers. See also the [first Linux results on AMD](../README.md#first-results-on-ryzen-7-7700x).

## Run it

```sh
blood build --release --frozen benchmarks.programs.main -o build/run-programs
python benchmarks/programs/compare.py
```

This takes half a minute. [compare.py](compare.py) makes the inputs, lets both sides take turns, and stops if a result differs from NumPy's by more than 1e-10.
The table comes from [these results](../results/apple-m4-programs.json). [The log](../../docs/ENGINEERING.md#2027-01-01--whole-programs-as-fast-as-numpy-184) says where the time goes.
