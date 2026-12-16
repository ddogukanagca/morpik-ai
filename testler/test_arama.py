import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.arama import gommeleme
from core.arama.motor import AramaMotoru
from core.arama.gomme import GommeHatasi, GommeSaglayici, baytlara, normallestir, nokta_carpimi, vektore
from core.dosya.parcalama import Kesit
from core.veritabani import Depo


class SahteGomme(GommeSaglayici):
    """Metne bakıp 3 boyutlu sahte bir 'anlam' çıkarır: [işletim sistemi, ağ, yemek] konularından hangisi."""
    ad, model = "sahte", "sahte-1"
    KONULAR = {
        0: ("deadlock", "semafor", "thread", "işlem", "kilit", "bekl"),
        1: ("paket", "yönlendirici", "tcp", "ağ"),
        2: ("pilav", "çorba", "tarif"),
    }

    def __init__(self, hata=None):
        self.hata, self.cagri = hata, 0

    def gom(self, metinler, gorev="belge"):
        self.cagri += 1
        if self.hata:
            raise self.hata
        sonuc = []
        for m in metinler:
            m = m.lower()
            v = [float(sum(m.count(k) for k in anahtarlar)) for _, anahtarlar in sorted(self.KONULAR.items())]
            sonuc.append(normallestir(v) if any(v) else [0.0, 0.0, 0.0])
        return sonuc


def hazirla(depo):
    alan = depo.ilk_alan_id()
    belgeler = {
        "os.md": ["Deadlock, işlemler birbirini beklerse oluşur.", "Semafor ve kilit mekanizmaları işlemleri senkronize eder."],
        "ag.md": ["TCP bağlantısı üç yollu el sıkışma ile kurulur.", "Yönlendirici paketleri hedefe iletir."],
        "mutfak.md": ["Pilav tarifi: pirinç yıkanır.", "Çorba için mercimek haşlanır."],
    }
    for ad, parcalar in belgeler.items():
        depo.dosya_ekle(alan, ad, "metin", 1, ad, [
            Kesit(m, ad, "metin", bas=i + 1, bit=i + 1, sira=i) for i, m in enumerate(parcalar)])
    return alan


class VektorTesti(unittest.TestCase):
    def test_normallestirme_uzunluk_bir(self):
        v = normallestir([3.0, 4.0])
        self.assertAlmostEqual(sum(x * x for x in v), 1.0)

    def test_nokta_carpimi_kosinus(self):
        self.assertAlmostEqual(nokta_carpimi([1.0, 0.0], [1.0, 0.0]), 1.0)
        self.assertAlmostEqual(nokta_carpimi([1.0, 0.0], [0.0, 1.0]), 0.0)

    def test_bayt_gidis_donus(self):
        v = [0.25, -0.5, 0.125]
        self.assertEqual(vektore(baytlara(v)), v)    # bu sayılar 4 baytlık ondalıkta tam temsil edilir

    def test_sifir_vektor_cokmez(self):
        self.assertEqual(normallestir([0.0, 0.0]), [0.0, 0.0])


class GommelemeTesti(unittest.TestCase):
    def setUp(self):
        self.d = Depo(":memory:")
        self.alan = hazirla(self.d)

    def tearDown(self):
        self.d.kapat()

    def test_eksikler_gomulur_ve_bir_daha_istek_atilmaz(self):
        g = SahteGomme()
        durum = gommeleme.eksikleri_gom(self.d, g, self.alan)
        self.assertEqual((durum.yeni_gomulen, durum.kalan, durum.hata), (6, 0, None))
        cagri = g.cagri
        durum2 = gommeleme.eksikleri_gom(self.d, g, self.alan)
        self.assertEqual(durum2.yeni_gomulen, 0)
        self.assertEqual(g.cagri, cagri)                      # önbellek: yeniden hesaplanmadı

    def test_toplu_istekler_boyutu_asmaz(self):
        g = SahteGomme()
        gommeleme.eksikleri_gom(self.d, g, self.alan, toplu=4)
        self.assertEqual(g.cagri, 2)                          # 6 kesit, 4'erli: 2 istek

    def test_hata_olursa_durur_oncekiler_kalir(self):
        g = SahteGomme()
        gommeleme.eksikleri_gom(self.d, g, self.alan, toplu=4)   # hepsi gömüldü
        yeni = self.d.alan_ekle("Kod")
        self.d.dosya_ekle(yeni, "x.py", "kod", 1, "x", [Kesit("print", "x.py", "kod", sira=0)])
        kotu = SahteGomme(hata=GommeHatasi("Kota doldu", kota_doldu=True))
        durum = gommeleme.eksikleri_gom(self.d, kotu, yeni)
        self.assertEqual((durum.yeni_gomulen, durum.kalan, durum.hata), (0, 1, "Kota doldu"))

    def test_baska_model_ayri_vektor_tutar(self):
        gommeleme.eksikleri_gom(self.d, SahteGomme(), self.alan)
        baska = SahteGomme(); baska.model = "sahte-2"
        self.assertEqual(len(self.d.gommesiz_kesitler(self.alan, "sahte-2")), 6)


