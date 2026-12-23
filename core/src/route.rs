//! Route profile, quality metrics and the score (a port of hillhike/route.py).
use crate::sq;
use crate::graph::Graph;
use crate::Params;
use crate::FastMap as HashMap;

#[derive(Clone, Debug, Default)]
pub struct Metrics {
    pub km: f64,
    pub gain: f64,
    pub paved_frac: f64,
    pub revisit_m: f64,
    pub parallel_m: f64,
    pub scenic_km: f64,
    pub repeat_climbs: u32,
    pub climbs: u32,
}

pub struct Eval {
    pub mt: Metrics,
    pub reuse: usize,
    pub score: f64,
}

pub fn smooth(e: &[f64], w: usize) -> Vec<f64> {
    if w <= 1 || e.len() < w {
        return e.to_vec();
    }
    // np.pad(mode="edge") by w//2 on both sides, moving mean, first len(e) values
    let h = w / 2;
    let n = e.len();
    let at = |i: isize| e[(i - h as isize).clamp(0, n as isize - 1) as usize];
    let mut out = Vec::with_capacity(n);
    let mut s: f64 = (0..w as isize).map(at).sum();
    for i in 0..n as isize {
        out.push(s / w as f64);
        s += at(i + w as isize) - at(i);
    }
    out
}

pub fn hysteresis_gain(e: &[f64], thr: f64) -> f64 {
    let mut up = 0.0;
    let mut r = e[0];
    for &v in &e[1..] {
        if v - r > thr {
            up += v - r;
            r = v;
        } else if r - v > thr {
            r = v;
        }
    }
    up
}

/// Turning points where each swing is at least h metres: (is_max, index).
fn extrema(e: &[f64], h: f64) -> Vec<(bool, usize)> {
    let mut pts = Vec::new();
    let (mut lo, mut hi, mut trend) = (0usize, 0usize, 0i32);
    for i in 1..e.len() {
        if trend >= 0 {
            if e[i] > e[hi] {
                hi = i;
            } else if e[hi] - e[i] >= h {
                pts.push((true, hi));
                trend = -1;
                lo = i;
            }
        }
        if trend <= 0 {
            if e[i] < e[lo] {
                lo = i;
            } else if e[i] - e[lo] >= h {
                pts.push((false, lo));
                trend = 1;
                hi = i;
            }
        }
    }
    pts
}

/// Flags points within `inner` and within `outer` of a point more than `gap` metres
/// earlier along the route (route.py `_near_earlier`, both radii in one pass).
fn near_earlier(x: &[f64], y: &[f64], cum: &[f64], inner: f64, outer: f64, gap: f64) -> (Vec<bool>, Vec<bool>) {
    let n = x.len();
    let r = outer.max(inner);
    let mut grid: HashMap<(i32, i32), Vec<u32>> = HashMap::default();
    let mut fi = vec![false; n];
    let mut fo = vec![false; n];
    for i in 0..n {
        let c = ((x[i] / r).floor() as i32, (y[i] / r).floor() as i32);
        for dx in -1..=1 {
            for dy in -1..=1 {
                if let Some(v) = grid.get(&(c.0 + dx, c.1 + dy)) {
                    for &j in v {
                        let j = j as usize;
                        if cum[i] - cum[j] <= gap {
                            continue;
                        }
                        let d2 = sq(x[i] - x[j]) + sq(y[i] - y[j]);
                        if d2 <= inner * inner {
                            fi[i] = true;
                        }
                        if d2 <= outer * outer {
                            fo[i] = true;
                        }
                    }
                }
            }
        }
        grid.entry(c).or_default().push(i as u32);
    }
    (fi, fo)
}

fn run_metres(flag: &[bool], cum: &[f64], min_run: f64) -> f64 {
    let mut tot = 0.0;
    let mut i = 0;
    while i < flag.len() {
        if flag[i] {
            let s = i;
            while i + 1 < flag.len() && flag[i + 1] {
                i += 1;
            }
            let run = cum[i] - cum[s];
            if run >= min_run {
                tot += run;
            }
        }
        i += 1;
    }
    tot
}

