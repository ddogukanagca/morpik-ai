import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.dosya import dosya_okuyucu, parcalama
from core.dosya.dosya_okuyucu import DosyaHatasi
from core.dosya.parcalama import Kesit, etiket, satirlari_parcala
from core.veritabani import Depo
from core.dosya import indeksleme


class ParcalamaTesti(unittest.TestCase):
    def test_kisa_metin_tek_parca_ve_satir_araligi(self):
        self.assertEqual(satirlari_parcala(["a", "b", "c"], hedef=100), [("a\nb\nc", 1, 3)])

    def test_uzun_metin_bolunur_her_satir_en_az_bir_parcada(self):
        satirlar = [f"satir numarasi {i} " + "x" * 30 for i in range(1, 101)]
        parcalar = satirlari_parcala(satirlar, hedef=300, ust_uste=2)
        self.assertGreater(len(parcalar), 5)
        kapsanan = set()
        for metin, bas, bit in parcalar:
            self.assertLessEqual(bas, bit)
            self.assertEqual(len(metin.splitlines()), bit - bas + 1)   # aralık metinle tutarlı
            kapsanan.update(range(bas, bit + 1))
        self.assertEqual(kapsanan, set(range(1, 101)))

    def test_ardisik_parcalar_ust_uste_biner(self):
        satirlar = [f"satir {i} " + "x" * 40 for i in range(1, 60)]
        p = satirlari_parcala(satirlar, hedef=300, ust_uste=2)
        self.assertLessEqual(p[1][1], p[0][2])          # ikincinin başı birincinin sonundan önce/aynı
        self.assertGreater(p[1][1], p[0][1])            # ama ilerliyor

    def test_bos_satirda_kesmeyi_tercih_eder(self):
        blok = ["x" * 40] * 8                           # 8 satır, ~328 karakter
        satirlar = blok + [""] + blok
        p = satirlari_parcala(satirlar, hedef=300, ust_uste=0)
        self.assertEqual((p[0][2], p[1][1]), (8, 10))   # boş satırda (9.) kesildi; boş satır sayılmaz

    def test_cok_uzun_tek_satir_bolunur_satir_no_korunur(self):
        p = satirlari_parcala(["a" * 5000], hedef=500, ust_uste=0)
        self.assertGreater(len(p), 5)
        self.assertTrue(all(b == 1 and e == 1 for _, b, e in p))
        self.assertGreater(sum(len(m) for m, _, _ in p), 5000)   # komşu parçalar biraz örtüşür
        self.assertTrue(all(len(m) <= 500 for m, _, _ in p))

    def test_bos_metin_parca_vermez(self):
        self.assertEqual(satirlari_parcala(["", "  ", ""]), [])

    def test_etiketler(self):
        self.assertEqual(etiket(Kesit("x", "ders.pdf", "pdf", sayfa=14)), "ders.pdf · Sayfa 14")
        self.assertEqual(etiket(Kesit("x", "parser.py", "kod", bas=42, bit=68)), "parser.py · Satır 42-68")
        self.assertEqual(etiket(Kesit("x", "a.md", "metin", bas=7, bit=7)), "a.md · Satır 7")
        self.assertEqual(etiket(Kesit("x", "n.docx", "docx", bas=3, bit=5)), "n.docx · Paragraf 3-5")

    def test_sayfa_kesitleri_sayfa_sinirini_asmaz(self):
        k = parcalama.sayfa_kesitleri(["birinci sayfa", "", "üçüncü sayfa"], "x.pdf")
        self.assertEqual([(x.sayfa, x.metin) for x in k], [(1, "birinci sayfa"), (3, "üçüncü sayfa")])


