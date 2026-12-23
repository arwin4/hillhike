//! Command-line search over a graph file, for comparing with the Python search.
//!
//!     hillhike-core GRAPH.hhg [seed=N] [name=value,...] [--json OUT.json] [--threads N]
//!     hillhike-core --tiles DIR LAT LON [seed=N] [name=value,...] [--json OUT.json] [--exact]
//!
//! The second form loads the network tiles around a point (hillhike/tiles.py) and searches
//! from there, as the phone does.
//! Runs every start point with seeds 1000, 1001, ... (as cli.py does; seed=N moves the base) and prints the best
//! loop per start and the time taken. cli.py runs the first form for the city builds
//! (search.engine: rust); --threads spreads the start points over cores.
use hillhike_core::{found_json, Graph, Params, Searcher};
use std::time::Instant;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: hillhike-core GRAPH.hhg [name=value,...] [--json OUT.json]");
        std::process::exit(2);
    }
    let t0 = Instant::now();
    let tiles_mode = args[1] == "--tiles";
    let (g, mut i) = if tiles_mode {
        let lat: f64 = args[3].parse().expect("LAT");
        let lon: f64 = args[4].parse().expect("LON");
        // the search settings come after the point; the tile radius depends on max_km
        let mut pp = Params::default();
        for a in &args[5..] {
            if !a.starts_with("seed=") && !a.starts_with("--") && a.contains('=') {
                pp.apply(a).unwrap_or_else(|e| panic!("{e}"));
            }
        }
        let raw = tiles_around(&args[2], lat, lon, hillhike_core::tile_radius_m(pp.max_km));
        let refs: Vec<&[u8]> = raw.iter().map(|v| v.as_slice()).collect();
        println!("{} tiles, {:.1} MB unpacked", raw.len(), raw.iter().map(Vec::len).sum::<usize>() as f64 / 1e6);
        (hillhike_core::tiles::assemble(&refs, lat, lon, 1500.0).unwrap_or_else(|e| panic!("{e}")), 5)
    } else {
        let bytes = std::fs::read(&args[1]).expect("cannot read graph file");
        (Graph::parse(&bytes).unwrap_or_else(|e| panic!("{e}")), 2)
    };
    let mut p = Params::default();
    let mut json_out = None;
    let mut seed0 = 1000u64;
    let mut threads = 1usize;
    let mut exact = false;
    while i < args.len() {
        if args[i] == "--exact" {
            exact = true;
            i += 1;
        } else if args[i] == "--threads" {
            threads = args.get(i + 1).and_then(|v| v.parse().ok()).expect("--threads N");
            i += 2;
        } else if args[i] == "--json" {
            json_out = args.get(i + 1).cloned();
            i += 2;
        } else if let Some(v) = args[i].strip_prefix("seed=") {
            seed0 = v.parse().expect("seed=N");
            i += 1;
        } else {
            p.apply(&args[i]).unwrap_or_else(|e| panic!("{e}"));
            i += 1;
        }
    }
    println!("loaded {} nodes, {} edges, {} starts in {:.2}s", g.n(), g.m(), g.starts.len(), t0.elapsed().as_secs_f64());
    if tiles_mode {
        // one loop per seed, as the phone runs them: seed0, seed0 + 1, ...
        let mut s = Searcher::new(&g, p.clone(), 0);
        for (k, m) in g.start_meta.iter().enumerate() {
            println!("start {k}: {} {:?}, {:.0} m from the point", m.kind, m.name, m.dist_m);
        }
        let mut found = Vec::new();
        let t1 = Instant::now();
        for k in 0..p.trials as u64 {
            let ts = Instant::now();
            let st = if exact { g.nearest_usable(0.0, 0.0) } else { s.start_for(seed0 + k) };
            match s.trial(st, seed0 + k) {
                Ok(f) => {
                    let m = &f.eval.mt;
                    println!("seed {} (start {}): score {:.0}, {:.1} km, {:.0} m, {:.0}% paved, in {:.2}s",
                             seed0 + k, s.start_index(seed0 + k), f.eval.score, m.km, m.gain, m.paved_frac * 100.0, ts.elapsed().as_secs_f64());
                    found.push(f);
                }
                Err(why) => println!("seed {}: rejected ({why}) in {:.2}s", seed0 + k, ts.elapsed().as_secs_f64()),
            }
        }
        println!("{} loops in {:.1}s on one core", found.len(), t1.elapsed().as_secs_f64());
        if let Some(path) = json_out {
            std::fs::write(path, found_json(&g, 0, &found, true)).expect("cannot write json");
        }
        return;
    }
    // Each start has its own seed, so the result doesn't depend on the thread count.
    let t1 = Instant::now();
    let n = g.starts.len();
    let next = std::sync::atomic::AtomicUsize::new(0);
    let slots: Vec<std::sync::Mutex<Option<(String, String)>>> = (0..n).map(|_| std::sync::Mutex::new(None)).collect();
    std::thread::scope(|sc| {
        for _ in 0..threads.clamp(1, n.max(1)) {
            sc.spawn(|| loop {
                let k = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if k >= n {
                    break;
                }
                let st = g.starts[k];
                let ts = Instant::now();
                let mut s = Searcher::new(&g, p.clone(), seed0 + k as u64);
                let found = s.run_start(st, p.trials, p.iters);
                let best = found.iter().map(|f| f.eval.score).fold(f64::NEG_INFINITY, f64::max);
                let top = found.iter().max_by(|a, b| a.eval.score.total_cmp(&b.eval.score));
                let line = format!(
                    "start {k:2} node {st:6}: {} feasible (rejected: {} reuse, {} length, {} paved), best {} in {:.2}s",
                    found.len(), s.rejects[0], s.rejects[1], s.rejects[2],
                    top.map_or("-".into(), |f| format!("{best:.0} ({:.1} km, {:.0} m, {:.0}% paved)", f.eval.mt.km, f.eval.mt.gain, f.eval.mt.paved_frac * 100.0)),
                    ts.elapsed().as_secs_f64()
                );
                *slots[k].lock().unwrap() = Some((line, found_json(&g, st, &found, json_out.is_some())));
            });
        }
    });
    let mut all = Vec::new();
    for slot in slots {
        let (line, js) = slot.into_inner().unwrap().unwrap();
        println!("{line}");
        all.push(js);
    }
    println!("search: {:.1}s on {threads} thread(s)", t1.elapsed().as_secs_f64());
    if let Some(path) = json_out {
        let body: Vec<&str> = all.iter().map(|s| s.trim_start_matches('[').trim_end_matches(']')).filter(|s| !s.is_empty()).collect();
        std::fs::write(path, format!("[{}]", body.join(","))).expect("cannot write json");
    }
}

/// The tiles around a point, decompressed (files missing on disk are skipped).
fn tiles_around(dir: &str, lat: f64, lon: f64, r: f64) -> Vec<Vec<u8>> {
    hillhike_core::tiles_around(lat, lon, r, 0.05, 0.08).into_iter()
        .filter_map(|(i, j)| std::fs::read(format!("{dir}/{i}_{j}.bin.gz")).ok())
        .map(|gz| gunzip(&gz))
        .collect()
}

fn gunzip(gz: &[u8]) -> Vec<u8> {
    // RFC 1952 header: 10 bytes, then optional extra, name, comment and header CRC
    let flg = gz[3];
    let mut p = 10;
    if flg & 4 != 0 {
        p += 2 + u16::from_le_bytes([gz[p], gz[p + 1]]) as usize;
    }
    for bit in [8u8, 16] {
        if flg & bit != 0 {
            while gz[p] != 0 {
                p += 1;
            }
            p += 1;
        }
    }
    if flg & 2 != 0 {
        p += 2;
    }
    miniz_oxide::inflate::decompress_to_vec(&gz[p..gz.len() - 8]).expect("bad gzip data")
}
