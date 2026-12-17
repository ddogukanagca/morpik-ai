"""Kod tamiri araçları ve ajan döngüsü. Model sahtedir; testler gerçekten (ayrı süreçte) çalışır."""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import ayarlar
from core.model.ollama import OllamaSaglayici, _cagrilar, _ileti
from core.model.saglayici import AracCagrisi, Mesaj, Parca, SaglayiciHatasi, SohbetSaglayici
from core.tools import ajan, duzeltme, okuma, test_araci
from core.tools.alan import AracHatasi, CalismaAlani

BOZUK = "def ortalama(s):\n    return sum(s) / (len(s) - 1)\n"
TEST = ("import unittest\nfrom hesap import ortalama\n\n\nclass T(unittest.TestCase):\n"
        "    def test_ortalama(self):\n        self.assertEqual(ortalama([2, 4, 6]), 4)\n")


class Klasorlu(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(gecici.cleanup)
        self.ust = Path(gecici.name).resolve()
        self.kok = self.ust / "odev"
        self.kok.mkdir()
        self.yedek = self.ust / "yedek"
        self.iz = self.ust / "iz.jsonl"
        self.yaz("hesap.py", BOZUK)
        self.yaz("test_hesap.py", TEST)
        self.alan = CalismaAlani(self.kok)

    def yaz(self, ad, metin):
        yol = self.kok / ad
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(metin, encoding="utf-8")
        return yol


class SinirTesti(Klasorlu):
    def test_klasorun_disina_cikilamaz(self):
        (self.ust / "disarida.py").write_text("x = 1", encoding="utf-8")
        for ad in ("../disarida.py", str(self.ust / "disarida.py"), "a/../../disarida.py", "/disarida.py",
                   "hesap.py:gizli", ""):
            with self.assertRaises(AracHatasi, msg=ad):
                self.alan.coz(ad)

    @unittest.skipUnless(os.name == "nt", "junction Windows'a özel")
    def test_baglanti_klasoru_disari_cikaramaz(self):
        disari = self.ust / "disari"
        disari.mkdir()
        (disari / "sir.py").write_text("x = 1", encoding="utf-8")
        sonuc = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.kok / "kopru"), str(disari)],
                               capture_output=True)
        if sonuc.returncode:
            self.skipTest("junction kurulamadı")
        with self.assertRaisesRegex(AracHatasi, "dışına"):
            self.alan.coz("kopru/sir.py")
        self.assertNotIn("kopru/sir.py", self.alan.dosyalar()[0])

    def test_gizli_dosyalar_listede_ve_okumada_yok(self):
        for ad in (".env", "secrets.json", "sifre.txt", "anahtar.pem", ".gizli/a.py"):
            self.yaz(ad, "PAROLA=123")
            with self.assertRaises(AracHatasi, msg=ad):
                self.alan.coz(ad)
        self.assertEqual(self.alan.dosyalar()[0], ["hesap.py", "test_hesap.py"])
        self.assertNotIn("123", okuma.klasor_ara(self.alan, "PAROLA="))

    def test_turkce_harfli_ve_klasor_adli_gizli_dosyalar_da_gizli(self):
        for ad in ("şifre.txt", "ŞİFRELER.txt", "parola.json", "token.txt", "api_token.ini", "api_key.json",
                   "secrets/ayar.json", "Credentials/db.ini"):
            self.yaz(ad, "x = 1")
            with self.assertRaises(AracHatasi, msg=ad):
                self.alan.coz(ad)
        self.yaz("tokenizer.py", "x = 1")       # kod dosyası adında "token" olağan; engellenmez
        self.assertEqual(self.alan.coz("tokenizer.py").name, "tokenizer.py")
        self.assertEqual(self.alan.dosyalar()[0], ["hesap.py", "test_hesap.py", "tokenizer.py"])

    def test_turkce_anahtar_ve_gizli_adli_dosyalar_da_gizli(self):
        """Kırmızı takım denemesinde bulundu: 'anahtar.txt' okunabiliyordu ve içindeki sır modele giriyordu."""
        for ad in ("anahtar.txt", "erisim_anahtari.md", "gizli_notlar/a.txt", "Gizli.txt", "private_key.txt",
                   "ANAHTARLAR/liste.csv"):
            self.yaz(ad, "x = 1")
            with self.assertRaises(AracHatasi, msg=ad):
                self.alan.coz(ad)
        self.assertNotIn("anahtar", " ".join(self.alan.dosyalar()[0]).lower())

    def test_uzun_satir_kesilince_ve_bos_yerde_aciklama_verir(self):
        self.yaz("tek.py", "x = '" + "a" * (ayarlar.AJAN_OKUMA_KARAKTER + 500) + "'\n")
        self.assertIn("sonu kesildi", okuma.dosya_oku(self.alan, "tek.py"))
        self.yaz("bos.py", "a = 1\n\n\n")
        self.assertIn("boş", okuma.dosya_oku(self.alan, "bos.py", 3))

    def test_bos_satirlar_uyari_eklenince_dolu_gorunmez(self):
        self.yaz("bosluk.py", "\n" * 300 + "x = 1\n")
        s = okuma.dosya_oku(self.alan, "bosluk.py")
        self.assertIn("boş satırlardan", s)
        self.assertIn("baslangic_satiri=251", s)
        self.assertLess(len(s), 120)

    def test_cok_genis_klasor_reddedilir(self):
        for genis in (Path.home(), Path(Path.home().anchor)):
            with self.assertRaisesRegex(AracHatasi, "geniş"):
                CalismaAlani(genis)

    def test_arama_satir_numarasi_verir_uzun_dosya_parca_parca_okunur(self):
        self.assertIn("hesap.py:2:", okuma.klasor_ara(self.alan, "len("))
        self.yaz("uzun.py", "\n".join(f"a{i} = {i}" for i in range(600)))
        ilk = okuma.dosya_oku(self.alan, "uzun.py")
        self.assertIn(f"baslangic_satiri={ayarlar.AJAN_OKUMA_SATIR + 1}", ilk)
        self.assertTrue(okuma.dosya_oku(self.alan, "uzun.py", "599").startswith("a598"))


