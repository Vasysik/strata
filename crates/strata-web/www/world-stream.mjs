// Production integration adapter: no generator and no renderer.
// One WASM instance per verified world, one bounded stream per consumer.
const TILE_BYTES = 1057;
const MAX_DOCUMENT = 2 * 1024 * 1024;
const MAX_CHUNKS = 289;
const asBytes = (v, max) => {
  if (!(v instanceof Uint8Array) || v.length === 0 || v.length > max) throw Error('Invalid byte buffer');
  return v;
};
const fromHex = h => {
  if (typeof h !== 'string' || !/^[0-9a-f]{64}$/.test(h)) throw Error('Invalid canonical hash');
  return Uint8Array.from(h.match(/../g), v => Number.parseInt(v, 16));
};
const hex = b => Array.from(b, v => v.toString(16).padStart(2, '0')).join('');
const cm = v => {
  if (typeof v !== 'bigint' || v < -(1n << 63n) || v >= (1n << 63n)) throw Error('Expected signed i64 BigInt');
  return v;
};
const uint = (v, max) => {
  if (!Number.isInteger(v) || v < 0 || v > max) throw Error('Invalid unsigned integer');
  return v;
};
const check = status => { if (status !== 0) throw Error('C1 runtime rejected input: ' + status); };

export async function openWorldRuntime(wasm, { worldId, manifest, generator, parameters }) {
  const { instance } = await WebAssembly.instantiate(asBytes(wasm, 16 * 1024 * 1024));
  const e = instance.exports;
  if (e.strata_stream_abi_version() !== 1) throw Error('Unsupported runtime ABI');
  let closed = false;
  function active() { if (closed) throw Error('Runtime closed'); }
  function input(bytes) {
    active();
    const ptr = e.strata_stream_reserve(bytes.length);
    if (!ptr) throw Error('Runtime input limit');
    new Uint8Array(e.memory.buffer, ptr, bytes.length).set(bytes);
  }
  function output() {
    const n = e.strata_stream_output_len();
    if (n > MAX_CHUNKS * 48 || n % 48 !== 0) throw Error('Invalid runtime output');
    const data = new Uint8Array(e.memory.buffer, e.strata_stream_output_ptr(), n).slice();
    const view = new DataView(data.buffer);
    const out = [];
    for (let i = 0; i < n; i += 48) {
      out.push(Object.freeze({
        cx: view.getBigInt64(i, true), cz: view.getBigInt64(i + 8, true),
        chunkId: hex(data.subarray(i + 16, i + 48))
      }));
    }
    return out;
  }
  const m = asBytes(manifest, 160), g = asBytes(generator, MAX_DOCUMENT), p = asBytes(parameters, MAX_DOCUMENT);
  if (m.length !== 160) throw Error('Invalid genesis size');
  const bytes = new Uint8Array(200 + g.length + p.length);
  bytes.set(fromHex(worldId), 0);
  bytes.set(m, 32);
  const lens = new DataView(bytes.buffer);
  lens.setUint32(192, g.length, true);
  lens.setUint32(196, p.length, true);
  bytes.set(g, 200);
  bytes.set(p, 200 + g.length);
  input(bytes);
  check(e.strata_stream_open());
  function record(hash, bytes, limit) {
    const b = asBytes(bytes, limit);
    const data = new Uint8Array(32 + b.length);
    data.set(fromHex(hash));
    data.set(b, 32);
    input(data);
  }
  return Object.freeze({
    worldId,
    window(x, z, radius) {
      active();
      check(e.strata_stream_plan(cm(x), cm(z), uint(radius, 8)));
      return output();
    },
    verifyTile(request, expectedHash, bytes) {
      const { cx, cz, epoch, layer } = request;
      cm(cx); cm(cz); uint(epoch, 1000000); uint(layer, 1);
      if (asBytes(bytes, TILE_BYTES).length !== TILE_BYTES) throw Error('Invalid tile size');
      record(expectedHash, bytes, TILE_BYTES);
      check(e.strata_stream_tile(cx, cz, epoch, layer));
    },
    parcelChunks(expectedHash, bytes) {
      record(expectedHash, bytes, TILE_BYTES);
      check(e.strata_stream_parcel());
      return output();
    },
    close() {
      if (!closed) e.strata_stream_close();
      closed = true;
    }
  });
}

