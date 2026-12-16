"""Arama motoru: BM25 (kelime) + gömme (anlam) + RRF (birleştirme). Ekranı bilmez.

Akış:  soru -> [BM25 sıralaması] \
                                  > RRF ile birleştir -> en iyi N kesit (+ röntgen bilgisi)
       soru -> [anlam sıralaması] /
Anlam araması kullanılamazsa (vektör yok, internet/kota sorunu) kelime aramasına düşer ve nedenini söyler.
"""
from dataclasses import dataclass

import ayarlar
from core.arama import rrf
from core.arama.bm25 import BM25
from core.arama.gomme import GommeHatasi, nokta_carpimi, vektore
from core.arama.metin_isleme import kelimelere_ayir

ADAY_SAYISI = 50   # her yöntemden RRF'e girecek en iyi kesit sayısı


@dataclass
class Sonuc:
    """Tek bir bulunan kesit ve NEDEN bulunduğunun bilgisi (Faz 7'deki röntgen paneli için)."""
    kesit: object
    rrf_skoru: float
    kelime_sirasi: int | None = None     # BM25 sıralamasında kaçıncı (1 = en iyi); None = bulunamadı
    kelime_skoru: float | None = None
    anlam_sirasi: int | None = None
    anlam_skoru: float | None = None     # kosinüs benzerliği (-1..1)


@dataclass
class AramaBilgisi:
    anlam_kullanildi: bool = False
    neden: str = ""                      # anlam araması yapılamadıysa sebebi
    kesit_sayisi: int = 0
    gomulu_kesit_sayisi: int = 0


class AramaMotoru:
    def __init__(self, depo, gomme=None):
        """gomme: GommeSaglayici ya da None (None ise yalnız kelime araması yapılır)."""
        self.depo = depo
        self.gomme = gomme
        self.bilgi = AramaBilgisi()
        self._onbellek = {}   # alan_id -> (imza, kesitler, bm25)

    def _indeks(self, alan_id):
        """Alanın kesitlerini ve BM25 indeksini döndürür. Dosyalar değişmediyse yeniden kurmaz."""
        imza = self.depo.icerik_surumu()
        kayit = self._onbellek.get(alan_id)
        if kayit and kayit[0] == imza:
            return kayit[1], kayit[2]
        kesitler = self.depo.kesitleri_getir(alan_id)
        bm = BM25([kelimelere_ayir(k.metin) for k in kesitler])
        self._onbellek[alan_id] = (imza, kesitler, bm)
        return kesitler, bm

    def ara(self, alan_id, sorgu, adet=None, anlam=True):
        adet = ayarlar.ARAMA_SONUC_SAYISI if adet is None else max(0, adet)
        kesitler, bm = self._indeks(alan_id)
        self.bilgi = AramaBilgisi(kesit_sayisi=len(kesitler))
        if not kesitler or not sorgu.strip():
            return []

        # 1) Kelime araması
        kelime = bm.en_iyi(kelimelere_ayir(sorgu), ADAY_SAYISI)          # [(indeks, skor)]
        kelime_sira = {i: (s, skor) for s, (i, skor) in enumerate(kelime, start=1)}

        # 2) Anlam araması (olabiliyorsa)
        anlam_sira = {}
        if anlam:
            anlam_sira = self._anlam_ara(alan_id, kesitler, sorgu)

        # 3) RRF ile birleştir (listeler: en iyiden başlayan kesit indeksleri)
        listeler = [[i for i, _ in kelime]]
        if anlam_sira:
            listeler.append(sorted(anlam_sira, key=lambda i: anlam_sira[i][0]))
        sonuclar = []
        for i, skor in rrf.birlestir(listeler)[:adet]:
            ks, ksk = kelime_sira.get(i, (None, None))
            asr, ask = anlam_sira.get(i, (None, None))
            sonuclar.append(Sonuc(kesitler[i], skor, ks, ksk, asr, ask))
        return sonuclar

    def _anlam_ara(self, alan_id, kesitler, sorgu):
        """{kesit_indeksi: (sıra, benzerlik)} döndürür; yapılamazsa boş sözlük ve self.bilgi.neden dolu."""
        if self.gomme is None:
            self.bilgi.neden = "Gömme sağlayıcısı yok; yalnız kelime araması yapıldı."
            return {}
        vektorler = self.depo.gommeleri_getir(alan_id, self.gomme.model)
        self.bilgi.gomulu_kesit_sayisi = len(vektorler)
        if not vektorler:
            self.bilgi.neden = "Dosyaların anlam vektörleri henüz çıkarılmamış; yalnız kelime araması yapıldı."
            return {}
        try:
            sorgu_vektoru = self.gomme.gom([sorgu], "sorgu")[0]
        except GommeHatasi as e:
            self.bilgi.neden = f"{e} Yalnız kelime araması yapıldı."
            return {}
        benzerlikler = []
        for i, k in enumerate(kesitler):
            bayt = vektorler.get(k.kimlik)
            # vektörü henüz çıkmamış (ya da eski boyutta kalmış) kesitler anlam sıralamasına girmez
            if bayt is not None and len(bayt) == 4 * len(sorgu_vektoru):
                benzerlikler.append((i, nokta_carpimi(sorgu_vektoru, vektore(bayt))))
        if not benzerlikler:
            self.bilgi.neden = "Anlam vektörleri eski boyutta; yeniden çıkarılmalı. Yalnız kelime araması yapıldı."
            return {}
        benzerlikler.sort(key=lambda x: (-x[1], x[0]))
        self.bilgi.anlam_kullanildi = True
        eski = sum(1 for bayt in vektorler.values() if len(bayt) != 4 * len(sorgu_vektoru))
        self.bilgi.gomulu_kesit_sayisi = len(benzerlikler)
        if eski:
            self.bilgi.neden = f"{eski} kesitin anlam vektörü eski boyutta; yeniden çıkarılmalı."
        return {i: (sira, skor) for sira, (i, skor) in enumerate(benzerlikler[:ADAY_SAYISI], start=1)}
