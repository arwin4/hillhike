//! Assemble a searchable network from network tiles (format "HHT1", written by
//! hillhike/tiles.py) around a start point: join edges by OSM node id, project to metres
//! around the start, sample every 5 m with the baked-in elevation, find the part of the
//! network a loop can use (the 2-edge-connected core), and snap the start point to it.
use crate::graph::{Graph, StartMeta};
use crate::FastMap;

/// Routing cost per metre by surface class (surface_weights in the config files).
const SURFACE_FACTOR: [f64; 4] = [1.0, 1.3, 4.0, 8.0];
const SAMPLE_STEP: f64 = 5.0;
const EARTH_R: f64 = 6371000.0;

struct Rd<'a> {
    b: &'a [u8],
    p: usize,
}

impl<'a> Rd<'a> {
    fn bytes(&mut self, n: usize) -> Result<&'a [u8], String> {
        if self.p + n > self.b.len() {
            return Err("tile is truncated".into());
        }
        self.p += n;
        Ok(&self.b[self.p - n..self.p])
    }
    fn u32(&mut self) -> Result<u32, String> {
        Ok(u32::from_le_bytes(self.bytes(4)?.try_into().unwrap()))
    }
}

/// A stream of zigzag LEB128 varints.
struct Var<'a> {
    b: &'a [u8],
    p: usize,
}

impl Var<'_> {
    fn next(&mut self) -> i64 {
        let mut u: u64 = 0;
        let mut shift = 0;
        while self.p < self.b.len() {
            let c = self.b[self.p];
            self.p += 1;
            u |= ((c & 0x7f) as u64) << shift;
            if c & 0x80 == 0 {
                break;
            }
            shift += 7;
        }
        ((u >> 1) as i64) ^ -((u & 1) as i64)
    }
}

/// One edge of a tile, in degrees, before projection.
struct RawEdge {
    a: i64,
    b: i64,
    pts: Vec<(f64, f64)>,
    flags: u8,
    scen: f64,
    ele: Vec<f64>,
}

/// A car park or station from a tile.
struct RawStart {
    lat: f64,
    lon: f64,
    station: bool,
    name: String,
}

fn parse_tile(b: &[u8], nodes: &mut FastMap<i64, (f64, f64)>, edges: &mut Vec<RawEdge>, starts: &mut Vec<RawStart>) -> Result<(), String> {
    let mut r = Rd { b, p: 0 };
    if r.bytes(4)? != b"HHT1" {
        return Err("not a network tile".into());
    }
    r.bytes(8)?; // tile row and column
    let (nn, ne) = (r.u32()? as usize, r.u32()? as usize);
    let mut st: Vec<&[u8]> = Vec::with_capacity(9);
    for _ in 0..9 {
        let len = r.u32()? as usize;
        st.push(r.bytes(len)?);
    }
    let (mut ks, mut la, mut lo) = (Var { b: st[0], p: 0 }, Var { b: st[1], p: 0 }, Var { b: st[2], p: 0 });
    let (mut k, mut y, mut x) = (0i64, 0i64, 0i64);
    let mut keys = Vec::with_capacity(nn);
    for _ in 0..nn {
        k += ks.next();
        y += la.next();
        x += lo.next();
        keys.push(k);
        nodes.insert(k, (y as f64 * 1e-6, x as f64 * 1e-6));
    }
    let mut ab = Var { b: st[3], p: 0 };
    let mut inner = Var { b: st[6], p: 0 };
    let mut verts = Var { b: st[7], p: 0 };
    let mut ev = Var { b: st[8], p: 0 };
    let counts: Vec<usize> = (0..ne).map(|_| ev.next() as usize).collect();
    for e in 0..ne {
        let ia = ab.next() as usize;
        let ib = (ia as i64 + ab.next()) as usize;
        let (ka, kb) = (keys[ia], keys[ib]);
        let pa = nodes[&ka];
        let mut pts = vec![pa];
        let (mut cy, mut cx) = ((pa.0 * 1e6).round() as i64, (pa.1 * 1e6).round() as i64);
        for _ in 0..inner.next() {
            cy += verts.next();
            cx += verts.next();
            pts.push((cy as f64 * 1e-6, cx as f64 * 1e-6));
        }
        pts.push(nodes[&kb]);
        let mut z = 0i64;
        let ele = (0..counts[e]).map(|_| { z += ev.next(); z as f64 / 10.0 }).collect();
        edges.push(RawEdge { a: ka, b: kb, pts, flags: st[4][e], scen: st[5][e] as f64 / 255.0, ele });
    }
    // optional: car parks and stations (tiles from before they were added end here)
    if r.p + 4 <= b.len() {
        for _ in 0..r.u32()? {
            let lat = i32::from_le_bytes(r.bytes(4)?.try_into().unwrap()) as f64 * 1e-6;
            let lon = i32::from_le_bytes(r.bytes(4)?.try_into().unwrap()) as f64 * 1e-6;
            let station = r.bytes(1)?[0] == 1;
            let n = u16::from_le_bytes(r.bytes(2)?.try_into().unwrap()) as usize;
            let name = String::from_utf8_lossy(r.bytes(n)?).into_owned();
            starts.push(RawStart { lat, lon, station, name });
        }
    }
    Ok(())
}