class OkuyucuTesti(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.klasor = Path(self.k.name)

    def tearDown(self):
        self.k.cleanup()

    def yaz(self, ad, icerik, mod="w"):
        yol = self.klasor / ad
        if isinstance(icerik, bytes):
            yol.write_bytes(icerik)
        else:
            yol.write_text(icerik, encoding="utf-8")
        return yol

    def test_kod_dosyasi_satir_araliklariyla_okunur(self):
        kod = "\n".join(f"def f{i}():\n    return {i}\n" for i in range(80))
        kesitler = dosya_okuyucu.dosyayi_oku(self.yaz("parser.py", kod))
        self.assertGreater(len(kesitler), 1)
        self.assertTrue(all(k.tur == "kod" and k.kaynak == "parser.py" for k in kesitler))
        self.assertEqual(kesitler[0].bas, 1)
        self.assertEqual([k.sira for k in kesitler], list(range(len(kesitler))))

    def test_markdown_metin_turunde(self):
        k = dosya_okuyucu.dosyayi_oku(self.yaz("not.md", "# Başlık\n\nMerhaba dünya"))
        self.assertEqual((k[0].tur, k[0].bas, k[0].bit), ("metin", 1, 3))

    def test_turkce_windows1254_dosya_dogru_okunur(self):
        yol = self.yaz("eski.txt", "Şişli'de güzel bir çay içtik ığ".encode("cp1254"))
        self.assertIn("Şişli'de güzel", dosya_okuyucu.dosyayi_oku(yol)[0].metin)

    def test_utf8_bom_temizlenir(self):
        yol = self.yaz("bom.txt", "﻿merhaba".encode("utf-8"))
        self.assertEqual(dosya_okuyucu.dosyayi_oku(yol)[0].metin, "merhaba")

    def test_desteklenmeyen_tur(self):
        with self.assertRaises(DosyaHatasi) as c:
            dosya_okuyucu.dosyayi_oku(self.yaz("video.mp4", b"\x00"))
        self.assertIn("desteklenmiyor", str(c.exception))

    def test_bos_dosya(self):
        with self.assertRaises(DosyaHatasi):
            dosya_okuyucu.dosyayi_oku(self.yaz("bos.txt", "   \n\n"))

    def test_olmayan_dosya(self):
        with self.assertRaises(DosyaHatasi):
            dosya_okuyucu.dosyayi_oku(self.klasor / "yok.txt")

    def test_ozet_ayni_icerik_ayni_parmak_izi(self):
        a, b = self.yaz("a.txt", "x"), self.yaz("b.txt", "x")
        self.assertEqual(dosya_okuyucu.ozet_hesapla(a), dosya_okuyucu.ozet_hesapla(b))


class DosyaDepolamaTesti(unittest.TestCase):
    def setUp(self):
        self.d = Depo(":memory:")
        self.alan = self.d.ilk_alan_id()
        self.kesitler = [Kesit("bir", "a.py", "kod", bas=1, bit=3, sira=0),
                         Kesit("iki", "a.py", "kod", bas=3, bit=9, sira=1)]

    def tearDown(self):
        self.d.kapat()

    def test_ekle_listele_kesitleri_getir(self):
        dosya_id, yeni = self.d.dosya_ekle(self.alan, "a.py", "kod", 100, "h1", self.kesitler)
        self.assertTrue(yeni)
        liste = self.d.dosyalari_listele(self.alan)
        self.assertEqual([(x["ad"], x["kesit_sayisi"]) for x in liste], [("a.py", 2)])
        geri = self.d.kesitleri_getir(self.alan)
        self.assertEqual([(k.metin, k.kaynak, k.bas, k.bit) for k in geri],
                         [("bir", "a.py", 1, 3), ("iki", "a.py", 3, 9)])

    def test_ayni_icerik_ikinci_kez_eklenmez(self):
        a, _ = self.d.dosya_ekle(self.alan, "a.py", "kod", 100, "h1", self.kesitler)
        b, yeni = self.d.dosya_ekle(self.alan, "kopya.py", "kod", 100, "h1", self.kesitler)
        self.assertEqual((a, yeni), (b, False))
        self.assertEqual(len(self.d.dosyalari_listele(self.alan)), 1)

    def test_ayni_dosya_farkli_alanda_eklenebilir(self):
        diger = self.d.alan_ekle("Kod")
        self.d.dosya_ekle(self.alan, "a.py", "kod", 1, "h1", self.kesitler)
        _, yeni = self.d.dosya_ekle(diger, "a.py", "kod", 1, "h1", self.kesitler)
        self.assertTrue(yeni)
        self.assertEqual(len(self.d.kesitleri_getir(diger)), 2)

    def test_dosya_silinince_kesitleri_gider(self):
        dosya_id, _ = self.d.dosya_ekle(self.alan, "a.py", "kod", 1, "h1", self.kesitler)
        self.d.dosya_sil(dosya_id)
        self.assertEqual(self.d.kesitleri_getir(self.alan), [])

    def test_alan_silinince_dosyalari_gider(self):
        diger = self.d.alan_ekle("Kod")
        self.d.dosya_ekle(diger, "a.py", "kod", 1, "h1", self.kesitler)
        self.d.alan_sil(diger)
        self.assertEqual(self.d._db.execute("SELECT COUNT(*) FROM kesit").fetchone()[0], 0)

    def test_yarim_kalan_ekleme_geri_alinir(self):
        kotu = [Kesit("x", "a.py", "kod", sira=0), object()]   # ikincisi hatalı: yazarken patlar
        with self.assertRaises(Exception):
            self.d.dosya_ekle(self.alan, "a.py", "kod", 1, "h9", kotu)
        self.assertEqual(self.d.dosyalari_listele(self.alan), [])


class EskiVeritabaniYukseltmeTesti(unittest.TestCase):
    def test_surum1_veritabani_veri_kaybetmeden_yukselir(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "eski.db"
            # Sürüm 1'in tam şeması (Faz 4'te yazdığımız hâli) elle kurulur:
            db = sqlite3.connect(yol)
            db.executescript("""
                CREATE TABLE calisma_alani (id INTEGER PRIMARY KEY, ad TEXT NOT NULL UNIQUE, olusturma TEXT NOT NULL);
                CREATE TABLE sohbet (id INTEGER PRIMARY KEY, alan_id INTEGER NOT NULL REFERENCES calisma_alani(id) ON DELETE CASCADE,
                    baslik TEXT NOT NULL, olusturma TEXT NOT NULL, guncelleme TEXT NOT NULL);
                CREATE TABLE mesaj (id INTEGER PRIMARY KEY, sohbet_id INTEGER NOT NULL REFERENCES sohbet(id) ON DELETE CASCADE,
                    rol TEXT NOT NULL, metin TEXT NOT NULL, zaman TEXT NOT NULL);
                INSERT INTO calisma_alani VALUES (1, 'Genel Sohbet', '2026-12-15 10:00:00');
                INSERT INTO sohbet VALUES (1, 1, 'eski sohbet', '2026-12-15 10:00:00', '2026-12-15 10:00:00');
                INSERT INTO mesaj VALUES (1, 1, 'user', 'eski mesaj', '2026-12-15 10:00:00');
                PRAGMA user_version = 1;
            """)
            db.commit(); db.close()
            d = Depo(yol)
            self.assertEqual(d.mesajlari_getir(1)[0].metin, "eski mesaj")        # eski veri durur
            d.dosya_ekle(1, "a.py", "kod", 1, "h", [Kesit("x", "a.py", "kod", sira=0)])  # yeni tablolar var
            self.assertEqual(len(d.kesitleri_getir(1)), 1)
            d.kapat()


class DosyaEklemeTesti(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.klasor = Path(self.k.name)
        self.d = Depo(":memory:")
        self.alan = self.d.ilk_alan_id()

    def tearDown(self):
        self.d.kapat()
        self.k.cleanup()

    def dosya(self, ad, icerik):
        yol = self.klasor / ad
        yol.write_text(icerik, encoding="utf-8")
        return yol

    def test_ekler_ve_sayar(self):
        s = indeksleme.dosya_ekle(self.d, self.alan, self.dosya("a.py", "print(1)\nprint(2)\n"))
        self.assertEqual((s.ad, s.yeni, s.kesit_sayisi), ("a.py", True, 1))
        self.assertEqual(indeksleme.ekleme_mesaji(s), "a.py eklendi (1 parça).")
        self.assertEqual(self.d.dosyalari_listele(self.alan)[0]["tur"], "kod")

    def test_ayni_icerik_ikinci_kez_zaten_ekli_der(self):
        indeksleme.dosya_ekle(self.d, self.alan, self.dosya("a.txt", "merhaba"))
        s = indeksleme.dosya_ekle(self.d, self.alan, self.dosya("kopya.txt", "merhaba"))
        self.assertFalse(s.yeni)
        self.assertIn("zaten ekli", indeksleme.ekleme_mesaji(s))
        self.assertEqual(len(self.d.dosyalari_listele(self.alan)), 1)

    def test_okunamayan_dosya_hata_verir_ve_kayit_birakmaz(self):
        with self.assertRaises(DosyaHatasi):
            indeksleme.dosya_ekle(self.d, self.alan, self.dosya("bos.txt", "  "))
        self.assertEqual(self.d.dosyalari_listele(self.alan), [])


if __name__ == "__main__":
    unittest.main()
