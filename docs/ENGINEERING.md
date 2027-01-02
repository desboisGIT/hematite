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

`GradientDescent` and `Adam` in [optimize.blood](../src/optimize.blood), for [issue 32](https://github.com/desboisGIT/hematite/issues/32).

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

`from_safetensors` and `to_safetensors` in [safetensors.blood](../src/safetensors.blood), for [issue 33](https://github.com/desboisGIT/hematite/issues/33).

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

`Graph.dropout` and `Graph.layer_norm` in [layers.blood](../src/layers.blood). Both use existing graph operations, so there is no new step or rule.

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

`View.conv2d` and `Graph.conv2d` in [convolve.blood](../src/convolve.blood), for [issue 29](https://github.com/desboisGIT/hematite/issues/29).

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

`max_pool2d` and `mean_pool2d` for `View` and `Graph` in [pool.blood](../src/pool.blood), for [issue 30](https://github.com/desboisGIT/hematite/issues/30).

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
An independent review tried 591,072 more inputs. The largest error it found was
0.857 ulp in f64 and 0.500 ulp in f32.
Equal scores in `log_softmax` can now have a gradient of 2.2e-16 instead of 0.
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

## 2026-12-31 · Review of the slice gradients and the threads file

An independent review of #99 and #100 tried to break both. It compared slices with `take` through the third derivative, in f32 and f64, around `matmul`, `solve`,
`cholesky`, maxima, `where` and layer normalization. The threads file matched `Portable` in every bit it tried. It found two things in the slice gradients:

- **A counter that was not needed.** The sum of slices counted, in eight bytes for each element, how many parts reached it. Only the sign of a zero uses that count. The sum
  now starts from −0, which changes no value. It counts in four bytes, and only when some part leaves positions out. One slice of a whole 1 × 12,000,000 f64 array:

  | | Peak memory | Gradient, median of 3 |
  |---|---:|---:|
  | Before #99 | 482 MB | 20.7 ms |
  | After #99 | 578 MB | 37.3 ms |
  | Now | 482 MB | 25.2 ms |

- **Overflow near the largest number.** A mixed second derivative adds 1e308, 1e308 and −1e308. The old order gave 1e308 and the new one gives infinity. We keep the new order:
  every order has such cases, and the old one cost memory that grew with the square of the number of slices. [The API](API.md) now says so.

6,000 random graphs gave the same printed first and second derivatives as the code before #99. A new test covers the sign of zero, and starting from +0 makes it fail.

## 2026-12-31: NumPy call sites

We counted direct calls through module-level imports in four pinned PyPI archives.
[The table](NUMPY.md) gives the scope. Counting methods by name would also count
unrelated objects, so we left them out. Only rebuilding the ranking needs a network.

The first array recipe inferred a fixed array where the constructor needed a Vec.
Giving the buffer its type fixed it. Changing the first expected value from -2 to -9
failed both the comparison with NumPy 2.6.0 and the Blood assertion.
We keep 13 significant digits and allow absolute error below 1e-11 for these small
floating results so the last bits of different math libraries can vary.

## 2026-12-31 · Starting weights

`he_normal` and `xavier_uniform` draw in f64 and round once, so f32 and f64 weights come from the same draws.

- **Which axis is which.** A matrix is `[inputs, outputs]`, because our dense layers are `x.matmul(w)`. PyTorch stores `[outputs, inputs]`. A caller who
  copies a PyTorch shape gets the wrong He size without an error, so the API, the training guide and the skill all name the axes.
- **Bounds in f32.** The Xavier bound is rounded to the element type like the values, so an f32 value can equal the rounded bound but not pass it.
- **Empty layers** return an empty array and draw nothing. They never divide by zero.
- The next-letter model now uses `he_normal` for its hidden layer and keeps its exact weights. The image example keeps its own function: it rounds the size to
  f32 before multiplying, and its published accuracy was measured with those bits.

## 2026-12-31 · v0.5.0 pages

- **Why.** A coding agent with only the public pages built a working text model. Yet the README, `llms.txt` and the skill still said that Hematite has no
  layers and no optimizers, and the skill did not name `Adam`, `conv2d`, `layer_norm`, `dropout` or safetensors. The agent found them by luck.
- **The header of the skill was not valid YAML.** Its description held a colon and was not quoted, so a strict parser refused the file. It is now quoted.
- **Tested snippets.** The gradient snippets in the README and the skill were marked as text, and nothing compiled them. Both pages now show
  [one complete program](../examples/xor.blood) instead. `make examples` compares both pages with the source and runs it, and `make consumer` runs it as a dependent project.
- **Public functions.** `blood map` lists 28 new functions and no changed or removed signature since v0.4.0.
- **Old programs.** Ten v0.4.0 example programs compile without edits. Eight give the same output and weights, bit for bit. The decay fit changes in the last digit of its RMSE
  and the Gaussian process fit around the 15th digit, both through `exp`.

### Speed against v0.4.0

Commit `5824fc6` against `v0.4.0` (`39b2628`), on an Apple M4 that was in normal use. Only pages changed after it.

- **Arrays, statistics and products.** `python3 benchmarks/pull_request.py --base v0.4.0` timed 30 workloads that both versions can run. The largest ratio was 1.04, for
  `center` at 1024, and nothing passed the limit of 1.10. `exp` took 0.41 times as long. Training the dense digit reader took 0.76 times as long, with each version running its own program.
- **Elementwise arithmetic.** `benchmarks.elements` ran 66 times for each version, in alternating order, at `6474a1a`. These loops have not changed since. Every median was between 0.99 and 1.02 times v0.4.0.
  A single pair of runs had shown `add` at 128 as 1.32 and `div` at 2048 as 1.20. Eleven pairs still left two doubtful cases. One pair of runs is not enough here.
- **Pure Blood products.** `benchmarks.products` ran three times for each version, also at `6474a1a`. No best time and no median was more than 5% slower.
- **Digit reader.** The graph took 0.85 times as long as the hand-written gradient. The limit is 1.5.
- **Long tests.** Every part of `make extended` passed on the same commit.

## 2026-12-31 · Four logarithms at a time (#112)

Write x as 2^n times m, with 0.6875 ≤ m < 1.375. Add 0xa000000000000
to the positive f64 encoding. The top bits now give n + 1023. Add the
low 52 bits to the encoding of 0.6875 to get m. This keeps n zero near
one. The subtraction r = m − 1 is exact.

Use r − r²/2 + r³ Q(r). To reproduce the coefficients in `log.blood`,
use mpmath 1.4.1 at 80 decimal digits. Round the coefficients of
`chebyfit(f, [-0.3125, 0.375], 20)` to f64, with
`f(r) = (log1p(r) - r + r*r/2) / r**3` and f(0) = 1/3.
Evaluate the odd and even parts in parallel with explicit FMA.

Split ln(2) at 0.6931471803691238. The remainder rounds to
1.9082149292705877e-10. Multiplication of the high part by n is exact.
Add r and recover the lost bits with `(large - hi) + r`. Include these
bits and the low product in the cubic term. Fuse the subtraction of
r²/2 to avoid rounding the square separately there. Add hi last.

Only exceptional lanes use scalar `ln`, including subnormals of the input
type. Round once to f32 on output. Tails and strided reads repeat a value
in all four lanes. Using scalar tails failed the fixed bits test at
1.0087644983548385. The tests also caught changing the constant term of Q
to 0.3333, subtracting 1022 instead of 1023 and dropping the f64 minimum
normal cutoff. Each fault was removed. Graph values use the same path.
The derivative remains 1/x.

Run `make check-log LOG_COUNT=1000000` for seed 112. Each row covers a
million inputs per type. The normal range cycles through every exponent
with random fraction bits. Compare every result with Blood and every
101st result with 80-digit Decimal. These are measurements, not a proof.

| Range | Scalar steps f64 | Scalar steps f32 | Decimal ulp f64 | Decimal ulp f32 |
|---|---:|---:|---:|---:|
| [0.99, 1.01] | 1 | 0 | 0.50192659 | 0.49998706 |
| [0.5, 2] | 1 | 0 | 0.63908768 | 0.49987473 |
| [0.001, 1000] | 1 | 0 | 0.51987631 | 0.49997372 |
| Positive normal | 1 | 0 | 0.50315956 | 0.49985453 |
| Positive subnormal | 0 | 0 | 0.49997280 | 0.49998597 |

A second run with another seed looked harder at [0.5, 1.375], [1.375, 2] and both sides of 0.6875, with every 11th of 500,000
inputs against Decimal. The largest error it found was 0.693 ulp, in f64.

### Timings

Apple M4, macOS 27.3.1, Blood 0.0.28, Python 3.15.2, NumPy 2.6.0.
Load averages 2.34, 2.33, 2.70. Median µs per allocating call.

| Square side | Type | f1339d4 | Four lanes | NumPy |
|---:|---|---:|---:|---:|
| 128 | f64 | 68.82 | 26.60 | 29.48 |
| 1024 | f64 | 4421.35 | 1719.05 | 1897.53 |
| 128 | f32 | 69.03 | 26.94 | 24.64 |
| 1024 | f32 | 4440.50 | 1688.29 | 1560.93 |

Build `blood build --release benchmarks.expbench.main -o build/expbench`.
Copy the same benchmark into an archive of f1339d4 and build it there too.
Use job 3 and time `np.log(x)` on the same values `((i % 17) + 1) / 8`.
Set the four thread variables in `benchmarks/run.py` to one. Run old,
NumPy, new and then reverse the order. After four warm-ups take the first
four samples on the first pass and five on the second. Each sample has
128 calls at side 128 or eight at side 1024.

## 2026-12-31 · Four sines or cosines at a time (#114)

Use the absolute value. Fuse multiplication by 2/π with addition of
1.5 × 2^52. Subtract the bias to get the nearest integer n. For cosine
increase the bias by one. The bottom two bits of the biased result now
select the polynomial and its sign for either function. Restore the input
sign for sine by XOR. This preserves negative zero.

Stop at 8192 radians. Then n ≤ 5215 and needs at most 13 bits.
Split π/2 into its nearest f64, the remaining part rounded to a multiple
of 2^-88 and the final remainder rounded to f64. Subtract n times the
first part with FMA. The difference is exact. For n ≥ 2 both terms
are multiples of 2^-52 and the result is below one in magnitude.
For n = 1 the grid can be as fine as 2^-53. The middle part has 35
significant bits, so its product needs at most 48. Recover the rounding
error of adding this product and fuse in the final remainder.
The spare bits also keep the sum exact near cancellation. Larger
arguments and nonfinite values use Blood's scalar function lane by lane.

For the coefficients use mpmath 1.4.1 at 80 decimal digits. Set r = √z.
Round the results of `chebyfit(f, [0, mp.mpf('.618')], 7)` to f64.
Use (sin(r)/r − 1)/z and (cos(r) − 1 + z/2)/z² with limits −1/6 and
1/24 at zero. Evaluate both with explicit FMA. Apply the reduction
error times 1 − z/2 for sine and times −r for cosine before the last
addition. Round once for f32. Tails and strided reads repeat a lane.
Graph derivatives call the same two functions.

Removing the last part of π/2 failed near the first multiple. Scalar
tails failed the bit checks. The tests also caught changing −1/6 to
−0.1666, selecting with the wrong quadrant bit and swapping the sign
bit source. All five faults were removed.

The migration check caught changes to the heat example. It starts with
two sine waves. After 40 steps, 40 of 825 cells changed by up to three
ulps on this Mac. Pin the complete new output and compare the old field
within 1e-14 relative error to allow for platform differences in scalar
sine. The independent analytic check found a maximum absolute error of
3e-15.

### Error

Run `make check-sincos SINCOS_COUNT=1000000` with seed 114. Each row
covers a million inputs per type. Both functions agreed with Blood
within one step in f64 and exactly in f32. The Blood tests also cover
both signs of the nearest f64 to every multiple of π/2 in range.
The table gives maximum ulp errors for every 101st pair against Decimal.
Use Machin's formula and 410 digits for reduction, then 80 digits for
the series. These are sample maxima. Subnormal errors round to zero here.

| Range | sin f64 | cos f64 | sin f32 | cos f32 |
|---|---:|---:|---:|---:|
| ±π/4 | 0.63888536 | 0.78363038 | 0.49996570 | 0.49994782 |
| ±10 | 0.78439058 | 0.77265389 | 0.49999917 | 0.49985662 |
| ±8192 | 0.76528327 | 0.77726908 | 0.49998751 | 0.49990653 |
| Near multiples of π/2 | 0.49994866 | 0.49992000 | 0.49999825 | 0.49996986 |
| Beyond 8192 | 0.68614145 | 0.73494417 | 0.49999002 | 0.49993457 |
| Subnormal | 0.00000000 | 0.00000000 | 0.00000000 | 0.00000000 |

### Timings

Apple M4, macOS 27.3.1, Blood 0.0.28, Python 3.15.2, NumPy 2.6.0.
Load averages 1.92, 2.25, 2.57. Median µs per allocating call.

| Function | Square side | Type | 3b91997 | Four lanes | NumPy |
|---|---:|---|---:|---:|---:|
| sin | 128 | f32 | 59.50 | 27.75 | 21.48 |
| sin | 128 | f64 | 58.91 | 25.87 | 35.62 |
| sin | 1024 | f32 | 3813.30 | 1754.07 | 1355.77 |
| sin | 1024 | f64 | 3759.52 | 1652.96 | 2267.30 |
| cos | 128 | f32 | 58.93 | 28.04 | 21.64 |
| cos | 128 | f64 | 58.28 | 25.90 | 35.70 |
| cos | 1024 | f32 | 3728.16 | 1762.36 | 1349.16 |
| cos | 1024 | f64 | 3734.70 | 1655.23 | 2266.39 |

Build `blood build --release benchmarks.expbench.main -o build/expbench`
here and with the same benchmark in an archive of 3b91997. Use jobs
4 and 5. Time NumPy on the same inputs `(1 + i % 1240) / 100`.
Set the four thread variables in `benchmarks/run.py` to one. Run old,
NumPy, new and then reverse the order. Each pass has four warm-ups
and nine samples of 128 calls at side 128 or eight at side 1024.

### A slower exp, and the fix

The first version of this change made `exp` 9 to 13% slower, although its kernel had not changed. 25 alternating pairs of runs showed it in all four
sizes and types. The loop held a call to the scalar function for values outside the fast range. With `sin` and `cos` in the package the compiler
stopped inlining that call, and a call in the loop appears to cost the constants their registers. Marking the functions as never inlined did not help.

`exp_dense` and `trig_write` now run the loop without that call and note whether a value was outside the range. Only then does a second pass
replace those values. The bits are the same. The same change made `log` 4 to 7% slower, probably because its test needs two comparisons,
so `log` keeps its form.

## 2026-12-31 · Four exponentials at a time in scores (#115)

`log_softmax` and `cross_entropy` read up to four scores of a group, subtract the largest and call the kernel of `exp`.
The results are added one by one with the same compensated sum, in the same order, without the first largest score.
A short tail fills the unused lanes with the largest score and uses the same kernel. So a group gives the same bits
as a row, a column, reversed or at any offset. Nothing is allocated for a row. Graph values and gradients call the array methods.

The exponential was only part of the time. Contiguous rows of eight or more scores also find their largest score four at a time,
and `log_softmax` writes contiguous rows four at a time.

### Timings

Apple M4, Blood 0.0.28, load average about 4. The old library is the commit before, with the SIMD `sin` and `cos`.
`benchmarks/expbench.blood` ran three times for each library, in alternating order. Median µs per call:

| Call | Side | Type | Before | Only `exp` | All three | Ratio |
|---|---:|---|---:|---:|---:|---:|
| `log_softmax` | 128 | f32 | 74.4 | 65.9 | 47.5 | 0.64 |
| `log_softmax` | 128 | f64 | 72.7 | 63.6 | 45.0 | 0.62 |
| `log_softmax` | 1024 | f32 | 4493.6 | 3993.7 | 2728.8 | 0.61 |
| `log_softmax` | 1024 | f64 | 4453.4 | 3876.8 | 2593.0 | 0.58 |
| `cross_entropy` | 128 | f32 | 56.6 | 50.0 | 40.1 | 0.71 |
| `cross_entropy` | 128 | f64 | 54.9 | 48.5 | 38.1 | 0.69 |
| `cross_entropy` | 1024 | f32 | 3523.1 | 3112.3 | 2352.6 | 0.67 |
| `cross_entropy` | 1024 | f64 | 3406.7 | 3009.4 | 2259.1 | 0.66 |

A temporary program timed 1,200 rows of normal random scores. Median µs for all rows, f64:

| Scores in a row | `log_softmax` before | After | `cross_entropy` before | After |
|---:|---:|---:|---:|---:|
| 1 | 9.3 | 7.1 | 10.6 | 5.7 |
| 2 | 32.5 | 31.4 | 27.2 | 22.5 |
| 3 | 36.7 | 34.6 | 32.7 | 26.6 |
| 10 | 77.8 | 52.1 | 59.8 | 45.1 |
| 100 | 548.3 | 355.5 | 440.0 | 309.7 |

### What did not work

- **Only replacing the exponential.** Rows of two scores took 1.2 to 1.5 times as long. Every read of a score was a function call.
  Reading inline, and inlining the whole step for a row, made them faster than before.
- **A call for each row.** With an inline read but a separate function for a row, `cross_entropy` of one f64 score took 11.6 ns instead of 8.9. We did not find
  the exact cause in the machine code.
- **Scalar `exp` for fewer than four scores.** It took about 30% less time still for two scores, but it is a second path with other bits. Removed,
  because one kernel already beats the old code at every length.
- **An addition without a comparison.** Knuth's form gives the same bits. It did not clearly help, so the shared `accumulate` stays.

### Tests

A generated test compares every layout with one exponential at a time and another form of the compensated sum. Special scores go
in every position of rows of one to nine. No fixed value in a test changed.

These faults made tests fail: keeping the largest score in the sum, a scalar tail, swapping two scores of a block,
missing the last special lane, and loading every block at the start of the row. At first the scalar tail passed. A test with fixed inputs now catches it.
Two faults pass: adding the terms of a block backwards, and leaving out the last of equal largest scores instead of the first.
In 300,000 random rows of nine scores neither changed a bit of the result, because the compensated sum hides the order.

## A picture of the speed in the README

`benchmarks/functions.py` times `exp`, `log`, `sin` and `cos` of two commits and of NumPy in alternating order and keeps every sample.
`benchmarks/banner.py` draws the picture from that file, so no number is typed by hand. The picture shows f64 at 1024 × 1024,
where all four are faster than NumPy. In f32 three of them are slower, and the text below the picture says so.

## 2026-12-31 · A first product on a GPU (#53)

Issue #53. [GPU.md](GPU.md) has the routes, the tables and the advice. This section keeps the decisions.

- No GPU backend now. The library, its dependencies and its manifest are unchanged.
- `experiments/gpu` is its own workspace, because it needs FFI and macOS. The root checks and `make verify` do not build it.
  Nothing checks it automatically, so it may stop working with a later Blood.
- `blas.Blas` can hold a GPU provider as it is. The f32 loss of a small network after seven steps printed the same with four providers.
- A provider for products copies its data on every call. A full training step took 18.7 ms with our tiled Metal kernel, 9.7 ms with
  Accelerate and 39.2 ms with `Portable`. A useful backend has to keep the values of a graph on the device.

**Equal errors.** Accelerate, MPS and both of our kernels reported the same largest error to the last digit, which looked like a fault in the
program. A test now compares bits with a plain loop of fused multiply-adds. Accelerate, MPS and the tiled kernel match it at 256 and 512.
`Portable` matches at 256 and differs at 512, because it adds blocks of 256.

**A naive kernel is not enough.** One GPU thread per element lost to one CPU thread at every size from 64 to 4096. With 32 by 32
tiles the same GPU was 11 times as fast at 4096. Apple's MPS was another 3.5 times as fast.

Apple M4, macOS 27.3.1, Blood 0.0.28, on battery, load averages 4.13, 2.67 and 2.81.
[Raw samples](../benchmarks/results/apple-m4-gpu.json).

## 55 everyday functions against NumPy

`benchmarks/survey.py` times 55 functions at 8 × 8, 128 × 128 and 1024 × 1024 in f32 and f64. On an Apple M4, 34 of them take more than twice NumPy's time
on one of the two larger sizes. The v0.6 goal is that none does without a documented reason.

- The largest gaps are in loops that read one value at a time through `flat`: `concatenate` (up to 31 times), `compare` (22) and `where` (17).
- `maximum` (21), `max` (26) and `abs` (19) handle one value at a time. NumPy uses SIMD for them.
- Sums and standard deviations (6 to 8) are compensated. NumPy's are not.
- At 8 × 8 most functions are close to NumPy or faster, because a NumPy call has a fixed cost.

### Against raw Blood

The picture in the README now shows how many times as fast v0.5.1 is as NumPy and as a plain Blood loop. `benchmarks/functions.blood` has the loops.
In f64 they take 2.0 to 2.4 times as long as Hematite. In f32, `sin` and `cos` take 1.5 times as long. In v0.5.0 `log`, `sin` and `cos` were slower than such a
loop, so a comparison with raw Blood belongs in the tests of speed for every kernel.

## 2026-12-31 · Plain loops for extremes, classes and conversions (#122)

`maximum`, `minimum`, `is_finite`, `is_nan` and `convert` pushed one value at a time, and most of them sent f32 through f64.
They now write to a filled buffer in plain loops over slices, and the compiler vectorizes those loops. There is no explicit SIMD.

- **Extremes** compare in the element type. Three comparisons choose the larger value, the bits shared by two equal values, or one fixed NaN.
  `max` and `min` of `std.simd` do not follow our rules: they return the second operand for a NaN or for two zeros.
- **Classes** have one loop for each test. In a shared loop the compiler computed both tests for every value, which took 1.7 times as long in f64.
- **`count_true`** counts in single bytes, at most 255 entries at a time.
- **Strided rows** find their start once for each row and not once for each value.

Median µs on n × n values, one thread:

| Call | n | Type | Before | After | NumPy 2.6.0 | After / NumPy |
|---|---:|---|---:|---:|---:|---:|
| `x.maximum(y)` | 128 | f32 | 26.2 | 2.6 | 1.3 | 2.07 |
| `x.maximum(y)` | 128 | f64 | 18.5 | 4.7 | 3.5 | 1.35 |
| `x.maximum(y)` | 1024 | f32 | 1492.0 | 141.3 | 104.2 | 1.36 |
| `x.maximum(y)` | 1024 | f64 | 1182.7 | 301.1 | 210.7 | 1.43 |
| `x.minimum(y)` | 128 | f32 | 22.3 | 2.6 | 1.3 | 2.07 |
| `x.minimum(y)` | 128 | f64 | 18.5 | 4.8 | 3.5 | 1.38 |
| `x.minimum(y)` | 1024 | f32 | 1336.2 | 146.1 | 103.8 | 1.41 |
| `x.minimum(y)` | 1024 | f64 | 1184.7 | 299.2 | 211.5 | 1.41 |
| `x.is_finite()` | 128 | f32 | 8.3 | 1.1 | 0.8 | 1.50 |
| `x.is_finite()` | 128 | f64 | 8.3 | 1.9 | 1.1 | 1.64 |
| `x.is_finite()` | 1024 | f32 | 522.4 | 56.6 | 43.2 | 1.31 |
| `x.is_finite()` | 1024 | f64 | 520.8 | 105.5 | 75.8 | 1.39 |
| `x.is_nan()` | 128 | f32 | 8.3 | 0.9 | 0.7 | 1.28 |
| `x.is_nan()` | 128 | f64 | 6.3 | 1.5 | 1.2 | 1.21 |
| `x.is_nan()` | 1024 | f32 | 520.8 | 48.3 | 43.2 | 1.12 |
| `x.is_nan()` | 1024 | f64 | 391.8 | 84.1 | 76.7 | 1.10 |
| `x.convert<T, f32>()` | 128 | f32 | 4.2 | 1.5 | 1.0 | 1.59 |
| `x.convert<T, f32>()` | 128 | f64 | 4.2 | 1.8 | 1.3 | 1.44 |
| `x.convert<T, f32>()` | 1024 | f32 | 256.0 | 95.4 | 56.2 | 1.70 |
| `x.convert<T, f32>()` | 1024 | f64 | 259.3 | 131.9 | 103.1 | 1.28 |
| `x.convert<T, f64>()` | 128 | f32 | 4.3 | 2.5 | 1.5 | 1.64 |
| `x.convert<T, f64>()` | 128 | f64 | 4.2 | 2.6 | 1.6 | 1.60 |
| `x.convert<T, f64>()` | 1024 | f32 | 250.5 | 166.4 | 114.1 | 1.46 |
| `x.convert<T, f64>()` | 1024 | f64 | 258.4 | 192.5 | 116.0 | 1.66 |
| `mask.count_true()` | 128 | bool | 0.8 | 0.4 | 0.5 | 0.82 |
| `mask.count_true()` | 1024 | bool | 46.2 | 21.3 | 24.6 | 0.87 |

`maximum` and `minimum` in f32 at 128 × 128 are at the limit of the target. Four runs of the final loops gave 1.94 to 2.07 times NumPy's time.
Filling the output takes about 0.5 of the 2.6 µs. A row that broadcasts takes 2.1 times NumPy's time there, and 1.8 times at 1024 × 1024.

Transposed inputs still read one value at a time. `is_finite` and `convert` of a transposed matrix take about half as long as before,
but 9 to 25 times as long as NumPy, which keeps the transposed order in its result.

### What did not work

- **The standard `maximum` and `minimum` in the loop.** They test for NaN first, with one more comparison. In f32 at 128 × 128 they took 2.7 to 2.9 times
  NumPy's time.
- **Two comparisons and masks on the bits.** `maximum` did not change and `minimum` in f32 took about 20% longer.
- **Explicit SIMD lanes.** With the same choices they were not faster than the plain loops, and `maximum` was slower.
- **`Vec.from_fn` instead of filling first.** It pushes, so the loop is not vectorized. It took 3 to 8 times as long.
- **Counting with a checked `u8` addition.** The overflow check stops vectorization. It took 6 to 7 times as long as the old loop. `wrapping_add` does not have the check.

### Tests

A generated test compares every length from 1 to 33 with one value at a time, in f32 and f64. It uses NaNs with several payloads, infinities, both zeros,
offsets, reversed, transposed and stepped inputs, and rows, columns and single values that broadcast. Another test counts entries around multiples of 255.
A temporary program also printed hashes of the results for signaling NaNs and random bits. The old and the new code printed the same, in debug and release builds.

These 14 faults made a test fail: a wrong sign of zero in `maximum` and in `minimum`, a missing NaN in each, a wrong start of a row, a missing last value
in a dense and in a broadcast row, a repeated operand in a strided row, infinity or only -infinity counted as finite, the first row used for every row in
a class and in a conversion, f64 converted through f32, and blocks of 256 entries.

Apple M4, Blood 0.0.28, load averages 2.4 before and 4.9 after.

## Library files in `src`

The library files moved from the root to `src`, with `src: "src"` in `package.blood`. GitHub lists 25 entries above the README instead of 79.
The names, the namespace and the install command stay the same. Older sections of this log name files without the folder.

## Whole array sums in lanes

Issue #129. In v0.5.1 each compensated addition waited for the one before it. `sum()`, `reduce(.Sum)` and `reduce(.Mean)` now add value i to
lane i mod 16, where i is the logical position. Reductions along an axis, `cumsum`, pools and statistics still add in order.

- **f64.** Each lane keeps its total and its lost digits. The error of an addition comes from six operations without a comparison. It is the same
  number as Neumaier's, because both are exact. The lanes are joined in pairs, also with compensation.
- **f32.** The lanes add in f64 without compensation. Only the joining is compensated.
- **Overflow.** Two lanes can overflow to opposite infinities where the sum in order is finite. So if the f64 result is not finite, the values are
  added again in order. A sum is therefore never infinite or NaN where v0.5.1 gave a finite one. The reverse can happen: the result can be finite
  where v0.5.1 overflowed. An f32 total cannot overflow in f64.
- **Few values.** With fewer than 64 values the sum stays in order, with the bits of v0.5.1. This depends on the number of values only, so every layout does the same.
- **Callers.** `Graph.sum` and `Graph.reduce` use the new sum. The slope of a whole maximum counts its ties with it, and that count is exact.
  No other library function adds a whole array.

### Times

Median time in ns per call, 15 samples, `benchmarks/totals.blood` built against both versions. A second pair of runs gave the same ratios within 0.05 from 6 × 6 to 128 × 128.

| Values | Type | v0.5.1 | New | Transposed, v0.5.1 | Transposed, new |
|---|---|---:|---:|---:|---:|
| 1 × 1 | f32 | 2.5 | 3.5 | 2.9 | 3.6 |
| 1 × 1 | f64 | 2.4 | 2.9 | 2.4 | 2.9 |
| 4 × 4 | f32 | 11.3 | 12.2 | 15.0 | 14.2 |
| 4 × 4 | f64 | 11.0 | 11.3 | 14.5 | 13.9 |
| 8 × 8 | f32 | 44.4 | 13.8 | 51.0 | 51.7 |
| 8 × 8 | f64 | 39.8 | 21.0 | 50.4 | 54.5 |
| 128 × 128 | f32 | 11,302 | 926 | 11,969 | 8,065 |
| 128 × 128 | f64 | 10,799 | 3,470 | 11,695 | 9,475 |
| 1024 × 1024 | f32 | 721,500 | 63,594 | 868,750 | 793,959 |
| 1024 × 1024 | f64 | 704,760 | 230,771 | 982,427 | 835,136 |

A sum of up to 16 values takes up to 1 ns longer, and a transposed 8 × 8 sum in f64 about 4 ns longer. NumPy 2.6.0 took 109 µs in f32 and 119 µs in f64
for 1024 × 1024 values, and 1.8 and 2.1 µs for 128 × 128. So f64 takes 1.6 to 1.9 times NumPy's time, with compensation. Apple M4, Blood 0.0.28,
load averages 2.4 to 2.8. `pull_request.py` against v0.5.1 found no workload that got slower.

An array with a NaN or an infinity is read twice. With one NaN in 1024 × 1024 values, f64 took 883 µs instead of 651 and f32 745 instead of 672.
Transposed, f64 took 1,829 µs instead of 977 and f32 1,621 instead of 799. The load average was 4.4 during these four.

### Accuracy

A temporary program compared both versions with `math.fsum` on 1,281 arrays of each type, with 64 to 1,048,576 values.

- Normal, positive, equal and widely spread values, and f64 pairs that cancel to 1e-12 of their absolute sum: all results were correctly rounded in both versions.
- f64 pairs spread over 30 powers of ten, where the absolute sum is 1e17 to 1e22 times the result: both versions have errors. The largest was
  1.4e8 units in the last place before and 1.6e7 now. With 64 values it was 1.8e3 before and 9.9e3 now.
- **f32 is less accurate if the values cancel almost completely.** Up to an absolute sum of about 1e7 times the result nothing changed. With 64 values, 3 of 60 results
  were off by one unit at 2e8. At 5e9 with 1,000 values, 41 of 60 were off, by up to 59 units. v0.5.1 rounded these correctly. At 1e17 and more an f32 result
  can have no correct digit, where v0.5.1 was wrong in 11 of 183 cases. [The API](API.md#reductions) gives the limit and the way around it.

### What did not work

- **Copying strided values to a block of 64 first.** The small stores and wide loads made 128 × 128 transposed sums slower than in order.
- **Passing every short row to the row loop.** Copying the lanes in and out for each row made a transposed 8 × 8 sum take 1.5 times as long.
- **Lanes from 16 or 32 values.** Joining them costs more than it saves: a transposed 4 × 4 sum took 2.2 times as long, and 6 × 6 1.4 times.
- **`logical_row` for matrices.** With a second caller, a transposed 4 × 4 sum took 1.25 times as long. A matrix now finds its rows without divisions.

### Tests

A generated test compares six layouts with a scalar copy of the lanes, bit for bit, in f32 and f64, and checks the documented error with an exact sum.
Others cover every length from 1 to 99, NaN and infinities at every position, zeros and overflows. `validation/compare.py` compares more cancelling matrices with `math.fsum`,
and `validation/single.py` compares whole f32 sums and means with exact fractions.

These 16 faults made a test fail: a limit of 65 instead of 64 values, no second sum after an overflow, old values left in the tail, no error from joining the
first pairs, no compensation in f64, compensation in f32, a wrong start of every second row, rows of rank three read as a matrix, a repeated value in a strided row,
the wrong lane for a value across rows, in a short row, in the tail and after a row that starts between lanes, a repeated block, dropped corrections and a wrong count in the mean.
At first five of them passed, because compensation hides which lane a value went to. Values that cancel to 1e-17 or less show it.

## f32 math in f32, and SIMD `pow`, `log1p` and `tan`

`exp`, `log`, `sin` and `cos` now compute f32 arrays in eight f32 lanes. `pow`, `log1p` and `tan` compute in four f64 lanes for both types.
One loop, `curve_dense`, serves all f64 kernels, and `single_dense` serves the f32 ones. A kernel says which lanes are in its range. A second pass gives the
other values to Blood's scalar function in f64. A tail fills its unused lanes with 1 and a strided view is copied first, so each value has one result.

- **f32 lanes.** The steps are those of the f64 kernels with shorter series. `exp` and `cos` add the rounding error of 1 + r and 1 - r²/2 last.
  The middle part of π/2 has 11 bits, so n times it is exact up to 8192 radians.
- **`log1p`.** u = 1 + x and its rounding error c are exact together. The result is log(u) + c/u, with c/u added before the last rounding.
- **`tan`.** Sine and cosine each come with their rounding error. The quotient is corrected once with both.
- **`pow`.** log(x) comes from s = (m - 1) / (m + 1) as a sum of two numbers with about 64 correct bits. The low part of y log(x) goes into the exponential.
  A negative x uses its absolute value, and the sign depends on whether the exponent is odd.
- **f32 `pow`, `log1p` and `tan`.** Shorter series in f64, then one rounding.

To reproduce the coefficients, use mpmath 1.4.1 at 60 digits or more and round `chebyfit` to the lane type. The functions and intervals are:

| Kernel | Function | Interval | Terms |
|---|---|---|---:|
| `exp`, short and f32 | (expm1(r) - r) / r² | [-0.347, 0.347] | 6 |
| `log`, f32 | (log1p(r) - r + r²/2) / r³ | [-0.3125, 0.375] | 9 |
| `log`, short | (atanh(s)/s - 1) / z, z = s² | [0, (0.3125/1.6875)²] | 5 |
| `pow` | ((atanh(s)/s - 1) / z - 1/3) / z | [0, 1.001 (0.3125/1.6875)²] | 8 |
| sine, short and f32 | (sin(r)/r - 1) / z, z = r² | [0, 0.618] | 4 |
| cosine, short and f32 | (cos(r) - 1 + z/2) / z² | [0, 0.618] | 4 and 3 |

### Error

The f32 results come from every f32 value, compared with Blood's f64 functions: `make check-curves CURVES_COUNT=300000 CURVES_STRIDE=1`. The exponents of
`pow` were 3, 0.7 and -1.3. The f64 results come from 300,000 samples each, compared with Decimal. They are measurements, not a proof. The kernels of `exp`, `log`, `sin` and `cos` in f64 did not change.

| Function | f32, worst ulp | f64, worst ulp |
|---|---:|---:|
| `exp` | 0.620 | unchanged |
| `log` | 0.700 | unchanged |
| `sin` | 0.758 | unchanged |
| `cos` | 0.759 | unchanged |
| `log1p` | 0.500 | 0.668 |
| `tan` | 0.500 | 0.855 |
| `pow` | 0.503 | 0.801 |

**f32 `exp`, `log`, `sin` and `cos` are less accurate than in v0.5.1**, which computed in f64 and had at most 0.500 ulp. The documented limit was and is one ulp.

### Times

Median µs per call, 14 samples, with the jobs and inputs of `benchmarks/survey.py`. Apple M4, Blood 0.0.28, NumPy 2.6.0, load averages 5.5 to 7.9, so other
programs were running.

| Function | Side | Type | v0.5.1 | New | NumPy | New / NumPy |
|---|---:|---|---:|---:|---:|---:|
| `exp` | 8 | f32 | 0.194 | 0.204 | 0.211 | 0.96 |
| `exp` | 8 | f64 | 0.191 | 0.195 | 0.274 | 0.71 |
| `exp` | 1024 | f32 | 1,029.844 | 428.161 | 1,305.896 | 0.33 |
| `exp` | 1024 | f64 | 945.958 | 943.578 | 2,266.292 | 0.42 |
| `log` | 8 | f32 | 0.236 | 0.179 | 0.230 | 0.78 |
| `log` | 8 | f64 | 0.239 | 0.245 | 0.249 | 0.98 |
| `log` | 1024 | f32 | 1,706.615 | 601.115 | 1,565.750 | 0.38 |
| `log` | 1024 | f64 | 1,711.854 | 1,763.594 | 2,068.083 | 0.85 |
| `sin` | 8 | f32 | 0.239 | 0.179 | 0.217 | 0.82 |
| `sin` | 8 | f64 | 0.233 | 0.244 | 0.281 | 0.87 |
| `sin` | 1024 | f32 | 1,759.281 | 739.526 | 1,371.729 | 0.54 |
| `sin` | 1024 | f64 | 1,662.938 | 1,741.156 | 2,626.792 | 0.66 |
| `cos` | 8 | f32 | 0.239 | 0.179 | 0.220 | 0.82 |
| `cos` | 8 | f64 | 0.234 | 0.242 | 0.275 | 0.88 |
| `cos` | 1024 | f32 | 1,769.229 | 738.438 | 1,372.719 | 0.54 |
| `cos` | 1024 | f64 | 1,662.146 | 1,697.865 | 2,604.124 | 0.65 |
| `log1p` | 8 | f32 | 0.457 | 0.215 | 0.247 | 0.87 |
| `log1p` | 8 | f64 | 0.453 | 0.280 | 0.298 | 0.94 |
| `log1p` | 1024 | f32 | 5,420.791 | 1,379.521 | 1,832.135 | 0.75 |
| `log1p` | 1024 | f64 | 5,307.667 | 2,328.833 | 2,794.416 | 0.83 |
| `pow 3` | 8 | f32 | 0.741 | 0.275 | 0.431 | 0.64 |
| `pow 3` | 8 | f64 | 0.711 | 0.462 | 0.522 | 0.89 |
| `pow 3` | 1024 | f32 | 9,895.562 | 2,277.646 | 2,399.833 | 0.95 |
| `pow 3` | 1024 | f64 | 9,476.479 | 5,242.750 | 4,854.208 | 1.08 |
| `pow 0.7` | 8 | f32 | 0.738 | 0.274 | 0.434 | 0.63 |
| `pow 0.7` | 8 | f64 | 0.711 | 0.461 | 0.519 | 0.89 |
| `pow 0.7` | 1024 | f32 | 9,902.021 | 2,281.688 | 2,403.500 | 0.95 |
| `pow 0.7` | 1024 | f64 | 9,478.375 | 5,240.000 | 4,853.188 | 1.08 |
| `tan` | 8 | f32 | 0.756 | 0.224 | 0.265 | 0.85 |
| `tan` | 8 | f64 | 0.741 | 0.319 | 0.318 | 1.00 |
| `tan` | 1024 | f32 | 10,348.875 | 1,451.750 | 2,317.854 | 0.63 |
| `tan` | 1024 | f64 | 10,196.292 | 2,967.875 | 3,033.938 | 0.98 |

`log` and `sin` in f64 take 3 to 5% longer than in v0.5.1 with 1024 × 1024 values. `pow` in f64 still takes 8% longer than NumPy there.
The 8 × 8 f32 `exp` looks slower here, but three more alternating pairs of runs gave 0.16 µs, and 0.19 or more for v0.5.1.
`benchmarks/pull_request.py` against v0.5.1 found no slower workload: the ratios were 0.33 to 1.03.
`pow(2.0)` uses the same kernel. Issue #40 makes it a multiplication.

### What did not work

- **f32 through f64 with short series.** The error was at most 0.503 ulp, but `exp`, `sin`, `cos` and `log` took 0.71, 1.14, 1.04 and 0.90 ms for 1024 × 1024 values.
  The f32 lanes took 0.46, 0.71, 0.67 and 0.59 ms in the same program.
- **f32 `exp` without the last correction.** It took 0.28 ms, but its error reached 0.988 ulp. That is too close to the limit.
- **Marking values for the scalar function with NaN in the result.** The extra selects and the comparison cost up to 6% in f64 `log` and `sin`.
- **A `pow` that left the low part of n ln(2) in the small term.** Its square is not small for large exponents. The error reached 626 ulp.
- **`pow` with one part for z P(z).** The error reached 0.992 ulp. Adding it to 1/3 in two parts gave 0.801.
- **One Horner chain in `pow`.** Odd and even terms apart took 4% less time.

### Tests

A generated test compares every function in six layouts with one value at a time, bit for bit, and with Blood's scalar function within one step. Another moves 40 edge values
through every lane. Fixed bits check that ARM and x86 agree. `make check-curves` runs in CI with fewer values.

These 27 faults made a test fail: in `pow`, a missing low part of 1/3, half of a correction, a lost remainder, the wrong sign for odd exponents, no factor on the
low part and a range up to 720. In the others, no correction in `log1p` (both types), a lost sign of zero (`log1p` and `tan`), values below -1, wrong quadrants (three),
no error of the cosine, a wrong shift, a lost remainder in f32 `log`, ranges that are too wide (two), a missing low part of ln(2) or π/2, wrong tails (three),
scalar results from the wrong value (two), a lost mark for unusual lanes and a wrong coefficient. At first three passed. Fixed bits for large exponents and inputs near 88 now catch them.

## Whole variances in lanes, and new results written once

`variance()` and `stddev()` over a whole array read the values three times in order and divided every value twice. From 64 values on they now use
the lanes of `sum()`. Statistics along an axis and covariances are unchanged.

- **Two passes.** The first is the lane sum. It gives the mean as two f64 numbers, because one f64 is too coarse for values such as
  2^53 and 2^53 + 2. The second adds the squared distances from that mean. f64 lanes are compensated in both passes.
- **Range.** The squares are not scaled. If their sum is not finite, or below 1e-280, the values go through the old route, which scales them first.
  So a standard deviation is still finite when the variance overflows, and NaN and infinities still give NaN.
- **Equal values.** If every squared distance is zero and the mean is above 1e-100 in size, all values are the same and the variance is zero.
  Smaller means take the old route, because there a square can also be zero by underflow.
- **Fewer than 64 values** keep the bits of v0.5.1.

`scale`, `shift` and other arithmetic between dense values and one number wrote zeros to the result, and then the values. Now they copy 1024 values at a time
and update each block while it is in the cache. Two dense arrays of the same shape do this with up to 1024 values. The bits did not change.

### Times

Median time in µs per call on an Apple M4 with Blood 0.0.28, one thread: the smaller median of two runs with 11 samples each for both versions, and the median of 11 samples for NumPy 2.6.0.
The times include making the views. The load average was 5.8 to 9.3 from earlier work, but nothing else used a processor at that time.

| Function | n × n | Type | v0.5.1 | New | NumPy |
|---|---:|---|---:|---:|---:|
| `stddev` | 8 | f32 | 0.236 | 0.086 | 4.511 |
| `stddev` | 8 | f64 | 0.228 | 0.105 | 3.539 |
| `stddev` | 1024 | f32 | 3,050 | 227 | 355 |
| `stddev` | 1024 | f64 | 2,890 | 562 | 499 |
| `stddev`, transposed | 1024 | f32 | 7,785 | 1,609 | 353 |
| `stddev`, transposed | 1024 | f64 | 7,924 | 1,723 | 500 |
| `scale` | 8 | f32 | 0.138 | 0.086 | 0.323 |
| `scale` | 8 | f64 | 0.159 | 0.095 | 0.265 |
| `scale` | 1024 | f32 | 190 | 135 | 70 |
| `scale` | 1024 | f64 | 381 | 247 | 139 |
| `add` | 8 | f32 | 0.103 | 0.099 | 0.169 |
| `add` | 8 | f64 | 0.115 | 0.104 | 0.178 |

`variance` takes the time of `stddev`. `scale` still takes 1.8 to 1.9 times NumPy's time for large arrays: copying alone takes about 115 of the 247 µs.
`is_finite` and `convert` were already faster on `main` than in v0.5.1, and did not change here: `is_finite` takes 55 µs in f32 and 105 in f64 for 1024 × 1024 values, 1.3 and 1.4 times NumPy's time.

### Accuracy

A temporary program compared both versions with exact fractions, on 1,086 arrays of each type with 64 to 1,000,001 values: normal, spread over
30 powers of ten, beside offsets up to 1e8, a spread of a few last digits, an outlier in front, one value that differs and all values equal.

- **f64.** The largest error of a variance was 2.47 units in the last place, and 2.34 before. For a standard deviation it was 1.46, and 1.95 before.
- **f32.** Every result was correctly rounded, before and now.
- Equal values gave exactly zero.

### What did not work

- **Copying and updating blocks for two large arrays.** `add` took 1.09 to 1.25 times as long from 128 × 128 values on, so these still fill the result first.
- **A block of repeated values for `scale`.** It takes the shorter loop for two dense rows, but was no faster, and 8 × 8 took 10% longer.
- **Broadcasting without expanded strides.** It saves two allocations for each call, but finding each row took longer: adding a row to 128 × 128 values took 1.23 to 1.36 times as long.
- **Skipping the shape checks for equal shapes.** It saved about 4% on 8 × 8. The path for small arrays skips them too and saves more.
- **A limit on the spread beside the mean.** It sent values that differ in the last digits to the old route. No test or measurement needed it.

### Where the time of a small call goes

An 8 × 8 `x.view().add(y.view())` makes six allocations: the shape and the strides of both views, and the shape and the values of the result. Two views alone take
about 48 ns of 109. Removing those needs views that store a few axes without an allocation, which changes `Layout` for every file. We left that out.

### Tests

The generated test for sums now also compares the squares with scalar lanes, bit for bit, and variances and deviations between six layouts. New tests cover exact variances beside 2^53,
equal values, overflow, underflow and a NaN or infinity at every position. Results in blocks are compared with one row at the ends of blocks.
`validation/compare.py --science` has larger arrays beside 1e16, and `validation/single.py` whole variances and deviations.

Of 15 faults in the lanes and the statistics that could change a result, the tests first missed three: a limit of 65 values, no check for overflow, and the limit on the spread, which
was not needed. The other two now fail. Six more faults were in the blocks. Five made a test fail, and one showed an offset that was never used, and the offset is gone.

## Results written once, straight from the input

`scale` and `shift` copied each block of the input to the result and then updated it. `convert` and arithmetic between two large arrays wrote zeros first.
Now these loops compute 16 values in a small local array and append that array to the result with `copy_from_slice`. The count is fixed, so the compiler
replaces the copy with plain vector stores. Blood 0.0.28 has no safe way to get an unfilled buffer of floats, and this needs none.

- **Where it applies.** One number beside a dense array, and two dense arrays of the same shape and any size. Broadcasting, strided input and `apply_into` keep their loops.
- **Conversion to the same type** is now a copy.
- **Bits.** They did not change in release builds. In debug builds, f32 to f32 used to turn a signaling NaN into a quiet one. Release builds
  already kept it, because the compiler removes the way through f64. Now both keep it.

### Times

Median time per call on an Apple M4 with Blood 0.0.28 and one thread: 28 samples in four alternating runs of `main`, this change and NumPy 2.6.0.
The program is the one of `benchmarks/survey.py` with fewer functions. `sub`, `mul` and `div` take the time of `add` within 8%.

| Function | Type | 8 × 8, ns: before | New | NumPy | 1024 × 1024, µs: before | New | NumPy |
|---|---|---:|---:|---:|---:|---:|---:|
| `scale` | f32 | 141 | 137 | 309 | 134 | 70 | 70 |
| `scale` | f64 | 151 | 138 | 247 | 250 | 139 | 138 |
| `shift` | f32 | 140 | 137 | 306 | 132 | 69 | 69 |
| `shift` | f64 | 145 | 138 | 246 | 242 | 136 | 136 |
| `convert`, f32 to f64 | | 139 | 131 | 153 | 136 | 103 | 113 |
| `convert`, f64 to f32 | | 138 | 132 | 158 | 123 | 105 | 104 |
| `add` | f32 | 134 | 131 | 156 | 127 | 104 | 105 |
| `add` | f64 | 140 | 130 | 155 | 279 | 216 | 217 |

At 128 × 128 the new loops take 0.40 to 0.83 of the time before. Adding a row was not changed, and its time stayed within 9%.

### What did not work

These are times for multiplying 1024 × 1024 f64 values by a number, in a separate program. The old blocks took 231 µs there and the new loop 124. Copying the input alone took 125.

- **`push` for each value.** 260 µs. The compiler does not use vectors for it.
- **A local array of 256 values.** 234 µs. The values go through memory twice.
- **Four values at a time.** 131 µs, and 16 ns for 64 values against 11.
- **The new loop for f64 to f64.** 261 µs against 181 before. That is why the same type is a copy.

### Tests

The generated test for new results now covers every length from 0 to 49 and three longer ones, with an offset. It has NaN, infinities, both zeros and very large and small values on both sides,
and compares with one row and with one value at a time, bit for bit. A new test fixes the bits of signaling NaNs in all four conversions. Eight faults
in the new code, such as swapped operands, a wrong block of the second array and a wrong value in the tail, all made a test fail.

## Views of up to four axes without an allocation

A view kept its shape and its strides in two Vecs, so every `view()`, `slice`, `select`, `transpose`, `permute` and `broadcast_to` allocated twice.
Now `Axes` in `src/axes.blood` stores up to four numbers in place. With more axes, all of them are in a Vec, as before.
Shapes and strides that work inside a call, such as those of a broadcast, are stored in the same way. No public name, error or result changed.

- **Allocations.** Making and changing a view of up to four axes allocates nothing. An 8 × 8 `x.view().add(y.view())` makes two allocations instead of
  six: the shape and the values of the result.
- **Four axes** cover a batch of images. A larger limit makes every view larger to copy.
- **The shape of a tensor** is still a Vec. Storing it in place would save one more allocation for each result, but it changes every place that makes a tensor.

### Times

Nanoseconds per call in f64 on an Apple M4 with Blood 0.0.28 and one thread. For Hematite it is the smallest of 31 samples in each of four runs, and the
two versions took turns. For NumPy 2.6.0 it is the smallest of 15 samples, and includes the call of a Python function. The load average was 4.9.
Rows from `add` to `scale` and from `sum` on include making the views.

| Function | n × n | Before | New | NumPy |
|---|---:|---:|---:|---:|
| `add` | 8 | 74.9 | 49.1 | 149.8 |
| `add`, one row | 8 | 148.2 | 98.2 | 405.8 |
| `scale` | 8 | 63.9 | 50.6 | 237.6 |
| `view` | 8 | 19.8 | 4.2 | |
| `slice` | 8 | 24.5 | 7.4 | 53.7 |
| `transpose` | 8 | 25.0 | 8.6 | 47.3 |
| `select` | 8 | 26.2 | 13.3 | 51.7 |
| `sum` | 8 | 36.6 | 25.8 | 181.7 |
| `matmul` | 8 | 157.8 | 132.5 | 417.8 |
| `add` | 128 | 3,469 | 3,451 | 2,712 |
| `matmul` | 128 | 12,306 | 12,327 | 11,925 |
| `add` | 1024 | 276,318 | 274,854 | 209,432 |
| `sum` | 1024 | 227,125 | 227,083 | 118,906 |

### A slower benchmark from the place of the code

`benchmarks/pull_request.py` reported 30 of 32 workloads within 3%, and `row` 1.23 times as slow for 128 × 128 values and 1.18 times for 1024 × 1024. This workload adds
one row to every row of a matrix, into an existing result. The instructions of its inner loop, `row_f64`, are the same before and after. Only their address changed, and the loop now
crosses a 4 KB boundary. We added unused code to the benchmark program to move the loop, and changed nothing in the library:

| Library | Loop crosses a 4 KB boundary | `row`, 1024 × 1024, µs |
|---|---|---:|
| before, three places | no | 171 to 172 |
| new, one place | no | 172 |
| new, two places | yes | 204 |

So the new storage does not cost this time, but a program can gain or lose it with any change of its code. Storing the strides in a Vec again did not help either.

### What did not work

- **Filling the places in a loop.** The first version started with zeros and set one axis after the other. It made the same two allocations, but 8 × 8 `add`
  gained only 15%. It ran a quarter fewer instructions in almost the same number of cycles. Reading the four places one by one, and computing
  the strides in a constant number of rounds, took 1,240 instructions instead of 1,426, and 24% fewer cycles than before the change.

### Tests

A generated test makes a view of rank 0 to 6 and shows the same values with five or six more axes of size one, which always takes the Vec. It then applies the
same eight random operations to both, and compares shapes, strides, values, sums and results of `add` after each one. Other tests move a view over the limit
and back at every axis, check errors at ranks 2 to 6, and allow no allocation for views of up to four axes. All 17 faults we planted made a test fail.

## Normal draws four at a time, and copies in blocks

`Tensor.normal` called `rng.normal()` for each value. That function draws pairs of uniform numbers until one lies in the unit circle, then computes
one logarithm, one division and one square root. Now `src/normal.blood` first collects 64 accepted pairs, and then does this math for four values at a time.

- **The bits are the same.** The logarithm repeats the steps of `std.f64.ln` in Blood 0.0.28, in the same order and without fused operations. This was
  possible because the input is always between 2^-104 and 1, so there are no special cases. The values of 30 million draws were identical.
- **The generator** draws one pair at a time and stops after the last accepted one, so it ends in the same state.
- **`he_normal`** uses the same code with its factor.
- **A new Blood version** could change `std.f64.ln`. Then `Tensor.normal` keeps its old values, and the test that compares it with `rng.normal()` fails.

`to_tensor` read a view one value at a time. Now a row with step 1 is copied as one block. Other rows of at least 16 values are gathered in a
local array of 16, which is appended as in "Results written once". Step 2 has its own loop, because the compiler can use vectors when it knows the step.
A view whose last axis has size one is copied as one long row. `take` copies what one position holds as one block if it is dense and has at least 12 values,
also when it has several axes.

### Times

Median µs per call on an Apple M4 with Blood 0.0.28 and one thread. Hematite: 28 samples in four alternating runs of both versions. NumPy 2.6.0: seven samples.
The program is the one of `benchmarks/survey.py` with fewer functions and three more copies. The load average was 3.0.

| Function | Type | 128 × 128: before | New | NumPy | 1024 × 1024: before | New | NumPy |
|---|---|---:|---:|---:|---:|---:|---:|
| `normal` | f32 | 184.5 | 72.2 | 39.5 | 11,773 | 4,604 | 2,605 |
| `normal` | f64 | 182.5 | 72.1 | 59.7 | 11,606 | 4,600 | 3,795 |
| `take` of rows | f32 | 5.2 | 1.1 | 2.1 | 280 | 61 | 92 |
| `take` of rows | f64 | 5.3 | 1.7 | 4.2 | 295 | 127 | 185 |
| copy every second column | f32 | 5.6 | 1.6 | 2.3 | 343 | 74 | 133 |
| copy every second column | f64 | 5.6 | 2.0 | 2.4 | 342 | 112 | 134 |
| copy transposed | f32 | 11.7 | 7.2 | 5.3 | 859 | 831 | 830 |
| copy transposed | f64 | 11.6 | 8.0 | 6.2 | 1,075 | 913 | 873 |
| copy reversed rows | f32 | 11.8 | 7.2 | 5.3 | 675 | 439 | 276 |
| copy reversed rows | f64 | 11.6 | 7.2 | 5.4 | 687 | 452 | 278 |
| copy all but the first column | f32 | 11.7 | 1.3 | 1.7 | 672 | 86 | 85 |
| copy all but the first column | f64 | 11.3 | 2.8 | 3.0 | 684 | 184 | 156 |

For 8 × 8 values `normal` takes 0.34 µs instead of 0.77 in f32. The other rows there stayed within 6% or got faster.

### What did not work

- **Blocks for short rows.** The first version used them for every dense row. For 1,000 rows of three f32 values, `take` then took 3.2 µs instead of 2.1.
  Short rows now keep the loop over single values.

### Tests

Generated tests copy views of rank 0 to 6, and take positions along every axis. The views have random orders of axes, offsets, steps from -5 to 3, sizes of zero and one
and an axis of up to 109 values. One value in eight is a NaN with a random payload. Every result is compared bit for bit with one value read at a time. Another test
compares `normal` and `he_normal` with the standard stream at every length from 0 to 130 and at 5,000, with the state of the generator. We planted 12 faults, and 11 made a
test fail. The other one moved the limit between two ranges of the logarithm by one unit in the last place, which random draws almost never reach.

## Sixteen columns at a time, and positions of extremes in blocks

`reduce_axis(0, op)` with `.Sum` or `.Mean`, `variance_axis(0)` and `stddev_axis(0)` handled four columns at a time. From 16 columns on they now take 16.
`argmin`, `argmax` and their axis versions compared one value after the other. Dense groups of at least 64 values now use SIMD. **No result changed.**

- **f64 columns** keep their order and their compensation. The error of an addition comes from six operations without a comparison, as in whole sums.
  An infinite or NaN total is the result in any case. If only the correction is not finite, the 16 columns run again four at a time.
- **f32 sums** first add in f64 without compensation, together with the largest absolute value of each column. For n values of at most size a, twice the error of
  that sum is below n² × 2^-52 × a. If the sum minus this bound and the sum plus it round to the same f32, the compensated sum rounds to it as well. Otherwise
  the 16 columns are added again with compensation.
- **f32 variances** use the same idea with one pass over the values: the sum of the distances d from the first row, and the sum of d². The bound is
  4(n + 8) × 2^-52 × the sum of d², which also covers the rounding errors of the old steps.
- **f64 variances** keep the three passes and the scaling of the old code.
- **Positions.** A block of 512 values gives its best value and says if it has a NaN. The first block that improves the best value is searched again at the end.
  A NaN ends the search in its block. So ties, zeros of both signs and NaN follow the old rules.
- **Not changed:** groups along another axis, fewer than 16 columns, reversed columns, and positions in values that are not next to each other.

### Times

Median µs of 7 samples on n × n values, on an Apple M4 with Blood 0.0.28 and one thread, against NumPy 2.6.0:

| Call | n | Type | Before | New | NumPy | New / NumPy |
|---|---:|---|---:|---:|---:|---:|
| `reduce_axis(0, .Sum)` | 128 | f32 | 6.3 | 2.1 | 2.3 | 0.89 |
| `reduce_axis(0, .Sum)` | 128 | f64 | 5.8 | 3.7 | 3.3 | 1.11 |
| `reduce_axis(0, .Sum)` | 1024 | f32 | 404 | 116 | 68 | 1.69 |
| `reduce_axis(0, .Sum)` | 1024 | f64 | 451 | 231 | 134 | 1.72 |
| `reduce_axis(0, .Mean)` | 1024 | f32 | 403 | 116 | 70 | 1.65 |
| `reduce_axis(0, .Mean)` | 1024 | f64 | 451 | 232 | 136 | 1.71 |
| `stddev_axis(0)` | 128 | f32 | 22.0 | 2.5 | 11.9 | 0.21 |
| `stddev_axis(0)` | 128 | f64 | 20.8 | 14.1 | 16.0 | 0.88 |
| `stddev_axis(0)` | 1024 | f32 | 1,424 | 134 | 276 | 0.48 |
| `stddev_axis(0)` | 1024 | f64 | 1,542 | 937 | 575 | 1.63 |
| `argmax()` | 1024 | f32 | 1,057 | 113 | 359 | 0.31 |
| `argmax()` | 1024 | f64 | 1,056 | 153 | 587 | 0.26 |
| `argmax_axis(1)` | 128 | f32 | 15.3 | 7.6 | 5.4 | 1.42 |
| `argmax_axis(1)` | 1024 | f32 | 1,046 | 265 | 345 | 0.77 |
| `argmax_axis(1)` | 1024 | f64 | 1,044 | 239 | 560 | 0.43 |

The old f64 column sum varied between 361 and 451 µs from run to run.
`argmax_axis(0)` still takes about 1,050 µs, 0.7 to 0.9 times NumPy's time.
f32 columns whose sums cancel are added twice. With 1024 × 1024 such values a sum takes 374 µs instead of 396. A NaN in every column costs nothing extra.

### What did not work

- **Four columns at a time again after a failed group of 16.** Sums with a NaN in every column took up to 1.6 times as long as before. A total that is
  not finite needs no second try, and f32 columns now use the compensated sums of 16 columns.
- **Keeping the scaled f64 values** for the third pass saved the second division: 817 µs instead of 970. But it needs 16 more columns of f64 memory, which
  for a tall matrix is as large as the matrix. We divide twice.
- **Flags for NaN in a vector of bools** took 280 µs for `argmax()` in f32, more than f64. Now a lane keeps the NaN it met.

### Tests

Generated tests compare 0 to 36 columns with the scalar loops, bit for bit, in both types: padding, offsets, reversed rows and columns, values that cancel,
NaN, infinities, zeros of both signs, overflow and subnormal values. Whole numbers whose f32 variance is exactly between two results test the bound for variances.
Positions are compared with the scalar loop for lengths around the blocks, with one extreme or NaN at every place, and with many ties.
8,192 seeds passed. We planted seven faults. Six made a test fail. The seventh only changed which path runs, so no result can show it.

## Reductions on several threads (#140)

A program copies [reductions.blood](../examples/reductions.blood) and calls `reduce(v, op, threads)` or `reduce_axis(v, axis, op, threads)`.
Hematite still starts no thread and needs no capability. **No existing result changed.**

### Decisions

- **A file to copy, as for products.** Code in the package that starts threads would need the `.Scheduler` capability.
- **Along an axis, nothing new in the library.** The file cuts the longest other axis into views and joins the results with `concatenate`. Groups do not depend on each
  other, so the bits are those of `reduce_axis`. A cut is a multiple of 16, because columns are added 16 at a time.
- **Over all values, three small functions.** `v.sum()` of a part is already rounded. Its correction is lost, and in f32 most of its digits. So a program cannot join parts well by itself.
  `reduce_block` returns the total and the correction of one block, and `reduce_blocks` joins them.
- **Not the bits of `sum()`.** `sum()` adds value i in lane i % 16 from the first value to the last. Blocks change the order of these additions, so the last digit can differ.
  The other way is one thread for some of the lanes. It would give the bits of `sum()`, but every thread would read the whole array. We did not build it.
- **Blocks of 32,768 values, for any number of threads.** The limits depend only on the logical position. An array of one block has the bits of `reduce`.
- **Overflow and NaN.** If the joined sum is not finite, all values are added again in order on the calling thread, as `sum()` does.
- **Minimum and maximum** use the same functions, and give the value of `reduce`. Variance is left out. It needs a second pass with the mean, and more public functions.

### Times

Median µs of 21 samples of normal values, on an Apple M4 with 4 fast and 6 slower cores, with Blood 0.0.28. "Plain" is `v.reduce` or `v.reduce_axis`.
The order of the columns alternated.

| Call | n × n | Type | Plain | 1 thread | 2 threads | 4 threads | 8 threads |
|---|---:|---|---:|---:|---:|---:|---:|
| sum | 1024 | f32 | 65 | 66 | 42 | 30 | 25 |
| sum | 1024 | f64 | 230 | 231 | 132 | 83 | 72 |
| sum of columns, axis 0 | 1024 | f32 | 128 | 126 | 86 | 61 | 71 |
| sum of columns, axis 0 | 1024 | f64 | 233 | 232 | 136 | 96 | 106 |
| sum of rows, axis 1 | 1024 | f32 | 748 | 746 | 398 | 226 | 185 |
| sum of rows, axis 1 | 1024 | f64 | 714 | 711 | 383 | 222 | 176 |
| maximum | 1024 | f64 | 914 | 915 | 484 | 254 | 199 |
| sum | 4096 | f32 | 1,046 | 1,057 | 856 | 867 | 557 |
| sum | 4096 | f64 | 3,645 | 3,656 | 1,931 | 1,752 | 1,140 |
| sum of columns, axis 0 | 4096 | f32 | 10,667 | 10,724 | 5,801 | 3,337 | 2,585 |
| sum of columns, axis 0 | 4096 | f64 | 14,882 | 14,846 | 7,725 | 5,266 | 2,828 |
| sum of rows, axis 1 | 4096 | f32 | 11,934 | 11,939 | 6,077 | 3,415 | 2,518 |
| sum of rows, axis 1 | 4096 | f64 | 11,349 | 11,320 | 5,760 | 3,208 | 2,389 |
| maximum | 4096 | f64 | 14,552 | 14,627 | 7,447 | 3,801 | 2,678 |

- **The f32 sum at 4096** gains only 1.2 times from two or four threads, and 1.9 times from eight. Our guess is that reading memory is the limit there.
- **Where threads start to pay.** With 362 × 362 values, f32 sums took 9.2 µs on four threads instead of 7.4, and two threads made f32 column sums slower. With 512 × 512 values
  only f32 column sums on two threads did not gain (30.0 µs instead of 28.9). So the limit is 262,144 values. Slow calls such as maxima would gain from about 65,536 values.
- **Plain sums** kept their time. `benchmarks/totals.blood` against `main`, smallest of three runs: 1.00 or 1.01 at 1024 × 1024. At smaller sizes the ratio was between 0.91 and 1.08,
  and the largest was 0.3 ns for one value, which does not reach the changed code.

### What did not work

- **Other block sizes.** With 8,192 values the f32 sum at 4096 did not gain from two threads (1,054 µs instead of 1,041). With 131,072 values a 1024 × 1024 array has only eight blocks, and
  eight threads took 36 µs in f32 instead of 25.
- **A limit of 131,072 values** for all calls. See above: cheap f32 sums became slower.

### Tests

The library tests compare blocks with scalar lanes in four layouts, at sizes around one and two blocks, with values that cancel, NaN, infinities, zeros of both signs and overflow, and check
the error against an exact sum. The example tests compare 1, 2, 3, 4 and 8 threads bit for bit, with every operation and axis, for offsets, steps, reversed, transposed and repeated views.
We planted seven faults: a lost correction, wrong limits of blocks and cuts, a missing second try after overflow, and others. All seven made a test fail.

## Einsum

`einsum(text, views)` takes one or two arrays and a written result, for [#139](https://github.com/desboisGIT/hematite/issues/139). The inputs are a list, as in
`concatenate`, so one function takes one or two of them.

- **Provider.** `einsum` needs `blas.Blas`, also for a trace. What a function needs is part of its type, but the text is only known when the program runs.
  Using `Portable` inside would hide the choice, and programs with Accelerate or OpenBLAS would lose their speed.
- **Strides.** A letter gets the sum of the strides of its axes, which gives diagonals for free, and stride zero in an input without it. No position is
  computed from scratch: a counter moves both offsets from one position to the next.
- **Matrix products.** Letters form four groups: batch, rows, inner and columns. Neighbouring axes of a group join into one without a copy if their strides
  allow it. Otherwise that input is copied once. `matmul` does the rest. If the result names the columns first, the transposed product is computed instead.
- **Accuracy.** The text alone decides which kind of sum is used, never the sizes or the layout. Sums over one
  input are those of `reduce_axis` and `sum()`. Dot products are compensated in the lanes of `sum()`. Matrix products round as `matmul`.
- **Dot products side by side.** Outputs along the last letter of the result are added together, four in a vector, up to 512 in f64 and 256 in f32. Each output
  keeps its own 16 lanes, and product i goes to lane i % 16 as before. So the bits are those of one output at a time, in every layout. Under 64 products there
  is one sum in order for each output, and up to 64 outputs at once. If an output is not finite, only that output takes the result of the careful sum in order.
- **Dense rows** of at least 64 values are still added one output at a time, which is faster there. Both ways give the same bits, so the strides may choose.
- **Fused steps in f32.** A product of two f32 is exact in f64. Multiplying and adding in one step therefore gives the same bits as two steps.
- **Errors.** Four new cases of `Error` give the byte in the text, or the input and the axis. A `match` over all cases of `Error` without `_` needs them too.

### Times

Median µs of 9 samples on an Apple M4 with Blood 0.0.28, Accelerate on one thread, against NumPy 2.6.0. NumPy ran with and without `optimize=True`, and the table
has the faster of the two. Run `blood build --release benchmarks.einsum.main -o build/einsum`, then `python benchmarks/einsum.py`.

| Text | Shapes | Type | Before | Hematite | NumPy | Hematite / NumPy |
|---|---|---|---:|---:|---:|---:|
| `ij,jk->ik` | 128 × 128 twice | f32 | 5.1 | 5.1 | 16.1 | 0.31 |
| `ij,jk->ik` | 128 × 128 twice | f64 | 12.8 | 12.8 | 26.5 | 0.48 |
| `ij,jk->ik` | 512 × 512 twice | f32 | 158 | 162 | 311 | 0.52 |
| `ij,jk->ik` | 512 × 512 twice | f64 | 615 | 644 | 816 | 0.79 |
| `bij,bjk->bik` | 64 × 32 × 32 twice | f32 | 17.2 | 16.2 | 41.2 | 0.39 |
| `bij,bjk->bik` | 64 × 32 × 32 twice | f64 | 28.3 | 27.2 | 50.5 | 0.54 |
| `ijk,jkl->il` | 64 × 32 × 32 and 32 × 32 × 64 | f32 | 10.3 | 10.6 | 18.1 | 0.58 |
| `ijk,jkl->il` | 64 × 32 × 32 and 32 × 32 × 64 | f64 | 26.6 | 26.6 | 31.9 | 0.83 |
| `ij,jk->k` | 128 × 128 twice | f32 | 4.8 | 4.7 | 11.0 | 0.43 |
| `ij,jk->k` | 128 × 128 twice | f64 | 8.4 | 8.4 | 11.4 | 0.74 |
| `ij->j` | 1,024 × 1,024 | f32 | 119 | 116 | 173 | 0.67 |
| `ij->j` | 1,024 × 1,024 | f64 | 242 | 232 | 175 | 1.32 |
| `ijk->j` | 128 × 64 × 128 | f32 | 79.3 | 79.6 | 44.4 | 1.79 |
| `ijk->j` | 128 × 64 × 128 | f64 | 231 | 233 | 82.5 | 2.82 |
| `i,i->` | 1,000,000 twice | f32 | 124 | 93.2 | 15.9 | 5.86 |
| `i,i->` | 1,000,000 twice | f64 | 254 | 255 | 109 | 2.34 |
| `bi,bi->b` | 1,024 × 1,024 twice | f32 | 142 | 114 | 87.4 | 1.30 |
| `bi,bi->b` | 1,024 × 1,024 twice | f64 | 282 | 291 | 218 | 1.34 |
| `bi,bi->b` | 10,000 × 32 twice | f32 | – | 347 | 35.6 | 9.74 |
| `bi,bi->b` | 10,000 × 32 twice | f64 | – | 341 | 64.3 | 5.29 |
| `bi,bi->b` | 100,000 × 3 twice | f32 | 806 | 407 | 234 | 1.74 |
| `bi,bi->b` | 100,000 × 3 twice | f64 | 960 | 397 | 244 | 1.63 |
| `ib,ib->b` | 128 × 128 twice | f32 | – | 3.7 | 2.6 | 1.40 |
| `ib,ib->b` | 128 × 128 twice | f64 | – | 6.1 | 4.1 | 1.50 |
| `ib,ib->b` | 1,024 × 1,024 twice | f32 | 1,823 | 166 | 93.8 | 1.77 |
| `ib,ib->b` | 1,024 × 1,024 twice | f64 | 2,491 | 360 | 187 | 1.92 |
| `ib,ib->b` | 100,000 × 3 twice | f32 | – | 239 | 74.2 | 3.22 |
| `ib,ib->b` | 100,000 × 3 twice | f64 | – | 256 | 121 | 2.12 |
| `ijb,ijb->b` | 32 × 32 × 1,024 twice | f32 | – | 167 | 93.4 | 1.79 |
| `ijb,ijb->b` | 32 × 32 × 1,024 twice | f64 | – | 363 | 187 | 1.94 |

"Before" is the first version of `einsum`, which was never released. A dash means that we did not time that case with it in this run. No result changed.

Slow cases that remain, and why:

- **`i,i->`** takes 6 times NumPy's time in f32 and 2.3 times in f64. NumPy calls BLAS here, which adds f32 products in f32 and f64 products without
  compensation. We widen both f32 inputs to f64. That alone is four vector operations for four products, where a sum in f32 needs one. In f64 each product
  costs nine operations instead of one fused step.
- **`ijk->j`** in f64 takes 2.8 times. This is the compensated `sum()`, with seven operations for each value instead of one.
- **`bi,bi->b` with rows of 32** takes 5 to 10 times. Rows under 64 values are added in order with compensation, and values of neighbouring rows are
  collected one by one. Transposing small blocks could help. The rule for the sum would not have to change.
- **`ib,ib->b` with two or three columns** takes 2 to 3 times. The values of a column are collected one by one.

### What did not work

- **BLAS for dot products**, as a row times a column. A million values took 462 µs in f32 and 706 in f64, more than the compensated lanes. 100,000 products
  of three values took 2,900 µs instead of 960.
- **One loop over all letters** if only one input has a summed letter. `ij,jk->k` for 128 × 128 took 2,200 µs instead of 8. Now that input is summed first, as NumPy
  does with `optimize=True`. Zero times infinity can then drop out, so infinity can stand where the loop gives NaN. Running the loop again for such results was no way
  out: `i,j->` over two arrays of a million values would take 10^12 steps because of one NaN.
- **Groups of 64 columns** for `ib,ib->b`. They read a short piece of each of 1,024 rows: 520 µs in f64, against 360 with 512 columns. In f32, 256 columns
  were faster than 512, 174 µs against 191.
- **A fixed distance between the lanes** of an output. With few columns the lanes then share the same places in the cache: 2,170 µs for 100,000 × 8 values in f64
  instead of 560 with the lanes next to each other.
- **Two or three columns side by side.** They leave half of each vector empty: 415 µs for two columns in f32, against 160 one after the other.
- **Fused steps with the totals in memory** gained nothing for `i,i->` in f32. With local totals the time fell from 124 to 96 µs.
- **One compensated sum in order** for several letters of one input. `ijk->j` took 1,135 µs in f64 instead of 249 with the lanes of `sum()`.
- **The summed axis last** for `reduce_axis`. The fast path for neighbouring columns needs it first: 984 µs became 229 for `ij->j`, with the same bits.

### Tests

Generated tests compare random texts, sizes from 0 to 3 and layouts with plain loops over every letter, in both types: transposed, reversed, spaced and repeated
values, offsets, NaN and infinities. Dot products are compared with `sum()` of the products, bit for bit. 4,096 seeds passed. `validation/einsum.py` compares 3,000 cases
with NumPy, half of them exactly, and 16 refused texts. We planted eleven faults, and each made a test fail. Four of them did not at first, and got a test of their own.

Dot products side by side are compared bit for bit with one scalar after the other: 1 to 40 outputs and the ends of groups of 64, 256 and 512, with up to 120
products each, in random layouts, dense storage and a mix of both. The values cancel, overflow, and hold NaN and infinities. 512 seeds passed. We planted 16
more faults, such as a wrong lane, a lost correction and a missing second try after overflow, and each made a test fail.

## NPZ files (#144)

`to_npz`, `from_npz`, `Tensor.from_npz` and `npz_names` read and write the bytes of NumPy's archive of several arrays. **No existing result changed.**

### Decisions

- **Blood's standard library unpacks.** It has inflate and CRC-32, so files from `np.savez_compressed` can be read without a new dependency. We write files
  without compression, as `np.savez` does.
- **Sizes come from the directory at the end.** NumPy 2.6.0 sets both sizes in front of a file to `0xffffffff` and puts the real ones in a zip64 field. When it writes
  to a stream they are zero, and the real ones follow the data. The directory has them in every case. The header in front of a file must repeat its name and compression.
- **zip64 is read but not written.** Python writes these records for large files and for more than 65,535 files. `to_npz` refuses such a file.
- **One array by name.** The structure of the whole archive is checked, but only the values of that array are read. An array of integers beside it does no harm.
- **Stricter than Python.** We refuse bytes in front of or behind the archive, repeated names, and files that share bytes. Shared bytes would let a small file
  unpack to a huge one.
- **Memory for compressed arrays.** Two bits give at most 258 bytes, so a claimed size above 1,032 times the data is refused. Then the first 65,545 bytes are unpacked,
  and the shape in them must fit the claimed size. The buffer grows with the bytes that are there, and never starts at the claimed size.

### Memory

Peak memory of the test program, on an Apple M4:

| File | Bytes | Result | Peak |
|---|---:|---|---:|
| An array of two values | 182 | read | 4 MB |
| 200 MB of zeros behind the header of two values | 194,598 | refused | 4 MB |
| A header for 200 MB, but data for 1 MB | 1,177 | refused | 4 MB |
| The same with random data, so that the claimed size is possible | 300,309 | refused | 5 MB |
| An honest array of 200 MB of zeros | 194,594 | read | 672 MB |

The last row holds the unpacked bytes and the array at the same time, and the buffer doubles while it grows. We did not try to lower it.

### Tests

The library tests cut three files at every byte, and change every byte of three files in five ways. A changed file gives an error or the same array. Other tests build
archives with wrong sizes, offsets, checksums, flags and shared bytes, and damage files at random. `validation/files.py` exchanges files with NumPy 2.6.0 both ways: stored,
compressed, written to a stream, and with zip64 records. We planted 17 faults. The first tests missed two: a wrong number of files, and a wrong name in front of a file.
Both now have a test.

## Unique values, sets and histograms (#142)

New methods on `View`: `unique`, `unique_counts`, `intersect1d`, `union1d`, `setdiff1d`, `isin`, `histogram` and `histogram_edges`. **No existing result changed.**

### Decisions

- **Names of NumPy**, because people and coding agents try them first. Blood has no overloading, so your own edges have their own method.
- **Whole numbers as keys.** Each value becomes a u64 or u32 with the same order, and Blood's `sort_u64` or `sort_u32` sorts them. Zeros of both signs
  share one key, and so do all NaNs, so sorting needs no special case.
- **NaN as in NumPy.** One value within an array, equal to nothing in another array. A zero is returned as +0, so the result does not depend on the order.
- **`isin` searches a sorted list** without a branch on the data. We did not try a hash table: some inputs would make it very slow. With 16 values to find
  or fewer, one pass for each value takes less time (3.0 ms instead of 4.4 for ten normal f64 values).
- **The edges decide.** `histogram` guesses the bin with one multiplication and then moves until the edges agree. If the width of the range or its
  inverse is not finite, it searches the edges instead. Edges come from `Tensor.linspace`, which does not overflow.
- **Too many bins** for the element type give an error, as in NumPy, because some bins could never hold a value.

### Times

Median ms of 5 calls on 1,048,576 values, on an Apple M4 with Blood 0.0.28 and NumPy 2.6.0, on one thread. For the first three set operations the second array has
as many values. [sets.py](../benchmarks/sets.py) prints these numbers.

| Call | Values | f32 | NumPy f32 | f64 | NumPy f64 |
|---|---|---:|---:|---:|---:|
| `unique` | normal | 7.4 | 15.7 | 9.2 | 31.2 |
| `unique` | 1,000 distinct | 6.3 | 11.9 | 5.5 | 16.0 |
| `unique_counts` | normal | 6.9 | 17.0 | 10.0 | 31.9 |
| `unique_counts` | 1,000 distinct | 6.3 | 9.8 | 5.4 | 16.1 |
| `intersect1d` | normal | 12.5 | 66.2 | 21.6 | 129.7 |
| `intersect1d` | 1,000 distinct | 12.9 | 22.7 | 11.2 | 32.1 |
| `union1d` | normal | 12.9 | 34.3 | 23.8 | 65.7 |
| `union1d` | 1,000 distinct | 12.9 | 20.5 | 10.9 | 32.5 |
| `setdiff1d` | normal | 17.5 | 48.6 | 27.2 | 82.9 |
| `setdiff1d` | 1,000 distinct | 12.9 | 22.6 | 11.1 | 32.1 |
| `isin`, 1,048,576 values to find | normal | 45.5 | 113.0 | 80.9 | 138.2 |
| `isin`, 1,048,576 values to find | 1,000 distinct | 15.8 | 61.0 | 15.2 | 68.9 |
| `isin`, 100 to find | normal | 5.7 | 91.1 | 6.1 | 86.7 |
| `isin`, 100 to find | 1,000 distinct | 6.1 | 51.4 | 6.0 | 52.4 |
| `histogram`, 100 bins | normal | 1.3 | 4.2 | 1.2 | 4.2 |
| `histogram`, 100 bins | 1,000 distinct | 1.9 | 4.3 | 1.3 | 4.3 |
| `histogram_edges`, 101 edges | normal | 8.5 | 14.4 | 7.3 | 24.4 |
| `histogram_edges`, 101 edges | 1,000 distinct | 0.8 | 10.8 | 0.4 | 16.5 |
| `isin`, 10 to find | normal | 2.8 | 2.1 | 3.0 | 1.9 |
| `isin`, 10 to find | 1,000 distinct | 3.0 | 2.0 | 3.0 | 1.9 |
| `isin`, 1 to find | normal | 0.4 | 0.2 | 0.6 | 0.2 |
| `isin`, 1 to find | 1,000 distinct | 0.4 | 0.2 | 0.6 | 0.2 |

- **The aim of at most twice NumPy's time** is met everywhere except `isin` with one value to find. There the fixed cost of the keys counts: 0.6 ms instead of 0.2 in f64,
  and about 0.4 instead of 0.2 in f32.
- Most whole numbers from 0 to 999 lie outside the edges from -4 to 4, so `histogram_edges` has little to do there.

### What did not work

- **`reduce(.Min)` and `reduce(.Max)` for the ends.** With the same library code, the f64 histogram took 2.7 ms in one program and 10.7 ms in another. A profile showed 90% of
  the time in these two scalar loops. We did not find the cause, and `reduce` is unchanged. One pass of our own in lanes finds both ends and checks for NaN and infinity. Now the histogram takes 1.2 ms.

### Tests

Every function is compared with a plain loop in six layouts, with ties, NaNs of both signs, infinities, both zeros, and the largest and smallest numbers. Histograms get
every edge and the numbers right beside it, for eight numbers of bins and six ranges. `validation/sets.py` compares 120 pairs of arrays with NumPy. The sets are equal.
Edges differ by at most three units in the last place of the largest edge, and NumPy finds the same counts when it gets our edges.
We planted 14 faults, and 13 made a test fail. The last one skipped the search for extreme ranges, which only costs time, because the edges decide.

## Tables as text (#149)

`Tensor.from_text` and `to_text` read and write tables of numbers in memory. **No existing result changed.** There is no new dependency.

### Decisions

- **Blood's standard library parses and prints the numbers.** `parse_f32_bytes` rounds the decimal text once. NumPy 2.6.0 parses f64 and then converts, which
  gives the wrong neighbour for `1.000000059604644775390625000001`. `validation/files.py` checks 1,500 decimals around the middle of two f32 values with exact arithmetic.
- **`#` starts a comment**, as in `np.loadtxt`. `np.savetxt` writes its header that way, so those files can be read without `skip_rows`.
- **An empty text gives `[0, 0]`** and no error. NumPy warns and gives `(0, 1)` with `ndmin=2`. A log without entries is no mistake, and no number of columns is known.
- **A space as separator means any run of blanks**, like the default of `np.loadtxt`. With `delimiter=" "` NumPy refuses two spaces in a row, which aligned columns have.
- **More lenient than NumPy in two places.** Lines with only spaces count as blank, and a byte order mark is skipped. NumPy refuses both. A lone CR is no line end, so
  such a file gives an error instead of wrong rows.
- **`to_text` returns a `str`**, which can be printed and is accepted wherever bytes are read.
- **The array grows with the values that were read.** Rows times columns is never guessed: one line of a million columns before a million blank lines would ask for 10^12 values.

### Time

100,000 rows of 10 normal numbers. Median milliseconds of 9 samples on an Apple M4 with Blood 0.0.28 and NumPy 2.6.0, both from and to memory. NumPy reads from a
`StringIO` or a list of lines, whichever is faster, and writes with the 9 or 17 digits that keep every bit. Run
`blood build --release benchmarks.text.main -o build/text`, then `python benchmarks/text.py`.

| Text | Type | Read | `np.loadtxt` | Write | `np.savetxt` |
|---|---|---:|---:|---:|---:|
| All digits of f64 | f32 | 24.9 | 131.2 | 28.8 | 184.1 |
| All digits of f64 | f64 | 24.0 | 132.5 | 25.9 | 309.4 |
| 4 decimals | f32 | 13.0 | 39.3 | 26.6 | 184.1 |
| 4 decimals | f64 | 12.3 | 39.4 | 26.0 | 280.9 |

### Hostile input

Texts of 10 MB took at most 0.15 s in a debug build: one number of 10 million digits, a long tie in f32 and f64, only separators, only spaces, only line ends, and
a second line with 10 million fields. Memory stayed at three times the text, which the test program reads whole. Five million values took 211 MB with the array,
its NPY bytes and its text at the same time.

### Tests

Generated arrays of random bits, whole numbers and short decimals go through text and back, with five separators, both line ends, and transposed or reversed views.
Random bytes give an array or an error whose position lies in the text. All 256 separators are tried. `validation/files.py` reads 200 files of `np.savetxt`, lets NumPy read
what we write, checks that no shorter digits exist, and compares 20,000 random texts with `np.loadtxt`: the same values, or a refusal from both.

## Reductions that skip NaN, products, and masks along an axis (#153)

For [#153](https://github.com/desboisGIT/hematite/issues/153). New on `View`: `nan_sum`, `nan_reduce`, `nan_reduce_axis`, `nan_variance`, `nan_variance_axis`,
`nan_stddev`, `nan_stddev_axis`, `product` and `product_axis`. New on `Mask`: `any_axis`, `all_axis` and `count_true_axis`. **No existing result changed.**

### Decisions

- **Names.** We compared three designs. One method per NumPy name (`nansum`, `nanmean` and so on, each with an axis form) needs twelve functions, and their
  arguments would not match `reduce`. A last argument on the existing functions adds no names, but Blood would need every argument before it:
  `v.variance_axis(0, 0, .Drop, .Skip)?`. We chose the third: `nan_` before the existing name, with the same arguments. That is seven functions and one rule. A new
  case in `Reduction` was not an option, because it would break exhaustive matches in user programs.
- **A group of only NaN** gives NaN and not an error, except for a sum, which is +0. An error would hide the results of all other columns. A group
  without places still fails, because then the shape is wrong and not the data. The same split holds for `ddof`: an error if the group is too short, NaN if too few numbers remain.
- **A NaN counts as +0 in a sum.** That changes neither a total nor its correction, so the lanes need no branch. The kernels follow the steps of the
  existing ones, so without NaN the bits are the same everywhere.
- **Sixteen groups side by side** for every axis and layout, not only for neighbouring columns. The last group fills the lanes that are left.
- **Products keep the exponent apart.** Each product is split into a number from 1 to 2 and a power of two, so only the end can overflow or underflow. Values are
  multiplied in order, in f64, which gives the bits of a plain loop if that stays in range.
- **There is no `nan_product`,** and no `nan_` form of `median` or `quantile`. The issue does not ask for them.

### Times

Median µs of 9 calls on 1024 × 1024 normal values, on an Apple M4 with Blood 0.0.28 and NumPy 2.6.0, on one thread. "1%" has a NaN in about one place of a hundred.
[nan.py](../benchmarks/nan.py) prints these numbers.

| Call | Over | NaN | f32 | NumPy f32 | f64 | NumPy f64 |
|---|---|---|---:|---:|---:|---:|
| `nan_reduce(.Sum)` | all | none | 146 | 272 | 296 | 397 |
| `nan_reduce(.Sum)` | all | 1% | 146 | 368 | 296 | 490 |
| `nan_reduce(.Sum)` | axis 0 | none | 351 | 229 | 314 | 397 |
| `nan_reduce(.Sum)` | axis 0 | 1% | 348 | 314 | 311 | 481 |
| `nan_reduce(.Sum)` | axis 1 | none | 494 | 275 | 482 | 377 |
| `nan_reduce(.Sum)` | axis 1 | 1% | 491 | 363 | 480 | 463 |
| `nan_reduce(.Mean)` | all | none | 259 | 458 | 591 | 564 |
| `nan_reduce(.Mean)` | all | 1% | 259 | 543 | 592 | 648 |
| `nan_reduce(.Mean)` | axis 0 | none | 431 | 647 | 388 | 797 |
| `nan_reduce(.Mean)` | axis 0 | 1% | 432 | 741 | 387 | 897 |
| `nan_reduce(.Mean)` | axis 1 | none | 555 | 461 | 543 | 558 |
| `nan_reduce(.Mean)` | axis 1 | 1% | 554 | 547 | 542 | 642 |
| `nan_reduce(.Min)` | all | none | 38 | 39 | 78 | 78 |
| `nan_reduce(.Min)` | all | 1% | 38 | 39 | 78 | 79 |
| `nan_reduce(.Min)` | axis 0 | none | 72 | 71 | 148 | 136 |
| `nan_reduce(.Min)` | axis 0 | 1% | 72 | 71 | 146 | 137 |
| `nan_reduce(.Min)` | axis 1 | none | 46 | 51 | 123 | 88 |
| `nan_reduce(.Min)` | axis 1 | 1% | 47 | 51 | 124 | 89 |
| `nan_variance` | all | none | 502 | 1287 | 986 | 1550 |
| `nan_variance` | all | 1% | 502 | 1452 | 985 | 1711 |
| `nan_variance` | axis 0 | none | 1310 | 1460 | 1190 | 1853 |
| `nan_variance` | axis 0 | 1% | 1308 | 1634 | 1186 | 2033 |
| `nan_variance` | axis 1 | none | 1606 | 1356 | 1533 | 1714 |
| `nan_variance` | axis 1 | 1% | 1612 | 1519 | 1534 | 1904 |
| `product` | all | none | 986 | 818 | 937 | 806 |
| `product` | all | 1% | 989 | 825 | 935 | 822 |
| `product` | axis 0 | none | 188 | 68 | 304 | 123 |
| `product` | axis 0 | 1% | 187 | 68 | 456 | 134 |
| `product` | axis 1 | none | 378 | 744 | 437 | 739 |
| `product` | axis 1 | 1% | 377 | 739 | 583 | 738 |

| Call | Axis | Hematite | NumPy |
|---|---|---:|---:|
| `any_axis` | 0 | 28.3 | 20.5 |
| `any_axis` | 1 | 2.4 | 4.9 |
| `all_axis` | 0 | 28.1 | 22.5 |
| `all_axis` | 1 | 2.2 | 5.2 |
| `count_true_axis` | 0 | 18.1 | 392.2 |
| `count_true_axis` | 1 | 24.8 | 160.7 |

- **The aim of at most twice NumPy's time** is met everywhere except `product_axis(0)`: about 2.7 times in f32, and 2.5 to 3.4 times in f64. NumPy multiplies
  whole rows in the element type there. We multiply in f64 and watch the range.

### What did not work

- **Splitting every factor of a product** took 0.7 ms for `product_axis(0)`. Now 32 rows of f64 are multiplied first, and again with every factor
  split only if a step left the range. Six rows of f32 cannot leave the range of f64, so they need no check.
- **f32 extremes in f64 lanes** took 3.6 times NumPy's time over axis 0. They now compare eight f32 values at a time.
- **`any_axis` with a loop over `bool`** took 0.4 ms over axis 0, because the compiler did not turn it into vectors. Over bytes it takes 0.03 ms.

### Tests

Every function is compared with plain loops, or with the existing function on the numbers that remain, in six layouts of three axes, with ties, infinities, both
zeros and few or many NaNs. `validation/nan.py` compares 1.8 million results with NumPy. We planted nine faults. Three passed the generated tests:
a sum next to the largest number, a variance whose differences overflow, and a long f32 product. Each now has its own test, and all nine faults are found.

## A second review of the code for v0.6

An independent reviewer, another coding agent, tried to break everything that is new since v0.5.1. It found five problems, and none of them was in a release:

- **`quantile_axis`** reserved memory for one group even without any group. A view of shape [0, 2^60] stopped the program. Fixed.
- **`pow` in f32** gave infinity for a result just below the point where rounding goes to infinity: 0.77718967^-351.9758 is the largest f32. The short logarithm
  is not exact enough there. Results within one part in a million of that point now use the scalar path in f64.
- **`.npz` files** with a wrong checksum in front of an array were read, because only the one in the directory was compared. Now both must be right, unless
  the file says that the checksum follows the bytes.
- **An array name that looks like a zip record** gave a file that neither Hematite nor Python can read. `to_npz` now refuses it as a last name.
- **`allclose`** compares infinity with infinity if the difference and the tolerance both overflow, so the largest and the smallest f64 are close with
  `rtol = 1.5`. NumPy 2.6.0 does the same. We kept it and documented it.

The reviewer also ran 4,096 cases each against f32 column sums, math lanes, views with five axes, extremes, `einsum`, histograms and sets, without a difference.

## Interpolation, convolution, weighted averages and areas (#160)

New methods on `View`: `interp`, `convolve`, `correlate`, `average`, `average_axis`, `trapezoid_axis` and `trapezoid_axis_at`. **No existing result changed.**

### Decisions

- **Names and defaults of NumPy.** `convolve` returns all places by default and `correlate` only those of complete overlap. Blood has no overloading, so areas with positions
  have their own method, like `histogram_edges`.
- **`average_axis` and the areas copy up to 16 groups by 32 rows to f64** and add from there. So one loop serves every layout, and every layout gives the same bits.
  Each group is added in order. f64 has the bits of the compensated scalar sum, which decides alone if the quick formula for the rounding error overflows.
- **f32 sums along an axis are not compensated.** They add in f64, as `sum()` does for f32.
- **`average` uses the lanes of `sum()`**, so equal weights give the bits of `reduce(.Mean)`.
- **Weights that add up to zero are an error**, as in NumPy. The compensated sum decides. `hematite.Error` has the new variant `ZeroWeight`.
- **`convolve` computes 16 places at a time.** Each place adds its products in the order of the shorter input, in vectors or alone, with one rounding for each step. So
  its bits do not depend on the mode or on its neighbours. There is no compensation, as in matrix products.
- **`interp` tries the line of the last value and the two beside it**, then searches without a branch on the data. This only saves time.
- **Positions must increase strictly.** The check costs one pass over the known points. NumPy skips it.

### Differences from NumPy 2.6.0

- `interp`: wrong positions are an error. Between finite points that are very far apart the result is finite, where NumPy gives an infinity or a wrong value. A NaN with
  a single known point gives NaN. There is no `left`, `right` or `period`. f32 stays f32.
- `average`: no values give `EmptyReduction`. There is no `returned`.
- `trapezoid`: positions have one axis or the shape of the values. NumPy also broadcasts other shapes.
- `convolve` and `correlate`: a scalar is refused.
- f32 results are computed in f64. NumPy uses f32 for all but `interp`.

### Times

Median ms of 25 calls, on an Apple M4 with Blood 0.0.28 and NumPy 2.6.0, on one thread. `interp` reads 1,000,000 values between 1,000 known points. Averages and areas
use 1024 × 1024 values. [samples.py](../benchmarks/samples.py) prints this table.

| Call | Type | Hematite | NumPy | Ratio |
|---|---|---:|---:|---:|
| `convolve`, 100,000 by 101 | f32 | 0.895 | 0.821 | 1.09 |
| `convolve`, 1,000 by 1,000 | f32 | 0.077 | 0.055 | 1.41 |
| `correlate`, 100,000 by 101 | f32 | 0.766 | 0.822 | 0.93 |
| `interp`, random | f32 | 24.569 | 37.745 | 0.65 |
| `interp`, sorted | f32 | 1.870 | 2.772 | 0.67 |
| `average_axis(0)`, 1,024 weights | f32 | 0.190 | 0.184 | 1.03 |
| `average_axis(1)`, 1,024 weights | f32 | 0.218 | 0.199 | 1.09 |
| `average_axis(0)`, a weight for each value | f32 | 0.382 | 0.246 | 1.55 |
| `average_axis(1)`, a weight for each value | f32 | 0.441 | 0.342 | 1.29 |
| `average` | f32 | 0.310 | 0.329 | 0.94 |
| `trapezoid_axis(0)` | f32 | 0.246 | 0.280 | 0.88 |
| `trapezoid_axis(1)` | f32 | 0.278 | 0.427 | 0.65 |
| `trapezoid_axis_at(0)` | f32 | 0.273 | 0.319 | 0.86 |
| `trapezoid_axis_at(1)` | f32 | 0.304 | 0.433 | 0.70 |
| `convolve`, 100,000 by 101 | f64 | 0.764 | 1.169 | 0.65 |
| `convolve`, 1,000 by 1,000 | f64 | 0.072 | 0.103 | 0.70 |
| `correlate`, 100,000 by 101 | f64 | 0.759 | 1.094 | 0.69 |
| `interp`, random | f64 | 22.045 | 37.549 | 0.59 |
| `interp`, sorted | f64 | 1.874 | 2.477 | 0.76 |
| `average_axis(0)`, 1,024 weights | f64 | 0.402 | 0.441 | 0.91 |
| `average_axis(1)`, 1,024 weights | f64 | 0.408 | 0.315 | 1.30 |
| `average_axis(0)`, a weight for each value | f64 | 0.863 | 0.486 | 1.78 |
| `average_axis(1)`, a weight for each value | f64 | 0.842 | 0.466 | 1.81 |
| `average` | f64 | 0.758 | 0.453 | 1.67 |
| `trapezoid_axis(0)` | f64 | 0.466 | 0.549 | 0.85 |
| `trapezoid_axis(1)` | f64 | 0.452 | 0.899 | 0.50 |
| `trapezoid_axis_at(0)` | f64 | 0.497 | 0.702 | 0.71 |
| `trapezoid_axis_at(1)` | f64 | 0.500 | 0.942 | 0.53 |

- **The aim of at most twice NumPy's time** is met for every row. NumPy does not compensate its sums, which is most of the difference for f64 averages.
- `average_axis(1)` with a weight for each value first took 2.2 times NumPy's time in f32 and 2.4 times in f64. Copying four rows by four columns at once brought it down.
- **Not measured:** two long inputs of the same length in the mode `.Valid`. That is one dot product, which runs here without vectors, so NumPy should be faster.

### Tests

Generated arrays are compared with plain loops, in f32 and f64: `interp` with one search for each value, `convolve` with every pair of values, averages and areas with one term
after the other. Views are dense, transposed, reversed, stepped and repeated. Values include NaN, infinities and the largest numbers. `validation/samples.py` compares 160 cases
with NumPy. NumPy's `interp` has the last digit of a fused multiplication and addition on this machine, so ours uses one too. The script still allows a rounding error, because
other builds of NumPy may differ.

We planted 26 faults, and the first tests missed five. Two now have a test: equal infinite values around a point, and a correction that overflows. One was a second check for a
total weight of zero, which we removed. The other two changed no result.

## Quantiles that skip NaN, and faster products of columns (#162)

For [#162](https://github.com/desboisGIT/hematite/issues/162). New on `View`: `nan_median`, `nan_quantile` and `nan_quantile_axis`. `product_axis` takes less time.
**No existing result changed.**

### Decisions

- **The rule of #153.** `nan_` before the existing name, the same arguments, and NaN for a group of only NaN. A group without places still fails.
- **One path for both forms.** `quantile` and `nan_quantile` copy a group, sort it and interpolate with the same code. With `nan_`, a NaN is not copied.
  So without NaN the bits are equal, and with NaN they are those of `quantile` for the numbers that remain.
- **Products are split only when needed.** Before, all products were split after 6 rows of f32 or 32 rows of f64. Now they are only tested there, and
  split if one is below 2^-128 or above 2^255. From inside these limits, six f32 values cannot leave the range of f64. A split product starts again at
  2^64, in the middle.
- **Fewer tests per step in f64.** An overflow stays infinite or turns into NaN, so the end of the 32 rows shows it. Only an underflow can hide behind a later
  factor. So we keep the smallest size, but no longer the largest.
- **Only the column that failed is multiplied again,** not its three neighbours. This helps arrays with NaN.

### Times

Median µs of `product_axis(0)` on 1024 × 1024 normal values, on an Apple M4 with Blood 0.0.28 and NumPy 2.6.0, on one thread. Each number is the median of
six runs with 9 calls each, old, new and NumPy in turn. Another program was running on the computer.

| Type | NaN | Before | After | NumPy | After / NumPy |
|---|---|---:|---:|---:|---:|
| f32 | none | 187 | 136 | 69 | 1.97 |
| f32 | 1% | 187 | 125 | 68 | 1.83 |
| f64 | none | 309 | 176 | 138 | 1.28 |
| f64 | 1% | 463 | 231 | 135 | 1.71 |

- **The aim of at most twice NumPy's time is met,** in f32 without NaN only just. A single run can be above it.
- **Slower for tiny f32 values.** If every value is near 1e-10, each test leads to a split, and a call takes about 260 µs instead of 183. In f64 such an array
  takes 1.7 ms, as before, because every 32 rows underflow.

[nan.py](../benchmarks/nan.py) now also times medians. One run, in ms:

| Call | Over | NaN | f32 | NumPy f32 | f64 | NumPy f64 |
|---|---|---|---:|---:|---:|---:|
| `nan_median` | all | none | 11.9 | 7.8 | 11.8 | 8.3 |
| `nan_median` | all | 1% | 11.2 | 8.6 | 11.6 | 8.1 |
| `nan_quantile_axis(0, 0.5)` | axis 0 | none | 13.5 | 15.0 | 14.0 | 14.3 |
| `nan_quantile_axis(0, 0.5)` | axis 0 | 1% | 13.4 | 15.8 | 13.9 | 16.2 |
| `nan_quantile_axis(1, 0.5)` | axis 1 | none | 13.5 | 13.4 | 13.7 | 12.9 |
| `nan_quantile_axis(1, 0.5)` | axis 1 | 1% | 13.1 | 14.5 | 13.6 | 14.3 |

### What did not work

Fastest of 400 calls in f32 without NaN, where NumPy takes 68 µs. Without any test the loop takes about 90 µs, but then it can overflow.

- **A test for each vector, with a mask for zeros and NaN,** took 191 µs. Taking the smallest and the largest size of all 16 products took 164.
- **The f32 loop in a function of its own** keeps the products in registers. Alone it gained little (157 µs). With two comparisons per vector in place of
  the smallest and largest size it took 138, and with the limits of zeros and NaN opened instead of a mask 134.
- **A fixed count of six rows,** to let the compiler unroll the loop, gained nothing.

### Tests

Quantiles are compared with the existing functions on the numbers that remain, in six layouts, with ties, infinities, both zeros and few or many NaNs.
`validation/nan.py` compares them with NumPy, and leaves out quantiles where NumPy gives NaN because of an infinity. Products are compared with a loop that splits every factor, for
sizes from the whole range. The old and the new kernel gave the same bits, NaN included, for 8,192 generated arrays of each type. We planted fourteen faults. At first
the tests missed the limits for f32 and the count of six rows. They now have a test of their own, and all fourteen faults are found.

## Fourier transforms (#159)

New: `View.rfft`, `Complex.irfft`, `Complex.fft`, `Complex.ifft`, `Tensor.rfftfreq` and `Tensor.fftfreq`. **No existing result changed.** An early note in this log
left Fourier transforms out. NumPy users expect them, so issue #159 changed that. The `fourier` package of
[blood-numerics](https://github.com/gamenerds/blood-numerics) also has cosine, sine and Hankel transforms.

### Decisions

- **A struct of two tensors for complex numbers.** We compared three ways:
  - A last axis of length 2 keeps everything in one array. But then the axis numbers of the data shift by one, `x.mul(y)` silently does something other than a
    complex product, and each use of the real parts starts with `select(-1, 0)`.
  - Methods on two views, such as `re.fft(im, axis)`, take any layout. But every step of a chain has to name both results of the step before.
  - With `Complex { re, im }`, `x.rfft(1)?.fft(0)?` is a transform over two axes, and `z.re.view()` offers every method of a view. A view with steps has to be copied first.
- **`irfft` always needs n**, and refuses a wrong number of numbers. NumPy guesses an even n, which returns 8 values for a signal of 9.
- **Passes of Stockham's method** for the factors 4, 2, 3 and 5, and one pass for any other prime up to 97. Its results need no sorting, and s lines side by side look like
  the later passes of one line. So four lines are transformed at once with the same steps, and the same bits, as one line alone.
- **Bluestein's method** for longer primes. It makes a convolution of the shortest length of the form 2^a, 3 × 2^a, 5 × 2^a, 9 × 2^a or 15 × 2^a that is long enough.
- **Real values of even length** use a complex transform of half the length. Odd lengths use a full one, which costs up to twice as much.
- **Roots.** j / n is reduced with whole numbers to an eighth of a turn. The angle is kept in two f64 and goes to the series of `sin` and `cos`. No root is a product of
  others, so long tables are as exact as short ones: every root that we checked is within one unit in the last place. k² in Bluestein's method is reduced modulo 2n in whole numbers.
- **f64 for f32 input.** One kernel is enough, and each result is an accurate f64 number that is rounded once.
- **NaN and infinity fill their line.** What NumPy returns depends on its algorithm. Every value reaches the first sum, so a line is searched only if that sum is not finite.
- **`@overflow(wrap)`** on the passes and copies saves the overflow check of each index. Every access is still checked against the bounds.

### Accuracy

Largest error of one number, in units of 2^-53 or 2^-24 times the root of the summed squares of the line. The reference sums whole numbers of 200 bits. For n from 7919 on, 40 numbers
of each result are checked.

| n | Type | `fft` | NumPy | `ifft` | NumPy |
|---:|---|---:|---:|---:|---:|
| 1009 | f64 | 9.1 | 11.9 | 8.6 | 13.3 |
| 1024 | f64 | 5.7 | 5.5 | 5.7 | 6.0 |
| 1155 | f64 | 6.8 | 8.4 | 5.7 | 8.9 |
| 10007 | f64 | 7.3 | 9.4 | 9.6 | 7.9 |
| 65536 | f64 | 5.6 | 8.6 | 4.0 | 7.6 |
| 1009 | f32 | 1.6 | 1.6 | 1.7 | 11.8 |
| 1024 | f32 | 1.4 | 1.4 | 1.4 | 4.7 |
| 1155 | f32 | 1.6 | 1.6 | 1.6 | 7.0 |
| 10007 | f32 | 0.8 | 0.8 | 1.2 | 10.8 |
| 65536 | f32 | 1.4 | 1.4 | 1.0 | 4.9 |

In f32, NumPy's `fft` has our error and its `ifft` a much larger one. We think that it computes only the inverse in f32.

### Time

Median microseconds of 15 samples on an Apple M4 with Blood 0.0.28 and NumPy 2.6.0, on normal values and one thread. Each call also computes the roots.
[fourier.py](../benchmarks/fourier.py) prints these numbers.

| Shape | Axis | Type | `rfft` | NumPy | `irfft` | NumPy | `fft` | NumPy | `ifft` | NumPy |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1024 | 0 | f32 | 3.0 | 4.4 | 2.9 | 4.0 | 4.3 | 5.8 | 4.3 | 5.6 |
| 4096 | 0 | f32 | 13.2 | 12.0 | 13.1 | 10.6 | 19.4 | 20.6 | 19.4 | 17.8 |
| 1000 | 0 | f32 | 3.0 | 4.4 | 3.0 | 4.1 | 4.8 | 6.1 | 4.9 | 5.9 |
| 1009 | 0 | f32 | 26.8 | 29.4 | 27.0 | 27.9 | 26.8 | 29.3 | 26.8 | 27.9 |
| 1048576 | 0 | f32 | 5,852.9 | 4,765.5 | 5,687.9 | 3,438.6 | 11,170.3 | 13,955.0 | 11,079.8 | 10,907.0 |
| 1024 × 1024 | 1 | f32 | 1,485.0 | 1,322.9 | 1,423.2 | 990.8 | 2,559.4 | 2,927.5 | 2,573.2 | 1,175.4 |
| 1024 × 1024 | 0 | f32 | 2,049.5 | 3,574.0 | 2,011.6 | 2,298.0 | 3,929.2 | 6,383.3 | 3,991.8 | 3,177.6 |
| 1024 | 0 | f64 | 3.1 | 3.7 | 3.0 | 3.9 | 4.4 | 5.0 | 4.4 | 5.6 |
| 4096 | 0 | f64 | 13.4 | 10.6 | 13.5 | 11.3 | 19.8 | 18.7 | 19.8 | 20.7 |
| 1000 | 0 | f64 | 3.0 | 3.9 | 3.0 | 4.1 | 5.0 | 5.2 | 5.0 | 5.9 |
| 1009 | 0 | f64 | 26.4 | 28.9 | 26.8 | 29.2 | 26.5 | 28.5 | 26.6 | 28.9 |
| 1048576 | 0 | f64 | 5,858.9 | 4,114.6 | 5,865.2 | 5,349.7 | 11,254.3 | 13,641.1 | 11,205.0 | 12,487.4 |
| 1024 × 1024 | 1 | f64 | 1,458.2 | 1,100.5 | 1,423.9 | 1,616.2 | 2,896.2 | 2,389.2 | 2,888.8 | 2,560.2 |
| 1024 × 1024 | 0 | f64 | 2,638.2 | 2,889.6 | 2,616.2 | 3,872.0 | 5,423.3 | 5,575.6 | 5,411.0 | 5,775.8 |

- **The aim of at most twice NumPy's time** is met in 55 of these 56 cases. The f32 `ifft` of 1024 × 1024 values along the last axis takes 2.1 to 2.2 times as long.
  A kernel in f32 could change that, at the cost of the accuracy above.
- **Other lengths** in f64, one line: 60 values take a third of NumPy's time or less, and 999, 2310 and 8191 at most 1.5 times. **Missed for real values of odd length:** 3.2 to 3.4
  times for 2187 = 3^7 and 3125 = 5^5, 2.2 for 9409 = 97², and 3.9 for 9797 = 97 × 101. For complex values these four take 1.2 to 1.9 times as long as in NumPy.

### What did not work

- **Passes of eight** instead of four made 4,096 values 1.4 times slower and 2^20 values up to 1.6 times. We think that eight complex values and their roots need more registers than there are.
- **One general pass for all factors** took 1.3 times as long for 1024 × 1024 values as the pass written out for four, because it copied small arrays for each group.
- **Bluestein's method from 37 on** took 38 microseconds for 999 = 27 × 37. A direct pass for 37 takes 9.

### Tests

All four transforms of every length from 1 to 200 are compared with direct sums, in f64 and f32, and so are 211, 422, 961, 1009, 1024, 1155 and 1369. Generated tests cover round trips, linearity,
Parseval's theorem, and views with steps in both directions and in another order of the axes, against each line alone. NaN and both infinities are tried at every position of 13 lengths.
`validation/fourier.py` compares 336 arrays with NumPy, and one line of every length to 128 with exact sums.
Its first limit was too tight and stopped the check on Linux, where NumPy's own errors are larger. It was also wrong in principle: it compared the error with
the input. In a pure tone one number holds everything and is root(n) times larger, and so is its rounding error. The stated limit now uses the size of the
results, and 12 pure tones and constants test it.
We planted 23 faults. At first the tests missed four that matter: a square that is a multiple of 2n, first at n = 20402, which would have read outside of a list; a lost second half of the angle;
and imaginary parts that do not count but made an overflowing line NaN, at either end. Each now has a test. One more fault changes nothing: it compared `>` instead of `>=` with a prime that is
never reached.

## 2026-12-31 · Elementwise hyperbolic and inverse trigonometric functions

- Added the six scalar `std.f64` functions to the shared elementwise math path.
  This keeps strided and empty views on the existing mapping implementation and
  computes f32 values in f64 before one narrowing conversion.
- The independent NumPy checks allow two ULPs for finite results and separately
  check infinities, NaNs and signed zero.
- A review compared 280,000 values with Python's `math` module: at most one unit in the
  last place in f64, and no difference in f32.

## Random orders, picks and distributions (#164)

New functions `permutation`, `choice` and `weighted_choice`, and new constructors `Tensor.integers`, `exponential`, `gamma`, `poisson` and `binomial`.
**No existing result changed.**

### Decisions

- **`std.rand` does what it can.** `permutation` is its `shuffle`, and `integers` its `range_i64`, with the same bits. Both are unbiased, because `below` throws away
  the numbers that would favour some results. A multiplication instead of a division (Lemire, 2019) saved less than a tenth of the time, so we did not add it.
- **Positions are a `Vec<i64>`**, not `Indices`. `take` and `cross_entropy` read `i64`, and `order[0..32]` is a batch without a copy. `Indices` holds `u64` and would need
  a conversion for each use.
- **`choice` without repeats** returns the last positions that a shuffle fills. For fewer than a sixteenth of all positions, a small hash table holds only the
  changed entries of the list. Both ways give the same result, so the limit is only about speed.
- **`weighted_choice` with repeats** searches running totals with a guide table (Chen and Asau, 1974), about two steps for each pick whatever the weights are. The totals are
  compensated, so many small weights after a large one are not lost.
- **`weighted_choice` without repeats** gives each position an exponential arrival time with its weight as the rate and returns the first ones (Efraimidis and
  Spirakis, 2006). This has exactly the chances of picking one after the other. If a weight is outside 1e-280 to 1e280, it compares logarithms, because times could overflow.
- **`exponential`** is -ln(1 - u) with the vector kernel of `log`.
- **`gamma`** uses the method of Marsaglia and Tsang (2000), with their factor u^(1/alpha) below 1.
- **`poisson` and `binomial` below 10** expected events search a table of the chances, with one random number for each value. What the table leaves out has a chance below 1e-19.
  Results with a chance below 2^-53 are never or too often drawn, because a random number has 53 bits.
- **From 10** they use the rejection methods PTRS and BTRS of Hörmann (1993).
- **Logarithms of chances** use the form of Loader (2000), "Fast and accurate computation of binomial probabilities". The usual form subtracts terms near k ln(k). At a mean of 1e15 that leaves
  an error of several units, so it accepts at random. Loader's form keeps its digits for every mean.
- **Same bits everywhere.** The code uses additions, multiplications, divisions, square roots, fused operations that it asks for, and logarithms and exponentials written in
  Blood. A test compares fixed sums of the bits.
- **Left out:** beta, chi-square, Dirichlet, log-normal and Bernoulli draws are one or two existing calls, which the API lists. Geometric, multinomial and others can follow if
  someone needs them.

### The published Poisson method is not quite exact

A rejection method is right only if its bound holds everywhere. We computed the bounds of both methods on a fine grid of settings. BTRS holds. PTRS, with the
constants of the paper that NumPy also has, does not: at many means between 10 and about 930, some tries should be accepted with a chance of up to 1.0057, and
at some means between 20 and 50 the quick test accepts up to 0.4 percentage points too often. The error in the results is much smaller than that, so tests
with draws do not show it. We use 1.1309 and 1.1428 instead of 1.1239 and 1.1328, and 0.9177 instead of 0.9277. Then both bounds hold for all means that we
tried, up to 1e15, for less than 1% more tries. `validation/draws.py` reads the constants from the source and repeats a smaller grid. The bounds are checked
with numbers, not proved.

### Times

Median ms of 25 calls for 1,000,000 values, on an Apple M4 with Blood 0.0.28 and NumPy 2.6.0 (`Generator` with PCG64), on one thread. NumPy draws whole numbers as integers, so
those rows compare with the same time twice. [draws.py](../benchmarks/draws.py) prints this table.

| Call | Type | Hematite | NumPy | Ratio |
|---|---|---:|---:|---:|
| `integers`, 0 to 99 | f64 | 1.526 | 1.633 | 0.93 |
| `exponential` | f64 | 2.472 | 3.745 | 0.66 |
| `gamma`, alpha 0.5 | f64 | 14.351 | 23.350 | 0.61 |
| `gamma`, alpha 2.5 | f64 | 9.235 | 8.818 | 1.05 |
| `poisson`, mean 3 | f64 | 2.569 | 28.355 | 0.09 |
| `poisson`, mean 100 | f64 | 15.792 | 22.228 | 0.71 |
| `binomial`, 20 tries at 0.3 | f64 | 2.520 | 32.595 | 0.08 |
| `binomial`, 1,000 tries at 0.4 | f64 | 18.273 | 22.952 | 0.80 |
| `permutation` |  | 1.093 | 5.460 | 0.20 |
| `choice`, `.Allow` |  | 0.647 | 1.692 | 0.38 |
| `choice`, 1,000 of them, `.Never` |  | 0.010 | 0.010 | 1.02 |
| `choice`, half of them, `.Never` |  | 0.639 | 1.152 | 0.55 |
| `weighted_choice` from 1,000, `.Allow` |  | 8.409 | 50.433 | 0.17 |
| `weighted_choice`, `.Allow` |  | 19.565 | 105.262 | 0.19 |
| `weighted_choice`, 1,000 of them, `.Never` |  | 4.426 | 5.262 | 0.84 |
| `weighted_choice`, a tenth of them, `.Never` |  | 22.929 | 28.410 | 0.81 |
| `integers`, 0 to 99 | f32 | 0.891 | 1.633 | 0.55 |
| `exponential` | f32 | 2.344 | 2.040 | 1.15 |
| `gamma`, alpha 0.5 | f32 | 14.372 | 17.027 | 0.84 |
| `gamma`, alpha 2.5 | f32 | 9.168 | 6.292 | 1.46 |
| `poisson`, mean 3 | f32 | 2.566 | 28.355 | 0.09 |
| `poisson`, mean 100 | f32 | 16.065 | 22.228 | 0.72 |
| `binomial`, 20 tries at 0.3 | f32 | 2.527 | 32.595 | 0.08 |
| `binomial`, 1,000 tries at 0.4 | f32 | 18.264 | 22.952 | 0.80 |

- **The aim of at most twice NumPy's time** is met for every row.
- **One value at a time** is slower below a mean of 10, because each call builds the table: 234 ns for one `poisson` value with mean 3, against 49 ns with mean 30.
- **`gamma`** first drew the point of its normal value again until it lay in the circle, which processors guess wrong about every fourth time. Now it draws and refuses a whole try,
  with one more random number: 9 ms. Before, it was 13 to 19 on a busy machine.
- **Sorting the arrivals** of `weighted_choice` as pairs each time the list was full took 60 ms for a tenth of the positions. Finding the limit from the times alone, and sorting pairs only once,
  takes 23.

### Tests

Seeded draws are compared with exact chances by chi-square tests, at settings on both sides of each switch: 40,000 draws for each of 37 settings in the unit tests, and 200,000 for each of
90 in `validation/draws.py`, in f32 and f64. The limit is five standard deviations, and the largest score of the script was 2.7. Exact chances come from recurrences and the series of
the incomplete gamma function, not from the code under test. Other tests cover the smallest and largest settings, weights near both ends of f64, all errors, and that a refused call
uses no random numbers.

We planted 33 faults in the code. The first tests missed nine. Three change no result: a smaller hash table, a comparison that a later step repeats, and a check for counts
below zero that the logarithm also refuses. A wider factor in the quick test of `gamma` is still correct, only slower. Three have a test now: a total that overflows, a number equal
to a running total, and missing compensation. The last two are wrong constants in quick tests, an error too small for these numbers of draws. The script finds such constants by the
bounds. We tried seven more there, and it found all of them.

## A third review of the code for v0.6

An independent reviewer, another coding agent, checked everything since the second review: more than two million results against NumPy, and 612 kinds of
Fourier transforms. Ordinary numbers showed no difference. It found nine cases with extreme numbers, none of them in a release. Fixed, each with a test:

- **`product_axis`** missed an underflow if a step just below the smallest normal number rounded up to it. The last bit then depended on the number of neighbouring
  groups. The smallest normal number itself now counts as an underflow.
- **`correlate`** added its products from the back if the second input was the shorter one or equally long. The API and NumPy say from the front.
- **`interp`** gave 0 between two very distant points if the slope underflowed. Such lines now use the careful formula.
- **`rfftfreq` and `fftfreq`** gave 0 if n × spacing overflowed.

Documented and not changed: a product below the normal range is rounded twice, weights that nearly cancel are judged after rounding, Fourier transforms lose
digits below about 1e-300, and an inverse, a weighted mean or an area overflows if one of its steps does. NumPy has the last limit too.

## Gradients of einsum, variances, running totals and extremes (#169)

The rules are in `src/gradients.blood`. Values come from the array functions, so they have the same bits and errors, and a refused call adds nothing to the graph.

### Decisions

- **Einsum.** The slope of an input is an `einsum` of the slope of the result and the other input. Letters that only this input has are repeated afterwards, and a
  diagonal is put into zeros. The step keeps the flags of both factors, as matrix products do, so every higher derivative knows which terms count.
- **Masked factors.** An unselected slope is zero, so it can only do harm beside a factor that is not finite, and then the result is not finite either. Only such
  results are added again, term by term. Looking at the result also finds a sum of finite factors that overflows, which a look at the inputs misses.
- **Variance.** The slope is 2 / (n - ddof) times the distance from the mean. Subtracting the mean is its own rule, so the distance is one step with an exact
  derivative. It uses the scaled moments of `variance_axis`, with the multiplier applied in f64.
- **Deviation.** The slope u is the distance divided by sqrt(squares × (n - ddof)). The scale of the group cancels, so u is right even if the deviation itself
  overflows. Its derivative is t → (center(t) / (n - ddof) - u sum(u t)) / y, with y the deviation.
- **Zero spread.** The slope of a deviation is 0 there. PyTorch 2.9 does the same: its `std_backward` replaces the slope by 0 where the result is 0. The plain
  formula gives 0 / 0, so one constant column would fill the weights with NaN.
- **Running totals.** The rule is a running total from the other end, and the rule of that one is the first again.
- **Maximum and minimum.** Equal elements get half each, which is the rule of `reduce_axis` for two elements, and of PyTorch. NaN gives NaN to both, also as in
  `reduce_axis`. PyTorch passes the slope on there instead. The loser is unselected and not only zero.

### Times

Best and median µs of 40 steps on an Apple M4, Blood 0.0.28, `hematite.Portable` on one thread. Run `blood build --release benchmarks.attention.main -o build/attention`.
The layer has 16 texts of 64 places, 4 heads of width 32, four weight arrays and a mean squared error. Both versions gave the same loss bits, and slopes that differ by rounding.

| Step | Type | `einsum` | `matmul`, `reshape`, `permute`, `transpose` |
|---|---|---:|---:|
| loss | f64 | 5,082 / 5,156 | 5,732 / 5,832 |
| loss and slopes | f64 | 12,166 / 12,349 | 15,380 / 15,610 |
| loss | f32 | 3,325 / 3,430 | 3,715 / 3,811 |
| loss and slopes | f32 | 7,401 / 7,516 | 10,033 / 10,229 |

We think that `einsum` gains by reading a transposed input in place, where `transpose` and `permute` store a copy in the graph.

The other operations for 1024 × 1024 values, each with the slope of its sum. The last column builds the same function from operations that the graph already had. Best and median of 15.

| Operation | Type | New | Older operations |
|---|---|---:|---:|
| variance of columns | f64 | 4,350 / 4,771 | 3,988 / 4,213 |
| variance of columns | f32 | 3,711 / 3,853 | 2,127 / 2,239 |
| variance of rows | f64 | 8,502 / 8,677 | 5,302 / 5,472 |
| variance of rows | f32 | 13,354 / 14,045 | 4,270 / 4,387 |
| deviation of columns | f64 | 4,646 / 4,759 | 3,930 / 4,127 |
| deviation of columns | f32 | 3,317 / 3,393 | 2,083 / 2,124 |
| running total of rows | f64 | 5,424 / 5,581 | 83,761 / 85,493 |
| running total of rows | f32 | 3,349 / 3,398 | 42,269 / 42,889 |
| maximum | f64 | 20,164 / 20,516 | 16,232 / 16,421 |
| maximum | f32 | 18,436 / 18,787 | 15,093 / 15,327 |

**Slower than the older operations:** variances and deviations take 1.1 to 3.2 times the time of the formula written by hand. They scale each group and make several passes over it, one value
at a time for rows. That is the price of slopes that stay right for large and small numbers. `maximum` takes 1.2 times the time of a `where` with a fixed mask. It also looks for ties and NaN.

### Tests

- `check_gradient` passes for first and second derivatives in f32 and f64: 19 texts with two inputs, 11 with one, 11 uses of variances and deviations, every axis
  of a running total, and the broadcast patterns of `maximum` and `minimum`.
- A generated test makes random texts with sizes from 0 to 3, switches some results off, and puts an infinite slope behind every input element that no kept
  result uses. The slopes equal plain loops. 1,024 seeds passed.
- `validation/slopes.py` compares 3,000 random cases: 2,872 with differences in 100-digit decimals, which only need values and no rule for a slope, and 128 ties
  with the documented rule. The largest error was 4.0e-16 in f64 and 5.7e-7 in f32, relative to the largest slope.
- We planted 20 faults. Sixteen made a test fail at once. Four did not: flags of a group that reached only the selected element, an inverted order of three
  letters, a masked second factor beside an infinity, and flags that were not repeated along a summed letter. Each now has a test.

## Attention and batch normalization (#172)

`Graph.attention`, `Mask.causal`, `Graph.batch_norm` and `Graph.batch_norm_saved` are in [layers.blood](../src/layers.blood). They use existing graph operations,
so there is no new step or rule.

### Decisions

- **One function for attention, and no helper for heads.** Heads are a leading axis, and `einsum` with weights of shape `[width, heads, part]` makes them in one line each. A
  helper would have to choose names, biases and shapes for the caller. The weights come out if the values are the identity, so there is no second function for them.
- **A mask is true where a query may attend**, as in `scaled_dot_product_attention` of PyTorch. It must broadcast to the scores and cannot add axes.
- **A row that hides everything gives zeros** and slope zero. A softmax over nothing is NaN, and one such row, which padding makes easily, would fill all weights
  with NaN. PyTorch 2.16 gives zeros too. We tried it, also without keys and without width, and our results are the same.
- **Hidden scores are minus infinity**, not a large negative number, so a hidden key has weight exactly zero.
- **Queries are scaled, not scores.** A score then overflows later.
- **Batch normalization shares the code of `layer_norm`.** Its groups become rows and go back afterwards. So it has the same accuracy for constant and very wide groups.
- **Two variances.** The layer divides by n, and the returned variance by n - 1, as in PyTorch. A group of one element is refused, also as in PyTorch.
- **The caller keeps the running values.** The mean and variance keep their axes with length one. The saved form refuses another number of axes, because a list of
  channels would silently broadcast along the columns of an image.

### Unsuccessful or unnecessary

- Rows that hide everything first got equal scores, to keep NaN out of the softmax. A planted fault showed that this changed nothing: the choice after the softmax
  already keeps such rows out of values and slopes. We removed it.
- The mean of a column that holds only the largest f64 can overflow, as in `reduce_axis`. The normalized values stay right. We left it.

### Checks

- `validation/pytorch.py` compares 97 arrays with PyTorch 2.16.0: values, slopes and second derivatives of eight uses of attention and six of batch normalization, batch
  means and variances, and `MultiheadAttention` and `BatchNorm2d` with moved weights. The largest error is 2.6e-13 in f64 and 5.4e-5 in f32, both for a batch with
  mean 1000. CI reads the saved numbers and needs no PyTorch. `validation/pytorch_make.py` made them.
- `check_gradient` passes for first and second derivatives in both types: six uses of attention and five of batch normalization. Generated shapes, masks and axes equal plain loops,
  with 512 seeds.
- We planted 30 different faults. Two attempts first passed all tests. One was the unnecessary step above. The other accepted a batch of one row without columns, and has a test now. The
  others made a test fail. One more planted change was no fault, because it computed the same thing.

### Times

Best and median µs of 21 runs for a loss and its slopes on an Apple M4, Blood 0.0.28, `hematite.Portable` on one thread. Run
`blood build --release benchmarks.layers.main -o build/layers-bench`. The formulas use older graph operations. They do not scale wide groups.

| Layer | f64 | f64 formula | f32 | f32 formula |
|---|---:|---:|---:|---:|
| Attention, 16 texts, 4 heads, 64 places, width 32 | 6,091 / 6,313 | 5,952 / 6,116 | 3,838 / 4,109 | 3,816 / 4,017 |
| The same with a causal mask | 10,093 / 10,558 | | 8,009 / 8,293 | |
| Batch normalization, 1024 rows of 256 | 5,241 / 5,405 | 1,879 / 1,961 | 5,036 / 5,249 | 1,014 / 1,058 |
| Batch normalization, 64 images, 16 channels, 32 × 32 | 20,863 / 21,176 | 14,112 / 14,718 | 19,087 / 19,579 | 10,408 / 10,602 |

**Slower than it could be:** a mask adds about 4 ms here, for 262,144 scores. Batch normalization takes 1.5 to 5 times as long as the plain formula. It copies the
batch into rows and back, looks at each group for its scale, and computes the two variances separately.

## Faster equations and factorizations (#171)

blood-numerics already factors in blocks of 64. We wanted at most twice NumPy's time from 4 to 512 rows. Before, the worst ratio was 3.0 for `solve`, 2.9 for `inverse`,
2.9 for `cholesky`, 4.0 for `eigen_symmetric` and 4.1 for `svd`. Now the worst of all is 1.79, for `inverse` of 512 rows in f32.
[The table](../benchmarks/README.md#equations-and-factorizations-against-numpy) has every size. NumPy uses Apple's Accelerate on this machine.

### What changed

- **`solve`, `inverse`, `determinant`, `cholesky`** ([factor.blood](../src/factor.blood)). The matrix is cut in halves down to 8 rows, so nearly all work is in the register
  tile of `matmul`. Factors are packed straight from the matrix, which saves a copy. `determinant` was not asked for. It uses the same elimination, so it is
  still zero when `solve` says `Singular`.
- **`eigen_symmetric`** ([symmetric.blood](../src/symmetric.blood)). The reduction to three diagonals reads and updates one triangle only. Divide and conquer replaces
  the QL steps, which took most of the time.
- **`svd`** ([singular.blood](../src/singular.blood)). A reduction in panels of 32, then divide and conquer for two diagonals. `least_squares` uses it too.
- `qr` was close to NumPy and is unchanged. Small matrices still go to blood-numerics: below 16 rows for `solve`, 20 for `cholesky`, 17 for `eigen_symmetric` and 33 for `svd`.
  There the processor cycles are within 1% of before, or up to 6% fewer for `cholesky`.
- Tall matrices gain too. In processor cycles, `svd` of 2000 × 50 takes 0.63 of the old count and `least_squares` of 1000 × 200 takes 0.44.

### What did not work

- **The first divide and conquer lost digits.** A matrix with columns of size 1 to 1e-40 has singular values that are known to all digits. The old code found them with an error of
  4e-15. The new code had errors above 100%, because it works to the precision of the largest value. Our check divided every error by the size of
  the matrix, so it saw nothing. A Blood test with blocks of different size did. Matrices whose rows or columns differ by more than a thousand times now
  go to blood-numerics, with the old time and the old digits. The check now has such matrices with known values.
- **Very small blocks.** Beside a block near 1, a block near 1e-170 made `svd` fail with `NotConverged`, because squares became zero. Each join now works on numbers near 1.
- **LAPACK's limit for dropping values** is 64 units of precision for `svd`. It gave an error of 1.8 units for a matrix of ones, where the old code had 0.14. With a limit of 8 units it is 0.2.
- **Sizes.** We counted cycles, because another program made the clock unreliable. Applying 64 or 48 mirrors at once was slower than 32. Panels of 16 were slower than 32 for 512 rows of
  `eigen_symmetric` (82 against 77 million cycles). Pieces of 16 rows at the bottom beat 24 and 32: `svd` of 64 rows went from 1.57 to 1.21 million cycles.
- With 512 rows, half of the time of `svd` and `eigen_symmetric` is in the product tile, at about 13 of the 16 operations that a cycle allows. More speed there needs less work and not a faster tile.

### Tests

- `validation/factor.py` compares 3,496 matrices with NumPy: 31 square sizes around every block edge and 15 other shapes, in f32 and f64. They are random, badly conditioned up to
  1e12, graded, of half rank, with equal or nearly equal values, glued Wilkinson matrices, blocks of very different size, and scaled from 1e-300 to 1e300. It measures residuals,
  orthogonality and values.
- From 33 rows on, the largest error was 0.8 units, against 0.7 for the old code on the same matrices. A unit is the precision times the longer side, relative to the size of the
  matrix. Small singular values of scaled matrices had 2.9 units in both. Old and new code refuse the same matrices.
- 29,184 more matrices from 12 other seeds gave no failure and at most 1.02 units, except for one comparison with NumPy. There our residual and vectors were good to rounding, so
  the error is in NumPy's values. For one matrix of the main check NumPy returns NaN, and we skip that comparison.
- We planted 33 faults. Three passed at first: two in the lengths of very small vectors, and one that only cost time. Each now has a direct test. All 33 are caught.

- By hand, 29 kinds of f64 matrices each of 257 × 257, 512 × 512 and 600 × 300: at most 0.71 units, and the same matrices refused as before. The product of the `svd` factors of a matrix of
  ones is further from the matrix than before, 0.11 units against less than 0.02. That comes from the limit of 8 units of precision for dropping values.

Not checked: Linux, Intel and AMD processors, and sizes above 600 rows.

## Faster batch and layer normalization (#174)

`Graph.batch_norm` and `Graph.layer_norm` now share one graph step with its own rule, in [batch_norm.blood](../src/batch_norm.blood). It replaces the chain of
older operations and the copies into rows and back. The times above for batch normalization are out of date.

### Decisions

- **One rule.** With r = 1 / sqrt(variance + epsilon) and values y, the slope t of y becomes r (t - mean(t) - y mean(t y)). That needs two sums for each group.
  The formula is symmetric, so the slope of a slope uses the same step. The rest of its rule is made of older graph steps. Derivatives of any order work.
- **No permuting.** Neighbouring axes of the same kind are joined. A row of the array then holds either one element of many groups or many elements of one group,
  and there is one loop for each.
- **Three passes over the values.** The first gives the mean. The second adds the distances from it and their squares, and gives both variances. The third writes
  the result. The mean is rounded, and the second pass also finds what the rounding lost. So close values beside a large mean keep their digits.
- **Compensation stays** for f64. f32 values are added in f64 without it, as in other sums.
- **Wide groups are looked at only when needed.** A variance above 1e30, an infinity or NaN sends one group to the careful code, which scales it as before. Ordinary
  groups pay nothing for it.
- **`layer_norm` uses the same step.** We first left it alone. Its code had not changed, but in some programs it then took up to 23% longer in f64, for rows of three
  values. We did not find out why. Sharing the step removes the old code and takes less time in all our measurements. The last bits of its results can differ.

### Unsuccessful

- Measuring distances from the first element of each group makes constant groups exactly zero without more thought. But the returned mean was then less accurate
  for f64 values around zero, with an error of 7e-16 of the largest mean instead of 3e-17. The compensated sum has no such loss, and constant groups are exactly zero too.
- Scaling a group by its largest value, and not by its spread, turned a constant group of the largest number into NaN, because epsilon became zero.
- Forcing `center_of` inline did not remove the slowdown of the old `layer_norm`.

### Checks

- We compared the old and the new code with decimals of 60 digits: 300 values in each of five groups, eight kinds of data, groups as columns and as rows. The largest errors,
  relative to the largest number of each result, were:

| | f64, before | f64, now | f32, before | f32, now |
|---|---:|---:|---:|---:|
| Values | 1.9e-16 | 1.9e-16 | 1.1e-7 | 4.9e-8 |
| Slopes | 3.5e-16 | 3.0e-16 | 1.7e-7 | 7.9e-8 |
| Mean | 8.0e-17 | 8.0e-17 | 4.4e-8 | 4.4e-8 |
| Variance | 1.9e-16 | 2.7e-16 | 5.3e-8 | 5.3e-8 |

  The f32 variance of values near 1e20 is not counted. It is infinite in f32, before and now.

- `validation/pytorch.py` passes unchanged, with the same largest errors. New tests cover long rows and columns on any axis against plain loops, strided inputs, third
  derivatives, constant groups of 2 to 69 elements, hard groups side by side, and groups that `where` leaves out of first and second derivatives.
- We planted 33 faults. At first seven passed all tests. Six of them have a test now. The last one changes nothing: the values and r always depend on the same input,
  so asking about one of them is enough.

### Times

µs for a loss and its slopes on an Apple M4, Blood 0.0.28, `hematite.Portable` on one thread. Best and median of 21 runs, and the lowest of four such measurements. Old and
new programs took turns. The first two rows are from `benchmarks.layers.main`, and the others from a program that we did not keep, with 15 runs.

| Layer | f64, before | f64, now | f64 formula | f32, before | f32, now | f32 formula |
|---|---:|---:|---:|---:|---:|---:|
| Batch, 1024 rows of 256 | 5,820 / 5,960 | 1,338 / 1,377 | 2,111 / 2,287 | 5,314 / 5,474 | 744 / 767 | 1,090 / 1,143 |
| Batch, 64 images, 16 channels, 32 × 32 | 22,438 / 22,729 | 5,809 / 6,095 | 15,115 / 15,684 | 19,902 / 20,534 | 3,214 / 3,296 | 10,855 / 11,001 |
| Batch, 65,536 rows of 3 | 4,594 / 4,689 | 3,736 / 3,813 | | 4,151 / 4,224 | 2,159 / 2,170 | |
| Batch, 8 rows of 4 | 5.3 / 5.6 | 2.0 / 2.1 | | 5.3 / 5.4 | 1.9 / 2.0 | |
| Layer, 1024 rows of 256 | 3,967 / 4,066 | 1,323 / 1,357 | | 3,017 / 3,082 | 741 / 748 | |
| Layer, 65,536 rows of 3 | 6,755 / 7,009 | 5,676 / 5,794 | | 5,833 / 5,887 | 2,518 / 2,605 | |

Batch normalization now takes 0.30 to 0.68 times the time of the plain formula, by the medians. The limit was 1.5. Groups or rows of only a few neighbours gain least, because
they are added one value at a time. The time for rows of three also changes by up to a factor of two with the order of the calls in a program.

## 2027-01-01 · Direct paths for `pow(2.0)`, `pow(1.0)` and `pow(-1.0)` (#40)

`map_math` in `src/math.blood` now handles exponents `2.0`, `1.0` and `-1.0` directly in the element type instead of running the general `Power` curve (`exp(exponent * log(x))`):

- `pow(2.0)` computes `x * x` with `std.simd.f64x4` / `std.simd.f32x8` into a stack scratch buffer copied via `copy_from_slice` (avoiding a zero-fill pass).
- `pow(1.0)` returns `v.to_tensor()`, copying every bit unchanged (including signed zeros and NaN payloads).
- `pow(-1.0)` computes `1 / x` with the same SIMD layout in the element type.
- All other exponents stay on `curve(v, power(exponent, single))` unchanged.

### Numerical change

For `f64`, `pow(2.0)` now matches `x * x` bit for bit, which is the correctly rounded square and can differ in the last bit from `exp(2 log(x))`. For `f32`, `pow(2.0)` and `pow(-1.0)` now compute directly in `f32` instead of widening to `f64`. `pow(1.0)` copies input bits verbatim.

### Measurements

Linux 6.12 x86_64 (QEMU Virtual CPU, 1 thread), Blood 0.0.28 release, 1024 × 1024 values, best of 7 calls (same machine before and after):

| Call | Before | After | Speedup | NumPy 2.5.4 `np.power` |
|---|---:|---:|---:|---:|
| `f64 pow(2.0)` | 12,661 µs | 1,242 µs | 10.2× | 2,567 µs |
| `f64 pow(1.0)` | 13,441 µs | 1,119 µs | 12.0× | 2,242 µs |
| `f64 pow(-1.0)` | 13,193 µs | 1,182 µs | 11.2× | 2,190 µs |
| `f32 pow(2.0)` | 7,937 µs | 193 µs | 41.1× | 1,225 µs |
| `f32 pow(1.0)` | 7,763 µs | 176 µs | 44.1× | 1,193 µs |
| `f32 pow(-1.0)` | 7,336 µs | 193 µs | 38.0× | 1,335 µs |
| `f64 pow(3.0)` (control) | 13,002 µs | 12,689 µs | 1.0× | — |
| `f32 pow(3.0)` (control) | 7,689 µs | 7,451 µs | 1.0× | — |

On the same run, `f64 to_tensor` took 1,075 µs, `f64 mul(x,x)` 1,321 µs, `f32 to_tensor` 189 µs and `f32 mul(x,x)` 371 µs.

Not checked: OpenBLAS-dependent targets (`validation.compare`, `examples.threads`, `benchmarks.main`), macOS/Apple Silicon, and ARM64.

## 2026-12-31 · Graph rules for hyperbolic and inverse trigonometric math

- Added graph methods for the six elementwise math functions. Their backward
  rules use ordinary graph operations, so higher derivatives use the same rules.
  Inverse sine and cosine use `sqrt((1 - x) (1 + x))` in the denominator, which keeps its digits close to an endpoint; this gives the
  documented infinite slope at the endpoints and NaN outside the domain.
- Added finite difference checks for first and second derivatives, and
  independent NumPy gradient comparisons in both element types. The checks use
  moderate inputs inside the inverse trigonometric domain.

## 2027-01-01 · Stacks of matrices (#176)

`solve`, `inverse`, `cholesky`, `qr`, `svd` and `eigen_symmetric` take any number of leading axes. [The API](API.md#stacks-of-matrices) has the rules, and
[the table](../benchmarks/README.md#stacks-of-matrices) the times.

### Decisions

- **The rules of NumPy 2 for right sides.** Only a `b` with one axis is a vector. NumPy 1 guessed from the number of axes, so the meaning of `[3, 3]` depended on `a`.
- **Small matrices are factored in place.** `solve` and `inverse` below 16 rows and `cholesky` below 20 now run in [factor.blood](../src/factor.blood), with the steps of
  blood-numerics. Those calls took memory for each matrix, which was most of the time for 3 rows. A test compares the bits of both for generated matrices.
- **One factorization for each matrix of `a`** in `solve`, also when many right sides share it.
- **Larger matrices are loaded one at a time** in `solve` and `inverse`, so a stack does not need a second copy of everything.
- **One bad matrix refuses the call.** A result with NaN for that matrix would hide the error.
- **An empty stack does no work**, so a singular matrix that no right side uses is not reported. A system without columns is still checked, as before.
- **The graph refuses stacks**, with the same errors as before. Its gradient rules know one matrix, and would have been wrong without notice.

### What did not work

- We first copied the whole stack to f64 for every function. With 32 rows, `solve` and `inverse` then took about 4% longer than a loop, because of the new memory.
- The code for stacks made single calls on 3 and 4 rows up to 16% slower, by 10 to 40 ns. One matrix now skips the work on leading axes.

### Tests

- Generated stacks with up to three leading axes, in f32 and f64, are compared with single calls bit for bit: gaps, offsets, reversed and exchanged axes, axes of length one,
  broadcasting, and sizes around every change of method. Gaps hold NaN, so a wrong read is refused.
- The old and the new version gave the same bytes for `solve`, `inverse`, `cholesky`, `eigen_symmetric` and `svd` of 528 single inputs, errors included.
- `validation/linear.py` compares 160 stacks with NumPy, empty ones included. The largest error is 1.3 units of precision times the longer side and the condition number.
- We planted 31 faults in the final code. One passed: a single singular matrix without right sides was accepted. Three passed in an earlier version: a wrong scale,
  right sides given to the wrong large matrix, and a pivot whose inverse is infinite. Each has a test now, and all are caught.

### Times

On an Apple M4, no stack took more than 1.01 times the loop or 1.84 times NumPy, by the medians. That largest ratio is `qr` with 32 rows, whose code has not changed.
Single calls took between 0.70 and 1.03 times the time of before, except `qr` of one 4 × 4 f64 matrix. It took 8% longer in one program and the same time in another, with the same code.

Not checked: Linux, Intel and AMD processors, and the time of stacks with more than 32 rows or with strides.

## 2027-01-01 · Blood 0.0.30

Blood 0.0.29 rejects `pub impl`, so v0.5.1 and older do not compile on it or on 0.0.30. v0.5.2 is v0.5.1 with the word `pub` removed
in two places. Its 405 tests and the consumer check pass on 0.0.28 and 0.0.30 on an Apple M4.

`main` now pins 0.0.30. One example had to change: 0.0.30 refuses `for t in done { views.push(t.view()) }`, because the view would outlive
the borrowed loop element. Indexing the list, `done[i].view()`, is accepted. All other code stays as it was.
On ARM, Blood now needs Clang 18 or newer, or Apple Clang 17 or newer. CI already used Clang 18 on Linux.

The direct paths for `pow` were also timed on an Apple M4 with Blood 0.0.28, one pass of `benchmarks/survey.py`. `pow(2.0)` takes these shares of
NumPy's time: 0.19 and 0.22 with 8 × 8 values in f32 and f64, 0.07 and 0.11 with 128 × 128, and 0.08 and 0.21 with 1024 × 1024.

`benchmarks/pull_request.py` cannot compare two commits that pin different Blood versions, because one Blood refuses the locked packages of the
other. It now says so and stops. The speed of 0.0.30 against 0.0.28 is not measured yet.

v0.2.0 does not compile on 0.0.30 either, so `validation/migration.py` now compares with its recorded output, in `validation/v0.2.0-output.json`.

## 2027-01-01 · Equations near the limits of f64

An independent review found three failures. NumPy gives finite and correct answers for each.

- **`solve` gave infinity.** The matrix 2^100 was scaled to 1, and the right side 2^1023 was not. The answer overflowed before it was scaled back.
- **`solve` and `inverse` said `Singular`** for a diagonal with 2^600 and 2^-600. Scaling turned the small pivot into zero.
- **`least_squares` gave infinity.** The product with the left vectors overflowed before the division by the singular values.

We looked for the same pattern elsewhere. `determinant` had it: 2^600 · 2^600 · 2^-600 · 2^-600 gave infinity. `solve` below 16 rows also multiplied by the inverse of a pivot,
which is infinite below 2^-1024. `cholesky`, `svd`, `eigen_symmetric` and `qr` passed the checks below at every scale.

### Decisions

- **A matrix of equations is scaled only near the limits.** Elimination never multiplies two values of the matrix with each other, so most matrices need no scaling.
  This alone fixes the first two failures, and it is simpler than a second try without scaling. Matrices below 1e-10 still grow to a size near 1, which loses nothing.
- **From 1e289 on, a matrix or right side is divided by 2^64**, so that sums do not overflow. This is skipped when a value is below 1e-150. Then the call does what NumPy does.
- **A small right side grows by the same power as its matrix.** The answer then needs no scaling back.
- **Scaling back happens once, by the combined power.** The old code used two steps, which could round a subnormal result twice.
- **`determinant` keeps powers of two apart.** It overflows or underflows only when the result does. Below 16 rows it now uses the elimination of this package.
- `svd` and `eigen_symmetric` keep their own scaling, because they do multiply values of the matrix with each other.

### What did not work

- We first scaled each right side to a size near 1. With a small pivot, the answer then overflowed before it was scaled back. Dividing a matrix with a small pivot had the same problem.
- A look at each right side made stacks of 3 × 3 systems 8% slower, by 8 ns for each. One look at all of them costs nothing we could measure.

### Tests

- `src/range_tests.blood` has exact answers for each failure around every change of method. All six of its tests failed before the change. In f32 the three failures do not occur,
  because the work is in f64. Tests at the ends of f32 keep it so.
- `validation/linear.py` checks 3,020 answers at scales from 2^-1000 to 2^1000, with a power for each column in `solve`, `inverse` and `determinant`. The exact scaling is known, and
  NumPy must agree where it is finite. The largest error is 2 units, with a limit of 10. The file takes about 4 seconds. It also refuses NaN now, which it did not see before.
- 144 inputs for `solve`, `inverse`, `cholesky`, `eigen_symmetric` and `svd` and 80 for `least_squares` and `determinant`, at scales from 2^-300 to 2^300, gave the same bytes as before.
- We planted nine faults. One passed: a very small right side that did not grow with its matrix. It has a test now, and all are caught.

### Times

On an Apple M4, medians of three runs, old and new program in turn. Stacks of `solve` and `inverse` took between 0.97 and 1.02 times the time of before. Single calls from 4 to 512 rows took
between 0.96 and 1.05 times. In the other program, single calls of `solve` with 3 and 4 rows took 5% longer in f32, and up to 9% less time in f64. The code for both types is the same, so we take
this for the placement of code in the program. In a changed copy of the benchmark, `determinant` took between 0.85 and 1.03 times the time of before, and `least_squares`
between 1.00 and 1.04 times, from 4 to 256 rows.

### Coverage of the review, and known limits

The review compared gradients with 3,000 cases at 100 digits, 640 layer cases, 3,496 single matrices, 61,560 points of six functions and 4,158 powers. It did not cover stacks, PyTorch or speed.
Two of its findings stay as they are, because the direct formula in NumPy does the same. The gradient of `atan` at 2^512 is 0 when its weight is near 2^1023, where the exact value is 0.5.
`batch_norm_saved` gives infinity when a value minus its mean is out of range, even if the result after the division would fit.

## 2027-01-01 · The speed record compares with v0.5.2

`make benchmark` runs on `main` only, so the pull request for Blood 0.0.30 did not show that it failed: it rebuilt v0.3.0, which newer Blood refuses.
It now rebuilds v0.5.2 and changes only the pin of the Blood version there. Both sides use one compiler, so the ratios show our own changes.

### Blood 0.0.30 against 0.0.28

Fastest of 20 to 25 samples on an Apple M4, one thread, in µs. Other programs were running, so differences under about 10% mean nothing.

| Work | Code | 0.0.28 | 0.0.30 |
|---|---|---:|---:|
| `blas.Ref`, 512 rows | v0.5.2 | 243,426 | 18,764 |
| Sum, 1024 × 1024 | v0.5.2 | 838 | 1,458 |
| Sum, 1024 × 1024 | `main` | 263 | 260 |
| `exp` loop, f64 | plain Blood | 2,301 | 1,523 |
| `log` loop, f64 | plain Blood | 4,362 | 3,496 |
| `sin` loop, f64 | plain Blood | 3,559 | 3,556 |
| `cos` loop, f64 | plain Blood | 3,413 | 3,597 |
| `exp`, f64 | `main` | 1,050 | 989 |
| `log`, f64 | `main` | 1,876 | 1,805 |

- **Blood's reference product is about ten times as fast.** Our comparisons with it were true for 0.0.28 only, and now say so. The same holds for the plain
  loops with `exp` and `log`.
- **Sums of v0.5.2 take 1.7 times as long on 0.0.30.** Why was not studied. The lanes of `main` are not affected, so v0.6 solves it.
- Rows, columns, reversed and copied arrays of `main` stay within 4%.

## 2027-01-01 · Calling array methods on tensors (#185)

We tried small owner and borrowed window types outside Hematite with Blood 0.0.30.

- An explicit conversion works. Blood did not insert it for a missing method. It reported `dot_call`.
  A method on a type parameter with a trait bound gave the same error at the concrete call.
- A trait default worked. The ownership check still refused to return a window into a temporary.
  But a generic method like `convert` gave `not_built_yet`. A default also needs a second body to
  call the existing kernel. Moving the kernel into the trait would change existing qualified calls.
  This compiler has no `blood doc`. Its `blood show --sig --docs` found the default on the trait only.
- A plain `@derive` on the example trait lacked a deriver. Blood rejected a `macro` declaration as syntax.
- A `Self` argument refused mixed inputs with `type_mismatch`. A separate type parameter bounded by
  a reading trait accepted both. That changes explicit type arguments. Returning a new view from a
  borrowed view would also need to duplicate its layout. To support both efficiently we would need
  a way to lend an existing view to the kernel and preserve calls such as `View.add<f64>`.

So we generate the Tensor methods from `blood map`. They borrow through `view()` once and pass all
arguments to the same code. The compiler shows the signature and description under either type.
Run `python3 validation/documented.py --write-tensor-calls` after adding a View method. The docs
check compares the whole file and both method lists. It still checks descriptions and API names.

Existing Tensor methods keep their meaning, including mutable reshape and the plain slice result.
Only a view stores strides. Returning a slice of temporary strides would dangle, so a tensor returns
an owned vector. A slice of the elements can still borrow the tensor. We test a temporary consumed
in the same expression. A separate consumer must fail with `view_escapes` when it returns that slice.

### Measurements on Apple M4

Blood 0.0.30 and NumPy 2.6.0, under the shared timing lock. The base was `9139fbd`.

- Six release builds of each small probe, alternating order, took a median 171 ms for the explicit
  view and 170 ms each for the trait and the forward. The rejected designs did not compile.
- Three fresh exports per version shared Blood's object cache. The median release build of
  `examples.main` took 0.31 s both ways. Native test emission summed over cohorts
  (`BLOOD_TEST_PROFILE=1`) took 341 ms before and 289 ms after. The first changed build took
  936 ms with cache misses. Native tests including execution took 12.30 s and 11.86 s.
  These are warm comparisons. They do not measure a clean compiler cache.
- One pass of `benchmarks/survey.py` each way gave a median after/before ratio of 1.001 across
  330 cases. Six were over 1.10 and 18 below 0.90. The survey binaries were byte for byte identical.
- The survey uses views. We also timed the f64 cosine, scale and shift chain in a release consumer.
  We alternated the order, discarded two warmup pairs and kept ten pairs. Median time ratios for
  direct calls over explicit views were 1.004 at 8 × 8, 1.002 at 128 × 128 and 0.995 at 1024 × 1024.

## 2027-01-01 · Whole programs as fast as NumPy (#184)

In our own trial, a coding agent ported twelve NumPy programs to Hematite with only the documentation. They are now [a benchmark](../benchmarks/programs/README.md), with generated inputs and a check of the results.
Median µs of one call, Apple M4, one thread, Blood 0.0.30, NumPy 2.6.0 with Accelerate. Before is `9139fbd`. Each ratio is against NumPy in the same run.

| Program | Before | Ratio | Now | NumPy | Ratio |
|---|---:|---:|---:|---:|---:|
| spectrogram | 262.9 | 2.26 | 233.5 | 114.6 | 2.04 |
| resample | 188.1 | 1.22 | 66.9 | 145.5 | 0.46 |
| components | 87.6 | 1.63 | 83.6 | 58.3 | 1.43 |
| logistic | 1,545.0 | 1.80 | 335.0 | 869.9 | 0.39 |
| eliminate | 114.0 | 0.31 | 80.9 | 364.6 | 0.22 |
| ratings | 844.9 | 1.59 | 563.0 | 554.0 | 1.02 |
| options | 3,562.3 | 1.30 | 3,086.8 | 2,782.4 | 1.11 |
| edges | 373.7 | 1.33 | 271.0 | 280.0 | 0.97 |
| nearest | 141.3 | 1.45 | 93.1 | 98.0 | 0.95 |
| clusters | 1,180.0 | 0.78 | 876.0 | 1,511.9 | 0.58 |
| chain | 9.6 | 0.36 | 8.6 | 26.8 | 0.32 |
| kalman | 2.8 | 0.02 | 2.8 | 123.7 | 0.02 |

The median ratio went from 1.32 to 0.77. The issue says 1.77. It took the best of five calls after one warm-up, and we take the median of many calls.

The ported `eliminate` used `compare` and `where` to skip rows. Ours subtracts in place with `apply`, which the API documents and which gives the same result.
So part of its lower time comes from the program, and its "Before" has this change already. The cost of `where` belongs to #36.

### Where the time went

Samples of `blood profile`, and single steps timed against NumPy.

- **spectrogram:** copying the windows with `assign` takes 105 µs, and NumPy's copy 3 µs. `hypot` took about 20%. `rfft` takes 44 µs against 28. `log` is equal.
- **resample:** 77% was the binary search of `interp`, although the grid is in order.
- **components:** `where` takes 33 µs against 4.5. The product of the table with itself took 13 µs against 2.
- **logistic:** packing for products with one column. `pack_left` took 39% and the tile 30%.
- **ratings:** `pack_left` took 28%, the tile 22%, arithmetic 17% and returning memory to the system 12%.
- **options:** `maximum` takes 1,214 µs against 132, because the processor guesses wrong which value is larger. An array minus a row took 540 µs against 225. `stddev_axis` takes 845 µs against 1,117.
- **edges:** 56% was `hypot`.
- **nearest:** at least 37% was the product.
- `eliminate`, `clusters`, `chain` and `kalman` were faster than NumPy already.

What we suspected, and what we found:

| Suspect | Finding |
|---|---|
| Pages touched for the first time | No. Neither library has a page fault after the first call. |
| Memory for temporary arrays | Small. System time is at most 6%. |
| Views of small arrays | Small. |
| Mean and sums of rows | 7.4 µs against 5.9. This is #42. |
| `rfft` of short rows | 1.6 times NumPy's time. Not changed. |
| `interp` in order | Yes, the largest cause in `resample`. |
| Matrix times vector | Yes, the largest cause in `logistic`. |

### Changes

Times of single steps in µs, before, now, and NumPy.

- **A matrix times a vector has its own loop**, without packing, for 8 rows or 16 neighbours at once: 12.4, 2.2, 3.1. Transposed: 12.7, 1.35, 1.9.
- **Products with up to 32 columns read the left matrix where it is.** Packing it costs more than it saves there. If the right matrix fits the second cache, tiles go along the rows of
  the result. Packing is faster too, and so is filling the result with zeros. 64 × 8 times 8 × 1024: 71, 37, 8.6.
- **Arithmetic with a row or a column** chooses its loop once and not in every row: 540, 263, 225 for a column minus a row.
- **One number on the left**, as in `1 / x`, no longer fills the result first: 0.71, 0.41, 0.47.
- **Two dense arrays into an existing one have their own loop again.** The first version of this change kept them in the loop with the row and column cases. The Linux machine measured 1.20 times the
  time of before for 128 × 128, and the M4 1.3 to 1.4. The machine code had two more length checks for every four values. The loop now cuts both inputs to the length of the output first,
  which leaves fewer checks than before the change: 1.80 µs before and 1.40 now at 128 × 128 on the M4.
- **`hypot` takes four pairs at once**, with the steps of Blood's function. Unusual values go to that function. 215, 142, 95 for the image.
- **`interp` tries up to four lines beside the last one** before it searches: 123, about 30, 75.

All results keep their bits. Each sum adds its products in the same order and is split at the same places.

### What did not work

- A search in a window of 16 lines made `interp` only 10 to 15% faster.
- Four steps and then that window made `interp` in random order take 1.5 times as long, and 1.6 times with steps of 20 lines. Now the distance is checked first.
- Filling every result with zeros in one go made products of 1 to 3 rows slower. Results under 16 values keep the old loop.

### What is slower

- `interp` takes 3 to 5% longer in random order, 6 to 9% with steps of 20 lines and 3% with steps of 200.
- In `benchmarks/survey.py`, `abs`, `sqrt` and `clip` in f32 take 1.12 to 1.25 times as long, and `cumsum` of rows in f64 1.2 to 1.37. Their code has not changed. In a smaller program they take the
  same time before and after, so we think that the place of the code in the program causes it. We have not proved that.
  A second run by the reviewer, with only seven functions in the program and old and new in turn, gave 0.97 to 1.06 for all of them.
- `benchmarks/products.blood` shows products of 1 to 3 rows 1 to 5 ns slower. In another program they are within 0.6 ns, and `matmul` takes the same time. Products of 4 to 512 rows take 0.65 to 1.04 times the time of before.
- Factorizations, stacks, FFT and the other functions have a median ratio of 1.00.

### What prevents the rest

- **The spectrogram is the only program above 1.5, because of `assign` (#37).** With a plain loop for that copy it took 131 µs, 1.13 times NumPy's time.
- `components` waits for `where` (#36), and `options` for `maximum` (#38). Contributors were offered these three tasks, so we left that code alone.
- **NumPy stays faster at products of small matrices**, by up to 4.3 times here, because Accelerate uses the matrix hardware of the processor. It is also faster at `hypot` and `rfft`, by about 1.5 times.

### Tests

- Generated tests compare every way through a product, `hypot` and broadcast arithmetic with one value at a time, bit for bit: gaps, offsets, reversed and repeated axes, empty arrays, tails, NaN and infinity.
- The old and the new library gave the same bits for 6,000 random rounds of products, arithmetic, `hypot` and `interp` in f32 and f64. The payloads of NaN were not compared.
- We planted 14 faults. One changes no result. Three passed at first: two limits of `hypot`, and a vector with more than 256 products. Two new checks catch them, and the other ten were caught at once.

Not checked: Linux, Intel and AMD processors, several threads, and the programs in f32.

## Short real Fourier transforms (#191)

On 128 rows of 64 to 1024 values, `blood profile --release --sample --lines` put 40% of samples in
`four_pass`, including its loads and stores. Four rows already ran together. Now each bin holds
both parts of those four values. One index reaches both parts. The first two radix-four passes
have fixed strides. The inverse multiplies by the exact reciprocal of a power of two.
The general code handles leftover rows and takes over at the first group with a nonfinite sum.

Removing the input slices in `four_pass` took f64 forward time at 1024 from 184 to 199 µs.
Keeping a table of four copies of each root took 149 µs against 134 with roots read as needed.
Combining the last four and two into one pass took 138 µs. I dropped all three.
The new path still packs and unpacks rows and handles the real split separately.
In a second profile the split took 31% of samples and the radix-four passes took 41%.
Lengths 64, 256 and 1024 need an extra radix-two pass. Other lengths with odd factors
keep the general code. It can take a full complex transform for odd lengths.

### Time for 128 rows

Microseconds on an Apple M4 with one thread, Blood 0.0.30 and NumPy 2.6.0.
[Program](../benchmarks/fourier.blood) and [NumPy comparison](../benchmarks/fourier.py).
Median of three runs of 15 samples each. The two Blood builds took turns.
Each call includes the plan and the result arrays.

| Type | Length | rfft before | After | NumPy | irfft before | After | NumPy |
|---|---:|---:|---:|---:|---:|---:|---:|
| f32 | 64 | 10.9 | 7.5 | 12.7 | 11.2 | 7.8 | 9.6 |
| f32 | 128 | 20.9 | 15.7 | 19.6 | 20.2 | 15.1 | 17.4 |
| f32 | 256 | 44.5 | 33.1 | 35.7 | 42.9 | 31.3 | 32.2 |
| f32 | 512 | 84.2 | 64.3 | 77.7 | 81.3 | 62.0 | 64.7 |
| f32 | 1024 | 184.5 | 138.1 | 168.0 | 179.7 | 136.1 | 126.8 |
| f32 | 255 | 101.3 | 101.0 | 58.1 | 104.4 | 104.3 | 43.2 |
| f32 | 1000 | 211.7 | 215.4 | 180.7 | 207.1 | 210.9 | 131.0 |
| f32 | 1009 | 1803.9 | 1879.0 | 1334.4 | 1824.6 | 1872.4 | 763.6 |
| f64 | 64 | 12.0 | 8.2 | 10.0 | 11.4 | 8.3 | 12.9 |
| f64 | 128 | 20.9 | 15.0 | 15.6 | 19.8 | 14.9 | 23.2 |
| f64 | 256 | 44.5 | 31.8 | 28.1 | 42.3 | 30.9 | 43.6 |
| f64 | 512 | 83.7 | 62.6 | 63.5 | 79.8 | 61.8 | 90.0 |
| f64 | 1024 | 183.6 | 134.7 | 138.1 | 177.8 | 137.1 | 211.8 |
| f64 | 255 | 100.1 | 101.3 | 50.6 | 104.1 | 104.0 | 65.8 |
| f64 | 1000 | 210.8 | 210.6 | 151.4 | 205.1 | 204.4 | 212.3 |
| f64 | 1009 | 1809.0 | 1808.4 | 1310.6 | 1825.8 | 1835.7 | 1386.9 |

Of the 20 power-of-two cases, two still took longer than NumPy.
They were f64 `rfft` at 256 and f32 `irfft` at 1024. The other lengths in the table
were also slower than NumPy except for f64 `irfft` at 1000.
I did not time every length, stepped inputs, other processors or the full spectrogram.

The largest slowdowns in the first run were f32 `fft` and `ifft` down 1024 × 1024 columns,
37% and 23%. Neither calls the new code. I repeated the column and single 1048576-value
cases separately, with four alternating pairs. The column times were 4009 to 4142 µs
and 3988 to 4075 µs. No case in that repeat was over 3.4% slower.

### Accuracy

The old and new programs wrote identical bytes for 288 arrays. They covered both axes,
both types and 36 lengths from 1 to 2048, including 2, odd lengths and primes.
Half the arrays included NaN and infinities. Empty axes still give `EmptyInput`.
For one finite line per case I checked up to 33 evenly spaced outputs against 200-bit sums.
Errors are in units of the input norm times 2^-53 or 2^-24. For the inverse I used
the whole mirrored spectrum and divided the norm by the length.

| Type | rfft before | After | irfft before | After |
|---|---:|---:|---:|---:|
| f32 | 2.11 | 2.11 | 2.89 | 2.89 |
| f64 | 8.15 | 8.15 | 11.39 | 11.39 |

The generated test compares each row with a separate transform, bit for bit.
It includes negative steps, offsets, tails and independent inverse inputs.
It caught a wrong root, a wrong inverse scale and a read from column zero in every block.

## Fourier transforms with mixed factors

On 128 rows at lengths 255, 1000 and 1009, `blood profile --release --sample --lines`
attributed 44.5% of samples to four-lane operations. Loads in `prime_group` alone took 9.8%.
Each packed bin now holds both parts of four lines for passes of 2, 3, 4 and 5.
A final 7 or 17 reads a small table of roots in product order. For a large prime,
the first and last chirp products happen while copying. The padding length stays the same.
The general packed path uses two extra arrays of four lanes for input and output.
It handles pass lengths from 64 to 4096. Leftover lines still use the original passes.

Real rows with lengths divisible by eight from 64 through 1024 and factors up to five
can go straight into packed bins. At 1000, packing after a copy took 209 µs for f64
`rfft`. Packing directly took 152 µs in that trial. Moving the loop over roots outside
the loop over bins at 255 took 110 µs against 101 before. I dropped that order.
Sharing the mixed passes with short powers of two cost about 5% on the inverse at 1024.
I kept the separate power-of-two passes. Pairing two real lines into one complex
transform would mix their rounding errors. Odd lengths still do a full complex transform.

### Time for 128 rows with mixed factors

Microseconds on an Apple M4, one thread, Blood 0.0.30 and NumPy 2.6.0.
[Program](../benchmarks/fourier.blood) and [comparison](../benchmarks/fourier.py).
Median of three alternating runs per Blood build, each with 15 samples.
NumPy used one run of 15 samples. Times include the plan and the result arrays.

| Type | Length | rfft before | After | NumPy | irfft before | After | NumPy |
|---|---:|---:|---:|---:|---:|---:|---:|
| f32 | 225 | 82.9 | 76.2 | 34.4 | 86.3 | 79.3 | 30.5 |
| f32 | 255 | 103.2 | 96.5 | 58.3 | 106.3 | 99.8 | 44.0 |
| f32 | 343 | 143.3 | 142.2 | 103.6 | 148.7 | 146.5 | 68.2 |
| f32 | 600 | 123.9 | 86.3 | 99.3 | 120.7 | 84.2 | 79.1 |
| f32 | 1000 | 212.6 | 148.3 | 183.2 | 207.2 | 146.1 | 134.3 |
| f32 | 1009 | 1816.5 | 1440.7 | 1368.8 | 1836.1 | 1457.6 | 707.4 |
| f64 | 225 | 81.5 | 75.5 | 27.8 | 84.3 | 79.1 | 42.7 |
| f64 | 255 | 100.1 | 95.6 | 50.7 | 103.4 | 99.1 | 67.3 |
| f64 | 343 | 140.5 | 140.5 | 82.1 | 145.7 | 145.7 | 109.0 |
| f64 | 600 | 122.0 | 85.2 | 82.6 | 117.6 | 83.5 | 117.5 |
| f64 | 1000 | 210.8 | 146.1 | 154.3 | 204.6 | 145.3 | 214.6 |
| f64 | 1009 | 1816.3 | 1450.5 | 1367.1 | 1844.5 | 1461.8 | 1459.8 |

At 1000 both forward types beat NumPy. The f32 inverse still took 9% longer.
At 1009 both forward types and the f64 inverse were within 1.2 times NumPy.
The f32 inverse took 2.06 times as long. At 225, 255 and 343 NumPy was faster
in both directions. Three passes of seven at 343 still use the original code.

For 128 f64 rows at 1009, `fft` went from 1811 to 1438 µs and `ifft` from 1812
to 1445 µs. Down 128 columns they went from 1841 to 1473 and 1829 to 1484 µs.
The largest increase for a matrix was 2.6% for f32 `ifft` down 128 columns at 1000.
Single lines still use the same arithmetic but often took a little longer.
The largest increase was 5.1% for f32 `irfft` at 1009, from 26.9 to 28.2 µs.
Moving the choice of passes into a shared inline function did not help. In one pair
of runs the single f32 inverse at 1009 took 28.7 µs against 27.0 before. I dropped it.

### Accuracy for mixed factors

The two builds gave identical bits for the first row of eight for `rfft` and `irfft`.
The inverse inputs were independent. I checked both types at lengths 1 through 300,
343, 600, 1000, 1009, 1024 and 1536. I compared up to 17 evenly spaced outputs per
transform with direct sums at 70 decimal digits. The unit is the input norm times
2^-24 or 2^-53. For the inverse I used the full mirrored spectrum and divided by n.

| Type | rfft before | After | irfft before | After |
|---|---:|---:|---:|---:|
| f32 | 2.05 | 2.05 | 2.75 | 2.75 |
| f64 | 8.20 | 8.20 | 12.06 | 12.06 |

The generated tests compare all four calls with individual lines on both axes.
They caught an incorrect sine sign, a wrong root stride and a missing factor of two
in the inverse. I did not time stepped views, every length or other processors.

## 2027-01-01 · Everyday functions measured again (#193)

The [31 December survey](../benchmarks/results/apple-m4-survey.json) used `fc5b501` and Blood 0.0.28.
Since then, `d53a955` wrote conversions and scalar arithmetic in one pass.
`42609ae` batched normal draws and copies. `99006ee` added vector math.
`2adfc21` searched for positions in blocks. The table includes all these changes and a new compiler.
It cannot tell us how much the compiler alone helped.

Median µs per call on an Apple M4. We requested one thread. Before is 31 December.
Now is `787811e` with Blood 0.0.30 and NumPy 2.6.0 on the same machine.
We ran [the survey](../benchmarks/survey.py) twice with `shift` added, once next to `scale` and once at the end.
Each run timed both orders. We pooled the 28 samples per side. The ratio is Now divided by NumPy.
The type is the input type for conversions. The old survey omitted `shift`.

| Function | Type | 128² before | Now | NumPy | Ratio | 1024² before | Now | NumPy | Ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| to f32 | f32 | 4.20 | 1.09 | 1.07 | 1.01 | 261.05 | 60.13 | 58.85 | 1.02 |
| to f32 | f64 | 4.19 | 1.16 | 1.32 | 0.88 | 259.05 | 102.43 | 83.60 | 1.23 |
| to f64 | f32 | 4.30 | 1.82 | 1.63 | 1.12 | 254.76 | 117.75 | 116.30 | 1.01 |
| to f64 | f64 | 4.14 | 1.99 | 1.85 | 1.07 | 255.77 | 129.08 | 131.38 | 0.98 |
| normal | f32 | 177.17 | 72.33 | 39.35 | 1.84 | 11505.40 | 4639.33 | 2607.54 | 1.78 |
| normal | f64 | 171.90 | 59.95 | 60.85 | 0.99 | 11390.12 | 3721.04 | 3830.85 | 0.97 |
| tan | f32 | 150.58 | 23.51 | 37.38 | 0.63 | 9814.06 | 1492.01 | 2354.31 | 0.63 |
| tan | f64 | 150.42 | 47.69 | 48.79 | 0.98 | 9841.15 | 3028.29 | 3101.29 | 0.98 |
| scale | f32 | 4.08 | 1.46 | 1.30 | 1.13 | 188.39 | 81.68 | 67.36 | 1.21 |
| scale | f64 | 7.79 | 1.98 | 2.16 | 0.92 | 389.56 | 135.11 | 140.90 | 0.96 |
| shift | f32 |   | 1.26 | 1.14 | 1.11 |   | 70.72 | 68.30 | 1.04 |
| shift | f64 |   | 1.95 | 2.17 | 0.90 |   | 139.44 | 146.51 | 0.95 |
| pow 3 | f32 | 150.87 | 39.96 | 38.28 | 1.04 | 9489.88 | 2531.98 | 2425.23 | 1.04 |
| pow 0.7 | f32 | 148.46 | 40.15 | 38.33 | 1.05 | 9448.35 | 2526.62 | 2450.38 | 1.03 |
| take rows | f32 | 4.93 | 1.08 | 2.10 | 0.52 | 263.14 | 64.32 | 93.92 | 0.68 |
| take rows | f64 | 5.06 | 1.88 | 4.13 | 0.45 | 270.96 | 133.46 | 205.71 | 0.65 |
| log1p | f32 | 83.27 | 22.45 | 29.29 | 0.77 | 5223.67 | 1416.25 | 1857.18 | 0.76 |
| log1p | f64 | 79.74 | 37.48 | 44.98 | 0.83 | 5255.27 | 2375.73 | 2858.88 | 0.83 |
| argmax | f32 | 15.60 | 1.99 | 6.03 | 0.33 | 991.87 | 116.12 | 366.46 | 0.32 |
| argmax | f64 | 15.52 | 2.57 | 9.73 | 0.26 | 989.13 | 158.21 | 595.62 | 0.27 |
| argmax of rows | f32 | 14.18 | 7.95 | 5.49 | 1.45 | 970.72 | 276.82 | 351.66 | 0.79 |
| argmax of rows | f64 | 14.65 | 6.47 | 7.41 | 0.87 | 1000.05 | 244.09 | 568.77 | 0.43 |
| copy every second column | f32 | 5.57 | 1.61 | 2.29 | 0.70 | 337.97 | 77.53 | 134.52 | 0.58 |
| copy every second column | f64 | 5.54 | 2.12 | 2.37 | 0.89 | 335.83 | 113.73 | 134.61 | 0.84 |

The largest ratio was 1.84 for f32 normal draws. Both types draw pairs of f64 numbers
until a pair falls inside the unit circle. This keeps the seeded sequence and leaves the generator
at the right position. A separate run copied columns with steps -1, -2, 3 and -5.
Those ratios ranged from 1.23 to 1.72. We did not time every stride or other machines.

### Variation between runs

We alternated the original and expanded surveys on the same library. Some medians moved by more than 10%.
For example, the first expanded run took 191 µs to take rows of a 1024² f32 array.
Seven samples took 323 to 590 µs and seven took 57 to 60 µs. The original took 58 µs.
Running that job alone took 63 and 73 µs. We could not explain the two groups.

We ran jobs that rose by more than 10% in separate processes. Some stayed slower.
For 128² f64 values, a plain copy took 2.04 µs alone and 1.34 in the original survey.
A conversion to the same type took 1.96 and 1.38 µs. Both call the same copy.
The library source was identical in all these runs. Timing depended on the program and the run.

No kernel needed a change. We kept the same bits and the same tests.
Three temporary faults failed tests. We halved the factor inside the square root for normal draws,
read consecutive columns for step two and converted the first value of a block for every position.
We removed all three before the full checks.

### What is still above twice NumPy's time

One more pass of the survey on `787811e`, without `shift`. The table gives the largest ratio at 128² and 1024², over f32 and f64. The other 43 of 55 functions are below 2.

| Functions | Largest ratio | Task |
|---|---:|---|
| concatenate rows, columns | 37.6, 20.9 | #37 |
| max, max of rows, max of columns | 27.1, 19.0, 15.6 | #38 |
| compare, where | 23.4, 15.0 | #36 |
| abs, sqrt, clip | 16.4, 8.0, 3.9 | #39 |
| std of rows, sum of rows | 7.6, 6.5 | #42 |

## 2027-01-01 · Elimination that overflows

A second review found four failures with values near the largest f64. The first one was new in the entry about equations near the limits of f64.

- **`solve` and `inverse` gave a wrong number without an error.** The matrix [h, h, 0; -h, h, 0; 0, 0, 1e-200] with h = 1.2e308 and the right side (h, h, 0) gave (1, 0, 0). The answer is
  (0, 1, 0). Scaling was skipped because of 1e-200. A pivot became infinite, and dividing by it gave 0. That entry says the call then does what NumPy does. This was wrong: NumPy gives NaN here.
- **`least_squares` gave zeros and rank 0** for the same matrix with h = 1.5e308, because its largest singular value is out of range.
- **One very small number in a right side** brought the old overflow back.
- **`determinant` gave infinity** where the result is 2e216. The pivots were kept in range, but elimination was not.

### Decisions

- **Look at the result and not at the input.** An overflow in elimination always leaves an infinity or NaN in the factors. An overflow after that always leaves one in the answer.
  When the largest value makes an overflow possible, we look at the factors. If one is not finite, all become NaN, and so does every answer from them. One look at the answers then finds both kinds.
  Only columns with such a value are computed again. If the second answer is not finite either, the finite values of the first one stay. We also tried to
  replace single values. Two answers of a nearly singular matrix differ, and a mix of them was wrong.
- **The second try uses numbers with their own exponent.** Each is an f64 from 1 to 2 and an integer power of two, so nothing overflows or underflows on the way.
- **Our first second try was wrong.** It divided rows and columns by powers of two and solved groups of right sides. An exact check by another reviewer found finite wrong answers: values became zero
  inside the groups, and the division by 2^64 cost digits. Both are gone, and so is the error `NotConverged` for such matrices.
- **Pivots are compared by their share of the largest value that is left in their row**, measured again in each step. Sizes measured once at the start gave a factor of 2^1017. Equal columns, and
  pivots from the whole matrix, were not better in about 8,500 columns that we compared with exact answers.
- **The second try corrects its own answer.** It puts the answer into the equations and solves for what is left. Each round removes about 16 digits of the error. Without this, 33 to 45 of
  1,500 inverses in the exact check had a wrong large value. Now it is at most 10, nearly all in matrices below 1e289, which keep their old bits. Most columns need two rounds. We stop after 40.
- **A plain product and not a fused one.** A fused product keeps the rounding error of numbers that should cancel. That gave more wrong answers.
- **Values from 1e289 on beside values smaller by 1e100 go to the second try at once.** Elimination may stay finite there and still lose the small values.
- **A zero pivot does not always mean a singular matrix.** In [3e288, 0, 1e288; 2e-150, 0, 0; 0, 2, 0], rounding makes one. Such a matrix gets a second try when its sizes differ by more than
  a factor of 1e100. Every other matrix is still refused as `Singular`.
- **From 65 rows on, an overflow is possible from smaller values too.** The check uses the number of rows. A matrix of 100 rows and values of 2^925 gave zeros before.
- **`least_squares` divides values from 1e289 on by 2^64.** It has no pivots that could become zero. It tries once more with a smaller right side when the answer is not finite.
- **Each column of a right side has its own power** when one is too large for the common one. A column near 1e308 took digits from a column near 1e-311.

### Tests

- `src/range_tests.blood` has the four failures inside matrices of 3 to 40 rows, also with rows and columns exchanged, in stacks, with one and with four right sides, and once through the gradient of `solve`.
  It also has the two matrices that were wrong in our first version, a zero pivot from rounding, a system that needs several rounds, and the sign of a determinant.
- `validation/linear.py` makes 1,500 systems of 1 to 6 rows with values of very mixed sizes. It puts each finite answer into the system in exact fractions. An infinity or NaN needs an exact answer
  that is out of range. The largest error in 32 seeds is 1.6 units, with a limit of 10. Matrices that f64 cannot tell from a singular one are counted instead: 0 to 8 refused calls for each seed,
  and 3 wrong columns in all 32 seeds.
- 260 inputs below 1e289, from 1 to 100 rows and with stacks, gave the same bytes as before in all functions of the file. `solve` and `inverse` below 16 rows kept the bits of blood-numerics in 4,096 generated cases.
  That test now uses 2^950 and not 2^1000 for its large matrices. Without the division by 2^64, the last bit of an inverse can differ there.
- We planted thirteen faults in the first version and thirteen in this one. One changes no result. A test or the check finds each of the others.

### Times

Medians of five runs on an Apple M4, old and new program in turn, in microseconds.

| | Before | After |
|---|---:|---:|
| `solve`, 3 rows | 0.176 | 0.176 |
| `solve`, 32 rows | 3.94 | 3.74 |
| `solve`, 256 rows | 383 | 375 |
| `solve`, 1000 systems of 3 rows | 92.2 | 83.2 |
| `inverse`, 3 rows | 0.136 | 0.139 |
| `inverse`, 1000 matrices of 3 rows | 88.3 | 79.0 |
| `determinant`, 3, 32 and 256 rows | 0.077, 2.95, 355 | 0.078, 3.07, 365 |

`determinant` takes up to 4% longer, because it did not look at the sizes before. A `solve` that needs the second try takes 0.52, 45 and 37,400 µs with 3, 32 and 256 rows.
So it is 3, 12 and 100 times slower.

### What stays wrong

- A matrix that f64 cannot tell from a singular one can be refused, or give a wrong number or an infinity. Twice as many digits did not help reliably when we tried them in a model.
- Without an overflow, a badly scaled matrix below 1e289 can still give a wrong answer. NumPy does the same.
- An answer can depend on digits of another answer that f64 cannot hold. Then it is wrong in any order of the steps.
- An exactly singular matrix with sizes that differ by more than a factor of 1e100 can now give large numbers and not `Singular`, when rounding leaves a small pivot in the second try.
- Very small values can lose digits in elimination. With u = 5e-324, a block [3u, u; u, 3u] beside two values of 1e300 gives a determinant that is 12% too large. NumPy gives the same.

## 2027-01-01 · Gamma draws with a large scale

For alpha below 1 a draw includes a factor u^(1/alpha). With seed 7, alpha 0.001 and scale 1e300, that factor rounded to zero before
scaling, giving zero instead of about 1.02525e-80. When the exponent is below -708 and the scale exceeds one, multiply each of the
draw and scale by the square root of the factor before multiplying them together. Other lanes keep the original order and the random
stream is unchanged.

## 2027-01-01 · Taking columns on a Ryzen 7 7700X

For a unit stride with one element per position, take one slice of the row and
gather 16 values at a time. This removes a slice and a push per element. A
first trial inside the outer loop took 480 and 592 µs at 1024². Moving the
decision outside keeps the original loop for larger items.

Blood 0.0.30 release, Linux x86-64-v3, cores 0–7, nice 19. We restricted the
survey to row argmax, both takes and copying alternate columns. We measured
both changes together against fed7cf5, alternating the order over three pairs
of runs. Median of 21 samples in µs, before and after, f32 then f64.

| Size | f32 before | f32 after | f64 before | f64 after |
|---|---:|---:|---:|---:|
| 128² | 15.43 | 6.26 | 15.62 | 6.42 |
| 1024² | 995.71 | 395.13 | 1068.13 | 455.17 |

## 2027-01-01 · Finding the first extreme on the same Ryzen

After the first pass, the winning block of up to 512 values was searched
one element at a time. Skip whole vectors with no match, then find the first
equal element in order. Opposite signed zeros still tie and NaNs still
return during the first pass. Row argmax in the same runs, in µs.

| Size | f32 before | f32 after | f64 before | f64 after |
|---|---:|---:|---:|---:|
| 128² | 3.10 | 1.70 | 4.20 | 2.49 |
| 1024² | 140.57 | 53.75 | 217.67 | 98.32 |

On an Apple M4 both changes help too. Two runs of the survey for each version, by turns, in µs for f64 at 1024²: taking columns went from 1053 to 275
and row argmax from 226 to 185. Against NumPy that is 0.15 and 0.33 of its time there.

## 2027-01-01 · Array expm1 on a Ryzen 7 7700X

Both types use four f64 lanes, the exponent index, scale and polynomial from
`exp`, and the same lanes for tails and slices. Subtract one before scaling
by adding 1 - 2^-n to the reduced argument. For f64 keep the lost terms
of both additions and split ln(2) so its high part times n is exact.
Squaring the rounded remainder gave 1.052 ulp near 0.34812. Dropping
the square of the low part gave 172.095 ulp near 708.75. Keep both parts
through the quadratic term. Below -38 return -1. Above 709 and for NaN
keep Blood's scalar call. Preserve both signs of zero.

On 400,000 generated f64 values against 85-digit Decimal the largest
error went from 0.784622 to 0.674639 ulp, and another 200,000 gave 0.675302. 4,517 results moved one step.
The sample includes both sides of reduction boundaries, tiny inputs,
large negatives and overflow. For every f32 bit pattern the peak against
Blood's scalar f64 result was 0.499999999 ulp or less before and after.
All non-NaN f32 bits matched. To repeat with 120 digits, run
`make check-curves CURVES_COUNT=400000 CURVES_STRIDE=1`.
Graphs still differentiate with exp. Array tanh and sinh call Blood directly.
Selecting the larger addend first for the log1p correction gave no clear
gain (f32 1.325 to 1.340 ms, f64 1.862 to 1.854 ms), so keep the old sum.

Ubuntu, Blood 0.0.30 release, one thread pinned to CPU 4, nice 19,
load 1.84, 2.05, 1.77. Median ms of 14 allocating calls or batches per
build, two runs in reverse order. Survey inputs at 1024 squared, jobs
10, 11, 12 and 16, plus Portable x.matmul(y) on the same square arrays.
Each pair gives default and BLOOD_CPU=native with identical source.

| Function | f32 before | f32 after | f64 before | f64 after |
|---|---:|---:|---:|---:|
| exp | 0.314 / 0.299 | 0.309 / 0.351 | 0.946 / 0.998 | 0.986 / 0.956 |
| log | 0.377 / 0.312 | 0.400 / 0.372 | 1.656 / 1.187 | 1.808 / 1.193 |
| expm1 | 3.344 / 3.327 | 1.382 / 1.335 | 3.111 / 3.072 | 1.654 / 1.248 |
| tan | 1.299 / 1.199 | 1.352 / 1.286 | 2.447 / 2.082 | 2.555 / 2.103 |
| matmul | 17.262 / 17.603 | 17.869 / 17.366 | 31.790 / 34.243 | 32.889 / 34.454 |

On an Apple M4, two runs of the survey for each version by turns, 1024 squared, f64: `expm1` went from 3.12 to 1.8 ms, from 1.35 to 0.80 of NumPy's time,
and in f32 from 1.45 to 0.61 of it. `exp` and `log1p` kept their time.

## 2027-01-02 · Missing fields in text tables

`Tensor.from_text` accepts an optional f64 replacement after `skip_rows`. Narrow it once with
`Element.narrow<T>` and insert it only when trimming leaves a field empty. This keeps numeric text
on the existing parser path and makes f32 replacements follow the same narrowing rule as other
element conversions. A missing replacement leaves empty fields on the existing `.TextNumber` path.

Explicit separators retain empty fields after trimming spaces and tabs around each field, including
whitespace-only fields. The space separator still consumes each run of spaces and tabs as one
separator, so repeated blanks do not become missing columns. Blank and comment-only lines continue
to be skipped.

## 2027-01-02 · Sorting along an axis

- **The keys of `unique`.** Each value becomes a u64 with the same order, for f32 too, and `sort_u64` sorts one group at a time in a buffer that all
  groups share. -0 and +0 have one key, so `sort` takes the zeros from the input in their order. Its result is therefore always the values at the
  positions of `argsort`. NaNs come out as one quiet NaN.
- **`argsort` sorts pairs** of key and position. The position decides between equal keys, so the order is stable whatever sort Blood uses.
- **Checks.** Every layout and axis against an insertion sort, and NumPy's `sort` and `argsort` with `kind="stable"`, with ties, NaN, infinities and both
  zeros.
- No timings were taken. A u32 key for f32, as `unique` has, is not tried.

## 2027-01-01 · Spectrogram windows and magnitude

On an Apple M4 with one thread, the unchanged spectrogram took 242.7 µs at
`360ba0e`, 131.3 µs after these changes and 125.5 µs in NumPy 2.6.0.
Blood 0.0.30 release builds took turns over six rounds of 120 ms each per program.
The twelve programs wrote identical NumPy files before and after. The largest
increase among the other eleven was 1.3% for `components`.

Median µs per step alone on the same inputs. Each round kept nine batches of
500 calls after one warm-up batch. These timings exclude the previous steps,
so their sum need not equal a whole call.

| Step | Before | After | NumPy |
|---|---:|---:|---:|
| Make frames | 87.61 | 13.25 | 3.36 |
| Hann window | 0.75 | 0.73 | 2.75 |
| Multiply frames by window | 6.75 | 7.44 | 13.84 |
| Real FFT | 37.18 | 37.66 | 32.96 |
| Magnitude | 41.80 | 39.27 | 27.33 |
| Window energy | 0.15 | 0.13 | 0.35 |
| Square | 2.17 | 2.09 | 1.96 |
| Normalize | 1.92 | 1.85 | 2.71 |
| Add floor | 1.89 | 1.87 | 2.35 |
| Logarithm | 31.96 | 30.93 | 38.61 |
| Scale to decibels | 1.80 | 1.76 | 2.37 |

NumPy makes an overlapping view. Hematite copies 127 windows. Each `assign`
used to find two offsets per sample by division. Now it checks the strides
after broadcasting and copies a dense interval at once. That alone took
15 to 16 µs for all windows. A single slice also skips two layout copies.
Repeated values and reversed rows keep the original loop.

For dense inputs `hypot` computes two groups of four before storing either.
It keeps the correction for rounding in each square and in the square root.
At the first unusual group it resumes the old loop. NumPy's complex magnitude
is still faster. The FFT and logarithm are unchanged. Hematite uses the natural
logarithm and a different final scale from NumPy's base ten logarithm.

Generated tests compare bytes in both types with offsets, empty and singleton
axes, tails, reversed and repeated values, NaN and infinity. I did not time
other processors or the full programs in f32.

The survey binaries had identical machine code (`otool -t`). Neither changed
function is in the survey. Across 336 cases the median ratio was 0.99 and
1.01 with the order reversed. Individual times varied by more than 5%.
For example, taking rows of a 1024 square f64 matrix took twice as long in
the first run and 0.98 times as long in the repeat.

## 2027-01-02 · Compare and where by row (#36)

Both operations now find each row once. Dense comparisons split by operator.
Loading both values before a scalar selection still left a branch per value.
Blocks of 16 gave NEON bit selects and cut f64 scalar `where` from 629 to 167 µs.

Apple M4, one thread, Blood 0.0.30 release and NumPy 2.6.0. Median µs of
14 samples at 1024 × 1024. We ran 9304d54, NumPy and the new build, then
reversed the order. The scalar was a rank zero array. The mask repeated a row.

| Operation | f32 before | After | NumPy | f64 before | After | NumPy |
|---|---:|---:|---:|---:|---:|---:|
| > array | 4458 | 84 | 233 | 4461 | 161 | 215 |
| > scalar | 4468 | 50 | 185 | 4447 | 84 | 174 |
| > row | 4461 | 78 | 234 | 4451 | 131 | 221 |
| > column | 4463 | 59 | 271 | 4447 | 96 | 330 |
| > transpose | 4462 | 1649 | 1045 | 4653 | 1826 | 1082 |
| where arrays | 4213 | 128 | 280 | 4192 | 236 | 302 |
| where scalar | 4183 | 124 | 274 | 4180 | 167 | 285 |
| where broadcast mask | 4226 | 134 | 277 | 4206 | 336 | 328 |

At 32 × 32 all cases improved. At 2 × 4 they took 94 to 133 ns, the same
or less than before. Transposed comparisons still trail NumPy at both larger
sizes. We did not measure x86-64.

## 2027-01-02 · Copy and fill whole rows (#37)

Joins append dense blocks straight into reserved space. Other layouts need
one offset per row. A stack on the last axis interleaves those rows.
Assignment checks the strides after broadcasting. A repeated value fills
a row. A separate path for columns did not help. Reusing the sliced view
instead of cloning each layout cut a two-value column fill from 85 to 56 ns.

Apple M4, one thread, Blood 0.0.30 release and NumPy 2.6.0. Median µs of
18 samples, reversing the order each round. Each input is 1024 × 1024.
Joins use two inputs. Step two skips alternate columns on both sides.

| Call | f32 before | After | NumPy | f64 before | After | NumPy |
|---|---:|---:|---:|---:|---:|---:|
| Assign dense | 57.7 | 57.5 | 58.0 | 131 | 127 | 121 |
| Assign step two | 1660 | 477 | 136 | 1664 | 476 | 168 |
| Assign transpose | 3439 | 942 | 841 | 3466 | 1057 | 864 |
| Assign scalar | 3379 | 44 | 35 | 3382 | 113 | 112 |
| Fill all | 1443 | 46 | 37 | 1440 | 113 | 112 |
| Fill column | 2.78 | 2.73 | 2.96 | 3.44 | 3.42 | 3.31 |
| Concatenate 0 | 4458 | 126 | 126 | 4507 | 339 | 343 |
| Concatenate 1 | 4482 | 135 | 383 | 4471 | 311 | 833 |
| Stack 0 | 4460 | 126 | 109 | 4460 | 341 | 307 |
| Stack 1 | 4472 | 138 | 327 | 4473 | 293 | 816 |

All medians also improved at 2 × 4 and 32 × 32. Step two in f32 still
took 3.5 times NumPy's time on the large array. Generated tests compare
each path with single values, including NaN payloads.

## 2027-01-02 · SIMD for abs, sqrt and clip (#39)

Process 16 values at a time, two f32 vectors or four f64 vectors. Gather strided rows in blocks.
Sharing a buffer with the tail made the compiler store each block on the stack first.
Separate buffers cut f64 abs from 256 to 139 µs. Adding negative zero failed to quiet signaling
f32 NaNs in release builds. Select x + x for NaNs in abs and clip. Strict comparisons preserve ties.
Direct f32 sqrt matched the old f64 calculation on 65,537 random bit patterns and special values.

Apple M4, one thread, Blood 0.0.30 release and NumPy 2.6.0. Medians of 15 samples in three
alternating runs. Each cell gives old / new / NumPy in µs.

| Type and shape | abs | sqrt | clip |
|---|---:|---:|---:|
| f32 1 × 8 | 0.057 / 0.054 / 0.134 | 0.057 / 0.054 / 0.133 | 0.057 / 0.054 / 0.820 |
| f64 1 × 8 | 0.060 / 0.055 / 0.135 | 0.059 / 0.054 / 0.133 | 0.059 / 0.055 / 0.685 |
| f32 32 × 32 | 1.071 / 0.121 / 0.200 | 1.072 / 0.158 / 0.280 | 1.073 / 0.152 / 1.148 |
| f64 32 × 32 | 1.093 / 0.159 / 0.289 | 1.095 / 0.306 / 0.415 | 1.093 / 0.208 / 1.104 |
| f32 1024 × 1024 | 1041 / 74 / 71 | 1042 / 130 / 133 | 1041 / 117 / 267 |
| f64 1024 × 1024 | 1044 / 139 / 139 | 1041 / 261 / 262 | 1041 / 138 / 396 |

Times for exp, log, sin and cos stayed within 2% at 1024 × 1024. With eight f32 values,
exp went from 59 to 62 ns. A second measurement also showed a small increase, from 60 to 63 ns.

## 2027-01-02 · Smallest and largest values (#38)

Four vectors scan a row or 16 f64 or 32 f32 columns together. Blood selects
the second operand on ties and unordered comparisons. I checked on NEON and
read the x86-64 LLVM output. A fused square plus positive infinity keeps
infinity until a NaN arrives. Separate comparison masks took about 77 µs
instead of 50 for a whole f32 minimum. Zero results use the scalar sign rule.

Apple M4, one thread, Blood 0.0.30 release and NumPy 2.6.0 in turns.
Medians of 18 samples in µs for 1024 × 1024, in order of whole, axis 0, axis 1.

| Operation | Before | After | NumPy |
|---|---|---|---|
| f32 Min | 930, 1106, 983 | 50, 63, 67 | 40, 71, 50 |
| f32 Max | 930, 1100, 965 | 51, 64, 68 | 40, 71, 50 |
| f64 Min | 932, 1192, 989 | 102, 141, 115 | 80, 138, 90 |
| f64 Max | 932, 1183, 965 | 105, 142, 118 | 80, 138, 89 |

At 32 × 32 the extremes took 7% to 19% of their old time. At 1 × 8 they
took 75% to 100%. Forcing the scalar loop out of line slowed short means.
Reading the dense slice directly kept sums and means within 5% at all sizes.

## 2027-01-02 · Four rows at a time (#42)

Transpose four vector loads so each lane adds one row in order. Keep the
compensation and scaling in f64. For f32, try one pass in f64 first. Use
the column bounds for variance and twice n times f64 epsilon times the sum
of magnitudes for sums. If the ends round differently, repeat with
compensation. Nonfinite totals or distances go back to the scalar code.
Generated tests compare each result with that row alone, bit for bit.

Median µs for 1024 × 1024 normal values. Eleven runs in turn on one Apple M4
thread, Blood 0.0.30 release. Each cell gives 1114538 / now / NumPy 2.6.0.

| Rows | f32 | f64 |
|---|---:|---:|
| Sum | 736 / 184 / 117 | 709 / 273 / 128 |
| Mean | 737 / 185 / 120 | 709 / 273 / 129 |
| Variance | 4241 / 236 / 411 | 4492 / 1100 / 658 |
| Standard deviation | 4237 / 236 / 410 | 4491 / 1099 / 655 |

The f64 sum and mean still take 2.1 times NumPy's time. Eight rows at
once and comparing magnitudes to find the rounding error were no faster.
Tracking the largest magnitude for f32 sums took 270 µs. Adding magnitudes
gave a tighter bound and fewer retries. At 32 × 32 all four row operations
improved. At 2 × 4 they changed by at most 1.4 ns. Column times stayed
within 2% at all three sizes. We did not time x86-64.

## 2027-01-02 · Eight f32 lanes for expm1, log1p and tan

Use the f32 series of exp, log, sin and cos. For expm1, add 1 − 2⁻ⁿ
before scaling and keep the rounding errors of both sums. Evaluating
r² P(r) together gave 0.987732 ulp. A separate FMA for r²/2 reduced
that to 0.792921. Below −18 return −1. Above 88 use the scalar function.
For log1p use x directly when the reduced exponent is zero. Otherwise
add the rounding error of 1 + x divided by that sum. For tan reduce
the signed angle and correct the quotient with the low parts of sine
and cosine. Odd quadrants use −cos/sin.

Run `build/check-curves JOB 1` after `make check-curves`. Each job
compared all 2³² f32 inputs with Blood's f64 function. The unit is the
spacing at the rounded reference. I checked the three peaks again with
120-digit Decimal and the series in `validation/sincos.py`.

| Function | Job | Largest error (ulp) | Input |
|---|---:|---:|---:|
| expm1 | 13 | 0.792921 | 0.34923604130744934 |
| log1p | 5 | 0.700002 | 0.2823539972305298 |
| tan | 4 | 0.907435 | 6997.1044921875 |

The test caught a missing log correction and an uncorrected quotient.
It first missed a lost addition error in expm1. Adding −0.34747997
caught it (1.112054 ulp). At 37.25 the new tangent differs by one f32
step and has 0.532155 ulp error. For f64, checksums of the result bits
matched e5a787a for 1,000,003 inputs per function. Seed 123 alternated
random bits with uniform values in ±8192, ±710 and ±1.

Apple M4, Blood 0.0.30 release, one thread. Median ns per allocating
call on n × n arrays. Use the inputs of `benchmarks/functions.blood`
(0.01 to 12.40). Each binary ran four times, reversing order each pair.
Each run had four warm-ups and three samples of 20,000, 128 or 4 calls
at the three sizes. The machine was shared.

| Function | n | f32 e5a787a | f32 new | f64 e5a787a | f64 new |
|---|---:|---:|---:|---:|---:|
| expm1 | 8 | 105.5 | 60 | 135 | 123.5 |
| expm1 | 128 | 21019 | 10586 | 28038 | 26411 |
| expm1 | 1024 | 1330562 | 652848.5 | 1776760 | 1657057 |
| log1p | 8 | 105 | 74.5 | 168.5 | 159.5 |
| log1p | 128 | 22038.5 | 14131.5 | 36449 | 34502 |
| log1p | 1024 | 1399604 | 863734 | 2329458 | 2193905.5 |
| tan | 8 | 114 | 84 | 208.5 | 204.5 |
| tan | 128 | 23027.5 | 16944 | 46523 | 46244.5 |
| tan | 1024 | 1451666.5 | 1049406 | 2982239 | 2949489 |

The same f32 functions on a rented AMD EPYC 4564P, one fixed core, in median µs of 36 samples in four alternating passes
([raw samples](../benchmarks/results/amd-epyc-4564p-f32-math.json)). NumPy uses AVX-512 there and Blood builds for AVX2. The f64 functions kept their time.
All 2³² f32 inputs gave the same largest errors at the same inputs as on the M4.

| Function | n | e5a787a | New | NumPy 2.6.0 | New / NumPy |
|---|---:|---:|---:|---:|---:|
| expm1 | 128 | 20.8 | 7.1 | 4.4 | 1.62 |
| expm1 | 1024 | 1,474.8 | 553.8 | 281.7 | 1.97 |
| log1p | 128 | 20.0 | 8.0 | 5.4 | 1.48 |
| log1p | 1024 | 1,417.3 | 581.3 | 326.7 | 1.78 |
| tan | 128 | 19.8 | 11.8 | 4.9 | 2.42 |
| tan | 1024 | 1,425.1 | 838.2 | 294.8 | 2.84 |

## 2027-01-02 · Values at the positions of argmax and argsort

- **`take_along` takes `Indices`**, since `argmax_axis` and `argsort` return them, and the result has their shape. `take` stays with `i64`, which may be
  negative and comes as a plain list. `Indices.to_i64` joins the two with one copy.
- **No broadcasting.** NumPy stretches axes of size one on both sides. Here another size gives `.Broadcast`, as in `trapezoid_axis_at`, so this can be added
  later without changing a result.
- **Checks.** Every layout and axis of two-dimensional and repeated views against `get`, and NumPy's `take_along_axis` for one to three axes.
- No timings were taken. Each value is read by its own offset, without the blocks that `take` copies.

## 2027-01-02 · Counts of labels and places in a sorted vector

- **`bincount` takes a list of `i64`**, like the classes of `cross_entropy`, and `Indices.to_i64` turns predictions into one. A label of `classes` or more
  gives `.Index`, where `minlength` of NumPy returns a longer result: a wrong label should not change the number of classes without a word.
- **`searchsorted` compares the keys of `sort`**, so NaN and both zeros have the same place in both. The vector is read where the search looks and never copied,
  so one lookup in a view with steps stays short.
- **The order is not checked.** That would read the whole vector for each call. The search stays inside it in any case.
- **Checks.** `searchsorted` against a count of the values in front, for f32 and f64, for a vector with steps and a reversed column, and for values in every
  layout. `bincount` against one pass for each label. Both against NumPy.
- No timings were taken. Each value is searched on its own, also if the values are sorted too.

## 2027-01-02 · Small values that a determinant lost

An independent review of everything since 1d7ab78 found one wrong value, which is older. The determinant of [[2^1023, 2^52], [2^-52, 0]] was 0 and that of
its transpose -1, the exact one. Dividing 2^-52 by the pivot gives 2^-1075, which rounds to zero, so its row is never updated. The zero pivot need not show:
[[2^600, 2^500], [2^-600, 2^-710]] gave 7.7e-34, and the exact determinant is -7.88e-31. NumPy 2.6.0 returns 0 for the first one too.

- **The check.** When the sizes in a matrix differ by more than 1e100, compare each pivot with n times 2^-1022 times the largest factor. A product that
  rounds to zero is smaller than that. A pivot at or below the limit sends the matrix to the elimination with wide numbers, as an overflow does.
- **Only the pivots count.** Gaussian kernels have values down to 1e-300 beside ones and keep the fast way, because their pivots are large enough.
- **Cost.** Apple M4, best of nine samples in each of two alternating runs, for n × n normal values and exp(-150 abs x) of them, in ns:

| n | Normal, old | Normal, new | Kernel, old | Kernel, new |
|---:|---:|---:|---:|---:|
| 2 | 136, 110 | 132, 95 | 62, 62 | 72, 64 |
| 8 | 427, 374 | 408, 361 | 279, 272 | 305, 304 |
| 32 | 3,390, 3,043 | 3,448, 3,243 | 2,993, 3,013 | 3,310, 3,364 |
| 128 | 60,618, 62,083 | 66,511, 68,733 | 64,154, 64,515 | 68,425, 69,528 |
| 1024 | 15,618,416, 15,842,291 | 15,995,083, 15,786,093 | 15,699,666, 15,680,635 | 16,058,937, 16,075,854 |

- **Not changed.** `solve` and `inverse` can lose such a value as well. Their answers then fit a matrix that differs from the given one by less than rounding does.
- **Tests that could not fail.** The review changed the code in 54 ways, and the tests noticed 51. Three new tests cover `.Le` with one value on the left, a row
  variance next to a rounding step, and the last bit of `expm1(-37.25)`. Each fails with its fault put back.

## 2027-01-02 · Triangular systems

- **`solve_triangular` runs on the steps of `solve`** in [factor.blood](../src/factor.blood), without the elimination. `linalg.solve_triangle` of blood-numerics
  multiplies by the inverse of each pivot, which is infinite for a pivot below about 5.6e-309 even when the answer is an ordinary number.
- **Overflow on the way.** A column that is not finite is solved once more with the numbers of `solve_wide`. There is no pivot to choose, so one pass is enough.
  The matrix is not scaled first, as `solve` does it, because this pass already covers every overflow.
- **The other triangle** is copied with the matrix and then never read, so it may hold NaN.
- **One matrix only.** A stack gives `.Rank`, so stacks can be added without changing a result.
- **Checks.** Residuals for sizes 1 to 200 in f32 and f64, with NaN in the other triangle, for well conditioned triangles and for random ones, and NumPy's
  `linalg.solve` on the same triangle.
- No timings were taken.

## 2027-01-02 · Eight samples at a time in linspace

Divide two groups of four f64 indices by the interval count. Multiplying
by a rounded reciprocal could change bits. Keep the two formulas for
equal and opposite signs. Narrow only at the end. Both types matched
the scalar bits for lengths 0 through 40, 1025 and 8199, with and without
the endpoint.

Apple M4, Blood 0.0.30 release. Run survey jobs 52 and 12 at 1024 squared
in five alternating pairs. Take the minimum time per call over seven
samples per run. Job 52 went from 563.3 to 209.2 µs in f32 and from
493.8 to 198.7 µs in f64.

## 2027-01-02 · Stores and exponent conversion in f64 log

The M4 loop checked and stored each lane separately. Copying four
results to one slice gave a single pair of vector stores. It brought
the minimum from 1.690 to 1.564 ms on its own. Put the exponent bits
in the fraction of 2^52 and subtract 2^52 + 1023. This was about even
on M4. AVX2 lacks packed u64 to f64 conversion, so x86-64 gains more.

Same setup as linspace above, job 12, before and after both changes.
The five minima were 1.742, 1.720, 1.719, 1.715 and 1.713 ms before,
and 1.624, 1.608, 1.513, 1.616 and 1.633 ms after. The polynomial and
rounding stayed the same. With `make check-log LOG_COUNT=1000000`,
all 49,505 sampled f64 results matched bit for bit. The largest error
against Decimal was 0.63908768 ulp both times.

A shorter series in s = (m − 1) / (m + 1) took 1.403 ms. Using
r − r²/2 + s(r²/2 + 2s² Q(s²)) raised the peak to 0.65044172 ulp.
Correcting the division and using 2 atanh(s) took 1.528 ms and gave
0.52896193 ulp but changed fixed log and random results. We dropped
both. Keeping the lane mask until the end and growing the output
without a zero fill gave no clear gain over the slice copy.

On a rented and shared AMD EPYC 9575F, one fixed core, median µs of 36 samples in four alternating passes at 1024 squared
([raw samples](../benchmarks/results/amd-epyc-9575f-linspace-log.json)). The store also made f64 `exp` and `log1p` faster, since they share the loop.
f32 `exp`, `log` and `log1p` kept their time.

| Function | 7590c29 | New | NumPy 2.6.0 | New / NumPy |
|---|---:|---:|---:|---:|
| linspace f32 | 835.4 | 220.9 | 453.4 | 0.49 |
| linspace f64 | 835.6 | 209.9 | 346.7 | 0.61 |
| log f64 | 1,311.4 | 1,062.7 | 537.0 | 1.98 |
| exp f64 | 803.0 | 651.0 | 562.6 | 1.16 |
| log1p f64 | 1,530.0 | 1,218.1 | 609.9 | 2.00 |

## 2027-01-02 · General powers of positive values

On the Apple M4, pow(3) took 2.22 ms in f32 and 4.82 ms in f64.
Replacing the log with the input gave 1.20 and 1.51 ms. Omitting
the exponential gave 1.40 and 3.16 ms. Dropping sign and range
handling gave 1.57 and 4.41 ms. No lane needed the scalar function.
The loop already stored four values together.

Choose the precision once per array. For four bases in [2^-30, 2^30]
and an exponent in [-4, 4], results lie in [2^-120, 2^120]. Skip the
sign and overflow checks there. Keep both series and all corrections.
A shared helper for both series left a call to power_log in the loop
and took 5.29 ms in f64. Sharing only the result checks avoided it.

Blood 0.0.30 release, one thread. Use benchmarks/functions.blood with
pow(3) and pow(0.7) on 1024 squared values from 0.01 to 12.40.
Minimum ms per allocating call in four alternating pairs. Each run
had four warm-ups and nine samples of eight calls.

| Exponent | f32 c604faa | f32 new | f64 c604faa | f64 new |
|---|---:|---:|---:|---:|
| 3 | 2.183 | 1.617 | 4.851 | 4.493 |
| 0.7 | 2.202 | 1.623 | 4.910 | 4.554 |

With make check-curves, the largest errors stayed at 0.501893 and
0.501897 ulp for f32 powers 3 and 0.7, and 0.622156 ulp for f64.
All 200,000 f64 results from job 9 matched the old bits.

## 2027-01-02 · One quadrant test for f64 tangent

On the same M4, f64 tan took 2.62 ms. Replacing the second division
with multiplication gave 2.52 ms. Omitting both series gave 2.04 ms.
Skipping quadrant selection gave 2.09 ms. Keep both divisions and
series. Reduce the signed angle as in f32. The low bit of the quadrant
now selects sin/cos or -cos/sin for both parts of the quotient.

With the same inputs and four alternating pairs as pow above, the
minimum fell from 2.601 to 2.287 ms. Job 11 matched all 200,000 old
results bit for bit. The largest error in make check-curves stayed
at 0.691268 ulp.

Both changes on a rented and shared AMD EPYC 4565P, one fixed core, median µs of 36 samples in four alternating passes at 1024 squared
([raw samples](../benchmarks/results/amd-epyc-4565p-pow-tan.json)). f64 powers hardly gain there: their time is in the long logarithm.
All f32 inputs to the powers 0.7 and -1.3 gave the same largest errors before and after, and 200,000 f64 results of `pow` and of `tan` the same bits.

| Function | c604faa | New | NumPy 2.6.0 | New / NumPy |
|---|---:|---:|---:|---:|
| pow 3 f32 | 2,035.8 | 1,455.0 | 811.2 | 1.79 |
| pow 0.7 f32 | 2,035.0 | 1,443.4 | 815.9 | 1.77 |
| pow 3 f64 | 4,031.4 | 4,015.3 | 1,261.1 | 3.18 |
| pow 0.7 f64 | 4,049.6 | 3,983.8 | 1,255.7 | 3.17 |
| tan f64 | 2,048.2 | 1,808.8 | 747.2 | 2.42 |

## 2027-01-02 · Sums of tall columns and missing values

Ryzen 7 7700X, Linux, Blood 0.0.30 release and NumPy 2.6.0. One thread on CPU 5 at nice 19.
We ran the full survey and twelve programs three times each. We alternated 057a237 and this version.
The table gives the median of the three run medians in µs. Each survey run took seven samples.
Both reductions use axis 0. All twelve programs agreed with NumPy.

| Call | Type | 128² before | After | NumPy | 1024² before | After | NumPy |
|---|---|---:|---:|---:|---:|---:|---:|
| sum | f32 | 1.43 | 1.43 | 2.56 | 164.31 | 98.14 | 71.16 |
| mean | f32 | 1.43 | 1.43 | 4.49 | 165.12 | 97.70 | 74.96 |
| sum | f64 | 2.90 | 2.09 | 3.63 | 194.37 | 149.15 | 85.24 |
| mean | f64 | 2.89 | 2.08 | 4.99 | 193.54 | 148.96 | 87.62 |

- **Memory order.** On 1024² f32 values the sum read 64 bytes and moved 4096 bytes down. At 256 rows or more we read 128 bytes at each stop. That takes 32 passes down the matrix instead of 64.
- **Length checks.** The old f32 sum had two bounds branches per row of 16 values in the machine code. One slice now covers 32. Each half still checks its rounding bound. Only a half that fails the check is read again with compensation.
- **Cache.** We tried keeping totals and largest magnitudes for all 1024 columns. Those arrays take 12 KiB of the 32 KiB L1 cache. Updating both on every row took 162 µs. Taking two or four rows together in narrower blocks took 105 and 102 µs. Eight took 90 µs but required eight copies of the loop body. The two groups of 16 took 97 µs in the same probe.
- **Compensation.** Each f64 value still needs seven additions or subtractions. We use fused operations for three subtractions. Multiplication by -1 is exact. This shares the work between the add and multiply units without changing the order or the lost digits.
- **Rows per pass.** Saving the f64 totals and corrections every 8 to 128 rows took 192 to 203 µs against 192 without those stops. Fused subtractions alone took 217 µs. Instead we keep 4 KiB of totals and corrections for 256 columns. Four rows share each load of the totals. Two, four and eight rows took 167, 149 and 167 µs. With four rows, blocks of 64 and 128 columns took 229 and 176 µs. We use this loop from 256 rows and 256 columns on.
- **Missing values.** The column mean in `components` gathered 16 values from each row of ten. It read the last value seven times. Short groups now load four neighbours at once and overlap the last four if needed. The program went from 47.93 to 45.19 µs. NumPy took 59.72 µs.

We tried two more changes in the same measurements. They helped on the Ryzen and were slower on the Apple M4, so we dropped both.
Blood cannot choose code by processor.

| Change | Ryzen | M4 |
|---|---|---|
| Column maxima with eight vectors per visit on tall matrices | 128² f32 1.30 to 0.78 µs, 1024² f64 174.5 to 139.9 | 128² f32 0.84 to 2.92 µs, 1024² f64 128.3 to 270.9 |
| f64 normal draws that try four pairs at a time | 1024² 8141 to 6457 µs | 1024² 4081 to 4741 µs |

Two calls with constant widths instead of a variable one still took 1.9 µs for the first M4 row. The lanes stay in memory there.
The sums and means that we kept take the same time on the M4, within 2%. Means of ten columns that skip NaN take about three quarters of their time.

Generated tests compare both types with scalar loops. They cover empty shapes, offsets, reversed and repeated rows, tails, signed zeros, NaN and infinity.

On the Ryzen, with the two dropped changes still in, no program slowed by more than 5%. In the full survey 40 of the cases did, 36 of them on 8² calls. None did in isolation.

The version we kept, on a rented, shared and busy AMD EPYC 9575F. One fixed core, median µs of 36 samples in four alternating passes along axis 0
([raw samples](../benchmarks/results/amd-epyc-9575f-columns.json)). The code of the maximum did not change, and its time still moved by 6 and 14%.

| Call | 057a237 | New | NumPy 2.6.0 |
|---|---:|---:|---:|
| sum f32 1024x1024 | 153.0 | 105.5 | 55.2 |
| mean f32 1024x1024 | 144.7 | 90.9 | 58.4 |
| sum f64 1024x1024 | 289.4 | 166.8 | 95.3 |
| mean f64 1024x1024 | 250.6 | 146.8 | 95.7 |
| nan mean f32 1797x10 | 12.8 | 8.3 | 49.5 |
| nan mean f64 1797x10 | 11.9 | 6.8 | 51.1 |
| max f32 1024x1024 | 107.6 | 101.5 | 79.3 |
| max f64 1024x1024 | 205.3 | 233.7 | 132.3 |

## 2027-01-02 · Determinants of matrices with very uneven sizes, again

A second independent review, of d2bf7f3 to 1efcb99, found a case that the check on the pivots misses. With H = 2^600 and s = 2^-599, the determinant of
[[H, H, 0], [s, 0, 1], [0, 1, -H]] is H, and we returned -H. The quotient s / H rounds to zero. All pivots stay large, but the lost value
is multiplied by H in the next step.

- **The check now.** When sizes differ by more than 1e100, solve for one right side with the factors. If the largest answer times the largest factor exceeds 1e100,
  eliminate again with wide numbers. This shows the size of the inverse, and so how much a lost value can matter. It also finds matrices where nothing underflows but a
  rounding error of a large row wipes out a small one.
- **Accuracy.** We compared 10,747 random matrices of 2 to 5 rows, with zeros and sizes of 2^z, 1 and 2^(1-z) for z from 400 to 999, with exact fractions. The wide elimination
  gave 10,464 determinants to nine digits. The old check missed 48 of those and the new one none. For the others, f64 rounding itself is too coarse.
- **What did not work.** A strict bound on the inverse, from the sizes of the factors, grows with the number of rows. With a limit of 1e100 it sent ordinary kernel matrices of 128 rows to
  the wide elimination, which took 18 to 40 times as long. With a limit near 1e300 it caught what underflow loses, but left 7 of 7,143 cases wrong.
- **Cost.** Apple M4, best of two alternating runs of five samples. Matrices without very small values keep their time. Kernel matrices with values down to 1e-300 take up to 1.4 times as long at 8
  rows, 1.07 times at 128 and the same at 1024.
- **Triangular systems** can lose such values as well, as `solve` does. The API page says so now.
- **Tests that could not fail.** The review changed 24 lines of the code since d2bf7f3, and the tests noticed 22. Two new tests cover the right side of a later column in `solve_triangular` and the second
  block of 256 columns in a sum. In the comparison of old and new results, every bit of `linspace`, `exp`, `log`, `log1p`, `pow`, `tan`, and of the column sums was the same.

## 2027-01-02 · Vector norms (#7)

- L2 takes the square root of the plain sum of squares from the lanes of `sum`. It is used only from 1e-280 up to the largest f64. Squares lose
  digits below about 1e-308, and the gap leaves room for many such values beside larger ones.
- Otherwise the sum of the absolute values decides. If it is 0, so is the norm. If it is finite, a third pass multiplies by the power of two that brings it near 1, and squares.
  Only when that sum overflows does a scalar loop divide by the largest value. f32 squares are added in f64 and never overflow there.
- The result is that value times a square root, so it can round to infinity when the exact norm is within rounding of the largest f64:
  `[1.776817545726079e308, 2.7316664571475983e307]` gives infinity, and `math.hypot` the largest f64. This is accepted.
- Empty groups give 0 for all three norms, as in NumPy 2.6.0.
- **Arrays of zeros.** The first version looked for the largest value with the minimum and the maximum, which look at every value again when they find a zero. One pass over the
  absolute values does not need that.
- **Times.** Apple M4, best of seven samples in each of two alternating runs, 1024 × 1024, in µs. NumPy 2.6.0 on one thread.

| Norm | Values | f32 first | f32 now | NumPy | f64 first | f64 now | NumPy |
|---|---|---:|---:|---:|---:|---:|---:|
| L2 | normal | 89 | 90 | 18 | 321 | 326 | 89 |
| L2 | zeros | 3,091 | 162 | 15 | 3,206 | 549 | 86 |
| L2 | near 1e-160 | | | | 5,291 | 842 | 84 |
| L2, axis 0 | normal | 278 | 288 | 140 | 256 | 259 | 277 |
| L2, axis 0 | zeros | 3,148 | 534 | 140 | 3,127 | 500 | 276 |
| L1 | normal | 75 | 77 | 182 | 250 | 250 | 256 |
| Max | normal | 94 | 147 | 108 | 193 | 127 | 214 |
| Max | zeros | 5,746 | 147 | 108 | 5,855 | 121 | 213 |

  NumPy's L2 norm of a whole array is a BLAS dot product without scaling. It gives 0 for values near 1e-170.

## 2027-01-02 · Repeat, tile, roll and split (#154)

- `repeat` and `tile` share one loop that copies each block of a dense array `count` times. `repeat` needs it once.
  `tile` runs it from the last axis to the first, so the outer axes copy blocks that are already complete.
  Each size is checked before it is multiplied, and the whole shape before memory is reserved.
- `roll` joins two slices. The shift is reduced first, so `i64.MIN` is as good as any other.
- **New error variant.** `UnevenSplit` gives the axis, its size and the number of parts. `split` refuses uneven parts like `np.split`, not like `np.array_split`.
- Not measured against NumPy. Blocks of fewer than 4 values are copied one by one, for example when `repeat` works on the last axis.

## 2027-01-02 · Repeat short blocks faster

- `repeat` along the last axis and `tile` of a column copy blocks of one value. The first version pushed each value. Now the array gets its full size first, and the loop writes into it.
  Two copies have their own loop, and more copies use `std.slice.fill`. A plain inner loop instead of `fill` was slower for three copies on the EPYC than pushing.
- Best time in µs for 1024 × 1024 values, one thread, Blood 0.0.30 and NumPy 2.6.0. The EPYC 9575F is a rented server that other work shared. [Its samples](../benchmarks/results/amd-epyc-9575f-repeat.json) also have 64 × 64.

| Call | Type | M4 before | M4 after | M4 NumPy | EPYC before | EPYC after | EPYC NumPy |
|---|---|---:|---:|---:|---:|---:|---:|
| `repeat(1, 2)` | f32 | 1,175 | 393 | 556 | 951 | 338 | 857 |
| `repeat(1, 2)` | f64 | 1,189 | 483 | 497 | 998 | 438 | 737 |
| `repeat(1, 3)` | f32 | 1,646 | 1,067 | 749 | 1,297 | 930 | 1,077 |
| `repeat(1, 3)` | f64 | 1,448 | 1,139 | 723 | 1,516 | 1,072 | 1,088 |
| `repeat(1, 16)` | f32 | 6,072 | 1,389 | 4,473 | 17,336 | 14,946 | 4,492 |
| `repeat(1, 16)` | f64 | 5,983 | 2,958 | 4,282 | 32,958 | 27,349 | 8,768 |
| `tile([1, 2])` of a column | f32 | 1,235 | 446 | 476 | 1,092 | 396 | 856 |
| `tile([1, 2])` of a column | f64 | 1,321 | 618 | 505 | 1,331 | 888 | 712 |

- **Still slow:** sixteen copies of a large array on the EPYC take 3.1 to 3.3 times NumPy's time. The result has 64 or 128 MB. For 64 × 64 f64 values the same call takes 0.75 times NumPy's time, so the memory for the result is the likely cause. This was not profiled.

## 2027-01-02 · Positions of true values

`flatnonzero` counts first, so that the list is allocated once. It then reads 64 flags at a time, skips groups without a true one,
and writes each position before it knows whether to keep it, so random flags cost no branch.

`nonzero` turns these positions into coordinates without a second walk over the mask. Positions within one row share all
coordinates but the last, so it divides once for each such run and finds its end in steps that double. The positions become the
coordinates of the last axis in place, so there is one list for each axis and no other.
