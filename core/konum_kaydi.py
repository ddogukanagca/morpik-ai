"""Maskotun ekrandaki son yerini dosyada saklar. Ekranı bilmez."""
import json
from pathlib import Path


def kaydet(dosya, x, y):
    dosya = Path(dosya)
    try:
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_text(json.dumps({"x": int(x), "y": int(y)}), encoding="utf-8")
    except OSError:
        pass             # kilitli/yazılamayan dosya: maskotun yeri yalnız bu sefer hatırlanmaz


def oku(dosya):
    """Kayıtlı (x, y) döner. Dosya yoksa ya da bozuksa None."""
    try:
        veri = json.loads(Path(dosya).read_text(encoding="utf-8"))
        return int(veri["x"]), int(veri["y"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def ekrana_sigdir(x, y, genislik, yukseklik, ekran):
    """Maskotun tamamı ekranın içinde kalsın diye (x, y) değerini düzeltir.
    ekran = (sol, üst, genişlik, yükseklik). Ekran değiştiyse maskot kaybolmaz."""
    sol, ust, e_gen, e_yuk = ekran
    x = max(sol, min(x, sol + e_gen - genislik))
    y = max(ust, min(y, ust + e_yuk - yukseklik))
    return x, y
