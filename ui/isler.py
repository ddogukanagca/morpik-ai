"""Arka plan işleri (thread). Uzun süren her şey burada çalışır; pencere donmaz.

CevapIsi: cevabı yazar. DosyaIsi: elle eklenen dosyayı okur.
IndeksIsi: klasörleri tarar ve okur. GommeIsi: anlam vektörlerini çıkarır.
TamirIsi: kod tamiri ajanını çalıştırır.
"""
import threading
import time
from pathlib import Path

from PySide6.QtCore import QThread, Signal

import ayarlar
from core import yerel_cevap
from core.arama import gommeleme
from core.dosya import indeksleme
from core.dosya.dosya_okuyucu import DosyaHatasi
from core.tools import ajan


class CevapIsi(QThread):
    """Modelden cevap beklemek saniyeler sürer. Bunu ana (ekran) iş parçacığında yapsaydık
    pencere donardı. O yüzden ayrı bir iş parçacığında (thread) çalışır, parçaları sinyalle yollar."""
    parca_geldi = Signal(str)

    def __init__(self, sohbet, metin):
        super().__init__()
        self._sohbet = sohbet
        self._metin = metin

    def run(self):
        akis = self._sohbet.gonder(self._metin)
        try:
            for parca in akis:
                if self.isInterruptionRequested():   # uygulama kapanıyor
                    break
                self.parca_geldi.emit(parca)
        except Exception as e:  # beklenmedik bir şey olsa da sessizce kaybolmasın
            self.parca_geldi.emit(f"\n[Beklenmedik hata: {type(e).__name__}]")
        finally:
            akis.close()


class DosyaIsi(QThread):
    """Büyük bir PDF okumak birkaç saniye sürebilir; pencere donmasın diye ayrı iş parçacığında çalışır."""
    sonuc_geldi = Signal(str)

    def __init__(self, depo, alan_id, yollar):
        super().__init__()
        self._depo, self.alan_id, self._yollar = depo, alan_id, yollar

    def run(self):
        for yol in self._yollar:
            if self.isInterruptionRequested():
                return
            try:
                s = indeksleme.dosya_ekle(self._depo, self.alan_id, yol)
                self.sonuc_geldi.emit(indeksleme.ekleme_mesaji(s))
            except DosyaHatasi as e:
                self.sonuc_geldi.emit(str(e))
            except Exception as e:  # beklenmedik bir şey olsa da uygulama çökmesin
                self.sonuc_geldi.emit(f"{Path(yol).name} eklenemedi ({type(e).__name__}).")


class IndeksIsi(QThread):
    tarandi = Signal()                 # adlar hazır: artık ada göre aranabilir
    ilerleme = Signal(int, int)        # içi okunan dosya: kaçıncı, toplam

    def __init__(self, depo, alan_id, en_eski_sn=None):
        super().__init__()
        self._depo, self.alan_id, self._en_eski = depo, alan_id, en_eski_sn
        self.hata = None
        self.durum = None              # bitince IndeksDurumu
        self._son_bildirim = 0

    def _bildir(self, sira, toplam):
        self.msleep(5)                 # ekran iş parçacığı da nefes alsın
        if time.monotonic() - self._son_bildirim > 0.3:
            self._son_bildirim = time.monotonic()
            self.ilerleme.emit(sira, toplam)

    def run(self):
        try:
            yerel_cevap.klasorleri_yenile(self._depo, self.alan_id, self._en_eski,
                                          dur=self.isInterruptionRequested)
            self.tarandi.emit()
            self.durum = indeksleme.indeksle(self._depo, self.alan_id, dur=self.isInterruptionRequested,
                                             ilerleme=self._bildir)
        except Exception as e:         # arka plan işi uygulamayı düşürmesin
            self.hata = type(e).__name__


class TamirIsi(QThread):
    """Kod tamiri ajanını çalıştırır. Onay gereken yerde durur ve ekrandan cevap bekler."""
    adim = Signal(str)
    onay_istendi = Signal(object)      # OnayIstegi; cevap onay_ver() ile gelir

    def __init__(self, saglayici, alan, istek, goster):
        super().__init__()
        self._saglayici, self._alan, self._istek = saglayici, alan, istek
        self.goster = goster
        self.sonuc = None              # bitince ajan.Sonuc
        self.hata = None
        self._cevap = False
        self._cevap_geldi = threading.Event()

    def onay_ver(self, evet):
        self._cevap = evet
        self._cevap_geldi.set()

    def _onay(self, istek):
        self._cevap_geldi.clear()
        self.onay_istendi.emit(istek)
        while not self._cevap_geldi.wait(0.1):
            if self.isInterruptionRequested():
                return False
        return self._cevap and not self.isInterruptionRequested()

    def run(self):
        calisan = None
        try:
            calisan = ajan.Ajan(self._saglayici, self._alan, self._onay, bildir=self.adim.emit,
                                dur=self.isInterruptionRequested, goster=self.goster)
            self.sonuc = calisan.calis(self._istek)
        except Exception as e:         # arka plan işi uygulamayı düşürmesin
            self.hata = type(e).__name__
            if calisan is not None:    # o ana kadarki değişiklikler kaybolmasın: "Geri al" çalışsın
                self.sonuc = calisan.sonuc
                self.sonuc.durdu, self.sonuc.aciklama = "hata", f"Beklenmedik hata: {self.hata}"


class GommeIsi(QThread):
    """Bir alanın eksik vektörlerini çıkarır. Sohbet cevabı beklenirken yeni istek atmaz (aynı
    ücretsiz kotayı kullanıyorlar, öncelik sohbette)."""

    def __init__(self, depo, gomme, alan_id, sohbet_mesgul):
        super().__init__()
        self._depo, self._gomme, self.alan_id = depo, gomme, alan_id
        self._sohbet_mesgul = sohbet_mesgul
        self._ilk = True
        self.durum = None      # bitince GommeDurumu

    def _izin(self):
        if not self._ilk:
            self.msleep(ayarlar.GOMME_PARTI_ARASI_MS)
        self._ilk = False
        while self._sohbet_mesgul() and not self.isInterruptionRequested():
            self.msleep(300)
        return not self.isInterruptionRequested()

    def run(self):
        try:
            self.durum = gommeleme.eksikleri_gom(
                self._depo, self._gomme, self.alan_id, izin=self._izin)
        except Exception:      # arka plan işi uygulamayı düşürmesin; arama kelimeyle sürer
            self.durum = None