/// Linear interpolation of an evenly spaced profile over [0, len].
fn ele_at(prof: &[f64], len: f64, d: f64) -> f64 {
    if prof.len() == 1 || len <= 0.0 {
        return prof[0];
    }
    let f = (d / len).clamp(0.0, 1.0) * (prof.len() - 1) as f64;
    let i = (f.floor() as usize).min(prof.len() - 2);
    prof[i] + (prof[i + 1] - prof[i]) * (f - i as f64)
}

struct Builder {
    nx: Vec<f64>,
    ny: Vec<f64>,
    ea: Vec<u32>,
    eb: Vec<u32>,
    elen: Vec<f64>,
    esf: Vec<f64>,
    epaved: Vec<bool>,
    estrip: Vec<u8>,
    escen: Vec<f64>,
    gf: Vec<f64>,
    gb: Vec<f64>,
    soff: Vec<u32>,
    sx: Vec<f64>,
    sy: Vec<f64>,
    sele: Vec<f64>,
    pairs: std::collections::HashSet<(u32, u32), std::hash::BuildHasherDefault<crate::Fx>>,
}

impl Builder {
    fn node(&mut self, x: f64, y: f64) -> u32 {
        self.nx.push(x);
        self.ny.push(y);
        (self.nx.len() - 1) as u32
    }

    /// Add the stretch [d0, d1] of a polyline (xy with cumulative distance cum) as an edge.
    #[allow(clippy::too_many_arguments)]
    fn add(&mut self, a: u32, b: u32, xy: &[(f64, f64)], cum: &[f64], prof: &[f64], total: f64, d0: f64, flags: u8, scen: f64) {
        let key = (a.min(b), a.max(b));
        if a == b || self.pairs.contains(&key) {
            // parallel edge or self-loop: split it with a virtual node so that every node
            // pair is unique (routes are node lists), as graph.Net._add does
            let mut xy = xy.to_vec();
            let mut cum = cum.to_vec();
            if xy.len() < 3 {
                let m = ((xy[0].0 + xy[1].0) / 2.0, (xy[0].1 + xy[1].1) / 2.0);
                xy.insert(1, m);
                cum.insert(1, cum[1] / 2.0);
            }
            let half = cum[cum.len() - 1] / 2.0;
            let k = cum.partition_point(|&c| c < half).clamp(1, xy.len() - 2);
            let v = self.node(xy[k].0, xy[k].1);
            let base = cum[0];
            let c1: Vec<f64> = cum[..=k].to_vec();
            let c2: Vec<f64> = cum[k..].to_vec();
            self.add(a, v, &xy[..=k], &c1, prof, total, d0, flags, scen);
            self.add(v, b, &xy[k..], &c2, prof, total, d0 + (cum[k] - base), flags, scen);
            return;
        }
        self.pairs.insert(key);
        let base = cum[0];
        let len = cum[cum.len() - 1] - base;
        let n = ((len / SAMPLE_STEP).ceil() as usize).max(1);
        let mut seg = 0;
        let mut zs = Vec::with_capacity(n + 1);
        for s in 0..=n {
            let t = len * s as f64 / n as f64;
            while seg + 2 < cum.len() && cum[seg + 1] - base < t {
                seg += 1;
            }
            let (c0, c1) = (cum[seg] - base, cum[seg + 1] - base);
            let f = if c1 > c0 { ((t - c0) / (c1 - c0)).clamp(0.0, 1.0) } else { 0.0 };
            self.sx.push(xy[seg].0 + (xy[seg + 1].0 - xy[seg].0) * f);
            self.sy.push(xy[seg].1 + (xy[seg + 1].1 - xy[seg].1) * f);
            zs.push(ele_at(prof, total, d0 + t));
        }
        // climbing and descent after a 3-point smoothing (graph._smooth_gain)
        let sm: Vec<f64> = if zs.len() >= 3 {
            (0..zs.len()).map(|i| {
                let p = zs[i.saturating_sub(1)];
                let q = zs[(i + 1).min(zs.len() - 1)];
                (p + zs[i] + q) / 3.0
            }).collect()
        } else {
            zs.clone()
        };
        let (mut up, mut down) = (0.0, 0.0);
        for w in sm.windows(2) {
            let d = w[1] - w[0];
            if d > 0.0 { up += d } else { down -= d }
        }
        self.sele.extend_from_slice(&zs);
        self.soff.push(self.sx.len() as u32);
        self.ea.push(a);
        self.eb.push(b);
        self.elen.push(len);
        self.esf.push(SURFACE_FACTOR[((flags >> 1) & 3) as usize]);
        self.epaved.push(flags & 1 != 0);
        self.escen.push(scen);
        self.estrip.push(flags >> 3);
        self.gf.push(up);
        self.gb.push(down);
    }
}

