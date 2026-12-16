"""Ad ile dosya bulma: "vize dosyası nerede?" -> eşleşen dosya ve klasörler. Ekranı bilmez.

Dosyaların içine bakmaz; yalnız adına, bulunduğu klasörlerin adına ve türüne bakar. Model gerekmez.
"""
import os
import re
from dataclasses import dataclass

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
    "bir de da ki için hakkında koymuştum kaydetmiştim").split())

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
                if 0 <= j < len(kelimeler) and kelimeler[j].isdigit() and j not in kullanilan:
                    terimler.append(("hafta", str(int(kelimeler[j]))))
                    kullanilan |= {i, j}
                    break
    for i, k in enumerate(kelimeler):
        if i not in kullanilan and k not in _BOS_KELIMELER and (len(k) > 1 or k.isdigit()):
            if ("kelime", k) not in terimler:
                terimler.append(("kelime", k))
    return terimler, klasor_soruluyor


def haftalar(ad):
    """Dosya adındaki hafta numaraları. "Hafta 9", "h9lab", "h910kasm" (9. hafta, 10 Kasım) anlaşılır."""
    sonuc = set()
    for m in re.finditer(rf"(?:hafta|(?<![a-z])h)[ _\-]*(\d+)({_AY})?", sade(ad)):
        rakam, ay = m.group(1), m.group(2)
        if ay:       # rakamlar hafta+gün bitişik: "137aralik" -> 13. hafta, 7 Aralık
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


@dataclass
class Bulunan:
    yol: str             # tam yol
    ad: str
    konum: str           # "3.sınıf › linux"
    klasor_mu: bool
    degisme: float = 0


@dataclass
class BulmaSonucu:
    bulunanlar: list     # en iyi `adet` kadarı
    toplam: int = 0      # aynı derecede eşleşen kaç öğe var
    eksik: tuple = ()    # en iyi sonuçlarda bile geçmeyen terimler


def _hazirla(kok, oge):
    """Öğenin aranacak kelimelerini çıkarır."""
    govde, ad = os.path.split(oge.goreli)
    kok_adi = os.path.basename(os.path.normpath(kok)) or kok
    klasorler = [kok_adi] + [p for p in govde.split(os.sep) if p]
    kok_ad, uzanti = (ad, "") if oge.klasor_mu else os.path.splitext(ad)
    return (Bulunan(os.path.join(kok, oge.goreli), ad, " › ".join(klasorler), oge.klasor_mu, oge.degisme),
            _kelimeler(kok_ad), [s for p in klasorler for s in _kelimeler(p)],
            uzanti.lstrip(".").lower(), haftalar(kok_ad))


def bul(soru, ogeler, adet):
    """ogeler: [(kök klasör, Oge), ...]. En çok terimi tutan öğeler, en iyisi başta."""
    terimler, klasor_soruluyor = sorguyu_ayir(soru)
    if not terimler:
        return BulmaSonucu([])
    adaylar = []
    for kok, oge in ogeler:
        b, ad_sozcukleri, klasor_sozcukleri, uzanti, hafta = _hazirla(kok, oge)
        puanlar = []
        for tur, deger in terimler:
            if tur == "hafta":
                puan = 1.0 if int(deger) in hafta else 0.0
            elif uzanti and uzanti in _tur_uzantilari(deger):
                puan = 0.9
            else:
                puan = max(_kelime_puani(deger, ad_sozcukleri, 4),
                           0.8 * _kelime_puani(deger, klasor_sozcukleri, 3))
            puanlar.append(puan)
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
    return BulmaSonucu([a[3] for a in iyi[:adet]], len(iyi), eksik)
