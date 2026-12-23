import numpy as np
from scipy.spatial import cKDTree

from hillhike.twoday import day_split, overlap_share

TW = {"day_min_km": 20, "day_max_km": 30, "lodging_radius_m": 800}


def straight(total_km, step=50.0):
    x = np.arange(0, total_km * 1000 + 1, step)
    return np.column_stack([x, np.zeros_like(x)])


def test_bed_in_the_middle_is_found():
    xy = straight(50)                       # 50 km out and back is not needed: a line is enough here
    lodges = [{"name": "Inn", "lat": 0, "lon": 0}]
    tree = cKDTree(np.array([[25000.0, 300.0]]))
    s = day_split(xy, tree, lodges, TW)
    assert s is not None
    assert abs(s["day1_km"] - 25) < 0.1 and abs(s["day2_km"] - 25) < 0.1
    assert s["lodging"]["name"] == "Inn"


def test_bed_too_far_from_route_is_rejected():
    xy = straight(50)
    tree = cKDTree(np.array([[25000.0, 5000.0]]))
    assert day_split(xy, tree, [{"name": "far"}], TW) is None


def test_day_lengths_must_fit():
    xy = straight(40)                       # 40 km total: the day-1 window must be 20-20 at most
    tree = cKDTree(np.array([[10000.0, 0.0]]))
    assert day_split(xy, tree, [{"name": "early"}], TW) is None


def test_no_lodging_means_no_split():
    assert day_split(straight(50), None, [], TW) is None


def test_overlap_share():
    a = straight(10)
    assert overlap_share(a, cKDTree(a), 150.0) == 1.0
    assert overlap_share(a, cKDTree(a + [0, 5000.0]), 150.0) == 0.0
