"""Write the web app's static data from the committed area inputs (site/<area>-src).

  web/public/data/index.json          every loop's summary and a simplified line, for the map
  web/public/data/loops/<id>.json     one loop's full line and elevation profile
  web/public/data/gpx/<file>.gpx      the GPX, served as a plain file
  web/public/data/relief/<key>.jpg    a small relief image per hill area, for the loop previews

This is the app's whole API: static files, no backend. Run from the repository root:
python3 scripts/export_web_data.py
"""
import io
import json
import math
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_VERSION = 1
# a loop is a top pick when its quality score ("q") leads the rest of its length class in
# view by at least this many points; the app reads it from index.json
TOP_PICK_MARGIN = 2
# the site's wording lives in web/src/copy.json, so the GPX files and the page say the same
DISCLAIMER = json.loads((ROOT / "web" / "src" / "copy.json").read_text())["disclaimer"]


def with_disclaimer(gpx):
    """Add the disclaimer to a GPX file's descriptions (or a metadata description if it has none)."""
    from xml.sax.saxutils import escape
    line = escape(DISCLAIMER)
    if "<desc>" in gpx:
        return re.sub(r"<desc>(.*?)</desc>", lambda m: f"<desc>{m.group(1)} {line}</desc>" if m.group(1) else f"<desc>{line}</desc>", gpx)
    return re.sub(r"(<gpx[^>]*>)", lambda m: f"{m.group(1)}\n  <metadata><desc>{line}</desc></metadata>", gpx, count=1)

AREAS = {  # area id -> title; an area is exported when its inputs exist
    "london": "London",
    "arnhem": "Arnhem",
    "cologne": "Cologne",
    "ruhr": "Ruhr",
    "birmingham": "Birmingham",
    "randstad": "Randstad",
    "paris": "Paris",
    "newyork": "New York",
    "toronto": "Toronto",
    "washington": "Washington, DC",
    "chicago": "Chicago",
    "manchester": "Manchester",
    "leeds": "Leeds",
    "bristol": "Bristol",
    "sheffield": "Sheffield",
    "lille": "Lille",
    "minneapolis": "Minneapolis",
    "boston": "Boston",
    "philadelphia": "Philadelphia",
    "brussels": "Brussels",
    "montreal": "Montreal",
    "melbourne": "Melbourne",
}


def read_js_json(path):
    return json.loads(path.read_text().split("=", 1)[1].rstrip().rstrip(";"))


def simplify(pts, tol_m):
    """Douglas-Peucker on [lat, lon] points, tolerance in metres (flat-earth, fine at loop scale)."""
    if len(pts) < 3:
        return pts
    k = math.cos(math.radians(pts[0][0]))
    xy = [((p[1]) * 111320 * k, p[0] * 110540) for p in pts]
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = xy[a], xy[b]
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy)
        best, at = 0.0, None
        for i in range(a + 1, b):
            px, py = xy[i]
            # a closed loop starts and ends on one point: measure from that point instead
            d = (abs(dy * px - dx * py + bx * ay - by * ax) / n if n > 1 else math.hypot(px - ax, py - ay))
            if d > best:
                best, at = d, i
        if at is not None and best > tol_m:
            keep[at] = True
            stack += [(a, at), (at, b)]
    return [p for p, f in zip(pts, keep) if f]


def start_name(start):
    """'parking near Aldbury (parking)' -> ('Aldbury', 'car park')"""
    m = re.search(r"\(([^)]+)\)\s*$", start)
    kind = {"parking": "car park"}.get(m.group(1), m.group(1)) if m else ""
    name = re.sub(r"\s*\([^)]*\)\s*$", "", start)
    name = re.sub(r"^parking near\s+", "", name, flags=re.I).split(",")[0]
    return name or start, kind


def lonlat(pts, nd=5):
    return [[round(p[1], nd), round(p[0], nd)] for p in pts]


def relief_thumb(src, dest, width=720):
    """The pages' relief images, scaled down: the previews on the cards are small."""
    from PIL import Image
    im = Image.open(src)
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=74)
    dest.write_bytes(buf.getvalue())