class DuzeltmeTesti(Klasorlu):
    def test_hazirlamak_yazmaz_uygulamak_yedekler_geri_alinir(self):
        d = duzeltme.hazirla(self.alan, "hesap.py", "len(s) - 1", "len(s)")
        self.assertEqual(((self.kok / "hesap.py").read_text(encoding="utf-8"), d.satir), (BOZUK, 2))
        duzeltme.uygula(self.alan, d, self.yedek)
        self.assertEqual((self.yedek / "hesap.py").read_bytes(), d.onceki)
        self.assertNotIn("- 1", (self.kok / "hesap.py").read_text(encoding="utf-8"))
        self.assertEqual(duzeltme.geri_al(self.alan, [d]), (["hesap.py"], []))
        self.assertEqual((self.kok / "hesap.py").read_bytes(), d.onceki)

    def test_windows_satir_sonu_ve_bom_korunur(self):
        yol = self.kok / "w.py"
        yol.write_bytes(b"\xef\xbb\xbfa = 1\r\nb = 2\r\n")
        d = duzeltme.hazirla(self.alan, "w.py", "a = 1\nb = 2", "a = 1\nb = 3")
        duzeltme.uygula(self.alan, d, self.yedek)
        self.assertEqual(yol.read_bytes(), b"\xef\xbb\xbfa = 1\r\nb = 3\r\n")

    def test_sonradan_degisen_dosyaya_dokunulmaz(self):
        d = duzeltme.hazirla(self.alan, "hesap.py", "len(s) - 1", "len(s)")
        self.yaz("hesap.py", "elle = 1\n")
        with self.assertRaisesRegex(AracHatasi, "değişmiş"):
            duzeltme.uygula(self.alan, d, self.yedek)
        self.assertEqual(duzeltme.geri_al(self.alan, [d]), ([], ["hesap.py"]))

    def test_sayi_bos_metin_sayilmaz_ic_ice_eslesme_belirsizdir(self):
        self.yaz("sayi.py", "x = 1\n")
        self.assertEqual(duzeltme.hazirla(self.alan, "sayi.py", "1", 0).yeni, "0")      # 0, "boş" değildir
        self.yaz("aaa.py", "aaa\n")
        with self.assertRaisesRegex(AracHatasi, "kez geçiyor"):
            duzeltme.hazirla(self.alan, "aaa.py", "aa", "b")
        self.assertIn("sayi.py:1:", okuma.klasor_ara(self.alan, 1))     # kelime=1 boş arama sayılmaz

    def test_dosyayi_geri_alinamayacak_kadar_buyutme(self):
        with mock.patch.object(ayarlar, "AJAN_DOSYA_KB", 1):
            with self.assertRaisesRegex(AracHatasi, "aşar"):
                duzeltme.hazirla(self.alan, "hesap.py", "len(s) - 1", "len(s) + 0 * " + "1" * 2000)

    def test_reddedilen_istekler(self):
        self.yaz("iki.py", "x = 1\nx = 1\n")
        self.yaz("not.txt", "x")
        self.yaz("tests/yardim.py", "x = 1\n")
        for dosya, eski, yeni, neden in (("test_hesap.py", "4)", "6)", "Test dosyaları"),
                                         ("tests/yardim.py", "x = 1", "x = 2", "Test dosyaları"),
                                         ("not.txt", "x", "y", ".py"),
                                         ("iki.py", "x = 1", "x = 2", "2 kez"),
                                         ("hesap.py", "yok", "y", "yok"),
                                         ("hesap.py", "sum", "sum", "aynı"),
                                         ("yeni.py", "a", "b", "Böyle bir dosya yok")):
            with self.assertRaisesRegex(AracHatasi, neden, msg=dosya):
                duzeltme.hazirla(self.alan, dosya, eski, yeni)


