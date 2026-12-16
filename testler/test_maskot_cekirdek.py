import tempfile
import unittest
from pathlib import Path

import ayarlar
from core import konum_kaydi, piksel_resim


class PikselResimTesti(unittest.TestCase):
    def test_svg_boyutu_ve_kareleri(self):
        gen, yuk, kareler = piksel_resim.svg_oku(ayarlar.MASKOT_SVG)
        self.assertEqual((gen, yuk), (16, 13))
        self.assertGreater(len(kareler), 50)
        for x, y, w, h, renk in kareler:
            self.assertTrue(0 <= x < 16 and 0 <= y < 13)
            self.assertTrue(renk.startswith("#"))


class KonumKaydiTesti(unittest.TestCase):
    def test_kaydet_oku(self):
        with tempfile.TemporaryDirectory() as k:
            dosya = Path(k) / "alt" / "konum.json"
            konum_kaydi.kaydet(dosya, 120, 340)
            self.assertEqual(konum_kaydi.oku(dosya), (120, 340))

    def test_dosya_yoksa_none(self):
        with tempfile.TemporaryDirectory() as k:
            self.assertIsNone(konum_kaydi.oku(Path(k) / "yok.json"))

    def test_bozuk_dosya_none(self):
        with tempfile.TemporaryDirectory() as k:
            dosya = Path(k) / "konum.json"
            dosya.write_text("bozuk{", encoding="utf-8")
            self.assertIsNone(konum_kaydi.oku(dosya))

    def test_ekrana_sigdir(self):
        ekran = (0, 0, 1920, 1080)
        self.assertEqual(konum_kaydi.ekrana_sigdir(5000, 5000, 48, 39, ekran), (1872, 1041))
        self.assertEqual(konum_kaydi.ekrana_sigdir(-30, -9, 48, 39, ekran), (0, 0))
        self.assertEqual(konum_kaydi.ekrana_sigdir(100, 100, 48, 39, ekran), (100, 100))


class AyarlarTesti(unittest.TestCase):
    def test_maskot_boyutu_tam_sayi_kati(self):
        self.assertEqual(ayarlar.maskot_boyutu(), (48, 39))

    def test_maskot_dosyasi_var(self):
        self.assertTrue(ayarlar.MASKOT_SVG.exists())


if __name__ == "__main__":
    unittest.main()
