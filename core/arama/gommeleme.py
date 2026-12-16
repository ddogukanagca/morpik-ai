"""Henüz vektörü çıkarılmamış kesitleri gömüp veritabanına yazar. Ekranı bilmez.

Neden ayrı bir adım? Dosya eklemek internet gerektirmesin; Google yavaşken ya da kota doluyken
bile dosya eklenebilsin. Vektörler sonradan, parça parça çıkarılır ve bir kez saklanır
(aynı metin için bir daha istek atılmaz).
"""
import time
from dataclasses import dataclass

import ayarlar
from core.arama.gomme import GommeHatasi, baytlara


@dataclass
class GommeDurumu:
    yeni_gomulen: int      # bu çağrıda vektörü çıkarılan kesit sayısı
    kalan: int             # hâlâ vektörsüz kalan kesit sayısı
    hata: str | None = None
    kota_doldu: bool = False


class Soguma:
    """Kota dolunca bir süre arka planda yeniden denememek için."""

    def __init__(self, sure_sn, saat=time.monotonic):
        self._sure, self._saat, self._bitis = sure_sn, saat, None

    def baslat(self):
        self._bitis = self._saat() + self._sure

    def hazir(self):
        return self._bitis is None or self._saat() >= self._bitis


def eksikleri_gom(depo, saglayici, alan_id, toplu=None, izin=None):
    """Alandaki vektörsüz kesitleri gömer. Hata olursa durur; o ana kadarkiler zaten kaydedilmiştir.
    izin: her istekten önce çağrılır (bekletebilir); False dönerse iş yarıda bırakılır."""
    toplu = toplu or ayarlar.GOMME_TOPLU
    eksik = depo.gommesiz_kesitler(alan_id, saglayici.model, saglayici.boyut)
    gomulen = 0
    for i in range(0, len(eksik), toplu):
        parti = eksik[i:i + toplu]
        if izin and not izin():
            break
        try:
            vektorler = saglayici.gom([metin for _, metin in parti], "belge")
        except GommeHatasi as e:
            return GommeDurumu(gomulen, len(eksik) - gomulen, str(e), e.kota_doldu)
        if len(vektorler) != len(parti):
            return GommeDurumu(gomulen, len(eksik) - gomulen,
                               "Gömme sağlayıcısı beklenenden farklı sayıda vektör döndürdü.")
        depo.gomme_kaydet(saglayici.model, [(kid, baytlara(v)) for (kid, _), v in zip(parti, vektorler)])
        gomulen += len(parti)
    return GommeDurumu(gomulen, len(eksik) - gomulen)
