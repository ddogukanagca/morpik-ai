"""Gerçek Windows okuyucusuyla: resme yazı çizilir, geri okunur (Türkçe OCR yoksa atlanır)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QApplication

import ayarlar
from core.dosya import dosya_okuyucu, ocr
from core.dosya.dosya_okuyucu import DosyaHatasi

# QApplication: aynı süreçte pencere testleri de çalışır; yalnız QGuiApplication olsaydı Qt çökerdi.
_uygulama = QGuiApplication.instance() or QApplication([])


def resim_ciz(yol, satirlar):
    resim = QImage(1200, 500, QImage.Format_RGB32)
    resim.fill(QColor("white"))
    boyaci = QPainter(resim)
    boyaci.setPen(QColor("black"))
    QFontDatabase.addApplicationFont(str(ayarlar.YAZI_TIPI_DOSYASI))   # projedeki yazı tipi
    yazi = QFont(ayarlar.YAZI_TIPI_ADI)
    yazi.setPixelSize(56)
    boyaci.setFont(yazi)
    for i, satir in enumerate(satirlar):
        boyaci.drawText(60, 120 + i * 100, satir)
    boyaci.end()
    resim.save(str(yol))


class OcrTesti(unittest.TestCase):
    def setUp(self):
        self._gecici = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.klasor = Path(self._gecici.name)
        self.addCleanup(self._gecici.cleanup)

    def test_resimdeki_yazi_okunur(self):
        yol = self.klasor / "not.png"
        resim_ciz(yol, ["Deadlock nedir sorusu", "Vize sinavi cevaplari"])
        try:
            kesitler = dosya_okuyucu.dosyayi_oku(yol)
        except DosyaHatasi as e:
            self.skipTest(f"OCR kullanılamıyor: {e}")
        metin = " ".join(k.metin for k in kesitler)
        self.assertIn("Deadlock", metin)
        self.assertEqual((kesitler[0].tur, kesitler[0].bas), ("resim", None))

    def test_yazisiz_resim_ve_calismayan_okuyucu(self):
        yol = self.klasor / "bos.png"
        resim_ciz(yol, [])
        with mock.patch.object(ocr, "resim", return_value=""):
            with self.assertRaises(DosyaHatasi) as c:
                dosya_okuyucu.dosyayi_oku(yol)
        self.assertFalse(c.exception.gecici)
        with mock.patch.object(ocr, "resim", side_effect=ocr.OcrHatasi("okuyucu yok")):
            with self.assertRaises(DosyaHatasi) as c:
                dosya_okuyucu.dosyayi_oku(yol)
        self.assertTrue(c.exception.gecici)      # sonra yeniden denenebilsin


if __name__ == "__main__":
    unittest.main()
