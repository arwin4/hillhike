import numpy as np

from hillhike import quality


def test_unmeasured_part_is_left_out():
    full = {k: 1.0 for k in quality.WEIGHTS}
    assert quality.score(full) == 100
    full["extras"] = None
    assert quality.score(full) == 100


def test_resample_spacing():
    lat, lon, d, cum = quality.resample([[52.0, 6.0], [52.01, 6.0]], 25)
    assert abs(cum[-1] - 1112) < 5 and np.allclose(np.diff(d), 25)
