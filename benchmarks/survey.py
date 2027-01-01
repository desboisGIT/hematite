"""Time the everyday array functions of this checkout and of NumPy. Writes every sample as JSON and prints a table, slowest first.

Each line of JOBS has a name, the Blood expression and the NumPy expression. Both see the same inputs:
x and y are n × n with values from 0.01 to 12.4, z is x - 6, row is 1 × n, column is n × 1, m is the mask z > 0.
"""

import argparse
import datetime
import json
import os
from pathlib import Path
import statistics
import subprocess
import time

from run import metadata
import numpy as np

JOBS = """
add | x.add(y)? | x + y
add a row | x.add(row)? | x + row
add a column | x.add(column)? | x + column
multiply | x.mul(y)? | x * y
divide | x.div(y)? | x / y
scale | x.scale(1.5)? | x * 1.5
maximum | x.maximum(y)? | np.maximum(x, y)
clip | z.clip(num<T>(-2.0), num<T>(2.0))? | np.clip(z, -2., 2.)
abs | z.abs() | np.abs(z)
sqrt | x.sqrt() | np.sqrt(x)
exp | z.exp() | np.exp(z)
expm1 | z.expm1() | np.expm1(z)
log | x.log() | np.log(x)
log1p | x.log1p() | np.log1p(x)
sin | x.sin() | np.sin(x)
cos | x.cos() | np.cos(x)
tan | x.tan() | np.tan(x)
pow 2 | x.pow(num<T>(2.0)) | np.power(x, 2.)
pow 3 | x.pow(num<T>(3.0)) | np.power(x, 3.)
pow 0.7 | x.pow(num<T>(0.7)) | np.power(x, .7)
sum | #x.sum() | np.sum(x)
mean | #x.reduce(.Mean)? | np.mean(x)
max | #x.reduce(.Max)? | np.max(x)
sum of columns | x.reduce_axis(0, .Sum)? | np.sum(x, axis=0)
sum of rows | x.reduce_axis(1, .Sum)? | np.sum(x, axis=1)
mean of columns | x.reduce_axis(0, .Mean)? | np.mean(x, axis=0)
max of columns | x.reduce_axis(0, .Max)? | np.max(x, axis=0)
max of rows | x.reduce_axis(1, .Max)? | np.max(x, axis=1)
std | #x.stddev()? | np.std(x)
std of columns | x.stddev_axis(0)? | np.std(x, axis=0)
std of rows | x.stddev_axis(1)? | np.std(x, axis=1)
argmax | %x.argmax()? | np.argmax(x)
argmax of rows | %x.argmax_axis(1)?.as_slice()[0] | np.argmax(x, axis=1)
cumsum of rows | x.cumsum()? | np.cumsum(x, axis=-1)
diff of rows | x.diff()? | np.diff(x)
compare | %x.compare(.Gt, y)?.as_slice().len() | x > y
is finite | %x.is_finite().as_slice().len() | np.isfinite(x)
count true | %m.count_true() | np.count_nonzero(m)
where | m.where(x, y)? | np.where(m, x, y)
pick by mask | x.select_where(m)? | x[m]
take rows | x.take(0, order)? | x[order]
take columns | x.take(1, order)? | np.take(x, order, axis=1)
concatenate rows | hematite.concatenate([x.slice(0, hematite.Slice {})?, y.slice(0, hematite.Slice {})?])? | np.concatenate([x, y])
concatenate columns | hematite.concatenate([x.slice(0, hematite.Slice {})?, y.slice(0, hematite.Slice {})?], 1)? | np.concatenate([x, y], axis=1)
copy | x.to_tensor() | x.copy()
copy transposed | x.transpose()?.to_tensor() | x.T.copy()
copy every second column | x.slice(1, hematite.Slice { step: 2 })?.to_tensor() | x[:, ::2].copy()
to f32 | x.convert<T, f32>() | x.astype(np.float32)
to f64 | x.convert<T, f64>() | x.astype(np.float64)
zeros | hematite.Tensor.zeros<T>([n, n])? | np.zeros((n, n), dtype)
full | hematite.Tensor.full<T>([n, n], num<T>(7.0))? | np.full((n, n), 7., dtype)
arange | hematite.Tensor.arange<T>(0, (n * n).to_i64())? | np.arange(0, n * n, dtype=dtype)
linspace | hematite.Tensor.linspace<T>(num<T>(0.0), num<T>(1.0), n * n)? | np.linspace(0., 1., n * n, dtype=dtype)
uniform | hematite.Tensor.uniform<T>([n, n], mut rng)? | rng.random((n, n), dtype)
normal | hematite.Tensor.normal<T>([n, n], mut rng)? | rng.standard_normal((n, n), dtype)
shift | x.shift(1.5)? | x + 1.5
"""
ROWS = [[part.strip() for part in line.split(" | ")] for line in JOBS.strip().splitlines()]
SIZES, SAMPLES, SPAN = (8, 128, 1024), 7, 2_000_000