/// Edges that are bridges (removing one disconnects the network), iterative Tarjan.
fn bridges(n: usize, ea: &[u32], eb: &[u32]) -> Vec<bool> {
    let m = ea.len();
    let mut ptr = vec![0usize; n + 1];
    for e in 0..m {
        ptr[ea[e] as usize + 1] += 1;
        ptr[eb[e] as usize + 1] += 1;
    }
    for i in 0..n {
        ptr[i + 1] += ptr[i];
    }
    let mut fill = ptr.clone();
    let mut adj = vec![(0u32, 0u32); 2 * m];
    for e in 0..m {
        let (a, b) = (ea[e] as usize, eb[e] as usize);
        adj[fill[a]] = (b as u32, e as u32);
        fill[a] += 1;
        adj[fill[b]] = (a as u32, e as u32);
        fill[b] += 1;
    }
    let mut disc = vec![u32::MAX; n];
    let mut low = vec![0u32; n];
    let mut is_bridge = vec![false; m];
    let mut t = 0u32;
    let mut stack: Vec<(usize, u32, usize)> = Vec::new(); // node, parent edge, next adj position
    for root in 0..n {
        if disc[root] != u32::MAX {
            continue;
        }
        disc[root] = t;
        low[root] = t;
        t += 1;
        stack.push((root, u32::MAX, ptr[root]));
        while let Some(&mut (u, pe, ref mut pos)) = stack.last_mut() {
            if *pos < ptr[u + 1] {
                let (v, e) = adj[*pos];
                *pos += 1;
                if e == pe {
                    continue;
                }
                let v = v as usize;
                if disc[v] == u32::MAX {
                    disc[v] = t;
                    low[v] = t;
                    t += 1;
                    stack.push((v, e, ptr[v]));
                } else {
                    low[u] = low[u].min(disc[v]);
                }
            } else {
                stack.pop();
                if let Some(&(p, _, _)) = stack.last() {
                    low[p] = low[p].min(low[u]);
                    if low[u] > disc[p] {
                        is_bridge[pe as usize] = true;
                    }
                }
            }
        }
    }
    is_bridge
}

/// Nodes of a large 2-edge-connected part (from any of them a loop can leave and
/// come back without walking an edge twice); see graph.Net._compute_core.
fn core_nodes(n: usize, ea: &[u32], eb: &[u32], nx: &[f64], ny: &[f64]) -> Vec<bool> {
    let br = bridges(n, ea, eb);
    let mut parent: Vec<u32> = (0..n as u32).collect();
    fn find(p: &mut [u32], mut x: u32) -> u32 {
        while p[x as usize] != x {
            p[x as usize] = p[p[x as usize] as usize];
            x = p[x as usize];
        }
        x
    }
    for e in 0..ea.len() {
        if !br[e] {
            let (a, b) = (find(&mut parent, ea[e]), find(&mut parent, eb[e]));
            if a != b {
                parent[a as usize] = b;
            }
        }
    }
    let mut size = vec![0u32; n];
    let mut has_edge = vec![false; n];
    for e in 0..ea.len() {
        if !br[e] {
            has_edge[ea[e] as usize] = true;
            has_edge[eb[e] as usize] = true;
        }
    }
    for u in 0..n {
        if has_edge[u] {
            let r = find(&mut parent, u as u32);
            size[r as usize] += 1;
        }
    }
    // the part around the start point (the origin) if it is big enough for loops; with a
    // wide load the largest part can be another town across a river with one bridge
    let mut near: Vec<usize> = (0..n).filter(|&u| has_edge[u] && nx[u] * nx[u] + ny[u] * ny[u] < 1500.0 * 1500.0).collect();
    near.sort_by(|&p, &q| (nx[p] * nx[p] + ny[p] * ny[p]).total_cmp(&(nx[q] * nx[q] + ny[q] * ny[q])));
    let best = near.iter().map(|&u| find(&mut parent, u as u32)).find(|&r| size[r as usize] >= 1000)
        .unwrap_or_else(|| (0..n).max_by_key(|&u| size[u]).unwrap_or(0) as u32);
    (0..n).map(|u| has_edge[u] && find(&mut parent, u as u32) == best).collect()
}

