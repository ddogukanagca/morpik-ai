"""Ad ile dosya bulma: "vize dosyası nerede?" -> eşleşen dosya ve klasörler. Ekranı bilmez.

Dosyaların içine bakmaz; yalnız adına, bulunduğu klasörlerin adına ve türüne bakar. Model gerekmez.
"""
import os
import re
from dataclasses import dataclass, field

from core.arama.metin_isleme import turkce_kucuk

_SADE = str.maketrans("çğıöşü", "cgiosu")          # dosya adlarında Türkçe harf çoğu zaman yazılmaz
_PARCA = re.compile(r"[a-z]+|\d+")                  # harf ve rakam ayrı: "vize2025" -> vize, 2025
_DEVE_SIRTI = re.compile(r"(?<=[a-zçğıöşü])(?=[A-ZÇĞİÖŞÜ])")
_AY = r"(?:eyl|ekim|kas|aral)"


def sade(metin):
    return turkce_kucuk(metin).translate(_SADE)


def _kelimeler(metin):
    return _PARCA.findall(sade(_DEVE_SIRTI.sub(" ", metin)))


# Sorudaki bu kelimeler bir dosya adını anlatmaz.
_BOS_KELIMELER = frozenset(sade(k) for k in (
    "nerede nerde neredeydi nerededir nereye hangi hangisi hangisinde klasör klasörü klasörde klasörün "
    "klasörünün klasörler altında altındaydı içinde dosya dosyası dosyam dosyayı dosyalar dosyaları "
    "dosyalarım dosyamı dosyasını bul bulur bulabilir misin mısın musun göster gösterir var mı mi mu mü "
    "aç açar ile ilgili olan bana benim şu su bu o ne adlı isimli kayıtlı duruyor lazım istiyorum ve "
    "bir de da ki için hakkında koymuştum kaydetmiştim "
    "nedir nasıl neden niçin kaç kim kimdir hangileri zaman olur yapılır demek midir").split())

# Günlük kelime -> dosya uzantısı
_TUR_ADLARI = {
    "sunum": {"ppt", "pptx"}, "slayt": {"ppt", "pptx"}, "resim": {"jpg", "jpeg", "png"},
    "foto": {"jpg", "jpeg", "png"}, "fotograf": {"jpg", "jpeg", "png"}, "gorsel": {"jpg", "jpeg", "png"},
    "word": {"doc", "docx"}, "excel": {"xls", "xlsx"}, "arsiv": {"zip", "rar"}, "pdf": {"pdf"},
}


def _tur_uzantilari(terim):
    """"pdfi", "resimleri", "sunumu" gibi ekli tür adlarının uzantıları; tür adı değilse boş."""
    for ad, uzantilar in _TUR_ADLARI.items():
        if terim.startswith(ad) and len(terim) - len(ad) <= 5:
            return uzantilar
    return ()


def sorguyu_ayir(soru):
    """Sorudan aranacak terimleri çıkarır. Döndürür: (terimler, klasör soruluyor mu).
    Terim: ("kelime", "vize") ya da ("hafta", "9")."""
    kelimeler = _kelimeler(soru)
    klasor_soruluyor = any(k.startswith("klasor") for k in kelimeler)
    terimler, kullanilan = [], set()
    for i, k in enumerate(kelimeler):                # "9. hafta" ya da "hafta 9"
        if k.startswith("hafta"):
            for j in (i - 1, i + 1):
                if 0 <= j < len(kelimeler) and kelimeler[j].isdigit() and 0 < int(kelimeler[j]) <= 16 \
                        and j not in kullanilan:
                    terimler.append(("hafta", str(int(kelimeler[j]))))
                    kullanilan |= {i, j}
                    break
    for i, k in enumerate(kelimeler):
        if i not in kullanilan and k not in _BOS_KELIMELER and not k.startswith("klasor") \
                and (len(k) > 1 or k.isdigit()):
            if ("kelime", k) not in terimler:
                terimler.append(("kelime", k))
    return terimler, klasor_soruluyor


