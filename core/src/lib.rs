//! hillhike's loop search in Rust: the same construction, GRASP detour, improvement
//! moves and score as the Python package, for running on a phone (WebAssembly) or as a
//! fast command-line search. Reads networks written by `hillhike/graphbin.py`.
pub mod graph;
pub mod route;
pub mod search;
pub mod tiles;

pub use graph::Graph;

#[inline]
pub fn sq(x: f64) -> f64 {
    x * x
}
pub use search::{Found, Searcher};

/// Settings, with the defaults of london.yaml / config.yaml.
#[derive(Clone, Debug)]
pub struct Params {
    pub min_km: f64,
    pub max_km: f64,
    pub max_paved_frac: f64,
    pub per_km: f64,
    pub per_revisit_m: f64,
    pub per_repeat_climb: f64,
    pub per_parallel_m: f64,
    pub per_scenic_km: f64,
    pub smooth_m: f64,
    pub gain_threshold_m: f64,
    pub revisit_radius_m: f64,
    pub revisit_gap_m: f64,
    pub revisit_min_run_m: f64,
    pub climb_min_m: f64,
    pub summit_radius_m: f64,
    pub parallel_radius_m: f64,
    pub climb_bonus: f64,
    pub corridor_factor: f64,
    pub corridor_exempt_m: f64,
    pub waypoint_radius_m: f64,
    pub grasp_prob: f64,
    pub grasp_paved_weight: f64,
    pub scenery_discount: f64,
    /// score cost per unit of paved share above the cap (route.score: 2000)
    pub paved_penalty: f64,
    /// score cost per edge walked twice (route.score: 300)
    pub reuse_penalty: f64,
    /// score cost per km outside the length range (route.score: 60)
    pub length_penalty: f64,
    /// extra moves, with the rule penalties five times heavier, for a loop that breaks a rule
    /// (0 = off, as in Python)
    pub repair_iters: usize,
    /// longest out-and-back from the start to the loop that is cut off (0 = off, as in Python)
    pub max_stick_m: f64,
    /// edges this short may be walked twice, as part of a crossing (0 = never, as in Python)
    pub reuse_free_m: f64,
    /// length classes (km) that take turns as trial targets in run_start, as
    /// selection.length_classes does in search.py; empty = one range, min_km..max_km
    pub length_classes: Vec<(f64, f64)>,
    pub trials: usize,
    pub iters: usize,
}

impl Default for Params {
    fn default() -> Self {
        Params {
            min_km: 15.0, max_km: 30.0, max_paved_frac: 0.10,
            per_km: 18.0, per_revisit_m: 0.5, per_repeat_climb: 40.0, per_parallel_m: 0.15,
            per_scenic_km: 5.0, smooth_m: 25.0, gain_threshold_m: 1.0, revisit_radius_m: 40.0,
            revisit_gap_m: 1000.0, revisit_min_run_m: 150.0, climb_min_m: 8.0,
            summit_radius_m: 150.0, parallel_radius_m: 100.0, climb_bonus: 40.0,
            corridor_factor: 4.0, corridor_exempt_m: 300.0, waypoint_radius_m: 450.0,
            grasp_prob: 0.5, grasp_paved_weight: 0.3, scenery_discount: 0.25,
            paved_penalty: 2000.0, reuse_penalty: 300.0, length_penalty: 60.0, repair_iters: 0, max_stick_m: 0.0, reuse_free_m: 0.0, length_classes: Vec::new(), trials: 10, iters: 80,
        }
    }
}

