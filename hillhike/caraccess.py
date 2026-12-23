"""Keep car park starts that a car can reach, and leave, without a motorway.

A car park inside a motorway rest or service area, or one whose roads join only motorway slip
roads, cannot be a start: you can't drive there from a town, and walkers can't cross the
motorway. Two checks, both from the same OSM pass that reads the paths:

1. Tags: the car park lies in (or within RA_NEAR_M of) a highway=rest_area or highway=services
   area, or within RA_NODE_M of such a node.
2. Network: on the road network without motorways and their slip roads, following one-way
   streets, the road node nearest the car park must sit in a large strongly connected
   component (you can get in and out). A rest area's own service roads form a small one, and
   it must touch a motorway or slip road: a component cut small by the edge of the map
   extract doesn't count against a car park.
"""
import numpy as np

CAR = {"trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link",
       "tertiary", "tertiary_link", "unclassified", "residential", "living_street", "service",
       "road", "track"}
REST = {"rest_area", "services"}
RA_NEAR_M = 30      # a car park this close to a rest area's outline belongs to it
RA_NODE_M = 150     # rest areas mapped as a single node
SNAP_M = 150        # car park to road; farther than this the network check can't judge
MIN_SCC = 100       # road nodes in a component that reaches the wider network
VERSION = 1         # bump when the rule changes, so cached start lists are rebuilt


def _oneway(tags):
    o = tags.get("oneway", "")
    if o in ("yes", "true", "1"):
        return 1
    if o == "-1":
        return -1
    if o == "no":
        return 0
    return 1 if tags.get("junction") in ("roundabout", "circular") else 0


class CarAccess:
    def __init__(self, boxes=None):
        self.boxes = boxes          # (s, w, n, e) list; roads outside them are ignored
        self.edges = []             # (node a, node b, oneway)
        self.loc = {}               # node id -> (lat, lon)
        self.rest_polys = []        # list of (N, 2) lat/lon arrays
        self.rest_nodes = []
        self.mw = set()             # road nodes shared with a motorway or slip road
        self._ready = False

    def _keep(self, coords):
        if self.boxes is None:
            return True
        return any(s <= la <= n and w <= lo <= e for s, w, n, e in self.boxes
                   for _, la, lo in coords)

    def add_node(self, tags, lat, lon):
        if tags.get("highway") in REST:
            self.rest_nodes.append((lat, lon))

    def add_way(self, tags, coords):
        """coords: [(node id, lat, lon)]."""
        hw = tags.get("highway")
        if hw in REST:
            if len(coords) >= 4 and coords[0][0] == coords[-1][0]:
                self.rest_polys.append(np.array([(la, lo) for _, la, lo in coords]))
            elif coords:
                self.rest_nodes.extend((la, lo) for _, la, lo in coords)
            return
        if hw in ("motorway", "motorway_link"):
            if self._keep(coords):
                self.mw.update(c[0] for c in coords)
            return
        if hw not in CAR or len(coords) < 2 or not self._keep(coords):
            return
        ow = _oneway(tags)
        for (a, la, lo) in coords:
            self.loc[a] = (la, lo)
        for (a, *_), (b, *_) in zip(coords, coords[1:]):
            self.edges.append((a, b, ow))

    def finish(self):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        from scipy.spatial import cKDTree
        ids = np.array(list(self.loc), dtype=np.int64)
        self.idx = {n: i for i, n in enumerate(ids)}
        self.ll = np.array([self.loc[n] for n in ids]) if len(ids) else np.zeros((0, 2))
        r, c = [], []
        for a, b, ow in self.edges:
            i, j = self.idx[a], self.idx[b]
            if ow >= 0:
                r.append(i); c.append(j)
            if ow <= 0:
                r.append(j); c.append(i)
        n = len(ids)
        if n:
            g = coo_matrix((np.ones(len(r), np.int8), (r, c)), shape=(n, n)).tocsr()
            _, lab = connected_components(g, directed=True, connection="strong")
            size = np.bincount(lab)
            # the touch test uses the weak component: a rest area's car park aisles form their
            # own small strong component, joined to the slip roads only by one-way roads
            _, weak = connected_components(g, directed=True, connection="weak")
            touches = np.zeros(weak.max() + 1, bool)
            mw = [self.idx[m] for m in self.mw if m in self.idx]
            touches[weak[mw]] = True
            self.cut_off = (size[lab] < MIN_SCC) & touches[weak]
            self.lat0 = float(np.mean(self.ll[:, 0]))
            self.tree = cKDTree(self._xy(self.ll))
        else:
            self.tree = None
        self.edges = None
        self.loc = None
        self.mw = None
        self._ready = True

    def _xy(self, ll):
        ll = np.atleast_2d(ll)
        return np.c_[ll[:, 0] * 111320, ll[:, 1] * 111320 * np.cos(np.radians(self.lat0))]

    def _in_rest_area(self, lat, lon):
        k = 111320 * np.cos(np.radians(lat))
        for la, lo in self.rest_nodes:
            if np.hypot((la - lat) * 111320, (lo - lon) * k) < RA_NODE_M:
                return True
        for p in self.rest_polys:
            if not (p[:, 0].min() - .001 <= lat <= p[:, 0].max() + .001
                    and p[:, 1].min() - .0015 <= lon <= p[:, 1].max() + .0015):
                continue
            y, x = (p[:, 0] - lat) * 111320, (p[:, 1] - lon) * k
            inside = False
            for i in range(len(p) - 1):         # ray casting
                if (y[i] > 0) != (y[i + 1] > 0) and 0 < x[i] + (x[i + 1] - x[i]) * (-y[i]) / (y[i + 1] - y[i]):
                    inside = not inside
            if inside:
                return True
            ax, ay, bx, by = x[:-1], y[:-1], x[1:], y[1:]
            dx, dy = bx - ax, by - ay
            t = np.clip(-(ax * dx + ay * dy) / np.maximum(dx * dx + dy * dy, 1e-9), 0, 1)
            if np.min(np.hypot(ax + t * dx, ay + t * dy)) < RA_NEAR_M:
                return True
        return False

    def reason(self, lat, lon):
        """None if a car can use this car park, else why not."""
        if not self._ready:
            self.finish()
        if self._in_rest_area(lat, lon):
            return "motorway rest area"
        if self.tree is not None:
            d, i = self.tree.query(self._xy((lat, lon))[0])
            if d <= SNAP_M and self.cut_off[i]:
                return "reached only from a motorway"
        return None

    def filter(self, starts):
        """Drop car park starts that fail; returns (kept, dropped)."""
        kept, dropped = [], []
        for s in starts:
            why = self.reason(s["lat"], s["lon"]) if s.get("kind") == "parking" else None
            (dropped if why else kept).append(s if not why else {**s, "why": why})
        return kept, dropped