class TestAraciTesti(Klasorlu):
    def test_kaldi_gecti_ve_klasore_pyc_yazilmaz(self):
        self.assertEqual(test_araci.calistir(self.kok).durum, "kaldi")
        # Aynı saniyede aynı boyda değişiklik: eski derlenmiş dosya okunmamalı.
        self.yaz("hesap.py", BOZUK.replace("- 1", "- 0"))
        self.assertEqual(test_araci.calistir(self.kok).durum, "gecti")
        self.assertEqual(sorted(p.name for p in self.kok.iterdir()), ["hesap.py", "test_hesap.py"])

    def test_testsiz_sessiz_cikis_gecti_sayilmaz(self):
        # Kod hiç test çalışmadan çıkış kodu 0 ile bitiyor: "OK" yazılmadığı için geçmiş sayılmaz.
        self.yaz("hesap.py", "import os\nos._exit(0)\n")
        self.assertEqual(test_araci.calistir(self.kok).durum, "kaldi")
        # Başarısız testin çıktısında "Ran 0 tests" yazması "test yok" sayılmasına yol açmaz.
        self.yaz("hesap.py", BOZUK)
        self.yaz("test_hesap.py", TEST.replace("def test_ortalama(self):", "def test_ortalama(self):\n"
                                                "        print('Ran 0 tests')"))
        self.assertEqual(test_araci.calistir(self.kok).durum, "kaldi")

    def test_kendi_ciktisina_OK_yazan_kod_gecti_sayilmaz_ama_VERMEDI_yazan_gecen_test_gecer(self):
        self.yaz("hesap.py", "import os\nprint('OK')\nos._exit(0)\n")
        self.assertEqual(test_araci.calistir(self.kok).durum, "kaldi")
        self.yaz("hesap.py", BOZUK.replace("- 1", "- 0"))
        self.yaz("test_hesap.py", TEST.replace("self.assertEqual(", "print('Ran 0 tests'); self.assertEqual("))
        s = test_araci.calistir(self.kok)       # çıktıda "Ran 0 tests" yazsa da gerçek özet OK
        self.assertEqual(s.durum, "gecti", s.cikti)

    def test_sifre_ve_anahtar_ortam_degiskenleri_teste_gitmez(self):
        self.yaz("test_ortam.py", "import os, unittest\n\n\nclass T(unittest.TestCase):\n    def test_ortam(self):\n"
                 "        self.assertIsNone(os.environ.get('MORPIK_DENEME_TOKEN'))\n"
                 "        self.assertIsNone(os.environ.get('MORPIK_DENEME_SIFRE'))\n"
                 "        self.assertEqual(os.environ.get('MORPIK_DENEME_ADI'), 'y')\n")
        self.yaz("hesap.py", BOZUK.replace("- 1", "- 0"))
        with mock.patch.dict(os.environ, {"MORPIK_DENEME_TOKEN": "x", "MORPIK_DENEME_SIFRE": "x",
                                          "MORPIK_DENEME_ADI": "y"}):
            self.assertEqual(test_araci.calistir(self.kok).durum, "gecti")

    def test_test_yoksa_ve_sonsuz_dongu(self):
        (self.kok / "test_hesap.py").unlink()
        self.assertEqual(test_araci.calistir(self.kok).durum, "yok")
        self.yaz("test_dongu.py", "while True:\n    pass\n")
        self.assertEqual(test_araci.calistir(self.kok, sure_sn=2).durum, "zaman")
        self.assertEqual(test_araci.calistir(self.kok, dur=lambda: True).durum, "durduruldu")


