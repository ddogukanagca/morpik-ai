"""Gemini denetiminde bulunan ve düzeltilen hataların testleri (arayüz, sohbet, arama, dosya okuma)."""
import io
import json
import os
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import ayarlar
from core import yerel_cevap
from core.arama import dosya_bulucu
from core.arama.motor import AramaMotoru, Sonuc
from core.dosya import dosya_okuyucu
from core.dosya.klasor_tarama import Oge
from core.dosya.parcalama import Kesit
from core.arama.gomme import GommeHatasi
from core.model.ollama import KAPALI, OllamaGomme, OllamaSaglayici
from core.model.saglayici import Mesaj, SaglayiciHatasi, SohbetSaglayici
from testler.test_akilli_mod import Kaydeden, Temel
from ui import yazisma

SIFIR = "\u200b"


class UzunSozcukBolmeTesti(unittest.TestCase):
    def test_kalin_isaret_ve_atif_bozulmaz(self):
        s = yazisma._bolunebilir("**gerçekleştirilebilir**")
        self.assertTrue(s.startswith("**") and s.endswith("**"))      # işaretlerin yanına nokta girmez
        self.assertEqual(s.replace(SIFIR, ""), "**gerçekleştirilebilir**")
        self.assertTrue(yazisma._bicimle("**gerçekleştirilebilir**").startswith("<b>"))
        k = yazisma._bolunebilir("bilgisayarlarımızda,[1]")
        self.assertTrue(k.endswith(",[1]"))
        self.assertIn('color:', yazisma._bicimle("bilgisayarlarımızda,[1]"))        # atıf hâlâ renkli

    def test_yol_ayraclardan_ve_uzun_kosudan_14_karakterde_bolunur(self):
        yol = "C:/Users/ddogu/Belgeler/ders_notlari_final.pdf"
        self.assertEqual(yazisma._bolunebilir(yol).replace(SIFIR, ""), yol)
        self.assertIn("/" + SIFIR, yazisma._bolunebilir(yol))
        duz = "abcdefghijklmnopqrstuvwxyz0123456789"
        bolunmus = yazisma._bolunebilir(duz)
        self.assertEqual(bolunmus.count(SIFIR), 2)                   # her harfin arasına DEĞİL
        self.assertEqual(bolunmus.split(SIFIR)[0], duz[:14])

    def test_isaretsiz_uzun_diziler_de_bolunur_ama_isaretlere_dokunulmaz(self):
        dizi = "a=1,b=2,c=3,d=4,e=5,f=6,g=7,h=8"
        self.assertIn(SIFIR, yazisma._bolunebilir(dizi))                         # sağa taşıp kırpılmasın
        self.assertEqual(yazisma._bolunebilir(dizi).replace(SIFIR, ""), dizi)
        atif = yazisma._bolunebilir("uzun_degisken_adi_[1]")
        self.assertNotIn(SIFIR + "[", atif)
        self.assertNotIn("[" + SIFIR, atif)
        self.assertNotIn("*" + SIFIR, yazisma._bolunebilir("**cokuzunbirkelimeyazilmis**"))

    def test_aralik_atfi_ve_ardisik_ayraclar(self):
        self.assertNotIn(SIFIR, yazisma._bolunebilir("gerçekleştirilebilir[1-3]").split("[", 1)[1])
        self.assertIn("color:", yazisma._bicimle("bilgisayarlarımızda,[1-3]"))        # aralık atfı renkli kalır
        cizgi = yazisma._bolunebilir("-" * 70)
        self.assertGreaterEqual(cizgi.count(SIFIR), 4)                               # "-----" çizgisi de sarılır
        self.assertEqual(cizgi.replace(SIFIR, ""), "-" * 70)

    def test_kisa_metin_degismez(self):
        self.assertEqual(yazisma._bolunebilir("Bu sade bir cümle ve kısa kelimeler"),
                         "Bu sade bir cümle ve kısa kelimeler")


class ArayuzTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.uygulama = QApplication.instance() or QApplication([])

    def test_dosya_listesindeki_adlar_bicimlenmez(self):
        ek = yazisma.Ek()
        self.assertFalse(ek.icerik.bicimli)
        ek.icerik.yaz("\n\n- taslak.pdf\n`v2`.txt")
        html = ek.icerik._html()
        self.assertIn("- taslak.pdf", html)
        self.assertIn("`v2`.txt", html)
        self.assertNotIn("•", html)

    def test_her_zaman_ustte_degisince_sohbet_kapanmaz(self):
        from ui.maskot_penceresi import MaskotPenceresi
        maskot = MaskotPenceresi()
        gizlendi = []
        maskot.gizlendi.connect(lambda: gizlendi.append(1))
        maskot.show()
        maskot.ustte_ayarla(False)
        self.uygulama.processEvents()
        self.assertEqual((gizlendi, maskot.isVisible()), ([], True))
        maskot.hide()                                    # kullanıcı gerçekten gizlerse sinyal yine gelir
        self.assertEqual(gizlendi, [1])
        maskot.close()


