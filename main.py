"""Başlangıç noktası: parçaları birbirine bağlar, iş yapmaz."""
import os
import sqlite3
import sys

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication

import ayarlar
from core.model.akilli_mod import AkilliMod
from core.arama.motor import AramaMotoru
from core.model.ollama import OllamaGomme, OllamaSaglayici
from core.model.sohbet import Sohbet
from core.veritabani import Depo
from ui.gorunum import yazi_tipini_yukle
from ui.maskot_penceresi import MaskotPenceresi
from ui.sohbet_balonu import SohbetBalonu
from ui.tamir_penceresi import TamirPenceresi
from ui.tepsi import tepsi_olustur


def sohbeti_hazirla():
    """Sohbeti kurar. Veritabanı açılmazsa çökmez; balon hatayı gösterir.
    Ollama kapalıysa ya da model inmemişse Morpik yine dosyaları bulup gösterir."""
    try:
        depo = Depo(ayarlar.VERITABANI)
        akilli = AkilliMod(AramaMotoru(depo, OllamaGomme()))
        sohbet = Sohbet(OllamaSaglayici(), depo=depo, akilli=akilli, yalniz_dosyadan=True)
        sohbet.yeni_sohbet(depo.bos_alan())      # her açılış boş bir sohbetle başlar
        return sohbet, None
    except (sqlite3.Error, RuntimeError, OSError) as e:
        return None, f"Veritabanı açılamadı: {e}"


def main():
    uygulama = QApplication(sys.argv)
    # Maskot gizlenince pencere kalmaz; yine de tepsi simgesi uygulamayı açık tutar.
    uygulama.setQuitOnLastWindowClosed(False)
    # İki Morpik aynı hafızaya aynı anda yazmasın: ikinci açılış sessizce kapanır.
    ayarlar.VERI_KLASORU.mkdir(parents=True, exist_ok=True)
    kilit = QLockFile(str(ayarlar.VERITABANI) + ".kilit")
    if not kilit.tryLock(200):
        print("Morpik zaten açık (görev çubuğunun sağındaki simgelere bak).")
        return
    yazi_tipini_yukle(uygulama)   # Lexend; dosya yoksa sistem yazı tipi kalır

    maskot = MaskotPenceresi()
    tepsi = tepsi_olustur(maskot, uygulama)  # değişkende tutulmazsa silinir
    sohbet, hata = sohbeti_hazirla()
    balon = SohbetBalonu(sohbet, hata)
    tamir = TamirPenceresi(OllamaSaglayici())    # dosya hafızasından bağımsız çalışır

    def tamiri_ac():
        balon.hide()
        tamir.goster()

    def balon_ac_kapat():
        balon.ac_kapat(maskot, maskot.ekran_alani())

    maskot.kapat_istendi.connect(uygulama.quit)
    maskot.sohbet_istendi.connect(balon_ac_kapat)
    maskot.gizlendi.connect(balon.hide)
    balon.tamir_istendi.connect(tamiri_ac)
    maskot.tasindi.connect(lambda: balon.isVisible() and balon.maskotu_izle(maskot, maskot.ekran_alani(), yumusak=True))

    maskot.show()

    kod = uygulama.exec()
    tepsi.hide()
    balon.hide()
    tamir.hide()
    maskot.hide()
    durdu = [tamir.kapanis(), balon.kapanis()]     # ikisine de "dur" denmeli
    if not all(durdu):
        # Google'dan hâlâ yanıt bekleniyor. Çalışan bir iş parçacığı varken normal kapanış Qt'yi
        # çökertir; süreci doğrudan bitiriyoruz (SQLite yarım yazmaya karşı kendini korur).
        os._exit(kod)
    if sohbet and sohbet.depo:
        sohbet.depo.kapat()
    sys.exit(kod)


if __name__ == "__main__":
    main()
