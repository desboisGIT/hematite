# Train a network

This guide needs Hematite v0.5.0 or newer and Blood 0.0.28 or newer. In a new project:

```sh
blood new demo && cd demo
blood pkg add github:desboisGIT/hematite@v0.5.2
blood pkg add blas
```

New to Hematite? Run [the small complete program](../README.md#train-a-network) first. This guide explains the steps of a larger one.

Every Blood snippet below is copied from [the letters example](../examples/letters), a small model that guesses the next letter of a
text. `make check-docs` compares them with its source. The [API](API.md#training-a-model) has the exact rules of each call.

## A model is a list of named tensors

There is no model type. Keep the weights in a `Vec<hematite.NamedTensor<T>>` and write a function that uses them. Two of its items:

```blood
hematite.NamedTensor { name: "scale", value: hematite.Tensor.ones<T>([width])? }
hematite.NamedTensor { name: "shift", value: hematite.Tensor.zeros<T>([width])? }
```

The order matters: `w[0]` in the graph is the first tensor of the list. The names are for the saved file.

## Choose the starting weights

Start a scale at one, and a shift or bias at zero, as above. Draw matrices at random:

```blood
hematite.NamedTensor { name: "embedding", value: random<T>([letters, EMBEDDING], 1.0, mut rng)? }
hematite.NamedTensor { name: "hidden", value: hematite.Tensor.he_normal<T>([inputs, width], mut rng)? }
```

`random` is a function of the example. It multiplies normal values by a size:

```blood
let values = hematite.Tensor.normal<f64>(shape, mut rng)?
values.view().scale(size)?.view().convert<f64, T>()
```

`he_normal` is for a layer followed by `relu`, and draws normal values of size sqrt(2 / inputs). `xavier_uniform` is for tanh or sigmoid.
Both read a matrix as `[inputs, outputs]`, for `x.matmul(w)`. PyTorch stores dense weights the other way round, as
`[outputs, inputs]`. Filters are `[outputs, channels, rows, columns]`, as in PyTorch. The generator comes from `std.rand.seeded(seed)`, so
the same seed gives the same weights.

## Take one training step

Make a new graph for each step. It holds every value until it is dropped.

```blood
let g = hematite.Graph.new<f32>()
let w = g.inputs(weights)
let h = letters.model.hidden(mut g, w, before)?
let kept = g.dropout(h, DROPOUT, mut rng)?
let scores = letters.model.output(mut g, w, kept)?
let loss = g.cross_entropy(scores, next)?
let slopes = g.gradient(loss, w)?
adam.step(mut weights, g.values(slopes)?)?
```

`next` holds the right class of each row. Create the optimizer once, before the loop, with `hematite.Adam.new(weights, RATE)?`.
It remembers earlier steps. Matrix products and `gradient` need a `blas` provider. In `main`, write `provide { std.sys.Host, hematite.Portable } { ... }`.

## Make an embedding

An embedding is a matrix with one row per letter or word. `take` picks the rows, and `reshape` joins the rows of each sample.
`before` holds `CONTEXT` classes for each sample, one sample after the other.
A row that is picked more than once gets the sum of its gradients.

```blood
let vectors = g.take(w[0], 0, before)?
let rows = g.reshape(vectors, [before.len() / CONTEXT, CONTEXT * EMBEDDING])?
```

## Draw random batches

Draw positions with the same generator. `range_u64` includes the first bound and excludes the second.

```blood
for _ in 0..BATCH { positions.push(rng.range_u64(letters.model.CONTEXT, end)) }
```

Then copy the inputs and the answers of those positions into two lists:

```blood
for p in positions {
    for i in p - CONTEXT..p { before.push(text[i]) }
    next.push(text[p])
}
```

For rows of a tensor, use `x.view().take(0, positions)?` with `i64` positions. Keep some data out of training, here
the last tenth of the text, to measure the model.

## Use dropout only while training

There is no training switch. Split the model where dropout goes. The training step above calls `hidden`, `dropout` and
`output`. To predict, leave `dropout` out:

```blood
let h = hidden(mut g, w, before)?
let scores = output(mut g, w, h)?
g.value(scores)?.to_tensor()
```

## Write one model for f32 and f64

Give each function a type `T` with these three bounds. Train with `Graph<f32>` and check gradients with `Graph<f64>`.
To turn an f64 array into `T`, use `convert<f64, T>()`, as in `random` above.

```blood
pub fn hidden<T: hematite.Element + Copy + std.Storable>(mut g: hematite.Graph<T>, w: [hematite.Node], before: [i64]) -> hematite.Node
    needs { blas.Blas } fails { hematite.Error, blas.Error } {
```

## Check a gradient

`check_gradient` compares one weight at a time with finite differences. Put its node in place of the weight. Use f64 and
a small model, because it runs the function 4n + 2 times for n elements.

```blood
for i in 0..weights.len() {
    let report = hematite.check_gradient(weights[i].value.view(), |mut g, x| {
        let w = g.inputs(weights)
        w[i] = x
        let h = letters.model.hidden(mut g, w, before)?
        let scores = letters.model.output(mut g, w, h)?
        g.cross_entropy(scores, next)?
    })?
    assert report.error < 1.0e-4
}
```

## Save and load the weights

```blood
std.sys.Fs.write("${args[1]}/model.safetensors", hematite.to_safetensors(weights)?)?
```

In another program:

```blood
let weights = hematite.from_safetensors<f32>(std.sys.Fs.read(args[1])?)?
```

The order, names and bits stay the same. The state of the optimizer is not saved, so training cannot continue exactly where it stopped.

## Draw a class from scores

`argmax` always gives the likeliest class. To draw one by its chance, subtract the chances from a random number until it is
below zero. `scores` is one row, such as `all.view().select(0, 0)?`.

```blood
let chances = scores.log_softmax()?.view().exp()
let left = rng.unit()
for i in 0..chances.len() {
    left -= chances.as_slice()[i].to_f64()
    if left < 0.0 { return i.to_i64() }
}
// Rounding can leave a tiny rest.
chances.view().argmax()?.to_i64()
```

## Try a change that is not released yet

To use something that is on `main` and not in a release, install one commit instead of a version:

```sh
git ls-remote https://github.com/desboisGIT/hematite.git main   # prints the newest commit
blood pkg add github:desboisGIT/hematite --rev FULL_SHA
```

Replace `FULL_SHA` with all 40 characters of the commit. Blood refuses a shorter one.
