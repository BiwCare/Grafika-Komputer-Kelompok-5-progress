"""Rendering dengan Pycairo: peta (scene graph) + panel ringkasan -> PNG."""
import io
import math

import cairo

import geo
from data import METRIK, Data, fmt, quantile_classes
from procedural import KOMODITAS, RAMPS, class_color
from scene import MAX_ICON, RenderState, build_layers, build_view

W, H = 1000, 640
MAP_W = geo.MAP_W


def _text(ctx, x, y, s, size=10, bold=False, color=(0.15, 0.15, 0.15), align="l"):
    ctx.select_font_face("DejaVu Sans", 0, 1 if bold else 0)
    ctx.set_font_size(size)
    ctx.set_source_rgb(*color)
    if align == "r":
        x -= ctx.text_extents(s).x_advance
    ctx.move_to(x, y)
    ctx.show_text(s)


class Renderer:
    def __init__(self):
        self.kecs, self.kmpu = geo.load()
        self.data = Data()
        self.layers = build_layers(self.kecs)
        self.names = [k.nama for k in self.kecs]

    def compute(self, kom, met, thn):
        vals = self.data.values(kom, thn)
        breaks, cls, bounds = quantile_classes(vals)
        vmax = max(vals.values()) or 1.0
        unit = vmax / MAX_ICON
        counts = {}
        cap = {k.nama: min(MAX_ICON, len(k.cands)) for k in self.kecs}
        for n, v in vals.items():
            counts[n] = 0 if v <= 0 else min(cap[n], max(1, round(v / unit)))
        ranking = sorted(vals.items(), key=lambda kv: -kv[1])
        return vals, cls, bounds, counts, ranking

    def render(self, p, phase=0.0):
        kom, met, thn = p["kom"], p["met"], p["thn"]
        vals, cls, bounds, counts, ranking = self.compute(kom, met, thn)
        sel = p["sel"] if p["sel"] in vals else ""
        st = RenderState(zoom=p["zoom"], phase=phase, kom=kom, mode=p["mode"], cls=cls, counts=counts,
                         sel=sel, sel_text=(f"{fmt(vals[sel], met)} {METRIK[met][1]}" if sel else ""))
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surf)
        # latar peta
        bg = cairo.LinearGradient(0, 0, 0, H)
        bg.add_color_stop_rgb(0, 0.86, 0.92, 0.95)
        bg.add_color_stop_rgb(1, 0.78, 0.87, 0.93)
        ctx.rectangle(0, 0, MAP_W, H)
        ctx.set_source(bg)
        ctx.fill()
        # scene graph (di-clip ke area peta agar zoom tidak menimpa panel)
        ctx.save()
        ctx.rectangle(0, 0, MAP_W, H)
        ctx.clip()
        build_view(self.layers, kom, p["zoom"], p["cx"], p["cy"], MAP_W, H).draw(ctx, st)
        ctx.restore()
        self._scalebar(ctx, p["zoom"])
        self._panel(ctx, p, vals, bounds, ranking, sel)
        buf = io.BytesIO()
        surf.write_to_png(buf)
        return buf.getvalue()

    def _scalebar(self, ctx, zoom):
        for km in (1, 2, 5, 10, 20, 50):
            px = km / self.kmpu * zoom
            if px >= 60:
                break
        x, y = 22, H - 22
        ctx.rectangle(x - 8, y - 20, px + 16, 34)
        ctx.set_source_rgba(1, 1, 1, 0.75)
        ctx.fill()
        ctx.set_source_rgb(0.15, 0.15, 0.15)
        ctx.set_line_width(2)
        ctx.move_to(x, y - 4); ctx.line_to(x, y); ctx.line_to(x + px, y); ctx.line_to(x + px, y - 4)
        ctx.stroke()
        _text(ctx, x, y - 8, f"{km} km", 9)

    def _panel(self, ctx, p, vals, bounds, ranking, sel):
        kom, met, thn = p["kom"], p["met"], p["thn"]
        label, unit = METRIK[met]
        x0 = MAP_W
        ctx.rectangle(x0, 0, W - x0, H)
        ctx.set_source_rgb(0.98, 0.98, 0.96)
        ctx.fill()
        ctx.set_source_rgb(0.8, 0.8, 0.75)
        ctx.set_line_width(1)
        ctx.move_to(x0, 0); ctx.line_to(x0, H)
        ctx.stroke()
        x = x0 + 16
        _text(ctx, x, 30, f"{KOMODITAS[kom].upper()} KABUPATEN JEMBER", 12, True)
        _text(ctx, x, 46, "Distribusi per kecamatan", 9, color=(0.4, 0.4, 0.4))

        tot = self.data.total(kom, thn)
        tl = "Total kab."
        top, low = ranking[0], ranking[-1]
        rows = [("Komoditas", KOMODITAS[kom]), ("Metrik", f"{label} ({unit})"), ("Tahun", str(thn)),
                (tl, fmt(tot, met)), ("Tertinggi", f"{top[0]}"), ("Terendah", f"{low[0]}")]
        y = 72
        for k, v in rows:
            _text(ctx, x, y, k, 9, color=(0.4, 0.4, 0.4))
            _text(ctx, x + 88, y, v, 9, True)
            y += 16

        # legenda kelas kuantil
        y = 186
        _text(ctx, x, y, f"Legenda ({unit}, kuantil)", 9, True)
        for i in range(4, -1, -1):
            yy = y + 16 + (4 - i) * 16
            ctx.rectangle(x, yy - 9, 14, 11)
            ctx.set_source_rgb(*class_color(kom, i))
            ctx.fill_preserve()
            ctx.set_source_rgb(0.3, 0.3, 0.3)
            ctx.set_line_width(0.6)
            ctx.stroke()
            lo, hi = bounds[i]
            _text(ctx, x + 22, yy, f"{fmt(lo, met)} - {fmt(hi, met)}", 9)

        # ranking 8 teratas
        y = 292
        _text(ctx, x, y, "Peringkat 8 teratas", 9, True)
        vmax = ranking[0][1] or 1.0
        dark = RAMPS[kom][1]
        for i, (n, v) in enumerate(ranking[:8]):
            yy = y + 14 + i * 15
            _text(ctx, x, yy + 8, n, 8, n == sel)
            bw = 80 * v / vmax
            ctx.rectangle(x + 78, yy, bw, 10)
            ctx.set_source_rgb(*dark) if n != sel else ctx.set_source_rgb(0.10, 0.12, 0.30)
            ctx.fill()
            _text(ctx, x + 82 + bw, yy + 8, fmt(v, met), 8, color=(0.3, 0.3, 0.3))

        # tren tahunan (kecamatan terpilih atau total kabupaten)
        years = self.data.years
        series = self.data.trend(kom, sel or None)
        y = 450
        _text(ctx, x, y, f"Tren {label.lower()}: {sel or 'Kabupaten'}", 9, True)
        gx, gy, gw, gh = x + 8, y + 14, 200, 80
        lo, hi = min(series), max(series)
        span = (hi - lo) or 1.0
        pts = [(gx + gw * i / (len(series) - 1), gy + gh - gh * (v - lo) / span * 0.85 - 4) for i, v in enumerate(series)]
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.set_line_width(1)
        ctx.move_to(gx, gy + gh); ctx.line_to(gx + gw, gy + gh)
        ctx.stroke()
        ctx.move_to(*pts[0])
        for q in pts[1:]:
            ctx.line_to(*q)
        ctx.line_to(pts[-1][0], gy + gh)
        ctx.line_to(pts[0][0], gy + gh)
        ctx.close_path()
        ctx.set_source_rgba(*dark, 0.22)
        ctx.fill()
        ctx.move_to(*pts[0])
        for q in pts[1:]:
            ctx.line_to(*q)
        ctx.set_source_rgb(*dark)
        ctx.set_line_width(2)
        ctx.stroke()
        for (qx, qy), t in zip(pts, years):
            ctx.arc(qx, qy, 3.2 if t == thn else 2, 0, 2 * math.pi)
            ctx.set_source_rgb(0.10, 0.12, 0.30) if t == thn else ctx.set_source_rgb(*dark)
            ctx.fill()
            _text(ctx, qx - 10, gy + gh + 11, str(t), 7, color=(0.4, 0.4, 0.4))
        _text(ctx, gx + gw, gy - 3, f"maks {fmt(hi, met)}", 7, color=(0.4, 0.4, 0.4), align="r")

        _text(ctx, x, 604, f"DATA {KOMODITAS[kom].upper()} 2022-2025", 8, True, (0.25, 0.35, 0.22))
        _text(ctx, x, 616, "Produksi per kecamatan (ton)", 8, True, (0.25, 0.35, 0.22))
        _text(ctx, x, 630, "Batas wilayah: GADM v4", 7, color=(0.5, 0.5, 0.5))