class BaglamButcesiTesti(Temel):
    """İlgisiz uzun parçalar, ilgili parçaların yerini bütçeyle doldurmasın."""

    def hazirla(self):
        uzun = " ".join(f"alakasiz{i}" for i in range(190))                  # ~2200 karakter, 'mutex' yok
        ilgili = "mutex kilit mekanizmasidir ve ortak veriyi korur " * 15      # ~750 karakter
        kesitler = [Kesit(m, "not.pdf", "pdf", sayfa=n, sira=n)
                    for n, m in enumerate([uzun, uzun + " b", ilgili, ilgili + " c"], start=1)]
        self.depo.dosya_ekle(self.alan, "not.pdf", "pdf", 10, "ozet", kesitler)
        kayitli = self.depo.kesitleri_getir(self.alan)
        ilk_iki = len(kayitli[0].metin) + len(kayitli[1].metin)          # ilgisiz ikili bütçeye sığar...
        self.assertLessEqual(ilk_iki, ayarlar.MAKS_BAGLAM_KARAKTER)
        self.assertGreater(ilk_iki + len(kayitli[2].metin), ayarlar.MAKS_BAGLAM_KARAKTER)    # ...ilgiliyi dışarı iter
        sonuclar = [Sonuc(k, 1.0 / (n + 1)) for n, k in enumerate(kayitli, start=1)]
        yama = mock.patch.object(AramaMotoru, "ara", return_value=sonuclar)
        yama.start()
        self.addCleanup(yama.stop)

    def test_model_yolu_ilgili_parcalari_butce_yuzunden_kaybetmez(self):
        self.hazirla()
        sohbet = self.sohbet(Kaydeden())          # taban sınıfta hazir() yok sayılmasın (hep True)
        self.assertTrue(sohbet.saglayici.hazir())
        sohbet.yalniz_dosyadan = True
        h = sohbet._modele_gidecekse("mutex nedir?", [], self.alan)
        self.assertIsNotNone(h)
        self.assertEqual(len(h.sonuclar), 2)
        self.assertTrue(all("mutex" in s.kesit.metin for s in h.sonuclar))

    def test_yerel_cevap_ilgili_parcalari_butce_yuzunden_kaybetmez(self):
        self.hazirla()
        c = yerel_cevap.cevapla(self.depo, self.alan, "mutex nedir?", [], self.akilli)
        self.assertEqual(len(c.kaynaklar), 2)


class SohbetYarisiTesti(Temel):
    def test_kayit_sirasinda_sohbet_degistirmek_alanlari_yarim_birakmaz(self):
        sohbet = self.sohbet(Kaydeden())
        eski = self.depo.sohbet_ekle(self.alan, "eski")
        self.depo.cift_kaydet(self.alan, eski, "eski", "soru", "cevap", [], ())
        gorulen = []
        gercek = self.depo.mesajlari_getir

        def yavas(sohbet_id):
            # DB okunurken (kilit dışı) başka iş parçacığının gördüğü durum: sohbet_id henüz DEĞİŞMEMİŞ olmalı
            gorulen.append(sohbet.sohbet_id)
            return gercek(sohbet_id)

        with mock.patch.object(self.depo, "mesajlari_getir", yavas):
            sohbet.ac(eski)
        self.assertEqual(gorulen, [None])
        self.assertEqual((sohbet.sohbet_id, len(sohbet.gecmis)), (eski, 2))

    def test_ac_ve_yeni_sohbet_kayit_kilidini_bekler(self):
        sohbet = self.sohbet(Kaydeden())
        eski = self.depo.sohbet_ekle(self.alan, "eski")
        for cagri in (lambda: sohbet.ac(eski), sohbet.yeni_sohbet, lambda: sohbet._son_yaz(sohbet.gecmis, son_kaynaklar=[1])):
            bitti = threading.Event()
            with sohbet._kayit_kilidi:                       # arka plandaki kayıt kilidi tutuyor
                is_parcacigi = threading.Thread(target=lambda: (cagri(), bitti.set()), daemon=True)
                is_parcacigi.start()
                self.assertFalse(bitti.wait(0.3), "kilit tutulurken değişiklik yapılmamalı")
            self.assertTrue(bitti.wait(5), "kilit bırakılınca iş bitmeli")      # ölü kilit yok
            is_parcacigi.join(5)

    def test_derin_arama_sirasinda_baska_sohbete_gecilirse_rontgen_ezilmez(self):
        sohbet = self.sohbet(Kaydeden())
        self.depo.dosya_ekle(self.alan, "d.pdf", "pdf", 10, "o", [Kesit("mutex kilit", "d.pdf", "pdf", sayfa=1, sira=1)])
        gecis = threading.Event()
        gercek = self.akilli.hazirla

        def hazirla(*a, **k):
            h = gercek(*a, **k)
            sohbet.yeni_sohbet()          # arama sürerken kullanıcı başka sohbete geçti
            gecis.set()
            return h

        with mock.patch.object(self.akilli, "hazirla", hazirla):
            list(sohbet.gonder("mutex nedir"))
        self.assertTrue(gecis.is_set())
        self.assertIsNone(sohbet.son_hazirlik)


