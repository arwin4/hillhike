from hillhike.select import pick


def cand(region, km, score, cells):
    return {"region": region, "score": score, "cells": set(cells),
            "metrics": {"km": km, "gain_per_km": 30}}


CFG = {"constraints": {"min_km": 5, "max_km": 30},
       "hotspots": [{"name": "A"}],
       "selection": {"count": 10, "min_score": -136, "max_per_region": 3, "band_km": 5,
                     "max_overlap": 0.25, "length_classes": [[5, 12], [12, 20], [20, 30]],
                     "max_per_class": 1, "min_score_ref_km": 15}}


def test_short_loops_are_not_crowded_out():
    cands = [cand("A", 25, 500, [(i, 0) for i in range(100)]),
             cand("A", 27, 480, [(i, 1) for i in range(100)]),
             cand("A", 16, 300, [(i, 2) for i in range(60)]),
             cand("A", 7, 60, [(i, 3) for i in range(30)])]
    kms = sorted(c["metrics"]["km"] for c in pick(cands, CFG))
    assert kms == [7, 16, 25]


def test_score_floor_scales_with_length():
    # -60 on 5 km is below a third of -136 (-45); on 15 km it would pass
    cands = [cand("A", 5, -60, [(0, 0)])]
    assert pick(cands, CFG) == []