def haftalar(ad, kisa=True):
    """Dosya adındaki hafta numaraları. "Hafta 9", "9. Hafta", "h9lab", "h910kasm" (9. hafta, 10 Kasım)
    anlaşılır. kisa=False: yalnız "hafta" sözcüklü kalıplar ("2025_H1" klasörü 1. hafta sayılmasın)."""
    sonuc = set()
    for m in re.finditer(r"(?<![a-z\d.])(\d{1,2})(?:\.[ ]*|[ ]+)hafta", sade(ad)):         # "9. Hafta - Süreçler"
        if 1 <= int(m.group(1)) <= 16:
            sonuc.add(int(m.group(1)))
    on_ek = r"(?:hafta|(?<![a-z])h)" if kisa else "hafta"
    for m in re.finditer(rf"{on_ek}[ _\-]*(\d+)({_AY})?", sade(ad)):
        rakam, ay = m.group(1), m.group(2)
        if ay and len(rakam) > 1:       # rakamlar hafta+gün bitişik: "137aralik" -> 13. hafta, 7 Aralık
            for i in range(1, len(rakam)):
                if 1 <= int(rakam[:i]) <= 16 and rakam[i] != "0" and int(rakam[i:]) <= 31:
                    sonuc.add(int(rakam[:i]))
        elif int(rakam) <= 16:
            sonuc.add(int(rakam))
        elif len(rakam) == 2:        # "Hafta45" = 4. ve 5. hafta
            sonuc.update(int(r) for r in rakam)
    return sonuc


def _kelime_puani(terim, sozcukler, en_kisa_on_ek):
    """0 = yok, 1 = kelime tutuyor, 0.6 = yalnız bir kelimenin içinde geçiyor."""
    kok = terim[:5]
    for s in sozcukler:
        if terim.isdigit() or s.isdigit():
            if terim == s:
                return 1.0
        elif s == terim or (len(kok) >= 3 and s.startswith(kok)) \
                or (len(s) >= en_kisa_on_ek and terim.startswith(s)):   # "vizesi" -> "vize"
            return 1.0
    if len(kok) >= 4 and not terim.isdigit() and any(kok in s for s in sozcukler):
        return 0.6                                                       # "labsorulari" içinde "sorul"
    return 0.0


