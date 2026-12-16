"""Seçilen klasörlerdeki dosyaların İÇİNİ okuyup aranabilir parçalar halinde saklar. Ekranı bilmez.

Yalnız yeni ya da değişmiş dosya okunur (boyutu ve değiştirilme zamanı aynıysa atlanır).
Aynı içerik birkaç yerde duruyorsa bir kez saklanır.
"""
import os
from dataclasses import dataclass

import ayarlar
from core.dosya import dosya_okuyucu
from core.dosya.klasor_tarama import bulutta_mi


@dataclass
class IndeksDurumu:
    okunan: int = 0       # bu çalışmada içi okunan dosya
    okunamayan: int = 0   # bu çalışmada okunamayan (resim PDF, şifreli, bozuk...)


def indekslenecek(oge):
    return (not oge.klasor_mu
            and os.path.splitext(oge.goreli)[1].lower() in dosya_okuyucu.desteklenen_uzantilar())


def indeksle(depo, alan_id, dur=None, ilerleme=None):
    """dur: True dönerse iş yarıda bırakılır. ilerleme(sira, toplam): her okunan dosyadan önce."""
    durum = IndeksDurumu()
    isler = []
    for klasor in depo.klasorleri_listele(alan_id):
        dosyalar = {o.goreli: o for o in depo.klasor_dosyalari(klasor["id"]) if indekslenecek(o)}
        kayitli = depo.icerik_listele(klasor["id"])
        depo.icerik_sil(klasor["id"], [g for g in kayitli if g not in dosyalar])
        for goreli, oge in dosyalar.items():
            eski = kayitli.get(goreli)
            if eski and eski[:2] == (oge.boyut, oge.degisme) and (eski[3] or depo.ozet_var(alan_id, eski[2])):
                continue
            isler.append((klasor, oge))
    for sira, (klasor, oge) in enumerate(isler, start=1):
        if dur and dur():
            return durum
        if ilerleme:
            ilerleme(sira, len(isler))
        _oku(depo, alan_id, klasor, oge, durum)
    depo.yetimleri_sil(alan_id)     # artık hiçbir klasörde olmayan içerik aramadan çıkar
    return durum


def _oku(depo, alan_id, klasor, oge, durum):
    yol = os.path.join(klasor["yol"], oge.goreli)
    ozet, hata = "", ""
    try:
        if bulutta_mi(os.stat(yol)):
            return               # kaydedilmez: dosya bilgisayara inince okunur
        if oge.boyut > ayarlar.MAKS_DOSYA_MB * 1024 * 1024:
            raise dosya_okuyucu.DosyaHatasi(f"{os.path.basename(yol)} çok büyük.")
        ozet = dosya_okuyucu.ozet_hesapla(yol)
        if not depo.ozet_var(alan_id, ozet):
            kesitler = dosya_okuyucu.dosyayi_oku(yol)
            depo.dosya_ekle(alan_id, os.path.basename(yol), kesitler[0].tur, oge.boyut, ozet, kesitler,
                            klasorden=True)
        durum.okunan += 1
    except OSError:               # kilitli ya da o an silinmiş: kaydetme, sonra yeniden denensin
        durum.okunamayan += 1
        return
    except Exception as e:        # bozuk dosya okuyucuyu patlatsa da iş sürsün
        if getattr(e, "gecici", False):     # 7) kilit, eksik paket: kalıcı hata diye saklanmaz
            durum.okunamayan += 1
            return
        hata = str(e) or type(e).__name__
        durum.okunamayan += 1
    depo.icerik_yaz(klasor["id"], oge.goreli, oge.boyut, oge.degisme, ozet, hata)
