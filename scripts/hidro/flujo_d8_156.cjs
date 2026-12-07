// Priority-Flood and D8 on a finite DEM window, with open missing-data boundaries.
const fs = require('node:fs');
const [configPath, demPath, maskPath] = process.argv.slice(2);
const { width, height, originRow, originCol, dy, dx, searchRadius = 1500, anchor = null,
  allowedCells = null } =
  JSON.parse(fs.readFileSync(configPath, 'utf8'));
const bytes = fs.readFileSync(demPath);
const size = width * height;
if (bytes.length !== size * 4) throw new Error('DEM binary size does not match its window');
const z = new Float32Array(bytes.buffer, bytes.byteOffset, size);
const fill = new Float32Array(size);
const downstream = new Int32Array(size).fill(-2);
const order = new Int32Array(size);
const heap = new Int32Array(size);
const dr = [-1, -1, -1, 0, 0, 1, 1, 1];
const dc = [-1, 0, 1, -1, 1, -1, 0, 1];
const step = dr.map((r, k) => Math.hypot(r * dy, dc[k] * dx));
let length = 0;
function push(cell) {
  let k = length++;
  while (k > 0) {
    const p = (k - 1) >> 1;
    if (fill[heap[p]] <= fill[cell]) break;
    heap[k] = heap[p];
    k = p;
  }
  heap[k] = cell;
}
function pop() {
  const result = heap[0];
  const last = heap[--length];
  let k = 0;
  while (2 * k + 1 < length) {
    let child = 2 * k + 1;
    if (child + 1 < length && fill[heap[child + 1]] < fill[heap[child]]) child++;
    if (fill[last] <= fill[heap[child]]) break;
    heap[k] = heap[child];
    k = child;
  }
  if (length) heap[k] = last;
  return result;
}
for (let i = 0; i < size; i++) {
  if (!Number.isFinite(z[i])) continue;
  const r = Math.floor(i / width), c = i % width;
  let edge = r === 0 || c === 0 || r === height - 1 || c === width - 1;
  for (let k = 0; k < 8 && !edge; k++) {
    edge = !Number.isFinite(z[i + dr[k] * width + dc[k]]);
  }
  if (edge) {
    downstream[i] = -1;
    fill[i] = z[i];
    push(i);
  }
}
let n = 0;
while (length) {
  const i = pop(), r = Math.floor(i / width), c = i % width;
  order[n++] = i;
  for (let k = 0; k < 8; k++) {
    const rr = r + dr[k], cc = c + dc[k];
    if (rr < 0 || rr >= height || cc < 0 || cc >= width) continue;
    const j = rr * width + cc;
    if (downstream[j] !== -2 || !Number.isFinite(z[j])) continue;
    downstream[j] = i;
    fill[j] = Math.max(z[j], fill[i]);
    push(j);
  }
}
// Prefer steepest D8 descent on the filled raster. On filled flats follow the
// flood parent, which was popped earlier, so the flow graph remains acyclic.
const acc = new Uint32Array(size);
for (let k = 0; k < n; k++) {
  const i = order[k];
  acc[i] = 1;
  if (downstream[i] < 0) continue; // Open boundary, including NoData holes.
  let best = 0;
  for (let d = 0; d < 8; d++) {
    const j = i + dr[d] * width + dc[d];
    if (downstream[j] === -2) continue;
    const slope = (fill[i] - fill[j]) / step[d];
    if (slope > best) {
      best = slope;
      downstream[i] = j;
    }
  }
}
for (let k = n - 1; k >= 0; k--) {
  const i = order[k], j = downstream[i];
  if (j >= 0) acc[j] += acc[i];
}
let outlet = -1, distance = Infinity;
const allowed = allowedCells === null ? null : new Set(allowedCells);
for (let r = Math.max(0, Math.floor(originRow - searchRadius / dy)); r <= Math.min(height - 1, originRow + searchRadius / dy); r++) {
  for (let c = Math.max(0, Math.floor(originCol - searchRadius / dx)); c <= Math.min(width - 1, originCol + searchRadius / dx); c++) {
    const i = r * width + c;
    const d = Math.hypot((r - originRow) * dy, (c - originCol) * dx);
    if (d > searchRadius || !acc[i] || (allowed && !allowed.has(i))) continue;
    if (outlet < 0 || acc[i] > acc[outlet] || (acc[i] === acc[outlet] && d < distance)) {
      outlet = i;
      distance = d;
    }
  }
}
if (searchRadius === 0) {
  const r = Math.floor(originRow + .5), c = Math.floor(originCol + .5);
  if (r >= 0 && r < height && c >= 0 && c < width && acc[r * width + c]) {
    outlet = r * width + c;
    distance = 0;
  }
}
function catchment(outletCell, filename, snapDistance) {
  if (outletCell < 0) return { status: 'sin_celda_valida' };
  const mask = new Uint8Array(size);
  mask[outletCell] = 1;
  let count = 0;
  for (let k = 0; k < n; k++) {
    const i = order[k], j = downstream[i];
    if (j >= 0 && mask[j]) mask[i] = 1;
    count += mask[i];
  }
  if (count !== acc[outletCell]) throw new Error('Accumulation and upstream mask disagree');
  fs.writeFileSync(filename, mask);
  return { status: 'delineada', row: Math.floor(outletCell / width), col: outletCell % width,
    distance: snapDistance, count, elevation: z[outletCell] };
}
function alongFlow(from, target) {
  let walk = 0;
  while (from >= 0 && target >= 0 && walk <= 300) {
    if (from === target) return walk;
    const next = downstream[from];
    if (next < 0) break;
    walk += Math.hypot(dx * ((from % width) - (next % width)),
      dy * (Math.floor(from / width) - Math.floor(next / width)));
    from = next;
  }
  return null;
}
const result = catchment(outlet, maskPath, distance);
if (anchor) {
  let fixed = -1, closest = Infinity;
  for (let r = anchor.row - 1; r <= anchor.row + 1; r++) {
    for (let c = anchor.col - 1; c <= anchor.col + 1; c++) {
      if (r < 0 || c < 0 || r >= height || c >= width) continue;
      const i = r * width + c, d = Math.hypot(dy * (r - anchor.row), dx * (c - anchor.col));
      if (acc[i] && (fixed < 0 || acc[i] > acc[fixed] || (acc[i] === acc[fixed] && d < closest))) {
        fixed = i;
        closest = d;
      }
    }
  }
  const snap = fixed < 0 ? null : Math.hypot(dy * (Math.floor(fixed / width) - originRow),
    dx * ((fixed % width) - originCol));
  result.anchor = catchment(fixed, maskPath + '.anchor', snap);
  result.linkM = alongFlow(outlet, fixed) ?? alongFlow(fixed, outlet);
}
process.stdout.write(JSON.stringify(result));
