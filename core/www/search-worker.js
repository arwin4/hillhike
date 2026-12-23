// Runs the Rust loop search (hillhike_core.wasm) off the main thread.
// Messages in:  {type: "load", wasmUrl, graphUrl, params?}  then  {type: "search", start, seed}
// Messages out: {type: "loaded", starts, ms}  /  {type: "result", start, loops, ms}  /  {type: "error", message}
let ex = null;

function readOut() {
  const bytes = new Uint8Array(ex.memory.buffer, ex.out_ptr(), ex.out_len());
  return new TextDecoder().decode(bytes);
}

function copyIn(bytes) {
  const ptr = ex.alloc(bytes.length);
  new Uint8Array(ex.memory.buffer, ptr, bytes.length).set(bytes);
  return ptr;
}

self.onmessage = async ({ data }) => {
  try {
    if (data.type === "load") {
      const t0 = performance.now();
      const [mod, graph] = await Promise.all([
        WebAssembly.instantiateStreaming(fetch(data.wasmUrl), {}),
        fetch(data.graphUrl).then((r) => r.arrayBuffer()),
      ]);
      ex = mod.instance.exports;
      if (data.params) {
        const p = new TextEncoder().encode(data.params);
        if (ex.set_params(copyIn(p), p.length) < 0) throw new Error(readOut());
      }
      const bytes = new Uint8Array(graph);
      const starts = ex.load(copyIn(bytes), bytes.length);
      if (starts < 0) throw new Error(readOut());
      self.postMessage({ type: "loaded", starts, bytes: bytes.length, ms: performance.now() - t0 });
    } else if (data.type === "search") {
      const t0 = performance.now();
      ex.search(data.start, data.seed);
      const loops = JSON.parse(readOut());
      self.postMessage({ type: "result", start: data.start, loops, ms: performance.now() - t0 });
    }
  } catch (e) {
    self.postMessage({ type: "error", message: String(e) });
  }
};
