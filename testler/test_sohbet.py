import tempfile
import unittest
from pathlib import Path

from core import ara_katman, iz_gunlugu
from core.model.saglayici import Kullanim, Parca, SaglayiciHatasi, SohbetSaglayici
from core.model.sohbet import Sohbet
from core.veritabani import Depo


class SahteSaglayici(SohbetSaglayici):
    ad, model = "sahte", "sahte-1"

    def __init__(self, parcalar=("Mer", "haba"), hata=None):
        self.parcalar, self.hata, self.gelen = parcalar, hata, None

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        self.gelen = list(mesajlar)
        for p in self.parcalar:
            yield Parca(p)
        if self.hata:
            raise self.hata
        yield Parca(kullanim=Kullanim(7, 3))


class AraKatmanTesti(unittest.TestCase):
    def test_bos_mesaj_engellenir(self):
        self.assertFalse(ara_katman.uygula("   ").izin_var)

    def test_normal_mesaj_gecer(self):
        self.assertTrue(ara_katman.uygula("selam").izin_var)

    def test_ozel_suzgec_engeller(self):
        yasak = lambda m: ara_katman.Karar(False, "yasak", "ozel") if "x" in m else ara_katman.Karar(True, m)
        self.assertFalse(ara_katman.uygula("xyz", [yasak]).izin_var)


class SohbetTesti(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.iz = Path(self.k.name) / "iz.jsonl"

    def tearDown(self):
        self.k.cleanup()

    def test_cevap_parca_parca_gelir_ve_gecmise_yazilir(self):
        s = Sohbet(SahteSaglayici(), iz_dosyasi=self.iz)
        self.assertEqual("".join(s.gonder("selam")), "Merhaba")
        self.assertEqual([m.rol for m in s.gecmis], ["user", "model"])
        self.assertEqual(s.gecmis[1].metin, "Merhaba")

    def test_iz_gunlugune_token_yazilir_metin_yazilmaz(self):
        s = Sohbet(SahteSaglayici(), iz_dosyasi=self.iz)
        list(s.gonder("gizli soru"))
        kayit = iz_gunlugu.oku(self.iz)[0]
        self.assertEqual((kayit["giris_token"], kayit["cikis_token"]), (7, 3))
        self.assertNotIn("gizli soru", self.iz.read_text(encoding="utf-8"))

    def test_bos_mesaj_modele_gitmez(self):
        sahte = SahteSaglayici()
        s = Sohbet(sahte, iz_dosyasi=self.iz)
        self.assertIn("Boş", "".join(s.gonder("")))
        self.assertIsNone(sahte.gelen)
        self.assertEqual(s.gecmis, [])

    def test_hata_cokmez_ve_gunluge_yazilir(self):
        s = Sohbet(SahteSaglayici(parcalar=(), hata=SaglayiciHatasi("Kota doldu", kota_doldu=True)),
                   iz_dosyasi=self.iz)
        self.assertIn("Kota doldu", "".join(s.gonder("selam")))
        self.assertEqual(iz_gunlugu.oku(self.iz)[0]["hata"], "Kota doldu")
        self.assertEqual(s.gecmis, [])  # cevapsız soru geçmişte kalmaz


class KalicilikTesti(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.iz = Path(self.k.name) / "iz.jsonl"
        self.depo = Depo(":memory:")

    def tearDown(self):
        self.depo.kapat()
        self.k.cleanup()

    def sohbet(self, **kw):
        return Sohbet(SahteSaglayici(**kw), iz_dosyasi=self.iz, depo=self.depo)

    def test_ilk_mesaj_sohbeti_acar_basligi_mesajdan_alir(self):
        s = self.sohbet()
        self.assertEqual(self.depo.sohbetleri_listele(s.alan_id), [])  # henüz boş sohbet yok
        list(s.gonder("Deadlock nedir?"))
        kayit = self.depo.sohbetleri_listele(s.alan_id)
        self.assertEqual([x["baslik"] for x in kayit], ["Deadlock nedir?"])
        self.assertEqual([m.rol for m in self.depo.mesajlari_getir(kayit[0]["id"])], ["user", "model"])

    def test_ikinci_mesaj_ayni_sohbete_eklenir(self):
        s = self.sohbet()
        list(s.gonder("bir")); list(s.gonder("iki"))
        self.assertEqual(len(self.depo.sohbetleri_listele(s.alan_id)), 1)
        self.assertEqual(len(self.depo.mesajlari_getir(s.sohbet_id)), 4)

    def test_eski_sohbete_donunce_model_gecmisi_gorur(self):
        s = self.sohbet()
        list(s.gonder("ilk soru"))
        eski = s.sohbet_id
        s.yeni_sohbet()
        self.assertEqual(s.gecmis, [])
        s.ac(eski)
        sahte = s.saglayici
        list(s.gonder("devam"))
        self.assertEqual([m.metin for m in sahte.gelen][:2], ["ilk soru", "Merhaba"])  # geçmiş modele gitti
        self.assertEqual(len(self.depo.sohbetleri_listele(s.alan_id)), 1)              # yeni sohbet açılmadı

    def test_yeni_sohbet_ayri_kayit_olur(self):
        s = self.sohbet()
        list(s.gonder("a")); s.yeni_sohbet(); list(s.gonder("b"))
        self.assertEqual(len(self.depo.sohbetleri_listele(s.alan_id)), 2)

    def test_hatali_cevap_kaydedilmez(self):
        s = self.sohbet(parcalar=(), hata=SaglayiciHatasi("Kota doldu"))
        list(s.gonder("selam"))
        self.assertEqual(self.depo.sohbetleri_listele(s.alan_id), [])


if __name__ == "__main__":
    unittest.main()
