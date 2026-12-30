// Browser glue: shape a drawing like the training data, then call the Blood module.

const GRID = 128, TALL = 64;
/** Average ink of a training image, as a sum of 64 pixels from 0 to 1. */
const TARGET = 19.5;

/**
 * Turn ink (1 = drawn, size x size) into 64 pixels from 0 to 1.
 * Crops and scales like the training data, and thickens thin strokes to its average amount of ink.
 */
export function toPixels(ink, size) {
  let x0 = size, y0 = size, x1 = -1, y1 = -1;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) if (ink[y * size + x]) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  if (x1 < 0) return null;
  // Scale the drawing to 64 cells, centered on a 128-cell grid that leaves room to thicken it.
  const side = Math.max(y1 - y0 + 1, x1 - x0 + 1), cell = side / TALL;
  const left = (x0 + x1 + 1) / 2 - cell * GRID / 2, top = (y0 + y1 + 1) / 2 - cell * GRID / 2;
  const far = new Float64Array(GRID * GRID).fill(1e9);
  for (let r = 0; r < GRID; r++) for (let c = 0; c < GRID; c++) {
    const x = Math.floor(left + (c + 0.5) * cell), y = Math.floor(top + (r + 0.5) * cell);
    if (x >= 0 && y >= 0 && x < size && y < size && ink[y * size + x]) far[r * GRID + c] = 0;
  }
  spread(far);
  let pixels;
  for (let radius = 0; radius <= 24; radius++) {
    pixels = shrink(far, radius);
    if (pixels.reduce((a, b) => a + b) >= TARGET) break;
  }
  return pixels;
}

/** Replace each cell by its approximate distance to the nearest ink, in two passes. */
function spread(far) {
  const pass = (from, to, by) => {
    for (let r = from; r !== to; r += by) for (let c = from; c !== to; c += by) {
      const i = r * GRID + c;
      const near = (dr, dc, d) => {
        const y = r - dr * by, x = c - dc * by;
        if (y >= 0 && x >= 0 && y < GRID && x < GRID) far[i] = Math.min(far[i], far[y * GRID + x] + d);
      };
      near(0, 1, 1); near(1, 0, 1); near(1, 1, Math.SQRT2); near(1, -1, Math.SQRT2);
    }
  };
  pass(0, GRID, 1); pass(GRID - 1, -1, -1);
}

/** Average the cells within `radius` of ink into 8 x 8 pixels covering the thickened drawing. */
function shrink(far, radius) {
  const out = new Float64Array(64), side = TALL + 2 * radius, start = (GRID - side) / 2, n = 64;
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
    const y = Math.floor(start + (r + 0.5) * side / n), x = Math.floor(start + (c + 0.5) * side / n);
    if (far[y * GRID + x] <= radius) out[(r >> 3) * 8 + (c >> 3)] += 1 / 64;
  }
  return out;
}

/** Load digits.wasm and model.csv; returns predict(pixels) -> { digit, odds }. */
export async function load(read) {
  const [wasm, text] = await Promise.all([read("digits.wasm"), read("model.csv")]);
  const { instance: { exports: e } } = await WebAssembly.instantiate(wasm, {});
  e.__wasm_call_ctors?.();
  const model = Float64Array.from(new TextDecoder().decode(text).trim().split(","), Number);
  const room = n => { const p = e.blood_alloc(n * 8, 16) >>> 0; if (!p) throw new Error("out of memory"); return p; };
  const pModel = room(model.length), pImage = room(64), pOut = room(10);
  new Float64Array(e.memory.buffer, pModel, model.length).set(model);
  return pixels => {
    new Float64Array(e.memory.buffer, pImage, 64).set(pixels);
    const digit = e.digits_predict(pModel, model.length, pImage, 64, pOut, 10);
    if (digit < 0) throw new Error("prediction failed");
    return { digit, odds: Array.from(new Float64Array(e.memory.buffer, pOut, 10)) };
  };
}
