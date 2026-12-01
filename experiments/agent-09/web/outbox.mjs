// A09 browser persistence adapter. No transport or replication claims.
const MAX_EVENTS = 256;
const MAX_FRAME = 1512;
const ZERO = new Uint8Array(32);
const encoder = new TextEncoder();
const eq = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
function bytes(value, n) {
  if (!(value instanceof Uint8Array) || (n !== undefined && value.length !== n)) {
    throw new Error("invalid byte array");
  }
  return value;
}
function signed64(view, offset, value) {
  if (typeof value !== "bigint" || value < -(1n << 63n) || value >= (1n << 63n)) {
    throw new RangeError("expected signed i64 BigInt");
  }
  view.setBigInt64(offset, value, true);
}

export class EventCodec {
  constructor(instance, manifest, region) {
    this.wasm = instance.exports;
    this.manifest = bytes(manifest, 160).slice();
    if (!Array.isArray(region) || region.length !== 2) throw new Error("invalid region");
    this.region = region.slice();
    const scope = new Uint8Array(176);
    scope.set(this.manifest);
    const v = new DataView(scope.buffer);
    signed64(v, 160, region[0]);
    signed64(v, 168, region[1]);
    this.scope = scope;
    this.world = bytes(this.call(0, scope), 32);
  }

  static async load(url, manifest, region) {
    const response = await fetch(url);
    if (!response.ok) throw new Error("WASM fetch failed");
    const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), {});
    return new EventCodec(instance, manifest, region);
  }

  call(op, input) {
    const w = this.wasm;
    if (input.length > w.a09_input_capacity()) throw new Error("ABI input too long");
    const ptr = w.a09_input_ptr();
    new Uint8Array(w.memory.buffer, ptr, input.length).set(input);
    const status = w.a09_call(op, input.length);
    if (status !== 0) throw new Error("A09 rejected input: " + status);
    return new Uint8Array(w.memory.buffer, w.a09_output_ptr(), w.a09_output_len()).slice();
  }

  // Reinitialize before every operation to prevent another scope on the same WASM
  // instance from changing the manifest/region between synchronous calls.
  inScope(op, input) {
    if (!eq(this.call(0, this.scope), this.world)) throw new Error("world mismatch");
    return this.call(op, input);
  }

  publicKey(seed) {
    return bytes(this.inScope(1, bytes(seed, 32)), 32);
  }

  // A08 supplies the exact domain-separated proof; transport owns replay checks.
  signSessionProof(seed, proof) {
    const input = new Uint8Array(32 + bytes(proof, 188).length);
    input.set(bytes(seed, 32));
    input.set(proof, 32);
    try {
      return bytes(this.inScope(4, input), 64);
    } finally {
      input.fill(0);
    }
  }

  verifySessionProof(author, proof, signature) {
    const input = new Uint8Array(96 + bytes(proof, 188).length);
    input.set(bytes(author, 32));
    input.set(bytes(signature, 64), 32);
    input.set(proof, 96);
    try {
      return this.inScope(5, input).length === 0;
    } catch {
      return false;
    }
  }

  create(seed, counter, prev, kind, position, text) {
    if (typeof counter !== "bigint" || counter < 1n || counter > 1000000000n) {
      throw new RangeError("invalid counter");
    }
    if (!Array.isArray(position) || position.length !== 3 || typeof text !== "string"
        || ![1, 2].includes(kind) || text.length > 998) throw new Error("invalid note");
    // TextEncoder replaces lone surrogates. Reject them rather than silently normalize.
    if (new TextDecoder("utf-8", { fatal: true }).decode(encoder.encode(text)) !== text) {
      throw new Error("invalid Unicode");
    }
    const label = encoder.encode(text);
    if (!label.length || label.length > 998) throw new Error("text byte limit");
    const input = new Uint8Array(97 + label.length);
    input.set(bytes(seed, 32));
    const v = new DataView(input.buffer);
    v.setBigUint64(32, counter, true);
    input.set(bytes(prev, 32), 40);
    input[72] = kind;
    for (let i = 0; i < 3; i++) signed64(v, 73 + i * 8, position[i]);
    input.set(label, 97);
    try {
      return this.inScope(2, input);
    } finally {
      input.fill(0);
    }
  }

  verify(frame) {
    bytes(frame);
    if (frame.length > MAX_FRAME) throw new Error("frame limit");
    const m = bytes(this.inScope(3, frame), 138);
    const v = new DataView(m.buffer);
    return {
      id: m.slice(0, 32), author: m.slice(32, 64),
      counter: v.getBigUint64(64, true), prev: m.slice(72, 104),
      object: m.slice(104, 136), kind: m[136], op: m[137]
    };
  }
}

