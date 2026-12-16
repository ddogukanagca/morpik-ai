import tempfile
import unittest
from pathlib import Path

from core.veritabani import Depo, baslik_uret


class VeritabaniTesti(unittest.TestCase):
    def setUp(self):
        self.d = Depo(":memory:")
        self.alan = self.d.ilk_alan_id()

    def tearDown(self):
        self.d.kapat()

    def test_varsayilan_alan_olusur(self):
        self.assertEqual([a["ad"] for a in self.d.alanlari_listele()], ["Genel Sohbet"])

    def test_sohbet_ve_mesajlar_sirayla_gelir(self):
        s = self.d.sohbet_ekle(self.alan, "deneme")
        self.d.mesaj_ekle(s, "user", "selam")
        self.d.mesaj_ekle(s, "model", "merhaba")
        m = self.d.mesajlari_getir(s)
        self.assertEqual([(x.rol, x.metin) for x in m], [("user", "selam"), ("model", "merhaba")])

    def test_sohbetler_en_son_konusulan_ustte(self):
        a = self.d.sohbet_ekle(self.alan, "ilk")
        b = self.d.sohbet_ekle(self.alan, "ikinci")
        self.d._db.execute("UPDATE sohbet SET guncelleme = '2000-01-01 00:00:00' WHERE id = ?", (b,))
        self.d.mesaj_ekle(a, "user", "yeni mesaj")  # a güncellendi
        self.assertEqual([s["baslik"] for s in self.d.sohbetleri_listele(self.alan)], ["ilk", "ikinci"])

    def test_alanlarin_sohbetleri_ayridir(self):
        diger = self.d.alan_ekle("İşletim Sistemleri")
        self.d.sohbet_ekle(self.alan, "genel")
        self.d.sohbet_ekle(diger, "işletim")
        self.assertEqual([s["baslik"] for s in self.d.sohbetleri_listele(diger)], ["işletim"])

    def test_sohbet_silinince_mesajlari_da_gider(self):
        s = self.d.sohbet_ekle(self.alan)
        self.d.mesaj_ekle(s, "user", "x")
        self.d.sohbet_sil(s)
        self.assertEqual(self.d.mesajlari_getir(s), [])

    def test_alan_silinince_sohbetleri_de_gider_son_alan_silinmez(self):
        diger = self.d.alan_ekle("Kod")
        s = self.d.sohbet_ekle(diger)
        self.d.mesaj_ekle(s, "user", "x")
        self.d.alan_sil(diger)
        self.assertEqual(self.d.mesajlari_getir(s), [])
        with self.assertRaises(ValueError):
            self.d.alan_sil(self.alan)

    def test_ayni_ad_ve_bos_ad_reddedilir(self):
        with self.assertRaises(ValueError):
            self.d.alan_ekle("  ")
        with self.assertRaises(Exception):
            self.d.alan_ekle("Genel Sohbet")

    def test_kalici_dosya_yeniden_acilinca_veri_durur(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "alt" / "morpik.db"
            d1 = Depo(yol)
            s = d1.sohbet_ekle(d1.ilk_alan_id(), "kalici")
            d1.mesaj_ekle(s, "user", "hatırla")
            d1.kapat()
            d2 = Depo(yol)
            self.assertEqual(d2.mesajlari_getir(s)[0].metin, "hatırla")
            self.assertEqual(len(d2.alanlari_listele()), 1)  # varsayılan alan ikilenmedi
            d2.kapat()


class IsParcacigiTesti(unittest.TestCase):
    def test_baska_is_parcaciginda_yazilabilir(self):
        """Cevap arka plan iş parçacığında kaydedilir; SQLite buna izin vermeli."""
        import threading
        d = Depo(":memory:")
        s = d.sohbet_ekle(d.ilk_alan_id())
        hatalar = []

        def yaz():
            try:
                d.mesaj_ekle(s, "user", "arka plandan")
            except Exception as e:  # noqa
                hatalar.append(e)

        t = threading.Thread(target=yaz)
        t.start(); t.join()
        self.assertEqual(hatalar, [])
        self.assertEqual(d.mesajlari_getir(s)[0].metin, "arka plandan")
        d.kapat()


class BaslikTesti(unittest.TestCase):
    def test_kisa_mesaj_oldugu_gibi(self):
        self.assertEqual(baslik_uret("Merhaba"), "Merhaba")

    def test_uzun_mesaj_kisaltilir(self):
        b = baslik_uret("a" * 100)
        self.assertTrue(b.endswith("…"))
        self.assertLessEqual(len(b), 41)

    def test_satir_sonlari_bosluga_cevrilir(self):
        self.assertEqual(baslik_uret("bir\niki\n\nüç"), "bir iki üç")


if __name__ == "__main__":
    unittest.main()
