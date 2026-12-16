"""Anlam vektörlerini arka planda çıkaran iş parçacığı."""
from PySide6.QtCore import QThread

import ayarlar
from core.arama import gommeleme


class GommeIsi(QThread):
    """Bir alanın eksik vektörlerini çıkarır. Sohbet cevabı beklenirken yeni istek atmaz (aynı
    ücretsiz kotayı kullanıyorlar, öncelik sohbette)."""

    def __init__(self, depo, gomme, alan_id, sohbet_mesgul):
        super().__init__()
        self._depo, self._gomme, self._alan_id = depo, gomme, alan_id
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
                self._depo, self._gomme, self._alan_id, izin=self._izin)
        except Exception:      # arka plan işi uygulamayı düşürmesin; arama kelimeyle sürer
            self.durum = None
