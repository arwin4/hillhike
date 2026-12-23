//! Loop construction and local-search improvement (a port of hillhike/search.py).
use crate::sq;
use crate::graph::{Graph, GRID};
use crate::route::{self, Eval};
use crate::{Params, Rng};
use std::cmp::Reverse;
use std::collections::BinaryHeap;
use crate::FastMap as HashMap;
use std::rc::Rc;

pub struct Found {
    pub nodes: Vec<u32>,
    pub eval: Eval,
}

/// Distances from one root, valid where `stamp == gen`.
struct Tree {
    stamp: Vec<u32>,
    gen: u32,
    dist: Vec<f64>,
    pred: Vec<u32>,
    pred_arc: Vec<u32>,
    order: Vec<u32>,
    // summed along the tree: length, climbing out, climbing back, paved metres
    l: Vec<f64>,
    gout: Vec<f64>,
    gback: Vec<f64>,
    paved: Vec<f64>,
}

impl Tree {
    fn new(n: usize) -> Tree {
        Tree {
            stamp: vec![0; n], gen: 0, dist: vec![0.0; n], pred: vec![0; n], pred_arc: vec![0; n],
            order: Vec::new(), l: vec![0.0; n], gout: vec![0.0; n], gback: vec![0.0; n], paved: vec![0.0; n],
        }
    }
    fn has(&self, u: usize) -> bool {
        self.stamp[u] == self.gen
    }
}

pub struct Searcher<'g> {
    g: &'g Graph,
    p: Params,
    pub rng: Rng,
    /// loops thrown away at the end, by the first rule they broke: walked twice, length, paved
    pub rejects: [u32; 3],
    base: Vec<f64>,       // per edge (cost is the same in both directions)
    mult: Vec<f64>,       // per edge, reset after each search
    touched: Vec<u32>,
    mark: Vec<u32>,       // per edge, for set operations
    mark_gen: u32,
    near_cache: HashMap<(u32, bool), Rc<Vec<u32>>>,
    start_xy: (f64, f64),
    ta: Tree,
    tb: Tree,
    // per-node "settled" flags for Dijkstra
    heap: BinaryHeap<Reverse<(u64, u32)>>,
    buf_nodes: Vec<u32>,
    gx: Vec<f64>,
    gy: Vec<f64>,
    gz: Vec<f64>,
    geids: Vec<u32>,
}

/// Non-negative floats order like their bit patterns.
fn key(d: f64) -> u64 {
    d.to_bits()
}

impl<'g> Searcher<'g> {
    pub fn new(g: &'g Graph, p: Params, seed: u64) -> Self {
        let m = g.m();
        let n = g.n();
        let base = (0..m)
            .map(|e| {
                let l = g.elen[e];
                // reward undulation in either direction: a loop climbs as much as it descends
                let rel = g.gf[e] + g.gb[e];
                let b = l * g.esf[e] / (1.0 + p.climb_bonus * rel / (l + 1.0));
                b * (1.0 - p.scenery_discount * g.escen[e])
            })
            .collect();
        Searcher {
            g, p, rng: Rng::new(seed), rejects: [0; 3], base, mult: vec![1.0; m], touched: Vec::new(),
            mark: vec![0; m], mark_gen: 0, near_cache: HashMap::default(), start_xy: (0.0, 0.0),
            ta: Tree::new(n), tb: Tree::new(n), heap: BinaryHeap::new(), buf_nodes: Vec::new(),
            gx: Vec::new(), gy: Vec::new(), gz: Vec::new(), geids: Vec::new(),
        }
    }

    fn set_weights(&mut self, banned: &[u32], corridor: &[u32]) {
        for &e in corridor {
            self.mult[e as usize] *= self.p.corridor_factor;
            self.touched.push(e);
        }
        // soft ban: reuse stays possible but very expensive, so a leg never fails outright
        for &e in banned {
            self.mult[e as usize] *= 200.0;
            self.touched.push(e);
        }
    }

    fn reset_weights(&mut self) {
        for &e in &self.touched {
            self.mult[e as usize] = 1.0;
        }
        self.touched.clear();
    }

