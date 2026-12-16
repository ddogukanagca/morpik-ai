"""Henüz vektörü çıkarılmamış kesitleri gömüp veritabanına yazar. Ekranı bilmez.

Neden ayrı bir adım? Dosya eklemek internet gerektirmesin; Google yavaşken ya da kota doluyken
bile dosya eklenebilsin. Vektörler sonradan, parça parça çıkarılır ve bir kez saklanır
(aynı metin için bir daha istek atılmaz).
"""
from dataclasses import dataclass

import ayarlar
from core.gomme import GommeHatasi, baytlara


@dataclass
class GommeDurumu:
    yeni_gomulen: int      # bu çağrıda vektörü çıkarılan kesit sayısı
    kalan: int             # hâlâ vektörsüz kalan kesit sayısı
    hata: str | None = None


def eksikleri_gom(depo, saglayici, alan_id, toplu=None):
    """Alandaki vektörsüz kesitleri gömer. Hata olursa durur; o ana kadarkiler zaten kaydedilmiştir."""
    toplu = toplu or ayarlar.GOMME_TOPLU
    eksik = depo.gommesiz_kesitler(alan_id, saglayici.model, saglayici.boyut)
    gomulen = 0
    for i in range(0, len(eksik), toplu):
        parti = eksik[i:i + toplu]
        try:
            vektorler = saglayici.gom([metin for _, metin in parti], "belge")
        except GommeHatasi as e:
            return GommeDurumu(gomulen, len(eksik) - gomulen, str(e))
        if len(vektorler) != len(parti):
            return GommeDurumu(gomulen, len(eksik) - gomulen,
                               "Gömme sağlayıcısı beklenenden farklı sayıda vektör döndürdü.")
        depo.gomme_kaydet(saglayici.model, [(kid, baytlara(v)) for (kid, _), v in zip(parti, vektorler)])
        gomulen += len(parti)
    return GommeDurumu(gomulen, 0)
