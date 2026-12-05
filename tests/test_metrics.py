"""Quick checks of the route metrics on synthetic tracks. Run: python -m pytest tests"""
import math

import numpy as np
import yaml
from pathlib import Path

from hillhike.route import metrics

CFG = yaml.safe_load((Path(__file__).parent.parent / "config.yaml").read_text())


def circle(km, step=5.0):
    n = int(km * 1000 / step)
    r = km * 1000 / (2 * math.pi)
    t = np.linspace(0, 2 * math.pi, n)
    return np.column_stack([r * np.cos(t), r * np.sin(t)])


def test_gain_on_rolling_loop():
    xy = circle(20)
    s = np.linspace(0, 20000, len(xy))
    ele = 30 + 20 * np.sin(s / 1000 * 2 * math.pi / 2)  # 40 m swing every 2 km: 10 climbs of 40 m
    m = metrics(xy, ele, paved_len=0.0, cfg=CFG)
    assert abs(m["km"] - 20) < 0.1
    assert 360 < m["gain"] < 410
    assert m["revisit_m"] == 0
    assert m["repeat_climbs"] == 0


def test_out_and_back_counts_as_revisit():
    out = np.column_stack([np.linspace(0, 5000, 1001), np.zeros(1001)])
    back = out[::-1] + [0, 10]  # 10 m to the side of the outbound leg
    xy = np.vstack([out, back[1:]])
    m = metrics(xy, np.zeros(len(xy)), paved_len=0.0, cfg=CFG)
    assert m["revisit_m"] > 3500


def test_paved_fraction():
    xy = circle(16)
    m = metrics(xy, np.zeros(len(xy)), paved_len=1600.0, cfg=CFG)
    assert abs(m["paved_frac"] - 0.10) < 0.01


def test_parallel_path_band_is_separate_from_alongside():
    # out 5 km, back 60 m to the side: a parallel path, not the same path
    out = np.column_stack([np.linspace(0, 5000, 1001), np.zeros(1001)])
    back = out[::-1] + [0, 60]
    xy = np.vstack([out, back[1:]])
    m = metrics(xy, np.zeros(len(xy)), paved_len=0.0, cfg=CFG)
    assert m["revisit_m"] == 0
    assert m["parallel_m"] > 3500


def test_parallel_band_ignores_path_on_the_same_line():
    out = np.column_stack([np.linspace(0, 5000, 1001), np.zeros(1001)])
    back = out[::-1] + [0, 10]  # 10 m: counted as alongside, not parallel
    xy = np.vstack([out, back[1:]])
    m = metrics(xy, np.zeros(len(xy)), paved_len=0.0, cfg=CFG)
    assert m["parallel_m"] == 0


def test_scenic_km_is_rewarded_in_score():
    from hillhike.route import score
    base = {"gain": 500.0, "km": 20.0, "revisit_m": 0.0, "parallel_m": 0.0,
            "repeat_climbs": 0, "paved_frac": 0.0, "scenic_km": 0.0}
    woods = dict(base, scenic_km=10.0)
    assert score(woods, 0, CFG) - score(base, 0, CFG) == CFG["score"]["per_scenic_km"] * 10.0


def test_inside_mask_on_a_square():
    from hillhike.scenery import inside_mask
    square = [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
    from shapely.geometry import Polygon
    mask = inside_mask([0.5, 2.0, 0.1], [0.5, 0.5, 0.9], [Polygon(square)])
    assert list(mask) == [True, False, True]
