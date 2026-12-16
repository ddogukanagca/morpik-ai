"""Dosyaların içinde bulunan parçalardan gerçekten ilgili olanları seçip karta çevirir. Ekranı bilmez."""
import os
import re
from dataclasses import replace

import ayarlar
from core.arama.metin_isleme import kelimelere_ayir
from core.dosya.parcalama import etiket
from core.model.akilli_mod import Kaynak

# Sorunun konusunu anlatmayan kelimeler: parçada geçmeleri ilgili olduğunu göstermez.
_BOS = frozenset(kelimelere_ayir(
    "nedir nerede nerde nasıl neden niçin kimdir hangi hangileri kaç anlat anlatır açıkla açıklar özetle "
    "listele yazdır misin musun söyle bana benim dosya dosyası dosyam klasör klasörü içinde geçen geçiyor "
    "bul göster var yok ne mi mu arasındaki farkı fark hakkında ile ilgili olan "
    "işe yarar yapılır oluşur oluşturulur olur demek"))


def konu_kelimeleri(soru):
    return {k for k in kelimelere_ayir(soru) if k not in _BOS}


def ilgili_mi(sonuc, kelimeler):
    """Konu kelimelerinin yarısından fazlası parçada geçiyorsa, ya da anlamca yeterince yakınsa ilgilidir."""
    if sonuc.anlam_skoru is not None and sonuc.anlam_skoru >= ayarlar.ANLAM_ESIGI:
        return True
    if not kelimeler:
        return False
    tutan = kelimeler & set(kelimelere_ayir(sonuc.kesit.metin))
    return len(tutan) * 2 > len(kelimeler)


def alinti(metin, kelimeler, uzunluk=None):
    """Parçanın, aranan kelimenin geçtiği yerinden kısa bir alıntısı."""
    uzunluk = uzunluk or ayarlar.ALINTI_KARAKTER
    duz = " ".join(metin.split())
    bas = 0
    for eslesme in re.finditer(r"[^\W_]+", duz):
        if set(kelimelere_ayir(eslesme.group())) & kelimeler:
            bas = max(0, eslesme.start() - uzunluk // 4)
            break
    if bas:
        bosluk = duz.find(" ", bas)
        bas = bosluk + 1 if 0 <= bosluk < bas + 30 else bas
    parca = duz[bas:bas + uzunluk].strip()
    return ("…" if bas else "") + parca + ("…" if bas + uzunluk < len(duz) else "")


def kaynak_yap(depo, no, sonuc, kelimeler=frozenset()):
    """Arama sonucunu karta çevirir; klasörden gelen dosyada açılacak yolu da ekler."""
    yollar = depo.dosya_yollari(sonuc.kesit.kimlik)
    kesit = sonuc.kesit
    if yollar:       # aynı içerik başka adla da okunmuş olabilir: kartta, açılacak dosyanın adı yazsın
        kesit = replace(kesit, kaynak=os.path.basename(yollar[0]))
    return Kaynak(no, etiket(kesit), kesit.metin, yollar[0] if yollar else "",
                  alinti(sonuc.kesit.metin, kelimeler) if kelimeler else "")
