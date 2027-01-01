# A convolutional digit reader

[Train](train.blood) a network on [8 by 8 digits](../digits/README.md) and
[predict](predict.blood) in another Blood program. Both call the same
[model](model.blood). All products use `hematite.Portable`. No FFI is needed.

From the repository root, run these commands with Blood 0.0.30.

```sh
blood pkg fetch
mkdir -p build/image-weights
blood build --release --frozen images.train.main -o build/train-images
blood build --release --frozen images.predict.main -o build/predict-images
data=examples/digits/data/digits.csv
build/train-images "$data" build/image-weights 1437 1 30
build/predict-images "$data" build/image-weights/model.safetensors 1437 build/image-weights/reload.npy
cmp build/image-weights/scores.npy build/image-weights/reload.npy
```

The last three training arguments are the number of training rows, seed and epochs.
The trainer prints training nanoseconds and the number right on the remaining rows.
Each row of the score file has ten f32 values. The largest score gives the digit,
counting from zero. The predictor skips the training rows. Use zero to predict
every row of a new CSV in the same format (64 pixels in [0, 1] and a label, which it ignores).

The model has two weights. Sixteen 3 by 3 filters with one pixel of zero padding
give 16 maps of size 8 by 8. ReLU and 2 by 2 max pooling leave 256 values per image.
A 256 by 10 matrix turns them into scores. Each batch builds a new graph.
One call to `gradient` differentiates mean cross-entropy for both weights.
Adam keeps its state across batches.

## Five seeds on Apple M4

[Raw runs and environment](../../benchmarks/results/apple-m4-images.json) on macOS 27.3.1,
31 December 2026. Blood 0.0.28 and PyTorch 2.16.0 each used one CPU thread.

| Implementation | Correct out of 360, seeds 1 to 5 | Mean accuracy | Median training time | Median peak RSS |
|---|---|---:|---:|---:|
| Blood | 336, 337, 338, 341, 337 | 93.83% | 262.15 ms | 10.45 MiB |
| PyTorch | 336, 337, 338, 341, 337 | 93.83% | 227.34 ms | 331.27 MiB |

Blood took 1.15 times as long by the two medians. Peak RSS covers each entire process,
including imports, data and scoring. It cannot tell us how much memory training alone needs.

Both use f32 weights and images. Blood generates He normal weights from each seed.
Zero epochs exports those weights as safetensors for PyTorch and writes the first
loss and gradients. Blood repeats the same initialization for training. Across seeds
the largest absolute differences were 2.39e-7 for loss and 7.46e-8 for gradients
(upper bounds rounded up). The separate Blood predictor reproduced all 3,600 score
values bit for bit for each seed.

We [chose the epoch count](../../docs/ENGINEERING.md#2026-12-31--convolutional-digit-reader-59)
on the first 1,437 rows only. Both train on those rows in file order for 30 epochs
with batches of 64, then 29 at the end of each epoch. Both use Adam at 0.01,
betas 0.9 and 0.999 and epsilon 1e-8. Hematite keeps Adam state in f64 and PyTorch
uses f32. Only the training loop is timed, including the first update.
The [driver](../../benchmarks/images.py) alternates which program runs first.
It records the 1, 5 and 15 minute load averages before each run.

To repeat on macOS, use a temporary environment and run from the root after fetching dependencies.

```sh
envdir=$(mktemp -d)
python3 -m venv "$envdir"
"$envdir/bin/python" -m pip install numpy==2.6.0 torch==2.16.0 safetensors==0.8.0
"$envdir/bin/python" benchmarks/images.py > images-results.json
```

`make examples` needs only Blood and NumPy for this check. It trains for five epochs
on 1,200 rows and compares every score byte on the next 237.
