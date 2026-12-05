"""Checks of the automatic area finder on synthetic terrain. Run: python -m pytest tests"""
import numpy as np

from hillhike.scan import check, hill_strength, pick_peaks


def test_flat_land_has_no_strength():
    z = np.full((40, 40), 20.0)
    assert np.allclose(hill_strength(z, 250, 2000, 3000), 0)


def test_hill_is_strongest_at_its_summit():
    y, x = np.indices((80, 80))
    z = 300 * np.exp(-((x - 40) ** 2 + (y - 40) ** 2) / (2 * 6.0 ** 2))  # 300 m hill
    s = hill_strength(z, 250, 2000, 3000)
    assert np.unravel_index(np.argmax(s), s.shape) == (40, 40) or abs(
        np.argmax(s) // 80 - 40) <= 2


def test_sea_is_not_hill():
    z = np.full((40, 40), np.nan)
    z[:, :20] = 0.0                      # sea level on the west
    s = hill_strength(z, 250, 2000, 3000)
    assert s[:, :20].max() == 0          # coast next to flat sea does not register


def test_peaks_are_picked_strongest_first_and_spaced():
    strength = np.zeros((60, 60))
    strength[10, 10] = 200
    strength[12, 12] = 180                # too close to the first: suppressed
    strength[50, 50] = 150                # far away: picked
    eligible = np.ones_like(strength, bool)
    picks = pick_peaks(strength, eligible, cell_km=0.25, radius_km=5, suppress_km=2,
                       threshold=100, max_count=5)
    assert [(i, j) for i, j, _ in picks] == [(10, 10), (50, 50)]


def test_peaks_respect_eligibility_and_threshold():
    strength = np.zeros((30, 30))
    strength[5, 5] = 200
    strength[20, 20] = 80                 # below threshold
    eligible = np.ones_like(strength, bool)
    eligible[5, 5] = False                # e.g. no station nearby
    assert pick_peaks(strength, eligible, 0.25, 5, 2, 100, 5) == []


def test_check_reports_nearest_detected_area():
    found = [{"lat": 51.25, "lon": -0.32, "r_km": 5}]
    ref = [{"name": "A", "lat": 51.26, "lon": -0.32},
           {"name": "B", "lat": 51.80, "lon": -0.32}]
    (na, ka, fa), (nb, kb, fb) = check(found, ref)
    assert fa and ka < 2
    assert not fb and kb > 50
