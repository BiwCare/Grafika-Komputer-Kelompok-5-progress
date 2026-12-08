"""Data produksi per kecamatan: baca CSV, hitung metrik, kelas kuantil, format angka."""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "data", "produksi_padi.csv")

METRIK = {
    "produksi": ("Produksi", "ton"),
}


def fmt(v, met=None):
    if float(v).is_integer():
        return f"{int(v):,}".replace(",", ".")
    return f"{v:,.2f}".replace(",", "\0").replace(".", ",").replace("\0", ".")


class Data:
    def __init__(self):
        self.rows = {}  # (komoditas, tahun) -> {kecamatan: produksi}
        with open(CSV, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                key = (r["komoditas"], int(r["tahun"]))
                self.rows.setdefault(key, {})[r["kecamatan"]] = float(r["produksi_ton"])
        self.years = sorted({t for _, t in self.rows})
        self.kom = sorted({k for k, _ in self.rows})

    def values(self, kom, thn):
        return self.rows[(kom, thn)]

    def total(self, kom, thn):
        return sum(self.rows[(kom, thn)].values())

    def trend(self, kom, name=None):
        """Nilai per tahun untuk satu kecamatan, atau total kabupaten bila name kosong."""
        out = []
        for t in self.years:
            if name and name in self.rows[(kom, t)]:
                out.append(self.rows[(kom, t)][name])
            elif not name:
                out.append(self.total(kom, t))
            else:
                out.append(0.0)
        return out


def quantile_classes(values, n=5):
    """Kelas kuantil: kembalikan (batas, kelas per kecamatan, rentang tiap kelas)."""
    vs = sorted(values.values())
    breaks = [vs[min(len(vs) - 1, int(len(vs) * k / n))] for k in range(1, n)]
    cls = {name: sum(1 for b in breaks if v >= b) for name, v in values.items()}
    bounds = [vs[0]] + breaks + [vs[-1]]
    return breaks, cls, [(bounds[i], bounds[i + 1]) for i in range(n)]
