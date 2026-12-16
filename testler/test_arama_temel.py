import math
import unittest

from core.arama import rrf
from core.arama.bm25 import BM25
from core.arama.metin_isleme import kelimelere_ayir, kok, turkce_kucuk


class MetinIslemeTesti(unittest.TestCase):
    def test_turkce_kucuk_harf(self):
        self.assertEqual(turkce_kucuk("IŞIK İSTANBUL"), "ışık istanbul")   # I->ı, İ->i

    def test_buyuk_kucuk_fark_etmez(self):
        self.assertEqual(kelimelere_ayir("Deadlock"), kelimelere_ayir("DEADLOCK"))

    def test_noktalama_ve_alt_cizgi_ayirir(self):
        self.assertEqual(kelimelere_ayir("dosya_ekle(yol);"), ["dosya", "ekle", "yol"])

    def test_camel_case_ayrilir(self):
        self.assertEqual(kelimelere_ayir("dosyaEkleSonuc"), ["dosya", "ekle", "sonuc"])

    def test_durak_kelimeler_atilir(self):
        self.assertEqual(kelimelere_ayir("deadlock nedir ve bir"), ["deadl"])

    def test_ekler_ayni_koke_iner(self):
        a, b = kelimelere_ayir("işlemler"), kelimelere_ayir("işlemin")
        self.assertEqual(a, b)

    def test_kisa_kelime_oldugu_gibi(self):
        self.assertEqual(kok("ağ"), "ağ")

    def test_tekrarlar_korunur(self):
        self.assertEqual(kelimelere_ayir("semafor semafor"), ["semaf", "semaf"])


class Bm25Testi(unittest.TestCase):
    def setUp(self):
        self.belgeler = [
            ["deadlock", "oluşur", "işlemler", "beklerse"],       # 0
            ["semafor", "kilit", "işlemler"],                      # 1
            ["sayfa", "tablosu", "bellek", "yönetimi"],            # 2
            ["deadlock", "deadlock", "deadlock", "önleme"],        # 3
        ]
        self.bm = BM25(self.belgeler)

    def test_sadece_eslesenler_gelir(self):
        self.assertEqual(set(self.bm.skorla(["bellek"])), {2})

    def test_olmayan_kelime_bos(self):
        self.assertEqual(self.bm.skorla(["yokboyle"]), {})
        self.assertEqual(self.bm.en_iyi(["yokboyle"], 3), [])

    def test_nadir_kelime_yaygindan_degerli(self):
        # "işlemler" 2 parçada, "semafor" 1 parçada geçiyor: semafor daha ayırt edici
        self.assertGreater(self.bm._idf("semafor"), self.bm._idf("işlemler"))

    def test_tekrar_artirir_ama_sinirli(self):
        s = self.bm.skorla(["deadlock"])
        self.assertGreater(s[3], s[0])                 # 3 kez geçen, 1 kez geçenden yüksek
        self.assertLess(s[3], 3 * s[0])                # ama üç katı değil (doygunluk)

    def test_kisa_belge_uzundan_ustun(self):
        bm = BM25([["kelime", "x"], ["kelime"] + ["dolgu"] * 30])
        s = bm.skorla(["kelime"])
        self.assertGreater(s[0], s[1])

    def test_en_iyi_siralama_ve_adet(self):
        sonuc = self.bm.en_iyi(["deadlock"], 1)
        self.assertEqual(sonuc[0][0], 3)
        self.assertEqual(len(self.bm.en_iyi(["işlemler", "deadlock"], 10)), 3)

    def test_elle_hesap_ayni_sonucu_verir(self):
        """Formülü elle hesaplayıp koddaki sonuçla karşılaştırır."""
        k1, b = 1.5, 0.75
        N, n_t = 4, 2                                   # "işlemler" 2 parçada
        idf = math.log(1 + (N - n_t + 0.5) / (n_t + 0.5))
        ort = (4 + 3 + 4 + 4) / 4
        beklenen = idf * 1 * (k1 + 1) / (1 + k1 * (1 - b + b * 3 / ort))   # belge 1: uzunluk 3, tf 1
        self.assertAlmostEqual(self.bm.skorla(["işlemler"])[1], beklenen)

    def test_bos_koleksiyon_cokmez(self):
        self.assertEqual(BM25([]).skorla(["x"]), {})

    def test_sorguda_tekrar_cift_sayilmaz(self):
        self.assertEqual(self.bm.skorla(["semafor", "semafor"]), self.bm.skorla(["semafor"]))


class RrfTesti(unittest.TestCase):
    def test_iki_listede_ust_siradaki_kazanir(self):
        sonuc = rrf.birlestir([["a", "b", "c"], ["b", "a", "d"]])
        self.assertEqual({sonuc[0][0], sonuc[1][0]}, {"a", "b"})   # ikisinde de üstte olanlar
        self.assertEqual({x[0] for x in sonuc[2:]}, {"c", "d"})

    def test_tek_listede_olan_iki_listede_olandan_dusuk(self):
        sonuc = dict(rrf.birlestir([["x", "y"], ["y"]]))
        self.assertGreater(sonuc["y"], sonuc["x"])

    def test_formul(self):
        sonuc = dict(rrf.birlestir([["a"], ["b", "a"]], k=60))
        self.assertAlmostEqual(sonuc["a"], 1 / 61 + 1 / 62)

    def test_bos_listeler(self):
        self.assertEqual(rrf.birlestir([[], []]), [])
        self.assertEqual(rrf.birlestir([]), [])


if __name__ == "__main__":
    unittest.main()
