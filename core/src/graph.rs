//! The path network, read from the binary file written by `hillhike/graphbin.py`.
use crate::FastMap as HashMap;

/// Metres per cell of the edge grid (graph.GRID in Python).
pub const GRID: f64 = 50.0;
/// Metres per cell of the usable-node grid (for waypoint lookups).
const NODE_CELL: f64 = 200.0;

#[derive(Clone, Debug)]
pub struct StartMeta {
    pub name: String,
    /// "parking", "station" or "path" (a junction on a path near the chosen point)
    pub kind: &'static str,
    /// metres from the chosen point
    pub dist_m: f64,
}

pub struct Graph {
    pub lat0: f64,
    pub lon0: f64,
    pub nx: Vec<f64>,
    pub ny: Vec<f64>,
    pub nele: Vec<f64>,
    pub usable: Vec<u32>,
    pub ea: Vec<u32>,
    pub eb: Vec<u32>,
    pub elen: Vec<f64>,
    pub esf: Vec<f64>,
    pub epaved: Vec<bool>,
    pub escen: Vec<f64>,
    /// per edge: the surface strip's class (bits 0-1: 0 earth, 1 gravel, 2 paved), bit 2 a
    /// guess, bit 3 known; empty when the data has no strip (graph files, older tiles)
    pub estrip: Vec<u8>,
    pub gf: Vec<f64>,
    pub gb: Vec<f64>,
    pub soff: Vec<u32>,
    pub sx: Vec<f64>,
    pub sy: Vec<f64>,
    pub sele: Vec<f64>,
    pub starts: Vec<u32>,
    /// for each start (when known): what it is, for the visitor
    pub start_meta: Vec<StartMeta>,
    /// adjacency: for node u, adj[adj_ptr[u]..adj_ptr[u+1]] = (neighbour, edge)
    pub adj_ptr: Vec<u32>,
    pub adj: Vec<(u32, u32)>,
    /// 50 m cell -> edges with a sample in it
    pub egrid: HashMap<(i32, i32), Vec<u32>>,
    /// per edge, the cells its samples touch
    pub ecells: Vec<Vec<(i32, i32)>>,
    ngrid: HashMap<(i32, i32), Vec<u32>>,
}

struct Rd<'a> {
    b: &'a [u8],
    p: usize,
}

impl<'a> Rd<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8], String> {
        if self.p + n > self.b.len() {
            return Err("graph file is truncated".into());
        }
        let s = &self.b[self.p..self.p + n];
        self.p += n;
        Ok(s)
    }
    fn u32(&mut self) -> Result<u32, String> {
        Ok(u32::from_le_bytes(self.take(4)?.try_into().unwrap()))
    }
    fn f64(&mut self) -> Result<f64, String> {
        Ok(f64::from_le_bytes(self.take(8)?.try_into().unwrap()))
    }
    fn f32s(&mut self, n: usize) -> Result<Vec<f64>, String> {
        let s = self.take(4 * n)?;
        Ok(s.chunks_exact(4).map(|c| f32::from_le_bytes(c.try_into().unwrap()) as f64).collect())
    }
    fn u32s(&mut self, n: usize) -> Result<Vec<u32>, String> {
        let s = self.take(4 * n)?;
        Ok(s.chunks_exact(4).map(|c| u32::from_le_bytes(c.try_into().unwrap())).collect())
    }
    fn u8s(&mut self, n: usize) -> Result<&'a [u8], String> {
        self.take(n)
    }
}

fn cell(x: f64, y: f64, size: f64) -> (i32, i32) {
    ((x / size).floor() as i32, (y / size).floor() as i32)
}

impl Graph {
    pub fn parse(b: &[u8]) -> Result<Graph, String> {
        let mut r = Rd { b, p: 0 };
        if r.take(4)? != b"HHG1" {
            return Err("not a hillhike graph file".into());
        }
        let lat0 = r.f64()?;
        let lon0 = r.f64()?;
        let (n, m, s, k) = (r.u32()? as usize, r.u32()? as usize, r.u32()? as usize, r.u32()? as usize);
        let nx = r.f32s(n)?;
        let ny = r.f32s(n)?;
        let nele = r.f32s(n)?;
        let usable_flags = r.u8s(n)?;
        let usable: Vec<u32> = (0..n as u32).filter(|&i| usable_flags[i as usize] != 0).collect();
        let ea = r.u32s(m)?;
        let eb = r.u32s(m)?;
        let elen = r.f32s(m)?;
        let esf = r.f32s(m)?;
        let epaved = r.u8s(m)?.iter().map(|&v| v != 0).collect();
        let escen = r.f32s(m)?;
        let gf = r.f32s(m)?;
        let gb = r.f32s(m)?;
        let soff = r.u32s(m + 1)?;
        let sx = r.f32s(s)?;
        let sy = r.f32s(s)?;
        let sele = r.f32s(s)?;
        let starts = r.u32s(k)?;

        Ok(Graph::from_parts(lat0, lon0, nx, ny, nele, usable, ea, eb, elen, esf, epaved, escen, gf, gb, soff, sx, sy, sele, starts))
    }

