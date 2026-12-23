"""The elevation store round trip: tile maths, terrain-RGB encoding, build and read back."""
import numpy as np

from hillhike import elevstore as es


class Ramp:
    """A fake source: a smooth hill, so read-back errors show up as height differences."""
    name = "ramp"
    failed = False

    def ensure_bbox(self, bbox, budget=None):
        pass

    def sample(self, lat, lon):
        lat, lon = np.atleast_1d(lat), np.atleast_1d(lon)
        return 50 + 40 * np.sin((lat - 52.0) * 300) * np.cos((lon - 6.0) * 200)


def test_px_round_trip():
    lon, lat = np.array([6.02, -0.32]), np.array([52.03, 51.25])
    gx, gy = es.lonlat_to_px(lon, lat)
    lo, la = es.px_to_lonlat(gx, gy)
    assert np.allclose(lo, lon) and np.allclose(la, lat)


def test_encode_decode():
    h = np.linspace(-5, 330, es.PX * es.PX).reshape(es.PX, es.PX)
    h[0, 0] = np.nan
    for fmt in ("png", "webp"):
        d = es.decode(es.encode(h, fmt))
        assert np.isnan(d[0, 0])
        assert np.nanmax(np.abs(d - h)) <= 0.05 + 1e-4


def test_build_and_sample(tmp_path, monkeypatch):
    regions = {"t": {"bbox": [52.00, 6.00, 52.01, 6.015], "sources": [{"name": "ramp"}]}}
    monkeypatch.setattr(es, "_sources", lambda reg, cache: [(Ramp(), reg["bbox"])])
    monkeypatch.setattr(es, "load_regions", lambda path=None: regions)
    out = tmp_path / "elevation" / "elevation-t.pmtiles"
    out.parent.mkdir()
    st = es.build("t", out, tmp_path / "c", regions=regions)
    assert st["tiles"] > 0
    r = es.StoreRaster(tmp_path, "t")
    lat = np.random.default_rng(1).uniform(52.001, 52.009, 500)
    lon = np.random.default_rng(2).uniform(6.001, 6.014, 500)
    err = r.sample(lat, lon) - Ramp().sample(lat, lon)
    assert np.abs(err).max() < 0.3          # 3 m pixels on a hill of 40 m over ~20 m
