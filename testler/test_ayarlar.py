import tempfile
import unittest
from pathlib import Path

import ayarlar


class AyarlarTesti(unittest.TestCase):
    def test_maskot_boyutu_tam_sayi_kati(self):
        self.assertEqual(ayarlar.maskot_boyutu(), (80, 65))

    def test_maskot_dosyasi_var(self):
        self.assertTrue(ayarlar.MASKOT_SVG.exists())

    def test_env_okur(self):
        with tempfile.TemporaryDirectory() as k:
            dosya = Path(k) / ".env"
            dosya.write_text('# yorum\nTEST_ANAHTAR_XYZ="abc123"\n', encoding="utf-8")
            self.assertEqual(ayarlar.env_oku("TEST_ANAHTAR_XYZ", dosya), "abc123")

    def test_env_yoksa_none(self):
        with tempfile.TemporaryDirectory() as k:
            self.assertIsNone(ayarlar.env_oku("YOK_BOYLE_ANAHTAR", Path(k) / ".env"))


if __name__ == "__main__":
    unittest.main()
