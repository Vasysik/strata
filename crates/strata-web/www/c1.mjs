// Static relative URLs work under /strata/ or any reviewed preview subdirectory.
export async function readC1Vectors(base = import.meta.url) {
  const wasm = await fetch(new URL("strata_web.wasm", base));
  if (!wasm.ok) throw new Error("WASM fetch failed: " + wasm.status);
  const { instance } = await WebAssembly.instantiate(await wasm.arrayBuffer(), {});
  const e = instance.exports;
  const length = e.strata_c1_vector_len();
  const ptr = e.strata_c1_vector_ptr();
  if (!Number.isInteger(length) || length < 1 || length > 8192 ||
      !Number.isInteger(ptr) || ptr < 0 || ptr + length > e.memory.buffer.byteLength) {
    throw new Error("Invalid C1 vector bounds");
  }
  return new Uint8Array(e.memory.buffer, ptr, length).slice();
}
export async function checkC1(base = import.meta.url) {
  const actual = await readC1Vectors(base);
  const response = await fetch(new URL("vectors.txt", base));
  if (!response.ok) throw new Error("Golden fetch failed: " + response.status);
  const expected = new Uint8Array(await response.arrayBuffer());
  if (actual.length !== expected.length || actual.some((b, i) => b !== expected[i])) {
    throw new Error("C1 golden mismatch");
  }
  return new TextDecoder("utf-8", { fatal: true }).decode(actual);
}
