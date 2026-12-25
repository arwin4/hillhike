import numpy as np

from hillhike.geo import keep_shape, resample


def _hairpin():
    # 5 m samples up a 60 m leg, round a tight bend and back down beside it
    pts = np.array([[0, 0], [0, 60], [8, 62], [12, 60], [12, 0]], float)
    return resample(pts, 5.0)[0]


def _offset(xy, idx):
    """Largest distance from a full-path point to the published polyline."""
    pub = xy[idx]
    worst = 0.0
    for p in xy:
        d = min(np.hypot(*(p - (a + np.clip((p - a) @ (b - a) / max((b - a) @ (b - a), 1e-9), 0, 1) * (b - a))))
                for a, b in zip(pub[:-1], pub[1:]))
        worst = max(worst, d)
    return worst


def test_bends_kept_within_tolerance():
    xy = _hairpin()
    assert _offset(xy, np.arange(0, len(xy), 4)) > 3        # every fourth point cuts the bend
    assert _offset(xy, keep_shape(xy, 1.0, 4)) <= 1.0


def test_spacing_and_ends_kept():
    xy = _hairpin()
    idx = keep_shape(xy, 1.0, 4)
    assert idx[0] == 0 and idx[-1] == len(xy) - 1
    assert np.max(np.diff(idx)) <= 4
