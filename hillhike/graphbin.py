"""A built path network as one compact binary file, for the Rust/WebAssembly search
(`core/`). The layout is little-endian, arrays one after another:

    magic "HHG1"
    f64 lat0, lon0                      centre of the local projection (geo.LocalProj)
    u32 nodes, edges, samples, starts
    nodes:   f32 x, f32 y, f32 ele, u8 usable (in the 2-edge-connected core, degree >= 2)
    edges:   u32 a, u32 b, f32 len, f32 surface factor, u8 paved, f32 scenery share,
             f32 gain a->b, f32 gain b->a, u32 sample offset (edges + 1 entries)
    samples: f32 x, f32 y, f32 ele      every 5 m along each edge, a to b
    starts:  u32 node

Coordinates are metres from the centre; f32 keeps them to a few millimetres within 30 km.
"""
import struct

import numpy as np


def write(net, starts, path):
    n, m = len(net.nx), len(net.ea)
    usable = np.zeros(n, np.uint8)
    usable[net.usable] = 1
    off = np.zeros(m + 1, np.uint32)
    off[1:] = np.cumsum([len(s) for s in net.sxy])
    sxy = np.vstack(net.sxy).astype(np.float32)
    sele = np.concatenate(net.sele).astype(np.float32)
    f32 = lambda a: np.asarray(a, np.float32).tobytes()
    u32 = lambda a: np.asarray(a, np.uint32).tobytes()
    with open(path, "wb") as f:
        f.write(b"HHG1")
        f.write(struct.pack("<dd", net.proj.lat0, net.proj.lon0))
        f.write(struct.pack("<4I", n, m, len(sele), len(starts)))
        f.write(f32(net.nx) + f32(net.ny) + f32(net.nele) + usable.tobytes())
        f.write(u32(net.ea) + u32(net.eb) + f32(net.elen) + f32(net.esf)
                + np.asarray(net.epaved, np.uint8).tobytes() + f32(net.escen)
                + f32(net.gf) + f32(net.gb) + off.tobytes())
        f.write(f32(sxy[:, 0]) + f32(sxy[:, 1]) + f32(sele))
        f.write(u32([s["node"] for s in starts]))