function openDB(name) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(name, 1);
    request.onupgradeneeded = () => request.result.createObjectStore("outbox");
    request.onerror = () => reject(request.error);
    request.onblocked = () => reject(new Error("outbox database blocked"));
    request.onsuccess = () => {
      request.result.onversionchange = () => request.result.close();
      resolve(request.result);
    };
  });
}

// Origin-local identity only; raw key is accessible to same-origin code.
// This is NOT a hardened keystore, encrypted backup, or account recovery mechanism.
export class IndexedOutbox {
  static async open(codec, name = "strata-a09-c1") {
    const db = await openDB(name);
    return new IndexedOutbox(codec, db);
  }

  constructor(codec, db) {
    this.codec = codec;
    this.db = db;
    this.key = hex(codec.world) + ":" + codec.region.join(":");
  }

  close() { this.db.close(); }

  validate(record) {
    if (!record || record.v !== 1 || !Array.isArray(record.frames)
        || record.frames.length > MAX_EVENTS) throw new Error("corrupt outbox");
    const author = this.codec.publicKey(bytes(record.seed, 32));
    let prev = ZERO;
    let counter = 0n;
    for (const frame of record.frames) {
      const m = this.codec.verify(frame);
      counter++;
      if (m.op !== 1 || !eq(m.author, author) || m.counter !== counter || !eq(m.prev, prev)) {
        throw new Error("corrupt author chain");
      }
      prev = m.id;
    }
    if (record.counter !== counter || !eq(bytes(record.prev, 32), prev)) {
      throw new Error("corrupt counter or predecessor");
    }
    return record;
  }

  // Never resolve from put success: only the transaction's completion.
  // Read-modify-sign-write is synchronous inside the IDB callback so two tabs
  // cannot independently allocate the same counter for this world and region.
  transaction(write, fn) {
    return new Promise((resolve, reject) => {
      let result, failure;
      const tx = write
        ? this.db.transaction("outbox", "readwrite", { durability: "strict" })
        : this.db.transaction("outbox", "readonly");
      const store = tx.objectStore("outbox");
      const get = store.get(this.key);
      tx.oncomplete = () => resolve(result);
      tx.onabort = () => reject(failure || tx.error || new Error("outbox aborted"));
      tx.onerror = () => {}; // abort handles the error.
      get.onsuccess = () => {
        try {
          let record = get.result;
          if (record !== undefined) this.validate(record);
          if (!record && write) {
            record = {
              v: 1, seed: crypto.getRandomValues(new Uint8Array(32)),
              frames: [], counter: 0n, prev: ZERO.slice()
            };
          }
          result = fn(record);
          if (write) store.put(record, this.key);
        } catch (e) {
          failure = e;
          tx.abort();
        }
      };
    });
  }

  appendNote(position, text, kind = 1) {
    return this.transaction(true, record => {
      if (record.frames.length >= MAX_EVENTS) throw new Error("outbox capacity exhausted");
      const counter = record.counter + 1n;
      const frame = this.codec.create(record.seed, counter, record.prev, kind, position, text);
      const m = this.codec.verify(frame);
      if (m.counter !== counter || !eq(m.prev, record.prev)
          || !eq(m.author, this.codec.publicKey(record.seed))) throw new Error("signer mismatch");
      record.frames.push(frame);
      record.counter = counter;
      record.prev = m.id;
      return { id: hex(m.id), frame: frame.slice(), state: "pending", replicated: 0 };
    });
  }

  pending() {
    return this.transaction(false, record => (record?.frames || []).map(frame => ({
      id: hex(this.codec.verify(frame).id), frame: frame.slice(),
      state: "pending", replicated: 0
    })));
  }

  // No ACK deletion API until authenticated E1 receipt/operator policy is accepted.
  // Retain full local chain; at capacity fail explicitly rather than reuse counters.
}
