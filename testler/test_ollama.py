"""Ollama kodu sahte bir yerel sunucuyla sınanır; gerçek model gerekmez."""
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import ayarlar
from core import yerel_cevap
from core.arama.gomme import GommeHatasi
from core.arama.motor import AramaMotoru
from core.dosya import indeksleme
from core.model.akilli_mod import AkilliMod
from core.model.ollama import OllamaGomme, OllamaSaglayici
from core.model.saglayici import Mesaj, Parca, SaglayiciHatasi, SohbetSaglayici
from core.model.sohbet import Sohbet
from core.veritabani import Depo


class Sahte(BaseHTTPRequestHandler):
    istekler = []

    def log_message(self, *a):
        pass

    def _yolla(self, govde, kod=200):
        self.send_response(kod)
        self.end_headers()
        self.wfile.write(govde.encode("utf-8"))

    def do_GET(self):
        self._yolla(json.dumps({"models": [{"name": "m:1"}, {"name": "gomme:latest"}]}))

    def do_POST(self):
        veri = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Sahte.istekler.append((self.path, veri))
        if veri["model"] == "yok":
            return self._yolla("{}", 404)
        if self.path == "/api/embed":
            return self._yolla(json.dumps({"embeddings": [[3.0, 4.0]] * len(veri["input"])}))
        self._yolla('{"message":{"content":"Mer"}}\n{"message":{"content":"haba"}}\n'
                    '{"message":{"content":""},"done":true,"prompt_eval_count":7,"eval_count":2}\n')


class OllamaTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sunucu = ThreadingHTTPServer(("127.0.0.1", 0), Sahte)
        threading.Thread(target=cls.sunucu.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.sunucu.shutdown()
        cls.sunucu.server_close()

    def setUp(self):
        Sahte.istekler.clear()
        yama = mock.patch.object(ayarlar, "OLLAMA_ADRESI", f"http://127.0.0.1:{self.sunucu.server_port}")
        yama.start()
        self.addCleanup(yama.stop)

    def test_cevap_parca_parca_gelir_token_sayilir(self):
        parcalar = list(OllamaSaglayici("m:1").yanit_akisi([Mesaj("user", "a"), Mesaj("model", "b")], "kural"))
        self.assertEqual("".join(p.metin for p in parcalar), "Merhaba")
        self.assertEqual(parcalar[-1].kullanim.giris_token, 7)
        govde = Sahte.istekler[0][1]
        self.assertEqual([m["role"] for m in govde["messages"]], ["system", "user", "assistant"])
        self.assertIs(govde["think"], False)

    def test_gomme_normallesir_ve_gorev_on_eki_eklenir(self):
        g = OllamaGomme("gomme", boyut=2)
        self.assertEqual(g.gom(["x"], "sorgu"), [[0.6, 0.8]])
        self.assertTrue(Sahte.istekler[0][1]["input"][0].startswith("task: search result"))

    def test_isitma_yukler_ollama_yoksa_sessiz_gecer(self):
        OllamaSaglayici("m:1").isit()
        self.assertEqual(Sahte.istekler[0][0], "/api/generate")
        with mock.patch.object(ayarlar, "OLLAMA_ADRESI", "http://127.0.0.1:9"):
            OllamaSaglayici("m:1").isit()

    def test_model_yuklu_mu_ve_anlasilir_hatalar(self):
        self.assertTrue(OllamaSaglayici("m:1").hazir())
        self.assertFalse(OllamaSaglayici("yok").hazir())
        with self.assertRaisesRegex(SaglayiciHatasi, "ollama pull yok"):
            list(OllamaSaglayici("yok").yanit_akisi([Mesaj("user", "a")]))
        with mock.patch.object(ayarlar, "OLLAMA_ADRESI", "http://127.0.0.1:9"):
            self.assertFalse(OllamaSaglayici("m:1").hazir())
            with self.assertRaisesRegex(GommeHatasi, "Ollama"):
                OllamaGomme("gomme").gom(["x"])


class Model(SohbetSaglayici):
    def __init__(self, cevap="Deadlock işlemlerin birbirini beklemesidir [1].", hazir=True, hata=None):
        self.cevap, self._hazir, self.hata, self.cagri = cevap, hazir, hata, []

    def hazir(self):
        return self._hazir

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        self.cagri.append((mesajlar, sistem_talimati))
        if self.hata:
            raise SaglayiciHatasi(self.hata)
        yield Parca(self.cevap)


class DosyadanCevapTesti(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.kok = Path(gecici.name) / "d"
        self.kok.mkdir()
        (self.kok / "isletim.txt").write_text(
            "Deadlock: iki işlemin birbirinin kaynağını beklemesidir.", encoding="utf-8")
        self.depo = Depo(":memory:")
        self.addCleanup(self.depo.kapat)
        self.alan = self.depo.ilk_alan_id()
        self.depo.klasor_ekle(self.alan, str(self.kok))
        yerel_cevap.klasorleri_yenile(self.depo, self.alan)
        indeksleme.indeksle(self.depo, self.alan)
        self.iz = Path(gecici.name) / "iz.jsonl"

    def sor(self, model, soru):
        s = Sohbet(model, depo=self.depo, akilli=AkilliMod(AramaMotoru(self.depo)), iz_dosyasi=self.iz,
                   yalniz_dosyadan=True)
        return s, "".join(s.gonder(soru))

    def test_aciklama_sorusu_modele_baglamla_gider_kart_yollu(self):
        model = Model()
        s, cevap = self.sor(model, "deadlock nedir")
        self.assertIn("[1]", cevap)
        mesajlar, talimat = model.cagri[0]
        self.assertIn("<belge", mesajlar[-1].metin)
        self.assertIn("yalnız", talimat.lower())
        self.assertTrue(s.son_kaynaklar[0].yol.endswith("isletim.txt"))
        self.assertEqual([m.metin for m in s.gecmis][0], "deadlock nedir")

    def test_yer_sorusu_ilgisiz_soru_ve_hazir_olmayan_model_modeli_cagirmaz(self):
        for model, soru, beklenen in ((Model(), "isletim nerede", "sonuç"),
                                      (Model(), "kuantum kara delik nedir", "bulamadım"),
                                      (Model(hazir=False), "deadlock nedir", "içinde")):
            _, cevap = self.sor(model, soru)
            self.assertEqual(model.cagri, [], soru)
            self.assertIn(beklenen, cevap, soru)

    def test_model_hata_verirse_bulunan_yerler_yine_gosterilir(self):
        s, cevap = self.sor(Model(hata="Model zamanında cevap vermedi."), "deadlock nedir")
        self.assertIn("zamanında", cevap)
        self.assertEqual(len(s.son_kaynaklar), 1)

    def test_bulamadim_cevabinda_kart_yok(self):
        s, _ = self.sor(Model("Dosyalarında bunu bulamadım."), "deadlock nedir")
        self.assertEqual(s.son_kaynaklar, [])


if __name__ == "__main__":
    unittest.main()
