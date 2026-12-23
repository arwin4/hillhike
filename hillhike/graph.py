"""Walkable path network with per-edge surface class and elevation profile."""
from collections import Counter, defaultdict

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from .geo import resample
from .scenery import inside_mask

PAVED = {"asphalt", "paved", "concrete", "concrete:plates", "concrete:lanes",
         "paving_stones", "paving_stones:30", "sett", "cobblestone",
         "unhewn_cobblestone", "bricks", "brick", "metal", "wood", "chipseal",
         "tiles", "grass_paver"}
UNPAVED = {"unpaved", "ground", "dirt", "earth", "grass", "gravel", "fine_gravel",
           "compacted", "sand", "mud", "pebblestone", "woodchips", "rock",
           "forest_floor", "shells", "stone"}

CLASSIFY_VERSION = 2    # bump when classify() changes, so cached path networks are rebuilt

SAMPLE_STEP = 5.0   # metres between elevation samples along edges
GRID = 50.0         # metres per spatial-index cell


def classify(tags, weights):
    """Return (paved, surface_factor) or None if the way is not walkable."""
    hw = tags.get("highway")
    foot = tags.get("foot")
    if foot in ("no", "private", "use_sidepath"):
        return None
    # England and Wales: a designated public right of way is walkable even where
    # access=private is tagged on the same way (the designation is the legal fact)
    right_of_way = tags.get("designation") in ("public_footpath", "public_bridleway",
                                               "restricted_byway", "byway_open_to_all_traffic")
    if (tags.get("access") in ("private", "no") and foot not in ("yes", "designated", "permissive")
            and not right_of_way):
        return None
    if tags.get("area") == "yes":
        return None
    surface = tags.get("surface", "").split(";")[0]
    if surface in PAVED:
        paved = True
    elif surface in UNPAVED:
        paved = False
    elif hw == "track":
        paved = tags.get("tracktype") == "grade1"
    elif hw in ("path", "bridleway"):
        paved = False
    elif hw == "footway" and right_of_way:
        # England and Wales: a public footpath or bridleway mapped as highway=footway with no
        # surface is nearly always a field or woodland path (860 km of them in Surrey alone)
        paved = False
    elif hw == "steps":
        paved = False
    elif (hw == "footway" and weights.get("untagged_footway") == "unpaved"
          and tags.get("footway") not in ("sidewalk", "crossing")):
        # North American park trails are often plain footways; pavements are tagged as such
        paved = False
    else:
        # roads, cycleways and untagged footways are nearly always paved in NL
        paved = True
    if hw in ("tertiary", "tertiary_link"):
        sf = weights["busy_road"]
    elif hw == "steps":
        sf = weights["steps"]
    elif paved:
        sf = weights["paved"]
    else:
        sf = weights["unpaved"]
    return paved, sf


