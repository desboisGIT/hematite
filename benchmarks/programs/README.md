# Twelve whole programs

Small programs that people write with arrays, once with [Hematite](programs.blood) and once with [NumPy](programs.py). Each one has at most 25 lines.
They show what a user gets, which a table of single functions can't.

Median time of one call on an Apple M4 with one thread. Hematite uses its pure Blood products, and NumPy 2.6.0 uses Apple's Accelerate.
Below 1.00, Hematite takes less time. The median of the twelve ratios is **0.72**.

| Program | Work | Hematite, µs | NumPy, µs | Ratio |
|---|---|---:|---:|---:|
| spectrogram | 127 windows of 256 samples | 125.9 | 115.2 | 1.09 |
| resample | 12,000 readings at 6,000 times | 66.7 | 156.6 | 0.43 |
| components | 800 × 10 values, 8% missing | 52.3 | 52.3 | 1.00 |
| logistic | 1,024 × 12 values, 60 steps | 343.2 | 840.2 | 0.41 |
| eliminate | 48 equations | 61.4 | 362.8 | 0.17 |
| ratings | 96 × 80 ratings, 35 steps | 551.1 | 526.1 | 1.05 |
| options | 100,000 prices for 5 options | 2,954.6 | 2,492.3 | 1.19 |
| edges | 258 × 258 pixels | 267.0 | 285.7 | 0.93 |
| nearest | 64 queries, 1,024 points | 85.3 | 97.7 | 0.87 |
| clusters | 1,200 points, 12 rounds | 854.2 | 1,514.8 | 0.56 |
| chain | 48 states | 6.4 | 25.7 | 0.25 |
| kalman | 512 readings, one at a time | 2.8 | 123.8 | 0.02 |

**NumPy is still faster in three of them**, by 5% to 19%: `ratings`, `spectrogram` and `options`. In v0.5.2 the median ratio was 1.32.

`kalman` shows Blood's own loops more than Hematite, because Python is slow at single numbers. On [an AMD EPYC server](../README.md#on-x86-64) the median ratio is 0.57.

## Run it

```sh
blood build --release --frozen benchmarks.programs.main -o build/run-programs
python benchmarks/programs/compare.py
```

This takes half a minute. [compare.py](compare.py) makes the inputs, lets both sides take turns, and stops if a result differs from NumPy's by more than 1e-10.
The table comes from [these results](../results/apple-m4-programs.json). [The log](../../docs/ENGINEERING.md#2027-01-01--whole-programs-as-fast-as-numpy-184) says where the time goes.