    /// Dijkstra from `root` up to cost `limit`; stops early once `target` is settled.
    fn dijkstra(&mut self, which: u8, root: usize, limit: f64, target: Option<usize>) {
        let g = self.g;
        let t = if which == 0 { &mut self.ta } else { &mut self.tb };
        t.gen = t.gen.wrapping_add(1);
        if t.gen == 0 {
            t.stamp.iter_mut().for_each(|s| *s = u32::MAX);
            t.gen = 1;
        }
        t.order.clear();
        let heap = &mut self.heap;
        heap.clear();
        // `stamp == gen` marks settled nodes; tentative distances live in `dist` with
        // stamp == gen | tentative bit
        let tent = t.gen ^ 0x8000_0000;
        t.dist[root] = 0.0;
        t.stamp[root] = tent;
        t.pred[root] = root as u32;
        heap.push(Reverse((key(0.0), root as u32)));
        while let Some(Reverse((dk, u))) = heap.pop() {
            let u = u as usize;
            if t.stamp[u] == t.gen {
                continue;
            }
            let d = f64::from_bits(dk);
            if d > t.dist[u] {
                continue;
            }
            t.stamp[u] = t.gen;
            t.order.push(u as u32);
            if Some(u) == target {
                break;
            }
            for &(v, e) in g.neighbours(u) {
                let v = v as usize;
                if t.stamp[v] == t.gen {
                    continue;
                }
                let nd = d + self.base[e as usize] * self.mult[e as usize];
                if nd > limit {
                    continue;
                }
                if t.stamp[v] != tent || nd < t.dist[v] {
                    t.dist[v] = nd;
                    t.stamp[v] = tent;
                    t.pred[v] = u as u32;
                    t.pred_arc[v] = e;
                    heap.push(Reverse((key(nd), v as u32)));
                }
            }
        }
    }

    pub fn path(&mut self, a: u32, b: u32, banned: &[u32], corridor: &[u32]) -> Option<Vec<u32>> {
        if a == b {
            return Some(vec![a]);
        }
        let g = self.g;
        let (a, b) = (a as usize, b as usize);
        self.set_weights(banned, corridor);
        // search only as far as a generous cost bound first; fall back to the whole network
        let crow = libm::hypot(g.nx[a] - g.nx[b], g.ny[a] - g.ny[b]);
        self.dijkstra(0, a, 8.0 * crow + 4000.0, Some(b));
        if !self.ta.has(b) {
            self.dijkstra(0, a, f64::INFINITY, Some(b));
        }
        self.reset_weights();
        if !self.ta.has(b) {
            return None;
        }
        let mut out = vec![b as u32];
        while *out.last().unwrap() as usize != a {
            out.push(self.ta.pred[*out.last().unwrap() as usize]);
        }
        out.reverse();
        Some(out)
    }

    /// Fill length, climbing out/back and paved metres along tree `which`.
    fn tree_sums(&mut self, which: u8) {
        let g = self.g;
        let t = if which == 0 { &mut self.ta } else { &mut self.tb };
        for k in 0..t.order.len() {
            let v = t.order[k] as usize;
            if k == 0 {
                t.l[v] = 0.0;
                t.gout[v] = 0.0;
                t.gback[v] = 0.0;
                t.paved[v] = 0.0;
                continue;
            }
            let u = t.pred[v] as usize;
            let e = t.pred_arc[v] as usize;
            let (up, down) = if g.ea[e] as usize == u { (g.gf[e], g.gb[e]) } else { (g.gb[e], g.gf[e]) };
            t.l[v] = t.l[u] + g.elen[e];
            t.gout[v] = t.gout[u] + up;
            t.gback[v] = t.gback[u] + down;
            t.paved[v] = t.paved[u] + if g.epaved[e] { g.elen[e] } else { 0.0 };
        }
    }