class SaglayiciSozlesmesiTesti(unittest.TestCase):
    def test_taban_sinif_hazir_der_ve_depo_yoksa_klasor_sorusu_cokmez(self):
        self.assertTrue(SohbetSaglayici().hazir())
        from core.model.sohbet import Sohbet
        self.assertFalse(Sohbet(Kaydeden(), depo=None)._klasorden_cevaplanir("kaç dosya var?", 1))


class HaftaAramasiTesti(unittest.TestCase):
    OGELER = [("C:/k", Oge(os.path.join(*y.split("/")), k, 0 if k else 100, 0)) for y, k in (     # gerçek ayırıcı (\\)
        ("Dersler", True), ("Dersler/9. Hafta - Süreçler.pdf", False), ("Dersler/8. Hafta - Bellek.pdf", False),
        ("Dersler/Hafta 9", True), ("Dersler/Hafta 9/sunum.pdf", False),
        ("Dersler/Hafta 8", True), ("Dersler/Hafta 8/sunum.pdf", False))]

    def bul(self, soru):
        return [b.konum.split(" › ", 1)[1].replace(" › ", "/") + "/" + b.ad       # "k › Dersler › Hafta 9"
                for b in dosya_bulucu.bul(soru, self.OGELER, None).bulunanlar]

    def test_nokta_ile_yazilan_hafta_adi_taninir(self):
        self.assertEqual(dosya_bulucu.haftalar("9. Hafta - Süreçler.pdf"), {9})
        self.assertEqual(dosya_bulucu.haftalar("Hafta 9"), {9})
        self.assertEqual(self.bul("9. hafta dosyası nerede?"), ["Dersler/9. Hafta - Süreçler.pdf", "Dersler/Hafta 9"])

    def test_hafta_klasoru_yalniz_diger_terim_de_tutuyorsa_dosyalari_getirir(self):
        # "ödev" hiçbir dosyada yok: klasördeki ilgisiz dosyalar Hafta 9 klasörünün önüne dökülmemeli
        self.assertEqual(self.bul("9. hafta ödev nerede?")[-1:], ["Dersler/Hafta 9"])
        self.assertNotIn("Dersler/Hafta 9/sunum.pdf", self.bul("9. hafta ödev nerede?")[:-1])

    def test_hafta_sayisi_yanlis_bulunmaz(self):
        for ad in ("ders2_hafta9.pdf", "v2_hafta9.pdf", "lab1-hafta9.pdf"):
            self.assertEqual(dosya_bulucu.haftalar(ad), {9}, ad)
        self.assertEqual(dosya_bulucu.haftalar("25. hafta_raporu.pdf"), set())          # 25 hafta yok
        self.assertEqual(dosya_bulucu.haftalar("2025.09. hafta.pdf"), set())
        self.assertEqual(dosya_bulucu.haftalar("0. hafta"), set())
        self.assertEqual(dosya_bulucu.haftalar("2025_H1", kisa=False), set())            # klasörde kısa "H1" sayılmaz
        self.assertEqual(dosya_bulucu.haftalar("H1_rapor.pdf"), {1})                     # dosya adında sayılır (eski davranış)

    def test_hafta_klasorundeki_dosya_digerlerinden_once_gelir(self):
        for soru in ("9. hafta sunumu nerede?", "hafta 9 sunum"):
            self.assertEqual(self.bul(soru), ["Dersler/Hafta 9/sunum.pdf"], soru)