// Use independently verified immutable producer catalog for expectedHash.
// The provider returns only bytes; it cannot vouch for its own digest.
export function createChunkStream(runtime, { expectedHash, getTile, maxInflight = 4 }) {
  uint(maxInflight, 8);
  if (!maxInflight || typeof expectedHash !== 'function' || typeof getTile !== 'function') throw Error('Invalid stream config');
  const desired = new Map(), resident = new Map(), inflight = new Map(), failures = new Map();
  let disposed = false;
  const keyOf = r => [r.cx, r.cz, r.epoch, r.layer].join('/');
  function pump() {
    if (disposed) return;
    for (const [key, request] of desired) {
      if (inflight.size >= maxInflight) break;
      if (resident.has(key) || inflight.has(key) || failures.has(key)) continue;
      const abort = new AbortController();
      const entry = { abort, promise: null };
      inflight.set(key, entry);
      entry.promise = Promise.resolve().then(async () => {
        if (abort.signal.aborted) return;
        const hash = expectedHash(request);
        fromHex(hash);
        const bytes = await getTile(request, { signal: abort.signal });
        if (disposed || abort.signal.aborted || inflight.get(key) !== entry || !desired.has(key)) return;
        // Copy before validation/retention: provider owns its original buffer.
        const b = asBytes(bytes, TILE_BYTES).slice();
        runtime.verifyTile(request, hash, b);
        resident.set(key, { request, hash, bytes: b });
      }).catch(error => {
        if (!disposed && !abort.signal.aborted && desired.has(key)) failures.set(key, String(error));
      }).finally(() => {
        if (inflight.get(key) === entry) inflight.delete(key);
        pump();
      });
    }
  }
  function snapshot() {
    return {
      needed: desired.size, resident: resident.size, inflight: inflight.size, failures: failures.size,
      residentBytes: resident.size * TILE_BYTES,
      ready: !disposed && desired.size > 0 && resident.size === desired.size,
      missing: Array.from(desired).filter(([k]) => !resident.has(k)).map(([, r]) => r)
    };
  }
  return Object.freeze({
    update(x, z, radius, epoch, layer) {
      if (disposed) throw Error('Stream closed');
      uint(epoch, 1000000); uint(layer, 1);
      const next = new Map(runtime.window(x, z, radius).map(r => {
        const request = Object.freeze({ ...r, epoch, layer });
        return [keyOf(request), request];
      }));
      for (const key of resident.keys()) if (!next.has(key)) resident.delete(key);
      for (const key of failures.keys()) if (!next.has(key)) failures.delete(key);
      for (const [key, entry] of inflight) if (!next.has(key)) entry.abort.abort();
      desired.clear();
      for (const [key, request] of next) desired.set(key, request);
      pump();
      return snapshot();
    },
    snapshot,
    tiles() {
      return Array.from(desired.keys()).filter(k => resident.has(k)).map(k => {
        const r = resident.get(k);
        return { ...r, bytes: r.bytes.slice() };
      });
    },
    errors() { return Array.from(failures, ([key, error]) => ({ key, error })); },
    retry() { if (!disposed) { failures.clear(); pump(); } },
    async settle() {
      while (inflight.size) await Promise.all(Array.from(inflight.values(), e => e.promise));
      return snapshot();
    },
    dispose() {
      disposed = true;
      for (const e of inflight.values()) e.abort.abort();
      desired.clear(); resident.clear(); failures.clear();
      // Outstanding cancelled requests remain counted until they settle;
      // never launch an unlimited backlog if a provider ignores cancellation.
    }
  });
}

// Default bounded HTTP reader, suitable for a catalog entry naming a tile file.
// No guessing URLs or synthesizing missing chunks.
export async function fetchTile(url, { signal } = {}) {
  const response = await fetch(url, { signal, redirect: 'error' });
  if (!response.ok || !response.body) throw Error('Tile unavailable');
  const reader = response.body.getReader(), bytes = new Uint8Array(TILE_BYTES);
  let length = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      if (value.length > TILE_BYTES - length) throw Error('Oversized tile');
      bytes.set(value, length);
      length += value.length;
    }
    if (length !== TILE_BYTES) throw Error('Truncated tile');
    return bytes;
  } finally {
    await reader.cancel();
    reader.releaseLock();
  }
}