impl Params {
    /// Override settings from "name=value" pairs separated by commas or newlines.
    pub fn apply(&mut self, spec: &str) -> Result<(), String> {
        for kv in spec.split([',', '\n']).map(str::trim).filter(|s| !s.is_empty()) {
            let (k, v) = kv.split_once('=').ok_or(format!("expected name=value, got {kv}"))?;
            if k.trim() == "length_classes" {
                // "5:12;12:20;20:30"
                self.length_classes = v.split(';').map(str::trim).filter(|c| !c.is_empty()).map(|c| {
                    let (lo, hi) = c.split_once(':').ok_or(format!("bad class {c} in {kv}"))?;
                    Ok((lo.trim().parse().map_err(|_| format!("bad number in {kv}"))?,
                        hi.trim().parse().map_err(|_| format!("bad number in {kv}"))?))
                }).collect::<Result<_, String>>()?;
                continue;
            }
            let v: f64 = v.trim().parse().map_err(|_| format!("bad number in {kv}"))?;
            match k.trim() {
                "min_km" => self.min_km = v,
                "max_km" => self.max_km = v,
                "max_paved_frac" => self.max_paved_frac = v,
                "per_km" => self.per_km = v,
                "per_revisit_m" => self.per_revisit_m = v,
                "per_repeat_climb" => self.per_repeat_climb = v,
                "per_parallel_m" => self.per_parallel_m = v,
                "per_scenic_km" => self.per_scenic_km = v,
                "smooth_m" => self.smooth_m = v,
                "gain_threshold_m" => self.gain_threshold_m = v,
                "revisit_radius_m" => self.revisit_radius_m = v,
                "revisit_gap_m" => self.revisit_gap_m = v,
                "revisit_min_run_m" => self.revisit_min_run_m = v,
                "climb_min_m" => self.climb_min_m = v,
                "summit_radius_m" => self.summit_radius_m = v,
                "parallel_radius_m" => self.parallel_radius_m = v,
                "corridor_factor" => self.corridor_factor = v,
                "corridor_exempt_m" => self.corridor_exempt_m = v,
                "waypoint_radius_m" => self.waypoint_radius_m = v,
                "grasp_paved_weight" => self.grasp_paved_weight = v,
                "grasp_prob" => self.grasp_prob = v,
                "climb_bonus" => self.climb_bonus = v,
                "scenery_discount" => self.scenery_discount = v,
                "paved_penalty" => self.paved_penalty = v,
                "repair_iters" => self.repair_iters = v as usize,
                "reuse_penalty" => self.reuse_penalty = v,
                "max_stick_m" => self.max_stick_m = v,
                "reuse_free_m" => self.reuse_free_m = v,
                "length_penalty" => self.length_penalty = v,
                "trials" => self.trials = v as usize,
                "iters" => self.iters = v as usize,
                other => return Err(format!("unknown setting {other}")),
            }
        }
        Ok(())
    }
}

/// How far around the start the network is loaded: room for the longest loop allowed.
/// Part of the recipe, so the phone and a rebuild load the same tiles.
pub fn tile_radius_m(max_km: f64) -> f64 {
    // starts can be up to tiles::START_AREA_M from the place
    (2000.0 + 300.0 * max_km).min(11000.0) + tiles::START_AREA_M
}

/// Tiles (row, column) within `r` metres of a point, in the fixed order they are joined.
pub fn tiles_around(lat: f64, lon: f64, r: f64, dlat: f64, dlon: f64) -> Vec<(i64, i64)> {
    let ry = r / 111_195.0;
    let rx = ry / libm::cos(lat.to_radians());
    let mut out = Vec::new();
    for i in libm::floor((lat - ry) / dlat) as i64..=libm::floor((lat + ry) / dlat) as i64 {
        for j in libm::floor((lon - rx) / dlon) as i64..=libm::floor((lon + rx) / dlon) as i64 {
            out.push((i, j));
        }
    }
    out
}

/// xoshiro256** seeded by splitmix64: small, fast and the same on every platform.
pub struct Rng([u64; 4]);

