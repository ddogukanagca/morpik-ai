import os
import unittest

from core import klasor_sorulari
from core.dosya.klasor_tarama import Oge

KOK = os.path.join("C:", os.sep, "x", "Dersler")


def oge(yol, klasor=False, boyut=1, degisme=1):
    return KOK, Oge(yol.replace("/", os.sep), klasor, boyut, degisme)


OGELER = [
    oge("linux", True), oge("linux/a.pdf", degisme=5), oge("linux/b.pptx", boyut=9),
    oge("linux/alt", True), oge("linux/alt/c.pdf"), oge("Yeni klasör", True), oge("Yeni klasör/d.jpg"),
    oge("e.docx"),
]


class KlasorSorusuTesti(unittest.TestCase):
    def sor(self, soru):
        return klasor_sorulari.cevapla(soru, OGELER, [KOK])

    def test_klasordeki_dosya_sayisi_alt_klasorlerle(self):
        for soru in ("linux klasorunde kaç dosya var", "linux klasöründe kaç tane dosya var?"):
            c = self.sor(soru)
            self.assertIn("linux klasöründe (Dersler) 3 dosya var: 2 PDF, 1 PowerPoint.", c.metin, soru)
            self.assertEqual(sorted(b.ad for b in c.bulunanlar), ["a.pdf", "b.pptx", "c.pdf"])

    def test_tur_toplam_ve_liste(self):
        self.assertIn("2 PDF dosyası", self.sor("linux klasöründe kaç pdf var").metin)
        self.assertIn("Dersler klasöründe 5 dosya", self.sor("toplam kaç dosya var").metin)
        self.assertEqual(len(self.sor("linux klasöründe neler var").bulunanlar), 3)
        self.assertEqual(self.sor("linux klasöründe en son eklenen dosya").bulunanlar[0].ad, "a.pdf")
        self.assertEqual(self.sor("linux klasöründe en büyük dosya").bulunanlar[0].ad, "b.pptx")

    def test_alt_klasor_sayisi(self):
        self.assertIn("1 alt klasör", self.sor("linux klasöründe kaç klasör var").metin)

    def test_dosyanin_icini_soran_cumle_klasor_sanilmaz(self):
        self.assertIsNone(self.sor("yapay zeka linux notunda neler var"))
        self.assertIsNotNone(self.sor("dersler linux klasöründe neler var"))

    def test_baska_sorular_klasor_sorusu_degil(self):
        for soru in ("deadlock nedir", "linux klasörü nerede", "bir süreçte kaç durum vardır",
                     "olmayan klasöründe kaç dosya var"):
            self.assertIsNone(self.sor(soru), soru)


class DenetimDuzeltmeleri(unittest.TestCase):
    OGELER = [("C:\\d", Oge("linux", True, 0, 1.0)),
              ("C:\\d", Oge(os.path.join("linux", "a.pdf"), False, 1, 1.0)),
              ("C:\\d", Oge("9. hafta", True, 0, 1.0)),
              ("C:\\d", Oge(os.path.join("9. hafta", "b.pdf"), False, 1, 1.0))]

    def metin(self, soru):
        return klasor_sorulari.cevapla(soru, self.OGELER, ["C:\\d"]).metin

    def test_dosya_sorusu_klasor_adi_sonda_olunca_alt_klasor_saymaz(self):
        self.assertIn("1 PDF dosyası", self.metin("kaç pdf var linux klasöründe"))
        self.assertIn("1 dosya var", self.metin("kaç dosya var linux klasöründe"))
        self.assertIn("alt klasör", self.metin("kaç klasör var"))

    def test_hafta_adli_klasor(self):
        cevap = self.metin("9. hafta klasöründe kaç dosya var")
        self.assertIn("9. hafta klasöründe", cevap)
        self.assertIn("1 dosya", cevap)


if __name__ == "__main__":
    unittest.main()
