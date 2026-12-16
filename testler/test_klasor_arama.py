import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import veritabani, yerel_cevap
from core.arama import dosya_bulucu
from core.arama.motor import AramaMotoru
from core.dosya import ac, dosya_ekleme, klasor_tarama
from core.model.akilli_mod import AkilliMod
from core.model.sohbet import Sohbet
from core.veritabani import Depo


class Temel(unittest.TestCase):
    DOSYALAR = (
        "linux/Hafta 5 - Süreç Yönetimi.pdf",
        "linux/Uygulama 4 - Süreç Yönetimi ve Görev Zamanlama.pdf",
        "isletim/bim323h910kasm_abc.pdf",
        "isletim/bim323h9labsorulari1_abc.pdf",
        "isletim/bim323h11labsorulari_abc.pdf",
        "vize/BIM323 - Vize - 2025-2026.pdf",
        "yz/Yapay Zeka Vize Notu.pdf",
        "yz/bim319yapayzekaveuygulamalarhafta3_abc.pdf",
        "fvea/Hafta6_Isik_ve_EM_Tayf.pptx",
        "araclar/kur.bat",
        ".gizli/sir.txt",
        "~$gecici.docx",
    )

    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.gecici = Path(gecici.name)
        self.kok = self.gecici / "3.sınıf"
        for ad in self.DOSYALAR:
            yol = self.kok / ad
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_text("x", encoding="utf-8")
        self.depo = Depo(":memory:")
        self.addCleanup(self.depo.kapat)
        self.alan = self.depo.ilk_alan_id()

    def klasor_ekle(self):
        kimlik, _ = self.depo.klasor_ekle(self.alan, str(self.kok))
        yerel_cevap.klasorleri_yenile(self.depo, self.alan)
        return kimlik

    def bul(self, soru):
        s = dosya_bulucu.bul(soru, self.depo.klasor_ogeleri(self.alan), 6)
        return [b.ad for b in s.bulunanlar], s


class TaramaTesti(Temel):
    def test_gizli_ve_gecici_dosyalar_listeye_girmez(self):
        ogeler, kesildi = klasor_tarama.tara(str(self.kok))
        adlar = {o.goreli.replace(os.sep, "/") for o in ogeler}
        self.assertFalse(kesildi)
        self.assertIn("linux", adlar)
        self.assertIn("yz/Yapay Zeka Vize Notu.pdf", adlar)
        self.assertFalse([a for a in adlar if "gizli" in a or "~$" in a])

    def test_sinir_ve_olmayan_klasor(self):
        ogeler, kesildi = klasor_tarama.tara(str(self.kok), sinir=3)
        self.assertEqual((len(ogeler), kesildi), (3, True))
        self.assertIsNone(klasor_tarama.tara(str(self.kok / "yok")))

    def test_yeni_dosya_yenilenince_gorunur_disk_yoksa_eski_liste_kalir(self):
        self.klasor_ekle()
        (self.kok / "linux" / "yeni odev.txt").write_text("x", encoding="utf-8")
        self.assertNotIn("yeni odev.txt", self.bul("yeni odev")[0])
        yerel_cevap.klasorleri_yenile(self.depo, self.alan, en_eski_sn=0)
        self.assertIn("yeni odev.txt", self.bul("yeni odev")[0])
        with mock.patch.object(klasor_tarama, "tara", return_value=None):
            yerel_cevap.klasorleri_yenile(self.depo, self.alan, en_eski_sn=0)
        self.assertIn("yeni odev.txt", self.bul("yeni odev")[0])

    def test_listeden_cikarinca_dosyalar_diskte_kalir(self):
        kimlik = self.klasor_ekle()
        self.depo.klasor_sil(kimlik)
        self.assertEqual(self.depo.klasor_ogeleri(self.alan), [])
        self.assertTrue((self.kok / "yz" / "Yapay Zeka Vize Notu.pdf").exists())


class BulmaTesti(Temel):
    def setUp(self):
        super().setUp()
        self.klasor_ekle()

    def test_soru_kelimeleri_atilir_turkce_harf_fark_etmez(self):
        adlar, s = self.bul("yapay zeka vize notu nerede?")
        self.assertEqual(adlar[0], "Yapay Zeka Vize Notu.pdf")
        self.assertEqual(s.eksik, ())
        self.assertIn("Hafta 5 - Süreç Yönetimi.pdf", self.bul("surec yonetimi")[0])

    def test_hafta_numarasi(self):
        self.assertEqual(sorted(self.bul("işletim 9. hafta")[0]),
                         ["bim323h910kasm_abc.pdf", "bim323h9labsorulari1_abc.pdf"])
        self.assertEqual(self.bul("hafta 11 lab soruları")[0], ["bim323h11labsorulari_abc.pdf"])
        self.assertEqual(dosya_bulucu.haftalar("bim323h137aralik1"), {13})
        self.assertEqual(dosya_bulucu.haftalar("bim323h45ekim"), {4})
        self.assertEqual(dosya_bulucu.haftalar("Hafta45"), {4, 5})

    def test_klasor_sorusu_once_klasoru_verir(self):
        adlar, s = self.bul("vize klasörü nerede")
        self.assertEqual(adlar[0], "vize")
        self.assertTrue(all(b.klasor_mu for b in s.bulunanlar))
        self.assertEqual(self.bul("ışık sunumları")[0][0], "Hafta6_Isik_ve_EM_Tayf.pptx")
        self.assertEqual(self.bul("vize pdfleri")[1].eksik, ())

    def test_tur_adi_ve_eksik_terim(self):
        self.assertEqual(self.bul("ışık sunumu")[0][0], "Hafta6_Isik_ve_EM_Tayf.pptx")
        adlar, s = self.bul("işletim sistemleri vize")
        self.assertIn("BIM323 - Vize - 2025-2026.pdf", adlar[:2])
        self.assertEqual(s.eksik, ("sistemleri",))
        self.assertEqual(self.bul("uzaylı tarifi")[0], [])


