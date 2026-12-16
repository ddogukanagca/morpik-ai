"""Bulunanlar arasındaki birebir aynı dosyaları tek sonuçta toplar. Ekranı bilmez, yalnız okur.

"Birebir aynı" = içeriğin parmak izi (sha256) aynı; adı farklı olabilir.
"""
import os
from collections import Counter

import ayarlar
from core.dosya.dosya_okuyucu import ozet_hesapla
from core.dosya.klasor_tarama import bulutta_mi

def _boyut(bulunan):
    """Karşılaştırılabilecek dosyanın boyutu; klasör, boş, dev ya da erişilemeyen dosyada None."""
    if bulunan.klasor_mu:
        return None
    try:
        durum = os.stat(bulunan.yol)
    except OSError:
        return None
    if bulutta_mi(durum):
        return None
    return durum.st_size if 0 < durum.st_size <= ayarlar.KOPYA_EN_FAZLA_MB * 1024 * 1024 else None


def grupla(bulunanlar):
    """Sırayı koruyarak döndürür; aynı dosyanın sonrakileri ilkinin `kopyalar` listesine girer."""
    tek_yol = {}
    for b in bulunanlar:            # iç içe iki klasör eklenince aynı yol iki kez gelir
        tek_yol.setdefault(os.path.normcase(os.path.normpath(b.yol)), b)
    bulunanlar = list(tek_yol.values())
    boyutlar = [_boyut(b) for b in bulunanlar]
    ayni_boyda = Counter(b for b in boyutlar if b is not None)
    sonuc, ilkler = [], {}
    for bulunan, boyut in zip(bulunanlar, boyutlar):
        anahtar = None
        if boyut is not None and ayni_boyda[boyut] > 1:   # tek boyuttaki dosyayı okumaya gerek yok
            try:
                anahtar = ozet_hesapla(bulunan.yol)
            except OSError:
                pass
        ilk = ilkler.get(anahtar) if anahtar else None
        if ilk is None:
            sonuc.append(bulunan)
            if anahtar:
                ilkler[anahtar] = bulunan
        else:
            konum = bulunan.konum if bulunan.ad == ilk.ad else f"{bulunan.konum} › {bulunan.ad}"
            ilk.kopyalar.append((bulunan.yol, konum))
    return sonuc
