"""Procedural modeling: ikon tanaman dibangkitkan dari parameter acak ber-seed, plus palet warna tematik."""
import math
import random

KOMODITAS = {"padi": "Padi", "jagung": "Jagung", "ubi_kayu": "Ubi Kayu"}

# (warna terang, warna gelap) untuk kelas terendah -> tertinggi
RAMPS = {
    "padi": ((0.91, 0.96, 0.80), (0.13, 0.45, 0.22)),
    "jagung": ((0.99, 0.93, 0.68), (0.62, 0.40, 0.04)),
    "ubi_kayu": ((0.93, 0.87, 0.74), (0.42, 0.26, 0.12)),
}


def mix(c1, c2, t):
    """Color blending linear antara dua warna RGB."""
    t = max(0.0, min(1.0, t))
    return tuple(a + (b - a) * t for a, b in zip(c1, c2))


def class_color(kom, i, n=5):
    lo, hi = RAMPS[kom]
    return mix(lo, hi, 0.08 + 0.92 * i / (n - 1))


def icon_params(kom, seed):
    """Parameter bentuk satu ikon (jumlah batang, sudut, panjang) dari seed."""
    rng = random.Random(seed)
    n = rng.randint(4, 6)
    return {"stalks": [(rng.uniform(-0.75, 0.75), rng.uniform(7.5, 10.5)) for _ in range(n)],
            "rot": rng.uniform(-0.15, 0.15), "ph": rng.random()}


def _ellipse(ctx, x, y, rx, ry, rot=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def draw_icon(ctx, kom, p, sway=0.0):
    """Gambar ikon dengan pangkal di (0,0), tinggi sekitar 10 satuan peta.

    Bentuk dan warna ikon berbeda tiap komoditas: padi -> malai hijau-kuning,
    jagung -> tongkol kuning-oranye, ubi kayu -> rumpun daun berjari coklat-hijau.
    """
    ctx.set_line_cap(1)
    # halo semi-transparan agar ikon terbaca di atas warna gelap (compositing)
    ctx.arc(0, -4.5, 6.4, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.fill()
    stalk_rgb = {"padi": (0.35, 0.58, 0.25), "jagung": (0.30, 0.52, 0.20),
                 "ubi_kayu": (0.47, 0.33, 0.16)}[kom]
    tip_rgb = {"padi": (0.90, 0.72, 0.15), "jagung": (0.93, 0.62, 0.09),
               "ubi_kayu": (0.33, 0.48, 0.20)}[kom]
    for a, ln in p["stalks"]:
        a2 = a + sway
        tx, ty = math.sin(a2) * ln * 0.55, -math.cos(a2) * ln
        ctx.move_to(0, 0)
        ctx.curve_to(0, -0.5 * ln, tx * 0.7, -0.8 * ln, tx, ty)
        ctx.set_source_rgb(*stalk_rgb)
        ctx.set_line_width(0.9)
        ctx.stroke()
        side = math.copysign(1, a2 or 1)
        if kom == "padi":
            _ellipse(ctx, tx + 0.8 * side, ty + 0.8, 2.3, 0.85, 0.8 * side)
            ctx.set_source_rgb(*tip_rgb)
            ctx.fill()
        elif kom == "jagung":
            # tongkol: ellipse lebih panjang + garis biji-biji kecil
            _ellipse(ctx, tx, ty + 1.2, 1.6, 3.4, a2 * 0.4)
            ctx.set_source_rgb(*tip_rgb)
            ctx.fill()
            ctx.set_source_rgb(0.55, 0.36, 0.04)
            ctx.set_line_width(0.4)
            for k in range(-1, 2):
                ctx.move_to(tx - 1.1, ty + 1.2 + k * 1.4)
                ctx.line_to(tx + 1.1, ty + 1.2 + k * 1.4)
                ctx.stroke()
        else:  # ubi_kayu: rumpun 3 daun berjari menyebar dari ujung tangkai
            for j, da in enumerate((-0.55, 0.0, 0.55)):
                lobe_a = a2 + da
                lx, ly = tx + math.sin(lobe_a) * 2.6, ty - abs(math.cos(lobe_a)) * 2.6
                _ellipse(ctx, (tx + lx) / 2, (ty + ly) / 2, 1.5, 0.55,
                         math.atan2(ly - ty, lx - tx))
                ctx.set_source_rgb(*tip_rgb)
                ctx.fill()