/// Samples along a node path: xy, elevation, edge ids, paved metres.
pub fn geometry(g: &Graph, nodes: &[u32], x: &mut Vec<f64>, y: &mut Vec<f64>, z: &mut Vec<f64>, eids: &mut Vec<u32>) -> f64 {
    x.clear();
    y.clear();
    z.clear();
    eids.clear();
    let mut paved = 0.0;
    for k in 0..nodes.len() - 1 {
        let (u, v) = (nodes[k] as usize, nodes[k + 1] as usize);
        let e = g.edge_between(u, v) as usize;
        let (s0, s1) = (g.soff[e] as usize, g.soff[e + 1] as usize);
        let fwd = g.ea[e] as usize == u;
        let skip = if k > 0 { 1 } else { 0 };
        let cnt = s1 - s0;
        for t in skip..cnt {
            let i = if fwd { s0 + t } else { s1 - 1 - t };
            x.push(g.sx[i]);
            y.push(g.sy[i]);
            z.push(g.sele[i]);
        }
        eids.push(e as u32);
        if g.epaved[e] {
            paved += g.elen[e];
        }
    }
    paved
}

pub fn metrics(x: &[f64], y: &[f64], z: &[f64], paved: f64, p: &Params) -> Metrics {
    let n = x.len();
    let mut cum = Vec::with_capacity(n);
    cum.push(0.0);
    for i in 1..n {
        cum.push(cum[i - 1] + (sq(x[i] - x[i - 1]) + sq(y[i] - y[i - 1])).sqrt());
    }
    let dist = cum[n - 1];
    let step = (dist / (n.max(2) - 1) as f64).max(1.0);
    let w = ((p.smooth_m / step).round() as usize).max(1);
    let e = smooth(z, w);
    let gain = hysteresis_gain(&e, p.gain_threshold_m);
    let (fi, fo) = near_earlier(x, y, &cum, p.revisit_radius_m, p.parallel_radius_m, p.revisit_gap_m);
    let revisit = run_metres(&fi, &cum, p.revisit_min_run_m);
    let par: Vec<bool> = fo.iter().zip(&fi).map(|(&o, &i)| o && !i).collect();
    let parallel = run_metres(&par, &cum, p.revisit_min_run_m);
    let tops: Vec<usize> = extrema(&e, p.climb_min_m).into_iter().filter(|t| t.0).map(|t| t.1).collect();
    let mut rep = 0;
    for (k, &i) in tops.iter().enumerate() {
        for &j in &tops[..k] {
            let d = (sq(x[i] - x[j]) + sq(y[i] - y[j])).sqrt();
            if cum[i] - cum[j] > p.revisit_gap_m && d < p.summit_radius_m {
                rep += 1;
                break;
            }
        }
    }
    Metrics {
        km: dist / 1000.0,
        gain,
        paved_frac: paved / dist.max(1.0),
        revisit_m: revisit,
        parallel_m: parallel,
        scenic_km: 0.0,
        repeat_climbs: rep,
        climbs: tops.len() as u32,
    }
}

pub fn feasible(ev: &Eval, p: &Params) -> bool {
    ev.reuse == 0 && p.min_km <= ev.mt.km && ev.mt.km <= p.max_km && ev.mt.paved_frac <= p.max_paved_frac
}

pub fn score(mt: &Metrics, reuse: usize, p: &Params) -> f64 {
    let mut v = mt.gain - p.per_km * mt.km - p.per_revisit_m * mt.revisit_m
        - p.per_parallel_m * mt.parallel_m - p.per_repeat_climb * mt.repeat_climbs as f64
        + p.per_scenic_km * mt.scenic_km;
    v -= p.reuse_penalty * reuse as f64;
    v -= p.length_penalty * ((p.min_km - mt.km).max(0.0) + (mt.km - p.max_km).max(0.0));
    v -= p.paved_penalty * (mt.paved_frac - p.max_paved_frac).max(0.0);
    v
}