def main(out=ROOT / "web" / "public" / "data"):
    if out.exists():
        shutil.rmtree(out)
    (out / "loops").mkdir(parents=True)
    (out / "gpx").mkdir()
    (out / "relief").mkdir()
    areas, loops, reliefs = [], [], {}
    for area, title in AREAS.items():
        src = ROOT / "site" / f"{area}-src"
        if not (src / "routes.js").exists():
            print(f"skipping {area}: no inputs in {src}")
            continue
        routes = read_js_json(src / "routes.js")
        qf = src / "quality.json"   # scripts/rank_quality.py
        # matched by GPX file; scores from before a rebuild match nothing and are left out
        quality = {e.get("file"): e for e in json.loads(qf.read_text())} if qf.exists() else {}
        boxes = read_js_json(src / "basemap" / "areas.js")  # hill area -> [[s, w], [n, e]]
        for key, ((s, w), (n, e)) in boxes.items():
            if (src / "basemap" / f"{key}.jpg").exists() and key not in reliefs:
                relief_thumb(src / "basemap" / f"{key}.jpg", out / "relief" / f"{key}.jpg")
                reliefs[key] = {"img": f"data/relief/{key}.jpg", "bounds": [[w, s], [e, n]]}
        lats = [p[0] for r in routes for p in r["path"]]
        lons = [p[1] for r in routes for p in r["path"]]
        areas.append({"id": area, "title": title,
                      "bounds": [[min(lons), min(lats)], [max(lons), max(lats)]], "loops": len(routes)})
        for i, r in enumerate(routes, 1):
            lid = f"{area}-{i}"
            name, kind = start_name(r["start"])
            gpx_js = src / "gpx" / f"{r['file']}.js"
            gpx = None
            if gpx_js.exists():
                # the file is window.HH_GPX("<file>", "<text>") with the text as a JSON string
                text = gpx_js.read_text()
                gpx = json.loads(text[text.index(",") + 1:text.rindex(")")])
                (out / "gpx" / r["file"]).write_text(with_disclaimer(gpx))
            la, lo = [p[0] for p in r["path"]], [p[1] for p in r["path"]]
            loops.append({
                "id": lid, "area": area, "n": i, "name": name, "kind": kind, "region": r["name"],
                "km": round(r["km"], 2), "gain": round(r["gain"]), "gain_per_km": round(r["gain_per_km"], 1),
                "paved": round(r["paved_frac"], 3), "drive_min": r.get("drive_min"),
                "start": [round(r["start_ll"][1], 5), round(r["start_ll"][0], 5)],
                "bbox": [round(min(lo), 5), round(min(la), 5), round(max(lo), 5), round(max(la), 5)],
                "line": lonlat(simplify(r["path"], 12)),
                "gpx": f"data/gpx/{r['file']}" if gpx else None,
                "relief": r.get("area") if r.get("area") in reliefs else None,
                # quality score 0-100 (hillhike/quality.py) and up to two short reasons
                **({"q": round(quality[r["file"]]["q"]), "qwhy": quality[r["file"]]["why"]} if r["file"] in quality else {}),
            })
            # the profile is resampled to at most 400 points: plenty for a chart
            step = max(1, len(r["ele"]) // 400)
            (out / "loops" / f"{lid}.json").write_text(json.dumps({
                "id": lid, "line": lonlat(r["path"]), "ele": [round(e) for e in r["ele"][::step]],
                # [[from_m, "paved"|"gravel"|"earth", "tag"|"guess"], ...] (hillhike/surface.py)
                **({"surface": r["surface"]} if r.get("surface") else {}),
            }, separators=(",", ":")))
    (out / "index.json").write_text(json.dumps(
        {"schema_version": SCHEMA_VERSION, "top_pick_margin": TOP_PICK_MARGIN, "areas": areas, "reliefs": reliefs, "loops": loops}, separators=(",", ":")))
    print(f"wrote {out} ({len(areas)} areas, {len(loops)} loops)")


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:2]))
