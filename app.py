"""Server Flask. Jalankan: python app.py  lalu buka http://127.0.0.1:5000"""
import sys

from flask import Flask, Response, jsonify, render_template, request

import geo
from data import METRIK, fmt
from procedural import KOMODITAS
from renderer import H, MAP_W, Renderer

app = Flask(__name__)
R = Renderer()
MODES = {"both": "Warna + simbol", "warna": "Hanya warna", "simbol": "Hanya simbol"}


def parse():
    a = request.args
    kom = a.get("kom", "padi")
    thn = a.get("thn", R.data.years[-1], type=int)
    mode = a.get("mode", "both")
    return {
        "kom": kom if kom in KOMODITAS else "padi",
        "met": "produksi",
        "thn": thn if thn in R.data.years else R.data.years[-1],
        "mode": mode if mode in MODES else "both",
        "zoom": max(0.8, min(10.0, a.get("zoom", 1.0, type=float))),
        "cx": a.get("cx", MAP_W / 2, type=float),
        "cy": a.get("cy", H / 2, type=float),
        "sel": a.get("sel", ""),
    }


@app.route("/")
def index():
    return render_template("index.html", kom=KOMODITAS, metrik=METRIK, years=R.data.years, modes=MODES,
                           map_w=MAP_W, map_h=H)


@app.route("/render.png")
def render_png():
    phase = request.args.get("t", 0.0, type=float) % 1.0
    return Response(R.render(parse(), phase), mimetype="image/png", headers={"Cache-Control": "no-store"})


@app.route("/api/geo")
def api_geo():
    """Poligon kecamatan dalam koordinat peta (untuk deteksi klik/hover di sisi klien)."""
    return jsonify([{"nama": k.nama, "rings": [[[round(x, 1), round(y, 1)] for x, y in r] for r in k.rings_abs]}
                    for k in R.kecs])


@app.route("/api/state")
def api_state():
    p = parse()
    vals, cls, bounds, counts, ranking = R.compute(p["kom"], p["met"], p["thn"])
    rank = {n: i + 1 for i, (n, _) in enumerate(ranking)}
    unit = METRIK[p["met"]][1]
    out = {n: {"value": v, "text": f"{fmt(v, p['met'])} {unit}", "rank": rank[n], "kelas": cls[n] + 1}
           for n, v in vals.items()}
    return jsonify({"values": out, "n": len(vals)})


if __name__ == "__main__":
    if "--tree" in sys.argv:
        from scene import build_view
        print("\n".join(build_view(R.layers, "padi", 1, 370, 320, MAP_W, H).tree()))
    else:
        app.run(debug=True)
