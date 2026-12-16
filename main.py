"""Başlangıç noktası: parçaları birbirine bağlar, iş yapmaz."""
import os
import sqlite3
import sys
from datetime import datetime

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

import ayarlar
from core import iz_gunlugu, token_istatistik
from core.model.akilli_mod import AkilliMod
from core.arama.motor import AramaMotoru
from core.model.gemini_gomme import GeminiGomme
from core.model.gemini_saglayici import GeminiSaglayici
from core.arama.gomme import GommeHatasi
from core.model.saglayici import SaglayiciHatasi
from core.model.sohbet import Sohbet
from core.veritabani import Depo
from ui.gorunum import yazi_tipini_yukle
from ui.maskot_penceresi import MaskotPenceresi
from ui.sohbet_balonu import SohbetBalonu
from ui.token_cubugu import TokenDetay
from ui.tepsi import tepsi_olustur


def sohbeti_hazirla():
    """Sağlayıcıyı kurar. Anahtar yoksa ya da veritabanı açılmazsa çökmez; balon hatayı gösterir."""
    try:
        saglayici = GeminiSaglayici()
        depo = Depo(ayarlar.VERITABANI)
        try:
            gomme = GeminiGomme()
        except GommeHatasi:
            gomme = None      # anlam araması olmadan, yalnız kelime aramasıyla çalışır
        return Sohbet(saglayici, depo=depo, akilli=AkilliMod(AramaMotoru(depo, gomme))), None
    except SaglayiciHatasi as e:
        return None, str(e)
    except (sqlite3.Error, RuntimeError, OSError) as e:
        return None, f"Veritabanı açılamadı: {e}"


def main():
    uygulama = QApplication(sys.argv)
    # Maskot gizlenince pencere kalmaz; yine de tepsi simgesi uygulamayı açık tutar.
    uygulama.setQuitOnLastWindowClosed(False)
    yazi_tipini_yukle(uygulama)   # Lexend; dosya yoksa sistem yazı tipi kalır
    oturum_baslangici = datetime.now().replace(microsecond=0)

    maskot = MaskotPenceresi()
    tepsi = tepsi_olustur(maskot, uygulama)  # değişkende tutulmazsa silinir
    sohbet, hata = sohbeti_hazirla()
    balon = SohbetBalonu(sohbet, hata)
    ekran_cubugu = balon.cubuk   # balonun içinde, Gönder butonunun yanında
    detay = TokenDetay()

    def token_ozeti():
        return token_istatistik.ozet(
            iz_gunlugu.oku(ayarlar.IZ_GUNLUGU), datetime.now(), oturum_baslangici,
            ayarlar.GUNLUK_TOKEN_BUTCESI,
        )

    def cubuklari_yenile():
        oran = token_ozeti()["oran"]
        maskot.cubuk_oranini_ayarla(oran)
        ekran_cubugu.oran_ayarla(oran)

    def detay_ac(kaynak):
        """Ayrıntı penceresini çubuğun yanında açar; çubuk hangi ekrandaysa o ekranın içinde kalır
        (köşedeyse içeri kayar)."""
        detay.goster(
            token_ozeti(),
            kaynak.mapToGlobal(QPoint(kaynak.width() + 6, 0)),
            maskot.ekran_alani(kaynak.screen()),
        )

    def balon_ac_kapat():
        balon.ac_kapat(maskot, maskot.ekran_alani())

    maskot.kapat_istendi.connect(uygulama.quit)
    maskot.sohbet_istendi.connect(balon_ac_kapat)
    maskot.detay_istendi.connect(lambda: detay_ac(maskot))
    ekran_cubugu.tiklandi.connect(lambda: detay_ac(ekran_cubugu))
    balon.cevap_bitti.connect(cubuklari_yenile)

    cubuklari_yenile()   # önceki oturumlardan bugün harcanan token baştan görünsün
    maskot.show()

    kod = uygulama.exec()
    tepsi.hide()
    balon.hide()
    maskot.hide()
    if not balon.kapanis():
        # Google'dan hâlâ yanıt bekleniyor. Çalışan bir iş parçacığı varken normal kapanış Qt'yi
        # çökertir; süreci doğrudan bitiriyoruz (SQLite yarım yazmaya karşı kendini korur).
        os._exit(kod)
    if sohbet and sohbet.depo:
        sohbet.depo.kapat()
    sys.exit(kod)


if __name__ == "__main__":
    main()
