"""Model olmadan cevap: seçilen klasörlerde adla arar, eklenen dosyaların içinde kelimeyle arar.
Ekranı bilmez. Cevap yazan yerel model geldiğinde (3. adım) bu, onun "bulma" kısmı olarak kalır."""
import time
from dataclasses import dataclass, field

import ayarlar
from core import icerik_arama, klasor_sorulari, soru_turu
from core.arama import dosya_bulucu
from core.dosya import klasor_tarama, kopyalar
from core.model.akilli_mod import selamlasma_mi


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
    dosyalar = depo.dosyalari_listele(alan_id, klasorden_de=True)
    if not klasorler and not dosyalar:
        return YerelCevap("Henüz bir klasör seçmedin. Yazma kutusunun yanındaki + düğmesiyle "
                          "klasörünü seç; sonra dosyalarını sor.")
    if klasorler and klasor_sorulari.klasor_sorusu_mu(soru):
        klasorleri_yenile(depo, alan_id)
        c = klasor_sorulari.cevapla(soru, depo.klasor_ogeleri(alan_id), [k["yol"] for k in klasorler])
        if c:
            return YerelCevap(c.metin, c.bulunanlar)
    if selamlasma_mi(soru):
        return YerelCevap("Merhaba! Bir dosyanın adını ya da dosyalarında geçen bir konuyu yaz, bulayım.")
    terimler, _ = dosya_bulucu.sorguyu_ayir(soru)
    if not terimler:
        return YerelCevap("Ne arayayım? Bir dosya adı ya da konu yaz (ör. \"vize notu nerede\").")

    klasorleri_yenile(depo, alan_id)
    sonuc = dosya_bulucu.bul(soru, depo.klasor_ogeleri(alan_id), None)
    yer = soru_turu.yer_sorusu(soru)
    tam_ad = bool(sonuc.bulunanlar) and not sonuc.eksik and not sonuc.duzeltmeler

    # Dosyanın yeri soruluyorsa ve adı tutuyorsa içine bakmaya gerek yok.
    kaynaklar, hazirlik = [], None
    if akilli and dosyalar and not (yer and tam_ad):
        hazirlik = akilli.hazirla(alan_id, soru, list(gecmis))
        if hazirlik:
            kelimeler = icerik_arama.konu_kelimeleri(hazirlik.sorgu)
            secilen = [s for s in (hazirlik.adaylar or hazirlik.sonuclar) if icerik_arama.ilgili_mi(s, kelimeler)]
            secilen = secilen[:ayarlar.YEREL_KAYNAK_SAYISI]
            kaynaklar = [icerik_arama.kaynak_yap(depo, n, s, kelimeler) for n, s in enumerate(secilen, start=1)]
            hazirlik.sonuclar, hazirlik.kullanilan = secilen, {k.no for k in kaynaklar}

    # İçerikte bulunduysa, yalnız kısmen tutan dosya adları kalabalık etmesin.
    # Açıklama sorusunda ("... nasıl yapılır") adın yarım tutması bir şey ifade etmez.
    if not yer and not tam_ad and (kaynaklar or soru_turu.aciklama_sorusu(soru)):
        sonuc.bulunanlar = []
    # Aynı dosyanın kopyaları tek sonuç olur. Karşılaştırmak diskten okumayı gerektirir: yalnız ilk
    # adaylara bakılır, yoksa "ders" gibi geniş bir aramada yüzlerce dosya okunurdu.
    tekil = (kopyalar.grupla(sonuc.bulunanlar[:ayarlar.KOPYA_ARANAN_SONUC])
             + sonuc.bulunanlar[ayarlar.KOPYA_ARANAN_SONUC:])
    sinir = ayarlar.BULMA_SONUC_SAYISI if yer or not kaynaklar else ayarlar.YEREL_KAYNAK_SAYISI
    sonuc.bulunanlar, sonuc.toplam = tekil[:sinir], len(tekil)

    satirlar = []
    if sonuc.bulunanlar:
        if sonuc.duzeltmeler:
            satirlar.append("Birebir bulamadım, yakınını aradım: "
                            + ", ".join(f"{yazilan} → {yakin}" for yazilan, yakin in sonuc.duzeltmeler))
        if sonuc.eksik:
            satirlar.append(f"Hepsi tutan bir ad yok ({', '.join(sonuc.eksik)} geçmiyor). En yakınları:")
        else:
            satirlar.append(f"{sonuc.toplam} sonuç buldum:")
        if sonuc.toplam > len(sonuc.bulunanlar):
            satirlar[-1] += f" (ilk {len(sonuc.bulunanlar)} tanesi; daraltmak için bir kelime daha yaz)"
        if yer:      # yeri sorulan dosya oku açmadan da görünsün
            ilk = sonuc.bulunanlar[0]
            satirlar.append(f"En uygunu: {ilk.ad}\n{ilk.konum}")
    if kaynaklar:
        satirlar.append("Ayrıca dosyaların içinde geçen yerler de okun altında." if sonuc.bulunanlar
                        else "Dosyaların içinde geçiyor; yerleri okun altında.")
    if not sonuc.bulunanlar and not kaynaklar:
        satirlar.append("Bunu dosya adlarında da dosyaların içinde de bulamadım.")
    return YerelCevap("\n".join(satirlar), sonuc.bulunanlar, kaynaklar, hazirlik)
