"""Compare the speed of two commits on this machine and write a Markdown table.

Both commits run the benchmark programs of the new one, so a changed benchmark does not look like a changed library.
A slow workload is measured a second time, and reported only if it is slow again. A slowdown never fails the script.
"""

import argparse
import io
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tarfile
import tempfile

from run import SCIENCE, THREADS, blood_samples, command, metadata, workloads

LIMIT = 1.10
PROGRAMS = {"arrays": "benchmarks.main", "science": "benchmarks.science.main",
            "digits": "digits.network.main", "images": "images.train.main"}
# These folders hold the programs and their data. The library is outside them.
SHARED = ("benchmarks", "examples/digits", "examples/images")
DATA = "examples/digits/data/digits.csv"


def unpack(revision, folder):
    archive = subprocess.check_output(["git", "archive", "--format=tar", revision])
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        source.extractall(folder, filter="data")


def toolchain(revision):
    """The Blood version that this commit pins."""
    return re.search(r'toolchain: "([^"]+)"', command("git", "show", f"{revision}:workspace.blood"))[1]


def publish(text):
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            summary.write(text)


def build(tree, entry, binary):
    binary.parent.mkdir(exist_ok=True)
    done = subprocess.run(["blood", "build", "--release", "--frozen", entry, "-o", binary], cwd=tree)
    return done.returncode == 0


def build_all(base, head, tmp):
    """Return, for each program, its two binaries and whether the base used its own copy of the program."""
    trees = {name: tmp / name for name in ("base", "head", "mixed")}
    for name, revision in (("base", base), ("head", head), ("mixed", base)):
        unpack(revision, trees[name])
    for folder in SHARED:
        shutil.rmtree(trees["mixed"] / folder, ignore_errors=True)
        if (trees["head"] / folder).exists():
            shutil.copytree(trees["head"] / folder, trees["mixed"] / folder)
    for name in ("base", "head"):
        subprocess.run(["blood", "pkg", "fetch"], cwd=trees[name], check=True)
    built = {}
    for program, entry in PROGRAMS.items():
        # The same file name on both sides, because it can end up inside the binary.
        new, old = tmp / "new" / program, tmp / "old" / program
        if not build(trees["head"], entry, new):
            raise SystemExit(f"{entry} does not build at {head}")
        own = not build(trees["mixed"], entry, old)
        if own and not build(trees["base"], entry, old):
            old = None
        built[program] = (old, new, own)
    return built


def run_once(program, binary, op, n, iterations, samples, tmp):
    """Median time of one call in one process, in nanoseconds."""
    if program == "digits":
        times = [json.loads(command(binary, DATA, tmp))["nanoseconds"]]
    elif program == "images":
        times = [json.loads(command(binary, DATA, tmp, "1437", "1", str(iterations)))["nanoseconds"]]
    else:
        # The plain loops of `reference` take most of the time, and vary the least.
        times, _ = blood_samples(binary, op, n, iterations, 1 if op == "reference" else samples)
    return statistics.median(times) / iterations


def compare(work, built, rounds, samples, tmp):
    """Alternate the two builds. The ratio is the median over pairs of neighbouring runs."""
    program, op, n, iterations = work
    old, new, _ = built[program]
    times = {"base": [], "head": []}
    for i in range(rounds):
        for side in (("base", "head") if i % 2 == 0 else ("head", "base")):
            binary = old if side == "base" else new
            try:
                times[side].append(run_once(program, binary, op, n, iterations, samples, tmp))
            except (subprocess.CalledProcessError, ValueError, KeyError):
                if side == "head":
                    raise
                return None
    return dict(times, ratio=statistics.median(h / b for b, h in zip(times["base"], times["head"])))


def plan():
    for op, n, iterations in workloads():
        if op != "direct":  # calls BLAS without Hematite
            yield "science" if op in SCIENCE else "arrays", op, n, iterations
    yield "digits", "train_digits", 1437, 1
    yield "images", "train_images", 1437, 10


