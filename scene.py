"""Hierarchical Modeling / Scene Graph.

Tiap Node punya transformasi lokal (translasi, rotasi, skala) relatif terhadap induknya;
saat menggambar, transformasi induk diwariskan ke anak lewat ctx.save()/restore().

Root
└─ View                (translate ke tengah layar + scale = zoom)
   └─ Pan              (translate = -pusat peta)
      ├─ Layer Warna       -> FillNode x31        (translate ke centroid kecamatan)
      ├─ Layer Simbol      -> SymbolGroup x31     (clip ke poligon kecamatan)
      │                       └─ Symbol x12       (translate, rotate, scale + goyang angin)
      ├─ Layer Sorot       -> HighlightNode x31   (hanya tergambar bila terpilih)
      └─ Layer Label       -> LabelNode x31       (skala 1/zoom: ukuran teks tetap di layar)
"""
import math
from dataclasses import dataclass, field

import cairo

from procedural import KOMODITAS, class_color, draw_icon, icon_params

MAX_ICON = 12


@dataclass
class RenderState:
    zoom: float = 1.0
    phase: float = 0.0
    kom: str = "padi"
    mode: str = "both"           # both | warna | simbol
    cls: dict = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    sel: str = ""
    sel_text: str = ""


class Node:
    def __init__(self, name, x=0.0, y=0.0, rot=0.0, sx=1.0, sy=1.0):
        self.name, self.x, self.y, self.rot, self.sx, self.sy = name, x, y, rot, sx, sy
        self.children = []

    def add(self, *nodes):
        self.children.extend(nodes)
        return self

    def transform(self, st):
        return self.rot, self.sx, self.sy

    def draw_self(self, ctx, st):
        pass

    def draw(self, ctx, st):
        rot, sx, sy = self.transform(st)
        ctx.save()
        ctx.translate(self.x, self.y)
        ctx.rotate(rot)
        ctx.scale(sx, sy)
        self.draw_self(ctx, st)
        for c in self.children:
            c.draw(ctx, st)
        ctx.restore()

    def tree(self, depth=0, limit=3):
        lines = ["  " * depth + f"{self.name}"]
        shown = 0
        for c in self.children:
            if depth >= 2 and shown >= limit:
                lines.append("  " * (depth + 1) + f"... (+{len(self.children) - limit} node sejenis)")
                break
            lines += c.tree(depth + 1, limit)
            shown += 1
        return lines


def _path(ctx, rings):
    for r in rings:
        ctx.move_to(*r[0])
        for p in r[1:]:
            ctx.line_to(*p)
        ctx.close_path()
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)


class FillNode(Node):
    """Warna tematik koropleth (kelas kuantil) dengan color blending."""

    def __init__(self, k):
        super().__init__(f"Fill {k.nama}", k.cx, k.cy)
        self.k = k

    def draw_self(self, ctx, st):
        _path(ctx, self.k.rings)
        col = (0.93, 0.92, 0.86) if st.mode == "simbol" else class_color(st.kom, st.cls.get(self.k.nama, 0))
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        ctx.set_line_join(1)
        ctx.set_source_rgba(0.22, 0.27, 0.22, 0.85)
        ctx.set_line_width(1.0 / st.zoom)
        ctx.stroke()


class Symbol(Node):
    def __init__(self, kom, idx, pos, seed):
        super().__init__(f"Simbol {idx}", pos[0], pos[1] + 4.5)
        self.kom, self.idx = kom, idx
        self.p = icon_params(kom, seed)
        self.visible = True

    def transform(self, st):
        sway = 0.12 * math.sin(2 * math.pi * (st.phase + self.p["ph"]))
        return self.p["rot"] + sway * 0.6, 1.0, 1.0

    def draw_self(self, ctx, st):
        pass  # digambar oleh SymbolGroup agar bisa dilewati bila di luar jumlah


