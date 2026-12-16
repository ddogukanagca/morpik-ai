"""Ortak görünüm: yazı tipi ve ikonlar. Ekran mantığı içermez, yalnızca kaynak yükler."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

import ayarlar

_onbellek = {}


def yazi_tipini_yukle(uygulama):
    """Lexend yazı tipini yükleyip tüm uygulamanın varsayılanı yapar.
    Dosya yoksa ya da yüklenemezse sistemin yazı tipi kalır (uygulama yine çalışır)."""
    kimlik = QFontDatabase.addApplicationFont(str(ayarlar.YAZI_TIPI_DOSYASI))
    if kimlik < 0:
        return False
    uygulama.setFont(QFont(ayarlar.YAZI_TIPI_ADI, ayarlar.YAZI_BOYUTU))
    return True


def ikon(ad, renk="#ECE8F5", boyut=20):
    """Material SVG ikonunu istenen renk ve boyutta QIcon olarak verir.
    Dosya yoksa boş ikon döner (düğme yine çalışır). Aynı ikon bir kez çizilir."""
    anahtar = (ad, renk, boyut)
    if anahtar not in _onbellek:
        yol = ayarlar.IKON_KLASORU / f"{ad}.svg"
        if not yol.exists():
            return QIcon()
        # İkonlar tek renksiz yoldan oluşur; rengi yola yazarak boyarız.
        svg = yol.read_text(encoding="utf-8").replace("<path ", f'<path fill="{renk}" ')
        resim = QPixmap(boyut, boyut)
        resim.fill(Qt.transparent)
        boyaci = QPainter(resim)
        QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(boyaci)
        boyaci.end()
        _onbellek[anahtar] = QIcon(resim)
    return _onbellek[anahtar]
