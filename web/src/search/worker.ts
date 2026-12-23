// Runs the Rust loop search (hillhike_core.wasm, built from core/) off the main thread.
// In:  {type: 'init', wasm: ArrayBuffer, tiles: ArrayBuffer, lat, lon, params}
//      {type: 'trial', seed, exact?}   exact: from the point itself, not the starts near it
// Out: {type: 'ready'} | {type: 'error', message} | {type: 'trial', seed, loop | rejected}

interface Exports {
  memory: WebAssembly.Memory;
  alloc(n: number): number;
  set_params(ptr: number, len: number): number;
  assemble(ptr: number, len: number, lat: number, lon: number): number;
  trial(seed: number): number;
  trial_exact(seed: number): number;
  out_ptr(): number;
  out_len(): number;
}

let ex: Exports | null = null;

const readOut = (e: Exports) =>
  new TextDecoder().decode(new Uint8Array(e.memory.buffer, e.out_ptr(), e.out_len()));

function copyIn(e: Exports, bytes: Uint8Array): number {
  const ptr = e.alloc(bytes.length);
  new Uint8Array(e.memory.buffer, ptr, bytes.length).set(bytes);
  return ptr;
}

self.onmessage = async ({ data }: MessageEvent) => {
  try {
    if (data.type === 'init') {
      const { instance } = await WebAssembly.instantiate(data.wasm as ArrayBuffer, {});
      const e = instance.exports as unknown as Exports;
      const p = new TextEncoder().encode(data.params);
      if (e.set_params(copyIn(e, p), p.length) < 0) throw new Error(readOut(e));
      const t = new Uint8Array(data.tiles as ArrayBuffer);
      if (e.assemble(copyIn(e, t), t.length, data.lat, data.lon) < 0) throw new Error(readOut(e));
      ex = e;
      postMessage({ type: 'ready' });
    } else if (data.type === 'trial' && ex) {
      const ok = data.exact ? ex.trial_exact(data.seed) : ex.trial(data.seed);
      const out = JSON.parse(readOut(ex));
      postMessage(ok ? { type: 'trial', seed: data.seed, loop: out } : { type: 'trial', seed: data.seed, rejected: out.rejected });
    }
  } catch (err) {
    postMessage({ type: 'error', message: String((err as Error).message ?? err) });
  }
};