def _harf_farki(a, b, sinir):
    """İki kelime arasında kaç harf hatası var (ekleme, silme, değiştirme, yan yana yer değiştirme).
    `sinir`ı aşınca sinir+1 döner."""
    if abs(len(a) - len(b)) > sinir:
        return sinir + 1
    onceki2, onceki = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        satir = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            satir[j] = min(onceki[j] + 1, satir[j - 1] + 1, onceki[j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                satir[j] = min(satir[j], onceki2[j - 2] + 1)
        if min(satir) > sinir:
            return sinir + 1
        onceki2, onceki = onceki, satir
    return onceki[-1]


def yakin_kelime(terim, sozcukler):
    """Yazım hatası payıyla en yakın kelime; yoksa None. Kısa kelimede tahmin yapılmaz."""
    if len(terim) < 4 or terim.isdigit():
        return None
    sinir = 1 if len(terim) < 8 else 2
    en_iyi, en_az = None, sinir + 1
    for s in sorted(sozcukler):
        if len(s) < 3 or s.isdigit():
            continue
        # Kelimenin başı da denenir: "yetklr" ~ "yetkiler", ek almış adlar ("sureci").
        fark = _harf_farki(terim, s, sinir)
        if s[0] == terim[0]:       # baş harfi farklıysa yalnız tam kelime: "liste" ~ "siste(mleri)" olmasın
            fark = min(fark, _harf_farki(terim, s[:len(terim)], sinir))
        if fark < en_az:
            en_iyi, en_az = s, fark
    return en_iyi


@dataclass
class Bulunan:
    yol: str             # tam yol
    ad: str
    konum: str           # "3.sınıf › linux"
    klasor_mu: bool
    degisme: float = 0
    kopyalar: list = field(default_factory=list)     # birebir aynı diğerleri: [(yol, konum), ...]


@dataclass
class BulmaSonucu:
    bulunanlar: list     # en iyi `adet` kadarı
    toplam: int = 0      # aynı derecede eşleşen kaç öğe var
    eksik: tuple = ()    # en iyi sonuçlarda bile geçmeyen terimler
    duzeltmeler: tuple = ()   # yazım hatası sayılanlar: ((yazılan, adlarda bulunan), ...)


def _hazirla(kok, oge):
    """Öğenin aranacak kelimelerini çıkarır."""
    govde, ad = os.path.split(oge.goreli)
    kok_adi = os.path.basename(os.path.normpath(kok)) or kok
    klasorler = [kok_adi] + [p for p in govde.split(os.sep) if p]
    kok_ad, uzanti = (ad, "") if oge.klasor_mu else os.path.splitext(ad)
    return (Bulunan(os.path.join(kok, oge.goreli), ad, " › ".join(klasorler), oge.klasor_mu, oge.degisme),
            _kelimeler(kok_ad), [s for p in klasorler for s in _kelimeler(p)],
            uzanti.lstrip(".").lower(), haftalar(kok_ad),
            set().union(*(haftalar(p, kisa=False) for p in klasorler)))      # bulunduğu klasörlerin haftaları ("Hafta 9\\sunum.pdf")


def bul(soru, ogeler, adet):
    """ogeler: [(kök klasör, Oge), ...]. En çok terimi tutan öğeler, en iyisi başta.
    adet None ise hepsi döner."""
    terimler, klasor_soruluyor = sorguyu_ayir(soru)
    if not terimler:
        return BulmaSonucu([])
    hazir = [_hazirla(kok, oge) for kok, oge in ogeler]

    def puanla(tur, deger, h, klasorden=False):
        _, ad_sozcukleri, klasor_sozcukleri, uzanti, hafta, ust_hafta = h
        if tur == "hafta":
            if int(deger) in hafta:
                return 1.0
            return 0.8 if klasorden and int(deger) in ust_hafta else 0.0
        if uzanti and uzanti in _tur_uzantilari(deger):
            return 0.9
        return max(_kelime_puani(deger, ad_sozcukleri, 4),
                   0.8 * _kelime_puani(deger, klasor_sozcukleri, 3))

    # Hiçbir adda geçmeyen kelime yazım hatası olabilir: adlardaki en yakın kelimeyle ara.
    sozluk = {s for h in hazir for s in (*h[1], *h[2])}
    duzeltmeler, aranan = [], []
    for tur, deger in terimler:
        if tur == "kelime" and not any(puanla(tur, deger, h) for h in hazir):
            yakin = yakin_kelime(deger, sozluk)
            if yakin:
                duzeltmeler.append((deger, yakin))
                deger = yakin
        aranan.append((tur, deger))

    adaylar = []
    for h in hazir:
        b = h[0]
        puanlar = [puanla(tur, deger, h) for tur, deger in aranan]
        # "hafta 9 sunum": Hafta 9 klasöründeki sunum.pdf de hafta terimini tutar (klasör sözcüğü gibi 0.8) AMA
        # yalnız diğer terim de tutuyorsa; yoksa klasördeki bütün dosyalar sonuca dökülürdü.
        if any(p for (tur, _), p in zip(aranan, puanlar) if tur != "hafta"):
            puanlar = [puanla(tur, deger, h, True) if tur == "hafta" else p
                       for (tur, deger), p in zip(aranan, puanlar)]
        tutan = sum(1 for p in puanlar if p)
        if tutan:
            adaylar.append((tutan, sum(puanlar), b.klasor_mu == klasor_soruluyor, b, puanlar))
    if not adaylar:
        return BulmaSonucu([], 0, tuple(d for _, d in terimler))
    en_cok = max(a[0] for a in adaylar)
    iyi = [a for a in adaylar if a[0] == en_cok]
    if klasor_soruluyor:       # "vize klasörü": eşleşen klasör varsa dosyaları dökme
        iyi = [a for a in iyi if a[3].klasor_mu] or iyi
    # "klasör" sorulduysa klasörler, sorulmadıysa dosyalar önce; sonra puan, sonra en yeni.
    iyi.sort(key=lambda a: (not a[2], -a[1], -a[3].degisme, a[3].yol.lower()))
    eksik = tuple(deger for i, (_, deger) in enumerate(terimler) if not any(a[4][i] for a in iyi))
    return BulmaSonucu([a[3] for a in iyi[:adet]], len(iyi), eksik, tuple(duzeltmeler))