def report(rows, built, limit, base, head):
    slow = [r for r in rows if r["slow"]]
    text = ["## Speed against the base", "", f"Base `{base[:12]}`, new `{head[:12]}`.", ""]
    if not rows or all(r["state"] == "same" for r in rows):
        return "\n".join(text + ["All benchmark programs are byte for byte the same in both builds. Nothing was timed.", ""])
    if slow:
        text.append(f"**{len(slow)} of {len(rows)} workloads got slower**, more than {limit:.2f} times the base time in two measurements.")
    else:
        text.append(f"No workload was more than {limit:.2f} times the base time in two measurements.")
    own = [PROGRAMS[p] for p, (old, _, own) in built.items() if own and old]
    if own:
        text += ["", f"The new {', '.join(own)} does not build with the base library, so the base ran its own version. "
                 "A changed benchmark can change these ratios."]
    text += ["", "| Workload | n | Base µs | New µs | Ratio | Repeated | |", "|---|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        first, again = r["first"], r["again"]
        name = f"| {r['workload']} | {r['n']} "
        if first is None:
            note = "same binary" if r["state"] == "same" else "no result from the base"
            text.append(name + f"| | | | | {note} |")
            continue
        old, new = (statistics.median(first[s]) / 1000 for s in ("base", "head"))
        repeat = f"{again['ratio']:.2f}" if again else ""
        note = "**slower**" if r["slow"] else "not confirmed" if again else ""
        text.append(name + f"| {old:,.1f} | {new:,.1f} | {first['ratio']:.2f} | {repeat} | {note} |")
    text += ["", "A ratio above 1 means the new code is slower. "
             "[How to read this table](https://github.com/desboisGIT/hematite/blob/main/benchmarks/README.md#speed-of-a-pull-request)", ""]
    return "\n".join(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="HEAD^1", help="commit to compare with")
    parser.add_argument("--head", default="HEAD", help="commit to measure")
    parser.add_argument("--limit", type=float, default=LIMIT, help="ratio that counts as slow")
    parser.add_argument("--rounds", type=int, default=8, help="pairs of runs for each workload")
    parser.add_argument("--samples", type=int, default=5, help="samples in one run")
    parser.add_argument("--always", action="store_true", help="time identical binaries too, to measure noise")
    parser.add_argument("--out", type=Path, default=Path("build/pull-request.json"))
    args = parser.parse_args()
    if args.rounds < 1 or args.samples < 1:
        parser.error("--rounds and --samples must be positive")
    base, head = (command("git", "rev-parse", "--verify", f"{r}^{{commit}}") for r in (args.base, args.head))
    old, new = toolchain(base), toolchain(head)
    if old != new:
        # One machine has one Blood, and it refuses the locked packages of the other version.
        args.out.parent.mkdir(exist_ok=True)
        args.out.write_text(json.dumps(dict(base=base, head=head, skipped=f"Blood {old} to {new}")) + "\n")
        publish(f"## Speed against the base\n\nNot measured: the base pins Blood {old} and this commit Blood {new}.\n")
        return
    environment = metadata()
    print(json.dumps(environment), flush=True)
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        built = build_all(base, head, tmp)
        rows = []
        for work in plan():
            old, new, _ = built[work[0]]
            state = "new" if old is None else "timed"
            if old and not args.always and old.read_bytes() == new.read_bytes():
                state = "same"
            first = compare(work, built, args.rounds, args.samples, tmp) if state == "timed" else None
            rows.append(dict(program=work[0], workload=work[1], n=work[2], iterations=work[3], state=state,
                             first=first, again=None, slow=False))
            if first:
                print(f"{work[1]:12} {work[2]:5} {first['ratio']:.3f}", flush=True)
        # Repeat after the whole first pass, so one busy moment of the machine cannot cause both results.
        for row in rows:
            if row["first"] and row["first"]["ratio"] > args.limit:
                work = tuple(row[k] for k in ("program", "workload", "n", "iterations"))
                row["again"] = compare(work, built, 2 * args.rounds, args.samples, tmp)
                row["slow"] = bool(row["again"]) and row["again"]["ratio"] > args.limit
                if row["again"]:
                    print(f"{work[1]:12} {work[2]:5} {row['again']['ratio']:.3f} repeated", flush=True)
    result = dict(environment=environment, threads=THREADS, base=base, head=head, limit=args.limit, rounds=args.rounds,
                  samples=args.samples, rows=rows)
    args.out.parent.mkdir(exist_ok=True)
    args.out.write_text(json.dumps(result) + "\n")
    publish(report(rows, built, args.limit, base, head))
    if os.getenv("GITHUB_ACTIONS") and any(r["slow"] for r in rows):
        print("::warning title=Slower than the base::Some workloads got slower. The table is in the job summary.")


if __name__ == "__main__":
    main()
