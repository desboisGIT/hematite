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
  pass on 0.0.28. The 83 present at 943aff0 also passed on macOS arm64 with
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
