# CPU measurements

## v0.2.0

Measured on 2026-12-30 at [943aff0](https://github.com/desboisGIT/hematite/commit/943aff0). Later
commits up to the release do not change library code. The v0.1 column is the published v0.1.0
library built and run alongside. Each cell is **median microseconds per call [Q1–Q3]** over nine
samples, using the [protocol below](#protocol).

**What changed.** Work on columns and transposed arrays takes 0.26 to 0.61 of the v0.1 time,
except the large transposed copy on Linux at 0.85. Everything else is within about 10% of v0.1. The largest
increase was 10% for reversed addition on the shared macOS machine, whose kernel did not change.

**Where NumPy is more than twice as fast**

- **Totals.** Compensated sums took 5.6 to 9.4 times as long, and up to 15 times on transposed input, where
  NumPy reads in memory order. Keeping the documented order and compensation is deliberate.
- **Large column statistics.** Column sums took 2.6 to 7.3 times as long at n = 1024, centering
  2.0 to 2.9 and standard deviation 2.0 to 2.4. The same compensation applies.
- **Default covariance.** 12 to 27 times as long at n = 128, because every pair of columns is a
  compensated product. `covariance_blas` with a native provider took 1.4 to 1.7 times as long.
- **`exp`.** 4.3 times as long at n = 128 on Linux. Values are computed one at a time.
- **Smaller gaps.** Allocating a new result took 2.2 times as long at n = 1024 on Linux. Copying a small
  transposed array took 2.1 times as long on the M4.
- **`blas.Ref`.** The portable product took 118 ms at n = 512 on the M4 against 0.6 ms with Accelerate.
  A faster portable kernel is [planned for v0.3](../docs/ROADMAP.md).

### Apple M4, local macOS

[Raw samples](results/apple-m4-v0.2.json) · Python 3.15.2 · NumPy 2.6.0

| Operation | n | v0.2 | v0.1 | NumPy |
|---|---:|---:|---:|---:|
| Column sums | 128 | 5.3 [5.3–5.3] | 11.3 [11.0–11.5] | 3.1 [3.1–3.1] |
| Column sums | 1024 | 356.8 [344.2–380.4] | 1,081.9 [974.7–1,139.8] | 139.6 [137.7–141.0] |
| Center columns | 128 | 10.1 [10.1–10.5] | 16.7 [16.4–17.0] | 8.4 [8.2–8.7] |
| Center columns | 1024 | 655.2 [642.0–696.7] | 1,353.5 [1,307.5–1,401.8] | 319.9 [314.4–320.6] |
| Sum, transposed | 128 | 11.2 [11.1–11.5] | 32.8 [32.6–33.2] | 2.0 [1.9–2.0] |
| Sum, transposed | 1024 | 971.8 [958.6–992.8] | 2,348.0 [2,331.3–2,380.2] | 124.1 [122.9–125.8] |
| Copy, transposed | 128 | 11.4 [11.2–11.5] | 32.7 [32.2–32.9] | 5.5 [5.5–5.5] |
| Copy, transposed | 1024 | 1,050.8 [978.8–1,093.8] | 2,363.1 [2,148.0–2,389.0] | 851.0 [845.5–859.2] |
| Standard deviation by column | 128 | 29.0 [28.9–39.7] | – | 27.1 [26.9–27.2] |
| Standard deviation by column | 1024 | 1,346.4 [1,341.8–1,500.8] | – | 572.7 [562.5–599.1] |
| exp | 128 | 40.5 [40.2–41.0] | – | 31.0 [30.8–31.2] |
| exp | 1024 | 2,617.6 [2,609.1–2,619.5] | – | 1,984.6 [1,955.5–1,994.4] |
| Sum | 128 | 10.7 [10.5–10.8] | 10.8 [10.5–10.9] | 1.9 [1.9–2.0] |
| Sum | 1024 | 697.3 [689.7–704.2] | 699.8 [694.5–711.2] | 125.2 [123.3–125.6] |
| Add | 128 | 3.8 [3.7–4.7] | 3.9 [3.9–9.8] | 3.8 [3.8–3.8] |
| Add | 1024 | 229.8 [227.6–238.8] | 227.5 [220.8–235.6] | 216.7 [210.5–221.6] |
| Add, new result | 128 | 4.1 [4.0–4.1] | 4.1 [4.0–4.2] | 3.3 [3.2–3.3] |
| Add, new result | 1024 | 298.7 [294.5–321.7] | 301.3 [298.6–309.3] | 216.1 [214.0–218.5] |
| Add a row | 128 | 3.8 [3.8–3.9] | 3.8 [3.7–3.8] | 4.0 [4.0–4.2] |
| Add a row | 1024 | 238.9 [236.0–242.3] | 241.0 [238.5–242.7] | 177.0 [171.2–178.9] |
| Add, reversed | 128 | 8.1 [8.0–8.1] | 8.1 [8.0–8.2] | 8.2 [8.1–8.4] |
| Add, reversed | 1024 | 457.6 [451.1–465.4] | 467.7 [466.9–474.7] | 523.1 [518.6–526.8] |
| Covariance | 32 | 13.6 [12.9–13.7] | – | 10.6 [10.5–10.8] |
| Covariance | 128 | 787.3 [776.9–792.8] | – | 37.1 [31.2–37.5] |
| Covariance, native BLAS | 32 | 5.1 [5.0–5.2] | – | 10.2 [10.1–10.4] |
| Covariance, native BLAS | 128 | 63.6 [63.1–65.6] | – | 37.2 [31.5–37.4] |
| Matrix product, native BLAS | 128 | 9.5 [9.4–9.6] | 9.4 [9.4–9.4] | 12.1 [12.1–12.2] |
| Matrix product, native BLAS | 512 | 611.9 [610.0–616.8] | 615.0 [607.2–635.2] | 615.3 [607.9–618.4] |
| Matrix product, `blas.Ref` | 128 | 1,836.2 [1,798.7–1,838.8] | 1,842.8 [1,816.5–1,861.6] | – |
| Matrix product, `blas.Ref` | 512 | 118,112.6 [117,873.2–118,654.4] | 118,245.9 [117,161.8–118,727.9] | – |

### AMD EPYC 9V74, hosted Linux

[Raw samples](results/ci-linux-v0.2.json) · Python 3.13.18 · NumPy 2.6.0

| Operation | n | v0.2 | v0.1 | NumPy |
|---|---:|---:|---:|---:|
| Column sums | 128 | 6.1 [6.0–6.3] | 22.2 [22.2–22.5] | 4.7 [4.7–4.7] |
| Column sums | 1024 | 733.4 [727.2–740.6] | 2,341.5 [2,335.8–2,564.9] | 187.3 [185.6–189.7] |
| Center columns | 128 | 14.0 [13.5–14.3] | 29.9 [29.8–30.3] | 13.3 [12.6–13.5] |
| Center columns | 1024 | 1,260.2 [1,252.0–1,275.3] | 2,926.3 [2,854.7–3,211.9] | 442.3 [441.5–443.8] |
| Sum, transposed | 128 | 23.7 [23.4–23.8] | 68.2 [67.5–68.4] | 3.0 [3.0–3.0] |
| Sum, transposed | 1024 | 2,241.4 [2,231.8–2,359.4] | 5,493.4 [5,379.1–5,537.6] | 168.9 [166.6–170.3] |
| Copy, transposed | 128 | 14.6 [13.8–14.7] | 55.4 [55.0–56.2] | 15.7 [15.5–15.8] |
| Copy, transposed | 1024 | 3,513.6 [3,366.0–3,516.6] | 4,145.0 [4,116.1–4,177.0] | 6,376.8 [6,374.9–6,399.0] |
| Standard deviation by column | 128 | 21.5 [21.1–21.8] | – | 23.8 [23.7–24.5] |
| Standard deviation by column | 1024 | 1,973.4 [1,944.0–1,996.8] | – | 872.2 [867.6–875.7] |
| exp | 128 | 66.4 [62.4–66.9] | – | 15.5 [15.4–15.5] |
| exp | 1024 | 3,999.7 [3,994.2–4,034.7] | – | 2,206.2 [2,198.8–2,220.4] |
| Sum | 128 | 22.3 [22.2–22.4] | 22.2 [22.2–22.3] | 3.0 [3.0–3.1] |
| Sum | 1024 | 1,418.8 [1,417.3–1,422.2] | 1,418.7 [1,415.5–1,423.1] | 167.6 [167.0–168.3] |
| Add | 128 | 5.0 [4.9–5.2] | 5.0 [4.9–5.6] | 3.9 [3.8–3.9] |
| Add | 1024 | 403.4 [384.5–413.3] | 422.0 [413.9–443.2] | 288.8 [281.4–304.1] |
| Add, new result | 128 | 6.1 [6.0–6.5] | 6.2 [6.2–6.5] | 3.9 [3.9–4.0] |
| Add, new result | 1024 | 692.4 [641.6–708.8] | 708.2 [660.7–722.4] | 309.5 [302.4–320.4] |
| Add a row | 128 | 6.2 [6.2–6.3] | 6.4 [6.3–6.5] | 5.4 [5.4–5.4] |
| Add a row | 1024 | 341.4 [340.5–348.2] | 345.4 [344.9–349.8] | 292.5 [291.8–293.8] |
| Add, reversed | 128 | 9.2 [9.1–9.3] | 9.0 [9.0–9.1] | 9.6 [9.5–9.6] |
| Add, reversed | 1024 | 649.9 [632.3–677.7] | 700.0 [685.0–713.6] | 641.1 [621.8–645.6] |
| Covariance | 32 | 23.6 [23.4–23.7] | – | 20.2 [19.8–20.6] |
| Covariance | 128 | 1,322.0 [1,321.1–1,329.4] | – | 110.1 [108.5–110.4] |
| Covariance, native BLAS | 32 | 6.1 [6.0–6.2] | – | 19.8 [19.5–20.2] |
| Covariance, native BLAS | 128 | 153.6 [153.3–159.2] | – | 109.5 [107.4–120.0] |
| Matrix product, native BLAS | 128 | 88.2 [88.1–88.5] | 88.1 [88.0–88.4] | 89.3 [89.0–89.5] |
| Matrix product, native BLAS | 512 | 5,114.9 [5,059.9–5,136.9] | 5,090.2 [5,076.8–5,092.1] | 5,027.0 [5,024.1–5,044.9] |
| Matrix product, `blas.Ref` | 128 | 2,086.7 [2,076.7–2,105.3] | 2,077.4 [2,059.7–2,162.3] | – |
| Matrix product, `blas.Ref` | 512 | 319,118.4 [318,081.7–322,723.6] | 322,542.5 [316,945.4–323,333.7] | – |

### Virtual Apple M1, hosted macOS

[Raw samples](results/ci-macos-v0.2.json) · Python 3.13.17 · NumPy 2.6.0

| Operation | n | v0.2 | v0.1 | NumPy |
|---|---:|---:|---:|---:|
| Column sums | 128 | 9.1 [9.1–9.4] | 30.4 [30.1–30.6] | 4.6 [4.5–4.6] |
| Column sums | 1024 | 1,394.6 [1,035.0–1,571.1] | 4,143.8 [3,158.7–4,288.3] | 192.3 [186.5–202.8] |
| Center columns | 128 | 16.0 [15.9–16.4] | 38.3 [38.3–39.8] | 12.7 [12.5–12.9] |
| Center columns | 1024 | 2,320.8 [2,280.5–2,385.7] | 4,833.3 [4,695.2–4,855.6] | 1,181.3 [1,175.6–1,216.9] |
| Sum, transposed | 128 | 32.1 [31.9–32.9] | 54.8 [53.9–55.0] | 3.7 [3.3–3.8] |
| Sum, transposed | 1024 | 3,651.7 [3,637.9–3,972.0] | 6,359.4 [6,324.4–6,697.5] | 247.0 [211.9–259.3] |
| Copy, transposed | 128 | 16.9 [16.2–17.6] | 53.0 [50.6–53.3] | 8.6 [8.2–8.6] |
| Copy, transposed | 1024 | 3,510.8 [3,439.0–3,852.8] | 6,597.8 [6,592.2–7,389.7] | 2,690.7 [2,610.9–2,908.6] |
| Standard deviation by column | 128 | 30.9 [29.7–31.0] | – | 134.3 [132.7–135.3] |
| Standard deviation by column | 1024 | 4,190.0 [3,999.7–4,423.4] | – | 2,053.0 [2,009.8–2,256.5] |
| exp | 128 | 82.2 [81.7–82.8] | – | 46.5 [45.5–47.5] |
| exp | 1024 | 6,289.5 [5,976.8–7,859.8] | – | 3,677.9 [3,509.5–4,014.4] |
| Sum | 128 | 30.1 [29.8–32.8] | 30.1 [30.0–30.5] | 3.2 [3.2–3.2] |
| Sum | 1024 | 1,943.6 [1,914.4–1,952.5] | 1,978.1 [1,935.7–2,036.9] | 257.4 [249.3–262.1] |
| Add | 128 | 4.5 [4.4–4.6] | 4.5 [4.4–4.5] | 4.8 [4.8–4.8] |
| Add | 1024 | 406.4 [403.2–414.8] | 437.0 [410.8–463.9] | 464.7 [418.5–588.1] |
| Add, new result | 128 | 5.6 [5.5–5.8] | 5.7 [5.6–5.8] | 4.6 [4.5–4.6] |
| Add, new result | 1024 | 992.6 [982.6–1,187.9] | 1,008.1 [951.2–1,169.0] | 804.6 [772.0–842.2] |
| Add a row | 128 | 4.7 [4.7–4.8] | 4.8 [4.8–4.9] | 5.1 [5.1–5.2] |
| Add a row | 1024 | 332.5 [317.3–341.9] | 331.9 [323.9–347.8] | 296.3 [277.6–301.0] |
| Add, reversed | 128 | 12.7 [12.0–13.4] | 12.3 [11.9–12.6] | 12.6 [12.5–12.7] |
| Add, reversed | 1024 | 1,062.6 [949.5–1,141.7] | 965.6 [899.7–1,035.8] | 1,009.1 [993.4–1,165.7] |
| Covariance | 32 | 34.4 [30.4–35.2] | – | 30.1 [29.2–32.7] |
| Covariance | 128 | 3,077.5 [2,097.7–4,074.3] | – | 112.9 [104.8–127.2] |
| Covariance, native BLAS | 32 | 11.0 [9.7–14.6] | – | 23.6 [20.4–27.6] |
| Covariance, native BLAS | 128 | 142.6 [141.2–144.0] | – | 102.9 [100.8–109.9] |
| Matrix product, native BLAS | 128 | 107.6 [106.5–110.9] | 106.8 [105.0–109.0] | 107.7 [106.6–108.1] |
| Matrix product, native BLAS | 512 | 7,066.6 [7,023.6–7,134.0] | 7,012.2 [6,928.1–7,463.4] | 7,169.9 [7,014.9–7,473.8] |
| Matrix product, `blas.Ref` | 128 | 2,651.6 [2,620.5–2,690.8] | 2,739.8 [2,711.7–2,771.2] | – |
| Matrix product, `blas.Ref` | 512 | 204,035.6 [199,524.7–208,862.2] | 204,498.7 [201,402.5–209,347.8] | – |

## v0.1.0

These are observations from [commit b80a2e8](https://github.com/desboisGIT/hematite/commit/b80a2e8000c3895649075d4fa5a7f291c714016d)
on 2026-12-30. The
[hosted run](https://github.com/desboisGIT/hematite/actions/runs/52780738805)
includes both operating systems. Full results below include the slower
cases. Different machines, load, thread policies and BLAS builds can
substantially change these measurements.

### Reproduce

Install Blood 0.0.28 with its matching std-store and Clang 16+. Native
runs require Apple's Accelerate or LP64 OpenBLAS. From the repository root,
use a Python environment with NumPy 2.6.0 and run the following.

```sh
blood pkg fetch
make verify
make benchmark
```

[The Blood executable](main.blood) times kernels internally using
`std.perf.now_ns()`. [The driver](run.py) times NumPy in process with
`time.perf_counter_ns()`. The JSON report in `build/results.json`
contains elapsed nanoseconds for each sample, repetitions per sample,
Blood thread-local allocation counts, toolchains and environment.
Each table cell below gives **median microseconds per call [Q1–Q3]**.
Divide each raw elapsed time by iterations and by 1,000 to recover the
individual observations. Quartiles use linear interpolation.

For a paired comparison, keep the old executable outside the build tree
and pass its path to `python3 benchmarks/run.py --baseline PATH`. Use
`--only add row reverse` to restrict the workloads and `--samples 15`
for more repetitions. Example profiling commands follow.

```sh
blood profile benchmarks.main --release --no-checksum --lines -- row 128 20000 3
blood profile benchmarks.main --release --fn hematite.row --asm
```

### Protocol

- Square, C-order f64 arrays use the flattened index modulo 17 or 13,
  offset by 8 or 6 and divided by 8. Products and sums are exactly
  representable for these cases. No conversion, generation, process
  startup, verification or printing is timed.
- Before timing, check each result against an independent computation.
  Blood checks every output using scalar loops. NumPy uses einsum for
  matrix products and subtraction of a negated operand for addition.
  A separate differential test covers less regular inputs.
- Each implementation runs in two blocks in opposite order. Each block
  starts with a correctness call and three warm-ups. Collect four samples
  then five. A sample repeats small elementwise kernels 128 times and
  large ones eight times. Native matrix calls repeat 50 and five times
  respectively. The reference provider runs once per sample.
- The driver sets VECLIB_MAXIMUM_THREADS, OPENBLAS_NUM_THREADS,
  MKL_NUM_THREADS and OMP_NUM_THREADS to one before process start or
  NumPy import. These are requests. Actual provider thread counts were
  not measured. The hosted machines are shared and may be virtualized.
- Input views and the destination are prepared outside the timer.
  **Allocate** includes fresh result allocation in both languages.
  Other array-producing cases reuse a destination and include Hematite
  shape checks and any internal allocations. Row adds a length-n vector.
  Reverse reads the left operand in reverse column order. Sum uses
  Hematite's compensated order and NumPy's default reduction.
- Matmul calls `matmul_into`. Direct CBLAS goes through Blood's official
  `blas.cblas.Live` service without Hematite matrix planning. The reference
  column uses `blas.Ref` through the same Hematite interface. Native
  Hematite and direct CBLAS share a backend. NumPy also uses Accelerate
  on the Macs and its own OpenBLAS build on Linux.

### Reading the results

On all three systems, native 512×512 products ran within 10% of NumPy's
median. Matrix throughput largely reflects the BLAS provider. The
portable three-loop reference took tens to hundreds of times as long
as a native call. Use native BLAS for heavy matrix workloads when allowed.

The accuracy-oriented sum was 5–10× slower than NumPy on this corpus.
Profiling located the work in the loop-carried compensated accumulator.
It preserves the unit term in `[1e30, 1, -1e30]`. This tradeoff is deliberate.
No speed or accuracy result here generalizes to every shape or value.

The hosted Mac's 128×128 row case had two clusters, 5.13–5.33 and
12.76–15.57 µs, versus 5.75–6.26 µs for NumPy. Its median was 2.14×
NumPy's. The same code on the local M4 and Linux runner was faster than
NumPy for that case. The M4 profile put 23 of 26 samples in the vector
loop and 3 in row addressing. Broadcasting allocated three metadata
buffers per call. The virtual machine slowdown's cause remains uncertain.
See the [engineering log](../docs/ENGINEERING.md) for experiments.

### Apple M4, local macOS

[Raw samples](results/apple-m4.json) · Apple Accelerate · Python 3.15.2 · NumPy 2.6.0

| Operation | n | Hematite | NumPy |
|---|---:|---:|---:|
| Add | 128 | 3.78 [3.76–7.36] | 4.29 [4.28–4.29] |
| Add | 1024 | 240.26 [230.55–240.64] | 237.13 [236.92–237.66] |
| Allocate | 128 | 4.53 [4.53–4.53] | 4.02 [4.02–4.02] |
| Allocate | 1024 | 312.96 [310.12–317.65] | 237.15 [236.02–237.44] |
| Row | 128 | 3.30 [3.30–3.31] | 4.96 [4.95–4.98] |
| Row | 1024 | 193.85 [193.20–194.44] | 204.97 [203.92–207.62] |
| Reverse | 128 | 9.34 [9.32–9.34] | 9.96 [9.95–10.00] |
| Reverse | 1024 | 528.16 [526.71–531.11] | 560.42 [555.74–564.59] |
| Sum | 128 | 12.32 [12.31–12.33] | 2.32 [2.30–2.34] |
| Sum | 1024 | 823.18 [789.82–824.46] | 134.67 [134.53–136.04] |

| Matmul n | Hematite native | NumPy | Direct CBLAS | Hematite reference |
|---:|---:|---:|---:|---:|
| 128 | 10.48 [10.47–10.51] | 13.27 [13.26–13.27] | 10.45 [10.44–10.46] | 2,207.92 [2,207.62–2,210.92] |
| 512 | 763.14 [682.96–763.67] | 717.97 [715.65–720.25] | 762.33 [762.01–762.47] | 146,886.17 [146,053.62–153,699.71] |

### Intel Xeon 6975P-C, hosted Linux

[Raw samples](results/ci-linux.json) · OpenBLAS · Python 3.13.18 · NumPy 2.6.0

| Operation | n | Hematite | NumPy |
|---|---:|---:|---:|
| Add | 128 | 4.52 [4.49–4.62] | 3.49 [3.33–7.57] |
| Add | 1024 | 863.01 [851.70–864.07] | 901.43 [854.74–904.20] |
| Allocate | 128 | 6.65 [6.59–6.65] | 3.62 [3.62–3.67] |
| Allocate | 1024 | 1,134.92 [1,134.24–1,135.10] | 860.87 [859.93–861.79] |
| Row | 128 | 6.50 [6.46–6.55] | 8.74 [8.64–8.85] |
| Row | 1024 | 571.02 [570.71–571.68] | 728.04 [726.32–732.85] |
| Reverse | 128 | 9.65 [9.64–9.66] | 11.21 [11.07–11.28] |
| Reverse | 1024 | 858.83 [855.32–859.12] | 1,126.81 [1,125.62–1,130.60] |
| Sum | 128 | 19.64 [19.46–19.79] | 3.18 [3.14–3.24] |
| Sum | 1024 | 1,531.37 [1,519.14–1,534.32] | 285.82 [285.16–286.23] |

| Matmul n | Hematite native | NumPy | Direct CBLAS | Hematite reference |
|---:|---:|---:|---:|---:|
| 128 | 61.30 [60.76–61.73] | 60.76 [60.20–60.94] | 60.05 [59.57–60.58] | 2,379.31 [2,360.11–2,405.92] |
| 512 | 3,149.88 [3,137.95–3,157.75] | 3,140.88 [3,135.60–3,142.03] | 3,142.97 [3,138.27–3,155.60] | 319,482.31 [306,987.95–333,662.12] |

### Virtual Apple M1, hosted macOS

[Raw samples](results/ci-macos.json) · Apple Accelerate · Python 3.13.17 · NumPy 2.6.0

| Operation | n | Hematite | NumPy |
|---|---:|---:|---:|
| Add | 128 | 4.74 [4.51–5.10] | 5.12 [5.05–5.25] |
| Add | 1024 | 517.06 [479.77–532.32] | 528.97 [494.22–544.89] |
| Allocate | 128 | 6.77 [5.82–9.32] | 4.95 [4.94–5.10] |
| Allocate | 1024 | 1,460.93 [1,437.80–1,532.17] | 1,225.16 [1,200.57–1,478.74] |
| Row | 128 | 12.76 [5.22–14.88] | 5.96 [5.78–6.14] |
| Row | 1024 | 330.17 [324.69–339.11] | 298.97 [295.35–303.72] |
| Reverse | 128 | 13.25 [12.13–15.83] | 12.68 [12.63–13.18] |
| Reverse | 1024 | 911.58 [884.95–970.17] | 994.92 [945.49–1,092.25] |
| Sum | 128 | 32.14 [32.01–40.27] | 3.37 [3.37–3.40] |
| Sum | 1024 | 1,950.93 [1,948.09–1,959.92] | 205.01 [203.29–205.74] |

| Matmul n | Hematite native | NumPy | Direct CBLAS | Hematite reference |
|---:|---:|---:|---:|---:|
| 128 | 105.81 [105.05–111.09] | 112.78 [107.62–136.50] | 104.35 [104.23–105.23] | 2,614.71 [2,611.83–2,620.62] |
| 512 | 7,945.24 [7,196.23–8,162.62] | 7,301.32 [6,539.62–7,524.98] | 8,657.12 [7,232.06–10,452.29] | 247,590.38 [234,857.33–272,981.92] |
