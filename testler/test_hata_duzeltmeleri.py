"""Denetimde bulunan hataların geri gelmediğini sınar (ağ yok, ekran yok)."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import ayarlar
from core import iz_gunlugu, veritabani
from core.arama import gommeleme
from core.dosya import dosya_okuyucu
from core.arama.motor import AramaMotoru
from core.arama.gomme import GommeHatasi, baytlara, nokta_carpimi
from core.arama.metin_isleme import kelimelere_ayir
from core.dosya.parcalama import Kesit, satirlari_parcala
from core.model.saglayici import Parca, SaglayiciHatasi, SohbetSaglayici
from core.model.sohbet import Sohbet
from core.veritabani import Depo
from testler.test_arama import SahteGomme
import os
import zipfile
from types import SimpleNamespace
from core import konum_kaydi
from core.arama import dosya_bulucu
from core.arama.dosya_bulucu import Bulunan
from core.dosya import ac, indeksleme, klasor_tarama, kopyalar


def kesit(metin, ad="a.txt", sira=0):
    return Kesit(metin, ad, "metin", bas=1, bit=1, sira=sira)


class Saglayici(SohbetSaglayici):
    ad, model = "sahte", "sahte-1"

    def __init__(self, parcalar=("tamam",), hata=None):
        self.parcalar, self.hata = parcalar, hata

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        for p in self.parcalar:
            yield Parca(p)
        if self.hata:
            raise self.hata


class GeciciKlasorlu(unittest.TestCase):
    def setUp(self):
        self._k = tempfile.TemporaryDirectory()
        self.klasor = Path(self._k.name)
        self.iz = self.klasor / "iz.jsonl"
        self.depo = Depo(":memory:")
        self.alan = self.depo.ilk_alan_id()

    def tearDown(self):
        self.depo.kapat()
        self._k.cleanup()


class SohbetAkisiTesti(GeciciKlasorlu):
    def test_yarim_kalan_cevap_kaydedilmez(self):
        s = Sohbet(Saglayici(("yarım",), SaglayiciHatasi("ağ koptu")), iz_dosyasi=self.iz, depo=self.depo)
        self.assertIn("ağ koptu", "".join(s.gonder("soru")))
        self.assertEqual((s.gecmis, self.depo.sohbetleri_listele(self.alan)), ([], []))

    def test_bos_cevapta_kullanici_uyarilir(self):
        s = Sohbet(Saglayici(("",)), iz_dosyasi=self.iz, depo=self.depo)
        self.assertIn("cevap üretemedi", "".join(s.gonder("soru")))
        self.assertEqual(s.gecmis, [])

    def test_cevap_surerken_alan_degisirse_cevap_eski_alana_yazilir(self):
        diger = self.depo.alan_ekle("Kod")
        s = Sohbet(Saglayici(("bir", "iki")), iz_dosyasi=self.iz, depo=self.depo)
        akis = s.gonder("soru")
        next(akis)
        s.yeni_sohbet(diger)
        list(akis)
        self.assertEqual(len(self.depo.sohbetleri_listele(self.alan)), 1)
        self.assertEqual(self.depo.sohbetleri_listele(diger), [])
        self.assertEqual((s.gecmis, s.sohbet_id), ([], None))

    def test_cevap_surerken_alan_degisip_hata_olursa_cokmez(self):
        s = Sohbet(Saglayici(("bir",), SaglayiciHatasi("x")), iz_dosyasi=self.iz, depo=self.depo)
        akis = s.gonder("soru")
        next(akis)
        s.yeni_sohbet()
        list(akis)
        self.assertEqual(s.gecmis, [])

    def test_yarida_birakilan_akis_soruyu_gecmiste_birakmaz(self):
        s = Sohbet(Saglayici(("bir", "iki")), iz_dosyasi=self.iz, depo=self.depo)
        akis = s.gonder("soru")
        next(akis)
        akis.close()      # uygulama kapanırken olan bu
        self.assertEqual(s.gecmis, [])

    def test_kayit_hatasi_cevabi_dusurmez(self):
        s = Sohbet(Saglayici(), iz_dosyasi=self.iz, depo=self.depo)
        with mock.patch.object(self.depo, "cift_kaydet", side_effect=sqlite3.OperationalError("dolu")):
            cevap = "".join(s.gonder("soru"))
        self.assertIn("kaydedilemedi", cevap)

    def test_cift_kayit_ya_hep_ya_hic(self):
        with self.assertRaises(sqlite3.Error):
            self.depo.cift_kaydet(self.alan, None, "b", "soru", None)   # cevap boş olamaz
        self.assertEqual(self.depo.sohbetleri_listele(self.alan), [])


    def test_ayni_mesaj_hata_alinca_eskisi_silinmez(self):
        s = Sohbet(Saglayici(("ilk",)), iz_dosyasi=self.iz, depo=self.depo)
        list(s.gonder("devam"))
        s.saglayici = Saglayici((), SaglayiciHatasi("x"))
        list(s.gonder("devam"))
        self.assertEqual([(m.rol, m.metin) for m in s.gecmis], [("user", "devam"), ("model", "ilk")])

    def test_bosluktan_ibaret_cevap_kaydedilmez(self):
        s = Sohbet(Saglayici(("   \n",)), iz_dosyasi=self.iz, depo=self.depo)
        self.assertIn("cevap üretemedi", "".join(s.gonder("merhaba")))
        self.assertEqual((s.gecmis, self.depo.sohbetleri_listele(self.alan)), ([], []))


class AramaDuzeltmeTesti(GeciciKlasorlu):
    def test_silinip_eklenen_dosyada_onbellek_tazelenir(self):
        motor = AramaMotoru(self.depo)
        eski, _ = self.depo.dosya_ekle(self.alan, "eski.txt", "metin", 1, "1", [kesit("elma", "eski.txt")])
        self.assertTrue(motor.ara(self.alan, "elma"))
        self.depo.dosya_sil(eski)
        self.depo.dosya_ekle(self.alan, "yeni.txt", "metin", 1, "2", [kesit("kuantum", "yeni.txt")])
        self.assertEqual(motor.ara(self.alan, "elma"), [])
        self.assertEqual(motor.ara(self.alan, "kuantum")[0].kesit.kaynak, "yeni.txt")

    def test_baska_programin_ekledigi_dosya_gorulur(self):
        yol = self.klasor / "v.db"
        bir, iki = Depo(yol), Depo(yol)
        motor = AramaMotoru(bir)
        self.assertEqual(motor.ara(bir.ilk_alan_id(), "kuantum"), [])
        iki.dosya_ekle(iki.ilk_alan_id(), "y.txt", "metin", 1, "h", [kesit("kuantum", "y.txt")])
        self.assertTrue(motor.ara(bir.ilk_alan_id(), "kuantum"))
        bir.kapat(); iki.kapat()

    def test_ingilizce_ve_kod_kelimeleri_bulunur(self):
        belge = kelimelere_ayir("IndexError API IP SQLite")
        for soru in ("index", "api", "ip", "sqlite"):
            self.assertTrue(set(kelimelere_ayir(soru)) <= set(belge), soru)

    def test_turkce_buyuk_harf_hala_eslesir(self):
        self.assertEqual(kelimelere_ayir("IŞIK İŞLEM"), kelimelere_ayir("ışık işlem"))

    def test_kesme_isaretli_ek_ayri_kelime_olmaz(self):
        self.assertEqual(kelimelere_ayir("Python'un TCP’nin"), kelimelere_ayir("Python TCP"))

    def test_iki_parcali_kucuk_i_kelimeyi_bolmez(self):
        self.assertEqual(kelimelere_ayir("İŞLEM".lower()), kelimelere_ayir("işlem"))

    def test_sifir_ve_eksi_adet_sonuc_dondurmez(self):
        self.depo.dosya_ekle(self.alan, "a.txt", "metin", 1, "h", [kesit("deadlock")])
        motor = AramaMotoru(self.depo)
        self.assertEqual((motor.ara(self.alan, "deadlock", adet=0), motor.ara(self.alan, "deadlock", adet=-1)),
                         ([], []))

    def test_eski_boyutlu_vektorler_bildirilir(self):
        self.depo.dosya_ekle(self.alan, "a.txt", "metin", 1, "h",
                             [kesit("deadlock", sira=0), kesit("pilav", sira=1)])
        bir, iki = self.depo.kesitleri_getir(self.alan)
        self.depo.gomme_kaydet("sahte-1", [(bir.kimlik, baytlara([1.0, 0.0])),
                                           (iki.kimlik, baytlara([0.0, 0.0, 1.0]))])
        motor = AramaMotoru(self.depo, SahteGomme())
        motor.ara(self.alan, "thread")
        self.assertEqual(motor.bilgi.gomulu_kesit_sayisi, 1)
        self.assertIn("eski boyutta", motor.bilgi.neden)

    def test_eksik_vektor_donerse_hepsi_gomuldu_denmez(self):
        class Eksik(SahteGomme):
            def gom(self, metinler, gorev="belge"):
                return super().gom(metinler, gorev)[:1]

        self.depo.dosya_ekle(self.alan, "a.txt", "metin", 1, "h", [kesit(f"tcp {i}", sira=i) for i in range(3)])
        d = gommeleme.eksikleri_gom(self.depo, Eksik(), self.alan)
        self.assertEqual((d.yeni_gomulen, d.kalan), (0, 3))
        self.assertTrue(d.hata)

    def test_farkli_boyutlu_vektor_sessizce_hesaplanmaz(self):
        with self.assertRaises(ValueError):
            nokta_carpimi([1, 0, 0], [1, 0])

    def test_boyut_degisince_vektor_yeniden_cikarilir(self):
        self.depo.dosya_ekle(self.alan, "a.txt", "metin", 1, "h", [kesit("deadlock")])
        kid = self.depo.kesitleri_getir(self.alan)[0].kimlik
        self.depo.gomme_kaydet("sahte-1", [(kid, baytlara([1.0, 0.0]))])
        g = SahteGomme(); g.boyut = 3
        motor = AramaMotoru(self.depo, g)
        self.assertTrue(motor.ara(self.alan, "deadlock"))        # eski boyut: çökmeden kelime araması
        self.assertIn("eski boyutta", motor.bilgi.neden)
        self.assertEqual(gommeleme.eksikleri_gom(self.depo, g, self.alan).yeni_gomulen, 1)

    def test_gomme_surerken_silinen_dosya_cokertmez(self):
        self.depo.gomme_kaydet("m", [(999, baytlara([1.0]))])
        self.assertEqual(self.depo.gommeleri_getir(self.alan, "m"), {})

    def test_ikinci_parti_hata_verirse_ilki_kalir(self):
        class IkinciPatlar(SahteGomme):
            def gom(self, metinler, gorev="belge"):
                if self.cagri:
                    raise GommeHatasi("Kota doldu")
                return super().gom(metinler, gorev)

        self.depo.dosya_ekle(self.alan, "a.txt", "metin", 1, "h", [kesit(f"tcp {i}", sira=i) for i in range(6)])
        d = gommeleme.eksikleri_gom(self.depo, IkinciPatlar(), self.alan, toplu=4)
        self.assertEqual((d.yeni_gomulen, d.kalan), (4, 2))
        self.assertEqual(len(self.depo.gommeleri_getir(self.alan, "sahte-1")), 4)

    def test_yalniz_anlamdan_bulunan_sonuc(self):
        self.depo.dosya_ekle(self.alan, "os.md", "metin", 1, "h", [kesit("Semafor ve kilit", "os.md")])
        g = SahteGomme()
        gommeleme.eksikleri_gom(self.depo, g, self.alan)
        s = AramaMotoru(self.depo, g).ara(self.alan, "thread")[0]
        self.assertIsNone(s.kelime_sirasi)
        self.assertIsNotNone(s.anlam_sirasi)


class ParcaDuzeltmeTesti(unittest.TestCase):
    def test_satir_numarasi_bos_satirlari_saymaz(self):
        self.assertEqual(satirlari_parcala(["", "", "merhaba", "dünya", ""]), [("merhaba\ndünya", 3, 4)])

    def test_uzun_paragraflar_sismez_tekrarlanmaz(self):
        p = satirlari_parcala(["a" * 1400, "b" * 1400], ust_uste=1)
        self.assertEqual([len(m) for m, _, _ in p], [1400, 1400])
        karisik = satirlari_parcala(["c" * 1100, "d" * 1600], ust_uste=1)
        self.assertEqual([(b, e) for _, b, e in karisik], [(1, 1), (2, 2)])

    def test_uzun_satirda_kelime_bolunmez(self):
        satir = " ".join(f"kelime{i}" for i in range(600))
        parcalar = satirlari_parcala([satir])
        sozluk = set(satir.split())
        self.assertTrue(all(set(m.split()) <= sozluk for m, _, _ in parcalar))
        self.assertEqual(set(" ".join(m for m, _, _ in parcalar).split()), sozluk)


    def test_ortusme_yerindeki_uzun_adres_bolunmez(self):
        adres = "https://ornek.com/" + "a" * 112
        satir = "kelime " * 95 + adres + " " + "devamkelimesi " * 100
        parcalar = satirlari_parcala([satir])
        self.assertTrue(all(set(m.split()) <= set(satir.split()) for m, _, _ in parcalar))


class DayaniklilikTesti(GeciciKlasorlu):
    def test_bozuk_iz_satiri_atlanir_ve_sonraki_kayit_korunur(self):
        self.iz.write_bytes(b'{"zaman": "2026-12-16 10:00:00"}\n{"zaman": "2026-1')
        iz_gunlugu.kaydet(self.iz, "s", "m", 1, 2, 3)
        kayitlar = iz_gunlugu.oku(self.iz)
        self.assertEqual(len(kayitlar), 2)
        self.assertEqual(kayitlar[-1]["cikis_token"], 3)

    def test_iz_bom_ve_bozuk_degerli_satirlar(self):
        self.iz.write_bytes(
            '{"zaman": "2026-12-16 10:00:00", "giris_token": 1}\n{"zaman": "bozuk"}\n'
            '{"zaman": "2026-12-16 10:00:00", "giris_token": "5"}\n'.encode("utf-8-sig"))
        self.assertEqual([k["giris_token"] for k in iz_gunlugu.oku(self.iz)], [1])

    def test_yarida_kalan_yukseltme_veritabanini_bozmaz(self):
        yol = self.klasor / "v.db"
        with mock.patch.object(veritabani, "_SEMALAR",
                               (veritabani._SEMALAR[0], veritabani._SEMALAR[1] + "BOZUK SQL;", "")):
            with self.assertRaises(sqlite3.Error):
                Depo(yol)
        d = Depo(yol)                                # ikinci açılış "tablo zaten var" demeden tamamlar
        d.dosya_ekle(d.ilk_alan_id(), "a", "metin", 1, "h", [kesit("x")])
        d.kapat()

    def test_yeni_surum_veritabani_geri_dusurulmez(self):
        yol = self.klasor / "v.db"
        db = sqlite3.connect(yol)
        db.execute("PRAGMA user_version = 99"); db.close()
        with self.assertRaises(RuntimeError):
            Depo(yol)

    def test_klasor_ve_kilitli_dosya_anlasilir_hata_verir(self):
        with self.assertRaisesRegex(dosya_okuyucu.DosyaHatasi, "klasör"):
            dosya_okuyucu.dosyayi_oku(self.klasor)
        yol = self.klasor / "a.txt"
        yol.write_text("x", encoding="utf-8")
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError):
            with self.assertRaisesRegex(dosya_okuyucu.DosyaHatasi, "açılamadı"):
                dosya_okuyucu.dosyayi_oku(yol)

    def test_utf16_metin_dosyasi(self):
        yol = self.klasor / "a.txt"
        yol.write_bytes("çalışma".encode("utf-16"))
        self.assertEqual(dosya_okuyucu.dosyayi_oku(yol)[0].metin, "çalışma")

    def test_asiri_uzun_metin_reddedilir(self):
        yol = self.klasor / "a.txt"
        yol.write_text("x" * 100, encoding="utf-8")
        with mock.patch.object(ayarlar, "MAKS_METIN_KARAKTER", 50):
            with self.assertRaisesRegex(dosya_okuyucu.DosyaHatasi, "çok uzun"):
                dosya_okuyucu.dosyayi_oku(yol)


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