class YazimHatasiTesti(Temel):
    def setUp(self):
        super().setUp()
        self.klasor_ekle()

    def test_yanlis_yazilan_kelime_yakinini_bulur(self):
        for soru, beklenen in (("yonteimi", "Süreç"), ("termodnamik", None), ("zkea notu", "Zeka"),
                               ("yapya zeka", "Zeka")):
            adlar, s = self.bul(soru)
            if beklenen:
                self.assertTrue(adlar and beklenen in adlar[0], (soru, adlar))
                self.assertTrue(s.duzeltmeler, soru)
        self.assertEqual(self.bul("uzaylı tarifi")[0], [])

    def test_dogru_yazilinca_duzeltme_yapilmaz(self):
        self.assertEqual(self.bul("yapay zeka")[1].duzeltmeler, ())


class ModelsizSohbetTesti(Temel):
    def sohbet(self):
        return Sohbet(None, depo=self.depo, akilli=AkilliMod(AramaMotoru(self.depo)))

    def test_klasor_yokken_yol_gosterir(self):
        self.assertIn("klasörünü seç", "".join(self.sohbet().gonder("vize nerede")))

    def test_selamlasma_aranmaz(self):
        self.klasor_ekle()
        s = self.sohbet()
        self.assertIn("Merhaba", "".join(s.gonder("merhaba")))
        self.assertEqual(s.son_bulunanlar, [])

    def test_bulunanlar_saklanir_ve_eski_sohbette_geri_gelir(self):
        self.klasor_ekle()
        s = self.sohbet()
        self.assertIn("sonuç buldum", "".join(s.gonder("yapay zeka vize notu nerede")))
        self.assertEqual(s.son_bulunanlar[0].konum, "3.sınıf › yz")
        self.assertEqual(self.depo.bulunanlari_getir(s.sohbet_id)[1][0].yol, s.son_bulunanlar[0].yol)

    def test_eklenen_dosyanin_icinden_kart(self):
        yol = self.gecici / "ders.txt"
        yol.write_text("Deadlock: işlemlerin birbirini beklemesi.", encoding="utf-8")
        dosya_ekleme.dosya_ekle(self.depo, self.alan, yol)
        s = self.sohbet()
        "".join(s.gonder("deadlock nedir"))
        self.assertEqual(s.son_kaynaklar[0].etiket, "ders.txt · Satır 1")


class KopyaTesti(Temel):
    def setUp(self):
        super().setUp()
        for ad, icerik in (("yz/rapor.pdf", "ayni"), ("vize/rapor.pdf", "ayni"),
                           ("linux/rapor kopyasi.pdf", "ayni"), ("fvea/rapor.pdf", "BASK")):
            (self.kok / ad).write_text(icerik, encoding="utf-8")
        self.klasor_ekle()

    def test_birebir_aynilar_tek_sonuc_adi_ayni_icerigi_farkli_olan_ayri(self):
        c = yerel_cevap.cevapla(self.depo, self.alan, "rapor nerede")
        self.assertIn("2 sonuç", c.metin)
        sayilar = sorted(len(b.kopyalar) for b in c.bulunanlar)
        self.assertEqual(sayilar, [0, 2])

    def test_kopyalar_eski_sohbette_geri_gelir(self):
        s = Sohbet(None, depo=self.depo)
        "".join(s.gonder("rapor nerede"))
        geri = self.depo.bulunanlari_getir(s.sohbet_id)[1]
        self.assertEqual([b.kopyalar for b in geri], [b.kopyalar for b in s.son_bulunanlar])


class KopyaSurumTesti(Temel):
    def test_surum_5_veritabani_yukselir_bulunanlar_kalir(self):
        yol = self.gecici / "eski.db"
        with mock.patch.object(veritabani, "SURUM", 5), \
                mock.patch.object(veritabani, "_SEMALAR", veritabani._SEMALAR[:5]):
            d = Depo(yol)
            sid = d.sohbet_ekle(d.ilk_alan_id(), "b")
            d.mesaj_ekle(sid, "user", "soru")
            d.mesaj_ekle(sid, "model", "cevap")
            d._db.execute("INSERT INTO bulunan SELECT id, 1, 'y', 'a', 'k', 0 FROM mesaj WHERE rol = 'model'")
            d._db.commit()
            d.kapat()
        d = Depo(yol)
        self.assertEqual(d.bulunanlari_getir(sid)[1][0].kopyalar, [])
        d.kapat()


class AcmaTesti(Temel):
    def test_program_dosyasi_acilmaz(self):
        with mock.patch("os.startfile", create=True) as baslat:
            with self.assertRaisesRegex(ac.AcmaHatasi, "program"):
                ac.ac(self.kok / "araclar" / "kur.bat")
            with self.assertRaisesRegex(ac.AcmaHatasi, "yerinde değil"):
                ac.ac(self.kok / "yok.pdf")
            ac.ac(self.kok / "yz" / "Yapay Zeka Vize Notu.pdf")
        baslat.assert_called_once()


if __name__ == "__main__":
    unittest.main()
