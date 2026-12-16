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
        konum = f"{'Slayt' if k.tur == 'pptx' else 'Sayfa'} {k.sayfa}"
    elif k.bas is not None:
        birim = "Paragraf" if k.tur == "docx" else "Satır"
        konum = f"{birim} {k.bas}" if k.bas == k.bit else f"{birim} {k.bas}-{k.bit}"
    else:
        return k.kaynak
    return f"{k.kaynak} · {konum}"


def _uzun_satiri_bol(satir, hedef):
    """Tek satırlık dev metni ~hedef karakterlik parçalara böler. Mümkünse boşluktan keser ve
    komşu parçalar biraz örtüşür: sınırdaki kelime aramada kaybolmasın."""
    ortak = hedef // 8
    parcalar, b = [], 0
    while True:
        son = min(b + hedef, len(satir))
        if son < len(satir):
            bosluk = satir.rfind(" ", b + hedef // 2, son)
            if bosluk != -1:
                son = bosluk
        if satir[b:son].strip():
            parcalar.append(satir[b:son].strip())
        if son >= len(satir):
            return parcalar
        geri = son - ortak
        bosluk = satir.find(" ", geri, son)
        if bosluk != -1:
            b = bosluk + 1
        elif satir[son] == " ":
            b = son + 1       # örtüşme yerinde uzun bir adres/kelime var: onu ikiye bölme
        else:
            b = geri          # hiç boşluk yok (sıkıştırılmış kod): karakterden örtüşerek böl


def satirlari_parcala(satirlar, hedef=None, ust_uste=None, ilk_no=1):
    """Satır listesini ~hedef karakterlik parçalara böler. Döndürür: [(metin, bas_no, bit_no)].

    - Boş satırda (paragraf/fonksiyon arası) kesmeyi tercih eder; çok uzarsa zorla keser.
    - Ardışık parçalar `ust_uste` satır ortak taşır: cümle iki parçanın arasında yarım kalmasın.
      (Ortak satırlar çok uzunsa taşınmaz; yoksa parçalar şişer.)
    - Tek satır hedefin iki katından uzunsa (ör. sıkıştırılmış kod) boşluklardan bölünür;
      parçaların satır numarası o satırın numarasıdır.
    - bas/bit, parçanın metnindeki ilk ve son satırın numarasıdır (baştaki/sondaki boşlar sayılmaz).
    """
    hedef = hedef or ayarlar.PARCA_BOYUTU
    ust_uste = ayarlar.PARCA_UST_USTE_SATIR if ust_uste is None else ust_uste

    sonuc = []
    simdiki = []          # [(metin, no)]
    boyut = 0
    yeni_var = False      # son kesimden beri yeni (boş olmayan) satır eklendi mi?

    def kapat():
        dolu = [j for j, (m, _) in enumerate(simdiki) if m.strip()]
        dilim = simdiki[dolu[0]:dolu[-1] + 1]
        sonuc.append(("\n".join(m for m, _ in dilim), dilim[0][1], dilim[-1][1]))

    for no, metin in enumerate(satirlar, start=ilk_no):
        if len(metin) > hedef * 2:
            # Uzun satırın parçaları başka satırlarla birleştirilmez: her biri ayrı kesit olur.
            if yeni_var:
                kapat()
            sonuc.extend((p, no, no) for p in _uzun_satiri_bol(metin, hedef))
            simdiki, boyut, yeni_var = [], 0, False
            continue
        if simdiki and boyut + len(metin) > hedef * 2:   # eklersek parça şişecek: önce kapat
            if yeni_var:
                kapat()
            simdiki, boyut, yeni_var = [], 0, False
        simdiki.append((metin, no))
        boyut += len(metin) + 1
        yeni_var = yeni_var or bool(metin.strip())
        if boyut >= hedef and (not metin.strip() or boyut >= hedef * 1.5):
            if yeni_var:
                kapat()
            simdiki = simdiki[-ust_uste:] if ust_uste else []
            if sum(len(m) + 1 for m, _ in simdiki) > hedef * 0.4:
                simdiki = []
            boyut = sum(len(m) + 1 for m, _ in simdiki)
            yeni_var = False
    if yeni_var:          # yalnızca bir önceki parçanın tekrarı kaldıysa ekleme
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
