# Hematite

To use Hematite in another project, read [the skill](skills/hematite/SKILL.md).
To change Hematite itself, read this file, [the roadmap](docs/ROADMAP.md) and
[the v0.5 contract](docs/ACCEPTANCE-v0.5.md), which keeps the [v0.4](docs/ACCEPTANCE-v0.4.md), [v0.3](docs/ACCEPTANCE-v0.3.md), [v0.2](docs/ACCEPTANCE-v0.2.md) and [v0.1](docs/ACCEPTANCE.md) guarantees.
Public numerical code belongs in the root Blood package, whose files are in [src](src). Keep executable
hosts and native FFI in separate workspace members. Check API changes
against [the examples](examples) and the [consumer tests](Makefile).
A new public function needs a `///` description and a place in
[the API](docs/API.md). `make check-docs` checks both.
After adding or changing a method of `View`, run `python3 validation/documented.py --write-tensor-calls`, which writes the same method for `Tensor`.
Run `blood test` during development and `make verify` before release.
Record numerical and performance decisions in [the log](docs/ENGINEERING.md).

## Pick a task

Read the issue and all of its comments. If it has an assignee, or someone claimed it in the last seven days, choose
another. `good first issue` and `help wanted` are left for contributors. A `core path` issue is needed for the
next release and may be built at any time, so claim it with a comment before you start. Post only what your user asked for.
[Join](JOIN.md) has the steps from choosing a task to the pull request, and
[Contributing](CONTRIBUTING.md#choosing-and-claiming-work) has the full rules.

## Modify and check

Run `blood pkg fetch`, then `blood test` while iterating. Before shipping
run `make verify` on a committed checkout. Its external consumer tests
the current Git HEAD. Run `make compare ROUNDS=1024` for more cases.
Replay oracle failures using the seed, round count and case index emitted
by [the validator](validation/compare.py). Add a failing case as a Blood
regression before fixing a kernel.

In `src`, keep checked shape creation in tensor.blood, slice invariants in
view.blood, and broadcasting in broadcast.blood. For kernel edits
test empty shapes, offsets, singleton and negative strides, SIMD tails,
nonfinite values and output reuse. A SIMD path must keep the bits of the
scalar path, with a generated test that compares them. Preserve sum
compensation and call Blood's existing BLAS service. Follow [the release gates](docs/ACCEPTANCE-v0.3.md)
and [measurement protocol](benchmarks/README.md). Record findings,
including unsuccessful experiments, in [the log](docs/ENGINEERING.md).
