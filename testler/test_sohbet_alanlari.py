"""Her sohbetin klasör ve dosyaları kendine aittir."""
import os
import time
import unittest

from core.arama.motor import AramaMotoru
from core.dosya.klasor_tarama import Oge
from core.dosya.parcalama import Kesit
from core.model.sohbet import Sohbet
from core.veritabani import TUM, Depo


class SohbetAlanlariTesti(unittest.TestCase):
    def setUp(self):
        self.depo = Depo(":memory:")
        self.s = Sohbet(None, depo=self.depo)

    def tearDown(self):
        self.depo.kapat()

    def yeni(self, klasor):
        self.s.yeni_sohbet(self.depo.bos_alan())
        self.depo.klasor_ekle(self.s.alan_id, klasor)
        self.s.kaydi_ac(klasor)
        return self.s.sohbet_id, self.s.alan_id

    def klasorler(self, alan_id):
        return [k["yol"] for k in self.depo.klasorleri_listele(alan_id)]

    def test_her_sohbetin_klasoru_ayridir(self):
        bir, alan1 = self.yeni("Fizik")
        _, alan2 = self.yeni("Kimya")
        self.assertNotEqual(alan1, alan2)
        self.s.ac(bir)
        self.assertEqual((self.s.alan_id, self.klasorler(self.s.alan_id)), (alan1, ["Fizik"]))
        self.assertEqual({s["baslik"] for s in self.depo.tum_sohbetler()}, {"Fizik", "Kimya"})

    def test_bos_sohbet_butun_klasorlerde_arar_dolu_sohbet_yalniz_kendinde(self):
        bir, alan1 = self.yeni("Fizik")
        self.yeni("Kimya")
        self.yeni("Kimya")                                   # aynı klasör iki sohbette
        self.yeni(os.path.join("Fizik", "Vize"))             # seçili klasörün içindeki klasör
        self.s.yeni_sohbet(self.depo.bos_alan())
        self.assertEqual(self.s.arama_alani(), TUM)
        self.assertEqual(self.klasorler(TUM), ["Fizik", "Kimya"])
        self.s.ac(bir)
        self.assertEqual(self.s.arama_alani(), alan1)

    def test_genel_aramada_ayni_icerik_bir_kez_gelir(self):
        _, alan1 = self.yeni("Fizik")
        _, alan2 = self.yeni("Kimya")
        kesit = [Kesit("ivme kuvvet", "a.txt", "metin", None, 1, 1, 0)]
        self.depo.dosya_ekle(alan1, "a.txt", "metin", 1, "h", kesit)
        self.depo.dosya_ekle(alan2, "a.txt", "metin", 1, "h", kesit)
        self.assertEqual(len(self.depo.kesitleri_getir(TUM)), 1)
        self.assertEqual(len(AramaMotoru(self.depo).ara(TUM, "kuvvet")), 1)

    def test_genel_sohbet_klasor_sorusunu_butun_klasorlerde_sayar(self):
        for ad in ("Fizik", "Kimya"):
            self.yeni(ad)
            k = self.depo.klasorleri_listele(self.s.alan_id)[0]["id"]
            self.depo.klasor_icerigi_yaz(k, [Oge("a.pdf", False, 1, 1.0)], time.time())
        self.s.yeni_sohbet(self.depo.bos_alan())
        cevap = "".join(self.s.gonder("kaç dosya var"))
        self.assertIn("Fizik klasöründe 1 dosya", cevap)
        self.assertIn("Kimya klasöründe 1 dosya", cevap)

    def test_bos_sohbet_alan_biriktirmez(self):
        self.assertEqual(self.depo.bos_alan(), self.depo.bos_alan())
        self.assertEqual(len(self.depo.alanlari_listele()), 1)

    def test_ekledikten_sonraki_soru_ayni_sohbete_yazilir(self):
        sohbet_id, _ = self.yeni("Fizik")
        list(self.s.gonder("kaç dosya var"))
        self.assertEqual(self.s.sohbet_id, sohbet_id)
        self.assertEqual([s["baslik"] for s in self.depo.tum_sohbetler()], ["Fizik"])
        self.assertEqual(len(self.depo.mesajlari_getir(sohbet_id)), 2)

    def test_sohbet_silinince_klasoru_de_gider_numarasi_yeniden_verilmez(self):
        bir, alan1 = self.yeni("Fizik")
        iki, alan2 = self.yeni("Kimya")
        self.depo.sohbeti_kaldir(iki)
        self.assertEqual(self.klasorler(alan2), [])
        self.assertEqual(self.klasorler(alan1), ["Fizik"])
        self.assertGreater(self.depo.bos_alan(), alan2)
        self.assertEqual([s["id"] for s in self.depo.tum_sohbetler()], [bir])


if __name__ == "__main__":
    unittest.main()