class AramaTesti(unittest.TestCase):
    def setUp(self):
        self.d = Depo(":memory:")
        self.alan = hazirla(self.d)

    def tearDown(self):
        self.d.kapat()

    def test_yalniz_kelime_aramasi_dogru_kesiti_bulur(self):
        motor = AramaMotoru(self.d)                            # gömme yok
        s = motor.ara(self.alan, "TCP bağlantısı nasıl kurulur")
        self.assertEqual(s[0].kesit.kaynak, "ag.md")
        self.assertFalse(motor.bilgi.anlam_kullanildi)
        self.assertIn("Gömme sağlayıcısı yok", motor.bilgi.neden)

    def test_vektor_yoksa_kelimeye_duser_ve_nedenini_soyler(self):
        motor = AramaMotoru(self.d, SahteGomme())              # sağlayıcı var ama henüz gömülmemiş
        motor.ara(self.alan, "deadlock")
        self.assertFalse(motor.bilgi.anlam_kullanildi)
        self.assertIn("henüz çıkarılmamış", motor.bilgi.neden)

    def test_anlam_aramasi_kelime_bulamayanı_yakalar(self):
        g = SahteGomme()
        gommeleme.eksikleri_gom(self.d, g, self.alan)
        motor = AramaMotoru(self.d, g)
        # "thread" kelimesi os.md'de geçmiyor ama anlam olarak aynı konu; "kilit" geçiyor
        s = motor.ara(self.alan, "thread senkronizasyonu")
        self.assertTrue(motor.bilgi.anlam_kullanildi)
        self.assertEqual(s[0].kesit.kaynak, "os.md")
        self.assertIsNotNone(s[0].anlam_sirasi)

    def test_rontgen_bilgisi_iki_yontemi_de_gosterir(self):
        g = SahteGomme()
        gommeleme.eksikleri_gom(self.d, g, self.alan)
        s = AramaMotoru(self.d, g).ara(self.alan, "deadlock işlemler")[0]
        self.assertEqual(s.kesit.kaynak, "os.md")
        self.assertIsNotNone(s.kelime_sirasi)
        self.assertIsNotNone(s.anlam_sirasi)
        self.assertGreater(s.rrf_skoru, 0)

    def test_gomme_hatasi_aramayi_cokertmez(self):
        g = SahteGomme()
        gommeleme.eksikleri_gom(self.d, g, self.alan)
        g.hata = GommeHatasi("Kota doldu.")                    # soru gömülürken hata
        motor = AramaMotoru(self.d, g)
        s = motor.ara(self.alan, "deadlock")
        self.assertTrue(s)                                     # kelime aramasından yine sonuç var
        self.assertFalse(motor.bilgi.anlam_kullanildi)
        self.assertIn("Kota doldu", motor.bilgi.neden)

    def test_bos_alan_ve_bos_sorgu(self):
        bos = self.d.alan_ekle("Boş")
        motor = AramaMotoru(self.d)
        self.assertEqual(motor.ara(bos, "x"), [])
        self.assertEqual(motor.ara(self.alan, "   "), [])

    def test_alanlar_birbirine_karismaz(self):
        diger = self.d.alan_ekle("Kod")
        self.d.dosya_ekle(diger, "k.py", "kod", 1, "k", [Kesit("deadlock sınıfı", "k.py", "kod", bas=1, bit=1, sira=0)])
        s = AramaMotoru(self.d).ara(diger, "deadlock")
        self.assertEqual([x.kesit.kaynak for x in s], ["k.py"])

    def test_yeni_dosya_eklenince_indeks_tazelenir(self):
        motor = AramaMotoru(self.d)
        self.assertEqual(motor.ara(self.alan, "kuantum"), [])
        self.d.dosya_ekle(self.alan, "yeni.md", "metin", 1, "yeni", [Kesit("kuantum bilgisayar", "yeni.md", "metin", bas=1, bit=1, sira=0)])
        self.assertEqual(motor.ara(self.alan, "kuantum")[0].kesit.kaynak, "yeni.md")

    def test_adet_siniri(self):
        self.assertEqual(len(AramaMotoru(self.d).ara(self.alan, "işlemler deadlock paket", adet=2)), 2)


class SurumYukseltmeTesti(unittest.TestCase):
    def test_surum2_veritabani_gomme_tablosuyla_yukselir(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "v2.db"
            d = Depo(yol)
            alan = d.ilk_alan_id()
            d.dosya_ekle(alan, "a.md", "metin", 1, "h", [Kesit("merhaba", "a.md", "metin", sira=0)])
            d.kapat()
            db = sqlite3.connect(yol)
            db.executescript("DROP TABLE gomme; DROP TABLE kaynak; DROP TABLE bulunan; DROP TABLE klasor_icerik; ALTER TABLE dosya DROP COLUMN klasorden; PRAGMA user_version = 2;")   # sürüm 2'ye geri döndür
            db.commit(); db.close()
            d2 = Depo(yol)                                                   # açılınca yükselmeli
            self.assertEqual(len(d2.kesitleri_getir(alan)), 1)              # eski veri duruyor
            self.assertEqual(len(d2.gommesiz_kesitler(alan, "m")), 1)       # yeni tablo çalışıyor
            d2.kapat()


if __name__ == "__main__":
    unittest.main()
