"""Gemini denetiminde bulunan hataların testleri."""
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from core import konum_kaydi
from core.arama import dosya_bulucu
from core.arama.dosya_bulucu import Bulunan
from core.dosya import ac, dosya_okuyucu, indeksleme, klasor_tarama, kopyalar
from core.veritabani import Depo


class DenetimTesti(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.kok = Path(gecici.name)

    def test_yalniz_bulutta_olan_dosya_okunmaz(self):
        self.assertTrue(klasor_tarama.bulutta_mi(SimpleNamespace(st_file_attributes=0x400000)))
        (self.kok / "a.txt").write_text("metin", encoding="utf-8")
        depo = Depo(":memory:")
        self.addCleanup(depo.kapat)
        alan = depo.ilk_alan_id()
        kimlik, _ = depo.klasor_ekle(alan, str(self.kok))
        depo.klasor_icerigi_yaz(kimlik, klasor_tarama.tara(str(self.kok))[0], 1)
        with mock.patch.object(indeksleme, "bulutta_mi", return_value=True), \
                mock.patch.object(dosya_okuyucu, "ozet_hesapla", side_effect=AssertionError):
            indeksleme.indeksle(depo, alan)
        self.assertEqual(depo.icerik_sayilari(alan), (0, 0))

    def test_gecici_hata_kalici_kaydedilmez(self):
        (self.kok / "a.txt").write_text("metin", encoding="utf-8")
        depo = Depo(":memory:")
        self.addCleanup(depo.kapat)
        alan = depo.ilk_alan_id()
        kimlik, _ = depo.klasor_ekle(alan, str(self.kok))
        depo.klasor_icerigi_yaz(kimlik, klasor_tarama.tara(str(self.kok))[0], 1)
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError):
            indeksleme.indeksle(depo, alan)
        self.assertEqual(depo.icerik_sayilari(alan), (0, 0))
        self.assertEqual(indeksleme.indeksle(depo, alan).okunan, 1)

    def test_uydurma_slayt_numarasi_bellek_ayirmaz(self):
        a = "http://schemas.openxmlformats.org/drawingml/2006/main"
        xml = f'<sld xmlns:a="{a}"><a:p><a:t>yazı</a:t></a:p></sld>'
        with zipfile.ZipFile(self.kok / "s.pptx", "w") as z:
            for ad in ("slide0", "slide1", "slide999999999"):
                z.writestr(f"ppt/slides/{ad}.xml", xml)
        self.assertEqual([k.sayfa for k in dosya_okuyucu.dosyayi_oku(self.kok / "s.pptx")], [1])

    def test_yalniz_bilinen_guvenli_turler_acilir(self):
        for ad in ("a.pdf", "a.docx", "a.jpeg", "a.PDF"):
            self.assertFalse(ac.calistirilabilir(ad), ad)
        for ad in ("a.bat.", "a.bat ", "a.docm", "a.chm", "a.py", "a", "a.iso"):
            self.assertTrue(ac.calistirilabilir(ad), ad)

    def test_ayni_yol_kendi_kopyasi_sayilmaz(self):
        (self.kok / "a.pdf").write_text("x", encoding="utf-8")
        yol = str(self.kok / "a.pdf")
        sonuc = kopyalar.grupla([Bulunan(yol, "a.pdf", "k", False), Bulunan(yol, "a.pdf", "d › k", False)])
        self.assertEqual((len(sonuc), sonuc[0].kopyalar), (1, []))

    def test_hafta_ayristirma(self):
        self.assertIn(("kelime", "2025"), dosya_bulucu.sorguyu_ayir("2025 hafta notları")[0])
        self.assertEqual(dosya_bulucu.haftalar("h9ekim"), {9})

    def test_konum_yazilamazsa_hata_vermez(self):
        with mock.patch.object(Path, "write_text", side_effect=PermissionError):
            konum_kaydi.kaydet(os.path.join(self.kok, "konum.json"), 1, 2)


if __name__ == "__main__":
    unittest.main()
