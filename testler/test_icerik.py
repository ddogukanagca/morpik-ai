import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from core import icerik_arama, soru_turu, yerel_cevap
from core.arama.motor import AramaMotoru
from core.dosya import dosya_ekleme, dosya_okuyucu, indeksleme
from core.dosya.parcalama import etiket
from core.model.akilli_mod import AkilliMod
from core.model.sohbet import Sohbet
from core.veritabani import Depo


def pptx_yaz(yol, *slaytlar):
    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    with zipfile.ZipFile(yol, "w") as z:
        for no, satirlar in enumerate(slaytlar, start=1):
            paragraflar = "".join(f"<a:p><a:r><a:t>{s}</a:t></a:r></a:p>" for s in satirlar)
            z.writestr(f"ppt/slides/slide{no}.xml", f'<sld xmlns:a="{a}">{paragraflar}</sld>')


class Temel(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.gecici = Path(gecici.name)
        self.kok = self.gecici / "dersler"
        (self.kok / "isletim").mkdir(parents=True)
        self.yaz("isletim/h9.txt", "Deadlock: iki işlemin birbirinin kaynağını sonsuza kadar beklemesidir.")
        self.yaz("isletim/h9 kopya.txt", "Deadlock: iki işlemin birbirinin kaynağını sonsuza kadar beklemesidir.")
        self.yaz("linux.txt", "chmod komutu dosya izinlerini değiştirir.")
        self.depo = Depo(":memory:")
        self.addCleanup(self.depo.kapat)
        self.alan = self.depo.ilk_alan_id()
        self.kimlik, _ = self.depo.klasor_ekle(self.alan, str(self.kok))

    def yaz(self, ad, metin):
        (self.kok / ad).write_text(metin, encoding="utf-8")

    def indeksle(self):
        yerel_cevap.klasorleri_yenile(self.depo, self.alan, en_eski_sn=0)
        return indeksleme.indeksle(self.depo, self.alan)

    def akilli(self):
        return AkilliMod(AramaMotoru(self.depo))

    def adlar(self):
        return sorted(d["ad"] for d in self.depo.dosyalari_listele(self.alan, klasorden_de=True))


class IndeksTesti(Temel):
    def test_ayni_icerik_bir_kez_saklanir_elle_eklenen_listesine_girmez(self):
        self.indeksle()
        self.assertEqual(len(self.adlar()), 2)
        self.assertEqual(self.depo.dosyalari_listele(self.alan), [])
        self.assertEqual(self.depo.icerik_sayilari(self.alan), (3, 0))

    def test_degismeyen_dosya_yeniden_okunmaz_degisen_okunur(self):
        self.indeksle()
        with mock.patch.object(dosya_okuyucu, "dosyayi_oku", side_effect=AssertionError):
            self.assertEqual(self.indeksle().okunan, 0)
        self.yaz("linux.txt", "grep komutu satır arar, chown sahibi değiştirir.")
        self.assertEqual(self.indeksle().okunan, 1)
        metinler = " ".join(k.metin for k in self.depo.kesitleri_getir(self.alan))
        self.assertIn("grep", metinler)
        self.assertNotIn("chmod", metinler)          # eski içerik aramadan çıktı

    def test_silinen_dosya_ve_cikarilan_klasor_aramadan_cikar(self):
        self.indeksle()
        (self.kok / "linux.txt").unlink()
        self.indeksle()
        self.assertNotIn("linux.txt", self.adlar())
        self.depo.klasor_sil(self.kimlik)
        self.assertEqual(self.adlar(), [])

    def test_elle_de_eklenen_dosya_klasor_cikinca_kalir(self):
        self.indeksle()
        dosya_ekleme.dosya_ekle(self.depo, self.alan, self.kok / "linux.txt")
        self.depo.klasor_sil(self.kimlik)
        self.assertEqual(self.adlar(), ["linux.txt"])

    def test_okunamayan_dosya_kaydedilir_tekrar_denenmez(self):
        (self.kok / "bozuk.pdf").write_bytes(b"pdf degil")
        self.assertEqual(self.indeksle().okunamayan, 1)
        self.assertEqual(self.indeksle().okunamayan, 0)
        self.assertEqual(self.depo.icerik_sayilari(self.alan)[1], 1)

    def test_powerpoint_slayt_numarasiyla_okunur(self):
        pptx_yaz(self.kok / "sunum.pptx", ["Giriş"], [], ["Enerjinin korunumu", "Kinetik enerji"])
        kesitler = dosya_okuyucu.dosyayi_oku(self.kok / "sunum.pptx")
        self.assertEqual(etiket(kesitler[-1]), "sunum.pptx · Slayt 3")
        self.assertIn("Kinetik enerji", kesitler[-1].metin)


class IcerikCevabiTesti(Temel):
    def setUp(self):
        super().setUp()
        self.indeksle()

    def sor(self, soru):
        return yerel_cevap.cevapla(self.depo, self.alan, soru, akilli=self.akilli())

    def test_adda_olmayan_kelime_dosyanin_icinde_bulunur(self):
        c = self.sor("deadlock nedir")
        self.assertIn("içinde", c.metin)
        self.assertIn("Deadlock", c.kaynaklar[0].alinti)
        self.assertTrue(c.kaynaklar[0].yol.endswith(".txt") and os.path.exists(c.kaynaklar[0].yol))

    def test_ilgisiz_soru_bulamadim_der(self):
        c = self.sor("kuantum dolanıklık ve kara delik nedir")
        self.assertEqual((c.kaynaklar, c.bulunanlar), ([], []))
        self.assertIn("bulamadım", c.metin)

    def test_yer_sorusunda_ad_tutuyorsa_icine_bakilmaz(self):
        c = self.sor("linux dosyası nerede")
        self.assertEqual(c.kaynaklar, [])
        self.assertEqual(c.bulunanlar[0].ad, "linux.txt")

    def test_kart_yolu_ve_alintisi_saklanir(self):
        s = Sohbet(None, depo=self.depo, akilli=self.akilli(), iz_dosyasi=self.gecici / "iz.jsonl")
        "".join(s.gonder("deadlock nedir"))
        kaynak = self.depo.mesajlari_kaynaklariyla(s.sohbet_id)[1][1][0]
        self.assertEqual((kaynak.yol, kaynak.alinti), (s.son_kaynaklar[0].yol, s.son_kaynaklar[0].alinti))


class SoruTuruTesti(unittest.TestCase):
    def test_yer_ve_aciklama_sorulari(self):
        for metin in ("vize notu nerede", "linux klasörü", "yz dosyasını bul"):
            self.assertTrue(soru_turu.yer_sorusu(metin), metin)
            self.assertFalse(soru_turu.aciklama_sorusu(metin), metin)
        for metin in ("deadlock nedir", "TCP ile UDP farkı", "süreç nasıl oluşur", "chmod komutunu açıkla",
                      "termodinamiğin yasaları nelerdir", "sesin hızı neye bağlıdır", "hangi ışınlar var"):
            self.assertTrue(soru_turu.aciklama_sorusu(metin), metin)
        self.assertFalse(soru_turu.aciklama_sorusu("yapay zeka vize"))

    def test_alinti_kelimenin_oldugu_yerden_baslar(self):
        metin = "giriş " * 100 + "deadlock burada anlatılıyor " + "son " * 100
        parca = icerik_arama.alinti(metin, icerik_arama.konu_kelimeleri("deadlock"), 80)
        self.assertIn("deadlock", parca)
        self.assertTrue(parca.startswith("…") and parca.endswith("…"))


if __name__ == "__main__":
    unittest.main()