def program():
    arms = []
    for i, (_, blood, _) in enumerate(ROWS):
        value = f"wide({blood[1:]})" if blood[0] == "#" else f"{blood[1:]}.to_f64()" if blood[0] == "%" else f"first({blood})"
        arms.append(f"        {i} => {value},")
    return """// Written by survey.py.
namespace benchmarks.survey

fn num<T: hematite.Element + Copy + std.Storable>(x: f64) -> T { hematite.Element.narrow<T>(x) }
fn wide<T: hematite.Element + Copy + std.Storable>(x: T) -> f64 { hematite.Element.wide<T>(x) }
fn first<T: hematite.Element + Copy + std.Storable>(t: hematite.Tensor<T>) -> f64 { wide(t.as_slice()[0]) }

@inline(never)
fn run<T: hematite.Element + Copy + std.Storable>(job: u64, n: u64, x: hematite.View<T>, y: hematite.View<T>, z: hematite.View<T>,
    row: hematite.View<T>, column: hematite.View<T>, m: hematite.Mask, order: [i64], mut rng: std.rand.Rng) -> f64 fails { hematite.Error } {
    match job {
""" + "\n".join(arms) + """
        _ => 0.0,
    }
}

fn filled<T: hematite.Element + Copy + std.Storable>(shape: [u64], seed: u64, less: f64) -> hematite.Tensor<T> fails { hematite.Error } {
    let a = Vec.with_capacity<T>(shape[0] * shape[1])
    for i in 0..shape[0] * shape[1] { a.push(num<T>((1 + (i * 7919 + seed) % 1240).to_f64() / 100.0 - less)) }
    hematite.Tensor.from_vec<T>(shape, move a)?
}

fn measure<T: hematite.Element + Copy + std.Storable>(n: u64) needs { std.sys.Host } fails { hematite.Error, std.sys.IoError } {
    let x = filled<T>([n, n], 0, 0.0)?
    let y = filled<T>([n, n], 611, 0.0)?
    let z = filled<T>([n, n], 0, 6.0)?
    let row = filled<T>([1, n], 5, 0.0)?
    let column = filled<T>([n, 1], 5, 0.0)?
    let m = z.view().compare(.Gt, hematite.Tensor.scalar<T>(num<T>(0.0)).view())?
    let order: Vec<i64> = []
    for i in 0..n { order.push(((i * 5 + 3) % n).to_i64()) }
    let rng = std.rand.seeded(1)
    for job in 0..JOBS {
        let calls: u64 = 1
        // Double the calls until one sample takes long enough.
        loop {
            let start = std.perf.now_ns()
            for _ in 0..calls { let _ = run(job, n, x.view(), y.view(), z.view(), row.view(), column.view(), m, order, mut rng)?.black_box() }
            if std.perf.now_ns() - start >= SPAN { break }
            calls *= 2
        }
        for _ in 0..SAMPLES {
            let start = std.perf.now_ns()
            for _ in 0..calls { let _ = run(job, n, x.view(), y.view(), z.view(), row.view(), column.view(), m, order, mut rng)?.black_box() }
            let ns = std.perf.now_ns() - start
            std.sys.Stdio.write_out("$job $n ${8 * hematite.Element.size<T>()} $calls $ns\\n")?
        }
    }
}

pub fn main() fails { hematite.Error, std.sys.IoError } {
    provide { std.sys.Host } { for n in [SIZES] {
        measure<f32>(n)?
        measure<f64>(n)?
    } }
}
""".replace("JOBS", str(len(ROWS))).replace("SPAN", str(SPAN)).replace("SAMPLES", str(SAMPLES)).replace("[SIZES]", "[" + ", ".join(f"{n}u64" for n in SIZES) + "]")