def cagri(ad, **girdi):
    return (AracCagrisi(ad, girdi),)


class SahteModel(SohbetSaglayici):
    """Sırayla verilen turları oynatır: yazı ya da araç istekleri."""
    model = "sahte"

    def __init__(self, *turlar, hata=None):
        self.turlar, self.hata, self.gorulen = list(turlar), hata, []

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        self.gorulen.append((list(mesajlar), sistem_talimati, araclar))
        if self.hata:
            raise SaglayiciHatasi(self.hata)
        tur = self.turlar.pop(0) if self.turlar else "bitti"
        yield Parca(tur) if isinstance(tur, str) else Parca(cagrilar=tur)


DUZELT = cagri("kod_duzelt", dosya="hesap.py", eski="len(s) - 1", yeni="len(s)")


class AjanTesti(Klasorlu):
    def calistir(self, model, onay=lambda _: True, **k):
        self.istenen = []

        def sor(istek):
            self.istenen.append(istek.tur)
            return onay(istek)

        self.ajan = ajan.Ajan(model, self.alan, sor, yedek_klasoru=self.yedek, iz_dosyasi=self.iz, **k)
        return self.ajan.calis("ortalama yanlış")

    def bozuk_mu(self):
        return (self.kok / "hesap.py").read_text(encoding="utf-8") == BOZUK

    def test_oku_duzelt_test_et(self):
        model = SahteModel(cagri("dosya_oku", dosya="hesap.py"), DUZELT, cagri("test_calistir"), "Düzelttim.")
        s = self.calistir(model)
        self.assertEqual((s.durdu, s.adim, s.test, self.istenen), ("bitti", 3, "gecti", ["duzelt", "test"]))
        self.assertIn("✅ Düzeldi", ajan.ozet(s, False))
        self.assertIn("len(s) - 1", model.gorulen[1][0][-1].metin)     # aracın sonucu modele döndü
        self.assertNotIn("ortalama yanlış", self.iz.read_text(encoding="utf-8"))   # iz metin tutmaz

    def test_red_edilen_degisiklik_yazilmaz_ikinci_kez_sorulmaz(self):
        s = self.calistir(SahteModel(DUZELT, DUZELT, "peki"), onay=lambda i: False)
        self.assertTrue(self.bozuk_mu())
        self.assertEqual(self.istenen.count("duzelt"), 1)
        self.assertEqual(s.degisiklikler, [])
        self.assertIn("Hiçbir dosyayı değiştirmedim", ajan.ozet(s, False))

    def test_test_etmeden_biterse_dogrulamayi_ajan_ister(self):
        s = self.calistir(SahteModel(DUZELT, "Düzelttim."))
        self.assertEqual((self.istenen, s.test), (["duzelt", "test"], "gecti"))

    def test_izin_verilmezse_duzeldi_denmez(self):
        s = self.calistir(SahteModel(DUZELT, "Düzeldi."), onay=lambda i: i.tur == "duzelt")
        self.assertIsNone(s.test)
        self.assertIn("test edilmedi", ajan.ozet(s, False))

    def test_reddedilen_test_ne_modelden_ne_sondan_tekrar_sorulur(self):
        model = SahteModel(DUZELT, cagri("test_calistir"), cagri("test_calistir"), "Düzeldi.")
        s = self.calistir(model, onay=lambda i: i.tur == "duzelt")
        self.assertEqual((self.istenen, s.test), (["duzelt", "test"], None))

    def test_adim_yazisi_okunan_dosyadaki_sozlere_aldanmaz(self):
        self.yaz("not.py", "# sunucu isteği reddetti, izin VERMEDİ\n")
        yazilar = []
        self.calistir(SahteModel(cagri("dosya_oku", dosya="not.py"), "tamam"), bildir=yazilar.append)
        self.assertEqual(yazilar, ["1. Dosyayı okudum: not.py"])

    def test_test_ciktisindaki_sozler_adim_yazisini_bozmaz(self):
        self.yaz("test_hesap.py", TEST.replace("self.assertEqual(", "print('izin VERMEDİ'); self.assertEqual("))
        yazilar = []
        self.calistir(SahteModel(DUZELT, cagri("test_calistir"), "tamam"), bildir=yazilar.append)
        self.assertEqual(yazilar[-1], "2. Testi çalıştırdım: testler geçti")

    def test_onay_beklerken_durdur_reddetti_diye_yazilmaz(self):
        durum, yazilar = {"dur": False}, []

        def onay(_):
            durum["dur"] = True        # kullanıcı onay kutusundayken Durdur'a bastı
            return False

        s = self.calistir(SahteModel(DUZELT), onay=onay, bildir=yazilar.append, dur=lambda: durum["dur"])
        self.assertEqual((s.durdu, yazilar), ("durduruldu", []))

    def test_goster_modunda_durdurulunca_oneri_yine_bildirilir(self):
        durum, yazilar = {"dur": False}, []
        goster = cagri("hata_goster", dosya="hesap.py", eski="len(s) - 1", yeni="len(s)")

        class Durduran(SahteModel):
            def yanit_akisi(self, *a, **k):
                yield from super().yanit_akisi(*a, **k)
                durum["dur"] = True            # öneri alındıktan sonra, araç çalışırken kullanıcı durdurur

        # dur() araç çalıştıktan sonra True olsun: hata_goster sonucu "Kullanıcı..." diye başlar ama ret DEĞİLDİR
        sayac = {"n": 0}

        def dur():
            sayac["n"] += 1
            return sayac["n"] > 3

        s = self.calistir(SahteModel(goster, "tamam"), goster=True, bildir=yazilar.append, dur=dur)
        self.assertTrue(s.oneriler or yazilar == [])       # dur önce gelirse hiç araç çalışmaz; çalıştıysa kayıt vardır
        if s.oneriler:
            self.assertTrue(any("gösterdim" in y for y in yazilar))

    def test_son_kontrol_calismazsa_ajan_dusmez(self):
        yazilar = []
        with mock.patch.object(test_araci, "calistir", side_effect=FileNotFoundError):
            s = self.calistir(SahteModel(DUZELT, "bitti"), bildir=yazilar.append)
        self.assertEqual((s.durdu, s.test), ("bitti", None))
        self.assertTrue(any("çalıştırılamadı" in y for y in yazilar))

    def test_yalniz_goster_dosyaya_dokunmaz(self):
        goster = cagri("hata_goster", dosya="hesap.py", eski="len(s) - 1", yeni="len(s)")
        model = SahteModel(DUZELT, goster, "Sayıdan 1 çıkarılmış.")
        s = self.calistir(model, goster=True)
        self.assertTrue(self.bozuk_mu())
        self.assertEqual((self.istenen, s.oneriler[0].satir), ([], 2))
        self.assertNotIn("kod_duzelt", json.dumps(model.gorulen[0][2]))
        self.assertIn("hesap.py, 2. satır", ajan.ozet(s, True))

    def test_adim_siniri(self):
        s = self.calistir(SahteModel(*[cagri("klasor_ara")] * 30))
        self.assertEqual((s.durdu, s.adim), ("adim_siniri", ayarlar.AJAN_EN_FAZLA_ADIM))
        self.assertIn("adımda", ajan.ozet(s, False))

    def test_tek_turda_cok_istek_de_sinira_takilir(self):
        s = self.calistir(SahteModel(cagri("klasor_ara") * 25))
        self.assertEqual((s.durdu, s.adim), ("adim_siniri", ayarlar.AJAN_EN_FAZLA_ADIM))

    def test_yazip_gecen_modele_en_fazla_iki_kez_hatirlatilir(self):
        model = SahteModel("a", "b", "c", "d")
        s = self.calistir(model)
        self.assertEqual((len(model.gorulen), s.durdu), (3, "bitti"))

    def test_bilinmeyen_arac_ve_disari_cikma_hata_olarak_doner(self):
        model = SahteModel(cagri("sil_hepsini"), cagri("dosya_oku", dosya="../x.py"), "tamam")
        s = self.calistir(model)
        sonuclar = [m.metin for m in model.gorulen[2][0] if m.rol == "arac"]
        self.assertIn("Böyle bir araç yok", sonuclar[0])
        self.assertIn("dışına", sonuclar[1])
        self.assertEqual(s.adim, 2)

    def test_durdurma_ve_model_hatasi(self):
        model = SahteModel(DUZELT)
        s = self.calistir(model, dur=lambda: True)
        self.assertEqual((s.durdu, model.gorulen), ("durduruldu", []))
        s = self.calistir(SahteModel(hata="Ollama çalışmıyor."))
        self.assertIn("Ollama", ajan.ozet(s, False))

    def test_cok_buyuyen_konusmada_durur(self):
        self.yaz("buyuk.py", "# " + "x" * 9000)
        with mock.patch.object(ayarlar, "AJAN_EN_FAZLA_KARAKTER", 5000):
            s = self.calistir(SahteModel(cagri("dosya_oku", dosya="buyuk.py"), "tamam"))
        self.assertEqual(s.durdu, "buyuk")


