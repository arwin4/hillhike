"""Small geometry helpers: a local metric projection and polyline resampling."""
import math

import numpy as np

EARTH_R = 6371000.0


class LocalProj:
    """Equirectangular projection around a centre point, in metres.

    Accurate to well under 0.5% over the ~30 km extents used here, which is
    plenty for path lengths and proximity checks.
    """

    def __init__(self, lat0, lon0):
        self.lat0 = lat0
        self.lon0 = lon0
        self.ky = math.pi * EARTH_R / 180.0
        self.kx = self.ky * math.cos(math.radians(lat0))

    def fwd(self, lat, lon):
        lat = np.asarray(lat, dtype=float)
        lon = np.asarray(lon, dtype=float)
        return (lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky

    def inv(self, x, y):
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        return y / self.ky + self.lat0, x / self.kx + self.lon0


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(a))


def resample(xy, step):
    """Resample a polyline (N,2) at even spacing of at most `step` metres.

    Returns (points, length). Both endpoints are kept exactly.
    """
    xy = np.asarray(xy, dtype=float)
    seg = np.hypot(np.diff(xy[:, 0]), np.diff(xy[:, 1]))
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    length = float(cum[-1])
    n = max(1, int(math.ceil(length / step)))
    t = np.linspace(0.0, length, n + 1)
    x = np.interp(t, cum, xy[:, 0])
    y = np.interp(t, cum, xy[:, 1])
    return np.column_stack([x, y]), length


def keep_shape(xy, tol=1.0, every=4):
    """Indices of a 5 m-sampled path worth publishing: every `every`-th point (so surface
    matching and the profile keep their spacing) plus each point Douglas-Peucker needs to stay
    within `tol` metres of the full path. Taking only every fourth point cut the bends: a
    straight line from point to point ran up to tens of metres off a hairpin (Arwin, 25 Dec)."""
    xy = np.asarray(xy, dtype=float)
    n = len(xy)
    keep = np.zeros(n, bool)
    keep[::every] = True
    keep[[0, -1]] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        d = xy[b] - xy[a]
        L = math.hypot(*d)
        rel = xy[a + 1:b] - xy[a]
        off = np.abs(rel[:, 0] * d[1] - rel[:, 1] * d[0]) / L if L else np.hypot(*rel.T)
        i = int(np.argmax(off))
        if off[i] > tol:
            keep[a + 1 + i] = True
            stack += [(a, a + 1 + i), (a + 1 + i, b)]
    return np.flatnonzero(keep)
