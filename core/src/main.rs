//! Command-line search over a graph file, for comparing with the Python search.
//!
//!     hillhike-core GRAPH.hhg [seed=N] [name=value,...] [--json OUT.json]
//!
//! Runs every start point with seeds 1000, 1001, ... (as cli.py does; seed=N moves the base) and prints the best
//! loop per start and the time taken.
use hillhike_core::{found_json, Graph, Params, Searcher};
use std::time::Instant;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: hillhike-core GRAPH.hhg [name=value,...] [--json OUT.json]");
        std::process::exit(2);
    }
    let t0 = Instant::now();
    let bytes = std::fs::read(&args[1]).expect("cannot read graph file");
    let g = Graph::parse(&bytes).unwrap_or_else(|e| panic!("{e}"));
    let mut p = Params::default();
    let mut json_out = None;
    let mut seed0 = 1000u64;
    let mut i = 2;
    while i < args.len() {
        if args[i] == "--json" {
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
    let mut all = Vec::new();
    let t1 = Instant::now();
    for (k, &st) in g.starts.iter().enumerate() {
        let ts = Instant::now();
        let mut s = Searcher::new(&g, p.clone(), seed0 + k as u64);
        let found = s.run_start(st, p.trials, p.iters);
        let best = found.iter().map(|f| f.eval.score).fold(f64::NEG_INFINITY, f64::max);
        let top = found.iter().max_by(|a, b| a.eval.score.total_cmp(&b.eval.score));
        println!(
            "start {k:2} node {st:6}: {} feasible, best {} in {:.2}s",
            found.len(),
            top.map_or("-".into(), |f| format!("{best:.0} ({:.1} km, {:.0} m, {:.0}% paved)", f.eval.mt.km, f.eval.mt.gain, f.eval.mt.paved_frac * 100.0)),
            ts.elapsed().as_secs_f64()
        );
        all.push(found_json(&g, st, &found, json_out.is_some()));
    }
    println!("search: {:.1}s on one core", t1.elapsed().as_secs_f64());
    if let Some(path) = json_out {
        let body: Vec<&str> = all.iter().map(|s| s.trim_start_matches('[').trim_end_matches(']')).filter(|s| !s.is_empty()).collect();
        std::fs::write(path, format!("[{}]", body.join(","))).expect("cannot write json");
    }
}
