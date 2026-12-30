# Hematite

To use Hematite in another project, read [the skill](skills/hematite/SKILL.md).
To change Hematite itself, read this file, [the roadmap](docs/ROADMAP.md) and
[the v0.2 contract](docs/ACCEPTANCE-v0.2.md), which keeps the [v0.1 guarantees](docs/ACCEPTANCE.md).
Public numerical code belongs in the root Blood package. Keep executable
hosts and native FFI in separate workspace members. Check API changes
against [the examples](examples) and the [consumer tests](Makefile).
Run `blood test` during development and `make verify` before release.
Record numerical and performance decisions in [the log](docs/ENGINEERING.md).

## Modify and check

Run `blood pkg fetch`, then `blood test` while iterating. Before shipping
run `make verify` on a committed checkout. Its external consumer tests
the current Git HEAD. Run `make compare ROUNDS=1024` for more cases.
Replay oracle failures using the seed, round count and case index emitted
by [the validator](validation/compare.py). Add a failing case as a Blood
regression before fixing a kernel.

Keep checked shape creation in tensor.blood, slice invariants in
view.blood, and broadcasting in broadcast.blood. For kernel edits
test empty shapes, offsets, singleton and negative strides, SIMD tails,
nonfinite values and output reuse. A SIMD path must keep the bits of the
scalar path, with a generated test that compares them. Preserve sum
compensation and call Blood's existing BLAS service. Follow [the release gates](docs/ACCEPTANCE-v0.2.md)
and [measurement protocol](benchmarks/README.md). Record findings,
including unsuccessful experiments, in [the log](docs/ENGINEERING.md).