class SymbolGroup(Node):
    """Kumpulan simbol komoditas satu kecamatan. Jumlah simbol sebanding dengan nilai metrik."""

    def __init__(self, k, kom):
        super().__init__(f"Simbol {k.nama}", k.cx, k.cy)
        self.k = k
        for i, pos in enumerate(k.cands[:MAX_ICON]):
            self.add(_IconNode(kom, i, pos, int(k.kode) * 31 + i))

    def draw_self(self, ctx, st):
        if st.mode == "warna":
            return
        _path(ctx, self.k.rings)
        ctx.clip()  # clipping: ikon tidak boleh keluar dari batas kecamatan

    def draw(self, ctx, st):
        if st.mode == "warna" or st.counts.get(self.k.nama, 0) == 0:
            return
        super().draw(ctx, st)


class _IconNode(Symbol):
    def draw(self, ctx, st):
        if self.idx < st.counts.get(self._owner, 0):
            super().draw(ctx, st)

    def draw_self(self, ctx, st):
        draw_icon(ctx, self.kom, self.p, 0.15 * math.sin(2 * math.pi * (st.phase + self.p["ph"])))


class HighlightNode(Node):
    def __init__(self, k):
        super().__init__(f"Sorot {k.nama}", k.cx, k.cy)
        self.k = k

    def draw(self, ctx, st):
        if st.sel == self.k.nama:
            super().draw(ctx, st)

    def draw_self(self, ctx, st):
        _path(ctx, self.k.rings)
        ctx.set_source_rgba(1, 1, 1, 0.18)
        ctx.fill_preserve()
        ctx.set_line_join(1)
        ctx.set_source_rgba(1, 1, 1, 0.95)
        ctx.set_line_width(4.5 / st.zoom)
        ctx.stroke_preserve()
        ctx.set_source_rgb(0.10, 0.12, 0.30)
        ctx.set_line_width(2.0 / st.zoom)
        ctx.stroke()


class LabelNode(Node):
    def __init__(self, k):
        super().__init__(f"Label {k.nama}", k.cx, k.cy)
        self.k = k

    def transform(self, st):
        return 0.0, 1.0 / st.zoom, 1.0 / st.zoom  # teks selalu berukuran tetap di layar

    def draw_self(self, ctx, st):
        n = self.k.nama
        sel = st.sel == n
        if not sel and self.k.bw * st.zoom < len(n) * 5.6 + 10:
            return
        ctx.select_font_face("DejaVu Sans", 0, 1 if sel else 0)
        ctx.set_font_size(10)
        ext = ctx.text_extents(n)
        ctx.move_to(-ext.width / 2 - ext.x_bearing, 3)
        ctx.text_path(n)
        ctx.set_source_rgba(1, 1, 1, 0.9)
        ctx.set_line_width(3)
        ctx.set_line_join(1)
        ctx.stroke_preserve()
        ctx.set_source_rgb(0.12, 0.12, 0.12)
        ctx.fill()
        if sel and st.sel_text:
            ctx.set_font_size(9)
            e2 = ctx.text_extents(st.sel_text)
            ctx.move_to(-e2.width / 2 - e2.x_bearing, 15)
            ctx.text_path(st.sel_text)
            ctx.set_source_rgba(1, 1, 1, 0.9)
            ctx.set_line_width(3)
            ctx.stroke_preserve()
            ctx.set_source_rgb(0.10, 0.12, 0.30)
            ctx.fill()


def build_layers(kecs, kom_default="padi"):
    """Bangun lapisan statis. Simbol dibuat untuk tiap komoditas (satu grup per kecamatan per komoditas)."""
    fills = Node("Layer Warna").add(*[FillNode(k) for k in kecs])
    sym_layers = {}
    for kom in KOMODITAS:
        layer = Node(f"Layer Simbol {kom}")
        for k in kecs:
            g = SymbolGroup(k, kom)
            for c in g.children:
                c._owner = k.nama
            layer.add(g)
        sym_layers[kom] = layer
    hi = Node("Layer Sorot").add(*[HighlightNode(k) for k in kecs])
    lab = Node("Layer Label").add(*[LabelNode(k) for k in kecs])
    return fills, sym_layers, hi, lab


def build_view(layers, kom, zoom, cx, cy, map_w, map_h):
    fills, sym_layers, hi, lab = layers
    pan = Node("Pan", -cx, -cy).add(fills, sym_layers[kom], hi, lab)
    view = Node("View", map_w / 2, map_h / 2, 0.0, zoom, zoom).add(pan)
    return Node("Root").add(view)
