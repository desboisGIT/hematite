# Changelog

## v0.2.0 · Scientific computing

**Added**

- Elementwise math: `abs`, `sqrt`, `exp`, `expm1`, `log`, `log1p`, `sin`, `cos`, `tan`, `pow` and `clip`.
- Masks: `compare`, `is_nan`, `is_finite`, `where`, `any`, `all` and `count_true`.
- Statistics: variance, standard deviation, covariance and correlation, with optional BLAS versions of the last two.
- Positions and scans: `argmin`, `argmax`, `diff` and `cumsum`.
- Creation: `arange`, `linspace`, `uniform`, `normal`, `zeros_like`, `ones_like` and `full_like`.
- Shape: `concatenate`, `stack`, `expand_dims` and `squeeze`.
- NumPy `.npy` files, version 1.0 with little-endian f64 values in C order.
- Three complete example programs and a tested recipe for most operations.

**Faster** (medians on an Apple M4 at 1024 × 1024, compared with v0.1.0)

- Column sums 3.0×, column centering 2.1×, sums of transposed arrays 2.4× and transposed copies 2.2×.
  Results keep the same bits.

**Upgrading from v0.1.0**

- Existing calls keep working. Change the tag and run `blood pkg lock`.
- `hematite.Error` has seven new variants. If you `match` on it without a catch-all arm, the compiler
  will ask you to handle `EmptyInput`, `JoinShape`, `NotSingleton`, `InvalidBounds`, `DegreesOfFreedom`, `InvalidNpy`
  and `UnsupportedNpy`.
- The agent skill moved from `SKILL.md` to `skills/hematite/SKILL.md`.

**Planned change:** v0.3 adds `f32`. `Tensor` and `View` will then name their element type, as in
`Tensor<f64>`. Method calls stay the same, but type names in your signatures will need the addition.

## v0.1.0 · Reliable arrays

Checked f64 arrays with borrowed strided views, slicing, broadcasting, SIMD arithmetic, compensated
reductions and batched matrix products through Blood's BLAS service.