/// Build a network from decompressed tiles, centred on (lat0, lon0), with that point
/// snapped to the nearest usable node as the only start. Fails if nothing usable is
/// within `snap_m` metres.
pub fn assemble(tiles: &[&[u8]], lat0: f64, lon0: f64, snap_m: f64) -> Result<Graph, String> {
    let mut nodes: FastMap<i64, (f64, f64)> = FastMap::default();
    let mut raw = Vec::new();
    let mut named = Vec::new();
    // join tiles in a fixed order (row, column), so the same area always gives the same
    // network and a recipe (point, seed, settings, data version) gives the same loop
    let mut tiles: Vec<&[u8]> = tiles.to_vec();
    tiles.sort_by_key(|t| if t.len() >= 12 {
        (i32::from_le_bytes(t[4..8].try_into().unwrap()), i32::from_le_bytes(t[8..12].try_into().unwrap()))
    } else {
        (i32::MAX, i32::MAX)
    });
    for t in &tiles {
        parse_tile(t, &mut nodes, &mut raw, &mut named)?;
    }
    if raw.is_empty() {
        return Err("no paths here".into());
    }
    let ky = std::f64::consts::PI * EARTH_R / 180.0;
    let kx = ky * libm::cos(lat0.to_radians());
    let proj = |p: (f64, f64)| ((p.1 - lon0) * kx, (p.0 - lat0) * ky);
    let mut b = Builder {
        nx: Vec::new(), ny: Vec::new(), ea: Vec::new(), eb: Vec::new(), elen: Vec::new(),
        esf: Vec::new(), epaved: Vec::new(), escen: Vec::new(), estrip: Vec::new(), gf: Vec::new(), gb: Vec::new(),
        soff: vec![0], sx: Vec::new(), sy: Vec::new(), sele: Vec::new(), pairs: Default::default(),
    };
    let mut index: FastMap<i64, u32> = FastMap::default();
    for e in &raw {
        let xy: Vec<(f64, f64)> = e.pts.iter().map(|&p| proj(p)).collect();
        let mut cum = vec![0.0];
        for w in xy.windows(2) {
            cum.push(cum.last().unwrap() + libm::hypot(w[1].0 - w[0].0, w[1].1 - w[0].1));
        }
        let ia = *index.entry(e.a).or_insert_with(|| b.node(xy[0].0, xy[0].1));
        let ib = *index.entry(e.b).or_insert_with(|| b.node(xy[xy.len() - 1].0, xy[xy.len() - 1].1));
        let total = cum[cum.len() - 1];
        b.add(ia, ib, &xy, &cum, &e.ele, total, 0.0, e.flags, e.scen);
    }
    let n = b.nx.len();
    let mut nele = vec![0.0; n];
    for e in 0..b.ea.len() {
        nele[b.ea[e] as usize] = b.sele[b.soff[e] as usize];
        nele[b.eb[e] as usize] = b.sele[b.soff[e + 1] as usize - 1];
    }
    let core = core_nodes(n, &b.ea, &b.eb, &b.nx, &b.ny);
    let mut deg = vec![0u32; n];
    for e in 0..b.ea.len() {
        deg[b.ea[e] as usize] += 1;
        deg[b.eb[e] as usize] += 1;
    }
    let usable: Vec<u32> = (0..n as u32).filter(|&u| core[u as usize] && deg[u as usize] >= 2).collect();
    if usable.is_empty() {
        return Err("no loops possible here".into());
    }
    let estrip = std::mem::take(&mut b.estrip);
    let mut g = Graph::from_parts(lat0, lon0, b.nx, b.ny, nele, usable, b.ea, b.eb, b.elen, b.esf,
                                  b.epaved, b.escen, b.gf, b.gb, b.soff, b.sx, b.sy, b.sele, Vec::new());
    g.estrip = estrip;
    let (starts, meta) = choose_starts(&g, &named, lat0, lon0, kx, ky, snap_m)?;
    g.starts = starts;
    g.start_meta = meta;
    Ok(g)
}

