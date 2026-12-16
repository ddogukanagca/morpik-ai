"""Ekrandaki token çubuğu ve tıklayınca açılan ayrıntı penceresi."""
from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

import ayarlar
from core import cubuk, konum_kaydi


class EkranCubugu(QWidget):
    """Sohbet açıkken balonun yanında duran dikey çubuk. Tıklayınca ayrıntı istenir."""
    tiklandi = Signal()

    GENISLIK = 8
    YUKSEKLIK = 22

    def __init__(self):
        super().__init__()
        # Ayrı pencere değil: sohbet balonunun içinde, Gönder butonunun yanında durur.
        self.setFixedSize(self.GENISLIK, self.YUKSEKLIK)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Token kullanımı (ayrıntı için tıkla)")
        self._renk = cubuk.cubuk_rengi(0)

    def oran_ayarla(self, oran):
        self._renk = cubuk.cubuk_rengi(oran)
        self.update()

    def paintEvent(self, olay):
        b = QPainter(self)
        b.setRenderHint(QPainter.Antialiasing, False)
        b.fillRect(self.rect(), QColor(self._renk))   # koyu balonda çerçeve gerekmez, düz renk yeter

    def mouseReleaseEvent(self, olay):
        if olay.button() == Qt.LeftButton:
            self.tiklandi.emit()


class TokenDetay(QWidget):
    """Çubuğa basınca açılan küçük pencere. Dışına tıklayınca kapanır (Qt.Popup)."""

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setStyleSheet(
            f"QWidget {{ background: {ayarlar.RENK_ZEMIN}; color: #ECE8F5; }}"
            f"QWidget#kutu {{ border: 2px solid {ayarlar.RENK_VURGU}; }}"
        )
        self.setObjectName("kutu")
        self._metin = QLabel()
        self._metin.setTextFormat(Qt.RichText)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(12, 10, 12, 10)
        duzen.addWidget(self._metin)

    def goster(self, o, konum, ekran_alani):
        """o: core.token_istatistik.ozet() sözlüğü. konum: tercih edilen sol üst köşe (ekran
        koordinatı). ekran_alani: (sol, üst, genişlik, yükseklik); kutu bunun içinde kalır."""
        def sayi(n):
            return f"{n:,}".replace(",", ".")

        kalan = o["kalan_mesaj_tahmini"]
        kalan_metin = f"≈ {sayi(kalan)} mesaj" if kalan is not None else "henüz bilinmiyor"
        self._metin.setText(
            f"<b style='color:{ayarlar.RENK_VURGU_ACIK}'>Token kullanımı</b><br><br>"
            f"Son cevap: {sayi(o['son_giris'])} giriş + {sayi(o['son_cikis'])} çıkış<br>"
            f"Bu oturum: {sayi(o['oturum_toplam'])} token ({o['oturum_cagri']} çağrı)<br>"
            f"Bugün: {sayi(o['bugun_toplam'])} token ({o['bugun_cagri']} çağrı)<br><br>"
            f"<b>Tahmin</b><br>"
            f"Günlük bütçe: {sayi(o['butce'])} token (%{round(o['oran'] * 100)} kullanıldı)<br>"
            f"Kalan hak: {kalan_metin}<br>"
            f"<span style='color:#9A94AD'>Google ücretsiz sınırı bildirmediği için<br>"
            f"bu bütçe tahminidir; ayarlar.py'den değişir.</span>"
        )
        self.adjustSize()
        sol, ust, gen, yuk = ekran_alani
        x, y = konum_kaydi.ekrana_sigdir(konum.x(), konum.y(), self.width(), self.height(), ekran_alani)
        self.move(x, y)
        self.show()