    /// The GRASP detour (LeConte 2016): grow shortest-path trees from a and from b, take
    /// every arc where they meet as a complete a->b route, keep the above-average ones by
    /// estimated climbing - per_km * km, and return a few random ones.
    pub fn grasp_segment(&mut self, a: u32, b: u32, banned: &[u32], corridor: &[u32], max_len: f64, tries: usize) -> Vec<Vec<u32>> {
        let g = self.g;
        let (a, b) = (a as usize, b as usize);
        self.set_weights(banned, corridor);
        let lim = max_len * 3.0;
        self.dijkstra(0, a, lim, None);
        self.dijkstra(1, b, lim, None);
        self.reset_weights();
        self.tree_sums(0);
        self.tree_sums(1);
        let (ta, tb) = (&self.ta, &self.tb);
        let mut cand: Vec<(f64, u32, u32)> = Vec::new(); // (q, u, v)
        let mut qsum = 0.0;
        for &u in &ta.order {
            let u = u as usize;
            for &(v, e) in g.neighbours(u) {
                let v = v as usize;
                if !tb.has(v) {
                    continue;
                }
                let e = e as usize;
                let tot = ta.l[u] + g.elen[e] + tb.l[v];
                if !(tot <= max_len && tot > 0.0) {
                    continue;
                }
                let up = if g.ea[e] as usize == u { g.gf[e] } else { g.gb[e] };
                let gain = ta.gout[u] + up + tb.gback[v];
                let paved = ta.paved[u] + if g.epaved[e] { g.elen[e] } else { 0.0 } + tb.paved[v];
                let q = gain - self.p.per_km * tot / 1000.0 - self.p.grasp_paved_weight * paved;
                qsum += q;
                cand.push((q, u as u32, v as u32));
            }
        }
        if cand.is_empty() {
            return Vec::new();
        }
        let mean = qsum / cand.len() as f64;
        let mut rcl: Vec<(f64, u32, u32)> = cand.into_iter().filter(|c| c.0 >= mean).collect();
        if rcl.len() > 40 {
            // keep the candidate list to its best part, like a greedy GRASP
            rcl.sort_unstable_by(|x, y| y.0.total_cmp(&x.0));
            rcl.truncate(40);
        }
        let k = tries.min(rcl.len());
        let mut out = Vec::with_capacity(k);
        for pick in self.rng.sample_indices(rcl.len(), k) {
            let (_, u, v) = rcl[pick];
            let mut s1 = vec![u];
            while *s1.last().unwrap() as usize != a {
                s1.push(self.ta.pred[*s1.last().unwrap() as usize]);
            }
            s1.reverse();
            let mut s3 = v;
            s1.push(s3);
            while s3 as usize != b {
                s3 = self.tb.pred[s3 as usize];
                s1.push(s3);
            }
            out.push(s1);
        }
        out
    }

    pub fn edges_of(&self, nodes: &[u32]) -> Vec<u32> {
        nodes.windows(2).map(|w| self.g.edge_between(w[0] as usize, w[1] as usize)).collect()
    }

    /// Edges in the grid cells around edge e (minus cells near the start, if exempt).
    fn near(&mut self, e: u32, exempt: bool) -> Rc<Vec<u32>> {
        if let Some(h) = self.near_cache.get(&(e, exempt)) {
            return h.clone();
        }
        let g = self.g;
        let mut cells: Vec<(i32, i32)> = Vec::new();
        for &(cx, cy) in &g.ecells[e as usize] {
            for dx in -1..=1 {
                for dy in -1..=1 {
                    cells.push((cx + dx, cy + dy));
                }
            }
        }
        cells.sort_unstable();
        cells.dedup();
        if exempt {
            let r = self.p.corridor_exempt_m / GRID;
            let (sx, sy) = (self.start_xy.0 / GRID, self.start_xy.1 / GRID);
            cells.retain(|&(cx, cy)| sq(cx as f64 - sx) + sq(cy as f64 - sy) > r * r);
        }
        let mut out: Vec<u32> = Vec::new();
        for c in cells {
            if let Some(v) = g.egrid.get(&c) {
                out.extend_from_slice(v);
            }
        }
        out.sort_unstable();
        out.dedup();
        let h = Rc::new(out);
        self.near_cache.insert((e, exempt), h.clone());
        h
    }

    fn next_mark(&mut self) -> u32 {
        self.mark_gen = self.mark_gen.wrapping_add(1);
        if self.mark_gen == 0 {
            self.mark.iter_mut().for_each(|m| *m = 0);
            self.mark_gen = 1;
        }
        self.mark_gen
    }

