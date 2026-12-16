"""Metni arama için küçük parçalara (kesit) böler ve her kesitin NEREDEN geldiğini saklar.
Ekranı bilmez ve dosya okumaz: metin alır, kesit listesi döndürür."""
from dataclasses import dataclass

import ayarlar


@dataclass
class Kesit:
    metin: str
    kaynak: str                  # dosya adı
    tur: str                     # "pdf", "docx", "metin" ya da "kod"
    sayfa: int | None = None     # PDF için sayfa numarası (1'den başlar)
    bas: int | None = None       # satır (docx'te paragraf) aralığı başı, 1'den başlar
    bit: int | None = None       # aralığın sonu (dahil)
    sira: int = 0                # dosya içindeki sıra
    kimlik: int | None = None    # veritabanındaki numarası (vektörle eşleştirmek için)


def etiket(k):
    """Kaynak kartında görünecek yazı: 'ders.pdf · Sayfa 14', 'parser.py · Satır 42-68'."""
    if k.sayfa is not None:
        konum = f"Sayfa {k.sayfa}"
    elif k.bas is not None:
        birim = "Paragraf" if k.tur == "docx" else "Satır"
        konum = f"{birim} {k.bas}" if k.bas == k.bit else f"{birim} {k.bas}-{k.bit}"
    else:
        return k.kaynak
    return f"{k.kaynak} · {konum}"


def satirlari_parcala(satirlar, hedef=None, ust_uste=None, ilk_no=1):
    """Satır listesini ~hedef karakterlik parçalara böler. Döndürür: [(metin, bas_no, bit_no)].

    - Boş satırda (paragraf/fonksiyon arası) kesmeyi tercih eder; çok uzarsa zorla keser.
    - Ardışık parçalar `ust_uste` satır ortak taşır: cümle iki parçanın arasında yarım kalmasın.
    - Tek satır hedefin iki katından uzunsa (ör. sıkıştırılmış kod) karakterden bölünür;
      parçaların satır numarası o satırın numarasıdır.
    """
    hedef = hedef or ayarlar.PARCA_BOYUTU
    ust_uste = ayarlar.PARCA_UST_USTE_SATIR if ust_uste is None else ust_uste

    # Çok uzun satırları önce parçala: (metin, satır_no, uzun_mu) üçlüleri
    ogeler = []
    for i, satir in enumerate(satirlar, start=ilk_no):
        if len(satir) > hedef * 2:
            for b in range(0, len(satir), hedef):
                ogeler.append((satir[b:b + hedef], i, True))
        else:
            ogeler.append((satir, i, False))

    sonuc = []
    simdiki = []          # [(metin, no)]
    boyut = 0

    def kapat():
        metin = "\n".join(m for m, _ in simdiki).strip("\n")
        if metin.strip():
            sonuc.append((metin, simdiki[0][1], simdiki[-1][1]))

    for metin, no, uzun in ogeler:
        if uzun:
            # Uzun satırın parçaları birleştirilmez: her biri kendi başına bir kesit olur.
            if simdiki:
                kapat()
                simdiki, boyut = [], 0
            simdiki = [(metin, no)]
            kapat()
            simdiki, boyut = [], 0
            continue
        oge = (metin, no)
        simdiki.append(oge)
        boyut += len(metin) + 1
        bos_satir = not metin.strip()
        if boyut >= hedef and (bos_satir or boyut >= hedef * 1.5):
            kapat()
            kuyruk = simdiki[-ust_uste:] if ust_uste else []
            # Üst üste binen satırlar yalnızca boşluksa taşımanın anlamı yok
            simdiki = kuyruk if any(m.strip() for m, _ in kuyruk) else []
            boyut = sum(len(m) + 1 for m, _ in simdiki)
    if simdiki and any(m.strip() for m, _ in simdiki):
        # Son artık yalnızca bir önceki parçanın tekrarıysa ekleme
        if not sonuc or simdiki[-1][1] > sonuc[-1][2]:
            kapat()
    return sonuc


def metin_kesitleri(metin, kaynak, tur):
    """Düz metin/markdown/kod için: satır aralıklı kesitler."""
    parcalar = satirlari_parcala(metin.splitlines())
    return [Kesit(m, kaynak, tur, bas=b, bit=e, sira=i) for i, (m, b, e) in enumerate(parcalar)]


def sayfa_kesitleri(sayfalar, kaynak):
    """PDF için: sayfa metinleri listesi (0. eleman = 1. sayfa). Parça sayfa sınırını aşmaz."""
    kesitler = []
    for no, metin in enumerate(sayfalar, start=1):
        for m, _, _ in satirlari_parcala(metin.splitlines()):
            kesitler.append(Kesit(m, kaynak, "pdf", sayfa=no, sira=len(kesitler)))
    return kesitler


def paragraf_kesitleri(paragraflar, kaynak):
    """Word için: boş olmayan paragrafların listesi. Her paragraf bir 'satır' sayılır."""
    parcalar = satirlari_parcala(paragraflar, ust_uste=1)
    return [Kesit(m, kaynak, "docx", bas=b, bit=e, sira=i) for i, (m, b, e) in enumerate(parcalar)]