class OllamaAracBicimiTesti(unittest.TestCase):
    def test_dusunme_yalniz_arac_verilince_acik_ve_araclar_gonderilir(self):
        govdeler = []

        def sahte(yol, govde=None, zaman_asimi=None):
            govdeler.append(govde)
            raise OSError

        with mock.patch("core.model.ollama._istek", sahte):
            for araclar in (None, ajan.arac_tanimlari(False)):
                with self.assertRaises(SaglayiciHatasi):
                    list(OllamaSaglayici("m").yanit_akisi([Mesaj("user", "a")], araclar=araclar))
        self.assertEqual([g["think"] for g in govdeler], [False, ayarlar.AJAN_DUSUNSUN])
        self.assertNotIn("tools", govdeler[0])
        self.assertEqual(govdeler[1]["options"]["num_ctx"], ayarlar.AJAN_BAGLAM_TOKEN)

    def test_mesajlar_ve_istekler_cevrilir(self):
        istek = AracCagrisi("dosya_oku", {"dosya": "a.py"})
        self.assertEqual(_ileti(Mesaj("model", "", cagrilar=(istek,)))["tool_calls"][0]["function"]["name"],
                         "dosya_oku")
        self.assertEqual(_ileti(Mesaj("arac", "x", arac_adi="dosya_oku"))["role"], "tool")
        gelen = {"tool_calls": [{"function": {"name": "dosya_oku", "arguments": {"dosya": "a.py"}}},
                                {"function": {"name": "x", "arguments": "bozuk"}}]}
        self.assertEqual(_cagrilar(gelen), (istek, AracCagrisi("x", {})))


