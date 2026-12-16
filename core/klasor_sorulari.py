"""Klasörün kendisiyle ilgili sorular: "linux klasöründe kaç dosya var", "vize klasöründe neler var",
"en son eklenen dosyalar". Model gerekmez: sayılar listeden sayılır, uydurulamaz. Ekranı bilmez."""
import os
import re
from collections import Counter
from dataclasses import dataclass, field

import ayarlar
from core.arama.dosya_bulucu import Bulunan, haftalar, sade, sorguyu_ayir, yakin_kelime, _kelimeler

# Kelimeler sadeleştirilmiş halde (ç->c, ğ->g, ı->i, ö->o, ş->s, ü->u).
_NESNE = r"(dosya\w*|klasor\w*|pdf\w*|resim\w*|foto\w*|sunum\w*|slayt\w*|word\w*|belge\w*|zip\w*)"
_SAYMA = re.compile(rf"\bkac\b.*\b{_NESNE}\b|\b{_NESNE}\b.*\bkac (tane|adet)\b")
_LISTE = re.compile(r"\b(neler|ne) var\b|\bhangi (dosya\w*|klasor\w*|pdf\w*|resim\w*|sunum\w*|belge\w*) var\b|"
                    r"\b(dosyalari\w*|icindekileri\w*|icerigini) (listele\w*|goster\w*|say\w*)\b|"
                    r"\b(listele|say)\b.*\bdosyalar\w*")
_YENI = re.compile(r"\b(en (son|yeni)|son (eklenen|degisen|indirilen))\b")
_BUYUK = re.compile(r"\ben buyuk\b")
_KLASOR_SAYMA = re.compile(r"\bkac (tane |adet )?(alt )?klasor\w*")

_TURLER = {
    "PDF": {".pdf"}, "Word": {".doc", ".docx"}, "PowerPoint": {".ppt", ".pptx"},
    "metin dosyası": {".txt", ".md"},
    "resim": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}, "sıkıştırılmış": {".zip", ".rar", ".7z"},
}
_SORULAN_TUR = (("pdf", "PDF"), ("word", "Word"), ("sunum", "PowerPoint"), ("slayt", "PowerPoint"),
                ("resim", "resim"), ("foto", "resim"), ("zip", "sıkıştırılmış"))
# Klasör adı olmayan, sorunun kendisine ait kelimeler.
_SORU_SOZLERI = re.compile(
    r"^(kac|tane|adet|dosya\w*|klasor\w*|pdf\w*|resim\w*|foto\w*|sunum\w*|slayt\w*|word\w*|belge\w*|zip\w*|"
    r"neler|var|icinde\w*|icerigi\w*|listele\w*|goster\w*|say\w*|en|son|yeni|buyuk|eklenen|degisen|indirilen|"
    r"toplam|toplamda|butun|tum|hepsi\w*|benim|bana|simdi|acaba)$")


@dataclass
class KlasorCevabi:
    metin: str
    bulunanlar: list = field(default_factory=list)


def klasor_sorusu_mu(soru):
    s = sade(soru)
    return bool(_SAYMA.search(s) or _LISTE.search(s) or _YENI.search(s) or _BUYUK.search(s))


def _tur_adi(yol):
    uzanti = os.path.splitext(yol)[1].lower()
    return next((ad for ad, uzantilar in _TURLER.items() if uzanti in uzantilar), "diğer")


def _klasor_haftalari(ad):
    """"Hafta 9" ve "h9" yanında "9. Hafta" biçimini de tanır."""
    return haftalar(ad) | {int(n) for n in re.findall(r"(\d+)[ ._\-]*hafta", sade(ad))}


def _kok_adi(kok):
    return os.path.basename(os.path.normpath(kok)) or kok          # "D:\\" gibi sürücü kökünün adı boş


def _bulunan(kok, oge):
    govde, ad = os.path.split(oge.goreli)
    konum = " › ".join([_kok_adi(kok)] + [p for p in govde.split(os.sep) if p])
    return Bulunan(os.path.join(kok, oge.goreli), ad, konum, oge.klasor_mu, oge.degisme)


def _istenen_klasorler(terimler, ogeler, kokler):
    """Adı sorudaki kelimelerle eşleşen klasörler: [(kök, göreli yol, görünen ad), ...].

    Her kelime klasörün yolunda bir yerde geçmeli, en az biri kendi adında. Yoksa soru bir klasör
    için değildir ("yapay zeka vize notunda neler var" bir dosyanın içini sorar).
    """
    adaylar = [(kok, "", _kok_adi(kok)) for kok in kokler]
    adaylar += [(kok, o.goreli, os.path.basename(o.goreli)) for kok, o in ogeler if o.klasor_mu]
    sozluk = {k for _, _, ad in adaylar for k in _kelimeler(ad)}
    aranan = [t if any(s.startswith(t[:5]) for s in sozluk) else (yakin_kelime(t, sozluk) or t)
              for t in terimler]
    def geciyor(t, sozcukler):
        return any(s == t or (len(t) >= 3 and s.startswith(t[:5])) or (len(s) >= 3 and t.startswith(s))
                   for s in sozcukler)

    puanli = []
    for kok, goreli, ad in adaylar:
        sozcukler = _kelimeler(ad)
        yol = _kelimeler(os.path.basename(os.path.normpath(kok)) + " " + goreli.replace(os.sep, " "))
        tutan = sum(1 for t in aranan if geciyor(t, sozcukler))
        if tutan and all(geciyor(t, yol) for t in aranan):
            puanli.append((tutan, len(sozcukler), kok, goreli, ad))
    if not puanli:
        return []
    en_cok = max(p[0] for p in puanli)
    return [(kok, goreli, ad) for tutan, _, kok, goreli, ad in puanli if tutan == en_cok]