    /// Edges near the given ones, without the given ones.
    pub fn corridor_of(&mut self, eids: &[u32], exempt: bool) -> Vec<u32> {
        let own = self.next_mark();
        for &e in eids {
            self.mark[e as usize] = own;
        }
        let seen = self.next_mark();
        let mut out = Vec::new();
        for &e in eids {
            let h = self.near(e, exempt);
            for &f in h.iter() {
                let m = &mut self.mark[f as usize];
                if *m != own && *m != seen {
                    *m = seen;
                    out.push(f);
                }
            }
        }
        // `own` marks were overwritten only for edges not in eids, so the result is right
        out
    }

    pub fn high_node(&mut self, x: f64, y: f64, r: f64) -> u32 {
        let g = self.g;
        let mut cand = std::mem::take(&mut self.buf_nodes);
        g.nodes_near(x, y, r, &mut cand);
        let out = if cand.is_empty() {
            g.nearest_usable(x, y)
        } else {
            cand.sort_by(|&p, &q| g.nele[p as usize].total_cmp(&g.nele[q as usize]));
            let top = &cand[cand.len().saturating_sub(5)..];
            top[self.rng.below(top.len())]
        };
        self.buf_nodes = cand;
        out
    }

    pub fn evaluate(&mut self, nodes: &[u32]) -> Eval {
        let g = self.g;
        let (mut x, mut y, mut z, mut eids) = (
            std::mem::take(&mut self.gx), std::mem::take(&mut self.gy),
            std::mem::take(&mut self.gz), std::mem::take(&mut self.geids),
        );
        let paved = route::geometry(g, nodes, &mut x, &mut y, &mut z, &mut eids);
        let mut mt = route::metrics(&x, &y, &z, paved, &self.p);
        mt.scenic_km = eids.iter().map(|&e| g.elen[e as usize] * g.escen[e as usize]).sum::<f64>() / 1000.0;
        let m = self.next_mark();
        // an edge walked twice counts, unless it is a few metres where the loop crosses a
        // road or track at an angle ("crossings are fine")
        let mut reuse = 0;
        for &e in &eids {
            if self.mark[e as usize] != m {
                self.mark[e as usize] = m;
            } else if g.elen[e as usize] > self.p.reuse_free_m {
                reuse += 1;
            }
        }
        let score = route::score(&mt, reuse, &self.p);
        self.gx = x;
        self.gy = y;
        self.gz = z;
        self.geids = eids;
        Eval { mt, reuse, score }
    }

    fn route_len(&self, nodes: &[u32]) -> f64 {
        self.edges_of(nodes).iter().map(|&e| self.g.elen[e as usize]).sum()
    }

    pub fn construct(&mut self, start: u32, target_m: f64) -> Option<Vec<u32>> {
        let g = self.g;
        let (sx, sy) = (g.nx[start as usize], g.ny[start as usize]);
        let theta = self.rng.uniform(0.0, 2.0 * std::f64::consts::PI);
        let mut f = self.rng.uniform(0.45, 0.75);
        let k = 3 + self.rng.below(3);
        let sign = if self.rng.below(2) == 0 { -1.0 } else { 1.0 };
        let mut route = None;
        for _ in 0..3 {
            let r = target_m * f / (2.0 * std::f64::consts::PI);
            let (cx, cy) = (sx + r * libm::cos(theta), sy + r * libm::sin(theta));
            let phi0 = theta + std::f64::consts::PI;
            let mut wps = vec![start];
            for i in 1..=k {
                let ang = phi0 + sign * 2.0 * std::f64::consts::PI * i as f64 / (k + 1) as f64;
                let wr = self.p.waypoint_radius_m;
                wps.push(self.high_node(cx + r * libm::cos(ang), cy + r * libm::sin(ang), wr));
            }
            wps.push(start);
            let rt = self.chain(&wps)?;
            let length = self.route_len(&rt);
            if (length - target_m).abs() / target_m < 0.2 {
                return Some(rt);
            }
            f *= target_m / length.max(1.0);
            route = Some(rt);
        }
        route
    }

