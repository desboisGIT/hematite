# Integer arrays for v0.7

Proposal for [#47](https://github.com/desboisGIT/hematite/issues/47).
Comments are open through 7 January 2027. Names below are provisional.
Examples use mathematical notation. Let L = −2^63, H = 2^63 − 1 and P = 2^53.

## Start with one signed type

Start with `i64`. It matches signed coordinates and fits the existing eight-byte
shape limit. An `i32` array would halve storage but need a widening rule for
totals. Defer smaller widths and unsigned arithmetic until we have use cases.
For example, [2147483647] + [1] gives [2147483648] in i64.

Require the same type on both sides, including scalar views, comparisons and
selection branches. Reject i64 + f64 at compile time. Automatic promotion
would make P + 1 indistinguishable from P in f64. Compare integers directly,
so [P, P + 1] == [P, P] gives the mask [true, false].

Keep `Indices` and `Mask` as public types. Replacing them with numeric tensors
would change existing callers and allow negative positions or numeric truth
values. The row maxima of [[4, 4], [0, 3]] have positions [0, 1] in
`Indices` (u64, first tie wins). Selecting [7, 8] with [true, false] gives
[7]. Using [1, 0] as a mask fails to compile.

## Arithmetic

Return a typed `.Overflow` at the first unrepresentable i64 step. Check
shapes first, then visit output elements in logical row-major order. Discard
a failed result. For a reused destination, check all values before writing.
Adding [1, 1] to [2, H] must leave an existing [8, 9] unchanged.

Wrapping can turn a positive count negative. A trap stops the host program
and still needs a check. On an Apple M4, a million additions took 0.199 ms
wrapping, 0.376 ms with trapping operators and 0.409 ms with typed errors.
The [measurement](ENGINEERING.md#integer-addition-probe) covers a single
successful pass. Prechecking a reused output would cost another pass.

- **Add, subtract and multiply** check each result. H + 1, L − 1 and H × 2
  each give `.Overflow`. H + L gives −1. Saturation would hide lost units.
- **Negation and absolute value** keep the signed type. Both fail with
  `.Overflow` on L. Negating −3 and taking its absolute value both give 3.
  An unsigned magnitude would fit but change the result type.
- **Power** takes a nonnegative i64 exponent. Check each required multiply.
  Avoid an unused final square, so H^1 gives H. Set 0^0 to 1 (empty product).
  (−2)^63 gives L and 2^63 gives `.Overflow`. Reject 2^(−1) with
  `.NegativeExponent`. A floating result would change type and lose precision.
- **Matrix products** return i64. Check each product and each addition to
  zero in increasing contraction index order. [H, H] dot [2, −2] fails on
  the first product. [H, 1] dot [1, 1] fails on addition. Both give
  `.Overflow`. An empty dot gives 0. A wider accumulator would allow more
  cancellation but would also need a bound and a separate implementation.

Use **floor division** and give a nonzero remainder the divisor's sign.
This keeps residues in [0, d) for positive d, useful for periodic indexing.
Truncation follows Blood's operators but gives negative residues.
For (div, rem), (−7, 3) gives (−3, 2), (7, −3) gives (−3, −2) and
(−7, −3) gives (2, −1). In exact arithmetic, a = b × div + rem.
Both operations on (3, 0) give `.DivisionByZero`, since zero is not a
valid divisor. On (L, −1), division gives `.Overflow` and remainder gives
0. Handle this pair before using Blood's operators so the valid remainder
survives. For fractional division, convert both operands to floats first.

## Totals and averages

Apply these rules per group, including reductions over one axis.

- **Sum** returns i64. Start at 0 and check every addition in logical order.
  The empty sum gives 0. [H, 1, −1] gives `.Overflow`, while [H, −1, 1]
  gives H. Checking only the final value needs a wider accumulator. A fixed
  order makes the failure independent of layout and SIMD width.
- **Mean** returns f64 so [1, 2] gives 1.5 instead of truncating to 1.
  Use the checked sum, round it and the count to nearest f64 (ties to even),
  then divide. [P + 1, −P] gives 0.5. Converting each input first loses
  that unit. [H, H] gives `.Overflow` even though its mean would fit.
  This cost buys one summation rule. An empty group gives `.EmptyReduction`.

## Explicit conversions

Use a fallible, exact cast whenever an integer is involved. Stop on the
first bad element. One lossy cast can change an identifier or a comparison.

- From f32 or f64, reject NaN and both infinities with `.NotFinite`.
  Check the half-open interval [−2^63, 2^63) before casting. L succeeds,
  2^63 and −2^64 give `.OutOfRange`. Comparing against H rounded to f64
  would admit 2^63. Within range, −0.0 gives 0 and −1.5 gives `.Inexact`.
  Truncation would silently discard the fraction. Round explicitly first.
- Every i64 lies within the finite range of both floats. Precision is the
  limit. Accept exactly representable values even above P. To f64, P and
  P + 2 succeed, P + 1 and H give `.Inexact`, and L succeeds. To f32,
  2^24 + 1 gives `.Inexact` and 2^24 + 2 succeeds. Check significant bits
  after removing trailing zeros. A saturating round trip can falsely accept H.
  Defer a separate rounding cast until callers need one.

## Observed behavior

Ran NumPy 2.6.0 on int64 arrays and Blood 0.0.28 release programs on an
Apple M4. Blood uses ordinary scalar operators, loops for sum, dot and power,
and explicit f64 arithmetic for mean. NumPy uses `//`, `%` and `astype`.
Cast results with warnings describe this machine only.

| Case | Proposed | NumPy | Blood |
|---|---|---|---|
| H + 1, L − 1, H × 2 | Overflow each | L, H, −2 | trap each |
| −L, abs(L) | Overflow each | L, L | trap each |
| sum([H, 1]), [H] dot [2], 2^63 | Overflow each | L, −2, L | trap each |
| div, rem of −7 by 3 | −3, 2 | −3, 2 | −2, −1 |
| div, rem of 3 by 0 | DivisionByZero each | 0, 0 with warnings | trap each |
| div, rem of L by −1 | Overflow, 0 | L with warning, 0 | trap each |
| (P + 1) + 0.0 f64 | compile error | P as f64 | compile error |
| P + 1 to f64 | Inexact | P | P |
| NaN, +∞, −∞, 2^63 to i64 | NotFinite for first three, OutOfRange for last | 0, H, L, H with cast warning | 0, H, L, H |
| −1.5 to i64 | Inexact | −1 | −1 |
| sum, mean of [1, 2] | 3 i64, 1.5 f64 | 3 i64, 1.5 f64 | 3 i64, 1.5 f64 |

## What the prototype showed

Blood rejected `Tensor.from_vec<i64>` at the `Element` bound. Adding an
implementation alone would still leave two problems. `wide` and `four`
go through f64 (P + 1 came back as P), and `row` and `update` cannot fail.
A separate slice loop with `checked_add` returned P + 2 for (P + 1) + 1
and reported `std.Overflow` for H + 1.

Keep `Element` for floats. Share shape, stride and broadcast calculations
with a separate integer owner and view. Give integer methods their own
fallible signatures and error type. Splitting the public trait would touch
existing generic callers for little benefit. Leave float signatures, error
variants, SIMD loops, reduction order and BLAS calls untouched. No integer
branch belongs in a float loop. Require existing consumer tests, bit tests
and before/after float timings before accepting an implementation.