impl Rng {
    pub fn new(seed: u64) -> Rng {
        let mut z = seed;
        let mut s = [0u64; 4];
        for v in &mut s {
            z = z.wrapping_add(0x9E3779B97F4A7C15);
            let mut x = z;
            x = (x ^ (x >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
            x = (x ^ (x >> 27)).wrapping_mul(0x94D049BB133111EB);
            *v = x ^ (x >> 31);
        }
        Rng(s)
    }
    pub fn next_u64(&mut self) -> u64 {
        let s = &mut self.0;
        let r = s[1].wrapping_mul(5).rotate_left(7).wrapping_mul(9);
        let t = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= t;
        s[3] = s[3].rotate_left(45);
        r
    }
    pub fn next_f64(&mut self) -> f64 {
        (self.next_u64() >> 11) as f64 / (1u64 << 53) as f64
    }
    pub fn uniform(&mut self, a: f64, b: f64) -> f64 {
        a + (b - a) * self.next_f64()
    }
    pub fn below(&mut self, n: usize) -> usize {
        (self.next_f64() * n as f64) as usize % n.max(1)
    }
    /// k distinct indices from 0..n.
    pub fn sample_indices(&mut self, n: usize, k: usize) -> Vec<usize> {
        let mut idx: Vec<usize> = (0..n).collect();
        for i in 0..k {
            let j = i + self.below(n - i);
            idx.swap(i, j);
        }
        idx.truncate(k);
        idx
    }
}

/// Results as JSON: one object per loop with start, metrics and the track as [lat, lon, ele].
pub fn found_json(g: &Graph, start: u32, found: &[Found], with_track: bool) -> String {
    let mut s = String::from("[");
    for (k, f) in found.iter().enumerate() {
        let m = &f.eval.mt;
        if k > 0 {
            s.push(',');
        }
        let nodes: Vec<String> = f.nodes.iter().map(u32::to_string).collect();
        s.push_str(&format!(
            "{{\"start\":{start},\"nodes\":[{}],",
            nodes.join(",")
        ));
        s.push_str(&format!(
            "\"score\":{:.1},\"km\":{:.3},\"gain\":{:.1},\"paved_frac\":{:.4},\"revisit_m\":{:.0},\"parallel_m\":{:.0},\"scenic_km\":{:.2},\"repeat_climbs\":{},\"climbs\":{}",
            f.eval.score, m.km, m.gain, m.paved_frac, m.revisit_m, m.parallel_m, m.scenic_km, m.repeat_climbs, m.climbs
        ));
        if with_track {
            let (mut x, mut y, mut z, mut e) = (Vec::new(), Vec::new(), Vec::new(), Vec::new());
            route::geometry(g, &f.nodes, &mut x, &mut y, &mut z, &mut e);
            s.push_str(",\"track\":[");
            for i in 0..x.len() {
                let (lat, lon) = g.to_latlon(x[i], y[i]);
                if i > 0 {
                    s.push(',');
                }
                s.push_str(&format!("[{lat:.6},{lon:.6},{:.1}]", z[i]));
            }
            s.push(']');
            if let Some(runs) = surface_runs(g, &f.nodes) {
                s.push_str(&format!(",\"surface\":{runs}"));
            }
        }
        s.push('}');
    }
    s.push(']');
    s
}

/// Runs shorter than this (mostly junction crossings) join their neighbour, as in surface.py.
const MIN_RUN_M: f64 = 40.0;

/// The loop's surface strip as JSON [[from_m, class, source], ...], each run lasting until
/// the next starts, by the same rule as hillhike/surface.py (runs_for); None when any edge
/// of the loop has no strip class (tiles built before it).
pub fn surface_runs(g: &Graph, nodes: &[u32]) -> Option<String> {
    if g.estrip.is_empty() || nodes.len() < 2 {
        return None;
    }
    let mut runs: Vec<(f64, u8)> = Vec::new();
    let mut d = 0.0;
    for w in nodes.windows(2) {
        let e = g.edge_between(w[0] as usize, w[1] as usize) as usize;
        let c = g.estrip[e];
        if c & 8 == 0 {
            return None;
        }
        let c = c & 7;
        if runs.last().map_or(true, |r| r.1 != c) {
            runs.push((d, c));
        }
        d += g.elen[e];
    }
    let total = d;
    loop {
        if runs.len() <= 1 {
            break;
        }
        let k = (0..runs.len()).find(|&k| {
            let end = if k + 1 < runs.len() { runs[k + 1].0 } else { total };
            end - runs[k].0 < MIN_RUN_M
        });
        let Some(k) = k else { break };
        if k == 0 {
            runs[1].0 = 0.0;
        }
        runs.remove(k);
        runs.dedup_by(|b, a| a.1 == b.1);
    }
    let parts: Vec<String> = runs.iter().map(|&(d, c)| {
        let class = ["earth", "gravel", "paved", "paved"][(c & 3) as usize];
        let source = if c & 4 != 0 { "guess" } else { "tag" };
        format!("[{},\"{class}\",\"{source}\"]", libm::round(d) as i64)
    }).collect();
    Some(format!("[{}]", parts.join(",")))
}

/// A JSON string literal.
pub fn json_str(s: &str) -> String {
    let mut o = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => o.push_str("\\\""),
            '\\' => o.push_str("\\\\"),
            c if (c as u32) < 0x20 => o.push_str(&format!("\\u{:04x}", c as u32)),
            c => o.push(c),
        }
    }
    o.push('"');
    o
}