    fn chain(&mut self, wps: &[u32]) -> Option<Vec<u32>> {
        let mut route = vec![wps[0]];
        let mut used: Vec<u32> = Vec::new();
        for w in wps.windows(2) {
            let corr = self.corridor_of(&used, true);
            let seg = self.path(w[0], w[1], &used, &corr)?;
            used.extend(self.edges_of(&seg));
            route.extend_from_slice(&seg[1..]);
        }
        if route.len() < 2 {
            return None;
        }
        Some(route)
    }

    fn len_pen(&self, km: f64, target_m: f64) -> f64 {
        let dev = (km * 1000.0 - target_m).abs() / target_m;
        400.0 * (dev - 0.15).max(0.0)
    }

    pub fn improve(&mut self, mut route: Vec<u32>, iters: usize, target_m: f64) -> Vec<u32> {
        let g = self.g;
        let ev = self.evaluate(&route);
        let mut best = ev.score - self.len_pen(ev.mt.km, target_m);
        for _ in 0..iters {
            let eids = self.edges_of(&route);
            let mut cum = Vec::with_capacity(eids.len() + 1);
            cum.push(0.0);
            for &e in &eids {
                cum.push(cum.last().unwrap() + g.elen[e as usize]);
            }
            let span = self.rng.uniform(600.0, 3500.0);
            let i = self.rng.below(route.len() - 1);
            let goal = cum[i] + span;
            let mut j = cum.partition_point(|&c| c < goal);
            j = j.min(route.len() - 1);
            if j < i + 2 {
                continue;
            }
            let rest: Vec<u32> = eids[..i].iter().chain(&eids[j..]).copied().collect();
            let corr = self.corridor_of(&rest, true);
            let (a, b) = (route[i], route[j]);
            if self.p.grasp_prob > 0.0 && self.rng.next_f64() < self.p.grasp_prob {
                let rest_len = cum[cum.len() - 1] - (cum[j] - cum[i]);
                let top = target_m * 1.15;
                let max_len = (top.min(self.p.max_km * 1000.0) - rest_len).max(300.0);
                let mut best_new: Option<(Vec<u32>, f64)> = None;
                for seg in self.grasp_segment(a, b, &rest, &corr, max_len, 3) {
                    let mut new = route[..i].to_vec();
                    new.extend_from_slice(&seg);
                    new.extend_from_slice(&route[j + 1..]);
                    let ev = self.evaluate(&new);
                    let sc = ev.score - self.len_pen(ev.mt.km, target_m);
                    if sc > best && best_new.as_ref().map_or(true, |bn| sc > bn.1) {
                        best_new = Some((new, sc));
                    }
                }
                if let Some((nr, sc)) = best_new {
                    route = nr;
                    best = sc;
                }
                continue;
            }
            let seg = if self.rng.next_f64() < 0.75 {
                let mid = route[(i + j) / 2] as usize;
                let (ax, ay, bx, by) = (g.nx[a as usize], g.ny[a as usize], g.nx[b as usize], g.ny[b as usize]);
                let (dx, dy) = (bx - ax, by - ay);
                let norm = { let h = libm::hypot(dx, dy); if h == 0.0 { 1.0 } else { h } };
                let off = self.rng.uniform(150.0, 900.0) * if self.rng.below(2) == 0 { -1.0 } else { 1.0 };
                let wr = self.p.waypoint_radius_m * 0.75;
                let m = self.high_node(g.nx[mid] - dy / norm * off, g.ny[mid] + dx / norm * off, wr);
                let Some(p1) = self.path(a, m, &rest, &corr) else { continue };
                let e1 = self.edges_of(&p1);
                let mut banned2 = rest.clone();
                banned2.extend_from_slice(&e1);
                let mut corr2 = corr.clone();
                corr2.extend(self.corridor_of(&e1, false));
                let Some(p2) = self.path(m, b, &banned2, &corr2) else { continue };
                let mut s = p1;
                s.extend_from_slice(&p2[1..]);
                s
            } else {
                let Some(s) = self.path(a, b, &rest, &corr) else { continue };
                s
            };
            let mut new = route[..i].to_vec();
            new.extend_from_slice(&seg);
            new.extend_from_slice(&route[j + 1..]);
            if new.len() < 2 {
                continue;
            }
            let ev = self.evaluate(&new);
            let sc = ev.score - self.len_pen(ev.mt.km, target_m);
            if sc > best {
                route = new;
                best = sc;
            }
        }
        route
    }

