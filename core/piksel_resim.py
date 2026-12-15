"""SVG piksel resmini (küçük kare parçalardan oluşan) okur. Ekranı bilmez: veri alır, veri döndürür."""
import re
from pathlib import Path

_KARE = re.compile(
    r'<rect\s+x="(\d+)"\s+y="(\d+)"\s+width="(\d+)"\s+height="(\d+)"\s+fill="(#[0-9A-Fa-f]{6})"'
)


def svg_oku(dosya_yolu):
    """SVG dosyasını okur. Döndürür: (genişlik, yükseklik, kareler).
    Her kare: (x, y, genişlik, yükseklik, renk) — hepsi piksel resmindeki birimle."""
    metin = Path(dosya_yolu).read_text(encoding="utf-8")
    kutu = re.search(r'viewBox="0 0 (\d+) (\d+)"', metin)
    if not kutu:
        raise ValueError("SVG içinde viewBox bulunamadı")
    genislik, yukseklik = int(kutu.group(1)), int(kutu.group(2))
    kareler = [
        (int(x), int(y), int(w), int(h), renk)
        for x, y, w, h, renk in _KARE.findall(metin)
    ]
    return genislik, yukseklik, kareler