    /// Build the lookup structures (adjacency, grids) over plain arrays.
    #[allow(clippy::too_many_arguments)]
    pub fn from_parts(lat0: f64, lon0: f64, nx: Vec<f64>, ny: Vec<f64>, nele: Vec<f64>, usable: Vec<u32>,
                      ea: Vec<u32>, eb: Vec<u32>, elen: Vec<f64>, esf: Vec<f64>, epaved: Vec<bool>, escen: Vec<f64>,
                      gf: Vec<f64>, gb: Vec<f64>, soff: Vec<u32>, sx: Vec<f64>, sy: Vec<f64>, sele: Vec<f64>,
                      starts: Vec<u32>) -> Graph {
        let (n, m) = (nx.len(), ea.len());
        let mut deg = vec![0u32; n + 1];
        for e in 0..m {
            deg[ea[e] as usize + 1] += 1;
            deg[eb[e] as usize + 1] += 1;
        }
        for i in 0..n {
            deg[i + 1] += deg[i];
        }
        let adj_ptr = deg.clone();
        let mut fill = deg;
        let mut adj = vec![(0u32, 0u32); 2 * m];
        for e in 0..m {
            let (a, b) = (ea[e] as usize, eb[e] as usize);
            adj[fill[a] as usize] = (b as u32, e as u32);
            fill[a] += 1;
            adj[fill[b] as usize] = (a as u32, e as u32);
            fill[b] += 1;
        }
        let mut egrid: HashMap<(i32, i32), Vec<u32>> = HashMap::default();
        let mut ecells = Vec::with_capacity(m);
        for e in 0..m {
            let mut cs: Vec<(i32, i32)> = (soff[e]..soff[e + 1])
                .map(|i| cell(sx[i as usize], sy[i as usize], GRID))
                .collect();
            cs.sort_unstable();
            cs.dedup();
            for &c in &cs {
                egrid.entry(c).or_default().push(e as u32);
            }
            ecells.push(cs);
        }
        let mut ngrid: HashMap<(i32, i32), Vec<u32>> = HashMap::default();
        for &u in &usable {
            ngrid.entry(cell(nx[u as usize], ny[u as usize], NODE_CELL)).or_default().push(u);
        }
        Graph {
            lat0, lon0, nx, ny, nele, usable, ea, eb, elen, esf, epaved, escen, gf, gb, soff,
            sx, sy, sele, starts, start_meta: Vec::new(), estrip: Vec::new(), adj_ptr, adj, egrid, ecells, ngrid,
        }
    }

    pub fn n(&self) -> usize {
        self.nx.len()
    }

    pub fn m(&self) -> usize {
        self.ea.len()
    }

    pub fn neighbours(&self, u: usize) -> &[(u32, u32)] {
        &self.adj[self.adj_ptr[u] as usize..self.adj_ptr[u + 1] as usize]
    }

    /// The edge joining u and v (node pairs are unique by construction).
    pub fn edge_between(&self, u: usize, v: usize) -> u32 {
        self.neighbours(u).iter().find(|&&(w, _)| w as usize == v).map(|&(_, e)| e)
            .expect("consecutive route nodes must share an edge")
    }

    /// Usable nodes within r metres of (x, y).
    pub fn nodes_near(&self, x: f64, y: f64, r: f64, out: &mut Vec<u32>) {
        out.clear();
        let (c0, c1) = (cell(x - r, y - r, NODE_CELL), cell(x + r, y + r, NODE_CELL));
        for cx in c0.0..=c1.0 {
            for cy in c0.1..=c1.1 {
                if let Some(v) = self.ngrid.get(&(cx, cy)) {
                    for &u in v {
                        let (dx, dy) = (self.nx[u as usize] - x, self.ny[u as usize] - y);
                        if dx * dx + dy * dy <= r * r {
                            out.push(u);
                        }
                    }
                }
            }
        }
        // keep the order independent of the hash map, like the sorted KD-tree result
        out.sort_unstable();
    }

    /// Nearest usable node (expanding search over the node grid).
    pub fn nearest_usable(&self, x: f64, y: f64) -> u32 {
        let mut best = (f64::INFINITY, self.usable[0]);
        let mut ring = 0i32;
        let c = cell(x, y, NODE_CELL);
        loop {
            for cx in c.0 - ring..=c.0 + ring {
                for cy in c.1 - ring..=c.1 + ring {
                    if (cx - c.0).abs() != ring && (cy - c.1).abs() != ring {
                        continue;
                    }
                    if let Some(v) = self.ngrid.get(&(cx, cy)) {
                        for &u in v {
                            let (dx, dy) = (self.nx[u as usize] - x, self.ny[u as usize] - y);
                            let d = dx * dx + dy * dy;
                            if d < best.0 {
                                best = (d, u);
                            }
                        }
                    }
                }
            }
            // anything in a further ring is at least ring * cell away
            let reach = ring as f64 * NODE_CELL;
            if best.0.is_finite() && best.0 <= reach * reach || ring > 400 {
                return best.1;
            }
            ring += 1;
        }
    }

    pub fn to_latlon(&self, x: f64, y: f64) -> (f64, f64) {
        let ky = std::f64::consts::PI * 6371000.0 / 180.0;
        let kx = ky * libm::cos(self.lat0.to_radians());
        (y / ky + self.lat0, x / kx + self.lon0)
    }
}
