import unittest
from datetime import datetime

import ayarlar
from core import cubuk, token_istatistik


def kayit(zaman, g, c):
    return {"zaman": zaman, "giris_token": g, "cikis_token": c}


class CubukTesti(unittest.TestCase):
    def test_hic_kullanilmadiysa_gri(self):
        self.assertEqual(cubuk.cubuk_rengi(0), ayarlar.RENK_CUBUK_GRI)

    def test_azicik_kullanim_yesil(self):
        self.assertEqual(cubuk.cubuk_rengi(0.01), ayarlar.RENK_CUBUK_YESIL)
        self.assertEqual(cubuk.cubuk_rengi(0.49), ayarlar.RENK_CUBUK_YESIL)

    def test_yarisindan_sonra_sari(self):
        self.assertEqual(cubuk.cubuk_rengi(0.5), ayarlar.RENK_CUBUK_SARI)
        self.assertEqual(cubuk.cubuk_rengi(0.79), ayarlar.RENK_CUBUK_SARI)

    def test_seksenden_sonra_kirmizi(self):
        self.assertEqual(cubuk.cubuk_rengi(0.8), ayarlar.RENK_CUBUK_KIRMIZI)
        self.assertEqual(cubuk.cubuk_rengi(5), ayarlar.RENK_CUBUK_KIRMIZI)

    def test_eksi_oran_gri(self):
        self.assertEqual(cubuk.cubuk_rengi(-1), ayarlar.RENK_CUBUK_GRI)


class OzetTesti(unittest.TestCase):
    simdi = datetime(2026, 12, 15, 18, 0, 0)
    oturum = datetime(2026, 12, 15, 17, 0, 0)

    def test_bos_gunluk(self):
        o = token_istatistik.ozet([], self.simdi, self.oturum, 1000)
        self.assertEqual((o["bugun_toplam"], o["oran"], o["kalan_mesaj_tahmini"]), (0, 0.0, None))

    def test_bugun_ve_oturum_ayri_sayilir(self):
        k = [
            kayit("2026-12-14 10:00:00", 500, 500),   # dün: sayılmaz
            kayit("2026-12-15 09:00:00", 100, 100),   # bugün, oturumdan önce
            kayit("2026-12-15 17:30:00", 60, 40),     # bu oturum
        ]
        o = token_istatistik.ozet(k, self.simdi, self.oturum, 1000)
        self.assertEqual(o["bugun_toplam"], 300)
        self.assertEqual(o["oturum_toplam"], 100)
        self.assertEqual((o["son_giris"], o["son_cikis"]), (60, 40))
        self.assertAlmostEqual(o["oran"], 0.3)

    def test_kalan_mesaj_tahmini(self):
        k = [kayit("2026-12-15 17:30:00", 60, 40), kayit("2026-12-15 17:40:00", 60, 40)]
        o = token_istatistik.ozet(k, self.simdi, self.oturum, 1000)
        self.assertEqual(o["ortalama_token"], 100)
        self.assertEqual(o["kalan_mesaj_tahmini"], 8)  # (1000-200)/100

    def test_hatali_cagri_ortalamayi_bozmaz(self):
        k = [kayit("2026-12-15 17:30:00", 60, 40), kayit("2026-12-15 17:31:00", 0, 0)]
        o = token_istatistik.ozet(k, self.simdi, self.oturum, 1000)
        self.assertEqual(o["ortalama_token"], 100)

    def test_oran_bire_kirpilir(self):
        o = token_istatistik.ozet([kayit("2026-12-15 17:30:00", 900, 900)], self.simdi, self.oturum, 1000)
        self.assertEqual(o["oran"], 1.0)


if __name__ == "__main__":
    unittest.main()
