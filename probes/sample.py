"""Heights at three Melbourne summits from the providers this repo can read."""
import signal
import sys
import numpy as np
sys.path.insert(0, ".")
from hillhike.dem import make_raster


def _timeout(*_):
    raise TimeoutError("no answer within 240 s")


signal.signal(signal.SIGALRM, _timeout)

lat = np.array([-37.8326, -37.9500, -37.3830])
lon = np.array([145.3549, 144.4200, 144.5850])
print("summits: Mt Dandenong 633 m, Flinders Peak 348 m, Mt Macedon 1001 m")
for p in ("ga5m", "gedtm30", "glo30", "mapterhorn"):
    signal.alarm(240)   # a provider that keeps retrying must not hold the probe for an hour
    try:
        r = make_raster(p, "/tmp/probe_cache", res=5.0)
        r.ensure_bbox((lat.min() - .01, lon.min() - .01, lat.max() + .01, lon.max() + .01))
        print(p, np.round(np.asarray(r.sample(lat, lon), float), 1))
    except Exception as e:
        print(p, "error:", repr(e)[:300])
    signal.alarm(0)
