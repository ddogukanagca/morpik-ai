"""İz günlüğü kayıtlarından token özeti çıkarır. Ekranı bilmez: kayıt listesi alır, sözlük döndürür."""
from datetime import datetime

BICIM = "%Y-%m-%d %H:%M:%S"


def _zaman(kayit):
    return datetime.strptime(kayit["zaman"], BICIM)


def ozet(kayitlar, simdi, oturum_baslangici, butce):
    """Özet sözlüğü döner.

    kayitlar: iz_gunlugu.oku() çıktısı. simdi / oturum_baslangici: datetime.
    butce: günlük token bütçesi (TAHMİNİ; Google gerçek sınırı bildirmez).
    """
    def toplam(k):
        return k["giris_token"] + k["cikis_token"]

    bugun = [k for k in kayitlar if _zaman(k).date() == simdi.date()]
    oturum = [k for k in bugun if _zaman(k) >= oturum_baslangici]
    basarili = [k for k in bugun if toplam(k) > 0]  # hatalı (0 token) çağrılar ortalamayı bozmasın

    bugun_toplam = sum(toplam(k) for k in bugun)
    ortalama = bugun_toplam / len(basarili) if basarili else None
    kalan = max(0, butce - bugun_toplam)
    son = kayitlar[-1] if kayitlar else None

    return {
        "son_giris": son["giris_token"] if son else 0,
        "son_cikis": son["cikis_token"] if son else 0,
        "oturum_toplam": sum(toplam(k) for k in oturum),
        "oturum_cagri": len(oturum),
        "bugun_toplam": bugun_toplam,
        "bugun_cagri": len(bugun),
        "butce": butce,
        "oran": min(1.0, bugun_toplam / butce) if butce else 0.0,
        "ortalama_token": round(ortalama) if ortalama else None,
        # Kalan bütçeyle yaklaşık kaç mesaj daha atılır (ortalama mesaj boyutuna göre tahmin).
        "kalan_mesaj_tahmini": int(kalan // ortalama) if ortalama else None,
    }