#[cfg(target_arch = "wasm32")]
mod wasm {
    //! Plain C-style exports (no bindgen needed): the page copies the graph file into
    //! memory from `alloc`, calls `load`, then `search` once per start point, and reads
    //! the JSON result from `out_ptr`/`out_len`.
    use super::*;
    use std::cell::RefCell;

    thread_local! {
        static GRAPH: RefCell<Option<&'static Graph>> = const { RefCell::new(None) };
        static PARAMS: RefCell<Params> = RefCell::new(Params::default());
        static OUT: RefCell<String> = const { RefCell::new(String::new()) };
        // kept between trials: its caches of nearby edges speed up later trials
        static SEARCHER: RefCell<Option<Searcher<'static>>> = const { RefCell::new(None) };
    }

    #[no_mangle]
    pub extern "C" fn alloc(len: usize) -> *mut u8 {
        let mut v = Vec::<u8>::with_capacity(len);
        let p = v.as_mut_ptr();
        std::mem::forget(v);
        p
    }

    #[no_mangle]
    pub extern "C" fn dealloc(ptr: *mut u8, len: usize) {
        unsafe { drop(Vec::from_raw_parts(ptr, 0, len)) };
    }

    /// Parse a graph file at ptr; returns the number of start points, or -1.
    #[no_mangle]
    pub extern "C" fn load(ptr: *const u8, len: usize) -> i32 {
        let bytes = unsafe { std::slice::from_raw_parts(ptr, len) };
        match Graph::parse(bytes) {
            Ok(g) => {
                let n = g.starts.len() as i32;
                // the graph lives for the page's lifetime; leaking keeps the API simple
                GRAPH.with(|c| *c.borrow_mut() = Some(Box::leak(Box::new(g))));
                n
            }
            Err(e) => {
                OUT.with(|o| *o.borrow_mut() = e);
                -1
            }
        }
    }

    /// Settings as "name=value,..." text at ptr; returns 0, or -1 (message in the output).
    #[no_mangle]
    pub extern "C" fn set_params(ptr: *const u8, len: usize) -> i32 {
        let text = unsafe { std::str::from_utf8_unchecked(std::slice::from_raw_parts(ptr, len)) };
        SEARCHER.with(|s| *s.borrow_mut() = None);
        PARAMS.with(|p| match p.borrow_mut().apply(text) {
            Ok(()) => 0,
            Err(e) => {
                OUT.with(|o| *o.borrow_mut() = e);
                -1
            }
        })
    }

    /// Search from start point `k` (index into the file's starts) with `seed`; returns the
    /// number of feasible loops, whose JSON is then at out_ptr/out_len.
    #[no_mangle]
    pub extern "C" fn search(k: u32, seed: u32) -> i32 {
        let g = GRAPH.with(|c| *c.borrow()).expect("load() first");
        let p = PARAMS.with(|p| p.borrow().clone());
        let (trials, iters) = (p.trials, p.iters);
        let start = g.starts[k as usize];
        let mut s = Searcher::new(g, p, seed as u64);
        let found = s.run_start(start, trials, iters);
        OUT.with(|o| *o.borrow_mut() = found_json(g, start, &found, true));
        found.len() as i32
    }

