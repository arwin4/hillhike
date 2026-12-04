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