def cevapla(soru, ogeler, kokler):
    """ogeler: [(kök, Oge), ...]. Bu bir klasör sorusu değilse ya da adı geçen klasör yoksa None."""
    if not klasor_sorusu_mu(soru):
        return None
    s = sade(soru)
    ayrilan = sorguyu_ayir(soru)[0]
    terimler = [k for tur, k in ayrilan if tur == "kelime" and not _SORU_SOZLERI.match(k)]
    hafta = next((int(k) for t, k in ayrilan if t == "hafta"), None)
    if hafta:            # "9. hafta klasöründe": adı o haftayı anlatan klasörler
        klasorler = [(kok, o.goreli, os.path.basename(o.goreli)) for kok, o in ogeler
                     if o.klasor_mu and hafta in _klasor_haftalari(os.path.basename(o.goreli))]
        if terimler and klasorler:
            istenen = {(k, g) for k, g, _ in _istenen_klasorler(terimler, ogeler, kokler)}
            klasorler = [x for x in klasorler
                         if any(k == x[0] and (x[1] == g or x[1].startswith(g + os.sep if g else ""))
                                for k, g in istenen)]
        if not klasorler:
            return None
    elif terimler:
        klasorler = _istenen_klasorler(terimler, ogeler, kokler)
        if not klasorler:
            return None
    else:
        klasorler = [(kok, "", _kok_adi(kok)) for kok in kokler]
    tur = next((ad for kelime, ad in _SORULAN_TUR if re.search(rf"\b{kelime}", s)), None)

    satirlar, gosterilen = [], []
    for kok, goreli, ad in klasorler[:ayarlar.KLASOR_SORUSU_EN_FAZLA]:
        on_ek = goreli + os.sep if goreli else ""
        icindekiler = [o for k, o in ogeler if k == kok and o.goreli.startswith(on_ek)]
        dosyalar = [o for o in icindekiler if not o.klasor_mu]
        if tur:
            dosyalar = [o for o in dosyalar if _tur_adi(o.goreli) == tur]
        # Aynı adlı klasörler karışmasın: hangi klasörün içinde olduğu da yazılır.
        ust = " › ".join([_kok_adi(kok)] + goreli.split(os.sep)[:-1]) if goreli else ""
        yer = f"{ad} klasöründe" + (f" ({ust})" if ust else "")
        if _KLASOR_SAYMA.search(s):
            alt = [o for o in icindekiler if o.klasor_mu]
            satirlar.append(f"{yer} {len(alt)} alt klasör var.")
            gosterilen += [_bulunan(kok, o) for o in alt]
            continue
        if not dosyalar:
            satirlar.append(f"{yer} {tur + ' ' if tur else ''}dosya yok.")
            continue
        sayilar = Counter(_tur_adi(o.goreli) for o in dosyalar)
        dokum = ", ".join(f"{n} {t}" for t, n in sayilar.most_common())
        if _YENI.search(s) or _BUYUK.search(s):
            anahtar = (lambda o: o.boyut) if _BUYUK.search(s) else (lambda o: o.degisme)
            dosyalar = sorted(dosyalar, key=anahtar, reverse=True)[:5]
            baslik = "en büyük" if _BUYUK.search(s) else "en son değişen"
            satirlar.append(f"{yer} {baslik} {len(dosyalar)} dosya aşağıda.")
        elif tur:
            satirlar.append(f"{yer} {len(dosyalar)} {tur} dosyası var.")
        else:
            satirlar.append(f"{yer} {len(dosyalar)} dosya var: {dokum}.")
        gosterilen += [_bulunan(kok, o) for o in dosyalar]
    if len(klasorler) > ayarlar.KLASOR_SORUSU_EN_FAZLA:
        satirlar.append(f"({'Bu ada uyan ' if terimler else 'Toplam '}{len(klasorler)} klasör var; "
                        f"ilk {ayarlar.KLASOR_SORUSU_EN_FAZLA} tanesi.)")
    if len(gosterilen) > ayarlar.LISTE_EN_FAZLA:
        satirlar.append(f"Okun altında ilk {ayarlar.LISTE_EN_FAZLA} tanesi.")
    return KlasorCevabi("\n".join(satirlar), gosterilen[:ayarlar.LISTE_EN_FAZLA])
