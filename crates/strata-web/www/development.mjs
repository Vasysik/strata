// Explicit development-only validator. No schema-1 downgrade or C1 hash alias.
const MAX_PLAN = 8 * 1024 * 1024;
function hashBytes(h) {
  if (typeof h !== 'string' || !/^[0-9a-f]{64}$/.test(h)) throw Error('Invalid expected digest');
  return Uint8Array.from(h.match(/../g), v => Number.parseInt(v, 16));
}
function bytes(v, max) {
  if (!(v instanceof Uint8Array) || !v.length || v.length > max) throw Error('Invalid bounded bytes');
  return v;
}
export async function openDevelopmentArchitecture(wasm, { context, contextId }) {
  const { instance } = await WebAssembly.instantiate(bytes(wasm, 16 * 1024 * 1024));
  const e = instance.exports;
  if (e.strata_dev_abi_version() !== 1) throw Error('Unsupported development codec ABI');
  let closed = false;
  function submit(hash, data, max) {
    if (closed) throw Error('Development codec closed');
    const d = bytes(data, max);
    const ptr = e.strata_dev_reserve(d.length + 32);
    if (!ptr) throw Error('Development codec capacity');
    const view = new Uint8Array(e.memory.buffer, ptr, d.length + 32);
    view.set(hashBytes(hash));
    view.set(d, 32);
  }
  submit(contextId, context, 232);
  if (e.strata_dev_open()) throw Error('Development context rejected');
  return Object.freeze({
    canonicalWorld: false,
    contextId,
    verifyPlan(expectedSourceHash, plan) {
      submit(expectedSourceHash, plan, MAX_PLAN);
      if (e.strata_dev_verify_plan()) throw Error('Development plan rejected');
      return true;
    },
    close() {
      if (!closed) e.strata_dev_close();
      closed = true;
    }
  });
}
