# Train a network

This guide needs Hematite v0.5.2 or newer and Blood 0.0.28 or newer. In a new project:

```sh
blood new demo && cd demo
blood pkg add github:desboisGIT/hematite@v0.5.2
blood pkg add blas
```

New to Hematite? Run [the small complete program](../README.md#train-a-network) first. This guide explains the steps of a larger one.

Most Blood snippets below are copied from [the letters example](../examples/letters), a small model that guesses the next letter of a
text. Those about attention and batch normalization come from [the recall example](../examples/recall.blood) and
[the cookbook tests](../examples/cookbook_tests.blood). `make check-docs` compares them all with their source. The [API](API.md#training-a-model) has the exact rules of each call.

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

For rows of a tensor, use `x.view().take(0, positions)?` with `i64` positions. To see every row once in each round,
cut a random order into batches, as in [the cookbook](COOKBOOK.md#shuffled-batches). Keep some data out of training, here
the last tenth of the text, to measure the model.

## Use dropout only while training

There is no training switch. Split the model where dropout goes. The training step above calls `hidden`, `dropout` and
`output`. To predict, leave `dropout` out:

```blood
let h = hidden(mut g, w, before)?
let scores = output(mut g, w, h)?
g.value(scores)?.to_tensor()
```

## Use batch normalization

Not in v0.5.2: it needs [a commit from `main`](#try-a-change-that-is-not-released-yet).

Batch normalization gives each column of a batch mean 0 and variance 1. When you predict, there may be no batch, so the program keeps a running mean
and variance. They are tensors of your own, beside the weights. For a layer of 24 values:

```blood
let mean = hematite.Tensor.zeros<f32>([1, 24])?
let variance = hematite.Tensor.ones<f32>([1, 24])?
```

In each training step, normalize the result of the matrix product:

```blood
let norm = g.batch_norm(g.matmul(input, w[0])?, [0])?
```

`norm.value` is a node. Multiply it by a learned scale and add a learned shift, which start at one and zero. Here `level` is `norm.value`:

```blood
let h = g.relu(g.add(g.mul(level, w[1])?, w[2])?)?
```

After the step of the optimizer, move the running values a tenth of the way to those of the batch:

```blood
mean = mean.view().scale(0.9)?.view().add(norm.mean.view().scale(0.1)?.view())?
variance = variance.view().scale(0.9)?.view().add(norm.variance.view().scale(0.1)?.view())?
```

To predict, use them in place of the batch:

```blood
let level = g.batch_norm_saved(g.matmul(g.input(x.view()), w[0])?, mean.view(), variance.view())?
```

- **Images:** after `conv2d` use the axes `[0, 2, 3]`. The running values, the scale and the shift then have shape `[1, channels, 1, 1]`.
- **Two variances:** the layer divides by n inside, and `norm.variance` divides by n - 1. PyTorch does both too, so its saved values fit here.
- **Save them** with the weights, but do not pass them to the optimizer.
- A batch of one row is refused. Leave out a last batch of one row.

## Use attention

Not in v0.5.2: it needs [a commit from `main`](#try-a-change-that-is-not-released-yet).

With attention, a model chooses what to read. Each query is compared with all keys, and gets a mean of the values in which the best keys count most.
[The recall example](../examples/recall.blood) reads a list such as `K3 B7 X1` and answers a question such as `B`. `question` has shape
`[questions, 1, width]` and `pairs` has shape `[questions, PAIRS, width]`.

Several heads can look for different things. Give each weight the shape `[width, heads, width / heads]`, and let `einsum` split the heads:

```blood
// Axes: b question, t place, e width, h head, d width of one head.
let q = g.einsum("bte,ehd->bhtd", [question, w[2]])?
let k = g.einsum("bte,ehd->bhtd", [pairs, w[3]])?
let v = g.einsum("bte,ehd->bhtd", [pairs, w[4]])?
```

Then attend, and join the heads with a fourth weight of the same shape:

```blood
let read = g.einsum("bhtd,ehd->bte", [g.attention(q, k, v, asked.real)?, w[5]])?
```

For attention inside one text, as in a transformer, use the same input for `q`, `k` and `v`.

**Masks.** True means that a query may attend to a key. The lists above have different lengths, so `asked.real` is false where a list is filled up. Its
shape `[questions, 1, 1, PAIRS]` broadcasts over heads and queries:

```blood
let mask = hematite.Mask.from_vec([count, 1, 1, PAIRS], real)?
```

To guess the next letter of a text, no place may look ahead. `hematite.Mask.causal(places)?` is the mask for that. Make a mask once and keep it as
`let mask: Option<hematite.Mask> = .Some(...)`, so that each call can borrow it.

**From PyTorch.** `in_proj_weight` of `torch.nn.MultiheadAttention` holds the weights of queries, keys and values below each other. Cut it in three, and
transpose and reshape each part: `part.T.reshape(width, heads, width // heads)`. `out_proj.weight` needs only the reshape. If there are biases, add them.

**What it changes.** The example trains twice, with 600 steps of 64 new questions. The second model is the same, but every pair counts equally. Right answers
to 2,000 other questions, for seeds 1, 2 and 3:

| Model | Right answers |
|---|---|
| Name the most frequent digit of the list | 776 |
| Equal weights | 778, 761, 812 |
| Attention | 2,000, 2,000, 2,000 |

This is a made-up task that suits attention, so it shows what attention does, and not how well a real model would do. All six
trainings take about 3 seconds on an Apple M4: `blood run --release examples.recall.main`.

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

`hematite.weighted_choice(chances.view(), 1, .Allow, mut rng)?` draws one in a single call.

## Try a change that is not released yet

To use something that is on `main` and not in a release, install one commit instead of a version:

```sh
git ls-remote https://github.com/desboisGIT/hematite.git main   # prints the newest commit
blood pkg add github:desboisGIT/hematite --rev FULL_SHA
```

Replace `FULL_SHA` with all 40 characters of the commit. Blood refuses a shorter one.
