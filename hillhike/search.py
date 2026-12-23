"""Loop construction (waypoints through high ground) plus local-search improvement."""
import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from .graph import GRID
from .route import evaluate, feasible


class Searcher:
    def __init__(self, net, cfg, seed=0):
        self.net = net
        self.cfg = cfg
        self.s = cfg["search"]
        self.rng = np.random.default_rng(seed)
        self._near_cache = {}
        n = len(net.nx)
        k = self.s["climb_bonus"]
        # base arc cost: length x surface factor, discounted on climbing arcs
        L = np.repeat(net.elen, 2)
        sf = np.repeat(net.esf, 2)
        if self.s.get("relief", True):
            # reward undulation in either direction: a loop climbs exactly as
            # much as it descends, so steep descents are as useful as climbs
            rel = np.repeat(net.gf + net.gb, 2)
        else:
            rel = net.arc_gain
        base = L * sf / (1.0 + k * rel / (L + 1.0))
        # walking through woods, heath or beside water is cheaper to route through
        if self.s.get("scenery_discount", 0):
            sc = np.repeat(net.escen, 2)
            base = base * (1.0 - self.s["scenery_discount"] * sc)
        self.base = base[net.arc_order]          # in CSR order
        self.shape = (n, n)
        # per-arc data in CSR order, for the GRASP detour move
        m2 = len(net.arc_order)
        self.arc_len = L[net.arc_order]
        self.arc_gain = net.arc_gain[net.arc_order]
        self.arc_eid = (net.arc_order // 2)
        self.arc_paved = self.arc_len * net.epaved[self.arc_eid]
        rev = net.arc_order ^ 1                   # 2e <-> 2e+1
        self.arc_rev = net.arc_pos[rev]          # CSR position of the reverse arc
        src = np.repeat(np.arange(n), np.diff(net.csr_indptr))
        self.arc_src = src
        self.arc_key = src.astype(np.int64) * n + net.csr_indices

    # ---- routing -------------------------------------------------------------
    def _arcs(self, eids):
        eids = np.fromiter(eids, dtype=np.int64)
        return self.net.arc_pos[np.concatenate([2 * eids, 2 * eids + 1])]

    def path(self, a, b, banned, corridor):
        if a == b:
            return [a]
        w = self.base.copy()
        if corridor:
            w[self._arcs(corridor)] *= self.s["corridor_factor"]
        if banned:
            # soft ban: reuse stays possible but very expensive, so a leg never
            # fails outright; the score then penalises any reuse heavily and
            # only routes with zero reuse are accepted in the end
            w[self._arcs(banned)] *= 200.0
        g = csr_matrix((w, self.net.csr_indices, self.net.csr_indptr), shape=self.shape)
        # Search only as far as a generous cost bound first (most legs are short compared
        # with the whole network); fall back to the full network if that misses b.
        crow = float(np.hypot(self.net.nx[a] - self.net.nx[b], self.net.ny[a] - self.net.ny[b]))
        dist, pred = dijkstra(g, indices=a, return_predecessors=True, limit=8.0 * crow + 4000.0)
        if not np.isfinite(dist[b]):
            dist, pred = dijkstra(g, indices=a, return_predecessors=True)
        if not np.isfinite(dist[b]):
            return None
        out = [b]
        while out[-1] != a:
            out.append(int(pred[out[-1]]))
        return out[::-1]

    def _weights(self, banned, corridor):
        w = self.base.copy()
        if corridor:
            w[self._arcs(corridor)] *= self.s["corridor_factor"]
        if banned:
            w[self._arcs(banned)] *= 200.0
        return csr_matrix((w, self.net.csr_indices, self.net.csr_indptr), shape=self.shape)

    def _tree(self, g, root, limit):
        """Shortest-path tree from root; returns (pred, length_m, gain_out, gain_back) per node.
        gain_out: climbing walking root->node; gain_back: climbing walking node->root."""
        n = self.shape[0]
        dist, pred = dijkstra(g, indices=root, return_predecessors=True, limit=limit)
        reach = np.where(np.isfinite(dist))[0]
        # sum arc values from the root along the tree by pointer doubling: log2(depth)
        # vectorised steps instead of a Python loop over every node
        loc = np.full(n, -1, dtype=np.int64)
        loc[reach] = np.arange(len(reach))
        r0 = loc[root]
        kids = reach[reach != root]
        par = np.full(len(reach), r0, dtype=np.int64)
        par[loc[kids]] = loc[pred[kids]]
        pos = np.searchsorted(self.arc_key, pred[kids].astype(np.int64) * n + kids)
        acc = np.zeros((4, len(reach)))
        acc[:, loc[kids]] = (self.arc_len[pos], self.arc_gain[pos],
                             self.arc_gain[self.arc_rev[pos]], self.arc_paved[pos])
        anc = par
        while (anc != r0).any():
            acc += acc[:, anc]
            anc = anc[anc]
        out = np.full((4, n), np.nan)
        out[:, reach] = acc
        L, G, B, P = out
        return pred, L, G, B, P

    def grasp_segment(self, a, b, banned, corridor, max_len, tries=3):
        """Thesis-style detour (LeConte 2016, generatePath): grow shortest-path trees from
        a and from b, consider every arc where they meet as a complete a->b route, keep the
        above-average ones by estimated contribution (climbing - per_km * km), and return
        a few randomly chosen ones as node lists."""
        net = self.net
        g = self._weights(banned, corridor)
        lim = max_len * 3.0
        pa, La, Ga, _, Pa = self._tree(g, a, lim)
        pb, Lb, _, Bb, Pb = self._tree(g, b, lim)
        u, v = self.arc_src, net.csr_indices
        tot = La[u] + self.arc_len + Lb[v]
        gain = Ga[u] + self.arc_gain + Bb[v]
        ok = np.isfinite(tot) & (tot <= max_len) & (tot > 0)
        if not ok.any():
            return []
        per_km = self.cfg["score"]["per_km"]
        paved = Pa[u] + self.arc_paved + Pb[v]
        q = gain - per_km * tot / 1000.0 - self.s.get("grasp_paved_weight", 0.3) * paved
        idx = np.where(ok)[0]
        rcl = idx[q[idx] >= q[idx].mean()]
        if len(rcl) > 40:                    # keep the RCL to its best part, like a greedy GRASP
            rcl = rcl[np.argsort(q[rcl])[-40:]]
        out = []
        for k in self.rng.choice(rcl, size=min(tries, len(rcl)), replace=False):
            s1 = [int(u[k])]
            while s1[-1] != a:
                s1.append(int(pa[s1[-1]]))
            s3 = [int(v[k])]
            while s3[-1] != b:
                s3.append(int(pb[s3[-1]]))
            out.append(s1[::-1] + s3)
        return out

    def edges_of(self, nodes):
        return [self.net.pair_edge[(u, v)] for u, v in zip(nodes[:-1], nodes[1:])]

    def _near(self, e, exempt_xy, exempt_r):
        """Edges in the grid cells around edge e (minus cells near the start, if given).
        Cached: the same edges come up thousands of times while one start is searched."""
        key = (e, exempt_xy, exempt_r)
        hit = self._near_cache.get(key)
        if hit is None:
            cells = self.net.edge_cells(e, dilate=1)
            if exempt_xy is not None:
                r = exempt_r / GRID
                cx, cy = exempt_xy[0] / GRID, exempt_xy[1] / GRID
                cells = {c for c in cells if (c[0] - cx) ** 2 + (c[1] - cy) ** 2 > r * r}
            hit = self._near_cache[key] = frozenset(self.net.edges_near_cells(cells))
        return hit

    def corridor_of(self, eids, exempt_xy=None, exempt_r=300.0):
        if exempt_xy is not None:
            exempt_xy = (float(exempt_xy[0]), float(exempt_xy[1]))
        out = set()
        for e in eids:
            out |= self._near(e, exempt_xy, exempt_r)
        return out - set(eids)

    # ---- waypoints -------------------------------------------------------------
    def high_node(self, x, y, r):
        cand = self.net.nodes_near(x, y, r)
        if len(cand) == 0:
            d, i = self.net.kdt.query([x, y])
            return int(self.net.usable[i])
        top = cand[np.argsort(self.net.nele[cand])[-5:]]
        return int(self.rng.choice(top))

    def construct(self, start, target_m):
        net = self.net
        sx, sy = net.nx[start], net.ny[start]
        theta = self.rng.uniform(0, 2 * math.pi)
        f = self.rng.uniform(0.45, 0.75)
        k = int(self.rng.integers(3, 6))
        sign = self.rng.choice([-1, 1])
        for _ in range(3):
            r = target_m * f / (2 * math.pi)
            cx, cy = sx + r * math.cos(theta), sy + r * math.sin(theta)
            phi0 = theta + math.pi
            wps = [start]
            for i in range(1, k + 1):
                ang = phi0 + sign * 2 * math.pi * i / (k + 1)
                wps.append(self.high_node(cx + r * math.cos(ang), cy + r * math.sin(ang),
                                          self.s["waypoint_radius_m"]))
            wps.append(start)
            route = self.chain(wps, (sx, sy), grasp=self.s.get("grasp_construct", False))
            if route is None:
                return None
            length = sum(net.elen[e] for e in self.edges_of(route))
            if abs(length - target_m) / target_m < 0.2:
                return route
            f *= target_m / max(length, 1.0)
        return route

    def chain(self, wps, start_xy, grasp=False):
        route = [wps[0]]
        used = []
        for a, b in zip(wps[:-1], wps[1:]):
            seg = None
            if grasp:
                # GRASP legs: a random one of the good candidate routes between the two
                # waypoints, instead of the single shortest one. The bound is loose on
                # purpose; the caller rescales the whole loop to the target length.
                crow = float(np.hypot(self.net.nx[a] - self.net.nx[b], self.net.ny[a] - self.net.ny[b]))
                cands = self.grasp_segment(a, b, set(used), self.corridor_of(used, start_xy),
                                           max_len=2.5 * crow + 1500.0)
                if cands:
                    seg = cands[int(self.rng.integers(len(cands)))]
            if seg is None:
                seg = self.path(a, b, set(used), self.corridor_of(used, start_xy))
            if seg is None:
                return None
            used += self.edges_of(seg)
            route += seg[1:]
        # every waypoint snapped to the start node: nothing to walk (and no edges to measure)
        if len(route) < 2:
            return None
        return route

    # ---- improvement -------------------------------------------------------------
    def _len_pen(self, mt, target_m):
        if not target_m:
            return 0.0
        dev = abs(mt["km"] * 1000 - target_m) / target_m
        return 400.0 * max(0.0, dev - 0.15)

    def improve(self, route, iters, target_m=None):
        net = self.net
        start_xy = (net.nx[route[0]], net.ny[route[0]])
        mt, reuse, best, _, _ = evaluate(net, route, self.cfg)
        best -= self._len_pen(mt, target_m)
        for _ in range(iters):
            eids = self.edges_of(route)
            lens = net.elen[eids]
            cum = np.concatenate([[0], np.cumsum(lens)])
            span = self.rng.uniform(600, 3500)
            i = int(self.rng.integers(0, len(route) - 1))
            j = int(np.searchsorted(cum, cum[i] + span))
            j = min(j, len(route) - 1)
            if j - i < 2:
                continue
            rest = eids[:i] + eids[j:]
            banned = set(rest)
            corr = self.corridor_of(rest, start_xy)
            a, b = route[i], route[j]
            if self.s.get("grasp_prob", 0) and self.rng.random() < self.s["grasp_prob"]:
                rest_len = float(cum[-1] - (cum[j] - cum[i]))
                top = (target_m or self.cfg["constraints"]["max_km"] * 1000) * 1.15
                max_len = max(300.0, min(top, self.cfg["constraints"]["max_km"] * 1000) - rest_len)
                best_new = None
                for seg in self.grasp_segment(a, b, banned, corr, max_len):
                    new = route[:i] + seg + route[j + 1:]
                    mt2, reuse2, sc2, _, _ = evaluate(net, new, self.cfg)
                    sc2 -= self._len_pen(mt2, target_m)
                    if sc2 > best and (best_new is None or sc2 > best_new[1]):
                        best_new = (new, sc2)
                if best_new:
                    route, best = best_new
                continue
            if self.rng.random() < 0.75:
                mid = route[(i + j) // 2]
                ax, ay, bx, by = net.nx[a], net.ny[a], net.nx[b], net.ny[b]
                dx, dy = bx - ax, by - ay
                norm = math.hypot(dx, dy) or 1.0
                off = self.rng.uniform(150, 900) * self.rng.choice([-1, 1])
                m = self.high_node(net.nx[mid] - dy / norm * off, net.ny[mid] + dx / norm * off,
                                   self.s["waypoint_radius_m"] * 0.75)
                p1 = self.path(a, m, banned, corr)
                if p1 is None:
                    continue
                e1 = self.edges_of(p1)
                p2 = self.path(m, b, banned | set(e1), corr | self.corridor_of(e1))
                if p2 is None:
                    continue
                seg = p1 + p2[1:]
            else:
                seg = self.path(a, b, banned, corr)
                if seg is None:
                    continue
            new = route[:i] + seg + route[j + 1:]
            if len(new) < 2:
                # A splice that leaves one node has no edges to measure (it crashed the
                # London run in route_geometry); it can't be a loop, so skip it.
                continue
            mt2, reuse2, sc2, _, _ = evaluate(net, new, self.cfg)
            sc2 -= self._len_pen(mt2, target_m)
            if sc2 > best:
                route, best = new, sc2
        return route

    def run_start(self, start, n_trials, iters, deadline=None):
        """Return a list of feasible candidate routes from one start node."""
        import time
        c = self.cfg["constraints"]
        out = []
        for _ in range(n_trials):
            if deadline and time.time() > deadline:
                break
            target = self.rng.uniform(c["min_km"] + 1, c["max_km"] - 1) * 1000
            r = self.construct(start, target * 0.85)
            if r is None:
                continue
            r = self.improve(r, iters, target)
            mt, reuse, sc, xy, ele = evaluate(self.net, r, self.cfg)
            if feasible(mt, reuse, self.cfg):
                out.append({"nodes": r, "metrics": mt, "score": sc, "xy": xy, "ele": ele})
        return out
