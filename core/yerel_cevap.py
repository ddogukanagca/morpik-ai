"""Model olmadan cevap: seçilen klasörlerde adla arar, eklenen dosyaların içinde kelimeyle arar.
Ekranı bilmez. Cevap yazan yerel model geldiğinde (3. adım) bu, onun "bulma" kısmı olarak kalır."""
import time
from dataclasses import dataclass, field

import ayarlar
from core.arama import dosya_bulucu
from core.dosya import klasor_tarama
from core.dosya.parcalama import etiket
from core.model.akilli_mod import Kaynak, selamlasma_mi


@dataclass
class YerelCevap:
    metin: str
    bulunanlar: list = field(default_factory=list)   # Bulunan'lar: "Aç" / "Klasörü göster" satırları
    kaynaklar: list = field(default_factory=list)    # eklenen dosyaların içinden kartlar
    hazirlik: object = None                          # röntgen penceresi için


def klasorleri_yenile(depo, alan_id, en_eski_sn=None, dur=None, saat=time.time):
    """Alanın klasörlerini yeniden tarar (dosya eklenmiş/silinmiş olabilir). Son taraması
    `en_eski_sn` saniyeden yeni olan klasör atlanır. Açılamayan klasörün eski listesi korunur."""
    en_eski_sn = ayarlar.TARAMA_TAZELIK_SN if en_eski_sn is None else en_eski_sn
    for k in depo.klasorleri_listele(alan_id):
        if k["tarama"] is not None and 0 <= saat() - k["tarama"] < en_eski_sn:
            continue
        sonuc = klasor_tarama.tara(k["yol"], dur=dur)
        if sonuc is not None:
            depo.klasor_icerigi_yaz(k["id"], sonuc[0], saat())


def cevapla(depo, alan_id, soru, gecmis=(), akilli=None):
    klasorler = depo.klasorleri_listele(alan_id)
    dosyalar = depo.dosyalari_listele(alan_id)
    if not klasorler and not dosyalar:
        return YerelCevap("Henüz bir klasör seçmedin. Sol üstteki geçmiş düğmesine bas, "
                          "\"Klasör ekle\" ile klasörünü seç; sonra dosyalarını sor.")
    if selamlasma_mi(soru):
        return YerelCevap("Merhaba! Bir dosyanın adını, konusunu ya da dersini yaz, yerini bulayım.")
    terimler, _ = dosya_bulucu.sorguyu_ayir(soru)
    if not terimler:
        return YerelCevap("Ne arayayım? Dosyanın adını, konusunu ya da dersini yaz (ör. \"vize notu nerede\").")

    klasorleri_yenile(depo, alan_id)
    sonuc = dosya_bulucu.bul(soru, depo.klasor_ogeleri(alan_id), ayarlar.BULMA_SONUC_SAYISI)

    kaynaklar, hazirlik = [], None
    if akilli and dosyalar:
        hazirlik = akilli.hazirla(alan_id, soru, list(gecmis))
        if hazirlik and hazirlik.sonuclar:
            secilen = hazirlik.sonuclar[:ayarlar.YEREL_KAYNAK_SAYISI]
            kaynaklar = [Kaynak(n, etiket(s.kesit), s.kesit.metin) for n, s in enumerate(secilen, start=1)]
            hazirlik.kullanilan = {k.no for k in kaynaklar}

    satirlar = []
    if sonuc.bulunanlar:
        if sonuc.eksik:
            satirlar.append(f"Hepsi tutan bir ad yok ({', '.join(sonuc.eksik)} geçmiyor). En yakınları:")
        else:
            satirlar.append(f"{sonuc.toplam} sonuç buldum:")
        if sonuc.toplam > len(sonuc.bulunanlar):
            satirlar[-1] += f" (ilk {len(sonuc.bulunanlar)} tanesi; daraltmak için bir kelime daha yaz)"
    elif klasorler:
        satirlar.append("Adında bu geçen dosya ya da klasör bulamadım. (Klasördeki dosyaların içinde arama henüz yok.)")
    if kaynaklar:
        satirlar.append("Eklediğin dosyaların içinde eşleşen yerler de var (kartlar altta).")
    elif not klasorler:
        satirlar.append("Eklediğin dosyaların içinde bunu bulamadım.")
    return YerelCevap("\n".join(satirlar), sonuc.bulunanlar, kaynaklar, hazirlik)
