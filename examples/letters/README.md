# A next-letter model

[Train](train.blood) a small network that reads eight letters and guesses the next one, then [generate](generate.blood) text in
another program. Both use the same [model](model.blood). [Train a network](../../docs/TRAINING.md) explains it step by step.
It needs no FFI.

From the repository root, with Blood 0.0.30:

```sh
blood pkg fetch
mkdir -p build/letters
blood build --release --frozen letters.train.main -o build/train-letters
blood build --release --frozen letters.generate.main -o build/generate-letters
text=examples/letters/alice.txt
build/train-letters "$text" build/letters 1 4000
build/generate-letters "$text" build/letters/model.safetensors build/letters/reload.npy 7 400
cmp build/letters/scores.npy build/letters/reload.npy
```

The last two training arguments are the seed and the number of steps. The last two of the generator are its seed and the number of
letters. The last line checks that the loaded weights give the same scores, byte for byte.

## The model

Each letter becomes 16 learned numbers. The 128 numbers of eight letters go through a hidden layer of 128 values with layer
normalization, a learned scale and shift, `relu` and dropout. A last matrix gives one score for each of the 39 letters and signs.
Adam trains it on 64 random places of the text per step. Capitals are read as small letters.

## Results

The loss is the mean cross-entropy on the last tenth of the text, 3,119 letters that training never sees. Lower is better.

| Guess | Seed 1 | Seed 2 | Seed 3 |
|---|---:|---:|---:|
| Letter frequencies of the training part | 3.041 | 3.041 | 3.041 |
| Model before training | 3.655 | 3.672 | 3.665 |
| Model after 4,000 steps | 1.935 | 1.945 | 1.939 |

The generated text has some real words and little sense. This is what a model of this size learns from 28,000 letters.
We chose the learning rate, dropout and number of steps [without the last tenth](../../docs/ENGINEERING.md#2026-12-31--training-guide-and-next-letter-model).

`make examples` trains for 300 steps, compares the scores after loading and computes the losses again in NumPy.

## The text

[alice.txt](alice.txt) holds the first three chapters of *Alice's Adventures in Wonderland* by Lewis Carroll, published in 1865.
The author died in 1898, so the book is in the public domain, in the United States and in countries where copyright ends 70 or
100 years after the author's death. The words come from [this transcription](https://www.gutenberg.org/ebooks/11). We removed
its header and licence, put each paragraph on one line, and replaced curly quotes, long dashes, italics marks and accents with plain ASCII.
