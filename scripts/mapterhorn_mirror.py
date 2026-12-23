"""Serves Mapterhorn tiles on localhost:8002 from the source.coop archives, for testing the map
where tiles.mapterhorn.com is blocked: MAPTERHORN_MIRROR=http://localhost:8002 node scripts/site_check.js"""
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent.parent))
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from hillhike.elevstore import _range_source, MAPTERHORN
from pmtiles.reader import Reader
R = {}
def get(z, x, y):
    name = f"6-{x >> (z - 6)}-{y >> (z - 6)}.pmtiles" if z >= 13 else "planet.pmtiles"
    if name not in R: R[name] = Reader(_range_source(MAPTERHORN + name))
    try: return R[name].get(z, x, y)
    except Exception: return None
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            z, x, y = [int(v) for v in self.path.strip('/').split('.')[0].split('/')]
            d = get(z, x, y)
        except Exception:
            d = None
        self.send_response(200 if d else 404); self.send_header('Access-Control-Allow-Origin', '*')
        if d: self.send_header('Content-Type', 'image/webp')
        self.end_headers()
        if d: self.wfile.write(d)
    def log_message(self, *a): pass
ThreadingHTTPServer(('', 8002), H).serve_forever()
