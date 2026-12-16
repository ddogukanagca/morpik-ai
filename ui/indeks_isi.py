"""Klasörleri arka planda tarayıp dosyaların içini okuyan iş parçacığı (pencere donmasın diye)."""
import time

from PySide6.QtCore import QThread, Signal

from core import yerel_cevap
from core.dosya import indeksleme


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
