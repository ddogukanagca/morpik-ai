import tempfile
import unittest
from pathlib import Path

from core.dosya import dosya_ekleme
from core.dosya.dosya_okuyucu import DosyaHatasi
from core.veritabani import Depo


class DosyaEklemeTesti(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.klasor = Path(self.k.name)
        self.d = Depo(":memory:")
        self.alan = self.d.ilk_alan_id()

    def tearDown(self):
        self.d.kapat()
        self.k.cleanup()

    def dosya(self, ad, icerik):
        yol = self.klasor / ad
        yol.write_text(icerik, encoding="utf-8")
        return yol

    def test_ekler_ve_sayar(self):
        s = dosya_ekleme.dosya_ekle(self.d, self.alan, self.dosya("a.py", "print(1)\nprint(2)\n"))
        self.assertEqual((s.ad, s.yeni, s.kesit_sayisi), ("a.py", True, 1))
        self.assertEqual(dosya_ekleme.mesaj(s), "a.py eklendi (1 parça).")
        self.assertEqual(self.d.dosyalari_listele(self.alan)[0]["tur"], "kod")

    def test_ayni_icerik_ikinci_kez_zaten_ekli_der(self):
        dosya_ekleme.dosya_ekle(self.d, self.alan, self.dosya("a.txt", "merhaba"))
        s = dosya_ekleme.dosya_ekle(self.d, self.alan, self.dosya("kopya.txt", "merhaba"))
        self.assertFalse(s.yeni)
        self.assertIn("zaten ekli", dosya_ekleme.mesaj(s))
        self.assertEqual(len(self.d.dosyalari_listele(self.alan)), 1)

    def test_okunamayan_dosya_hata_verir_ve_kayit_birakmaz(self):
        with self.assertRaises(DosyaHatasi):
            dosya_ekleme.dosya_ekle(self.d, self.alan, self.dosya("bos.txt", "  "))
        self.assertEqual(self.d.dosyalari_listele(self.alan), [])


if __name__ == "__main__":
    unittest.main()