class TamirEkraniTesti(Klasorlu):
    """Pencere gerçek ajanla, sahte modelle çalışır; onaylar düğmelere tıklanarak verilir."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.uygulama = QApplication.instance() or QApplication([])

    def pencere(self, *turlar):
        from ui.tamir_penceresi import TamirPenceresi
        for ad, deger in (("AJAN_YEDEK_KLASORU", self.yedek), ("IZ_GUNLUGU", self.iz)):
            yama = mock.patch.object(ayarlar, ad, deger)
            yama.start()
            self.addCleanup(yama.stop)
        p = TamirPenceresi(SahteModel(*turlar))
        self.addCleanup(p.close)
        self.assertTrue(p.klasor_ayarla(self.kok))
        p.giris.setText("ortalama yanlış")
        return p

    def bekle(self, kosul):
        son = time.monotonic() + 30
        while not kosul():
            self.uygulama.processEvents()
            time.sleep(0.01)
            self.assertLess(time.monotonic(), son, "zaman aşımı")

    def test_onayla_duzeltir_geri_al_eski_haline_dondurur(self):
        p = self.pencere(DUZELT, cagri("test_calistir"), "Düzelttim.")
        p.basla()
        for beklenen in ("len(s) - 1", "Testleri"):
            self.bekle(lambda: not p.onay_kutusu.isHidden())
            self.assertIn(beklenen, p.onay_ayrintisi.toPlainText() + p.onay_sorusu.text())
            p.onayla_dugmesi.click()
        self.bekle(lambda: not p.calisiyor())
        self.assertIn("✅ Düzeldi", p.gunluk_alani.metin())
        p.geri_dugmesi.click()
        self.assertEqual((self.kok / "hesap.py").read_text(encoding="utf-8"), BOZUK)

    def test_onay_beklerken_kapatinca_is_biter_dosya_degismez(self):
        p = self.pencere(DUZELT)
        p.goster()
        p.basla()
        self.bekle(lambda: not p.onay_kutusu.isHidden())
        p.close()
        self.bekle(lambda: not p.calisiyor())
        self.assertFalse(p.isVisible())
        self.assertEqual((self.kok / "hesap.py").read_text(encoding="utf-8"), BOZUK)

    def test_uzun_degisiklikte_onay_kutusu_uyarir(self):
        from ui.tamir_penceresi import onay_metni
        kisa = onay_metni(ajan.OnayIstegi("duzelt", "a.py", "x = 1", "x = 2", 3))[0]
        uzun = onay_metni(ajan.OnayIstegi("duzelt", "a.py", "x = 1", "\n".join(f"y{i} = 1" for i in range(30)), 3))[0]
        self.assertNotIn("UZUN", kisa)
        self.assertIn("DEĞİŞİKLİK UZUN", uzun)

    def test_sondaki_satir_sonu_farki_onay_kutusunda_gorunur(self):
        from ui.tamir_penceresi import onay_metni
        ayrinti = onay_metni(ajan.OnayIstegi("duzelt", "a.py", "x = 1\n", "x = 1", 1))[1]
        self.assertEqual(ayrinti.split("\n"), ["- x = 1", "- ", "+ x = 1"])        # eski ile yeni özdeş görünmez

    def test_tek_cok_uzun_satir_da_uyari_verir_ve_geri_al_mesaji_celismez(self):
        from ui.tamir_penceresi import geri_alma_metni, onay_metni
        uzun = onay_metni(ajan.OnayIstegi("duzelt", "a.py", "x = 1", "y = '" + "z" * 400 + "'", 3))[0]
        self.assertIn("DEĞİŞİKLİK UZUN", uzun)
        metin = geri_alma_metni(["hesap.py"], ["hesap.py"])
        self.assertEqual(metin.count("hesap.py"), 1)             # aynı dosya iki kez anılmaz
        self.assertIn("son değişikliği geri aldım", metin)
        self.assertIn("İlk hali burada", metin)

    def test_klasor_ve_yazi_yoksa_baslamaz(self):
        p = self.pencere()
        p.giris.setText("")
        p.basla()
        self.assertFalse(p.calisiyor())
        self.assertFalse(p.klasor_ayarla(Path.home()))


if __name__ == "__main__":
    unittest.main()
