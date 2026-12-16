import unittest
import ayarlar


class AyarlarTesti(unittest.TestCase):
    def test_maskot_boyutu_tam_sayi_kati(self):
        self.assertEqual(ayarlar.maskot_boyutu(), (48, 39))

    def test_maskot_dosyasi_var(self):
        self.assertTrue(ayarlar.MASKOT_SVG.exists())



if __name__ == "__main__":
    unittest.main()