def blood(binary):
    rows = {}
    for line in subprocess.check_output([binary], text=True).splitlines():
        job, n, bits, calls, ns = map(int, line.split())
        rows.setdefault((ROWS[job][0], n, bits), []).append(ns / calls / 1000)
    return rows


def numpy():
    rows = {}
    for n in SIZES:
        for bits, dtype in ((32, np.float32), (64, np.float64)):
            fill = lambda shape, seed: ((1 + (np.arange(shape[0] * shape[1]) * 7919 + seed) % 1240) / 100.0).astype(dtype).reshape(shape)
            x, y, row, column = fill((n, n), 0), fill((n, n), 611), fill((1, n), 5), fill((n, 1), 5)
            z = (x.astype(np.float64) - 6.0).astype(dtype)
            names = dict(np=np, n=n, dtype=dtype, x=x, y=y, z=z, row=row, column=column, m=z > 0, order=(np.arange(n) * 5 + 3) % n, rng=np.random.default_rng(1))
            for name, _, expression in ROWS:
                f = eval(f"lambda: {expression}", names)
                calls = 1
                while True:
                    start = time.perf_counter_ns()
                    for _ in range(calls): f()
                    if time.perf_counter_ns() - start >= SPAN: break
                    calls *= 2
                samples = []
                for _ in range(SAMPLES):
                    start = time.perf_counter_ns()
                    for _ in range(calls): f()
                    samples.append((time.perf_counter_ns() - start) / calls / 1000)
                rows[name, n, bits] = samples
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--passes", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    Path("benchmarks/survey.blood").write_text(program())
    subprocess.run(["blood", "build", "--release", "benchmarks.survey.main", "-o", "build/survey"], check=True)
    info, load, samples = metadata(), [os.getloadavg()], {}
    for i in range(args.passes):
        sides = [("hematite", lambda: blood("build/survey")), ("numpy", numpy)]
        for side, f in sides if i % 2 == 0 else sides[::-1]:
            for key, values in f().items():
                samples.setdefault(key, {}).setdefault(side, []).extend(values)
    load.append(os.getloadavg())
    results = [dict(function=name, n=n, bits=bits, **{f"{side}_us": [round(v, 4) for v in values] for side, values in sides.items()})
               for (name, n, bits), sides in samples.items()]
    args.output.write_text(json.dumps(dict(date=datetime.date.today().isoformat(), load=load, environment=info, results=results), indent=1) + "\n")
    middle = {(r["function"], r["n"], r["bits"]): [statistics.median(r[f"{side}_us"]) for side in ("hematite", "numpy")] for r in results}
    columns = [(n, bits) for n in SIZES for bits in (32, 64)]
    ratio = lambda name, c: middle[(name, *c)][0] / middle[(name, *c)][1]
    print("| Function | " + " | ".join(f"{n}², f{bits}" for n, bits in columns) + " | µs, 1024², f64 | NumPy |\n|---|" + "---:|" * (len(columns) + 2))
    for name in sorted((r[0] for r in ROWS), key=lambda name: -max(ratio(name, c) for c in columns if c[0] > 8)):
        us = middle[name, 1024, 64]
        print(f"| {name} | " + " | ".join(f"{ratio(name, c):.2f}" for c in columns) + f" | {us[0]:,.0f} | {us[1]:,.0f} |")


if __name__ == "__main__":
    main()