def pptx_yaz(yol, slaytlar, sira=None):
    """slaytlar: {dosya_no: [satırlar]}; sira: sunumdaki sıra (dosya numaraları) — verilmezse sıra bilgisi yok."""
    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    with zipfile.ZipFile(yol, "w") as z:
        for no, satirlar in slaytlar.items():
            govde = "".join(f"<a:p><a:r><a:t>{x}</a:t></a:r></a:p>" for x in satirlar)
            z.writestr(f"ppt/slides/slide{no}.xml", f'<sld xmlns:a="{a}">{govde}</sld>')
        if sira:
            p = "http://schemas.openxmlformats.org/presentationml/2006/main"
            r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
            z.writestr("ppt/presentation.xml", f'<presentation xmlns="{p}" xmlns:r="{r}"><sldIdLst>'
                       + "".join(f'<sldId id="{256 + n}" r:id="rId{no}"/>' for n, no in enumerate(sira)) + "</sldIdLst></presentation>")
            z.writestr("ppt/_rels/presentation.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       + "".join(f'<Relationship Id="rId{no}" Target="slides/slide{no}.xml"/>' for no in slaytlar) + "</Relationships>")


class OfficeOkumaTesti(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(gecici.cleanup)
        self.kok = Path(gecici.name)

    def test_pptx_slayt_numarasi_sunumdaki_siradan_gelir(self):
        # slide5.xml sunumda BİRİNCİ, slide1.xml ikinci: sürüklenip yeri değişmiş
        pptx_yaz(self.kok / "s.pptx", {1: ["ikinci slayt"], 5: ["birinci slayt"]}, sira=[5, 1])
        kesitler = dosya_okuyucu.dosyayi_oku(self.kok / "s.pptx")
        self.assertEqual([(k.sayfa, "birinci" in k.metin) for k in kesitler], [(1, True), (2, False)])

    def test_pptx_sira_bilgisi_yoksa_dosya_adindaki_numara(self):
        pptx_yaz(self.kok / "s.pptx", {2: ["bu ikinci"]})
        self.assertEqual([k.sayfa for k in dosya_okuyucu.dosyayi_oku(self.kok / "s.pptx")], [2])

    def test_pptx_satir_sonu_kelimeleri_yapistirmaz(self):
        a = "http://schemas.openxmlformats.org/drawingml/2006/main"
        with zipfile.ZipFile(self.kok / "b.pptx", "w") as z:
            z.writestr("ppt/slides/slide1.xml", f'<sld xmlns:a="{a}"><a:p><a:r><a:t>satir1</a:t></a:r><a:br/>'
                       f'<a:r><a:t>satir2</a:t></a:r></a:p></sld>')
        self.assertIn("satir1 satir2", dosya_okuyucu.dosyayi_oku(self.kok / "b.pptx")[0].metin)

    def test_docx_birlestirilmis_hucre_bir_kez_okunur(self):
        try:
            from docx import Document
        except ImportError:
            self.skipTest("python-docx yok")
        belge = Document()
        tablo = belge.add_table(rows=1, cols=3)
        birlesik = tablo.cell(0, 0).merge(tablo.cell(0, 2))
        birlesik.text = "BASLIK"
        belge.save(str(self.kok / "t.docx"))
        metin = " ".join(k.metin for k in dosya_okuyucu.dosyayi_oku(self.kok / "t.docx"))
        self.assertEqual(metin.count("BASLIK"), 1)

    def test_pptx_mutlak_hedef_yolu_ve_docx_dikey_birlesme(self):
        # Target="/ppt/slides/slide2.xml" biçimi (bazı programlar böyle yazar) ve ters sıra
        pptx_yaz(self.kok / "m.pptx", {1: ["bir"], 2: ["iki"]}, sira=[2, 1])
        with zipfile.ZipFile(self.kok / "m.pptx") as z:
            icerik = {ad: z.read(ad) for ad in z.namelist()}
        icerik["ppt/_rels/presentation.xml.rels"] = icerik["ppt/_rels/presentation.xml.rels"].replace(b'Target="slides/', b'Target="/ppt/slides/')
        with zipfile.ZipFile(self.kok / "m.pptx", "w") as z:
            for ad, veri in icerik.items():
                z.writestr(ad, veri)
        self.assertIn("iki", dosya_okuyucu.dosyayi_oku(self.kok / "m.pptx")[0].metin)
        try:
            from docx import Document
        except ImportError:
            self.skipTest("python-docx yok")
        belge = Document()
        tablo = belge.add_table(rows=3, cols=2)
        tablo.cell(0, 0).merge(tablo.cell(2, 0)).text = "BOLUM"       # dikey birleşme
        for n in range(3):
            tablo.cell(n, 1).text = f"satir{n}"
        belge.save(str(self.kok / "v.docx"))
        metin = " ".join(k.metin for k in dosya_okuyucu.dosyayi_oku(self.kok / "v.docx"))
        self.assertEqual(metin.count("BOLUM"), 1)

    def test_kilitli_office_dosyasi_gecici_hata_sayilir(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("python-docx yok: docx yolu başka nedenle de geçici sayılır")
        (self.kok / "k.docx").write_bytes(b"x")
        (self.kok / "k.pptx").write_bytes(b"x")
        with mock.patch.object(dosya_okuyucu.zipfile, "ZipFile", side_effect=PermissionError):
            for ad in ("k.docx", "k.pptx"):
                with self.assertRaises(dosya_okuyucu.DosyaHatasi, msg=ad) as hata:
                    dosya_okuyucu.dosyayi_oku(self.kok / ad)
                self.assertTrue(hata.exception.gecici, ad)


class TestSonucuYorumuTesti(unittest.TestCase):
    def sonuc(self, testler):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as k:
            Path(k, "test_x.py").write_text(testler, encoding="utf-8")
            from core.tools import test_araci
            return test_araci.calistir(k).durum

    def test_atlanan_test_ve_kapanis_ciktisi_gecti_sayilir(self):
        govde = "import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self): pass\n"
        self.assertEqual(self.sonuc(govde + "    @unittest.skip('x')\n    def test_b(self): pass\n"), "gecti")
        self.assertEqual(self.sonuc("import atexit\natexit.register(lambda: print('OK sonrasi cikti'))\n" + govde), "gecti")

    def test_OKAY_gibi_sozcukler_OK_sayilmaz(self):
        self.assertEqual(self.sonuc("import os, sys\nsys.stderr.write('Ran 1 test in 0.001s\\n\\nOKAY\\n')\nsys.stderr.flush()\nos._exit(0)\n"), "kaldi")

    def test_ran_0_tests_yazip_cokenler_ve_bos_klasor(self):
        self.assertEqual(self.sonuc("print('Ran 0 tests in 0.000s\\n\\nOK')\nimport sys\nsys.exit(1)\n"), "kaldi")
        self.assertEqual(self.sonuc("x = 1\n"), "yok")        # test_ içermeyen dosya


class OllamaBozukYanitTesti(unittest.TestCase):
    def akis(self, *satirlar):
        yama = mock.patch("core.model.ollama._istek", lambda *a, **k: io.BytesIO(b"\n".join(satirlar) + b"\n"))
        yama.start()
        self.addCleanup(yama.stop)
        return list(OllamaSaglayici("m").yanit_akisi([Mesaj("user", "a")]))

    def test_message_null_bos_parca_sayilir(self):
        parcalar = self.akis(b'{"message": null, "done": true}')
        self.assertEqual([p.metin for p in parcalar], [""])
        parcalar = self.akis(b'{"message": {"content": null}, "done": true}')
        self.assertEqual([p.metin for p in parcalar], [""])

    def test_beklenmeyen_ve_bozuk_yanit_anlasilir_hata_olur_kapali_denmez(self):
        with self.assertRaisesRegex(SaglayiciHatasi, "beklenmeyen"):
            self.akis(b"[1, 2]")
        with self.assertRaises(SaglayiciHatasi) as hata:
            self.akis(b"{bozuk json")
        self.assertNotEqual(str(hata.exception), KAPALI)
        self.assertIn("bozuk", str(hata.exception))

    def test_string_olmayan_icerik_ve_bozuk_arac_istegi_cokmez(self):
        parcalar = self.akis(b'{"message": {"content": 123, "tool_calls": [null, {"function": null}]}, "done": true}')
        self.assertEqual([p.metin for p in parcalar], [""])
        self.assertEqual(len(parcalar[0].cagrilar), 1)           # bozuk istek boş girdiyle geçer, çökmez

    def test_gomme_hata_ve_bos_yanitlari(self):
        for icerik, beklenen in ((b'{"embeddings": [null]}', "beklenmeyen"), (json.dumps({"embeddings": [["a"] * ayarlar.GOMME_BOYUTU]}).encode(), "beklenmeyen"), (b'{"error": "sigmadi"}', "sigmadi"), (b'{"embeddings": null}', "beklenmeyen"),
                                 (b'{"baska": 1}', "beklenmeyen"), (b"[1]", "beklenmeyen")):
            with mock.patch("core.model.ollama._istek", lambda *a, **k: io.BytesIO(icerik)):
                with self.assertRaisesRegex(GommeHatasi, beklenen):
                    OllamaGomme().gom(["a"])


if __name__ == "__main__":
    unittest.main()