    /// The start for a seed when the network offers several (tiles::assemble, best first):
    /// seeds 1, 2, 3... go round them in turn.
    pub fn start_index(&self, seed: u64) -> usize {
        (seed.saturating_sub(1) % self.g.starts.len() as u64) as usize
    }

    pub fn start_for(&self, seed: u64) -> u32 {
        self.g.starts[self.start_index(seed)]
    }

    /// One loop from `start` with its own seed: the unit a recipe (point, seed, settings,
    /// data version) reproduces. Err gives the first rule the loop broke.
    pub fn trial(&mut self, start: u32, seed: u64) -> Result<Found, &'static str> {
        if self.start_xy != (self.g.nx[start as usize], self.g.ny[start as usize]) {
            self.start_xy = (self.g.nx[start as usize], self.g.ny[start as usize]);
            self.near_cache.clear();
        }
        self.rng = Rng::new(seed);
        let target = self.rng.uniform(self.p.min_km + 1.0, self.p.max_km - 1.0) * 1000.0;
        let r = self.construct(start, target * 0.85).ok_or("no route")?;
        let mut r = self.improve(r, self.p.iters, target);
        let mut ev = self.evaluate(&r);
        if self.p.repair_iters > 0 && !route::feasible(&ev, &self.p) {
            // a loop that breaks a rule (most often too much tarmac from a start in a
            // village): keep improving with the rules weighing five times more
            let keep = self.p.clone();
            self.p.paved_penalty *= 5.0;
            self.p.reuse_penalty *= 5.0;
            self.p.length_penalty *= 5.0;
            r = self.improve(r, self.p.repair_iters, target);
            self.p = keep;
            ev = self.evaluate(&r);
        }
        if ev.reuse > 0 {
            // a loop on a stick: out along the same path from the start and back along it at
            // the end (a car park at the end of a lane). Start at the loop instead, if the
            // stick is short; the walk to it is not part of the loop.
            let mut t = r.clone();
            let mut stick = 0.0;
            while t.len() > 4 && t[1] == t[t.len() - 2] {
                stick += self.g.elen[self.g.edge_between(t[0] as usize, t[1] as usize) as usize];
                t.remove(0);
                t.pop();
            }
            if stick > 0.0 && stick <= self.p.max_stick_m {
                let ev2 = self.evaluate(&t);
                if route::feasible(&ev2, &self.p) {
                    return Ok(Found { nodes: t, eval: ev2 });
                }
            }
        }
        if route::feasible(&ev, &self.p) {
            Ok(Found { nodes: r, eval: ev })
        } else if ev.reuse > 0 {
            Err("reuse")
        } else if ev.mt.km < self.p.min_km || ev.mt.km > self.p.max_km {
            Err("length")
        } else {
            Err("paved")
        }
    }

    /// Feasible loops from one start node.
    pub fn run_start(&mut self, start: u32, trials: usize, iters: usize) -> Vec<Found> {
        self.start_xy = (self.g.nx[start as usize], self.g.ny[start as usize]);
        self.near_cache.clear();
        let mut out = Vec::new();
        for t in 0..trials {
            // each length class gets its share of the trials, as in search.py
            let target = if self.p.length_classes.is_empty() {
                self.rng.uniform(self.p.min_km + 1.0, self.p.max_km - 1.0) * 1000.0
            } else {
                let (lo, hi) = self.p.length_classes[t % self.p.length_classes.len()];
                self.rng.uniform(lo + 0.5, hi - 0.5) * 1000.0
            };
            let Some(r) = self.construct(start, target * 0.85) else { continue };
            let r = self.improve(r, iters, target);
            let ev = self.evaluate(&r);
            if route::feasible(&ev, &self.p) {
                out.push(Found { nodes: r, eval: ev });
            } else if ev.reuse > 0 {
                self.rejects[0] += 1;
            } else if ev.mt.km < self.p.min_km || ev.mt.km > self.p.max_km {
                self.rejects[1] += 1;
            } else {
                self.rejects[2] += 1;
            }
        }
        out
    }
}