def _smooth_gain(e):
    if len(e) >= 3:
        e = np.convolve(np.pad(e, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    d = np.diff(e)
    return float(d[d > 0].sum()), float(-d[d < 0].sum())


class Net:
    """Compact graph: nodes are intersections, edges are path pieces between them."""

    def __init__(self, proj):
        self.proj = proj
        self.node_index = {}
        self.nx, self.ny = [], []
        self.ea, self.eb = [], []
        self.elen, self.esf, self.epaved = [], [], []
        self.exy = []
        self.wayid = []
        self._virtual = -1

    # ---- construction ------------------------------------------------------
    def _node(self, key, xy):
        idx = self.node_index.get(key)
        if idx is None:
            idx = len(self.nx)
            self.node_index[key] = idx
            self.nx.append(float(xy[0]))
            self.ny.append(float(xy[1]))
        return idx

    def _add(self, ka, kb, xy, paved, sf, wid, pairs):
        a = self._node(ka, xy[0])
        b = self._node(kb, xy[-1])
        if a == b or (min(a, b), max(a, b)) in pairs:
            # parallel edge or self-loop: split it with a virtual node so that
            # every node pair is unique (needed for the sparse-matrix router)
            if len(xy) < 3:
                xy = np.vstack([xy[0], (xy[0] + xy[-1]) / 2, xy[-1]])
            seg = np.hypot(*np.diff(xy, axis=0).T)
            cum = np.concatenate([[0], np.cumsum(seg)])
            k = int(np.clip(np.searchsorted(cum, cum[-1] / 2), 1, len(xy) - 2))
            kv = ("v", self._virtual)
            self._virtual -= 1
            self._add(ka, kv, xy[:k + 1], paved, sf, wid, pairs)
            self._add(kv, kb, xy[k:], paved, sf, wid, pairs)
            return
        pairs.add((min(a, b), max(a, b)))
        self.ea.append(a)
        self.eb.append(b)
        self.exy.append(xy)
        self.elen.append(float(np.hypot(*np.diff(xy, axis=0).T).sum()))
        self.epaved.append(paved)
        self.esf.append(sf)
        self.wayid.append(wid)

    @classmethod
    def build(cls, ways, proj, dem, weights, scenic=()):
        net = cls(proj)
        kept = []
        for w in ways:
            c = classify(w.get("tags", {}), weights)
            geom = w.get("geometry")
            if c is None or not geom or len(w["nodes"]) < 2 or any(g is None for g in geom):
                continue
            kept.append((w, c))
        usage = Counter()
        for w, _ in kept:
            usage.update(w["nodes"])
            usage[w["nodes"][0]] += 1
            usage[w["nodes"][-1]] += 1
        pairs = set()
        for w, (paved, sf) in kept:
            nodes = w["nodes"]
            lat = np.array([g["lat"] for g in w["geometry"]])
            lon = np.array([g["lon"] for g in w["geometry"]])
            x, y = proj.fwd(lat, lon)
            xy = np.column_stack([x, y])
            start = 0
            for i in range(1, len(nodes)):
                if usage[nodes[i]] > 1 or i == len(nodes) - 1:
                    if i > start:
                        net._add(nodes[start], nodes[i], xy[start:i + 1], paved, sf, w["id"], pairs)
                    start = i
        net._finish(dem, scenic)
        return net

    def _finish(self, dem, scenic=()):
        self.nx = np.array(self.nx)
        self.ny = np.array(self.ny)
        self.ea = np.array(self.ea)
        self.eb = np.array(self.eb)
        self.elen = np.array(self.elen)
        self.esf = np.array(self.esf)
        self.epaved = np.array(self.epaved, dtype=bool)
        # elevation samples along every edge, one batched DEM call
        sxy, owner = [], []
        for e, xy in enumerate(self.exy):
            s, _ = resample(xy, SAMPLE_STEP)
            sxy.append(s)
            owner.append(np.full(len(s), e))
        allxy = np.vstack(sxy)
        lat, lon = self.proj.inv(allxy[:, 0], allxy[:, 1])
        ele = np.asarray(dem.sample(lat, lon), dtype=float)
        # share of each edge inside woods, heath, water or nature reserves (see scenery.py)
        inside = inside_mask(lon, lat, scenic).astype(float)
        owner_all = np.concatenate(owner)
        counts = np.bincount(owner_all, minlength=len(self.ea))
        self.escen = np.bincount(owner_all, weights=inside, minlength=len(self.ea)) / np.maximum(counts, 1)
        if np.isnan(ele).all():
            raise RuntimeError("DEM returned no data for this area")
        if np.isnan(ele).mean() > 0.02 and any(getattr(r, "failed", False) for r in dem.rasters):
            # gaps from a service that gave up (not from the edge of its coverage) would be
            # filled flat below and understate the climbing; better to skip the area this run
            raise RuntimeError(f"elevation service failed; {np.isnan(ele).mean():.0%} of samples missing")
        # fill gaps (e.g. water, bridges) by interpolation along the sample order
        bad = np.isnan(ele)
        if bad.any():
            idx = np.arange(len(ele))
            ele[bad] = np.interp(idx[bad], idx[~bad], ele[~bad])
        self.sxy, self.sele = [], []
        gf, gb = [], []
        pos = 0
        for s in sxy:
            e = ele[pos:pos + len(s)]
            pos += len(s)
            self.sxy.append(s)
            self.sele.append(e)
            up, down = _smooth_gain(e)
            gf.append(up)
            gb.append(down)
        self.gf = np.array(gf)
        self.gb = np.array(gb)
        nele = np.zeros(len(self.nx))
        for e in range(len(self.ea)):
            nele[self.ea[e]] = self.sele[e][0]
            nele[self.eb[e]] = self.sele[e][-1]
        self.nele = nele
        self._keep_largest_component()
        self._index()

    def _keep_largest_component(self):
        n = len(self.nx)
        m = csr_matrix((np.ones(len(self.ea)), (self.ea, self.eb)), shape=(n, n))
        _, labels = connected_components(m, directed=False)
        big = np.bincount(labels).argmax()
        self.in_main = labels == big

    def _index(self):
        n = len(self.nx)
        m = len(self.ea)
        self.deg = np.bincount(np.concatenate([self.ea, self.eb]), minlength=n)
        self.pair_edge = {}
        for e in range(m):
            self.pair_edge[(self.ea[e], self.eb[e])] = e
            self.pair_edge[(self.eb[e], self.ea[e])] = e
        # directed arcs: 2e is a->b, 2e+1 is b->a, then sorted into CSR order
        src = np.empty(2 * m, dtype=np.int64)
        dst = np.empty(2 * m, dtype=np.int64)
        src[0::2], dst[0::2] = self.ea, self.eb
        src[1::2], dst[1::2] = self.eb, self.ea
        order = np.lexsort((dst, src))
        self.arc_order = order
        self.arc_pos = np.empty(2 * m, dtype=np.int64)
        self.arc_pos[order] = np.arange(2 * m)
        self.csr_indices = dst[order].astype(np.int32)
        self.csr_indptr = np.searchsorted(src[order], np.arange(n + 1)).astype(np.int32)
        self.arc_gain = np.empty(2 * m)
        self.arc_gain[0::2], self.arc_gain[1::2] = self.gf, self.gb
        # spatial index: grid cell -> edges, plus KD-tree of usable nodes
        grid = defaultdict(set)
        for e, s in enumerate(self.sxy):
            for c in set(map(tuple, np.floor(s / GRID).astype(int).tolist())):
                grid[c].add(e)
        self.grid = dict(grid)
        self._compute_core()
        usable = np.where(self.core & (self.deg >= 2))[0]
        self.usable = usable
        self.kdt = cKDTree(np.column_stack([self.nx[usable], self.ny[usable]]))

    def _compute_core(self):
        """Nodes of the largest 2-edge-connected part: from any of them a loop can
        leave and come back without walking an edge twice. Starts and waypoints
        are only taken from here (a dead-end spur would force an out-and-back)."""
        import networkx as nx
        g = nx.Graph()
        main = self.in_main
        g.add_edges_from((int(a), int(b)) for a, b in zip(self.ea, self.eb) if main[a])
        g.remove_edges_from(list(nx.bridges(g)))
        comp = max(nx.connected_components(g), key=len)
        self.core = np.zeros(len(self.nx), dtype=bool)
        self.core[list(comp)] = True

    # ---- queries -------------------------------------------------------------
    def nearest_node(self, x, y, max_d=300.0):
        d, i = self.kdt.query([x, y])
        return int(self.usable[i]) if d <= max_d else None

    def nodes_near(self, x, y, r):
        return self.usable[self.kdt.query_ball_point([x, y], r)]

    def edges_near_cells(self, cells):
        out = set()
        for c in cells:
            out |= self.grid.get(c, set())
        return out

    def edge_cells(self, e, dilate=1):
        base = set(map(tuple, np.floor(self.sxy[e] / GRID).astype(int).tolist()))
        if not dilate:
            return base
        out = set()
        for cx, cy in base:
            for dx in range(-dilate, dilate + 1):
                for dy in range(-dilate, dilate + 1):
                    out.add((cx + dx, cy + dy))
        return out

    def stats(self):
        return {"nodes": int(self.in_main.sum()), "edges": len(self.ea),
                "km": round(float(self.elen.sum()) / 1000, 1),
                "unpaved_km": round(float(self.elen[~self.epaved].sum()) / 1000, 1)}