/// How far from the chosen place starts are looked for: a place is an area (a town), and a
/// loop from its car park or station by the hills beats a walk out from its centre.
pub const START_AREA_M: f64 = 3000.0;
/// Where a place has fewer good starts than MAX_STARTS within START_AREA_M (a town whose own
/// paths are cut up by roads, Henley), the rest come from up to this far. The tiles around the
/// place are not widened for them: a loop from there may lose some paths at the far edge.
pub const OUTER_AREA_M: f64 = 6000.0;
const MAX_STARTS: usize = 8;

/// Starts for a chosen place, best first (search::Searcher::start_for spreads the seeds over
/// them): free car parks and stations within START_AREA_M, and the path junction nearest to
/// the place, each snapped to the network, ranked by the relief within 1.5 km as cli.py
/// ranks start points (stations +5 m), at least 1.2 km apart; then, for any slots left, car
/// parks and stations up to OUTER_AREA_M, ranked the same way.
fn choose_starts(g: &Graph, named: &[RawStart], lat0: f64, lon0: f64, kx: f64, ky: f64, snap_m: f64)
                 -> Result<(Vec<u32>, Vec<StartMeta>), String> {
    let unpaved = |u: u32| g.neighbours(u as usize).iter().any(|&(_, e)| !g.epaved[e as usize]);
    let dist = |u: u32| libm::hypot(g.nx[u as usize], g.ny[u as usize]);
    let mut near = Vec::new();
    // the junction with an unpaved path nearest to the place (within 400 m), else the nearest
    g.nodes_near(0.0, 0.0, snap_m.min(400.0), &mut near);
    let own = near.iter().copied().filter(|&u| unpaved(u))
        .min_by(|&p, &q| dist(p).total_cmp(&dist(q)))
        .unwrap_or_else(|| g.nearest_usable(0.0, 0.0));
    let mut cand: Vec<(f64, u32, StartMeta)> = Vec::new();
    let relief = |u: u32, buf: &mut Vec<u32>| {
        g.nodes_near(g.nx[u as usize], g.ny[u as usize], 1500.0, buf);
        let (lo, hi) = buf.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |(lo, hi), &v| {
            let z = g.nele[v as usize];
            (lo.min(z), hi.max(z))
        });
        if buf.is_empty() { 0.0 } else { hi - lo }
    };
    let mut buf = Vec::new();
    if dist(own) <= snap_m {
        let r = relief(own, &mut buf);
        cand.push((r, own, StartMeta { name: String::new(), kind: "path", dist_m: dist(own) }));
    }
    for st in named {
        let (x, y) = ((st.lon - lon0) * kx, (st.lat - lat0) * ky);
        if libm::hypot(x, y) > OUTER_AREA_M {
            continue;
        }
        let u = g.nearest_usable(x, y);
        if libm::hypot(g.nx[u as usize] - x, g.ny[u as usize] - y) > 300.0 {
            continue;
        }
        let r = relief(u, &mut buf) + if st.station { 5.0 } else { 0.0 };
        let name = if st.name == "parking" || st.name == "station" { String::new() } else { st.name.clone() };
        cand.push((r, u, StartMeta { name, kind: if st.station { "station" } else { "parking" }, dist_m: dist(u) }));
    }
    if cand.is_empty() {
        return Err(format!("no usable path within {snap_m:.0} m"));
    }
    // stable order: the near ones first, then relief, then closer to the place, then node id
    let outer = |m: &StartMeta| m.dist_m > START_AREA_M;
    cand.sort_by(|a, b| outer(&a.2).cmp(&outer(&b.2)).then(b.0.total_cmp(&a.0))
        .then(a.2.dist_m.total_cmp(&b.2.dist_m)).then(a.1.cmp(&b.1)));
    let mut starts: Vec<u32> = Vec::new();
    let mut meta = Vec::new();
    for (_, u, m) in cand {
        let far = starts.iter().all(|&v| libm::hypot(g.nx[u as usize] - g.nx[v as usize], g.ny[u as usize] - g.ny[v as usize]) >= 1200.0);
        if far {
            starts.push(u);
            meta.push(m);
            if starts.len() == MAX_STARTS {
                break;
            }
        }
    }
    Ok((starts, meta))
}
