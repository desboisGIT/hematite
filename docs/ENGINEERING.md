# Engineering log

Chronological decisions, experiments and failures for [v0.1](ACCEPTANCE.md).
Times are UTC. A local pass describes a single machine unless stated otherwise.

## 2026-12-30 · 11:37–11:43 · Scope and prototype

- Read the [Blood skill](https://github.com/anomalyco/blood/blob/v0.0.28/skills/blood/SKILL.md),
  style rules, package guide, first-party catalog and contribution policy.
  Used the official macOS arm64 archive, verified against the release SHA-256.
  The toolchain reports Blood 0.0.28, compiler 43475fb3. First-party packages
  resolve at c3b7430d145ebedb7248e0b92a86780d14c8c211.
- [nd](https://github.com/gamenerds/blood-numerics/tree/main/nd) covers a
  wide range of NumPy operations. Its published semantics copy slices and
  terminate on incompatible shapes. [blood-tensor](https://github.com/0xZKnw/blood-tensor)
  covers checked f32 CPU tensors. Focus here on fallible f64 views and
  selectable providers. Reuse [blas](https://github.com/anomalyco/blood/tree/v0.0.28/pkg/blas)
  for dense kernels and std.simd for lanes. Keep native FFI outside the
  library package. No attempt to duplicate FFT, solvers, model loading or RNG.
- Prototype used borrowed element slices and owned shape/stride metadata.
  Explicitly constraining every view transform to borrow its receiver
  refused otherwise valid chains on temporary views. Letting Blood infer the
  returned borrow fixed composition. A separate invalid function returning
  a view of a local tensor was rejected with view_escapes. Preserve this
  check in CI.
- Eight prototype tests passed locally. A release sweep passed 150 generated
  transpose/slice cases. This was exploratory. The release gates were
  recorded here before further implementation.
- No external PRs to anomalyco/blood per [CONTRIBUTING](https://github.com/anomalyco/blood/blob/v0.0.28/CONTRIBUTING.md).
  Community directories have their own rules. Several unrelated projects
  share the name Hematite. Use the full Git URL to disambiguate.

## 2026-12-30 · 11:44–11:48 · Scalar baseline and outside judges

- Implemented checked four-operation broadcasting and an output reuse path,
  Neumaier summation, NaN-propagating IEEE extrema, vector promotion and
  batched matrix products. Slice syntax on a mutable output produces an
  immutable borrow in Blood. Passing the owned Vec internally and taking
  slice_mut gives BLAS an actual exclusive batch slice.
- 25 tests passed locally in dev, release and guarded native modes. The four
  generated properties passed 256 release seeds each. Fixed an early weak
  negative test that could have missed an unexpected success.
- NumPy 2.6.0 differential run, seed 20261230 and 128 rounds. The reference
  process passed 1,028 exact cases, 896 tolerance comparisons and 128
  cancellation comparisons to math.fsum. The native process passed the same
  512 matrix cases with Accelerate. The bridge exchanges u64 bits, so signed
  zero and unrounded operands survive the JSON round trip.
- The example compiled in release mode and printed four 8s. The core has no
  host capabilities. The validation executable opts into trusted CBLAS.

## 2026-12-30 · 11:50 · CI bootstrap

[The first hosted run](https://github.com/desboisGIT/hematite/actions/runs/52743888490)
passed on macOS. Linux stopped before extraction. I copied the arm64 checksum
into the x86-64 matrix row. The revised workflow looks up each full filename
in a checked-in subset of the official release checksums. Verification
remains mandatory.

## 2026-12-30 · 11:51–14:01 · Profile and kernel decisions

- [Second CI run](https://github.com/desboisGIT/hematite/actions/runs/52744064695)
  passed on both systems. Baseline kernel and benchmark code at
  52e9ed86f0b279763405b8c2d1da32a088247b17. Apple M4, requested one
  BLAS thread, native release builds, nine samples. Times below are medians.
- The scalar 512² preallocated addition profile reported 14.442 billion
  instructions for 600 timed calls plus setup. The first sampler collected
  zero samples. Assembly inspection showed integer division inside both
  per-element address calculations. Decoding the outer axes once per row
  and using four-lane f64 SIMD with a scalar tail reduced 1024² add from
  3464 to 218 µs and broadcast row addition from 3473 to 180 µs in a
  paired run. Reversed rows still cost 1085 µs against NumPy's 500 µs.
- A single direction-aware loop cut reverse time but regressed ordinary
  add from 223 to 603 µs. Inlining the lane load only recovered part of
  that loss. Keeping a separate forward loop measured 230 µs against
  224 µs for the earlier forward-only kernel and 449 µs against 1069 µs
  for reverse. Kept the split. Widths 1 through 33 now test both directions
  and signed-zero behavior has a bit-level oracle. Equal-shaped contiguous
  apply_into avoids creating broadcast metadata. A zero-allocation test
  guards the reused-output path with views prepared in advance.
- Compensated sum on 1024² inputs took 682 µs against NumPy's 120 µs
  in the baseline run. All 94 mapped samples were in the reduction loop.
  Assembly showed the loop-carried additions, comparisons and subtraction
  for compensation. Keep the numerical contract. Reassociating lanes
  changes cancellation and overflow behavior. No general accuracy or speed
  advantage is implied.
- The reference provider took 124 ms at 512², versus 0.613 ms with native
  BLAS. Its source uses three scalar loops, including a column traversal of
  the right operand. The direct CBLAS service measured 0.618 ms. Retain the
  existing portable reference and document the native path for heavy work.

## 2026-12-30 · 15:01–15:27 · Boundary checks

- The optimized build passed 16,388 independent cases (8,196 exact,
  7,168 tolerance and 1,024 math.fsum), including 4,096 matrices repeated
  with native BLAS. The four original generated properties passed 4,096
  seeds each, and 27 tests passed under AddressSanitizer.
- Added a fifth generated property and cases for zero-stride matrices,
  large symbolic products, clipped intervals, singleton dimensions and
  checked writes. Blood required binding the returned mutable slice to a
  local before modifying an element. Locked the usage down with a test.
- All three examples ran. The downstream compiler rejected both dangling
  views and overlapping input and output borrows. Added both negative
  compile checks and raw platform measurements to CI.

## 2026-12-30 · 15:27–18:04 · Release candidate evidence

- All 32 local tests passed in development, release, guarded native and
  AddressSanitizer runs. All five generated properties passed 4,096
  release seeds each. Native examples and both consumer lifetime checks
  passed. A fresh package cache resolved the public Git revision and the
  native consumer produced the expected predictions.
- [CI for b80a2e8](https://github.com/desboisGIT/hematite/actions/runs/52780738805)
  passed on macOS arm64 with Accelerate and Linux x86-64 with OpenBLAS.
  The [report and raw data](../benchmarks/README.md) include all three
  machines. The hosted Mac's small broadcast case varied from 5.13 to
  15.57 µs. A local profile attributed 23 of 26 mapped samples to the
  vector loop and 3 to row addressing. The anomaly did not reproduce
  on the local Mac or Linux. No additional special case was justified.
- Remaining limits include explicit provider selection, scalar handling
  of arbitrary strides, allocation of view metadata, slow portable BLAS,
  finite intermediate overflow and a pre-alpha compiler. GPU and
  differentiation remain future work.

## 2026-12-30 · 18:30–18:35 · Publication and independent retest

- Published [v0.1.0](https://github.com/desboisGIT/hematite/releases/tag/v0.1.0)
  at `42c95238996f854b51265f41f30a327effb643ca`, the exact commit from
  [passing Linux and macOS CI](https://github.com/desboisGIT/hematite/actions/runs/52809238393).
  An empty package cache resolved the public tag to that SHA. The core
  dependency had caps [] and allow_ffi false. The borrowing, Gram matrix
  and native prediction examples passed in the consumer.
- A separate clone of the tag passed check, lint, guarded native tests
  with underflow detection and runtime scrubbing, and 1,500 VM fuzz cases
  per property. A second 1,024-round NumPy run using seed 7919 passed.
- A fixed sweep against the tagged implementation passed 2,479 compatible
  ordered shape pairs, 11,520 signed slices, 384 permutation/reduction
  combinations and 64 rectangular matrix cases. Both BLAS providers
  passed all 64. Added the sweep and bounded JSON batches to the
  development test harness after tagging. The Blood library is unchanged.
- Submitted [Blood Watch #156](https://github.com/ExtraBinoss/awesome-blood/pull/156)
  and [the bilingual index #11](https://github.com/monikalnbo/awesome-blood/pull/11).
  Both directory validators passed locally. At submission the directory
  workflows required maintainer approval. Listing is up to those projects.

## 2026-12-30 · 18:37–18:40 · Independent precision audit

- The [first boundary sweep in CI](https://github.com/desboisGIT/hematite/actions/runs/52814401170)
  passed on both hosts. NumPy and Blood may share a BLAS backend. Added
  360 dot products with exact rational references, including nearly
  cancelling pairs, to remove this dependency from part of the oracle.
  Maximum observed absolute errors on the local M4 were 1.954e-14 for
  `blas.Ref` and 8.882e-15 for Accelerate. These are sample maxima.
- The new sweep also checked 132,612 arithmetic outputs across all 2,048
  binary64 exponent fields and 1,458 extrema of special-value triples.
  Six deliberately corrupted validator inputs, including a sign-flipped
  zero and a wrong shape, were all rejected.
- `make compare ROUNDS=1024` passed 16,388 seeded and 15,837 fixed
  cases locally. Both providers ran the same 4,520 matrix cases. The
  changes since the release are confined to tests and documentation.

## 2026-12-30 · 18:42–18:46 · v0.2 planning

- Measured the unmodified public v0.1.0 consumer on an Apple M4 before
  choosing scope. Median column centering at 1024² took 1,172 µs versus
  NumPy's 312 µs. A transposed view took 1,753 µs versus 390 µs.
  Each result used two blocks of nine samples, four calls per sample.
  The reduction contracts differ. Investigate independent columns while
  retaining compensated order within each column.
- Defined the [v0.2 gates](ACCEPTANCE-v0.2.md) before implementation.
  Keep CPU f64 owners and read-only views. The Blood catalog supplies
  CSV, BLAS and seeded random streams. Use those, standard f64 math and
  a deliberately limited byte codec following the
  [NumPy format](https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html).
  Treat a mask or integer index result as a distinct type. No gradient
  tape, solver or device abstraction is required by these applications.

## 2026-12-30 · 18:48 · Array construction and joins

- A v0.1 profile of the centering, copy and reduction workload mapped
  790 samples. Stripe reductions took 40.6% exclusive, offset decoding
  19.6% and accumulation 11.3%. Keep this baseline for later comparisons.
- Created signed integer ranges with an unsigned span and checked count
  before allocating. Interpolate opposite-sign endpoints without forming
  an overflowing difference. Reuse Blood's caller-owned seeded streams.
  Join nonempty sequences of borrowed views and validate every input
  before allocating output. Empty joins with enormous extents return early.
- All 40 tests passed locally in dev, release and guarded underflow runs.
  New properties cover signed limits and stacking arbitrary inner axes.

## 2026-12-30 · 18:50 · Elementwise math and masks

- Reuse the standard f64 implementation for elementary functions and
  scalar powers. Typed boolean masks support IEEE comparison, explicit
  classifications and three-way broadcast selection. Select only the
  chosen branch's value so an unselected NaN cannot contaminate output.
- All 45 tests passed in dev, release and guarded native runs. The new
  generated property reconstructs a broadcast maximum by comparison and
  selection, with empty and singleton dimensions.

## 2026-12-30 · 18:52 · Stable statistics and axis utilities

- Share signed-axis validation and group address calculation among
  reductions, prefix sums, extrema indices and column statistics.
  Index outputs are u64. Prefixes use the existing Neumaier order.
- Shift by an observed value, scale finite residuals, compensate both
  passes and restore units after summing. The two samples 1e16 and
  1e16 + 2 have variance 1 even though their mean cannot be represented.
  For opposite extremes, recenter at zero. Report NaN for correlations
  involving constant columns and keep unrelated columns usable.
- Local check, lint and all 53 tests passed in dev, release and guarded
  underflow modes. Cases include standard deviations surviving variance
  underflow and overflow and covariances spanning very different scales.

## 2026-12-30 · 18:54 · NPY round trips and random streams

- Accept a single C-order little-endian f64 NPY 1.0 payload, validating
  header syntax, extents and exact byte count before data allocation.
  Bound rank to 64 in this codec only. No filesystem grant in the library.
- All 57 Blood tests passed on the three local modes. A NumPy writer
  and reader verified 38 inputs through a Blood last-axis reversal. Nine
  unsupported or inconsistent files returned typed failures. Raw bits
  survived, including NaNs and subnormals.
- The fixed seeded 65,536-value streams repeated exactly. Normal mean
  was -0.0073107 and variance 1.0081987. Uniform mean was 0.4974215
  and variance 0.0828239. These smoke tests supplement comparison with
  the standard generator. They do not establish distribution quality.

## 2026-12-30 · 18:58 · Independent v0.2 cases

- [First branch CI](https://github.com/desboisGIT/hematite/actions/runs/52817768293)
  passed. The compiler returned success with one advice-level finding
  for an extra fails declaration. Removed it. Check the lint JSON count
  directly so even advice fails verification.
- The first scientific comparison failed at seed 20261230, 128 rounds,
  case 5444. For negative infinity raised to 0.5 NumPy's scalar-exponent
  power gave NaN, while a vector exponent, float_power, Python math.pow
  and Blood returned positive infinity. Keep Blood's f64 power contract.
  Cross-check exceptional powers against float_power and math.pow.
  Preserve the distinct square-root result in a regression test.
- The extended run passed 32,772 seeded v0.1 cases, 15,837 fixed cases
  and 86,830 scientific cases, including 4,096 comparisons with exact
  fractional variance or its square root. Require at least 25,000 and
  75,000 distinct serialized inputs in the two generated suites.
  Observed 32,438 and 82,456. Repeated BLAS executions are excluded.
  All 58 tests passed locally under AddressSanitizer and the underflow
  guard. All 11 generated properties passed 4,096 seeds each.

## 2026-12-30 · 19:01 · Three scientific programs

- The CSV dependency belongs to the examples package. Use complete
  observations and report exclusions. The sensor fixture retained eight
  rows and rejected two. Tested quoted headers, BOM, CRLF, constant
  channels, missing data and malformed row lengths.
- Fit a noisy exponential by eliminating amplitude and bisecting the
  slope. The sample uses 25 times i/4, with Gaussian noise of standard
  deviation 0.015 generated once using Python random.Random(42). The
  separate two-parameter Gauss–Newton solution agreed to 1e-12. Rate
  0.648994522 versus the underlying 0.65, RMSE 0.0102489904.
- The explicit heat stencil's maximum error against the discrete sine
  eigenmode was 3e-15 over all 825 cells after 40 steps. Blood required
  transferring the temporary view by move into the padding helper.
  Verification includes the application programs in a downstream package.

## 2026-12-30 · 19:03 · Measure the unoptimized application kernels

- [Application CI](https://github.com/desboisGIT/hematite/actions/runs/52818933097)
  passed on Linux and macOS. Extend the benchmark to build the same
  shared driver against the untouched v0.1.0 library. Keep new statistics
  and exponential functions in a separate executable.
- M4, nine samples, 1024² medians before optimization. Column sums
  957 µs versus NumPy 133, centering 1,361 versus 312, transposed sum
  2,419 versus 125 and transposed copy 2,137 versus 794. The transpose
  profiles attributed 84% to offset decoding for sum and 90% to flat
  addressing for copy. Column sums spent 99% in stripe and accumulate.
- Standard deviation took 3,694 µs against NumPy 575 at 1024². Moments
  and sampling accounted for 95% of mapped samples. At 128², covariance
  took 1,453 µs against 36, with 97% of mapped samples in the pair loop.
  It repeats centering and division for every pair. Measure replacing
  this repeated work without changing the compensated default.

## 2026-12-30 · 19:06 · Reduce address work and preserve scalar order

- [Paired measurement CI](https://github.com/desboisGIT/hematite/actions/runs/52819320767)
  passed before optimizing. Compute one base per logical row for
  noncontiguous copies and reductions. Process four neighboring columns
  using independent SIMD compensation. Require bit agreement with each
  scalar column, including tails, padding, reverse rows and overflow.
- Paired M4 medians at 1024² in µs, v0.1.0 then the four-column path.
  Column sums 998 to 425, centering 1,274 to 675, transposed sum 2,745
  to 989 and transposed copy 2,495 to 1,246. All 60 local tests passed.
- A second experiment unrolled two independent four-column blocks and
  forced sample inlining. Over 15 paired samples, columns took 367 µs
  both ways and centering changed from 645 to 633 µs with overlapping
  quartiles. Removed the extra unrolling and inlining.

## 2026-12-30 · 19:08 · Column preparation and provider products

- Prepare each centered, scaled column once in a dense transposed buffer.
  This costs one input's worth of temporary f64 data. Compensated
  covariance at 128² fell from 1,453 to 797 µs on the M4. The explicit
  BLAS method took 92 µs, versus 37 for NumPy. Keep both paths. Neither
  implicitly changes providers. The diagonal always reuses the same
  compensated sums of squares as variance.
- All 61 local tests passed. NumPy checks now cover both methods,
  including reversed input, constant, NaN and infinite columns. Native
  BLAS and blas.Ref both pass. Compare both triangles and the exact
  diagonal in the regression suite.

## 2026-12-30 · 20:43–21:00 · Four-column moments

- Extend the four-column path to variance, standard deviation and the
  column preparation behind covariance. A block with a nonfinite value
  or an overflowing difference falls back to the scalar path.
- A new generated property compares every column's variance and standard
  deviation bits with the same column computed alone, over padded and
  reversed inputs and IEEE specials. It passed 4,096 release seeds and
  failed when one lane product was deliberately perturbed.
- Paired M4 medians in µs against bcd2933, 36 samples each. Standard
  deviation 3,668 to 1,305 at 1024² and 45.5 to 18.9 at 128². BLAS
  covariance at 128² 94 to 66. Compensated covariance 771 to 756, with
  overlapping quartiles. Its pair loop still dominates.
- All 62 tests passed under AddressSanitizer and the underflow guard.
  The extended run passed 32,772 v0.1 cases, 90,938 scientific cases
  and 15,837 fixed cases. Both providers ran the matrix cases.

## 2026-12-30 · 20:51–21:01 · v0.2 release preparation

- Merged the cookbook, agent skill and digit demo from main. All 84 tests
  pass on 0.0.28. The 83 present at e005ac1 also passed on macOS arm64 with
  Blood 0.0.23, 0.0.25 and 0.0.26.
- Rebuilt digits.wasm against v0.2. It agrees with an independent
  JavaScript calculation on all 1,797 digits, and retraining reproduces the
  committed model exactly.
- A test now runs every call in the agent skill's table. It caught a
  draft that moved the same views into two joins. Document fresh views from
  the owners instead.
- [Hosted CI](https://github.com/desboisGIT/hematite/actions/runs/52838563982)
  passed. The [report](../benchmarks/README.md) covers three machines.
  No kernel regressed by more than 10% against v0.1.0.
- Tried one generic array over f32 and f64 for v0.3. A trait with separate
  SIMD loops cost nothing measurable for f64 at 2²⁰ elements, 310 µs
  against 365 µs for the direct call including allocation. Blood has no
  default type parameters or type aliases, so public type names must change.

## 2026-12-30 · 21:01–22:20 · v0.2.0 published, v0.3 started

- Released v0.2.0 at 876def5 after
  [CI](https://github.com/desboisGIT/hematite/actions/runs/52840762957) passed on both systems. An empty
  cache installed the tag and matched NumPy. Before tagging, five commits were
  rewritten to correct author metadata. Their files did not change.
- Wrote the [v0.3 contract](ACCEPTANCE-v0.3.md) before any v0.3 code.
- **Portable products.** A 6-row packed tile in Blood SIMD. On the M4 at n = 512,
  f64 takes 4.8 to 5.0 ms against 102 to 103 ms for `blas.Ref`, and f32 2.4 to 2.6 ms against 89 to 90.
  No f64 size from 1 to 64 is slower than `blas.Ref`. A 1 × 1 f32 product is,
  at 6 ns against 3 ns. Accelerate remains about 8 times faster at n = 512.
  The worst error against NumPy, scaled by the product of absolute values,
  is 7.9e-16 for f64 and 5.3e-7 for f32 over eight shapes.
- **Two element types.** Blood traits cannot call services, so a product moves
  its output through a typed buffer without copying. Reductions, statistics and
  math functions compute in f64 and round once. All v0.2 tests pass after
  naming element types. Medians against v0.2 for 26 f64 workloads have ratios from
  0.75 to 1.03, 18 samples each. f32 arithmetic takes 0.38 to 0.48 of the f64 time.
- **Selection and writing.** `take`, `keep`, `select_where`, `assign` and `fill`.
  Four deliberate faults in copies of the code were each caught by a test.
- **Linear algebra.** `hematite_linalg` wraps the solvers of blood-numerics v0.3.2 with typed
  errors and refuses nonfinite input. Over 40 matrices with condition numbers up to 10¹²,
  the worst error is 1.0 unit of machine precision, scaled by size and conditioning.
- **It cannot be installed yet.** Blood 0.0.28 refuses a package in a subfolder that
  depends on the package at the root of the same repository. The consumer test
  caught this. Until its home is decided, use it only inside this workspace.
- **CSV regression.** `examples/regression.blood` has no FFI and no loops over
  elements. Coefficients, standard errors and R² match an independent NumPy route
  to at least 10 digits. The data is synthetic.
- The benchmark baseline is now v0.2.0, built from that release's own programs.
  Ratios on the M4 range from 0.72 to 1.09 over 30 workloads.
- Not done yet: the f32 network, hosted CI timings for f32, and NumPy
  comparisons of f32 statistics and math.

## 2026-12-30 · 22:23 · Linear algebra moves into the core

- **Criterion changed before the code.** The v0.3 contract put linear algebra in a separate package
  to keep one core dependency. Blood 0.0.28 cannot install a subfolder package that
  depends on its repository's root package. A second repository would make people install and
  match two versions. The owner chose the core.
- **Cost.** blood-numerics' `linalg` at v0.3.2 becomes the second dependency. It is pure Blood with caps [] and no
  dependencies of its own. Its cache takes 508 KB and the first fetch took 2.3 s here.
- **Rule from now on.** A core dependency must be pure Blood, have no capabilities or FFI, and be pinned
  to a release.

## 2026-12-30 · 22:28 · v0.3 scope complete, release checks open

- **Linear algebra in the core.** Works on f32 and f64 views with `hematite.Error`. An outside project installed it from an empty
  cache and solved an f32 system. The size of a small program did not change (202,115 bytes).
  A project that uses blood-numerics' `linalg` itself must pin v0.3.2, because Blood allows one version.
- **f32 against references.** Over six matrices up to 200 rows, arithmetic matches NumPy f32 bit for bit. Math functions
  equal NumPy's f64 result rounded once. Variance, standard deviation and covariance show no error against exact
  fractions rounded once, and sums, means and running sums are within 1 unit in the last place.
- **f32 network.** `examples/digits/network.blood` trains 64-32-10 with library calls only. Gradients match finite
  differences for every parameter in f64. It reads 328 of 360 held-out digits after 134 ms of training on the
  M4. The settings were chosen before the first run and not tuned. NumPy repeats the accuracy from the saved weights.
  The digits package also exports one symbol for the browser build, which this program does not use.
- **Migration.** `tools/migrate_v03.py` rewrites the v0.2.0 examples. Seven programs print the same bytes as under v0.2.0 and the
  migrated example tests pass.
- Not tested on Blood versions before 0.0.28.

## 2026-12-30 · 22:34 · Tiny products on hosted machines

- [CI on 73874c8](https://github.com/desboisGIT/hematite/actions/runs/52843844604) passed on both systems. f32
  arithmetic took 0.32 to 0.51 of the f64 time on a Xeon 6973P-C and 0.33 to 0.58 on a virtual M1. Portable f64 products at
  n = 512 were 47 and 28 times as fast as `blas.Ref`.
- **Miss.** The speed limit for sizes 1 to 64 is written for the M4, where only 1 × 1 f32 misses it. On the Xeon
  more sizes did: f64 at n = 1 and 3 (66 ns against 38), and f32 at 1 to 4 and 6. On the M1, 1 × 1 f32 did.
- On the M1, two of 30 f64 workloads were over the 10% limit against v0.2: `add` at 1024 (1.25) and `copy_t` at 1024 (1.16).
  The M4 and the Xeon stayed within 1.09 and 1.05. Not explained yet.
- **Cause.** Small products loaded and stored the output row at every step. They now keep sums in registers
  and write each row once. The simple loop covers sizes up to 3, and packing starts at 8,192 multiplications.
  On the M4, f64 at n = 8 went from 187 to 85 ns, n = 12 from 426 to 212, and f32 at n = 16 from 394 to about 300.
  Trying 20,000 and 40,000 as the packing limit made n = 24 and 27 slower.

## 2026-12-30 · 22:47 · Hosted timings after the small-product change

- [CI on 3d9dc41](https://github.com/desboisGIT/hematite/actions/runs/52844744811) passed on both systems. On the Xeon, f64 at n = 3 went
  from 66 to 28 ns and f32 at n = 6 from 240 to 106. Every size from 2 up is now faster than `blas.Ref` there or within 1 ns of it. 1 × 1 f32
  is still slower on every machine, at 11 to 13 ns against 5 to 7. On the virtual M1, 2 × 2 f32 takes 16 ns against 14.
- **The M1 slowdowns were noise.** Over three CI runs, no workload is more than 10% slower than v0.2 every time, on either
  system. `add` at 1024 gave 0.92, 1.25 and 0.97. The `reference` workload, which runs only `blas.Ref`, reached 1.43.
  Do not judge a 10% limit from one hosted macOS run.
- Covariance through native BLAS is the exception to watch. Its smallest ratio on the M1 is 1.05 to 1.08, and the M4 gave 1.08 to 1.09.
  That is within the limit.

## 2026-12-30 · 22:49 · A regression that was not noise

- Native covariance on the M4 measured 1.10 against v0.2 with one call per sample. Over 200 to 2,000 calls, alternating
  versions, it was really 1.10 at n = 32 and 1.07 at n = 128. The entry above accepted this too early.
- **Cause.** Statistics compute in f64 and then converted to the element type, which copied the whole result even
  for f64 arrays. The buffer is now handed over. The ratios fell to 1.03 and 1.01.
- The benchmark now times that workload over 20 calls or more. All 30 workloads take 0.74 to 1.04 of the v0.2.0 time.

## 2026-12-30 · 22:55 · Documentation is checked

- 58 of 128 public functions and types had no `///` description, although every function was named in the API page.
  All have one now, and `make check-docs` fails without it. Blood has no lint for this. The list comes from
  `blood map`, and its count must match the source, so empty output cannot pass.
- Four deliberate omissions were each caught: no description, `//` instead of `///`, a function missing from the
  API page, and a new undocumented function.

## 2026-12-30 · 23:07 · v0.4 contract

- **Choice.** A gradient is recorded as ordinary nodes of the same graph, using rules written with graph operations. One set of rules
  then gives second derivatives too. The price is memory: values made on the way back stay until the graph is dropped. The
  contract sets a time limit against the hand-written digit reader and asks for the peak memory of both.
- **Prototype.** Nested calls such as `g.add(g.add(a, a)?, b)?` compile although each borrows the graph mutably. A function type
  can only forward its errors as `fails E`, and a user's function may call `matmul` when the caller provides `blas`.
- The join prompt appears in JOIN.md, the README and the page. `make check-docs` now fails if they differ. Its link has no
  `.md`, because X shortens longer paths and a copied prompt would point nowhere.

## 2026-12-30 · 23:16 · Gradients of array arithmetic

- **Contract change.** Graph inputs were planned as variables and constants. `gradient` already receives the nodes it is asked for, so it can
  work out what depends on them. One kind of input is simpler, and asking for the gradient of a constant can no longer give a
  silent zero. `shape` is gone too, because `value(n)?.shape()` does the same.
- **Checks.** First and second derivatives match central differences for eight broadcast patterns in both orders, for seven exponents
  and for random formulas that reuse values. `validation/gradients.py` adds up the slopes in exact fractions for 20 shape pairs and
  six formulas.
- **Planted faults.** Six were each caught by at least two tests: a kept sign, the wrong factor, a missing factor in a quotient and in a power, a
  length-one axis that is not summed, and a second use that replaces the first.
- `x^0` needed its own case: the general rule gives 0 * x^-1, which is NaN at zero.

## 2026-12-30 · 23:22 · Gradients of products and reductions

- Graph methods have the names and arguments of the array methods: `reduce(x, .Mean)`, not `mean(x)`. The contract's example changed to match.
- `gradient` now needs a `blas` provider, because the slope of a product is two products. This holds even for a graph without one.
- **Checks.** 14 pairs of ranks and every reduction match central differences, first and second order. `validation/gradients.py` compares 16
  products and 72 reductions with exact fractions, using the loss of single ones instead of a derivative rule.
- Not measured yet: the time and peak memory of a graph.

## 2026-12-31 · Math and fixed choices on the graph

- Reuse the array math operations and keep fixed masks in the graph. The backward pass selects the incoming slope or
  zero with the same mask. Multiplying by a zero indicator would leak NaNs from the other branch. For `expm1` use
  `exp(x)` for the slope, since adding one to the rounded result at -50 would give zero in f64.
- Seeded first and second central differences passed at 1e-6 and 1e-5. The gradient validator added 20 NumPy cases
  across both precisions. Maximum relative errors over the whole suite on macOS arm64 were 4.0e-16 in f64 and 1.7e-7 in f32.
- Six separate edits in a disposable copy failed as intended. Dropping the cosine minus sign failed a second derivative.
  Dropping the factor of two in the square root failed a first derivative. The choice tests caught a sign flip, a missing
  incoming slope, a swapped mask branch and a skipped broadcast sum (wrong gradient shape).

## 2026-12-31 · Singular slopes under fixed masks

- Reproduced two failures before changing the rules. An unselected square root at zero divided a zero slope by
  zero, and both sign comparisons were false for NaN. The absolute value rule now handles NaN explicitly.
- Track selected positions separately from the numerical slope. Only fixed choices start this tracking. Select
  before summing broadcast lanes, combine support across uses, and record the selection for higher derivatives.
  A selected zero still participates, so the second derivative of a square at zero remains two.
- Mixed masks cost extra graph nodes and arrays. For a partially selected matrix product the backward pass
  expands terms to batch × rows × inner × columns and selects before summing. This can use substantially more
  memory and round differently from the ordinary BLAS path. Unmasked products keep that path.
- Blood checks both precisions, nested choices, reductions, products and a forced late error after masks were
  appended. Central differences now reject nonfinite residuals. NumPy checks special values separately.

## 2026-12-31 · Masked product gradients

- The expanded path above summed broadcast batches before contracting. Two Blood regressions failed on
  ab951b6. Cancelling ±1e16 lost a separate batch's unit contribution, and combining two batches with
  ±1e308 overflowed to NaN before cancellation. Three 1024³ f64 arrays alone would retain 24 GiB.
- Contract each batch through the graph's ordinary BLAS product before undoing broadcasting. Record both
  operand supports on that product for subsequent derivatives. A single mask propagates by row or column,
  and two intersecting masks use a product of path counts. Inputs end the reverse walk. If an opposite
  factor is nonfinite, stream compensated dots, skipping only structurally absent terms. This fallback
  retains matrix-sized storage but can take cubic time. The validator uses exact basis products for
  masked slopes and both mixed derivatives in both precisions.
- Local M4 diagnostic with only graph.blood overlaid on an archive of 9f081fc, Blood 0.0.28 release,
  Portable, one thread requested, four then five pairs in opposite orders after warm-ups. The earlier
  expanded implementation was reported at 4.03–4.41 s against 129–136 ms. Restoring BLAS alone still
  took 426.0 ms against 131.3 ms (3.25× paired median). Dense fixed masks now index graph storage
  directly and already selected slopes pass through addition without another selection. Final medians
  were 139.6 ms graph and 134.4 ms manual (1.032× paired), peak RSS 4,636,672 and 4,521,984 bytes.
  Both read 328/360. First gradient maximum absolute errors were 3.73e-9 in f32 and 6.94e-18 in f64.

## 2026-12-31 · Clipped gradients through nonfinite operations

Two regressions failed on 49e319b. Clipping exp(1000) gave a NaN gradient instead of zero.
Clipping a product with an infinite column lost the other column's contribution of 0.5.
The reverse pass now applies the inclusive bounds mask to both the slope and the positions
that can still contribute. A mixed f32 test checks an outer choice and the second derivative
of the square root inside the bounds.

An additional mixed-lane test failed on 4efc16e. Equality alone classified a NaN as outside the
bounds and hid the invalid slope of sqrt(-1). A NaN input now gives a NaN slope unless an outer
choice excludes it. The same test checks an active infinite slope and a saturated finite value.

## 2026-12-31 · Digit training with automatic gradients

The f32 reader keeps the v0.3 seed, split, Portable products and SGD settings. Each batch builds a new
graph. ReLU uses a fixed positive mask so its slope at zero agrees with the reference. For one-hot
targets, subtract the selected score from the log of the sum of exponentials. Shifting both terms by
the same row maximum cancels exactly in the formula and avoids exponentiating large scores.

Across all 2,410 parameters on the first batch, the largest absolute differences from the manual
calculation were 3.73e-9 in f32 and 6.94e-18 in f64. Both methods read 328/360 held-out digits.
After the masked product fix, the median of nine paired time ratios on Apple M4 was 1.094, below 1.5. Manual and Graph training
took 128.93 and 141.52 ms respectively. Median process peak RSS was 4.31 and 4.42 MiB respectively.
The largest observed peaks were 4,538,368 and 5,324,800 bytes. RSS includes loading and evaluation,
so these figures cannot isolate the graph's allocations. See the [protocol](../examples/digits/README.md#training-on-apple-m4)
and [raw samples](../benchmarks/results/apple-m4-digits.json).

## 2026-12-31 · How coding agents find an array library

- **Test.** Fresh agent sessions got a numerical task in Blood, a clean package cache and no mention of any library. Six got no hint to
  look outside Blood's packages. Three were told that community packages are fine. One model, one run per case, so this is a first look
  and not a rate.
- **Result.** None of the six met Hematite. All six searched with `blood pkg search`, which lists first-party packages only, and none
  searched the web. All six solved their task, five of them with `blas` and hand-written maths.
- **With community packages allowed.** Searches for statistics and for neural networks did not return Hematite. One for least
  squares did. That agent read the README, saw where the solvers come from and used that package directly.
- **Decision.** The README now opens with the words people search for, the install command and a table of calls. It says what Hematite
  adds around the solvers and keeps the credit. `llms.txt` gives agents the same facts. The prompts stay out of the repository,
  because publishing them would spoil later runs.

## 2026-12-31 · Gradients of shape operations

`slice` and `take` record the same step, a list of positions along one axis. Its reverse adds slopes into zeros at those
positions and is a step of its own, so it can be differentiated too. Repeated positions are added with compensation.
`concatenate` and `stack` pick each part's range back out. The lists live in the graph and are dropped with it,
and a failed gradient removes the ones it added.

Every operation also moves the record of which positions can still contribute. A partial `slice` or `take` starts such
a record when there is none, because the zeros it leaves would otherwise meet an infinite slope and become NaN. An empty
value now ends the reverse walk. Before this, adding an empty array to sqrt(0) gave NaN for an input that nothing used.
The new shape methods always make a new node, even when nothing changes. Returning the input would have
given `gradient` with respect to the result every other use of the input as well.

Nine deliberate faults were tried in the new rules. Seven made a test fail at once. Two lost the record in a choice
after a partial slice and in a choice on a gradient. Both now fail a new test. First and second derivatives of 16 cases
agree with exact fractions through NumPy's own shape functions, with errors of at most 4.0e-16 in f64 and 1.7e-7 in f32.

The digit reader still takes 1.098 times the manual time on Apple M4, the median of nine pairs (141.2 and 128.5 ms).

Known gap, not changed here: elements that lose a `min` or `max` are not excluded. The gradient of max(sqrt([0, 4])) is
NaN at the first element.

## 2026-12-31 · Elements that lose a minimum or maximum

This closes the gap noted above. The rule multiplied losing elements by zero but did not record that nothing selects them, so
an infinite slope of an earlier step turned the zero into NaN. `min` and `max` now pass on the same record as `where` and
`clip`. Tied elements share the gradient as before, and a winner with an infinite slope or a NaN still shows it.
Two of the three new tests fail on the previous rule. The third checks the values that must not change.

## 2026-12-31 · Gradients of solve and cholesky

For a x = b with slope s, the rule solves aᵀ t = s. The slope of b is t and that of a is -t xᵀ. For `cholesky` it
takes the lower triangle of lᵀ s, halves its diagonal and solves with lᵀ from both sides. No inverse is formed.
`cholesky` never reads above the diagonal, so the gradient there is zero and an element below it gets the slope of both
mirrored places. This is the derivative of what the function computes, and central differences agree with it.

- **What can contribute.** A selected element of `solve` uses all of a and its column of b. The other columns are separate
  problems and are excluded. In `cholesky`, element (i, j) uses the leading j + 1 rows and the start of row i, not all of a.
- **A first version was wrong.** It excluded the right elements from the first derivative of `cholesky`, but solved with the
  whole factor. The second derivative then reached unused elements again and gave NaN behind sqrt(0). The rule now works
  on the leading block and on the used rows below it. A test caught this before review.
- **Infinite slopes.** The solver refuses them. The rule gives NaN for that column and solves the others, so the problem stays visible.
- **Checks.** 32 `solve` and `cholesky` cases agree with the differentiated equations solved in NumPy, one input element at a time.
  Divided by the condition number, the largest error is 1.6e-16 in f64 and 8.8e-8 in f32. First and second derivatives
  match central differences, also for a Gaussian likelihood and a least squares fit.
- **Deliberate faults.** Of 18 in the final rules, 17 made a test fail at once. The other lost the record of the used part of a row,
  and now fails an extended test.
- **Speed.** The digit reader takes 1.112 times the manual time on Apple M4, the median of nine pairs (143.3 and 129.0 ms).

Known limit: `solve` does not look for zeros in a. A triangular a, such as a Cholesky factor, still counts as used in full.
The `cholesky` rule solves with triangular matrices too. If only some elements of its gradient are differentiated again, an
unused element behind sqrt(0) can get NaN instead of zero. An independent review found this in 48 of 8,994 random selections.
Whole gradients had no such case, and no used singular slope was hidden. A solve that knows its matrix is triangular would fix it.
A new test covers the second derivatives of a good column of `solve` beside an infinite one, which no earlier test did.

## 2026-12-31 · Faster CI

A pull request waited 135 to 190 seconds for its checks. `make -j4 verify` on one hosted machine did not help: 89 s on Linux and
128 s on macOS, against 79 to 121 s and 107 to 131 s for the serial run. Blood already uses every processor, so the parts
slowed each other down. Two machines per system, one for `make check` and one for `make programs`, took
97, 141 and 115 s in three runs. The last one was on main with benchmarks, where two earlier runs took 167 and 194 s.
Hosted machines vary. Every check still runs on both systems. Benchmarks have their own job.

## 2026-12-31 · A public gradient checker

`check_gradient(x, f)` compares a gradient with finite differences for the user's own function.

- **One input.** A function of several inputs is checked one input at a time, by capturing the others. A list of inputs would need a
  second index in the result and makes the common call longer.
- **The point comes first.** With the function first, Blood 0.0.28 could not tell the element type of `g` and refused the call.
- **Two sides.** A central difference gives 0 for `abs` at 0, which agrees with the documented slope and hides the kink. Each side is
  measured on its own instead, from one and two steps, so that curvature cancels. No gradient can agree with both sides of a kink.
- **Step.** The cube root of the machine epsilon times max(1, |x|). The slope is divided by the step that was taken after rounding.
- **Error.** It is relative to the larger slope. The usual floor of 1 would accept a wrong sign in any gradient below the limit, such as a mean
  over many elements. The floor here is c · max(1, |loss|) / max(1, |x|), with c the cube root of epsilon. Rounding and the
  remaining curvature are a few times c times this floor for ordinary functions.
- **Refusals.** A bad slope or moved loss gives an infinite error, so that the report can say where. An empty input is an error, because a check
  that compared nothing should not look like a pass.
- **Measured.** 41 functions in seven families, first and second derivatives, inputs from 0.5 to 1.5. At 500 random points in f64 the
  largest error was 4.2e-6, for `solve` and `cholesky`, and 1.5e-8 for the other families. At one point in f32 it was 5.2e-3. The documented limits
  are 1e-4 and 5e-2.
- **False alarms.** A first f32 test used random points. Points close to a pole, a clip bound or a tie gave errors of up to 1.8, because the
  f32 steps reach 0.01 to each side. The f32 tests now use one point away from them, and the API page says so.
- **Deliberate faults.** 12 in the checker and 7 in graph rules. The new tests caught all 7 in the rules and 8 in the checker at once.
  Three more needed new tests: which of equal errors is reported, a loss that changes its size after a step, and the rounding of the step.
  The last one changed nothing, since graph values are always dense.
- **Independent review.** 14,400 altered gradients gave no miss that the formula does not explain. In f32, `abs` and relu failed about one
  random point in nine, because of the kink. The review also led to a test of the floor and to an `index` that `get` accepts.
- **Compiler gap.** A closure parameter captured by two closures in one function was refused with `UseUninit`. The tests use one closure.

## 2026-12-31 · A Gaussian process example

[examples/gaussian.blood](../examples/gaussian.blood) is the fitted model that the v0.4 contract asks for. It fits three values by
gradient descent, with a loss that uses `cholesky` and `solve`. The data is synthetic, with a fixed seed.

- **Independent check.** NumPy computes the loss from eigenvalues and an explicit inverse, the slopes from the trace formula, and the best
  fit with Newton steps from another start. Largest differences on an Apple M4: 2.5e-9 relative for the fitted values, 1.4e-14 for the
  loss, 1.5e-14 for the predicted means and 6.4e-14 for their standard deviations. The largest NumPy slope at the answer is 9.6e-9.
- **Gradient.** `check_gradient` reports an error below 1e-8 at three points. The test allows 1e-6.
- **Run time.** 383 steps on 40 rows take 0.08 s on the M4, for the whole program. A release build takes the same time as a development build.
  The peak memory is 2.8 MB.
- **Deliberate faults.** The NumPy check caught all five: a wrong factor in the kernel, a wrong sign and a wrong constant in the loss, a wrong
  prior variance and a loose stopping limit.
- **Step rule.** A fixed step of 0.5 / rows. It also converged on generated data with 10, 100 and 200 rows.
- **Awkward in the library.** A graph has no operation for the diagonal of a matrix, so the example multiplies by the identity and sums the
  rows. It also has no short way to use a plain number, so the example has a small `constant` function.
- **NumPy on macOS.** `slogdet` warned about a division by zero on a finite matrix with condition number 89. The check uses eigenvalues instead.

## 2026-12-31 · v0.4.0 release preparation

- **Nothing got slower.** Thirty workloads take 0.94 to 1.02 of the v0.3.0 time on the M4, and 0.89 to 1.04 in an earlier run. The limit is 1.10. The benchmark baseline is now v0.3.0.
- **Training.** The digit reader takes 1.11 times the hand-written time in the median pair, 144 and 129 ms. The limit is 1.5.
- **Long checks.** 4,096 seeds, AddressSanitizer and guarded underflow pass on all 204 tests. The NumPy comparison passes 8,192 array cases,
  4,102 science cases and the fixed grid.
- **Old programs.** Seven v0.3.0 examples compile without edits and print the same bytes as under v0.3.0.
- **Search words.** The registry at blood.supply searches the package description. v0.3.0 was not found for numpy, tensor or machine
  learning, so the description now starts with those words.

## 2026-12-31 · v0.5 planning

- Wrote the [v0.5 criteria](ACCEPTANCE-v0.5.md) before any code. A model is a list of named tensors that the graph, the optimizer and the file share.
- `.npz` moves from v0.5 to v0.7, where the roadmap already lists it. Safetensors is enough to exchange weights with Python.
- Batch normalization waits. It is the only planned layer with hidden state between steps.

## 2026-12-31 · Log-softmax and cross-entropy

- **Values.** The largest score is subtracted, and the other terms go through `log1p`. The loss of one row halves its scores and divides by the
  number of rows before adding, so a mean that fits is finite even when the loss of one row is not.
- **Two graph steps.** A first version used only existing operations: subtract a fixed maximum, `exp`, sum, `log`, `take` and mean.
  For the scores `[40, 0]` it gave a loss of 0 instead of 4.2e-18, and in f32 for `[20, 0]` 0 instead of 2.1e-9. In f32 a loss of 0.0247 was off by 2e-8
  relative. With one row beyond the largest number and three easy rows it gave infinity instead of a finite mean.
  It was also slower: one loss and gradient for 32 x 10 scores took 10.8 µs instead of 5.9 µs, and 455 µs instead of 310 µs for 256 x 100. Keeping the small terms with existing operations
  would need a mask of the largest elements and a gradient through the maximum, so that version was not built.
- **Rules.** The slopes are s - softmax · sum(s) and s · (softmax - target) / rows. They are graph operations, so second derivatives follow.
- **`relu` needs no step.** It is `where` with a fixed mask, which already hides the slopes behind the elements it switches off.
- **Independent check.** `validation/scores.py` compares 20 matrices in each type with 50-digit decimals. The largest value errors are 1.8e-15 in f64 and
  6.0e-8 in f32, relative up to score scale 10. At scale 1000 an absolute error of that size also counts. Slopes and second derivatives
  are within 6.9e-15 and 1.8e-6 of the sum of the absolute terms.
- **Deliberate faults.** The tests caught 13 of 15 at once. One needed a new test: a cross-entropy rule that ignored the slope it received.
  The other removed a NaN check that changed nothing, so the check is gone.
- **Digit reader.** With `relu` and `cross_entropy` it still reads 328 of 360 held-out digits. The median paired time ratio is 1.05 over nine pairs, with
  another job on the same machine. The first-step gradients differ from the manual ones by at most 7.5e-9 in f32 and 1.4e-17 in f64.

## 2026-12-31 · Gradient descent, momentum and Adam

`GradientDescent` and `Adam` in [optimize.blood](../optimize.blood), for [issue 32](https://github.com/desboisGIT/hematite/issues/32).

- **NaN and infinite gradients are refused** with `NotFinite` before the first write, so the last good weights survive. PyTorch writes NaN into
  the weights. The check reads every gradient once more.
- **State is f64 for f32 weights too.** In f32 the square of a gradient above 1.8e19 is infinite. Adam would then divide by infinity and stop
  moving that weight without any sign. The price is memory: 16 bytes of state for each f32 weight element, where PyTorch uses 8. For f64,
  Adam refuses gradients beyond 1e154 for the same reason.
- **Epsilon must be above zero.** With zero, a weight whose gradient is always zero becomes 0 / 0.
- **No new error variants.** `Length`, `OutputShape`, `NotFinite` and `InvalidBounds` cover every refusal. They do not say which weight is wrong.
- **Gradient descent always keeps a velocity,** also without momentum. One code path costs 8 bytes for each weight element.
- **NumPy.** 100 steps, six weights including a scalar and an empty one, five settings. NumPy uses weighted sums over all
  gradients and not the recurrence. Errors are divided by max(1, |weight|). Largest in f64: 1.3e-14, limit 1e-12. Largest in f32: 5.9e-6 for momentum and
  7.5e-7 for the others, limit 1e-5. The momentum weights travel far and round at each step. PyTorch differs from NumPy by 5.0e-6 there.
- **PyTorch, once.** PyTorch 2.16.0, NumPy 2.6.0 and Python 3.14.10 on an Apple M4, on the same cases. `SGD(lr, momentum)` and `Adam(lr, betas, eps)` with
  all other settings at their defaults: dampening 0, weight decay 0, and Nesterov, AMSGrad and maximize off. The NumPy version differs from PyTorch by at most 1.2e-14 in f64 and
  5.0e-6 in f32, and Hematite by at most 7.0e-15 and 5.3e-6. PyTorch was in a temporary environment outside the repository.
- **Allocations.** Zero per step, also for the first one and for a transposed gradient. A test with a budget of zero holds this.
- **Time.** One step on a million weights takes 1.3 ms with momentum and 1.8 ms with Adam, in f32 and f64. PyTorch on one thread takes 0.29 and
  0.73 ms in f32. A plain step from two array operations takes 0.33 ms in f32, but it has no check and allocates two arrays. No SIMD path yet.
- **Deliberate faults.** 20: signs, missing factors, both bias corrections, the place of epsilon, a default, the step count, each check, and strides. The Blood
  tests caught all 20. The NumPy comparison caught the 9 that change its cases.
- **Failed attempts.** Only compiler refusals in the tests: a duplicate helper name, untyped literals and a view that left its loop.

## 2026-12-31 · Safetensors files

`from_safetensors` and `to_safetensors` in [safetensors.blood](../safetensors.blood), for [issue 33](https://github.com/desboisGIT/hematite/issues/33).

- **`std.json` reads the header.** Its pull reader keeps no tree, limits the depth and checks UTF-8 and escapes. A parser of our own would need all of
  that again. Broken surrogate pairs are refused, as in the reference reader. No new dependency and no capability.
- **Checks.** Names are sorted to find repeats, and tensors are sorted by offset. Each must start where the last one ended and have the size of
  its shape, and the last must end with the file. Values get memory only after that.
- **Order.** The returned list follows the header, and our files follow the list. Python's package sorts by element type and name.
- **Stricter than the package.** A header must start with `{`, as the format says. Unknown fields, a null `__metadata__` and more than 64 axes are refused.
- **Two new errors,** `InvalidSafetensors` and `UnsupportedSafetensors`. The NPY names would mislead. A whole file is refused when one tensor has
  another type, because leaving a weight out silently is worse.
- **Python's package, once.** safetensors 0.8.0, NumPy 2.6.0 and Python 3.15.2 on an Apple M4, in a temporary environment outside the repository. 100 files
  with random bits, scalars, empty tensors and unusual names came back bit for bit through both. On 4,000 files with a damaged header, both gave the
  same verdict except for one: the package accepted a space before `{`. No traps. CI uses a separate reader and writer in
  [files.py](../validation/files.py).
- **Time for 100 MB in memory,** best of 7 on the M4, two tensors: f32 writes in 13 ms and reads in 7 ms, f64 in 19 and 3 ms. The package takes 5 and
  2 ms for f32. Disk time is not included.
- **Deliberate faults.** 28 in a copy. The tests caught 26 at first. An end before its start was missed and has a test now. The last one, ignoring a third
  offset, changes nothing, because the JSON reader then refuses the next field.
- **Failed attempts.** Only compiler refusals: helper names that other files of the package already use, and `max` on a `u64`.

## 2026-12-31 · Dropout and layer normalization

`Graph.dropout` and `Graph.layer_norm` in [layers.blood](../layers.blood). Both use existing graph operations, so there is no new step or rule.

- **Dropout is `where` and a division.** The fixed mask already gives dropped elements a gradient of exactly zero, also behind an infinite or NaN
  slope. A product with zeros and ones would turn a dropped NaN into NaN.
- **One random number per element, also at rate 0.** The numbers after the call then do not depend on the rate. The draw is f64 for both element types, so
  both drop the same positions.
- **Layer normalization removes a constant first.** Each group is shifted by its rounded mean, and then its remaining mean is subtracted in the graph. The
  result does not depend on the shift, so the shift needs no gradient. Without it, the f32 group `[2^23, 2^23 + 1, 2^23 + 1, 2^23 + 1]` has a rounded
  mean of 2^23 + 1 and becomes about `[-2, 0, 0, 0]` instead of `[-1.73, 0.58, 0.58, 0.58]`.
- **Wide groups are scaled.** Beyond half a range of 1e15, a group is multiplied by a power of two and epsilon by its square, so squares stay finite.
  Groups with the largest numbers of both types have finite values and slopes.
- **Scale and shift are left to `mul` and `add`,** because weights are ordinary nodes. **Epsilon must be above zero,** as in Adam. PyTorch accepts zero and
  gives NaN for a constant group. No new error variants.
- **No `View.layer_norm`.** The contract asks for arrays and graphs only for scores and images. A graph without `gradient` predicts, with the same bits
  as training.
- **NumPy.** 704 groups in 48 arrays, half in each type, against closed formulas for the value, the slope and the second derivative. The largest errors, relative to the
  sum of the absolute terms, are 4.8e-16 in f64 and 1.3e-7 in f32. The limits are 1e-12 and 1e-5. 144 dropout cases agree within 8 machine epsilons.
  PyTorch itself was not run.
- **Fraction dropped.** Over 60,000 elements at rates 0.1, 0.5 and 0.9, it is within five standard deviations of the rate.
- **Deliberate faults.** 27, among them a wrong sign, missing factors, the wrong axes and the sample variance. The Blood tests caught 24 at first. Missed were two errors in the scaling
  of epsilon and a shift far from the mean. Two new tests catch them. The NumPy comparison caught 12.
- **Failed attempts.** Only compiler refusals in the tests and the comparison: needless conversions, a view used after a move, and a graph call inside another call's arguments.

## 2026-12-31 · Two-dimensional convolution

`View.conv2d` and `Graph.conv2d` in [convolve.blood](../convolve.blood), for [issue 29](https://github.com/desboisGIT/hematite/issues/29).

- **One rule for everything.** A convolution sums x · f · y over all pixels, weights and places that meet. Each of the three arrays is made
  from the other two in the same way, and those are also the gradients. So there is one private graph step that makes any of the three, and its
  gradient is the same step again. Second derivatives need no extra rule. The two reverse directions stay private.
- **Patches of one image at a time.** They go into a matrix for the `blas` provider. Memory for patches does not grow with the batch, and the
  graph does not keep them. A graph step that returned the patches, followed by the existing matrix product, would be shorter, but it would keep
  9 numbers per pixel and channel for a 3 x 3 filter, for the images and again for the gradient. It was not built. The price of the chosen way
  is one small product per image, which is slow for a large batch of very small images.
- **One stride and one padding for both axes.** The v0.5 network and most image networks use the same number twice. Separate numbers can be
  added later under another name without breaking a program.
- **Padding is zeros that take part.** Zero padding times an infinite weight is NaN, as with `np.pad`. In a second derivative the slope for the
  images has no padding, so there the padding is left out.
- **Unused pixels are unselected,** not only zero. A stride can skip pixels between places or at the edge, and an infinite slope behind them
  must not turn their zero into NaN. Masked terms with infinite or NaN factors use a slower sum that skips what is not selected.
- **New error variant.** `WindowSize` gives the image axis, the filter size and the padded size. No existing variant describes this.
  A channel mismatch is `Contraction`, and a zero stride is `ZeroStep`.
- **NumPy.** `validation/images.py` compares 308 convolutions, half in each type, with `sliding_window_view` and `einsum`: values, both slopes and four second
  derivatives. 1,078 arrays of whole numbers are equal. For the 1,078 others the largest error, relative to the sum of absolute values,
  is 5.3e-16 in f64 and 2.6e-7 in f32. The limits are 1e-12 and 1e-5.
- **A check that agreed too well.** At first the f64 slopes for the images had no error at all. NumPy added the same terms in the same order and
  rounded the same way. NumPy now adds the outputs from the last, which changes 88,755 values by at most 4.8e-16.
- **Time.** 32 images of 28 x 28 with 16 filters of 3 x 3 on an Apple M4, one thread, `Portable`, median of 60 runs, range over two runs of the program.
  Other jobs were running, with a load average near 4 on 10 cores.

  | Work | f64 | f32 |
  |---|---|---|
  | forward | 0.34 to 0.48 ms | 0.20 to 0.23 ms |
  | graph, forward and gradient for the filters | 1.46 to 1.47 ms | 1.21 ms |
  | the same with the gradient for the images | 2.08 to 2.12 ms | 1.65 ms |
  | two layers of 16 filters with `relu`, gradient for all filters | 24.7 to 24.8 ms | 20.5 to 20.6 ms |

  Command: `blood build --release --frozen benchmarks.images.main -o build/measure-images && ./build/measure-images`.
- **Two slow versions.** The two-layer case first took 38.5 ms in f64. Marking selected elements with `compare` and `where` found every element from
  its number, and a plain loop brought it to 27.7 ms. Marking pixels through one filter and one channel instead of all 16 brought it to
  24.4 ms. `relu` still uses `compare`, and now takes a visible part of the time.
- **Nothing else got slower than allowed.** Thirty array workloads take 0.80 to 1.10 of the time before this change. The digit reader took 1.06 times as long in nine
  pairs and about 1.03 in seven later ones. Neither the larger graph step nor the shared product helper alone made it slower.
- **Deliberate faults.** 32: signs, strides, offsets, swapped axes, padding, each size check, and the rules for selected elements. The Blood tests caught 31 at once.
  Padding that meets an infinite slope behind a choice needed a new test, which catches the last one. The NumPy comparison caught 16.
- **Failed attempts.** A finite-difference check of a second derivative failed in f32, because the test chose a branch by the sign of the
  output and the difference stepped over the kink. The test now uses a fixed choice.

## 2026-12-31 · Max and mean pooling

`max_pool2d` and `mean_pool2d` for `View` and `Graph` in [pool.blood](../pool.blood), for [issue 30](https://github.com/desboisGIT/hematite/issues/30).

- **No new graph step.** The graph operations take pixels from the flat array with `take` and reshape them. The maximum takes one pixel per
  square. The mean takes all pixels, one row per square, and reduces the rows. So gradients, second derivatives and the rule for pixels that are not
  used come from steps that already exist. The values have the same bits as the array methods.
- **Ties.** The first of equal pixels gets the whole gradient, as in `argmax`. `reduce_axis` shares it instead. One pixel keeps the gradient
  a plain copy. One exception to `argmax`: +0 is larger than -0, because the value must equal the `.Max` reduction.
- **NaN.** A square with NaN gives NaN, and its gradient goes to the first NaN. The mean of such a square is NaN, and its gradient is the usual equal part.
- **The stride is an `Option`.** Blood 0.0.28 does not accept `stride: u64 = size`, because a default cannot name another argument.
- **Errors.** Rank, zero stride and `WindowSize` are the ones of `conv2d`. A size of zero without a stride is reported as `WindowSize`, not as `ZeroStep`.
- **NumPy.** `validation/images.py` compares 304 image batches, half in each type, with `sliding_window_view`, some with NaN. 884 arrays are equal: all
  maxima, their second derivatives, and their slopes where no sum rounds. Means are compared with `math.fsum`, relative to the mean itself: no error in f64
  and at most 6.0e-8 in f32. Slopes differ by at most 3.3e-16 in f64 and 7.5e-8 in f32, and second derivatives of the mean by 0 and 9.3e-8.
- **Time.** 32 x 16 images of 28 x 28 with size 2 on an Apple M4, one thread, median of 60 runs, range over two runs of the program.
  Other jobs were running, with a load average near 5 on 10 cores.

  | Work | f64 | f32 |
  |---|---|---|
  | max, forward | 0.90 to 0.91 ms | 0.80 to 0.81 ms |
  | max in a graph, forward and gradient | 2.10 to 2.14 ms | 1.72 ms |
  | mean, forward | 0.70 ms | 0.76 ms |
  | mean in a graph, forward and gradient | 4.77 to 4.99 ms | 4.48 ms |

  Command: `blood build --release --frozen benchmarks.images.main -o build/measure-images && ./build/measure-images`.
- **Slow versions.** The gradient of the maximum first took 10.7 ms with the forward pass in f64. Most of it was the reverse of `reshape`, which selected again
  what was already selected. It now passes the selection on, as `permute` does. Comparing pixels with separate tests for NaN and zero took 2.2 ms
  forward. One comparison of ordered bits takes 0.9 ms. The mean first picked rows, then columns, and swapped axes. That took 5.6 ms, with the same bits
  and more copies of the images. A step of its own for the mean would need fewer copies. It was not built, because two convolution layers
  take 24 ms on the same batch.
- **Nothing else got slower.** The two programs for the 30 array workloads are byte for byte the same as before. The digit reader takes 1.00 times as long in the
  median of 11 pairs, both with `Graph` and by hand.
- **Deliberate faults.** 28: strides, offsets, swapped axes, the last tie, NaN and zero order, missing factors, each check, and the rules for selected
  pixels. The Blood tests caught 27 at once. Adding the pixels of a mean column by column needed a new test, in which the order
  decides whether the sum overflows.
- **A slow check.** `validation/images.py` took 25 s, because reading each array copied the rest of the stream. It now keeps a position and takes 1.2 s.

## 2026-12-31 · Review of the v0.5 building blocks

Two independent reviews read the new code after it was merged. They wrote their own formulas and ran 100 optimizer steps against PyTorch.

- **Fixed.** `cross_entropy` of several rows whose losses are all the largest number gave infinity, because each division by the number of rows
  rounds. The mean is now never above the largest loss.
- **Fixed.** `conv2d` copied its filters also for an empty batch. Filters that were one value spread over 2^58 outputs then ran out of memory.
- **The f32 limit of 1e-5 is for the sizes we test.** A `conv2d` with 257 channels and values chosen to round badly is off by 1.5e-5, because products are added in f32.
  `matmul` does the same. The general limit is the number of terms times 2^-24. Compensated sums would cost most of the speed, so this is documented and
  not changed. Contract checks 1 and 3 are read this way.
- **Known limits, not changed.**
  - The gradient of `cross_entropy` at the right class is softmax - 1. When that class has almost all the probability, for example for the f32 scores
    `[20, 0]`, it is zero instead of -2.1e-9. The error is within the limit of the release contract, which counts the 1.
  - The gradient of `log_softmax` adds its slopes. It overflows when slopes near the largest number arrive.
  - `layer_norm` can have a nonfinite gradient when epsilon and the variance are both near the smallest number of the type.
  - `Adam` loses a squared gradient below about 1e-324, which matters only for an epsilon that small, and overflows for a rate near 1e200.

## 2026-12-31 · Convolutional digit reader (#59)

- Used the first 1,437 rows only. Wrote them to a separate file, fit on rows 1 to 1,200 and checked on rows 1,201 to 1,437.
  Used one padded 3 by 3 convolution to keep edge pixels, 16 filters, ReLU and 2 by 2 max pooling. The 256 features feed
  ten scores directly. Both sets of weights start with normal draws scaled by sqrt(2 / fan-in). No biases or augmentation.
- Used Adam at 0.01 and batches of 64 in file order, including the last short batch. This keeps both implementations
  simple and gives them identical batches. With seed 42, five epochs gave 224/237, 15 gave 230 and 30 gave 232.
  Kept five for the smoke test. Fixed 30 for both full runs, seeds 1 through 5, before scoring the last 360 digits.
- Compared the first loss and all 2,704 gradients on the first 64 rows before timing. PyTorch refused to set the
  inter-op thread count twice in one process. Check it before setting it. Each timed run gets its own process.
- [Five pairs](https://github.com/desboisGIT/hematite/blob/aff5324/benchmarks/results/apple-m4-images.json) on Apple M4, one CPU thread each. Both averaged 93.83%.
  Blood took 850.65 ms and PyTorch 225.47 ms at the median. Median process peaks were 10.45 and 331.27 MiB.
  The first losses differed by at most 2.39e-7 and gradients by at most 7.46e-8. Every reload matched the score file.
  The summaries originally replaced the Blood and PyTorch version strings. Restored both from the same environment
  and gave them separate keys in the driver. No held-out run was repeated.
- The model list works for training and files. Its order still matters, so the predictor checks both names.
  The graph owns its values, so the shared prediction helper copies the scores before it returns.

## 2026-12-31 · Image training profile

Apple M4, Blood 0.0.28, release, Portable, one thread. First profile of
aff5324, seed 1, 1,437 rows, 30 epochs. Load averages 3.58, 4.63, 4.32.
Mean microseconds per batch over 690 steps, including the short batches.
Timers surround each forward call and each reverse `pull`. Pool includes
its two reshapes. Each operation includes its own allocations.

| Work | Forward | Reverse |
|---|---:|---:|
| Graph and inputs | 0.95 | |
| Convolution | 60.54 | 110.54 |
| ReLU | 580.68 | 227.69 |
| Max pool | 148.77 | 61.79 |
| Reshape | 1.16 | 1.38 |
| Dense product | 14.11 | 34.49 |
| Loss | 3.20 | 7.76 |

Adam took 6.46 us. Total 869.38 ms, 493,260 heap allocations.

### Paired runs

[Raw pairs](../benchmarks/results/apple-m4-training.json) for aff5324 and cb0a918.
The old program went first on odd trials. Four warm-up pairs preceded the
measurements. The one-minute load ranged from 3.77 to 4.09 on ten cores.
Each cell below is the median of five per-run means in microseconds per
step. The reverse of convolution computes the filter gradient only.

| Work | Old forward | New forward | Old reverse | New reverse |
|---|---:|---:|---:|---:|
| Graph and inputs | 0.84 | 0.73 | | |
| Convolution | 60.55 | 61.25 | 111.32 | 111.00 |
| ReLU | 577.84 | 9.80 | 226.67 | 14.84 |
| Max pool | 146.00 | 75.91 | 60.93 | 41.22 |
| Reshape | 1.14 | 1.29 | 1.35 | 1.34 |
| Dense product | 13.94 | 13.61 | 34.42 | 34.19 |
| Loss | 3.14 | 3.12 | 7.62 | 7.51 |
| Adam | 6.64 | 6.30 | | |
| Whole step with timers | 1,253.26 | 382.90 | | |

Counted with `std.perf.heap_allocs()` around training, 493,260 allocations
fell to 483,600. Allocation time is included in each call. The rest of the
loop, including graph cleanup and timer overhead, took 0.38 and 0.36 us
per step. The raw reverse times for the two weight inputs are empty rules.

| Full run without timers inside the step | Old ms | New ms |
|---|---:|---:|
| Image seed 1 | 864.81 | 265.64 |
| 2 | 858.64 | 264.12 |
| 3 | 883.28 | 260.91 |
| 4 | 854.30 | 261.41 |
| 5 | 874.24 | 261.05 |
| Median | 864.81 | 261.41 |
| Dense digits, graph, median of nine | 152.80 | 119.34 |
| Dense digits, manual, median of nine | 141.40 | 138.30 |

- ReLU used to recover coordinates for every comparison, then read the mask
  again. One dense loop writes the value and mask. The same choice node
  still handles higher derivatives. When the first branch is scalar and
  the second matches the mask, select bits to avoid branching on each flag.
- For a 2 by 2 pool, find the row start once. Compare the two row winners,
  keeping the first on ties. Record the winning positions directly as a
  flat pick. No need to check negative indices or copy the list again.
  The reverse of a pick copies unique single values directly. A short list
  cannot cover the axis. Repeated positions still use compensated sums.
- Trials on seed 1, in us per step. Linear indexing in general comparison
  left ReLU at 202.67. Reading both branches before choosing left its
  reverse at 209.84. Unrolling four choices gave 187.38. Selecting bits
  for every combination of scalar and dense branches gave 65.78, against
  16.49 for the scalar-first case alone. Dropped those alternatives.
  Comparing four pixels without sharing row starts gave 127.60 for pooling,
  against 108.08 with sharing and 79.10 after reusing positions.
- Raising the packing threshold from 8,192 to 16,384 products gave 396.73
  instead of 397.18 us per step. Scanning every value even after finding a
  nonfinite one gave 383.70. Neither gain justified a change. Convolution
  still takes about 172 us. Combining its 64 filter updates into one
  product would change the order of rounding. Reusing packed panels across
  calls would need a different BLAS interface. Kept the existing products.
- Ten faults, one at a time. Tests caught a strict comparison at zero,
  inverted ReLU mask, missing scalar bits in each type, wrong pool stride,
  last tie, wrong gathered value, wrong general winner position, missing
  scatter row offset and false full coverage. Restored each fault.
  The longest guarded test took 8.78 s after splitting convolution and
  indexing checks and borrowing dropout results once per array.

### Repeating the measurements

Build each revision in its own directory. Keep both sets of binaries.
Set the four thread variables from the [protocol](../benchmarks/README.md#protocol)
to one. Use separate output directories and compare both `scores.npy` and
`model.safetensors` with `cmp`. All five pairs matched byte for byte.

```sh
blood pkg fetch
mkdir -p build/weights
blood build --release --frozen images.train.main -o build/train-images
build/train-images examples/digits/data/digits.csv build/weights 1437 "$seed" 30
python3 benchmarks/digits.py
make benchmark
python3 benchmarks/run.py --baseline "$old/build/measure" \
  --science-baseline "$old/build/measure-science" --samples 15
```

For the profile, expand `images.model.scores` in the training loop. Time
each call with `std.perf.now_ns()`, including the image input with the
weight inputs. In `backward`, accumulate time around `pull` by node index.
The three pool nodes are 6 to 8. Divide totals by 690. For the dense
pairs use `benchmarks/digits.py`'s `measure` with each binary in turn.
Its separate run gave 117.81 ms for the graph and 139.37 ms by hand.

Both array executables built with the same names matched aff5324 byte
for byte. Of 30 comparisons, only transposed sum at 1,024 exceeded 10%
in 15 samples (1,195.81 vs 1,028.89 us). With `--only sum_t --samples 41`
it took 1,024.83 vs 1,035.00 us. Load fell from 3.34 to 3.21 in the full
comparison. Against v0.3, `make benchmark` showed allocation at 376.36 vs
320.30 us and column standard deviation at 1,535.79 vs 1,390.93 us at
1,024. Repeating with `--only allocate std --samples 41` gave 324.37 vs
348.61 and 1,404.25 vs 1,402.10 us. Load was 4.66.

The [separate comparison](../benchmarks/results/apple-m4-images.json)
used the [example commands](../examples/images/README.md#five-seeds-on-apple-m4)
in a fresh environment. Blood took 262.15 ms and PyTorch 227.34 ms.
Both averaged 93.83%. Every reload matched.

## 2026-12-31 · Arithmetic in place (#44)

- **Name.** `Tensor.apply(op, other)`. It takes the same operations as `apply_into`, without the "into". Methods that change an array
  are already plain verbs on `Tensor` (`set`, `fill`, `assign`), and methods that return a new one are on `View`. "Apply" also fits a
  function of one array, so in-place math can follow the same pattern. `add_in_place` would need one method per operation.
- **Kernel.** The compiler doesn't allow one buffer as both input and output of `Element.row`. Each element type has a small new loop
  that reads its left side from the output and uses the existing SIMD operations, lane loads and scalar tail. The existing loops are unchanged.
- **Rejected: a stack buffer.** Copying 64 values at a time to the stack and calling `Element.row` needs no new loop, but is slower for large arrays.
  Best of 15 samples for adding n x n arrays on Apple M4, in nanoseconds per call:

| Type, n | `apply_into`, other output | `apply` | Stack buffer | `add`, new array |
|---|---:|---:|---:|---:|
| f64, 8 | 58 | 28 | 37 | 84 |
| f64, 128 | 2,635 | 2,744 | 4,963 | 4,149 |
| f64, 1024 | 216,075 | 174,483 | 333,866 | 247,216 |
| f32, 8 | 49 | 24 | 28 | 74 |
| f32, 128 | 999 | 811 | 2,504 | 3,046 |
| f32, 1024 | 97,262 | 85,416 | 176,258 | 141,529 |

- **No allocation when broadcasting.** `apply_into` stores expanded strides for each call. `apply` finds the start of each row from the
  strides of the view, so it needs no storage for any layout. A test with an allocation budget of zero covers six layouts in both types.
- **Digit reader.** 4,000 steps, with the update in place and the gradient scaled in place. The four saved weight files of the graph
  version are identical to those before. Median [Q1-Q3] in milliseconds, with the order swapped in every other pair:

| Method | Pairs | Before | After | Median paired ratio | Allocations before | After |
|---|---:|---:|---:|---:|---:|---:|
| Graph | 60 | 123.38 [122.13-124.85] | 118.55 [117.07-119.29] | 0.960 | 1,444,024 | 1,284,024 |
| Manual | 40 | 139.68 [138.56-140.84] | 133.82 [132.58-135.05] | 0.959 | 872,024 | 712,024 |

  [Raw samples](../benchmarks/results/apple-m4-in-place.json). The one-minute load was 4.15 before and 3.67 after. An earlier run of 60 graph
  pairs gave a ratio of 0.946. The remaining allocations come from the graph, the products and the batches.
- **Deliberate faults.** 24, one at a time. The first tests caught 22. A missing check for empty arrays and a wrong stride for an outer axis of
  size one passed, because the generated cases rarely contain them. A test with every smaller shape of four fixed shapes now catches both.
- **Other workloads.** `make benchmark` against v0.3 showed column sums at 489.94 vs 395.94 us for n = 1024 and native covariance at 64.99 vs
  56.91 us for n = 128. With `--samples 41` they were 525.76 vs 529.38 and 70.73 vs 72.47 us. The other 28 comparisons were within 10%.

## 2026-12-31 · Training guide and next-letter model

[The guide](TRAINING.md) covers what was hard to find in the API page: embeddings, random batches, generic
model functions, drawing a class and predicting without dropout. `make check-docs` requires each Blood snippet
to be a run of whole lines from [the example](../examples/letters), so there is no second copy to compile.

Settings were chosen on the first nine tenths of the text, with the last tenth of that part for validation (2,806 letters).
Seed 1, batches of 64, width 128. Validation loss, where letter frequencies give 2.993:

| Rate | Dropout | 500 steps | 1,000 | 2,000 | 4,000 |
|---:|---:|---:|---:|---:|---:|
| 0.001 | 0.2 | 2.256 | 2.090 | 1.950 | 1.871 |
| 0.001 | 0.4 | 2.313 | 2.140 | 1.990 | 1.890 |
| 0.002 | 0.2 | 2.120 | 2.008 | 1.879 | 1.851 |
| 0.002 | 0.4 | 2.169 | 2.047 | 1.907 | 1.838 |

We took the lowest, which is at the edge of the grid. On the real held-out tenth, seeds 1 to 3 gave 1.9346, 1.9450 and 1.9394.
Letter frequencies give 3.0414. An earlier trial of 300 steps at rate 0.001 and dropout 0.2 had also printed a held-out loss, 2.566.
It did not affect the choice. All reloaded scores had the same bytes.

Awkward in the library:

- Every generic function repeats `T: hematite.Element + Copy + std.Storable`.
- There is no way to multiply an array by a number without making a scalar tensor and a view of it.
- `check_gradient` takes one array. For a model, copy all weights into the graph and replace one node.
- There is no softmax, so probabilities take `log_softmax` and `exp`, and no call draws a class.
- Predicting builds a graph and copies the weights into it, once per generated letter.
- The state of `Adam` cannot be saved, so training cannot continue exactly after loading.

## 2026-12-31 · Four exponentials at a time (#41)

Blood 0.0.28 has four-lane f64 FMA but no vector rounding or integer conversion.
Add 1.5 × 2^52 + 1023 in the same FMA that multiplies x by log2(e).
The spacing there is one. Subtract the constant to recover n. Shift the low
11 bits of the sum into the exponent field for 2^n. Two FMAs subtract n times
the high and low parts of ln(2). For |x| ≤ 708 the scale is normal and
|r| < 0.347. Evaluate 1 + r(1 + rP(r)) with fused steps. Multiply by 2^n.
Replace only lanes outside that interval or unordered with Blood's scalar result.
This includes all f64 subnormal results, overflow and underflow.

To reproduce P, use mpmath 1.4.1 at 80 decimal digits. Round each coefficient
of `chebyfit(f, [-0.347, 0.347], 11)` to f64, where f(r) is
`(expm1(r) - r) / r**2` and f(0) is 0.5. The same operations run on a
single value repeated in four lanes for tails and strided reads. Graph nodes
use the array kernel, including when differentiating expm1. Explicit FMA has
one rounding on both ARM and x86. Fixed output bits in `exp_tests.blood`
check that contract in CI, including four inputs where Blood rounds differently.

Run `make check-exp EXP_COUNT=1000000` for seed 41. One million uniform
inputs each in [-745, -708], [-708, -1], [-1, 1], [1, 708] and [708, 710]
differed from Blood by at most one step. The largest error in 50,000 samples
against 80-digit Decimal was 0.80113961 ulp. Count overflow separately by
classification. This is a measurement, not an exhaustive proof.
Tests failed separately for a reversed ln(2) sign, multiplying q by itself
instead of r, loading every block at zero, zeroing exceptional results and
calling the old scalar function in the tail. Each fault was removed.

### Timings

Apple M4, macOS 27.3.1, Python 3.15.2, NumPy 2.6.0. Load averages
6.47, 5.13, 4.59. Median µs per allocating call. Build
`blood build --release benchmarks.expbench.main -o build/expbench`
and run `build/expbench`. Copy the same benchmark into 2f5adf5 for the old
kernel. Use the thread settings in `benchmarks/run.py`. Time NumPy's
`np.exp(x)` on the same square arrays with values ((i % 17) - 8) / 8.
Run old, NumPy, new and then reverse the order. Take the first four and
five samples respectively after four untimed calls. Each sample has 128
calls at size 128 and eight at 1024.

| Type | Side | Before | After | NumPy |
|---|---:|---:|---:|---:|
| f64 | 128 | 43.357 | 16.828 | 33.803 |
| f64 | 1024 | 2718.484 | 1071.453 | 2028.453 |
| f32 | 128 | 41.410 | 19.488 | 22.356 |
| f32 | 1024 | 2786.687 | 1187.390 | 1393.036 |

Keep the four-value f32 load, f64 evaluation and single narrowing step.
It cuts the large f32 time by more than half without a second polynomial.
An early version called the four-lane kernel on each score separately.
At 1024², f64 log_softmax went from 4793 to 13385 µs and cross_entropy
from 3488 to 12384 µs. Keep Blood's scalar exp in those compensated sums.

Run `make benchmark` on each revision. Interleave the saved binaries with
`python3 benchmarks/run.py --baseline build/old --science-baseline build/old-science`.
At 1024² transposed sum rose from 1028 to 1215 µs in separate runs and
transposed copy from 992 to 1193 µs in the paired run. With
`--only sum_t copy_t --samples 41` at load 5.10, 4.93, 4.54, sum took
1024.611 and 1024.778 µs and copy took 986.555 and 978.333 µs.
The largest remaining increase among the 30 paired workloads was 512²
native matmul, 620.850 to 639.875 µs.

Repeat `build/measure-elements` 21 times per build. The 2048² f64 add
initially went from 1154500 to 1303338 ns. The medians were 1122880 and
1107333 ns. The largest increase was f32 multiply at 2048², 495458 to
503510 ns. In three repeats of `build/measure-products`, the 48² portable
f32 product took 3908 and 3820 ns at the median after an initial 3914 and
4320 ns. The 1² case went from 6 and 7 ns to 6 and 6 ns.

The migration check caught a one-ulp change in the decay example.
Its RMSE moved from 0.010248990417698377 to 0.010248990417698379.
Pin that exact pair. Keep every other byte comparison and the independent
Gauss-Newton fit in `validation/apps.py`.

A public `exp_into` was written and removed before the merge. No other math function has one. Writing math into an existing array
needs one design for all of them.

## 2026-12-31 · Slowdowns shown in the pull request (#45)

`benchmarks/pull_request.py` builds the base and the merged pull request, and times them in turn on one hosted Linux machine.
Each workload gets eight pairs of runs, and the order changes from pair to pair. A run gives the median of five samples (one for `reference`
and for training). The ratio is the median over the pairs. A ratio above the limit is measured again with 16 pairs after all
other workloads, and is reported only if it is above the limit again.

| Hosted run | Machines | Ratios | Lowest | Highest | Warnings |
|---|---:|---:|---:|---:|---|
| [Identical builds](https://github.com/desboisGIT/hematite/actions/runs/52909720344) | 6 | 192 | 0.934 | 1.059 | none |
| [Identical builds, again](https://github.com/desboisGIT/hematite/actions/runs/52910086485) | 6 | 192 | 0.946 | 1.041 | none |
| [Harmless change that moves machine code](https://github.com/desboisGIT/hematite/actions/runs/52910118598) | 6 | 192 | 0.927 | 1.089 | none |
| [`exp` made slower](https://github.com/desboisGIT/hematite/actions/runs/52910157140) | 3 | 30 | 0.986 | 1.296 | `exp` at 128 and 1024, on all three |

- **Limit.** The first limit was a guess of 1.15. The first six machines never passed 1.059, so it is now 1.10. The next two rows tested that
  limit on 12 more machines. A first result above 1.10 has not happened there, so the hosted runs did not test the repeat on noise.
  A short local run on the M4 with two pairs did: `add` at 128 gave 1.71, then 0.99.
- **The slowdown.** The temporary commit computed the first 30% of the values of `exp` twice. It measured 1.22 to 1.30, and 1.23 to 1.26 when
  repeated. Neither training workload moved, because the scores use another `exp`.
- **Minimum instead of median.** In the first six runs, the ratio of the fastest runs reached 1.31 for `copy_t` at 1024, where the
  median of the pairs stayed below 1.02. Kept the median.
- **One system.** The hosted Macs gave 0.92, 1.25 and 0.97 for the same code, and would need a much higher limit. The library is the
  same source on both. A slowdown only on ARM or only with Accelerate is not seen.
- **Machines.** The 21 jobs ran on five processor models from Intel and AMD. Both sides always share a machine, so this does not affect a ratio.
- **Time.** A job that timed everything took 77 to 134 s with setup. Programs with identical binaries are skipped, so the `exp` jobs took 50 to 60 s.
- **Changed benchmarks.** The base library runs the new benchmark programs. Tried locally with a new workload, and with one that calls a function
  missing from the base. In the second case the base runs its own programs and the new workload has no ratio.
- **Security.** The job runs on `pull_request` with a read-only token and no secrets. It finds the base as the first parent of the merge commit, so no text
  from the pull request reaches a shell. No pull request from a fork has tried it yet.
- `direct` is left out because it calls BLAS without Hematite.

## 2026-12-31 · Gradients of many slices (#68)

On 39218ee each slice scattered its slope and its support into separate arrays the size of the source.
Adding the slopes kept another full array per addition. Even an input allocated support before discarding it.
A regression that counts full arrays in the backward pass found 192 for 64 rows. It now allows two,
the broadcast seed and the result.

The reverse walk now saves the slope and positions of each slice until it reaches the source.
It includes uses of the whole node in the same order. One graph step writes the sum. Its derivative
reads the same positions in reverse order. A non-input can also need an array marking which elements
participate. An inactive zero must stay zero even through a singular operation. A numerical zero alone
cannot tell us that. Repeated indices within one `take` still use the existing compensated sum.

Each addition rounds to the element type in the original order. A count per element lets us skip
unselected positions yet keep the sign of zero. A missing term in the old dense sum contributed +0.
For higher derivatives, grouping the reads can change when paths from different branches meet.
Their addition order can then change rounding. We did not prove bit equality for every graph.

### Row measurements

Apple M4, Blood 0.0.28, release builds, portable provider. Start with an f64 array of ones of shape
[n, 100]. Slice each row on axis zero, concatenate in order, sum and differentiate with respect to the input.
Check the last slope is one. After a warm-up, run each size once with `/usr/bin/time -l`.
Both memory columns use decimal MB. At 2,000 rows the old resident size varied with memory pressure.
The new times rounded to 0.00 s, so we also timed five separate invocations with Python's
`time.perf_counter`. Times below are medians including process startup.

| Rows | Peak RSS before | After | Peak footprint before | After | Before (ms) | After (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 500 | 429.38 | 8.45 | 427.34 | 6.11 | 29.36 | 3.09 |
| 1,000 | 1,645.53 | 12.55 | 1,644.42 | 10.21 | 106.23 | 3.73 |
| 2,000 | 3,898.16 | 20.87 | 6,011.33 | 18.55 | 568.72 | 5.31 |

The first attempt copied a generic element directly from the graph into the output. Blood treated it
as a borrow of the graph and refused to record the result. Reading a number with `Element.wide`
and narrowing after each addition worked. Negating the incoming values made all four new guarded tests
fail. With the fault removed each took less than 0.4 seconds.

The system Python lacked NumPy. With the Blood project's Python on PATH,
`python3 benchmarks/pull_request.py --base origin/main` measured 0.98 times the base time for
`train_digits` and 1.01 for `train_images`. The array and science binaries were identical.

## 2026-12-31 · Matrix products on several threads (#43)

- **Result.** [A provider to copy](../examples/threads.blood), not a function of the library. It splits the rows into blocks and calls `Portable` for each block.
  Blocks are multiples of the six rows of a tile, and each one is large enough to be packed, so no bit changes.
- **Why it is not in the package.** A first version was `hematite.PortableThreads`, a layer that needs `std.tasks.Tasks`. It passed every local test. Then a
  program that installed Hematite from Git was refused, with or without `caps: [.Scheduler]` on its dependency: Blood 0.0.28 also asks for `.Scheduler` in Hematite's own
  `caps`. Then Hematite would no longer have empty capabilities. An installed package also gets checks that a workspace member does not, so test such a design with `make consumer` first.
- **Layouts that Blood 0.0.28 refuses.** A `threads` package in this repository cannot depend on the package at the root. The root package cannot depend on a
  `kernel` folder of its own repository. A layer cannot split the work of the provider around it, because `blas.Blas` is not shareable between threads.
- **Checks.** The bit tests compare f32 and f64 for six shapes, both transposes, offsets, padding, NaN, infinities, beta 0 and 1, and limits of 0, 1, 2, 3, 4 and the
  largest `u64`. Starting every block at row zero made them fail, and so did leaving out the last row of a block. `make consumer` runs the file in a program that installs Hematite.
- **Not met.** The issue asked for at most 10% at every size from 1 to 64. At 1 × 1 the extra call costs about 1 ns, up to 19%. Inlining the size check did not help.

### Integer addition probe

2026-12-31, Apple M4, Blood 0.0.28 (#43475fb3), release, one thread.
For the [integer proposal](INTEGERS.md), three non-inlined loops added one million
i64 pairs (0 through 999999 plus ones) into a reused slice. Timed one pass with
`std.perf.now_ns` and read a changing output afterwards. Rotated the starting loop
each round. Five runs of 30 warmup and 300 measured rounds each, on a shared machine.
Pooled medians in ms (range of run medians):

- `wrapping_add` 0.199 (0.192 to 0.201).
- Plain `+` 0.376 (0.371 to 0.380). i64.MAX + 1 trapped in a separate process.
- `checked_add` with error propagation 0.409 (0.404 to 0.421), 2.06 times wrapping.

No allocation or rollback in the timed loop. The prototype could leave a partial
write. Use a private result or precheck before exposing writes. The existing
constructor refused i64, and widening 2^53 + 1 through f64 lost one. Direct
checked addition preserved it and returned a typed error at i64.MAX + 1.

A second scratch build on `12ba48d` shared `Tensor` and `View`. Removing
`Element` worked throughout view, join, index and broadcast, and in tensor
except zeros, ones, iota and eye. It also worked for full_like, Mask.where
and the reduction layout helpers groups, whole and group_at. In scan,
sample, sub and zeros_like still required Element. The i64 test covered
reversal, transpose, reshape, stack, mask selection and checked arithmetic.

Blood rejected duplicate add, sum and reduce_axis methods. Three concrete
Arithmetic implementations left generic Element callers without add.
Supertrait syntax failed to parse and a blanket impl gave `bare_param_impl`.
Separate checked methods passed. A call failing with both Error and
std.Overflow could not use a single Result with try. The probe used Option
to test failure. A generic consumer using add, reduce_axis and sum returned
4.0 in both float types. All 306 tests including the probe passed in dev
and release, including scalar versus SIMD bit checks.

Apple M4, same compiler, release. Timed allocating View.add on square
arrays before and after the change. Alternated which binary ran first.
Discarded two warmup pairs and took the median of 30 pairs. Each process
reported the best of nine batches of 500 calls at 128 or eight at 1024.
The first run overlapped other work (after/before 0.972 to 1.010).
Repeat medians in ns per call:

| Side | Type | Before | After |
|---|---|---:|---:|
| 128 | f32 | 1652.5 | 1653 |
| 128 | f64 | 4117 | 4136 |
| 1024 | f32 | 166679 | 166585.5 |
| 1024 | f64 | 284593.5 | 283776 |
