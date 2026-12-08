"""Geometri: baca batas kecamatan (GeoJSON), proyeksi ke koordinat peta, centroid, titik kandidat simbol."""
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
GEOJSON = os.path.join(HERE, "data", "jember_kecamatan.geojson")
MAP_W, MAP_H = 740, 640
MARGIN = 34


def ring_area_centroid(r):
    a = cx = cy = 0.0
    n = len(r)
    for i in range(n):
        x0, y0 = r[i]
        x1, y1 = r[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    a *= 0.5
    if abs(a) < 1e-9:
        return 0.0, r[0]
    return abs(a), (cx / (6 * a), cy / (6 * a))


def inside(x, y, rings):
    """Titik di dalam poligon (aturan even-odd, mendukung lubang dan multipoligon)."""
    c = False
    for r in rings:
        n = len(r)
        j = n - 1
        for i in range(n):
            xi, yi = r[i]
            xj, yj = r[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
                c = not c
            j = i
    return c


def edge_dist(x, y, rings):
    best = 1e18
    for r in rings:
        n = len(r)
        for i in range(n):
            x0, y0 = r[i]
            x1, y1 = r[(i + 1) % n]
            dx, dy = x1 - x0, y1 - y0
            L = dx * dx + dy * dy
            t = 0.0 if L == 0 else max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L))
            d = (x - (x0 + t * dx)) ** 2 + (y - (y0 + t * dy)) ** 2
            if d < best:
                best = d
    return math.sqrt(best)


def make_candidates(rings, bbox, seed, spacing=13.0, margin=5.0):
    """Titik penempatan simbol (grid selang-seling + jitter) yang jatuh di dalam poligon."""
    rng = random.Random(seed)
    x0, y0, x1, y1 = bbox
    pts, row, y = [], 0, y0 + spacing / 2
    while y < y1:
        x = x0 + spacing / 2 + (spacing / 2 if row % 2 else 0)
        while x < x1:
            px, py = x + rng.uniform(-2.5, 2.5), y + rng.uniform(-2.5, 2.5)
            if inside(px, py, rings) and edge_dist(px, py, rings) >= margin:
                pts.append((px, py))
            x += spacing
        y += spacing * 0.87
        row += 1
    rng.shuffle(pts)
    return pts


class Kecamatan:
    def __init__(self, kode, nama, rings_abs, kmpu):
        self.kode, self.nama = kode, nama
        self.rings_abs = rings_abs
        big = max(rings_abs, key=lambda r: ring_area_centroid(r)[0])
        self.cx, self.cy = ring_area_centroid(big)[1]
        self.rings = [[(x - self.cx, y - self.cy) for x, y in r] for r in rings_abs]
        xs = [p[0] for r in self.rings for p in r]
        ys = [p[1] for r in self.rings for p in r]
        self.bbox = (min(xs), min(ys), max(xs), max(ys))
        self.bw = self.bbox[2] - self.bbox[0]
        self.area_km2 = sum(ring_area_centroid(r)[0] for r in rings_abs) * kmpu ** 2
        self.cands = make_candidates(self.rings, self.bbox, int(kode))


def load():
    """Kembalikan (daftar Kecamatan, km per satuan peta)."""
    with open(GEOJSON, encoding="utf-8") as f:
        feats = json.load(f)["features"]
    raw = []
    for ft in feats:
        g = ft["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings = [ring for poly in polys for ring in poly]
        raw.append((ft["properties"]["kode"], ft["properties"]["nama"], rings))
    lats = [p[1] for _, _, rs in raw for r in rs for p in r]
    lons = [p[0] for _, _, rs in raw for r in rs for p in r]
    lat0 = sum(lats) / len(lats)
    ck = math.cos(math.radians(lat0))
    u = lambda lon: lon * ck
    v = lambda lat: -lat
    umin, umax = u(min(lons)), u(max(lons))
    vmin, vmax = v(max(lats)), v(min(lats))
    K = min((MAP_W - 2 * MARGIN) / (umax - umin), (MAP_H - 2 * MARGIN) / (vmax - vmin))
    ox = MAP_W / 2 - K * (umin + umax) / 2
    oy = MAP_H / 2 - K * (vmin + vmax) / 2
    kmpu = 111.32 / K  # 1 derajat ~ 111,32 km
    kecs = []
    for kode, nama, rings in raw:
        abs_rings = [[(u(lon) * K + ox, v(lat) * K + oy) for lon, lat in r] for r in rings]
        kecs.append(Kecamatan(kode, nama, abs_rings, kmpu))
    kecs.sort(key=lambda k: k.nama)
    return kecs, kmpu