    /// Build the network from tiles around (lat, lon). The buffer holds u32 count, then
    /// per tile a u32 length and the decompressed tile. Returns 0, or -1 (message in the
    /// output).
    #[no_mangle]
    pub extern "C" fn assemble(ptr: *const u8, len: usize, lat: f64, lon: f64) -> i32 {
        let b = unsafe { std::slice::from_raw_parts(ptr, len) };
        let mut parts = Vec::new();
        let rd = |p: usize| u32::from_le_bytes(b[p..p + 4].try_into().unwrap()) as usize;
        let mut p = 4;
        for _ in 0..rd(0) {
            let n = rd(p);
            parts.push(&b[p + 4..p + 4 + n]);
            p += 4 + n;
        }
        match tiles::assemble(&parts, lat, lon, 1500.0) {
            Ok(g) => {
                SEARCHER.with(|s| *s.borrow_mut() = None);
                GRAPH.with(|c| {
                    // free the previous area's network before keeping the new one
                    if let Some(old) = c.borrow_mut().take() {
                        drop(unsafe { Box::from_raw(old as *const Graph as *mut Graph) });
                    }
                    *c.borrow_mut() = Some(Box::leak(Box::new(g)));
                });
                0
            }
            Err(e) => {
                OUT.with(|o| *o.borrow_mut() = e);
                -1
            }
        }
    }

    /// One loop with `seed` from one of the starts near the assembled point (seeds take
    /// turns over them). Returns 1 and the loop's JSON, or 0 and {"rejected": reason}.
    #[no_mangle]
    pub extern "C" fn trial(seed: u32) -> i32 {
        trial_from(seed, false)
    }

    /// One loop with `seed` from the exact assembled point, snapped to the nearest path
    /// (start_kind "point").
    #[no_mangle]
    pub extern "C" fn trial_exact(seed: u32) -> i32 {
        trial_from(seed, true)
    }

    fn trial_from(seed: u32, exact: bool) -> i32 {
        let g = GRAPH.with(|c| *c.borrow()).expect("assemble() first");
        let (start, res) = SEARCHER.with(|cell| {
            let mut cell = cell.borrow_mut();
            let s = cell.get_or_insert_with(|| Searcher::new(g, PARAMS.with(|p| p.borrow().clone()), 0));
            let start = if exact { g.nearest_usable(0.0, 0.0) } else { s.start_for(seed as u64) };
            (start, s.trial(start, seed as u64))
        });
        match res {
            Ok(f) => {
                let j = found_json(g, start, std::slice::from_ref(&f), true);
                let j = &j[1..j.len() - 2]; // without "}]": the start's details go on
                let extra = if exact {
                    format!(",\"start_kind\":\"point\",\"start_name\":\"\",\"start_m\":{:.0}",
                            libm::hypot(g.nx[start as usize], g.ny[start as usize]))
                } else {
                    let k = g.starts.iter().position(|&u| u == start).unwrap_or(0);
                    g.start_meta.get(k).map_or(String::new(), |m| format!(
                        ",\"start_kind\":\"{}\",\"start_name\":{},\"start_m\":{:.0}",
                        m.kind, json_str(&m.name), m.dist_m))
                };
                OUT.with(|o| *o.borrow_mut() = format!("{j}{extra}}}"));
                1
            }
            Err(why) => {
                OUT.with(|o| *o.borrow_mut() = format!("{{\"rejected\":\"{why}\"}}"));
                0
            }
        }
    }

    #[no_mangle]
    pub extern "C" fn tile_radius(max_km: f64) -> f64 {
        tile_radius_m(max_km)
    }

    #[no_mangle]
    pub extern "C" fn out_ptr() -> *const u8 {
        OUT.with(|o| o.borrow().as_ptr())
    }

    #[no_mangle]
    pub extern "C" fn out_len() -> usize {
        OUT.with(|o| o.borrow().len())
    }
}

/// A fast, deterministic hasher for small integer keys (FxHash), instead of SipHash.
#[derive(Default, Clone, Copy)]
pub struct Fx(u64);

impl std::hash::Hasher for Fx {
    fn finish(&self) -> u64 {
        self.0
    }
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.write_u64(b as u64);
        }
    }
    fn write_u8(&mut self, i: u8) {
        self.write_u64(i as u64);
    }
    fn write_u32(&mut self, i: u32) {
        self.write_u64(i as u64);
    }
    fn write_i32(&mut self, i: i32) {
        self.write_u64(i as u32 as u64);
    }
    fn write_u64(&mut self, i: u64) {
        self.0 = (self.0.rotate_left(5) ^ i).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
    }
    fn write_usize(&mut self, i: usize) {
        self.write_u64(i as u64);
    }
}

pub type FastMap<K, V> = std::collections::HashMap<K, V, std::hash::BuildHasherDefault<Fx>>;
